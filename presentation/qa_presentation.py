"""QA presentation.pptx: measured text fit, collisions, shapes in bounds, leftover placeholders.

Usage:
    python qa_presentation.py [path-to-presentation.pptx]

Exit code is 0 when no issues are found, 1 otherwise (CI-friendly). The path
defaults to ``presentation.pptx`` next to this script. Import-safe:
``audit_presentation`` is the reusable entry point and ``main(argv)`` never runs on
import.

Text is measured, not estimated: every paragraph is word-wrapped with Arial's
real advance widths (the slides are set in Arial + Courier New, see
build_presentation.py),
which gives the rectangle the text actually occupies. Each rectangle is then
checked against the slide, the card it sits in, and everything around it:

  * a shape outside the slide;
  * text taller than a box it is centred in, or wider than a no-wrap box;
  * text running past the bottom or right edge of the card that holds it;
  * text running into a neighbouring shape or another piece of text;
  * a table whose rows grow past the frame it was given into what lies below.

Whitelist: the four REAL team member names (VISALON / LIPAN / MURA / MOROZ)
are scrubbed from the text before placeholder scanning so an ALL-CAPS surname
can never be misread as a leftover marker; anything shaped like TODO / [insert]
/ lorem / xxx / CLICK TO ADD outside that whitelist is flagged.
"""

from __future__ import annotations

import sys
from dataclasses import dataclass
from pathlib import Path

from pptx import Presentation
from pptx.dml.fill import FillFormat
from pptx.enum.dml import MSO_FILL
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.oxml.ns import qn
from pptx.shapes.autoshape import Shape
from pptx.shapes.base import BaseShape
from pptx.shapes.graphfrm import GraphicFrame
from pptx.shapes.group import GroupShape
from pptx.slide import Slide
from pptx.text.text import TextFrame, _Paragraph
from pptx.util import Emu

SW, SH = 13.333, 7.5
SANS, MONO = "Arial", "Courier New"

# Arial advance widths in 1/1000 em for ASCII 32-126 (regular, then bold) - the same
# tables build_presentation.py lays the slides out with. Courier New is fixed-pitch at 600.
_ASCII = "".join(chr(c) for c in range(32, 127))
_REG_UNITS = (
    "278 278 355 556 556 889 667 191 333 333 389 584 278 333 278 278 556 556 556 556 556 "
    "556 556 556 556 556 278 278 584 584 584 556 1015 667 667 722 722 667 611 778 722 278 "
    "500 667 556 833 722 778 667 778 722 667 611 722 667 944 667 667 611 278 278 278 469 "
    "556 333 556 556 500 556 556 278 556 556 222 222 500 222 833 556 556 556 556 333 500 "
    "278 556 500 722 500 500 500 334 260 334 584"
)
_BOLD_UNITS = (
    "278 333 474 556 556 889 722 238 333 333 389 584 278 333 278 278 556 556 556 556 556 "
    "556 556 556 556 556 333 333 584 584 584 611 975 722 722 722 722 667 611 778 722 278 "
    "556 722 611 833 722 778 667 778 722 667 611 722 667 944 667 667 611 333 278 333 584 "
    "556 333 556 611 556 611 556 333 611 611 278 278 556 278 889 611 611 611 611 389 556 "
    "333 611 556 778 556 556 500 389 280 389 584"
)
_W_REG = dict(zip(_ASCII, map(int, _REG_UNITS.split()), strict=True))
_W_BOLD = dict(zip(_ASCII, map(int, _BOLD_UNITS.split()), strict=True))
_W_EXTRA = {
    "—": 1000,
    "–": 556,
    "§": 556,
    "·": 333,
    "\u00a0": 278,  # no-break space
    "→": 1000,
    "≥": 549,
    "≤": 549,
    "×": 584,
}
MONO_ADV = 600
LINE_EM = 1.2  # line pitch at single spacing, in em (measured in a LibreOffice render)

TOL = 0.03  # inches of slack before a touch counts as a collision
CARD_PAD = 0.1  # text must end this far above the bottom edge of its card

PLACEHOLDER_MARKERS = ("todo", "lorem", "xxx", "[insert", "click to add", "tbd", "placeholder")

# REAL names - never flagged as placeholders (ask: whitelist the four names)
NAME_WHITELIST = (
    "Andrei Mihai VISALON",
    "Antonio LIPAN",
    "Victor MURA",
    "Natalia MOROZ",
)


@dataclass(frozen=True)
class Box:
    """A rectangle on the slide, in inches, with what it holds."""

    x: float
    y: float
    w: float
    h: float
    label: str

    @property
    def right(self) -> float:
        return self.x + self.w

    @property
    def bottom(self) -> float:
        return self.y + self.h

    def holds_point(self, px: float, py: float) -> bool:
        return self.x - TOL <= px <= self.right + TOL and self.y - TOL <= py <= self.bottom + TOL

    def overlaps(self, other: Box) -> bool:
        return (
            min(self.right, other.right) - max(self.x, other.x) > TOL
            and min(self.bottom, other.bottom) - max(self.y, other.y) > TOL
        )


def _scrub_whitelist(text: str) -> str:
    """Remove whitelisted real names so surname/marker collisions cannot fire."""
    out = text
    for name in NAME_WHITELIST:
        out = out.replace(name, " ")
    return out


def _char_width(ch: str, size: float, bold: bool, font: str) -> float:
    if font == MONO:
        units = MONO_ADV
    else:
        units = (_W_BOLD if bold else _W_REG).get(ch) or _W_EXTRA.get(ch, 556)
    return units / 1000 * size / 72


def _wrap_glyphs(glyphs: list[tuple[str, float]], frame_w: float, wrap: bool) -> tuple[int, float]:
    """(lines, widest line) of one run of characters between manual line breaks."""
    words: list[tuple[float, float]] = []  # each word's width, then the space after it
    cur = 0.0
    for ch, adv in glyphs:
        if ch == " ":
            words.append((cur, adv))
            cur = 0.0
        else:
            cur += adv
    words.append((cur, 0.0))

    lines, widest, gap = 1, 0.0, 0.0
    line_w: float | None = None  # width of the line being filled; None until its first word
    for word_w, space_w in words:
        if line_w is None:
            line_w = word_w
        elif not wrap or line_w + gap + word_w <= frame_w:
            line_w += gap + word_w
        else:
            widest = max(widest, line_w)
            lines += 1
            line_w = word_w
        gap = space_w
    return lines, max(widest, line_w or 0.0)


def _measure_paragraph(p: _Paragraph, frame_w: float, wrap: bool) -> tuple[float, float]:
    """(height, widest line) in inches of one paragraph in a `frame_w`-inch frame.

    A manual line break (<a:br/>, Shift+Enter) starts a new line, as in the renderers.
    """
    segments: list[list[tuple[str, float]]] = [[]]  # characters + advance widths per line
    size_max = 0.0
    runs = iter(p.runs)
    for child in p._p.content_children:
        if child.tag == qn("a:br"):
            segments.append([])
            continue
        if child.tag != qn("a:r"):
            continue
        r = next(runs)
        size = r.font.size.pt if r.font.size else 14.0
        size_max = max(size_max, size)
        for ch in r.text:
            segments[-1].append((ch, _char_width(ch, size, bool(r.font.bold), r.font.name or SANS)))
    if not any(segments):
        return 0.14, 0.0
    spacing = p.line_spacing if isinstance(p.line_spacing, float) else 1.0
    pitch = size_max * LINE_EM * spacing / 72
    extra = p.space_after.pt if p.space_after else 0.0
    extra += p.space_before.pt if p.space_before else 0.0

    lines, widest = 0, 0.0
    for glyphs in segments:
        n, w = _wrap_glyphs(glyphs, frame_w, wrap)
        lines += n
        widest = max(widest, w)
    return lines * pitch + extra / 72, widest


def _wraps(tf: TextFrame) -> bool:
    """True unless the frame switches word wrap off (unset means the default: wrap)."""
    return tf.word_wrap is None or bool(tf.word_wrap)


def _text_box(tf: TextFrame, x: float, y: float, w: float, h: float) -> Box | None:
    """The rectangle the text of `tf` occupies inside the shape at (x, y, w, h)."""
    first = next((t for t in (q.text.strip() for q in tf.paragraphs) if t), "")
    if not first:
        return None
    ml, mr = Emu(tf.margin_left).inches, Emu(tf.margin_right).inches
    mt, mb = Emu(tf.margin_top).inches, Emu(tf.margin_bottom).inches
    frame_w = w - ml - mr
    wrap = _wraps(tf)
    height, widest = 0.0, 0.0
    for p in tf.paragraphs:
        ph, pw = _measure_paragraph(p, frame_w, wrap)
        height += ph
        widest = max(widest, pw)
    anchor = tf.vertical_anchor
    if anchor == MSO_ANCHOR.MIDDLE:
        top = y + mt + (h - mt - mb - height) / 2
    elif anchor == MSO_ANCHOR.BOTTOM:
        top = y + h - mb - height
    else:
        top = y + mt
    centred = any(q.alignment == PP_ALIGN.CENTER for q in tf.paragraphs)
    right_al = any(q.alignment == PP_ALIGN.RIGHT for q in tf.paragraphs)
    used_w = min(widest, frame_w) if wrap else widest
    if centred:
        left = x + ml + (frame_w - used_w) / 2
    elif right_al:
        left = x + ml + frame_w - used_w
    else:
        left = x + ml
    return Box(left, top, used_w, height, first[:60])


def _is_filled(sp: Shape) -> bool:
    fill: FillFormat = sp.fill
    return fill.type == MSO_FILL.SOLID


def _table_box(frame: GraphicFrame, x: float, y: float, w: float) -> Box:
    """The table's rectangle once every row has grown to fit its wrapped text."""
    table = frame.table
    widths = [Emu(c.width).inches for c in table.columns]
    total = 0.0
    for row in table.rows:
        need = Emu(row.height).inches
        for ci, cell in enumerate(row.cells):
            frame_w = widths[ci] - Emu(cell.margin_left).inches - Emu(cell.margin_right).inches
            cell_h = Emu(cell.margin_top).inches + Emu(cell.margin_bottom).inches
            for p in cell.text_frame.paragraphs:
                cell_h += _measure_paragraph(p, frame_w, True)[0]
            need = max(need, cell_h)
        total += need
    return Box(x, y, w, total, "table")


def _collect(
    shapes: list[BaseShape],
    sidx: int,
    issues: list[str],
    texts: list[Box],
    solids: list[Box],
    tables: list[Box],
) -> None:
    for sp in shapes:
        if isinstance(sp, GroupShape):
            _collect(list(sp.shapes), sidx, issues, texts, solids, tables)
            continue
        x = Emu(sp.left).inches if sp.left is not None else 0
        y = Emu(sp.top).inches if sp.top is not None else 0
        w = Emu(sp.width).inches if sp.width is not None else 0
        h = Emu(sp.height).inches if sp.height is not None else 0
        if x < -0.01 or y < -0.01 or x + w > SW + 0.01 or y + h > SH + 0.01:
            issues.append(
                f"slide {sidx}: shape '{sp.shape_type}' out of slide "
                f"({x:.2f},{y:.2f},{w:.2f},{h:.2f})"
            )
        if isinstance(sp, GraphicFrame) and sp.has_table:
            tables.append(_table_box(sp, x, y, w))
            for row in sp.table.rows:
                for cell in row.cells:
                    _scan_placeholders(cell.text_frame.text, sidx, issues)
            continue
        if not isinstance(sp, Shape):
            continue
        if _is_filled(sp):
            solids.append(Box(x, y, w, h, sp.name))
        tf = sp.text_frame
        tb = _text_box(tf, x, y, w, h)
        if tb is None:
            continue
        _scan_placeholders(tf.text, sidx, issues)
        if tf.vertical_anchor == MSO_ANCHOR.MIDDLE and tb.h > h + TOL:
            issues.append(
                f"slide {sidx}: text taller than its box ({tb.h:.2f}in vs {h:.2f}in) '{tb.label}'"
            )
        if not _wraps(tf) and tb.w > w + TOL:
            issues.append(
                f"slide {sidx}: text wider than its box ({tb.w:.2f}in vs {w:.2f}in) '{tb.label}'"
            )
        texts.append(tb)


def _scan_placeholders(text: str, sidx: int, issues: list[str]) -> None:
    scrubbed = _scrub_whitelist(text).lower()
    for bad in PLACEHOLDER_MARKERS:
        if bad in scrubbed:
            issues.append(f"slide {sidx}: placeholder text '{bad}' in '{text[:60]}'")


def _area(box: Box) -> float:
    return box.w * box.h


def _check_layout(
    sidx: int, issues: list[str], texts: list[Box], solids: list[Box], tables: list[Box]
) -> None:
    """Containment and collision checks over one slide's measured rectangles."""
    for t in texts + tables:
        if t.bottom > SH + 0.01 or t.right > SW + 0.01:
            issues.append(f"slide {sidx}: runs off the slide: '{t.label}'")
        holders = [c for c in solids if c.holds_point(t.x + 0.02, t.y + 0.02)]
        if holders:
            card = min(holders, key=_area)
            if t.bottom > card.bottom - CARD_PAD + TOL:
                issues.append(
                    f"slide {sidx}: text ends {t.bottom - card.bottom + CARD_PAD:+.2f}in past "
                    f"its card: '{t.label}'"
                )
            if t.right > card.right + TOL:
                issues.append(
                    f"slide {sidx}: text ends {t.right - card.right:+.2f}in right of its "
                    f"card: '{t.label}'"
                )
        for s in solids:
            if s in holders or not t.overlaps(s):
                continue
            what = "a separator line" if s.h < 0.05 else f"shape '{s.label}'"
            issues.append(f"slide {sidx}: '{t.label}' runs into {what}")
    items = texts + tables
    for i, a in enumerate(items):
        for b in items[i + 1 :]:
            if a.overlaps(b):
                issues.append(f"slide {sidx}: '{a.label}' overlaps '{b.label}'")


def audit_presentation(path: str | Path) -> tuple[int, list[str]]:
    """Audit the presentation at `path`; return (slide_count, issues)."""
    prs = Presentation(str(path))
    issues: list[str] = []
    slides: list[Slide] = list(prs.slides)
    for i, sl in enumerate(slides, 1):
        texts: list[Box] = []
        solids: list[Box] = []
        tables: list[Box] = []
        _collect(list(sl.shapes), i, issues, texts, solids, tables)
        _check_layout(i, issues, texts, solids, tables)
    return len(slides), issues


def main(argv: list[str] | None = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    path = Path(argv[0]) if argv else Path(__file__).resolve().parent / "presentation.pptx"
    slides, issues = audit_presentation(path)
    print(f"presentation: {path.name} - slides: {slides}")
    if issues:
        print(f"{len(issues)} issue(s):")
        for it in issues:
            print(" -", it)
        return 1
    print("no issues found")
    return 0


if __name__ == "__main__":
    sys.exit(main())
