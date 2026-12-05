"""Build presentation.pptx — the TSIS 3-in-1 course presentation (16:9, 18 slides, two parts).

Blueprint: DECISION.md §11 (owner decision 2026-11-02) — one presentation that mixes the
findings of all three lanes, anchored on tau2-bench. Slide order follows §11.3's
18-slide two-presenter outline; Part 1 = Andrei Mihai VISALON + Antonio LIPAN,
Part 2 = Victor MURA + Natalia MOROZ. Every measured number is quoted verbatim from
its receipt (file cited in each slide's speaker notes) and never edited.

Method follows the tss course builder: asphalt/slate/amber palette, sandwich
structure (dark cover/close, light content), rounded cards + numbered chips,
source line per slide.

Portability: the slides are set in Arial + Courier New. Both ship with Office and
have metric-compatible stand-ins elsewhere (Liberation Sans/Mono, Arimo/Cousine),
so lines break in the same places wherever one of them is installed - unlike
Segoe UI + Consolas, which only Windows has. Wrapping is measured from Arial's
real advance widths (text_width / wrap_lines below), not estimated from a
per-character average, and was checked by rendering every slide in LibreOffice and,
on 2026-12-05, in PowerPoint 2021, where every text frame was measured against its
box (no overflow on any slide). Shapes carry no theme style reference and text boxes
do not auto-resize, so a renderer has no theme shadow to add and no box to resize.

Readability (same day): text the audience reads is 12 pt or larger, in TEXT or the
darker grey BODY; MUTED is kept for source lines and page numbers. typo() puts no-break
spaces before every spaced dash and before the last word of a paragraph, so no line
starts with a dash and no paragraph ends on one word. A newline in a string is a manual
line break; the narrow cards use them to keep phrases and hyphenated words whole
(PowerPoint breaks a word after its hyphen, which the width model does not do).
"""

from __future__ import annotations

import datetime as dt
import os
import re

from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, MSO_AUTO_SIZE, PP_ALIGN
from pptx.oxml.ns import qn
from pptx.util import Inches, Pt

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "presentation.pptx")

# ---------------- palette / fonts ----------------
BG_DARK = RGBColor.from_string("141821")  # asphalt near-black
CARD_DARK = RGBColor.from_string("1E2530")
LINE_DARK = RGBColor.from_string("2A3342")
BG_LIGHT = RGBColor.from_string("FFFFFF")
PRIMARY = RGBColor.from_string("2C4A63")  # engineering slate blue
PRIM_MID = RGBColor.from_string("5C7A93")
PRIM_LT = RGBColor.from_string("9CB4C4")
CARD = RGBColor.from_string("F2F5F8")  # light slate tint
ACCENT = RGBColor.from_string("F2A61D")  # road-marking amber
ACC_TINT = RGBColor.from_string("FCEFD3")
ACC_DEEP = RGBColor.from_string("9A6A00")  # amber for large text (14 pt bold and up)
ACC_INK = RGBColor.from_string("7A5300")  # amber for smaller text on ACC_TINT (6:1)
TEXT = RGBColor.from_string("1D2430")
BODY = RGBColor.from_string("4B5563")  # secondary text the audience reads (7:1 on CARD)
MUTED = RGBColor.from_string("66727F")  # source lines and page numbers only
GRID = RGBColor.from_string("DDE4EA")
ON_DARK = RGBColor.from_string("F2F4F7")
MUT_DARK = RGBColor.from_string("9AA6B4")
SANS = "Arial"
MONO = "Courier New"

# Arial advance widths in 1/1000 em for ASCII 32-126 (regular, then bold), plus the
# few non-ASCII characters the slides use. Courier New is fixed-pitch at 600.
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
    "\u2014": 1000,  # em dash
    "\u2013": 556,  # en dash
    "\u00a7": 556,  # section sign
    "\u00b7": 333,  # middle dot
    "\u00a0": 278,  # no-break space (see typo)
    "\u2192": 1000,  # rightwards arrow
    "\u2265": 549,  # greater-than or equal to
    "\u2264": 549,  # less-than or equal to
    "\u00d7": 584,  # multiplication sign
}
MONO_ADV = 600
LINE_EM = 1.2  # line pitch at single spacing, in em (measured in a LibreOffice render)

W, H, M = 13.333, 7.5, 0.55
CW = W - 2 * M  # 12.233

# presenter split (real team, TSIS / FMI Master IS 2026-2027)
COURSE = "TSIS · FMI MASTER IS 2026-2027"
TEAM = ["Andrei Mihai VISALON", "Antonio LIPAN", "Victor MURA", "Natalia MOROZ"]
PART1 = "Andrei Mihai VISALON + Antonio LIPAN"
PART2 = "Victor MURA + Natalia MOROZ"
PART_LABEL = {
    "P1": "PART 1 · VISALON + LIPAN",
    "P2": "PART 2 · MURA + MOROZ",
    "BOTH": "PART 1 + PART 2 · FULL TEAM",
}

prs = Presentation()
prs.slide_width = Inches(W)
prs.slide_height = Inches(H)
TITLE_ONLY = prs.slide_layouts[5]
prs.core_properties.title = "Evaluating Agent Evaluation - TSIS 3-in-1"
prs.core_properties.author = "VISALON · LIPAN · MURA · MOROZ (TSIS, FMI Master IS 2026-2027)"
# the python-pptx template ships its own author and 2013 dates; replace them (a fixed
# date keeps the build reproducible - bump it when the content changes)
BUILD_DATE = dt.datetime(2026, 12, 5)
prs.core_properties.last_modified_by = prs.core_properties.author
prs.core_properties.created = prs.core_properties.modified = BUILD_DATE
prs.core_properties.comments = "Built by presentation/build_presentation.py"


# ---------------- text measurement ----------------
def typo(text: str) -> str:
    """No-break spaces where a line must not break: before a dash, before the last word.

    The slides use ' - ' as a dash; a renderer may break at the space before it and
    start a line with a stray '-'. Binding the last two words means a wrapped
    paragraph never ends on one word alone. Every string is laid out (para, set_cell)
    and measured (wrap_lines) through this one function, so the two always agree.
    """
    text = re.sub(r" -(?=\s|$)", "\u00a0-", text)
    return re.sub(r" (?=\S+$)", "\u00a0", text)


def text_width(text: str, size: float, bold: bool = False, font: str = SANS) -> float:
    """Width in inches of `text` on one line at `size` pt."""
    if font == MONO:
        units = MONO_ADV * len(text)
    else:
        table = _W_BOLD if bold else _W_REG
        units = sum(table.get(ch) or _W_EXTRA.get(ch, 556) for ch in text)
    return units / 1000 * size / 72


def wrap_lines(text: str, size: float, w: float, bold: bool = False, font: str = SANS) -> int:
    """Lines `text` takes in a `w`-inch frame (greedy word wrap, like the renderers).

    A newline is a manual line break (written as a line break inside the paragraph).
    """
    space = text_width(" ", size, bold, font)
    total = 0
    for chunk in typo(text).split("\n"):
        lines = 1
        cur: float | None = None  # width of the line being filled; None until its first word
        for word in chunk.split(" "):
            ww = text_width(word, size, bold, font)
            if cur is None:
                cur = ww
            elif cur + space + ww <= w:
                cur += space + ww
            else:
                lines += 1
                cur = ww
        total += lines
    return total


def text_height(
    text: str, size: float, w: float, ls: float = 1.0, bold: bool = False, font: str = SANS
) -> float:
    """Height in inches of `text` wrapped into a `w`-inch frame at line spacing `ls`."""
    return wrap_lines(text, size, w, bold, font) * size * LINE_EM * ls / 72


# ---------------- helpers ----------------
def slide(bg: RGBColor = BG_LIGHT):
    s = prs.slides.add_slide(TITLE_ONLY)
    s.background.fill.solid()
    s.background.fill.fore_color.rgb = bg
    return s


def notes(s, text: str) -> None:
    s.notes_slide.notes_text_frame.text = text


def para(
    t: str | None = None,
    runs: list[tuple[str, dict]] | None = None,
    size: float = 14,
    bold: bool = False,
    color: RGBColor = TEXT,
    font: str = SANS,
    align=PP_ALIGN.LEFT,
    ls: float = 1.0,
    sa: float = 0,
    sb: float = 0,
):
    return dict(
        t=None if t is None else typo(t),
        runs=None if runs is None else [(typo(rt), ro) for rt, ro in runs],
        size=size,
        bold=bold,
        color=color,
        font=font,
        align=align,
        ls=ls,
        sa=sa,
        sb=sb,
    )


def add_text(s, x, y, w, h, paras, anchor=MSO_ANCHOR.TOP, wrap: bool = True):
    tb = s.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    _fill_frame(tb.text_frame, paras, anchor, wrap)
    return tb


def set_title(s, x, y, w, h, pa):
    """Write the slide title into its title placeholder, placed and styled like a text box."""
    tb = s.shapes.title
    tb.left, tb.top, tb.width, tb.height = Inches(x), Inches(y), Inches(w), Inches(h)
    _fill_frame(tb.text_frame, pa, MSO_ANCHOR.TOP, True)
    return tb


def _fill_frame(tf, paras, anchor, wrap: bool) -> None:
    tf.word_wrap = wrap
    tf.auto_size = MSO_AUTO_SIZE.NONE
    tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
    tf.vertical_anchor = anchor
    if isinstance(paras, dict):
        paras = [paras]
    first = True
    for pa in paras:
        p = tf.paragraphs[0] if first else tf.add_paragraph()
        first = False
        p.alignment = pa["align"]
        p.line_spacing = pa["ls"]
        if pa["sa"]:
            p.space_after = Pt(pa["sa"])
        if pa["sb"]:
            p.space_before = Pt(pa["sb"])
        runs = pa["runs"] if pa["runs"] else [(pa.get("t") or "", {})]
        for rt, ro in runs:
            # a newline is a manual line break inside the paragraph (Shift+Enter)
            for k, piece in enumerate(rt.split("\n")):
                if k:
                    p.add_line_break()
                r = p.add_run()
                r.text = piece
                f = r.font
                f.size = Pt(ro.get("size", pa["size"]))
                f.bold = ro.get("bold", pa["bold"])
                f.name = ro.get("font", pa["font"])
                f.color.rgb = ro.get("color", pa["color"])


def rect(s, x, y, w, h, fill, line=None, radius=None, shape=MSO_SHAPE.ROUNDED_RECTANGLE):
    sp = s.shapes.add_shape(shape, Inches(x), Inches(y), Inches(w), Inches(h))
    if fill is None:
        sp.fill.background()
    else:
        sp.fill.solid()
        sp.fill.fore_color.rgb = fill
    if line is None:
        sp.line.fill.background()
    else:
        sp.line.color.rgb = line
        sp.line.width = Pt(0.75)
    sp.shadow.inherit = False
    # LibreOffice ignores the empty effect list above and draws the theme shadow anyway;
    # without the style reference there is no theme effect left to draw
    style = sp._element.find(qn("p:style"))
    if style is not None:
        sp._element.remove(style)
    if radius is not None and shape == MSO_SHAPE.ROUNDED_RECTANGLE:
        try:
            sp.adjustments[0] = radius
        except Exception as exc:  # best-effort styling: some shapes expose no slot
            print(f"build_presentation: corner radius not applied: {exc!r}")
    return sp


def chip(s, x, y, size, label, fill=ACCENT, tcolor=BG_DARK, fsize=15, font=SANS, radius=0.28):
    sp = rect(s, x, y, size, size, fill, radius=radius)
    tf = sp.text_frame
    tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
    tf.word_wrap = False
    p = tf.paragraphs[0]
    p.alignment = PP_ALIGN.CENTER
    r = p.add_run()
    r.text = label
    r.font.size = Pt(fsize)
    r.font.bold = True
    r.font.name = font
    r.font.color.rgb = tcolor
    tf.vertical_anchor = MSO_ANCHOR.MIDDLE
    return sp


def hairline(s, x, y, w, color=GRID):
    rect(s, x, y, w, 0.013, color, shape=MSO_SHAPE.RECTANGLE)


def header(s, kicker, title, part, page=None, source=None, tsize=27):
    add_text(s, M, 0.4, CW - 3.4, 0.28, para(kicker, size=11, bold=True, color=PRIMARY))
    set_title(s, M, 0.7, CW - 3.4, 0.95, para(title, size=tsize, bold=True, color=TEXT))
    # presenter tag on every slide (top-right badge)
    bw = 3.15
    rect(s, W - M - bw, 0.44, bw, 0.42, CARD, radius=0.22)
    add_text(
        s,
        W - M - bw,
        0.44,
        bw,
        0.42,
        para(PART_LABEL[part], size=10.5, bold=True, color=PRIMARY, align=PP_ALIGN.CENTER),
        anchor=MSO_ANCHOR.MIDDLE,
    )
    if source:
        add_text(s, M, 7.1, 9.8, 0.26, para(source, size=11, color=MUTED))
    if page is not None:
        add_text(
            s,
            W - M - 0.8,
            7.1,
            0.8,
            0.26,
            para(str(page), size=11, color=MUTED, align=PP_ALIGN.RIGHT),
        )


def kv_rows(
    s,
    x,
    y,
    w,
    rows,
    lead_size: float = 14.5,
    desc_size: float = 12,
    gap: float = 0.16,
    lead_color: RGBColor = PRIMARY,
):
    """Row list: bold lead-in + grey description, hairline-separated, wrap-measured."""
    cy = y
    for i, (lead, desc) in enumerate(rows):
        lh = text_height(lead, lead_size, w, bold=True) + 0.07
        add_text(s, x, cy, w, lh, para(lead, size=lead_size, bold=True, color=lead_color))
        dh = text_height(desc, desc_size, w, ls=1.12)
        add_text(s, x, cy + lh, w, dh + 0.05, para(desc, size=desc_size, color=BODY, ls=1.12))
        cy += lh + dh + gap
        if i < len(rows) - 1:
            hairline(s, x, cy - gap / 2, w)
    return cy


def set_cell(
    c,
    text,
    size: float = 12,
    bold=False,
    color: RGBColor = TEXT,
    fill: RGBColor | None = None,
    font=SANS,
    align=PP_ALIGN.LEFT,
):
    if fill is not None:
        c.fill.solid()
        c.fill.fore_color.rgb = fill
    c.margin_left = Inches(0.1)
    c.margin_right = Inches(0.06)
    c.margin_top = Inches(0.02)
    c.margin_bottom = Inches(0.02)
    c.vertical_anchor = MSO_ANCHOR.MIDDLE
    tf = c.text_frame
    tf.word_wrap = True
    p = tf.paragraphs[0]
    p.alignment = align
    # a newline is a manual line break inside the cell, as in _fill_frame
    for k, piece in enumerate(typo(text).split("\n")):
        if k:
            p.add_line_break()
        r = p.add_run()
        r.text = piece
        r.font.size = Pt(size)
        r.font.bold = bold
        r.font.name = font
        r.font.color.rgb = color


def stat_card(
    s,
    x,
    y,
    w,
    h,
    value,
    label,
    vcolor: RGBColor = PRIMARY,
    vsize: float = 26,
    lsize: float = 12,
    fill: RGBColor = CARD,
):
    """Figure + caption card. Give every card in a row the same vsize: the caption
    starts below the figure, so one size per row keeps the captions level."""
    rect(s, x, y, w, h, fill, radius=0.08)
    add_text(
        s, x + 0.18, y + 0.14, w - 0.36, 0.55, para(value, size=vsize, bold=True, color=vcolor)
    )
    lh = text_height(label, lsize, w - 0.36, ls=1.1)
    add_text(
        s,
        x + 0.18,
        y + 0.14 + vsize * 1.3 / 72,
        w - 0.36,
        lh + 0.06,
        para(label, size=lsize, color=BODY, ls=1.1),
    )


W4 = (CW - 0.6) / 4  # four cards in a row with 0.2in gutters (slides 5, 11 and 12)


def stat_row4(s, y, h, cards, vsize: float = 25) -> None:
    """Four equal stat cards across the content width, one headline size for the row."""
    for i, (value, label, vcolor) in enumerate(cards):
        stat_card(s, M + i * (W4 + 0.2), y, W4, h, value, label, vcolor=vcolor, vsize=vsize)


def bullet(
    s,
    x,
    y,
    w,
    text,
    size: float = 12.5,
    color: RGBColor = TEXT,
    dot: RGBColor = ACCENT,
    ls: float = 1.12,
    hh: float = 0.62,
):
    rect(s, x, y + 0.08, 0.09, 0.09, dot, radius=0.3)
    h = text_height(text, size, w - 0.26, ls=ls) + 0.04
    add_text(s, x + 0.26, y - 0.02, w - 0.26, h, para(text, size=size, color=color, ls=ls))
    return h


# ================= SLIDE 1 — title (dark, P1 opens) =================
s = slide(BG_DARK)
add_text(
    s,
    M,
    0.75,
    CW,
    0.3,
    para(
        f"{COURSE} · SEMESTER PROJECT · 3-IN-1, ANCHORED ON TAU2-BENCH",
        size=12.5,
        bold=True,
        color=ACCENT,
    ),
)
set_title(
    s, M, 1.15, CW, 1.0, para("Evaluating Agent Evaluation", size=54, bold=True, color=ON_DARK)
)
add_text(
    s,
    M,
    2.25,
    CW,
    0.72,
    para(
        # one line at 20 pt (853 of 881 pt)
        "Reproducing & extending tau2-bench, auditing its judge, "
        "cross-examining two failure taxonomies",
        size=20,
        color=PRIM_LT,
    ),
)
# card bodies at 12 pt, one phrase per line (a 249 pt line breaks them mid-phrase otherwise)
cards = [
    (
        "The anchor",
        "tau2-bench (tau-squared, Sierra Research) -\narXiv:2506.07982, MIT.\n"
        "Dual-control agent-user evaluation;\ngraded deliverables stay here.",
    ),
    (
        "The instruments",
        "TRAIL (Patronus AI, arXiv:2505.08638) -\n20-class error judge.\n"
        "MAST-14 (arXiv:2503.13657) -\n14 failure modes. Supporting evidence only.",
    ),
    (
        "The evidence base",
        "5,196 gated sims (2,344 GLM + 2,852 grok)\n148-trace controlled judge experiment\n"
        "33,889 MAST annotation targets\naggregates only.",
    ),
]
cx = M
for t, d in cards:
    rect(s, cx, 3.25, 3.94, 1.78, CARD_DARK, line=LINE_DARK, radius=0.06)
    add_text(s, cx + 0.24, 3.47, 3.46, 0.3, para(t, size=14, bold=True, color=ACCENT))
    add_text(s, cx + 0.24, 3.82, 3.46, 1.1, para(d, size=12, color=MUT_DARK, ls=1.16))
    cx += 4.145
rect(s, M, 5.35, CW, 0.52, CARD_DARK, line=LINE_DARK, radius=0.14)
add_text(
    s,
    M + 0.3,
    5.35,
    CW - 0.6,
    0.52,
    para(
        runs=[
            ("TEAM - ", dict(bold=True, color=ACCENT)),
            (
                "Andrei Mihai VISALON  ·  Antonio LIPAN  ·  Victor MURA  ·  Natalia MOROZ",
                dict(color=ON_DARK),
            ),
        ],
        size=14,
    ),
    anchor=MSO_ANCHOR.MIDDLE,
)
rect(s, M, 6.02, CW, 0.78, CARD_DARK, line=LINE_DARK, radius=0.1)
add_text(
    s,
    M + 0.3,
    6.02,
    CW - 0.6,
    0.78,
    para(
        runs=[
            (
                "PART 1 (opens) - Andrei Mihai VISALON + Antonio LIPAN",
                dict(bold=True, color=ON_DARK),
            ),
            ("     |     ", dict(color=LINE_DARK)),
            ("PART 2 - Victor MURA + Natalia MOROZ", dict(bold=True, color=ON_DARK)),
        ],
        size=13.5,
    ),
    anchor=MSO_ANCHOR.MIDDLE,
)
add_text(
    s,
    M,
    6.98,
    CW,
    0.28,
    para(
        "Findings F1-F8 intermingled - every non-tau2 slide maps back to a tau2 condition",
        size=12,
        color=MUT_DARK,
    ),
)
notes(
    s,
    "Sources: DECISION.md §11 (3-in-1 blueprint, owner decision 2026-11-02) and §1 "
    "(verdict table). Evidence counts: tau2-bench/RESULTS.md:29 (2,344 GLM sims) and "
    ":187 (2,852 grok sims); mastscope/RESULTS.md:18,85 (33,889 annotation targets). "
    "Presenter split fixed for this presentation: Part 1 = Andrei Mihai VISALON + "
    "Antonio LIPAN, Part 2 = Victor MURA + Natalia MOROZ.",
)

# ================= SLIDE 2 — the dual-control problem (P1) =================
s = slide()
header(
    s,
    "MOTIVATION · WHY THIS BENCHMARK",
    "The dual-control problem",
    "P1",
    page=2,
    source="Sources: DECISION.md §2 (council reasoning) · research-sota dossiers (all three lanes)",
)
kv_rows(
    s,
    M,
    1.8,
    7.0,
    [
        (
            "Agents and users share one state",
            "tau2-bench scores BOTH sides of the interaction: database writes by the agent "
            "AND user-side actions (pay, apply coupon) that only the simulated user can take.",
        ),
        (
            "Half the state is invisible to the scorer",
            # the line break keeps 'user-side' whole (renderers split words at a hyphen)
            "A run can look perfect on the agent DB while never steering the user to the\n"
            "user-side write - a measured failure signature on our custom domain (F2).",
        ),
        (
            "The evaluator is part of the benchmark",
            "A literal-substring CommunicateEvaluator decides pass/fail on messaging; "
            "auditing it is a first-class contribution, not a side quest (F1, F5).",
        ),
        (
            "One asset, zero private content",
            "Unlike the other two lanes, every teammate can run and demo the whole\n"
            "tau2-bench stack - which is why the council anchored here.",
        ),
    ],
    lead_size=16,
    desc_size=13.5,
    gap=0.3,
)
rect(s, 7.85, 1.8, 4.93, 4.75, CARD, radius=0.05)
add_text(
    s, 8.15, 2.02, 4.35, 0.3, para("The instrument landscape", size=14.5, bold=True, color=PRIMARY)
)
kv_rows(
    s,
    8.15,
    2.45,
    4.35,
    [
        (
            "tau2-bench (anchor)",
            "Sierra Research dual-control harness, MIT license;\neach of our sweeps covers "
            "8 domains,\ncustom e-commerce included.\nGO - winner of the council vote "
            "(DECISION.md §1).",
        ),
        (
            "TRAIL (supporting)",
            "Patronus AI 20-class error taxonomy + judge over agent traces; we reuse its "
            "public 148-trace gold set.",
        ),
        (
            "MAST-14 (supporting)",
            "14 failure modes over real agent sessions; we quote published aggregates only "
            "(privacy floor, Condition 13).",
        ),
    ],
    lead_size=13,
    desc_size=12,
    gap=0.18,
    lead_color=TEXT,
)
rect(s, 8.15, 5.72, 4.35, 0.62, ACC_TINT, radius=0.12)
add_text(
    s,
    8.35,
    5.72,
    3.95,
    0.62,
    para(
        "All three instruments audit the same thing:\nthe agent's evaluation.",
        size=12,
        bold=True,
        color=ACC_INK,
        ls=1.1,
    ),
    anchor=MSO_ANCHOR.MIDDLE,
)
notes(
    s,
    "Sources: DECISION.md §1-§2 (verdict + council reasoning; zero-private-content "
    "argument), tau2-bench/RESULTS.md:66 (dual-control signature, finding F2). "
    "Instrument landscape: per-lane research-sota.md dossiers cited in DECISION.md §5. "
    "Presenter: Part 1 (Andrei Mihai VISALON + Antonio LIPAN).",
)

# ================= SLIDE 3 — tau2 reproduced, gated (P1) =================
s = slide()
header(
    s,
    "THE ANCHOR LANE · REPRODUCTION",
    "tau2-bench reproduced end-to-end, gated green",
    "P1",
    page=3,
    source="Source: tau2-bench/RESULTS.md §1 (lines 16-25), "
    "§7.1 (lines 110-119), :29, :112, :187; gates :100, :189",
)
stat_card(
    s,
    M,
    1.72,
    3.94,
    1.28,
    "2,344",
    "GLM-5.3 agent sims - harness v1.0.1, 8\u00a0domains, k=4, seed 300",
    vsize=25,
)
stat_card(
    s,
    M + 4.145,
    1.72,
    3.94,
    1.28,
    "2,852",
    "grok-4.7 agent sims - harness v2.0.0, 8\u00a0domains, k=4 (5,196 total)",
    vsize=25,
)
stat_card(
    s,
    M + 8.29,
    1.72,
    3.94,
    1.28,
    "93 + 176 PASS",
    "verify_fullrun.py gates, both exit 0, 0 FAIL - last line VERIFY OK (covers both batches)",
    vcolor=ACC_DEEP,
    vsize=25,
)
rows = [
    ("Domain", "GLM v1.0.1 pass^4", "grok v2.0.0 pass^4"),
    ("airline", "0.86", "0.60"),
    ("retail", "0.7281", "0.5789"),
    ("telecom", "0.8421", "0.5351"),
    ("banking_knowledge", "0.1649", "0.0825"),
    ("custom e-commerce", "0.5714 (ecommerce2)", "0.7857 (ecommerce3)"),
    ("intake", "- (not in v1.0.1)", "0.195"),
]
gt = s.shapes.add_table(7, 3, Inches(M), Inches(3.28), Inches(7.1), Inches(3.15)).table
gt.first_row = True
gt.horz_banding = False
for i, wd in enumerate([2.7, 2.2, 2.2]):
    gt.columns[i].width = Inches(wd)
for ri, row in enumerate(rows):
    gt.rows[ri].height = Inches(0.45)
    for ci, val in enumerate(row):
        c = gt.cell(ri, ci)
        if ri == 0:
            set_cell(c, val, size=12, bold=True, color=BG_LIGHT, fill=PRIMARY)
        else:
            hi = row[0] == "custom e-commerce"
            set_cell(
                c,
                val,
                size=12,
                bold=ci == 0,
                color=ACC_INK if hi and ci == 0 else (PRIMARY if ci == 0 else TEXT),
                fill=ACC_TINT if hi else (BG_LIGHT if ri % 2 == 1 else CARD),
                align=PP_ALIGN.LEFT if ci == 0 else PP_ALIGN.CENTER,
            )
add_text(
    s,
    M,
    6.55,
    7.1,
    0.5,
    para(
        "pass^k = unbiased estimator C(s,k)/C(n,k), averaged over tasks (harness metric)",
        size=12,
        color=BODY,
    ),
)
rect(s, 7.85, 3.28, 4.93, 3.15, CARD, radius=0.05)
add_text(
    s,
    8.15,
    3.5,
    4.35,
    0.3,
    para("Read the table with its confound", size=14.5, bold=True, color=ACC_DEEP),
)
yy = 3.9
_b_confound = (
    "Rows mix two harness versions (v1.0.1 vs v2.0.0) - the confound is admitted in the "
    "source file and banned by our Condition 3: one version per comparison, ever."
)
_b_custom = (
    "The custom-domain row is the team's own rule set (momentstudio-derived): ecommerce2 "
    "on v1.0.1, its v2.0.0 port ecommerce3 - grok clears every coupon/VAT family GLM "
    "dropped, 0.5714 to 0.7857."
)
for txt in [
    _b_confound,
    _b_custom,
    "Same-version cross-model rerun with bootstrap CIs lands in weeks 3-4 (WP1).",
]:
    yy += bullet(s, 8.15, yy, 4.35, txt, size=12, ls=1.12, hh=0) + 0.1
notes(
    s,
    "Source: tau2-bench/RESULTS.md - GLM headline table §1 (lines 16-25; 2,344 sims at "
    "line 29), grok headline table §7.1 (lines 110-119; ecommerce3 0.7857 at line 112, "
    "2,852 sims at line 121/187), gate receipts at :100 (93 PASS / 0 FAIL, v1.0.1 batch) "
    "and :189 (176 PASS / 0 FAIL, covers BOTH batches), version-confound caveat at "
    ":123-136. Presenter: Part 1.",
)

# ================= SLIDE 4 — judge validity #1: substring artifact (P2) =================
s = slide()
header(
    s,
    "JUDGE VALIDITY I · THE SUBSTRING ARTIFACT",
    "Perfect actions, failed runs - the scorer's fault",
    "P2",
    page=4,
    source="Source: tau2-bench/RESULTS.md:51-64 (GLM 13/14), :140-148 (grok 12/12) - finding F1",
)
stat_card(
    s,
    M,
    1.78,
    3.94,
    1.42,
    "13 / 14",
    "GLM-5.3 failing units that are pure COMMUNICATE-substring misses (custom domain)",
    vsize=25,
)
stat_card(
    s,
    M + 4.145,
    1.78,
    3.94,
    1.42,
    "12 / 12",
    "grok-4.7 failing units - identical taxonomy, deterministic per task",
    vsize=25,
)
stat_card(
    s,
    M + 8.29,
    1.78,
    3.94,
    1.42,
    "0 wrong writes",
    "zero failed write-action checks on either model; DB correct on all 13 + 12 "
    "substring misses (GLM's 14th failure is user-simulator drift)",
    vcolor=ACC_DEEP,
    vsize=25,
)
kv_rows(
    s,
    M,
    3.45,
    7.0,
    [
        (
            "What the scorer does",
            "v2.0.0's CommunicateEvaluator (communicate_scoring=substring, pinned in our "
            "run) compares the agent's message to the expected output as a literal "
            "substring - wording the user would happily accept still fails.",
        ),
        (
            "What we measured",
            "Both models hold a perfect action policy against the store's rules on this "
            "domain; measured pass^4 is dominated by substring luck, not rule reasoning. "
            "The cross-model delta is entirely in communicate wording.",
        ),
        (
            "What is owed before we quote it",
            "Today the finding generalizes from one self-authored domain (n=1). Condition 2: "
            "the autopsy runs on the SHIPPED airline domain - the only shipped domain "
            "whose tasks (50 of 50) are scored on [DB, COMMUNICATE] - before any "
            "benchmark-validity claim.",
        ),
    ],
    lead_size=14.5,
    desc_size=12,
    gap=0.2,
)
rect(s, 7.85, 3.45, 4.93, 2.9, CARD, radius=0.05)
add_text(s, 8.15, 3.67, 4.35, 0.3, para("Why it matters", size=14.5, bold=True, color=PRIMARY))
yy = 4.1
_b_semantic = (
    "Sierra shipped a semantic scorer in v2.0.0 - our A/B quantifies what that fix was worth "
    "(WP4, v2.0.0 flag)."
)
for txt in [
    "A benchmark that fails correct agents on phrasing measures the evaluator, not the agent.",
    _b_semantic,
    "Demo beat: this slide plus slides 6-7 run fully offline - no key needed at defense time.",
]:
    yy += bullet(s, 8.15, yy, 4.35, txt, size=12, ls=1.15, hh=0) + 0.15
notes(
    s,
    "Source: tau2-bench/RESULTS.md:51-64 (GLM custom-domain autopsy, 13/14 failing units) "
    "and :140-148 (grok analyze_failures3.py over 56 ecommerce3 sims: 44 pass, 12 fail, "
    "all 12 substring misses, db_match=True, zero failed action checks). GLM detail: 0 "
    "failed write-action checks over all 56 units; DB matched on 13 of the 14 failing "
    "units - the 14th (coupon_task_2, trial 1) is user-simulator drift, not a wrong "
    "write (RESULTS.md §3, Finding 1). Condition 2 and the airline fact (50 of 50 "
    "tasks use [DB, COMMUNICATE]; retail 0/114): DECISION.md §4 and research-sota.md "
    "§1.4 (line 62). Not on the slide: RESULTS.md §9 adds a third agent model "
    "(nemotron-3-ultra, 56 sims, not enrolled in the offline gate) with the same shape - "
    "16/16 failures carry a substring miss, 0 failed action checks, DB matched 15/16. "
    "Presenter: Part 2 (Victor MURA + Natalia MOROZ).",
)

# ================= SLIDE 5 — TRAIL as an instrument (P2) =================
s = slide()
header(
    s,
    "SUPPORTING LANE · TRAIL",
    "TRAIL: low agreement, loud noise floor",
    "P2",
    page=5,
    source="Sources: trail/RESULTS.md §1 (lines 31-37) · DECISION.md §10.1 (cross-model agreement)",
)
# captions set one phrase per line: in a 183 pt line the renderers split
# 'glm-5.3', 'single-model' and 'full-overlap' at their hyphens otherwise
stat_row4(
    s,
    1.78,
    1.6,
    [
        (
            "148",
            "public gold traces:\n117 GAIA + 31 SWE -\nthe benchmark half\nanyone can touch",
            PRIMARY,
        ),
        (
            "0.0905",
            "union-148 joint accuracy of the\npaper-style flat judge\n(glm-5.3 / nemotron mix)",
            PRIMARY,
        ),
        (
            "2.1x",
            "annotator noise floor:\nsingle-model location acc\n0.4419 (glm-5.3, n=33) vs\n"
            "0.2064 (nemotron, n=147)",
            ACC_DEEP,
        ),
        (
            "0.4517",
            "mean Jaccard, glm vs grok\nfull-overlap labels\n(n=206 same-hash pairs)",
            PRIMARY,
        ),
    ],
)
kv_rows(
    s,
    M,
    3.6,
    7.0,
    [
        (
            "Gold agreement is the ceiling, not the floor",
            "weighted F1 0.3683, location acc 0.2472, joint acc 0.0905 across the 148 "
            "released traces - judging agent failures is genuinely hard, even for "
            "frontier models.",
        ),
        (
            "Single-annotator labels are evidence, not truth",
            "Same-task location accuracy differs 2.1x between frontier annotators,\nand "
            "several cross-model kappa values are negative -\nwhich is why our semester "
            "plan adds a 2-annotator human audit (Condition 5).",
        ),
        (
            "How we use it",
            "The public gold set is our judge-validity testbed (slides 6-8): a controlled "
            "chunked-judge experiment on the same 148 traces.\nThe private corpus half is "
            "quoted as published aggregates only.",
        ),
    ],
    lead_size=14.5,
    desc_size=12,
    gap=0.2,
)
rect(s, 7.85, 3.6, 4.93, 3.15, CARD, radius=0.05)
add_text(s, 8.15, 3.82, 4.35, 0.3, para("TRAIL in one line", size=14.5, bold=True, color=PRIMARY))
add_text(
    s,
    8.15,
    4.22,
    4.35,
    0.8,
    para(
        "A 20-class error taxonomy + LLM judge for agent traces (Patronus AI, "
        "arXiv:2505.08638). Fallback lane for the course - gated public-repo leg only.",
        size=12,
        color=TEXT,
        ls=1.18,
    ),
)
hairline(s, 8.15, 5.12, 4.35)
yy = 5.32
for txt in [
    "Fell back honestly: its corpus half is private journals\n(no teammate access).",
    "Every TRAIL number on these slides is either the public gold set or a published aggregate.",
]:
    yy += bullet(s, 8.15, yy, 4.35, txt, size=12, ls=1.12, hh=0) + 0.18
notes(
    s,
    "Source: trail/RESULTS.md §1 (lines 31-37): union-148 weighted F1 0.3683 / location "
    "0.2472 / joint 0.0905; single-model glm-5.3 (n=33) 0.3953/0.4419/0.1251 and "
    "nemotron-ultra (n=147) 0.3537/0.2064/0.0709. Cross-model Jaccard 0.4517 / exact-set "
    "0.2573 (n=206): DECISION.md §10.1, receipts in INTEGRITY.md §5b. Negative kappas: "
    "trail/RESULTS.md:129-131. Presenter: Part 2.",
)

# ================= SLIDE 6 — judge validity #2: controlled (P1) =================
s = slide()
header(
    s,
    "JUDGE VALIDITY II · CHUNKED JUDGING, CONTROLLED",
    "~90% of the lift is the model;\nlocation is the architecture",
    "P1",
    page=6,
    source="Source: trail/fullrun_hierarchical_judge.md "
    "§2-§3 (table lines 81-83; effects lines 103-104, 125)",
)
rows = [
    ("Judge configuration", "Model", "wF1", "Location", "Joint"),
    ("Flat (paper artifact)", "glm-5.3 / nemotron mix", "0.3683", "0.2472", "0.0905"),
    ("Flat control - paper prompt + flat capping", "grok-4.7 xhigh", "0.4920", "0.3858", "0.2065"),
    ("Hierarchical - windows, votes, reconcile", "grok-4.7 xhigh", "0.4489", "0.5406", "0.2190"),
]
gt = s.shapes.add_table(4, 5, Inches(M), Inches(1.85), Inches(CW), Inches(1.95)).table
gt.first_row = True
gt.horz_banding = False
for i, wd in enumerate([4.63, 3.0, 1.53, 1.53, 1.53]):
    gt.columns[i].width = Inches(wd)
for ri, row in enumerate(rows):
    gt.rows[ri].height = Inches(0.48)
    for ci, val in enumerate(row):
        c = gt.cell(ri, ci)
        if ri == 0:
            set_cell(
                c,
                val,
                size=12.5,
                bold=True,
                color=BG_LIGHT,
                fill=PRIMARY,
                align=PP_ALIGN.LEFT if ci < 2 else PP_ALIGN.CENTER,
            )
        else:
            is_hier = ri == 3
            set_cell(
                c,
                val,
                size=12.5,
                bold=(ci == 0 or ci == 4),
                color=ACC_INK if is_hier and ci in (3, 4) else TEXT,
                fill=ACC_TINT if is_hier else (BG_LIGHT if ri % 2 == 1 else CARD),
                align=PP_ALIGN.LEFT if ci < 2 else PP_ALIGN.CENTER,
            )
stat_card(
    s,
    M,
    4.05,
    3.94,
    1.35,
    "0.0905 → 0.2190",
    "headline joint-accuracy lift over the paper flat artifact (148-trace gold set)",
    vsize=19,
)
stat_card(
    s,
    M + 4.145,
    4.05,
    3.94,
    1.35,
    "~90% model",
    "the same-model flat control alone gives 0.1160 of the 0.1285 lift; "
    "the architecture's residual is +0.0125 (Wilcoxon p=0.80, n=148)",
    vcolor=ACC_DEEP,
    vsize=19,
)
stat_card(
    s,
    M + 8.29,
    4.05,
    3.94,
    1.35,
    "+0.155 location",
    "0.3858 to 0.5406, +40% relative - significant, Wilcoxon p=1.1e-08 (better on 65 / worse on 9)",
    vsize=19,
)
rect(s, M, 5.62, CW, 0.95, ACC_TINT, radius=0.1)
add_text(
    s,
    M + 0.3,
    5.62,
    CW - 0.6,
    0.95,
    para(
        runs=[
            ("House rule (Condition 11): ", dict(bold=True, color=ACC_INK)),
            (
                "this table is never quoted without its same-model control adjacent. "
                "The chunking claim is about WHERE the error is - not that it fixes "
                "category agreement.",
                dict(),
            ),
        ],
        size=13,
        ls=1.15,
    ),
    anchor=MSO_ANCHOR.MIDDLE,
)
notes(
    s,
    "Source: trail/fullrun_hierarchical_judge.md - three-row table at lines 81-83 "
    "(wF1 / location / joint: 0.3683/0.2472/0.0905, 0.4920/0.3858/0.2065, "
    "0.4489/0.5406/0.2190), effects at lines 103-104 (location +0.1547, p=1.1e-08, "
    "65/9; joint +0.0125, p=0.80, 40/25). Model share of the lift, from the table: "
    "(0.2065 - 0.0905) / (0.2190 - 0.0905) = 0.1160 / 0.1285 = 90.3% of the absolute "
    "gain. The source text (line 125) and DECISION.md (Condition 11, finding F5) say "
    "~93%, which matches the same split on a multiplicative scale: joint accuracy "
    "goes x2.2818 with the model alone and x2.4199 in total, and ln(2.2818) / "
    "ln(2.4199) = 93.3%. Both read the same three numbers; the slide states the plain "
    "share of the gain. Public gold set: repo/benchmarking/data/{GAIA,SWE Bench}. "
    "Condition 11: DECISION.md §4. Presenter: Part 1.",
)

# ================= SLIDE 7 — why location improves (P1) =================
s = slide()
header(
    s,
    "JUDGE VALIDITY II · MECHANISM",
    "Windows, votes, reconcile -\nand why errors land in the right span",
    "P1",
    page=7,
    source="Source: trail/fullrun_hierarchical_judge.md §2-§3 (design + lines 90, 130-137)",
)
boxes = [
    (
        "Trace",
        "one agent trace, up to megabytes - flat judging caps it at a budget of 160K characters",
    ),
    ("Windows", "chunk into units; window payloads keep near-full unit text (12K/unit cap)"),
    ("Votes", "each window votes on error class + span id, constrained to spans it actually saw"),
    ("Reconcile", "merge votes across windows; drop only 13% of candidates"),
]
bx, by, bw, bh, gap = M, 1.85, 2.78, 1.62, 0.37
for i, (t, d) in enumerate(boxes):
    last = i == len(boxes) - 1
    rect(s, bx, by, bw, bh, ACCENT if last else CARD, radius=0.09)
    add_text(
        s,
        bx + 0.18,
        by + 0.18,
        bw - 0.36,
        0.32,
        para(t, size=15, bold=True, color=BG_DARK if last else PRIMARY),
    )
    add_text(
        s,
        bx + 0.18,
        by + 0.56,
        bw - 0.36,
        0.98,
        para(d, size=12, color=RGBColor.from_string("3A2E10") if last else BODY, ls=1.14),
    )
    if not last:
        rect(
            s,
            bx + bw + 0.03,
            by + bh / 2 - 0.13,
            gap - 0.06,
            0.26,
            PRIM_LT,
            shape=MSO_SHAPE.RIGHT_ARROW,
        )
    bx += bw + gap
stat_card(
    s,
    M,
    3.75,
    3.94,
    1.32,
    "0.3858 → 0.5406",
    "location accuracy, flat control vs hierarchical (same model, same 148 traces)",
    vsize=19,
)
stat_card(
    s,
    M + 4.145,
    3.75,
    3.94,
    1.32,
    "SWE: 0.0000 → 0.0308",
    # no-break space: the number keeps its unit
    "the only configuration with non-zero SWE joint accuracy; SWE "
    "traces are the largest (median 1.58\u00a0MB) and die worst under flat capping",
    vcolor=ACC_DEEP,
    vsize=19,
)
stat_card(
    s,
    M + 8.29,
    3.75,
    3.94,
    1.32,
    "p = 1.1e-08",
    "Wilcoxon on the location effect - better on 65 traces, worse on 9",
    vsize=19,
)
rect(s, M, 5.32, CW, 1.3, CARD, radius=0.06)
add_text(
    s,
    M + 0.3,
    5.5,
    CW - 0.6,
    0.3,
    para("The mechanism, in one sentence", size=14, bold=True, color=PRIMARY),
)
add_text(
    s,
    M + 0.3,
    5.86,
    CW - 0.6,
    0.68,
    para(
        "Every window error is mechanically constrained to a span id actually shown in "
        "that window, and windows carry near-full unit text instead of a truncated "
        "budget - so the judge points at the right place in the trace even when it "
        "argues about the class label.",
        size=12.5,
        color=TEXT,
        ls=1.18,
    ),
)
notes(
    s,
    "Source: trail/fullrun_hierarchical_judge.md - design §1 (windows -> votes -> "
    "reconcile; 12,000 chars/unit cap vs the 160,000-char flat budget, line 73 - both "
    "are character budgets, not tokens), SWE split at line 90 (0.3057/0.0086/"
    "0.0000 vs 0.3888/0.0998/0.0000 vs 0.4018/0.1743/0.0308; SWE median 1.58 MB), "
    "effects at lines 130-137 (+0.155 location, p=1.1e-08, 65/9; span-id constraint). "
    "Reconciliation drop rate 13%: same file §3. Presenter: Part 1.",
)

# ================= SLIDE 8 — the price (P2) =================
s = slide()
header(
    s,
    "JUDGE VALIDITY II · THE PRICE",
    "Chunked judging costs precision and tokens",
    "P2",
    page=8,
    source="Source: trail/fullrun_hierarchical_judge.md §3 (findings 3-4; effects lines 103-107)",
)
stat_card(
    s,
    M,
    1.8,
    3.94,
    1.35,
    "0.4920 → 0.4489",
    "weighted F1, flat control vs hierarchical - chunking trades category precision for location",
    vsize=20,
)
stat_card(
    s,
    M + 4.145,
    1.8,
    3.94,
    1.35,
    "7.08 vs 5.68",
    "predicted errors per trace vs gold - systematic over-prediction",
    vcolor=ACC_DEEP,
    vsize=20,
)
stat_card(
    s,
    M + 8.29,
    1.8,
    3.94,
    1.35,
    "1.62x tokens",
    "68.7K vs 42.5K tokens/trace, and 2.93 calls/trace vs 1 - the architecture is not free",
    vsize=20,
)
kv_rows(
    s,
    M,
    3.45,
    7.0,
    [
        (
            "Macro-F1 is 0.391 - with no same-model baseline",
            "The only flat macro-F1 on record is 0.297, from the glm/nemotron artifact - "
            "a different model, so that gap is not evidence for chunking (Condition 11).",
        ),
        (
            "When chunking is worth it",
            "When you need WHERE the failure is (debugging, triage, span-level feedback) "
            "and can afford the tokens; flat judging remains the cheaper instrument for "
            "aggregate class rates.",
        ),
        (
            "How we ship it",
            "Package the figures with the control adjacent (Condition 11) and reproduce "
            "the flat control on the public gold set over a $0 model-substituted path "
            "(WP5, ~2.0 pw).",
        ),
    ],
    lead_size=14.5,
    desc_size=12,
    gap=0.2,
)
rect(s, 7.85, 3.45, 4.93, 2.8, CARD, radius=0.05)
add_text(
    s, 8.15, 3.67, 4.35, 0.3, para("The one-line summary", size=14.5, bold=True, color=PRIMARY)
)
add_text(
    s,
    8.15,
    4.12,
    4.35,
    1.9,
    para(
        # 14 pt, broken by hand: at this width the free wrap leaves lines at 97-99%
        "Finding F5: chunked judging fixes LOCATION,\nnot category agreement; ~90% of the "
        "joint\ngain is the model. It is quotable only with\nthe control attached - that "
        "discipline is why\nslide 6 shows all three rows, always.",
        size=14,
        color=TEXT,
        ls=1.3,
    ),
)
notes(
    s,
    "Source: trail/fullrun_hierarchical_judge.md §3 - wF1 0.4920 -> 0.4489, predicted "
    "7.08 vs 5.68 errors/trace; the false positives are heaviest in Tool Output "
    "Misinterpretation (73), Language-only (68) and Instruction Non-compliance (55) - "
    "say these three when presenting the middle card, which no longer lists them; "
    "reconciliation drops only 13%, 1.62x tokens (68.7K vs 42.5K); effects table lines "
    "103-107. Macro-F1 (line 111): hierarchical 0.391 vs 0.297 for the flat glm/ultra "
    "artifact - no macro-F1 is recorded for the same-model flat control, so this pair "
    "mixes model and architecture. F5 status + Condition 11: DECISION.md §10.3, "
    "§4; F5 is worded there with ~93% for the model share, the multiplicative-scale "
    "figure, and the summary card uses the plain share of the gain, 90.3% (see the "
    "notes of slide 6). Presenter: Part 2.",
)

# ================= SLIDE 9 — contributions: version 1 built (P2) =================
s = slide()
header(
    s,
    "THE SEMESTER'S BUILD · STATUS",
    "Two measured gaps, two contributions - v1 built",
    "P2",
    page=9,
    source="Sources: DECISION.md §3-§4 · tau2-bench/RESULTS.md:66 (F2) · "
    "tau2-bench/poc/ecommerce4/README.md · AI_USAGE.md row 17",
)
cards = [
    (
        "Gap 1 - novelty (measured)",
        "The inherited estate is 14 hand-written custom tasks derived from our own "
        "momentstudio codebase - the council ruled they do not clear the novelty bar "
        "as a semester contribution.",
        "Contribution I - the generator (v1 built)",
        "taskgen: {f_init, f_sol, f_assert} coupon/VAT/returns issues, 14 in 5\u00a0groups; "
        "120 generated tasks, each proven solvable before it is written; the harness's "
        "own validation passes 728/728 (Condition 1).",
    ),
    (
        "Gap 2 - dual-control (measured)",
        "On ecommerce_poc all 3 failing units fail the same way: the agent never guides "
        "the user to the user-side write (update_saved_address, update_saved_vat_id) - "
        "the dual-control signature failure (F2, RESULTS.md:66).",
        "Contribution II - shopper-app tools (v1 built)",
        "8 customer-side tools on the shopping app's own database (apply coupon in cart, "
        "pay VAT difference, scan receipt, open return portal); 113 of the 120 tasks "
        "need the customer to act - true dual control.",
    ),
]
cx = M
for g_title, g_desc, c_title, c_desc in cards:
    rect(s, cx, 1.85, 5.98, 2.15, CARD, radius=0.05)
    add_text(s, cx + 0.3, 2.07, 5.38, 0.3, para(g_title, size=14.5, bold=True, color=ACC_DEEP))
    add_text(s, cx + 0.3, 2.45, 5.38, 1.4, para(g_desc, size=13, color=TEXT, ls=1.2))
    # the arrow sits centred under its gap card, pointing at the contribution
    rect(s, cx + (5.98 - 0.34) / 2, 4.15, 0.34, 0.34, PRIM_LT, shape=MSO_SHAPE.DOWN_ARROW)
    rect(s, cx, 4.62, 5.98, 1.75, ACC_TINT, radius=0.05)
    add_text(s, cx + 0.3, 4.82, 5.38, 0.3, para(c_title, size=14.5, bold=True, color=ACC_DEEP))
    add_text(s, cx + 0.3, 5.2, 5.38, 1.05, para(c_desc, size=12.5, color=TEXT, ls=1.18))
    cx += 6.25
rect(s, M, 6.55, CW, 0.4, CARD, radius=0.2)
add_text(
    s,
    M + 0.3,
    6.55,
    CW - 0.6,
    0.4,
    para(
        runs=[
            ("Disclosure: ", dict(bold=True, color=ACC_INK)),
            (
                "version 1 of both was written by an AI workflow at the owner's request "
                "(AI_USAGE.md row 17); no model has run on it yet.",
                dict(color=TEXT),
            ),
        ],
        size=12,
    ),
    anchor=MSO_ANCHOR.MIDDLE,
)
notes(
    s,
    "Sources: DECISION.md §2 (novelty-critic adjudication -> Condition 1), §3 weeks "
    "5-8 (generator + shopper-app tools), tau2-bench/RESULTS.md:66 (dual-control "
    "signature failure on ecommerce_poc, finding F2), provenance §6 (momentstudio "
    "derivation disclosure). Status: version 1 of both exists since 2026-12-05 - "
    "taskgen/ and tau2-bench/poc/ecommerce4/ (README there: 14 issues in 5 groups, 120 "
    "tasks, 728/728 harness checks on v2.0.0 @ cc1df47; 11 agent tools, 8 customer "
    "tools, 113 of 120 tasks need the customer to act). It was written by an AI "
    "workflow at the owner's request (AI_USAGE.md row 17) - say so; never present it "
    "as hand-written by the team. Open: no model has run on it, so no calibration; "
    "the pilot (Condition 4, slide 14) and the human audit (Condition 5). Presenter: "
    "Part 2.",
)

# ================= SLIDE 10 — generator design (P1) =================
s = slide()
header(
    s,
    "CONTRIBUTION I · GENERATOR (VERSION 1, BUILT)",
    "Three functions, five checks, 120 validated tasks",
    "P1",
    page=10,
    source="Sources: DECISION.md §3 weeks 5-6 + Condition 1 · tau2-bench/poc/ecommerce4/"
    "README.md · telecom manager.py:197 pattern",
)
# 12 pt, one phrase per line (the free wrap leaves 99% lines in this 249 pt frame)
trio = [
    (
        "f_init",
        "setup calls that compose one customer's\nworld - orders, invoices, coupon "
        "wallet, cart,\npaper receipt; at most one issue per group\n(14 in 5 groups)",
    ),
    (
        "f_sol",
        "the reference solution: the state-changing\ncalls that resolve each issue, "
        "split\nbetween the agent (11 tools) and\nthe customer (8 tools)",
    ),
    (
        "f_assert",
        "assertions on the final state of both\ndatabases; the reward is DB + "
        "assertions,\nnever the agent's wording - no room\nfor the F1 artifact",
    ),
]
cx = M
for t, d in trio:
    rect(s, cx, 1.85, 3.94, 1.85, CARD, radius=0.06)
    add_text(s, cx + 0.24, 2.07, 3.46, 0.35, para(t, size=17, bold=True, color=PRIMARY, font=MONO))
    add_text(s, cx + 0.24, 2.52, 3.46, 1.05, para(d, size=12, color=BODY, ls=1.16))
    cx += 4.145
rect(s, M, 3.95, 7.1, 2.7, CARD, radius=0.05)
add_text(
    s,
    M + 0.3,
    4.15,
    6.5,
    0.3,
    para("Automatic solvability verification - built in", size=14.5, bold=True, color=PRIMARY),
)
yy = 4.55
_b_solvable = (
    "A task is written only after its replay passes five checks: broken before, no "
    "prefix fix, fixed after (the harness's own), no spare step, every issue present."
)
_b_fullcheck = (
    "Pinned harness (v2.0.0 @ cc1df47): 728/728 checks - evaluator 1.0 on each "
    "reference, 0.0 on the empty run, a full orchestrated replay, a negative control."
)
_b_datebug = (
    "Fixes an authoring bug we inherited: today's date is now a field of the store "
    "database, so the date anchor (RESULTS.md:62) cannot drift."
)
for txt in [
    _b_solvable,
    _b_fullcheck,
    _b_datebug,
]:
    yy += bullet(s, M + 0.3, yy, 6.5, txt, size=12, ls=1.15, hh=0) + 0.16
rect(s, 7.85, 3.95, 4.93, 2.7, ACC_TINT, radius=0.05)
add_text(
    s, 8.15, 4.15, 4.35, 0.3, para("Why coupon/VAT/returns", size=14.5, bold=True, color=ACC_DEEP)
)
add_text(
    s,
    8.15,
    4.55,
    4.35,
    1.7,
    para(
        "grep-verified: the shipped retail policy and tools contain zero matches for "
        "coupon / VAT / tax - the interactions (stacking exclusivity, reverse charge, "
        "cross-border thresholds) are genuinely uncovered rule space. Composition is the "
        "difficulty knob: 1-5 issues, 674\u00a0combinations, 120 committed.",
        size=12,
        color=TEXT,
        ls=1.2,
    ),
)
notes(
    s,
    "Sources: DECISION.md §3 weeks 5-6 and Condition 1 ({f_init, f_sol, f_assert} + "
    "solvability verification + >=100 tasks past full validation), pattern reference "
    "src/tau2/domains/telecom/tasks/manager.py:197 (verify_task: broken before, no "
    "prefix fix, fixed after), current-date anchor bug at RESULTS.md:62, coupon/VAT "
    "grep verification at research-sota.md:172. Version 1 (taskgen/, 2026-12-05): "
    "tau2-bench/poc/ecommerce4/README.md - 14 issues in 5 groups, 674 combinations, "
    "120 tasks at seed 20261205 (14/27/27/26/26 over 1-5 issues); receipts 720/720 "
    "per-task checks (setup, solvability, evaluator 1.0, empty 0.0, engine parity, "
    "orchestrated run) + 8 set checks = 728/728 on v2.0.0 @ cc1df47, and the repository "
    "gate at 100% coverage. Written by an AI workflow at the owner's request (AI_USAGE.md "
    "row 17). Not calibrated: no model has run on it. Presenter: Part 1.",
)

# ================= SLIDE 11 — cross-examination I: the join (P1) =================
s = slide()
header(
    s,
    "CROSS-EXAMINATION I · MAST × TRAIL",
    "Same failing sessions, private catchments",
    "P1",
    page=11,
    source="Sources: corpus/CROSS_TAXONOMY.md:69-86 "
    "(join), :132 and :174 (associations) · HARNESS_INSIGHTS.md §4",
)
# the same four-card grid and headline size as slides 5 and 12
stat_row4(
    s,
    1.8,
    1.6,
    [
        (
            "60.3%",
            "both-flagged: 519 of 861 enriched sessions carry ≥1 MAST mode AND ≥1 TRAIL class",
            ACC_DEEP,
        ),
        (
            "kappa 0.333",
            "Cohen's kappa between\nthe two instruments on\nsession-level flag/no-flag",
            PRIMARY,
        ),
        (
            "lift 3.21",
            "MAST 1.5 Unaware of\nTermination × TRAIL\nResource Abuse: 56 of 108\n"
            "sessions, OR 8.69, q = 1.4e-18",
            PRIMARY,
        ),
        (
            "N=861",
            "enriched join sample -\naggregates only, n<5 suppressed\n(Condition 13)",
            PRIMARY,
        ),
    ],
)
rect(s, M, 3.6, 5.98, 2.95, CARD, radius=0.05)
add_text(s, M + 0.3, 3.82, 5.38, 0.3, para("The 2x2, in full", size=14.5, bold=True, color=PRIMARY))
rows = [
    ("", "TRAIL flagged", "TRAIL clean"),
    ("MAST flagged", "519 (60.3%)", "157 (18.2%)"),
    ("MAST clean", "70 (8.1%)", "115 (13.4%)"),
]
gt = s.shapes.add_table(3, 3, Inches(M + 0.3), Inches(4.25), Inches(5.38), Inches(1.5)).table
gt.first_row = True
gt.horz_banding = False
for i, wd in enumerate([1.98, 1.7, 1.7]):
    gt.columns[i].width = Inches(wd)
for ri, row in enumerate(rows):
    gt.rows[ri].height = Inches(0.5)
    for ci, val in enumerate(row):
        c = gt.cell(ri, ci)
        if ri == 0 or ci == 0:
            set_cell(
                c,
                val,
                size=12,
                bold=True,
                color=BG_LIGHT if ri == 0 else PRIMARY,
                fill=PRIMARY if ri == 0 else CARD,
                align=PP_ALIGN.CENTER,
            )
        else:
            hi = ri == 1 and ci == 1
            set_cell(
                c,
                val,
                size=12,
                bold=hi,
                color=ACC_INK if hi else TEXT,
                fill=ACC_TINT if hi else BG_LIGHT,
                align=PP_ALIGN.CENTER,
            )
add_text(
    s,
    M + 0.3,
    5.95,
    5.38,
    0.4,
    para("per-session severity correlates (Spearman rho = 0.376)", size=12, color=BODY),
)
rect(s, 6.8, 3.6, 5.98, 2.95, CARD, radius=0.05)
add_text(
    s,
    7.1,
    3.82,
    5.38,
    0.3,
    para("Two instruments, two monopolies", size=14.5, bold=True, color=PRIMARY),
)
yy = 4.25
_b_infra = (
    "TRAIL monopolizes infrastructure classes (provider failures, resource exhaustion) - "
    "MAST's modes do not model them."
)
_b_process = (
    "MAST monopolizes process pathology (step repetition, premature termination) - "
    "TRAIL's classes under-represent loops."
)
_b_rankings = (
    "So neither taxonomy subsumes the other; quoting rankings (not rates) is the honest "
    "cross-examination (Condition 12)."
)
for txt in [
    _b_infra,
    _b_process,
    _b_rankings,
]:
    yy += bullet(s, 7.1, yy, 5.38, txt, size=12, ls=1.15, hh=0) + 0.15
notes(
    s,
    "Sources: corpus/CROSS_TAXONOMY.md:69-86 (2x2 join: both-flagged 519 (60.3%), "
    "MAST-only 157 (18.2%), TRAIL-only 70 (8.1%), both-clean 115 (13.4%); kappa 0.333; "
    "Spearman 0.376), :132 and :174-177 (pair-level associations, written mode x class: "
    "MAST 1.5 Unaware of Termination x Resource Abuse - 56 of 108 sessions, lift 3.21, "
    "OR 8.69, q=1.4e-18. The 1.5 and 2.2 in that list are MAST mode numbers, not "
    "multipliers: mode 1.5 also pairs with Context Handling Failures / Goal Deviation / "
    "Task Orchestration, mode 2.2 with Instruction Non-compliance), restated in "
    "HARNESS_INSIGHTS.md §4-§5 and trail/RESULTS.md. "
    "Aggregates-only floor: DECISION.md Condition 13. Presenter: Part 1.",
)

# ================= SLIDE 12 — cross-examination II: fleet profile (P2) =================
s = slide()
header(
    s,
    "CROSS-EXAMINATION II · THE FLEET'S PROFILE",
    "One failure surface, 33,889 annotated sessions",
    "P2",
    page=12,
    source="Sources: HARNESS_INSIGHTS.md §2-§3, §5 (R1-R5) · mastscope/RESULTS.md:18, :85 (33,889)",
)
stat_row4(
    s,
    1.8,
    1.42,
    [
        ("33,889", "MAST annotation targets (whole corpus, gated)", PRIMARY),
        ("65.2%", "of MAST-ok sessions carry ≥1 of the 14 failure modes (mean 2.45)", PRIMARY),
        ("79.5%", "of TRAIL-ok sessions carry ≥1 error class (mean 2.22 labels)", PRIMARY),
        (
            "34.5%",
            "task_completed=yes: 11,209 of\n32,540 MAST-ok sessions\n(9,830 no, 11,501 no verdict)",
            ACC_DEEP,
        ),
    ],
)
rect(s, M, 3.42, 5.98, 3.0, CARD, radius=0.05)
add_text(
    s, M + 0.3, 3.62, 5.38, 0.3, para("Two failure regimes", size=14.5, bold=True, color=PRIMARY)
)
yy = 4.02
_b_interactive = (
    "Interactive Claude lane: 71% completion at the fleet's lowest error density "
    "(1.91 labels/session)."
)
_b_loopregime = (
    "Vault / rollout / automation lanes: 0-42% completion (vm-backup aside, at 66%) with "
    "Step Repetition at 72.6-91.7% - the loop regime."
)
_b_rootcause = (
    "Root cause shares: Reasoning 58.5% vs System Execution 23.0% of TRAIL labels; "
    "HIGH impact 38.9%."
)
for txt in [
    _b_interactive,
    _b_loopregime,
    _b_rootcause,
]:
    yy += bullet(s, M + 0.3, yy, 5.38, txt, size=12, ls=1.15, hh=0) + 0.16
rect(s, 6.8, 3.42, 5.98, 3.0, CARD, radius=0.05)
add_text(
    s,
    7.1,
    3.62,
    5.38,
    0.3,
    para("Top-5 ranked recommendations (R1-R5)", size=14.5, bold=True, color=PRIMARY),
)
recs = [
    ("R1", "repetition / loop circuit breaker - highest volume, every runtime"),
    ("R2", "explicit termination conditions; infra failures non-fatal"),
    ("R3", "gate 'done' behind an executed verification step"),
    ("R4", "fix tool-result consumption (TRAIL's #1 real-traffic class)"),
    ("R5", "clarify-first on under-specified tasks - biggest attached family"),
]
yy = 4.02
for tag, txt in recs:
    chip(s, 7.1, yy, 0.34, tag, fsize=11, radius=0.24)
    add_text(
        s, 7.56, yy - 0.01, 5.0, 0.34, para(txt, size=12, color=TEXT), anchor=MSO_ANCHOR.MIDDLE
    )
    yy += 0.47
notes(
    s,
    "Sources: HARNESS_INSIGHTS.md §2-§3 (65.2% / mean 2.45; 79.5% / mean 2.22; "
    "34.5% completion = 11,209 yes / 9,830 no / 11,501 no verdict of 32,540; two "
    "regimes 71% @ 1.91 labels/session vs 0-42% (except vm-backup, 66%) @ 72.6-91.7% "
    "Step Repetition; Reasoning 58.5% / System Execution 23.0%; HIGH impact 38.9%), "
    "§5 lines 145-192 (R1-R5). Corpus base: mastscope/RESULTS.md:18 and :85 (33,889 "
    "annotation targets). Privacy: aggregates only, n<5 suppressed (HARNESS_INSIGHTS.md "
    "§7 / Condition 13). Presenter: Part 2.",
)

# ================= SLIDE 13 — instrument honesty (P2) =================
s = slide()
header(
    s,
    "INSTRUMENT HONESTY",
    "Rankings, not rates -\nand a gate that rejected its own taxonomy",
    "P2",
    page=13,
    source="Sources: trail/RESULTS.md:135 (restating fullrun/sensitivity.md) · "
    "mastscope/RESULTS.md:335-336 · DECISION.md §9, Condition 12",
)
rect(s, M, 1.85, 5.98, 2.3, CARD, radius=0.05)
add_text(
    s,
    M + 0.3,
    2.07,
    5.38,
    0.35,
    para('"STILL UNSTABLE AT FULL N"', size=16, bold=True, color=ACC_DEEP, font=MONO),
)
add_text(
    s,
    M + 0.3,
    2.55,
    5.38,
    1.45,
    para(
        "The corpus-wide TRAIL class-share verdict: 5/5 top-5 class shares and 3/3 "
        "impact shares of the earlier snapshot fall OUTSIDE the bootstrap 95% CI "
        "computed at full N (L1 distance 0.4898, vs 0.0861 between the two earlier "
        "snapshots). Per-class rates are directional; the RANKING of top classes is the "
        "robust part.",
        size=13,
        color=TEXT,
        ls=1.2,
    ),
)
rect(s, 6.8, 1.85, 5.98, 2.3, CARD, radius=0.05)
add_text(
    s,
    7.1,
    2.07,
    5.38,
    0.35,
    para("A gate that rejected its own taxonomy", size=16, bold=True, color=PRIMARY),
)
add_text(
    s,
    7.1,
    2.55,
    5.38,
    1.45,
    para(
        "AdaMAST head-to-head (520-session stratified sample): its own agreement gate "
        "scored kappa 0.315 against the "
        "kappa\u00a0≥\u00a00.75\u00a0bar\u00a0→\u00a0review_required. The tool "
        "rejected its own induced taxonomy - a negative result we keep, not hide. "
        "Overlap with MAST-14: Jaccard 0.150 (their published 0.14).",
        size=13,
        color=TEXT,
        ls=1.2,
    ),
)
kv_rows(
    s,
    M,
    4.4,
    CW,
    [
        (
            "Why we report confidence intervals",
            # the line break keeps 'same-version' whole
            "Every pass^k on these slides is a point estimate from ONE sweep (seed 300, k=4); no "
            "cross-model delta becomes a model-ranking claim\nuntil the same-version "
            "rerun lands with bootstrap CIs (Condition 3) and the discrimination pilot "
            "(Condition 4).",
        ),
        (
            "The discipline, stated on the slide",
            "Rankings over rates (Condition 12); control adjacent (Condition 11); "
            "aggregates only with n<5 suppressed (Condition 13); no cell with n<5 may "
            "anchor a claim (§9 small-cell scan: 142 table cells flagged).",
        ),
    ],
    lead_size=15,
    desc_size=13,
    gap=0.3,
)
notes(
    s,
    "Sources: trail/RESULTS.md:135 and README.md:13, restating trail/fullrun/"
    "sensitivity.md (not in the public repo): 5/5 top-5 class shares and 3/3 impact "
    "shares at snapshot C fall outside the bootstrap 95% CI of D, the full-N "
    "single-model batch; L1(C,D)=0.4898 vs L1(B,C)=0.0861 (Condition 12). AdaMAST: "
    "mastscope/RESULTS.md §9 (lines 329-338) - kappa 0.315 / coverage 0.969 -> "
    "review_required, Jaccard 0.150 vs published 0.14; the 0.75 target is stated in "
    "mastscope/fullrun/adamast_comparison.md:10. "
    "Small-cell scan + CI policy: DECISION.md §9. Presenter: Part 2.",
)

# ================= SLIDE 14 — discrimination pilot design (P1) =================
s = slide()
header(
    s,
    "EVALUATION DESIGN · CONDITION 4",
    "The discrimination pilot:\nbenchmarks must separate models",
    "P1",
    page=14,
    source="Sources: DECISION.md Condition 4, §3 weeks 9-10, §9 (statistical rigor)",
)
design = [
    ("≥ 2", "frontier-tier agent models - same pinned harness version for both (Condition 3)"),
    ("3", "seeds per model - pass^1 AND pass^4 reported with bootstrap CIs"),
    (
        "5,196",
        "on-disk k=4 sims (2,344 GLM + 2,852 grok) sizing "
        "the power analysis - no new sweeps needed to plan",
    ),
]
cx = M
for v, d in design:
    rect(s, cx, 1.85, 3.94, 1.75, CARD, radius=0.06)
    add_text(s, cx + 0.24, 2.1, 3.46, 0.6, para(v, size=30, bold=True, color=PRIMARY))
    add_text(s, cx + 0.24, 2.78, 3.46, 0.75, para(d, size=12, color=BODY, ls=1.16))
    cx += 4.145
# line breaks: sentence by sentence, and so that no compound is split at its hyphen
kv_rows(
    s,
    M,
    3.8,
    7.0,
    [
        (
            "Why a pilot first",
            "Prior-session airline/retail pass^1 of 0.87-0.89 says current models may "
            "already saturate the shipped domains (CRAB-Bench's charge).\nNo benchmark "
            "claim is quotable until discrimination is shown.",
        ),
        (
            "The honest fallback",
            "If the new domain still saturates, we fall back to the benchmark-validity "
            "study\n(substring-vs-semantic A/B + airline autopsy) - never a reskin claim.",
        ),
        (
            "The human leg",
            "2-annotator user-simulator audit on the new domain (target no worse than "
            "telecom's 16%/6% critical), ~110-120 min/trace divided across all four "
            "members -\nthe project's first human-validated label (Condition 5).",
        ),
    ],
    lead_size=14,
    desc_size=12,
    gap=0.14,
)
rect(s, 7.85, 3.8, 4.93, 3.03, ACC_TINT, radius=0.05)
add_text(
    s, 8.15, 4.0, 4.35, 0.3, para("Multiplicity discipline", size=14, bold=True, color=ACC_DEEP)
)
add_text(
    s,
    8.15,
    4.4,
    4.35,
    1.7,
    para(
        "Any new wave of per-domain significance tests states a correction - the "
        "cross-taxonomy engine already applies Benjamini-Hochberg FDR in CI (29-test "
        "suite). Per-domain pass^k comparisons without correction stay descriptive.",
        size=14,
        color=TEXT,
        ls=1.3,
    ),
)
notes(
    s,
    "Source: DECISION.md - Condition 4 (>=2 frontier models x 3 seeds x pass^1/pass^4 "
    "+ CIs + power analysis from on-disk k=4 data), Condition 5 (2-annotator audit, "
    "telecom 16%/6% target), Condition 3 (one version per comparison), §3 weeks 9-10, "
    "§9 (saturation 0.87-0.89; BH-FDR in corpus/cross_taxonomy_join.py, 29-test CI "
    "suite). Presenter: Part 1.",
)

# ================= SLIDE 15 — demo (P1) =================
s = slide()
header(
    s,
    "LIVE DEMO · CONDITION 10",
    "Demo insurance: live first, offline always",
    "P1",
    page=15,
    source="Sources: DECISION.md §8, §11.4 · tau2-bench SMOKE.md:159 (gold-replay 10/10)",
)
rect(s, M, 1.85, 5.98, 2.0, ACC_TINT, radius=0.06)
add_text(
    s,
    M + 0.3,
    2.07,
    5.38,
    0.3,
    para("Primary - live tau2 play", size=14.5, bold=True, color=ACC_DEEP),
)
add_text(
    s,
    M + 0.3,
    2.45,
    5.38,
    1.25,
    para(
        "A live dual-control run on the custom ecommerce3 domain (the 0.7857 pass^4 "
        "domain), pre-flighted with --dry-run plus one live probe ≤ 10 min before the "
        "slot - on the proven $0 free-tier path.",
        size=12.5,
        color=TEXT,
        ls=1.2,
    ),
)
rect(s, M, 4.05, 5.98, 2.4, CARD, radius=0.06)
add_text(
    s,
    M + 0.3,
    4.25,
    5.38,
    0.3,
    para("Always-offline second beat", size=14.5, bold=True, color=PRIMARY),
)
add_text(
    s,
    M + 0.3,
    4.65,
    5.38,
    1.6,
    para(
        "The judge-anatomy walk (slides 4 → 7): one ecommerce3 trace where the DB is "
        "right and the substring scorer misses, plus the controlled three-row judge "
        "table. Zero keys, survives any outage.",
        size=12.5,
        color=TEXT,
        ls=1.2,
    ),
)
layers = [
    (
        "L1",
        "offline gold-replay - reference trajectories replayed\nthrough the harness's own "
        "evaluator,\n10/10 checks PASS, exit 0, zero keys",
    ),
    ("L2", "recorded fallback - full demo video + terminal transcript, inventoried in the repo"),
    ("L3", "static artifacts - printed RESULTS tables, VERIFY OK gate receipts, pass^k slides"),
]
yy = 1.85
for tag, txt in layers:
    rect(s, 6.8, yy, 5.98, 1.2, CARD, radius=0.06)
    chip(s, 7.1, yy + 0.34, 0.52, tag, fsize=14, radius=0.26)
    add_text(
        s,
        7.82,
        yy + 0.1,
        4.7,
        1.0,
        para(txt, size=12.5, color=TEXT, ls=1.18),
        anchor=MSO_ANCHOR.MIDDLE,
    )
    yy += 1.33
rect(s, 6.8, 5.85, 5.98, 0.6, ACC_TINT, radius=0.14)
add_text(
    s,
    7.1,  # the same 0.3in inset as the L1-L3 rows above
    5.85,
    5.38,
    0.6,
    para(
        "Every layer rehearsed once in weeks 11-13; the live demo runs only if the probe passes.",
        size=12.5,
        bold=True,
        color=ACC_INK,
        ls=1.1,
    ),
    anchor=MSO_ANCHOR.MIDDLE,
)
notes(
    s,
    "Sources: DECISION.md §8 (layered fallback table + rules), §11.4 (demo plan "
    "incl. the offline judge-anatomy beat), Condition 10; gold-replay receipt "
    "tau2-bench/SMOKE.md:159 (10/10 PASS, exit 0). ecommerce3 0.7857: "
    "tau2-bench/RESULTS.md:112. Presenter: Part 1.",
)

# ================= SLIDE 16 — budget & provenance (P2) =================
s = slide()
header(
    s,
    "BUDGET & PROVENANCE · CONDITIONS 6-7",
    "A proven $0 path,\npriced honestly against the paper protocol",
    "P2",
    page=16,
    source="Sources: DECISION.md Conditions 6-7, §5.4, §6 (provenance table) · AI_USAGE.md",
)
rect(s, M, 1.85, 5.98, 2.6, CARD, radius=0.05)
add_text(
    s, M + 0.3, 2.05, 5.38, 0.3, para("The two cost paths", size=14.5, bold=True, color=PRIMARY)
)
rows = [
    ("Path", "Cost", "Scope"),
    ("$0 free-tier (proven)", "$0", "already carried the full GLM sweep (8 domains × k=4)"),
    ("Paper-protocol pilot", "~$300-400", "gpt-4.1 rates, ≥2 frontier models × 3 seeds"),
]
gt = s.shapes.add_table(3, 3, Inches(M + 0.3), Inches(2.45), Inches(5.38), Inches(1.4)).table
gt.first_row = True
gt.horz_banding = False
for i, wd in enumerate([1.85, 1.05, 2.48]):  # 12 pt fits: Scope 2 lines per row
    gt.columns[i].width = Inches(wd)
for ri, row in enumerate(rows):
    gt.rows[ri].height = Inches(0.46)
    for ci, val in enumerate(row):
        c = gt.cell(ri, ci)
        if ri == 0:
            set_cell(
                c,
                val,
                size=12,
                bold=True,
                color=BG_LIGHT,
                fill=PRIMARY,
                align=PP_ALIGN.CENTER if ci == 1 else PP_ALIGN.LEFT,
            )
        else:
            set_cell(
                c,
                val,
                size=12,
                bold=ci <= 1,
                color=ACC_INK if (ri == 2 and ci == 1) else TEXT,
                fill=ACC_TINT if (ri == 2 and ci == 1) else (BG_LIGHT if ri % 2 == 1 else CARD),
                align=PP_ALIGN.CENTER if ci == 1 else PP_ALIGN.LEFT,
            )
add_text(
    s,
    M + 0.3,
    3.98,
    5.38,
    0.3,
    # what DECISION.md marks HUMAN-REQUIRED here (Condition 6, section 7), in plain words
    para("Open: the USD payer and the funding instrument - a team decision", size=12, color=BODY),
)
rect(s, 6.8, 1.85, 5.98, 2.6, CARD, radius=0.05)
add_text(s, 7.1, 2.05, 5.38, 0.3, para("Framing discipline", size=14.5, bold=True, color=PRIMARY))
yy = 2.42
_b_nokey = (
    "No funded frontier key exists today (all five provider keys failed auth probes) - "
    "so every reproduction claim stays MODEL-SUBSTITUTED until one appears."
)
_b_dryrun = (
    "Every judge / user-sim call is priced with --dry-run before committing (the "
    "flat-control path measured 42.5K tokens/trace)."
)
_b_pricemap = (
    "LiteLLM has no price map for glm-5.3 / grok-4.7 on our endpoints: cost is not "
    "persisted, tokens are measured and reported instead."
)
for txt in [
    _b_nokey,
    _b_dryrun,
    _b_pricemap,
]:
    yy += bullet(s, 7.1, yy, 5.38, txt, size=12, ls=1.12, hh=0) + 0.1
rect(s, M, 4.63, CW, 2.19, CARD, radius=0.05)
add_text(
    s,
    M + 0.3,
    4.81,
    CW - 0.6,
    0.3,
    para("Provenance pack - exists before week 3", size=14.5, bold=True, color=PRIMARY),
)
yy = 5.2
_b_aiusage = (
    "AI_USAGE.md per the lab standard: full AI-involvement inventory for every asset, "
    "the v1 generator and tools included."
)
_b_disclose = (
    "Disclosure: custom e-commerce VAT/coupon rules derive from the team's own "
    "momentstudio codebase - inherited estate,\nscoped TEAM-new vs inherited for the "
    "professor (Condition 7)."
)
_b_scrub = (
    "Hygiene: the 35 lane files embedding the OS username are scrubbed before any repo "
    "sharing,\nand the verify gate re-runs GREEN at submission - no stale artifacts "
    "(Condition 9)."
)
for txt in [
    _b_aiusage,
    _b_disclose,
    _b_scrub,
]:
    yy += bullet(s, M + 0.3, yy, CW - 0.6, txt, size=12, ls=1.15, hh=0) + 0.12
notes(
    s,
    "Sources: DECISION.md Condition 6 ($300-400 paper-protocol pilot vs proven $0 "
    "path; USD by funding instrument and named payer; --dry-run pricing), Condition 7 "
    "(provenance pack / AI_USAGE.md / momentstudio disclosure / not-presented-elsewhere "
    "check), Condition 9 (35 username files: grep -rlI receipt in §4.9), §5.4 "
    "($0 path carried the sweep), §1 blockers (all five provider keys failed auth), "
    "tau2-bench/RESULTS.md:86,174 (no price map; tokens measured). Presenter: Part 2.",
)

# ================= SLIDE 17 — limitations & risks (P2) =================
s = slide()
header(
    s,
    "LIMITATIONS & RISKS",
    "What could sink this -\nand the mitigation on record",
    "P2",
    page=17,
    source="Sources: DECISION.md §5.1 (threats), §9 (rigor), §11.5 (risk table), Conditions 3/4/13",
)
rows = [
    ("Risk", "Exposure", "Mitigation on record"),
    (
        "Saturation - shipped domains may not separate models",
        "high",
        "Condition 4 pilot first; honest fallback to the validity study, never a reskin claim",
    ),
    (
        "Misquoting the judge result",
        "high",
        "Condition 11: same-model control adjacent on "
        "the slide itself\n(slide 6 shows all three rows)",
    ),
    (
        "Private-content spill via taxonomy slides",
        "high",
        "Condition 13: aggregates only, n<5 suppressed, no MASTscope derived artifacts",
    ),
    (
        "Unstable class rates challenged at defense",
        "medium",
        "Condition 12: show rankings + the instability receipt (slide 13), not bare rates",
    ),
    (
        "Version confound re-entering a cross-model table",
        "medium",
        "Condition 3: one harness version per comparison; confound slide explicit (slide 3)",
    ),
    (
        "Schedule: ~55.0 pw of 56 nominal (4 students)",
        "medium",
        "Demote WP5/WP6 to appendix first (-4.5 pw);\nthen §7 descope candidates with sign-off",
    ),
    (
        "Demo key / provider failure",
        "low",
        "L1-L3 layers + the offline judge-anatomy beat (slide 15)",
    ),
]
gt = s.shapes.add_table(8, 3, Inches(M), Inches(1.85), Inches(CW), Inches(4.6)).table
gt.first_row = True
gt.horz_banding = False
# the mitigation column carries the longest text: at 6.27in every mitigation fits one line
# except rows 2 and 6, which break at the phrase; the longest risk (row 1) still fits 4.43in
for i, wd in enumerate([4.43, 1.53, 6.27]):
    gt.columns[i].width = Inches(wd)
for ri, row in enumerate(rows):
    gt.rows[ri].height = Inches(0.56)
    for ci, val in enumerate(row):
        c = gt.cell(ri, ci)
        if ri == 0:
            set_cell(
                c,
                val,
                size=12.5,
                bold=True,
                color=BG_LIGHT,
                fill=PRIMARY,
                align=PP_ALIGN.CENTER if ci == 1 else PP_ALIGN.LEFT,
            )
        else:
            hot = val == "high"
            set_cell(
                c,
                val,
                size=12,
                bold=(ci == 1),
                color=ACC_INK if (ci == 1 and hot) else TEXT,
                fill=ACC_TINT if (ci == 1 and hot) else (BG_LIGHT if ri % 2 == 1 else CARD),
                align=PP_ALIGN.CENTER if ci == 1 else PP_ALIGN.LEFT,
            )
add_text(
    s,
    M,
    6.62,
    CW,
    0.3,
    para(
        "Every mitigation is a numbered condition in DECISION.md §4 - the plan and the "
        "presentation share one spine.",
        size=12,
        color=BODY,
    ),
)
notes(
    s,
    "Sources: DECISION.md §11.5 risk table (verbatim exposures), §5.1 (CRAB-Bench "
    "saturation charge, prior-session pass^1 0.87-0.89), §9 (rigor), §11.2 (55.0 pw "
    "vs 56 nominal; WP5/WP6 demotion -4.5 pw), Conditions 3/4/11/12/13. "
    "Presenter: Part 2.",
)

# ================= SLIDE 18 — close (dark, both parts) =================
s = slide(BG_DARK)
bw = 3.15
rect(s, W - M - bw, 0.55, bw, 0.42, CARD_DARK, line=LINE_DARK, radius=0.22)
add_text(
    s,
    W - M - bw,
    0.55,
    bw,
    0.42,
    para(PART_LABEL["BOTH"], size=10.5, bold=True, color=ACCENT, align=PP_ALIGN.CENTER),
    anchor=MSO_ANCHOR.MIDDLE,
)
add_text(s, M, 0.6, CW - 3.4, 0.3, para("CLOSE", size=12, bold=True, color=ACCENT))
set_title(
    s, M, 1.0, CW, 0.7, para("The evaluation-of-evaluation arc", size=34, bold=True, color=ON_DARK)
)
rect(s, M, 1.95, 5.98, 2.5, CARD_DARK, line=LINE_DARK, radius=0.06)
add_text(
    s,
    M + 0.3,
    2.17,
    5.38,
    0.3,
    para("What we already know (gated on disk)", size=14.5, bold=True, color=ACCENT),
)
yy = 2.58
for txt in [
    "F1 - substring evaluator artifact, two models, DB correct",
    "F4 - judge agreement is low and annotator-dependent",
    "F5 - chunking fixes location (+0.155, p=1.1e-08), not category",
    "F6 - corpus class shares STILL UNSTABLE AT FULL N",
    "F7/F8 - two taxonomies, same sessions, private catchments",
]:
    yy += bullet(s, M + 0.3, yy, 5.38, txt, size=12, color=ON_DARK, dot=ACCENT, ls=1.1, hh=0) + 0.11
rect(s, 6.8, 1.95, 5.98, 2.5, CARD_DARK, line=LINE_DARK, radius=0.06)
add_text(
    s, 7.1, 2.17, 5.38, 0.3, para("What we build this semester", size=14.5, bold=True, color=ACCENT)
)
yy = 2.58
for txt in [
    "WP1 - pinned harness, same-version rerun, gates",
    "WP2 - generator: v1 AI-built, 120 tasks, 728/728 checks",
    "WP3 - shopper-app tools: v1 AI-built; demo layers next",
    "WP4 - pilot + CIs + power analysis + judge A/B + audit",
    "WP5/WP6 - judge-validity + taxonomy packaging (demotable)",
]:
    yy += bullet(s, 7.1, yy, 5.38, txt, size=12, color=ON_DARK, dot=ACCENT, ls=1.1, hh=0) + 0.11
rect(s, M, 4.75, CW, 1.0, CARD_DARK, line=LINE_DARK, radius=0.08)
add_text(
    s,
    M + 0.3,
    4.75,
    CW - 0.6,
    1.0,
    para(
        runs=[
            (
                "Reproduce the benchmark - audit its judge two ways - cross-examine two "
                "failure taxonomies. ",
                dict(bold=True, color=ON_DARK),
            ),
            (
                "Graded deliverables stay anchored on tau2 (Conditions 1-10); TRAIL/MAST ride "
                "as gated supporting evidence (11-13). Upstream errata filed as #635.",
                dict(color=MUT_DARK),
            ),
        ],
        size=13.5,
        ls=1.2,
    ),
    anchor=MSO_ANCHOR.MIDDLE,
)
add_text(s, M, 6.05, CW, 0.6, para("Thank you - questions?", size=28, bold=True, color=ON_DARK))
add_text(
    s,
    M,
    6.9,
    CW,
    0.3,
    para(
        f"{COURSE} · Team: Andrei Mihai VISALON · Antonio LIPAN · Victor MURA · Natalia MOROZ",
        size=12,
        color=MUT_DARK,
    ),
)
notes(
    s,
    "Sources: DECISION.md §11.3 (outline), §10.3 (F1-F8 status table), §11.2 "
    "(WP1-WP6), §11.6 (recommendation), §6 provenance table (upstream errata #635). "
    "WP2/WP3 status: version 1 written by an AI workflow at the owner's request on "
    "2026-12-05 (AI_USAGE.md row 17; tau2-bench/poc/ecommerce4/README.md); what remains "
    "is the team's - checking and extending it, calibration, the pilot and the demo. "
    "Why the left list runs F1, F4-F8 and skips F2 and F3 (DECISION.md §10.3): F2, the "
    "dual-control signature failure, is measured and feeds Contribution II - WP3, the "
    "customer-side tools of slide 9; F3, the version confound, is banned by Condition 3 "
    "and waits for the same-version rerun (WP1). Neither is a stand-alone result to "
    "close on; say so if asked. "
    "Presenters: Part 1 + Part 2 (full team).",
)

prs.save(OUT)
print(f"saved {OUT} slides: {len(prs.slides)}")
