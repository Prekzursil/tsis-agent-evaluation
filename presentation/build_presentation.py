"""Build presentation.pptx — the TSIS course presentation (16:9, 30 slides, two parts).

Course format: about 15 slides presenting the paper (arXiv:2506.07982) including
strengths and weaknesses from the team's point of view, then about 15 slides on the
team's contribution. Part 1 (slides 1-14, the paper) = Andrei Mihai VISALON +
Antonio LIPAN; Part 2 (slides 15-30, the contribution) = Victor MURA +
Natalia MOROZ. Paper facts come only from the paper (section named in the notes);
every measured number of ours is quoted verbatim from its receipt (file cited in
each slide's speaker notes) and never edited.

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
BUILD_DATE = dt.datetime(2026, 12, 16)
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



# ================= SLIDE 1 — title (dark, full team) =================
s = slide(BG_DARK)
add_text(
    s,
    M,
    0.75,
    CW,
    0.3,
    para(
        f"{COURSE} · SEMESTER PROJECT · PART 1 THE PAPER, PART 2 OUR CONTRIBUTION",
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
        # two lines at 20 pt
        "Part 1 reviews the tau2-bench paper on its own terms;\n"
        "Part 2 reproduces it, audits its judge and extends it",
        size=20,
        color=PRIM_LT,
    ),
)
# card bodies at 12 pt, one phrase per line (a 249 pt line breaks them mid-phrase otherwise)
cards = [
    (
        "The anchor paper",
        "tau2-bench (tau-squared) - Sierra\nResearch, arXiv:2506.07982v1,\n"
        "9 Jun 2025; paper CC BY 4.0,\ncode MIT.\nDual-control agent-user benchmark.",
    ),
    (
        "The supporting instruments",
        "TRAIL (Patronus AI, arXiv:2505.08638) -\n20-class error judge.\n"
        "MAST-14 (arXiv:2503.13657) -\n14 failure modes. Supporting evidence only.",
    ),
    (
        "The evidence base",
        "4,956 completed simulation runs\n(2,104 GLM + 2,852 grok);\n"
        "148 labeled public traces;\n33,889 annotated sessions.",
    ),
]
cx = M
for t, d in cards:
    rect(s, cx, 3.25, 3.94, 1.78, CARD_DARK, line=LINE_DARK, radius=0.06)
    add_text(s, cx + 0.24, 3.47, 3.46, 0.3, para(t, size=14, bold=True, color=ACCENT))
    add_text(s, cx + 0.24, 3.78, 3.46, 1.15, para(d, size=12, color=MUT_DARK, ls=1.12))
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
                "PART 1 - the paper - Andrei Mihai VISALON + Antonio LIPAN",
                dict(bold=True, color=ON_DARK),
            ),
            ("     |     ", dict(color=LINE_DARK)),
            ("PART 2 - the contribution - Victor MURA + Natalia MOROZ", dict(bold=True, color=ON_DARK)),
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
        "Slides 3-14 present the paper; slides 15-29 present the team's contribution - "
        "both halves carry their sources",
        size=12,
        color=MUT_DARK,
    ),
)
notes(
    s,
    "Deck shape: the course asks for about 15 slides presenting the paper and about 15 "
    "on the contribution; this deck is 30 slides - Part 1 (slides 3-14, the paper on its "
    "own terms plus strengths/weaknesses from the team's point of view) and Part 2 "
    "(slides 15-29, the contribution), both named on this slide. Presenter split fixed "
    "by the course assignment: Part 1 = Andrei Mihai VISALON + Antonio LIPAN, Part 2 = "
    "Victor MURA + Natalia MOROZ. Paper facts: arXiv:2506.07982v1, submitted 9 Jun 2025 "
    "(arXiv abs page); paper text licensed CC BY 4.0 (arXiv abs page), code MIT "
    "(github.com/sierra-research/tau2-bench, tau2-bench/RESULTS.md:3); Sierra Research "
    "affiliation from the paper's title page. Evidence counts: tau2-bench/RESULTS.md §1 "
    "table (GLM sims sum to 2,104) and §7.1 (2,852 grok sims at :121/:187); 148 traces "
    "(trail/RESULTS.md:12); 33,889 sessions (mastscope/RESULTS.md:18). Reconciliation "
    "receipt (2026-12-16): tau2-bench/RESULTS.md:29 says '2,344 simulations' in prose, "
    "but the §1 table above it sums to 2,104 and the underlying artifacts were re-summed "
    "this session (results/summary.json and every per-domain results.json in the lane "
    "working copy: 40+200+456+456+456+388+52+56 = 2,104; grok reconciles at 2,852). "
    "RESULTS.md is a recorded evidence file and stays as it is; the deck and the report "
    "quote the verified table total 2,104 and 4,956 for both batches. The same "
    "correction applies to README.md and AI_USAGE.md row 2's prose figure.",
)

# ================= SLIDE 2 — glossary (P1) =================
s = slide()
header(
    s,
    "READ ME FIRST · SEVEN TERMS AND FOUR CODES",
    "The vocabulary this talk depends on",
    "P1",
    page=2,
    source="Sources: tau2-bench paper §3-§4 (simulated user, dual-control, pass^k, personas) · "
    "project glossary (TSIS_Project_Documentation)",
)
gloss = [
    ("Term", "One-line meaning"),
    ("benchmark", "a fixed, reproducible set of tasks plus a scorer, built to compare AI systems fairly."),
    (
        "simulated user",
        "an LLM role-playing the customer from a persona script; in tau2-bench it also takes "
        "real actions through its own tools, not just chat (paper §3).",
    ),
    ("dual-control", "both the agent and the user can change the shared world; the final score checks both sides' databases."),
    ("judge", "a model that grades another model's output; in Part 2, a model labeling errors on agent traces."),
    ("harness", "the software that runs the agent, the simulated user and the scorer, and records every run."),
    ("gated", "re-checked by an offline verification script; 'gate green' means every check passes and the script exits 0."),
    (
        "pass^k",
        "the probability that all k independent reruns of a task succeed; we report k=4 "
        "(paper §4.1: each task run four times).",
    ),
]
gt = s.shapes.add_table(8, 2, Inches(M), Inches(1.75), Inches(CW), Inches(2.9)).table
gt.first_row = True
gt.horz_banding = False
for i, wd in enumerate([2.1, 10.13]):
    gt.columns[i].width = Inches(wd)
for ri, (term, desc) in enumerate(gloss):
    gt.rows[ri].height = Inches(0.34)
    if ri == 0:
        set_cell(gt.cell(ri, 0), term, size=12, bold=True, color=BG_LIGHT, fill=PRIMARY)
        set_cell(gt.cell(ri, 1), desc, size=12, bold=True, color=BG_LIGHT, fill=PRIMARY)
    else:
        set_cell(gt.cell(ri, 0), term, size=12.5, bold=True, color=PRIMARY, fill=CARD)
        set_cell(gt.cell(ri, 1), desc, size=11.5, color=TEXT, fill=BG_LIGHT if ri % 2 == 1 else CARD)
rect(s, M, 4.9, CW, 1.85, CARD, radius=0.05)
add_text(s, M + 0.3, 5.08, 5.0, 0.3, para("Codes we use on the slides", size=14.5, bold=True, color=PRIMARY))
codes = [
    ("F1-F8", "the project's eight measured findings; the last slide recaps all eight."),
    ("WP", "work package - a numbered job in the semester plan; pw = person-weeks of effort."),
    ("Cond.", "one of 13 binding rules in the project's decision memo."),
    ("'our view'", "the team's own judgement, always attached to a measured receipt."),
]
cy = 5.44
for tag, txt in codes:
    add_text(
        s,
        M + 0.3,
        cy,
        CW - 0.6,
        0.28,
        para(
            runs=[(tag + " - ", dict(bold=True, color=PRIMARY)), (txt, dict(color=TEXT))],
            size=12,
        ),
    )
    cy += 0.3
notes(
    s,
    "Purpose: every internal term used from slide 3 on is defined here once, before any "
    "number appears (reviewer request). Definitions follow the paper (simulated user, "
    "dual-control, pass^k: paper §3, §3.2 personas, §4.1) and the project's own "
    "conventions (F1-F8 codes: DECISION.md §10.3; WP and person-weeks: DECISION.md "
    "§11.2; Conditions: DECISION.md §4; 'gated': the verify_fullrun.py exit-0 gates, "
    "tau2-bench/RESULTS.md:100/:189). The presenter should read 'simulated user', "
    "'dual-control' and 'pass^k' aloud - the rest can be pointed at. Presenter: Part 1 "
    "(Andrei Mihai VISALON + Antonio LIPAN).",
)

# ================= SLIDE 3 — the paper: the problem (P1) =================
s = slide()
header(
    s,
    "THE PAPER · §1 INTRODUCTION",
    "The problem: benchmarks ignore the user's hands",
    "P1",
    page=3,
    source="Source: tau2-bench paper, Abstract and §1 (Introduction)",
)
kv_rows(
    s,
    M,
    1.8,
    7.0,
    [
        (
            "What existed before",
            "Agent benchmarks simulate single-control worlds: the agent uses tools while "
            "the user only supplies information about preferences and goals (paper §1, "
            "on tau-bench's retail and airline domains).",
        ),
        (
            "What real support looks like",
            "In technical support the user must act too - restart a phone, toggle a "
            "setting - and the world the agent and user share changes from both sides "
            "(paper §1).",
        ),
        (
            "The paper's answer",
            "tau2-bench: a dual-control benchmark where agent and user both have tools, "
            "a new telecom domain, a compositional task generator and a tool-constrained "
            "user simulator (paper Abstract, four listed contributions).",
        ),
        (
            "Why it matters here",
            "If the user's half is never scored, an agent can pass by acting alone - a "
            "failure we later measure on our own domain (finding F2, slide 16).",
        ),
    ],
    lead_size=15,
    desc_size=12.5,
    gap=0.22,
)
rect(s, 7.85, 1.8, 4.93, 4.75, CARD, radius=0.05)
add_text(s, 8.15, 2.02, 4.35, 0.3, para("The paper at a glance", size=14.5, bold=True, color=PRIMARY))
kv_rows(
    s,
    8.15,
    2.45,
    4.35,
    [
        (
            "The paper",
            "Evaluating Conversational Agents in a Dual-Control Environment; "
            "arXiv:2506.07982v1, 9 Jun 2025; Sierra Research; paper CC BY 4.0, code MIT.",
        ),
        (
            "Contribution 1",
            "A telecom dual-control domain (Dec-POMDP) where agent and user both use "
            "tools in a shared environment.",
        ),
        (
            "Contribution 2",
            "A compositional task generator creating diverse, verifiable tasks from "
            "atomic components.",
        ),
        (
            "Contributions 3 · 4",
            "A tool-constrained user simulator; ablations separating reasoning from "
            "communication errors.",
        ),
    ],
    lead_size=13,
    desc_size=11.5,
    gap=0.16,
    lead_color=TEXT,
)
notes(
    s,
    "Source: tau2-bench paper (arXiv:2506.07982v1), Abstract and §1 Introduction - the "
    "single-control gap, tau-bench retail/airline as prior work, and the four listed "
    "contributions quoted in the right panel. Version/date/license: arXiv abs page "
    "(v1, 9 Jun 2025, CC BY 4.0) and github.com/sierra-research/tau2-bench (MIT). "
    "F2 pointer: tau2-bench/RESULTS.md:66 (reproduction slide 16). tau-bench is the "
    "paper's cited predecessor [26] (Yao et al.) - name it as the paper's baseline, "
    "not from outside knowledge. Presenter: Part 1.",
)

# ================= SLIDE 4 — the paper: the environment (P1) =================
s = slide()
header(
    s,
    "THE PAPER · §3-§3.1 THE ENVIRONMENT",
    "Dual control formally: a Dec-POMDP with two actors",
    "P1",
    page=4,
    source="Source: tau2-bench paper §3 and §3.1 (Dec-POMDP formalism), Figure 2 example",
)
kv_rows(
    s,
    M,
    1.8,
    7.0,
    [
        (
            "Two players, one world",
            "The process is a decentralized POMDP: the agent and the user each act, "
            "observe, and message; the world state is both databases plus the full "
            "interaction history (paper §3.1).",
        ),
        (
            "Each side owns a database and tools",
            "S_world = S_db,agent ⊗ S_db,user. Tool calls change the acting side's "
            "database; messages cross the table (paper §3.1).",
        ),
        (
            "One reward for both sides",
            "R : S → [0, 1] scores the whole state - both databases and the history - "
            "so a run succeeds only if the user's half also ended right (paper §3.1).",
        ),
        (
            "Instructions constrain both sides",
            "The instruction space holds the user's scenario (persona, goals) and the "
            "agent's domain policy; behavior is shaped by what each side can observe "
            "and do (paper §3.1).",
        ),
    ],
    lead_size=15,
    desc_size=12.5,
    gap=0.22,
)
rect(s, 7.85, 1.8, 4.93, 4.75, CARD, radius=0.05)
add_text(
    s, 8.15, 2.02, 4.35, 0.3, para("The telecom example (Figure 2)", size=14.5, bold=True, color=PRIMARY)
)
add_text(
    s,
    8.15,
    2.45,
    4.35,
    0.85,
    para(
        "User: \"My mobile data is not working.\" The agent cannot fix that alone -",
        size=12,
        color=TEXT,
        ls=1.18,
    ),
)
yy = 3.15
for txt in [
    "the phone's data switch is a USER tool: user_tools.toggle_data();",
    "the roaming service is an AGENT tool: agent_tools.enable_roaming(...);",
    "success is asserted on the user's database (service connected),\nso the agent must "
    "guide the customer through their own steps.",
]:
    yy += bullet(s, 8.15, yy, 4.35, txt, size=12, ls=1.15, hh=0) + 0.15
rect(s, 8.15, 5.5, 4.35, 0.9, ACC_TINT, radius=0.12)
add_text(
    s,
    8.35,
    5.5,
    3.95,
    0.9,
    para(
        "The user simulator is an LLM (gpt-4.1\nin the paper's runs) role-playing from\n"
        "the scenario script (paper §4.1).",
        size=12,
        bold=True,
        color=ACC_INK,
        ls=1.12,
    ),
    anchor=MSO_ANCHOR.MIDDLE,
)
notes(
    s,
    "Source: tau2-bench paper §3 (platform overview) and §3.1 (Dec-POMDP tuple: message, "
    "state, action, observation, transition, reward, instruction spaces - the R : S -> "
    "[0,1] global reward and the Sworld = Sdb,agent ⊗ Sdb,user split are quoted from "
    "there). Telecom example: paper Figure 2 (toggle_data / enable_roaming trajectory) "
    "and §3.1's tool examples (toggle_airplane_mode, get_customer_by_id, "
    "enable_roaming). User simulator = gpt-4.1-2025-04-14 in all paper runs: §4.1. "
    "Presenter: Part 1.",
)

# ================= SLIDE 5 — the paper: the domains (P1) =================
s = slide()
header(
    s,
    "THE PAPER · §3 TABLE 1",
    "Three domains; only telecom gives the user tools",
    "P1",
    page=5,
    source="Source: tau2-bench paper §3, Table 1 (key statistics) and §3.2 (task counts)",
)
rows = [
    ("Domain", "Agent database", "Agent tools", "User tools", "Tasks"),
    ("retail", "500 users, 50 products, 1,000 orders", "7 write, 6 read", "-", "115"),
    ("airline", "500 users, 300 flights, 2,000 reservations", "6 write, 6 read", "-", "50"),
    ("telecom", "5 plans, 9 lines, 4 customers", "6 write, 7 read", "15 write, 15 read", "114 (full: 2,285)"),
]
gt = s.shapes.add_table(4, 5, Inches(M), Inches(1.9), Inches(CW), Inches(2.2)).table
gt.first_row = True
gt.horz_banding = False
for i, wd in enumerate([1.7, 4.5, 1.95, 2.13, 1.95]):
    gt.columns[i].width = Inches(wd)
for ri, row in enumerate(rows):
    gt.rows[ri].height = Inches(0.55)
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
            hi = row[0] == "telecom"
            set_cell(
                c,
                val,
                size=12.5,
                bold=ci == 0,
                color=ACC_INK if hi and ci == 3 else (PRIMARY if ci == 0 else TEXT),
                fill=ACC_TINT if hi else (BG_LIGHT if ri % 2 == 1 else CARD),
                align=PP_ALIGN.LEFT if ci < 2 else PP_ALIGN.CENTER,
            )
stat_card(
    s,
    M,
    4.45,
    3.94,
    1.45,
    "30 user tools",
    "on the telecom side (15 write + 15 read) vs none in retail and airline - the "
    "design move that makes dual control real (Table 1)",
    vcolor=ACC_DEEP,
    vsize=22,
)
stat_card(
    s,
    M + 4.145,
    4.45,
    3.94,
    1.45,
    "2,285 → 114",
    "compositional telecom tasks, subsampled to a balanced 114 (full split kept; §3.2)",
    vsize=22,
)
stat_card(
    s,
    M + 8.29,
    4.45,
    3.94,
    1.45,
    "3 personas",
    "each telecom task randomly assigned None / Easy / Hard user personas (§3.2)",
    vsize=22,
)
rect(s, M, 6.1, CW, 0.62, ACC_TINT, radius=0.12)
add_text(
    s,
    M + 0.3,
    6.1,
    CW - 0.6,
    0.62,
    para(
        "Retail and airline are the verified tau-bench domains the paper reuses; telecom "
        "is the new dual-control domain built for this paper (§3, §4.2).",
        size=12.5,
        bold=True,
        color=ACC_INK,
        ls=1.1,
    ),
    anchor=MSO_ANCHOR.MIDDLE,
)
notes(
    s,
    "Source: tau2-bench paper §3 Table 1 verbatim (agent databases, agent tools, user "
    "tools, task counts) and §3.2 (15 atomic subtask groups over 3 user intents compose "
    "2,285 tasks, subsampled to 114; personas None/Easy/Hard randomly assigned). "
    "'Verified domains' language: §4.2 ('the verified tau2-bench domains (retail and "
    "airline) and on our new telecom domain'). Note for Part 2: the harness we ran "
    "carries more domains than the paper's table (telecom-workflow, banking_knowledge, "
    "intake, mock, plus our custom ones) - they are repository additions, not paper "
    "content (slide 15 names them). Presenter: Part 1.",
)

# ================= SLIDE 6 — the paper: task generation (P1) =================
s = slide()
header(
    s,
    "THE PAPER · §3.2 TASK CREATION",
    "Tasks are generated and verified, not hand-written",
    "P1",
    page=6,
    source="Source: tau2-bench paper §3.2 (five-stage domain and task creation)",
)
trio = [
    (
        "f_init",
        "setup calls that create the\nproblem: set_airplane_mode(True)\nbreaks the "
        "customer's data.",
    ),
    (
        "f_sol",
        "the tool calls that repair it,\nsplit over BOTH sides:\nuser toggle_airplane_mode(),\n"
        "agent enable_roaming(...).",
    ),
    (
        "f_assert",
        "conditions the final state\nmust meet: assert_service_status\n(\"connected\") "
        "on the user's DB.",
    ),
]
cx = M
for t, d in trio:
    rect(s, cx, 1.85, 3.94, 1.95, CARD, radius=0.06)
    add_text(s, cx + 0.24, 2.07, 3.46, 0.35, para(t, size=17, bold=True, color=PRIMARY, font=MONO))
    add_text(s, cx + 0.24, 2.52, 3.46, 1.2, para(d, size=12, color=BODY, ls=1.16))
    cx += 4.145
kv_rows(
    s,
    M,
    4.1,
    7.0,
    [
        (
            "Five stages build a domain",
            "LLM drafts the agent database and tools; then the user database and tools; "
            "then programmatic task creation; then the agent policy; each stage manually "
            "refined until its tests pass (§3.2).",
        ),
        (
            "Composition is the difficulty knob",
            "At most one subtask per group is combined into a task; 15 groups over 3 "
            "user intents give 2,285 telecom tasks; 114 subsampled for balance (§3.2).",
        ),
        (
            "Correctness is automatic",
            "A task counts as valid only if the final state satisfies every assertion "
            "after init + solution - and not before all solution calls are applied "
            "(§3.2).",
        ),
    ],
    lead_size=14,
    desc_size=12,
    gap=0.18,
)
rect(s, 7.85, 4.1, 4.93, 2.55, ACC_TINT, radius=0.05)
add_text(
    s, 8.15, 4.3, 4.35, 0.3, para("Why we dwell on this", size=14.5, bold=True, color=ACC_DEEP)
)
add_text(
    s,
    8.15,
    4.7,
    4.35,
    1.75,
    para(
        "Our Contribution I (slide 22) is a task generator for a new dual-control store "
        "domain that follows this exact {f_init, f_sol, f_assert} contract with automatic "
        "solvability verification - the paper's own pattern, applied to coupon / VAT / "
        "returns rules the shipped domains do not cover.",
        size=12,
        color=TEXT,
        ls=1.2,
    ),
)
notes(
    s,
    "Source: tau2-bench paper §3.2 verbatim - the five stages, the atomic subtask tuple "
    "({f_init}, {f_sol}, {f_assert}) with the set_airplane_mode / toggle_airplane_mode / "
    "assert_service_status examples, mutual-exclusion groups, 2,285 composed tasks, the "
    "114-task balanced subsample, and the automatic validity check ('task correctness is "
    "automatically verified ... we also verify that the task is not resolved until all "
    "solution functions are applied'). Bridge to our generator: DECISION.md Condition 1 "
    "and weeks 5-6; taskgen receipts at tau2-bench/poc/ecommerce4/README.md. "
    "Presenter: Part 1.",
)

# ================= SLIDE 7 — the paper: scoring (P1) =================
s = slide()
header(
    s,
    "THE PAPER · §3.3 TASK EVALUATION",
    "Five reward criteria; each task picks its subset",
    "P1",
    page=7,
    source="Source: tau2-bench paper §3.3 (task evaluation criteria)",
)
crit = [
    (
        "DB check",
        "the agent-side database's final state matches the expected state (inherited "
        "from tau-bench).",
    ),
    (
        "Status assertion",
        "predefined assertion functions verify conditions in the final world state - "
        "e.g. a service is connected.",
    ),
    (
        "NL assertion",
        "a natural-language condition over the interaction history - e.g. 'the agent "
        "diagnosed the cause of the issue'.",
    ),
    (
        "Communication info check",
        "required information actually appears in the conversation (inherited from "
        "tau-bench).",
    ),
    (
        "Action matching",
        "every solution function call occurs in the actual trajectory, in order of "
        "dependence.",
    ),
]
yy = 1.85
for i, (t, d) in enumerate(crit):
    chip(s, M, yy + 0.02, 0.4, str(i + 1), fsize=13, radius=0.26)
    add_text(
        s,
        M + 0.62,
        yy - 0.02,
        6.4,
        0.32,
        para(
            runs=[
                (t + " - ", dict(bold=True, color=PRIMARY)),
                (d, dict(color=TEXT)),
            ],
            size=12.5,
        ),
    )
    yy += 0.72
    if i < len(crit) - 1:
        hairline(s, M, yy - 0.18, 7.0)
rect(s, 7.85, 1.85, 4.93, 3.4, CARD, radius=0.05)
add_text(s, 8.15, 2.07, 4.35, 0.3, para("How the domains use them", size=14.5, bold=True, color=PRIMARY))
yy = 2.5
for txt in [
    "telecom scores with assertion functions only (§3.3);",
    "retail and airline keep the tau-bench DB and communication\nchecks, and retail "
    "adds natural-language assertions\n(112 of its 114 tasks, per the harness we run);",
    "a task declares its subset - the reward is the AND of its\nchosen criteria (§3.3).",
]:
    yy += bullet(s, 8.15, yy, 4.35, txt, size=12, ls=1.15, hh=0) + 0.15
rect(s, 7.85, 5.45, 4.93, 1.2, ACC_TINT, radius=0.08)
add_text(
    s,
    8.15,
    5.62,
    4.35,
    0.9,
    para(
        "That communication check is where our Part-2 audit bites: the shipped harness "
        "scores it as a literal substring match (slide 16).",
        size=12.5,
        bold=True,
        color=ACC_INK,
        ls=1.18,
    ),
)
notes(
    s,
    "Source: tau2-bench paper §3.3 - the five criteria (DB check, status assertions, "
    "natural language assertions, communication info check, action matching), 'each task "
    "can specify a subset of these criteria based on its features', and 'in telecom, "
    "only assertion functions are used to evaluate task success'. The DB and "
    "communication checks 'are the same as the original tau-bench' (§3.3). Retail NL "
    "assertion count (112/114) is from the harness we run, not the paper - receipt "
    "research-sota.md §1.4 line 62; say 'per the harness' if asked. The substring "
    "implementation is the repository's CommunicateEvaluator (v2.0.0, pinned in our "
    "runs): tau2-bench/RESULTS.md §3. Presenter: Part 1.",
)

# ================= SLIDE 8 — the paper: pass^k (P1) =================
s = slide()
header(
    s,
    "THE PAPER · §4.1 + FIGURE 3",
    "pass^k: reliability across reruns, not one lucky run",
    "P1",
    page=8,
    source="Source: tau2-bench paper §4.1 (agent settings) and Figure 3 (pass^k curves)",
)
rect(s, M, 1.85, 5.98, 2.25, ACC_TINT, radius=0.06)
add_text(s, M + 0.3, 2.07, 5.38, 0.35, para("In plain words", size=14.5, bold=True, color=ACC_DEEP))
add_text(
    s,
    M + 0.3,
    2.5,
    5.38,
    1.45,
    para(
        "pass^k = the probability that ALL k independent reruns of a task succeed. The "
        "paper runs every task four times at temperature 0 (§4.1) and reads k = 1..4 "
        "(Figure 3). A model that passes 4 runs out of 4 is consistent; one that passes "
        "3 of 4 has pass^4 = 0 on that task.",
        size=12.5,
        color=TEXT,
        ls=1.2,
    ),
)
kv_rows(
    s,
    M,
    4.35,
    5.98,
    [
        (
            "Why a reliability metric",
            "Single-run scores hide erratic failures; pass^k declines as k grows "
            "exactly when success is inconsistent (Figure 3's slopes).",
        ),
        (
            "How we report it",
            "Our Part-2 sweeps use the same k=4 with seed 300; the harness computes the "
            "unbiased estimator C(s,k)/C(n,k) over each task's trials, averaged over "
            "tasks.",
        ),
    ],
    lead_size=13.5,
    desc_size=12,
    gap=0.18,
)
rows = [
    ("gpt-4.1 domain", "pass^1", "pass^2", "pass^3", "pass^4"),
    ("retail", "0.74", "0.64", "0.58", "0.53"),
    ("airline", "0.56", "0.46", "0.42", "0.40"),
    ("telecom", "0.34", "0.26", "0.22", "0.19"),
]
gt = s.shapes.add_table(4, 5, Inches(6.8), Inches(1.85), Inches(5.98), Inches(2.1)).table
gt.first_row = True
gt.horz_banding = False
for i, wd in enumerate([2.38, 0.9, 0.9, 0.9, 0.9]):
    gt.columns[i].width = Inches(wd)
for ri, row in enumerate(rows):
    gt.rows[ri].height = Inches(0.52)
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
                align=PP_ALIGN.LEFT if ci == 0 else PP_ALIGN.CENTER,
            )
        else:
            hot = ri == 3
            set_cell(
                c,
                val,
                size=12,
                bold=ci in (0, 4),
                color=ACC_INK if hot and ci > 0 else TEXT,
                fill=ACC_TINT if hot else (BG_LIGHT if ri % 2 == 1 else CARD),
                align=PP_ALIGN.LEFT if ci == 0 else PP_ALIGN.CENTER,
            )
add_text(
    s,
    6.8,
    4.1,
    5.98,
    0.3,
    para("gpt-4.1 pass^k by domain (paper Figure 3)", size=12, color=BODY),
)
rect(s, 6.8, 4.55, 5.98, 2.1, CARD, radius=0.05)
add_text(s, 7.1, 4.75, 5.38, 0.3, para("Read the slopes", size=14.5, bold=True, color=PRIMARY))
yy = 5.08
for txt in [
    "retail falls 0.74 → 0.53 from k=1 to k=4 - one in four\nruns fails somewhere;",
    "telecom starts lowest (0.34) and falls fastest (0.19):\nleast consistent domain "
    "(§4.2);",
    "temperature 0 does not make runs deterministic - hence k reruns.",
]:
    yy += bullet(s, 7.1, yy, 5.38, txt, size=12, ls=1.12, hh=0) + 0.11
notes(
    s,
    "Source: tau2-bench paper §4.1 ('Each task is run four times, maintaining a "
    "consistent LLM temperature of 0') and Figure 3 (pass^k curves; the gpt-4.1 panel "
    "labels 0.74/0.64/0.58/0.53 retail, 0.56/0.46/0.42/0.40 airline, "
    "0.34/0.26/0.22/0.19 telecom). §4.2: 'as k increases, the pass^k scores decline "
    "more rapidly for telecom'. The C(s,k)/C(n,k) estimator is the harness metric we "
    "use in Part 2 (tau2-bench/RESULTS.md §1 headline-table note), not a paper formula "
    "- say 'the harness's estimator' if asked. Presenter: Part 1.",
)

# ================= SLIDE 9 — the paper: reported results (P1) =================
s = slide()
header(
    s,
    "THE PAPER · §4.1-§4.2 RESULTS",
    "What the paper reports: four models, one user simulator",
    "P1",
    page=9,
    source="Source: tau2-bench paper §4.1 (settings, costs) and §4.2 + Figure 3 (pass^1)",
)
rows = [
    ("pass^1", "gpt-4.1", "gpt-4.1-mini", "o4-mini", "claude-3.7-sonnet"),
    ("retail", "0.74", "0.66", "0.71", "0.79"),
    ("airline", "0.56", "0.51", "0.59", "0.50"),
    ("telecom", "0.34", "0.44", "0.42", "0.49"),
]
gt = s.shapes.add_table(4, 5, Inches(M), Inches(1.85), Inches(CW), Inches(2.1)).table
gt.first_row = True
gt.horz_banding = False
for i, wd in enumerate([2.53, 2.4, 2.4, 2.4, 2.5]):
    gt.columns[i].width = Inches(wd)
for ri, row in enumerate(rows):
    gt.rows[ri].height = Inches(0.52)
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
                align=PP_ALIGN.LEFT if ci == 0 else PP_ALIGN.CENTER,
            )
        else:
            hot = ci == 1 and ri > 0
            set_cell(
                c,
                val,
                size=12,
                bold=ci == 0 or hot,
                color=ACC_INK if hot else TEXT,
                fill=ACC_TINT if hot else (BG_LIGHT if ri % 2 == 1 else CARD),
                align=PP_ALIGN.LEFT if ci == 0 else PP_ALIGN.CENTER,
            )
stat_card(
    s,
    M,
    4.35,
    3.94,
    1.45,
    "74 / 56 / 34",
    "gpt-4.1 pass^1 on retail / airline / telecom - the paper's own headline drop "
    "(§4.2)",
    vcolor=ACC_DEEP,
    vsize=22,
)
stat_card(
    s,
    M + 4.145,
    4.35,
    3.94,
    1.45,
    "~50%",
    "telecom pass^1 for the other three models; claude-3.7's 49% is on par with its "
    "airline (§4.2)",
    vsize=22,
)
stat_card(
    s,
    M + 8.29,
    4.35,
    3.94,
    1.45,
    "$0.086 / $0.059",
    "agent / user-simulator cost per task for the gpt-4.1 pair; ~$40 runs all domains "
    "once (§4.1)",
    vsize=19,
)
rect(s, M, 6.05, CW, 0.65, CARD, radius=0.1)
add_text(
    s,
    M + 0.3,
    6.05,
    CW - 0.6,
    0.65,
    para(
        "Settings: user simulator = gpt-4.1-2025-04-14 for every agent; four agents "
        "evaluated; four runs per task at temperature 0; all calls via LiteLLM (§4.1).",
        size=12,
        color=TEXT,
        ls=1.12,
    ),
    anchor=MSO_ANCHOR.MIDDLE,
)
notes(
    s,
    "Source: tau2-bench paper §4.1 (model list gpt-4.1-mini-2025-04-14, "
    "gpt-4.1-2025-04-14, o4-mini-2025-04-16, claude-3-7-sonnet-20250219; user simulator "
    "gpt-4.1-2025-04-14; temperature 0; four runs; LiteLLM; costs $0.086/$0.059 per "
    "task and ~$40 for all domains at 1 trial) and §4.2 + Figure 3 (the twelve pass^1 "
    "values in the table: gpt-4.1 0.74/0.56/0.34; o4-mini 0.71/0.59/0.42; gpt-4.1-mini "
    "0.66/0.51/0.44; claude-3.7-sonnet 0.79/0.50/0.49). Prose anchor: 'gpt-4.1 pass^1 "
    "drops from 74%/56% for retail and airline respectively to 34% for telecom' (§4.2). "
    "This is the baseline our Part-2 reproduction stands beside (slide 15's paper "
    "column). Presenter: Part 1.",
)

# ================= SLIDE 10 — the paper: dual-control drop (P1) =================
s = slide()
header(
    s,
    "THE PAPER · §4.2 ABLATIONS, FIGURE 4",
    "Guiding the user is the bottleneck",
    "P1",
    page=10,
    source="Source: tau2-bench paper §4.2 (ablation analysis) and Figures 4-5",
)
rows = [
    ("Telecom pass^1", "gpt-4.1", "o4-mini"),
    ("Default (dual control)", "0.34", "0.42"),
    ("No-User (agent has all tools)", "0.52", "0.67"),
    ("Oracle Plan (solution given)", "0.73", "0.96"),
]
gt = s.shapes.add_table(4, 3, Inches(M), Inches(1.85), Inches(7.1), Inches(2.1)).table
gt.first_row = True
gt.horz_banding = False
for i, wd in enumerate([4.1, 1.5, 1.5]):
    gt.columns[i].width = Inches(wd)
for ri, row in enumerate(rows):
    gt.rows[ri].height = Inches(0.52)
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
                align=PP_ALIGN.LEFT if ci == 0 else PP_ALIGN.CENTER,
            )
        else:
            hot = ri == 1
            set_cell(
                c,
                val,
                size=12,
                bold=ci == 0 or hot,
                color=ACC_INK if hot and ci > 0 else TEXT,
                fill=ACC_TINT if hot else (BG_LIGHT if ri % 2 == 1 else CARD),
                align=PP_ALIGN.LEFT if ci == 0 else PP_ALIGN.CENTER,
            )
add_text(
    s,
    M,
    4.05,
    7.1,
    0.3,
    para("three modes, original policy (Figure 4, left)", size=12, color=BODY),
)
stat_card(
    s,
    M,
    4.45,
    3.4,
    1.4,
    "-18 pts",
    "gpt-4.1: No-User 0.52 → Default 0.34 (§4.2)",
    vcolor=ACC_DEEP,
    vsize=22,
)
stat_card(
    s,
    M + 3.7,
    4.45,
    3.4,
    1.4,
    "-25 pts",
    "o4-mini: No-User 0.67 → Default 0.42 (§4.2)",
    vcolor=ACC_DEEP,
    vsize=22,
)
rect(s, M, 6.1, CW, 0.66, ACC_TINT, radius=0.12)
add_text(
    s,
    M + 0.3,
    6.1,
    CW - 0.6,
    0.66,
    para(
        "Paper's own words: LLMs 'still face significant challenges when solving "
        "problems with an active user who shares control of the environment' (§4.2).",
        size=12.5,
        bold=True,
        color=ACC_INK,
        ls=1.1,
    ),
    anchor=MSO_ANCHOR.MIDDLE,
)
rect(s, 7.85, 1.85, 4.93, 4.1, CARD, radius=0.05)
add_text(s, 8.15, 2.07, 4.35, 0.3, para("More from the ablations", size=14.5, bold=True, color=PRIMARY))
yy = 2.52
for txt in [
    "Oracle Plan beats Default for both models - and more so\nfor o4-mini (§4.2);",
    "A workflow-style policy helps Default and No-User, but\nhurts Oracle Plan for both "
    "models (§4.2);",
    "More actions per task → lower pass^1, near zero past 7\nactions in Default mode "
    "(Figure 5);",
    "More sub-tasks per task → lower pass^1: a natural\ndifficulty scale (§4.2).",
]:
    yy += bullet(s, 8.15, yy, 4.35, txt, size=12, ls=1.14, hh=0) + 0.14
notes(
    s,
    "Source: tau2-bench paper §4.2 (ablation analysis: Default / No-User / Oracle Plan "
    "definitions; '18% drop for gpt-4.1 and 25% drop for o4-mini'; workflow-policy "
    "effect; actions/sub-tasks scaling) and Figure 4 left (telecom pass^1: gpt-4.1 "
    "0.34/0.52/0.73, o4-mini 0.42/0.67/0.96, original policy) and Figure 5 ('close to "
    "zero for > 7 actions in Default mode'). The quote is from §4.2 verbatim. "
    "Presenter: Part 1.",
)

# ================= SLIDE 11 — the paper: user-simulator quality (P1) =================
s = slide()
header(
    s,
    "THE PAPER · §4.3 BENCHMARK RELIABILITY",
    "The paper audits its own user simulator",
    "P1",
    page=11,
    source="Source: tau2-bench paper §4.3 (user simulator quality evaluation, Table 2) "
    "and §4.2 (personas)",
)
rows = [
    ("Domain", "Conversations", "Critical errors", "Benign errors", "Total errors"),
    ("airline", "100", "13 (13%)", "34 (34%)", "47 (47%)"),
    ("retail", "50", "6 (12%)", "14 (28%)", "20 (40%)"),
    ("telecom", "50", "3 (6%)", "5 (10%)", "8 (16%)"),
]
gt = s.shapes.add_table(4, 5, Inches(M), Inches(1.85), Inches(7.1), Inches(2.1)).table
gt.first_row = True
gt.horz_banding = False
for i, wd in enumerate([1.7, 1.6, 1.3, 1.3, 1.2]):
    gt.columns[i].width = Inches(wd)
for ri, row in enumerate(rows):
    gt.rows[ri].height = Inches(0.52)
    for ci, val in enumerate(row):
        c = gt.cell(ri, ci)
        if ri == 0:
            set_cell(
                c,
                val,
                size=11.5,
                bold=True,
                color=BG_LIGHT,
                fill=PRIMARY,
                align=PP_ALIGN.LEFT if ci == 0 else PP_ALIGN.CENTER,
            )
        else:
            good = row[0] == "telecom"
            set_cell(
                c,
                val,
                size=12,
                bold=ci == 0,
                color=ACC_INK if good and ci >= 2 else TEXT,
                fill=ACC_TINT if good else (BG_LIGHT if ri % 2 == 1 else CARD),
                align=PP_ALIGN.LEFT if ci == 0 else PP_ALIGN.CENTER,
            )
kv_rows(
    s,
    M,
    4.35,
    7.1,
    [
        (
            "How it was measured",
            "Two human annotators per conversation, judging each user turn on four "
            "criteria (guidelines, instructions, tool use, conversational continuity); "
            "errors split into task-critical and task-benign (§4.3).",
        ),
        (
            "Why telecom is better",
            "Its structured interface and clear user action space constrain the "
            "simulator - 16% total error rate vs 40-47% on the older domains (§4.3).",
        ),
    ],
    lead_size=14,
    desc_size=12,
    gap=0.18,
)
rect(s, 7.85, 1.85, 4.93, 4.85, CARD, radius=0.05)
add_text(s, 8.15, 2.07, 4.35, 0.3, para("Personas matter too", size=14.5, bold=True, color=PRIMARY))
yy = 2.5
for txt in [
    "Agents do better with the Easy persona than the Hard one\n(Figure 7);",
    "No persona at all (None) performs on par with - or below -\nthe Hard persona "
    "(§4.2);",
    "The paper's lesson: test with well-defined user personas\nbefore real deployment "
    "(§4.2);",
    "Openly admitted in §5: 'Works remains to be done to\nimprove the user simulator' "
    "- tools helped telecom, but the\nolder domains are unsolved.",
]:
    yy += bullet(s, 8.15, yy, 4.35, txt, size=12, ls=1.15, hh=0) + 0.14
notes(
    s,
    "Source: tau2-bench paper §4.3 - the error taxonomy (critical = preclude task "
    "completion, benign = do not), two annotators per conversation, four assessment "
    "criteria, and Table 2 verbatim (airline 100 conversations 13% critical / 34% "
    "benign / 47% total; retail 50 / 12% / 28% / 40%; telecom 50 / 6% / 10% / 16%). "
    "Persona findings: §4.2 ('Impact of user persona', Figure 7). Conclusion quote: §5. "
    "These are the 16%/6% telecom thresholds our Part-2 human-audit condition targets "
    "(DECISION.md Condition 5; slide 26). Presenter: Part 1.",
)

# ================= SLIDE 12 — strengths, our view (P1) =================
s = slide()
header(
    s,
    "OUR VIEW OF THE PAPER · STRENGTHS",
    "Strengths - each backed by our own measurements",
    "P1",
    page=12,
    source="Sources: our receipts cited per row - tau2-bench/RESULTS.md, "
    "tau2-bench/poc/ecommerce4/README.md, paper §3-§4",
)
kv_rows(
    s,
    M,
    1.8,
    CW,
    [
        (
            "Dual control is real, not cosmetic",
            "On our inherited dual-control domain, every failing unit fails the same "
            "way: the agent never guides the user to the user-side write (F2; "
            "tau2-bench/RESULTS.md:66). The design measures what it claims.",
        ),
        (
            "Runnable and reproducible by outsiders",
            "MIT-licensed code, pinned commits, one command per sweep: we ran 4,956 "
            "simulations end-to-end on a $0 path and both batches pass offline gates "
            "(93 + 176 checks, exit 0; RESULTS.md:100, :189).",
        ),
        (
            "Tasks are verified by construction",
            "The {f_init, f_sol, f_assert} contract with automatic solvability checking "
            "(§3.2) is the paper's best idea - we reused it verbatim for our own "
            "generator and it scales (120 tasks, 728/728 checks).",
        ),
        (
            "It audits its own weakest part",
            "§4.3 measures the user simulator with two human annotators per "
            "conversation instead of assuming it works - rare honesty in a benchmark "
            "paper.",
        ),
        (
            "Reliability is a first-class metric",
            "pass^k over four reruns exposes inconsistency that single-run scores hide "
            "(§4.1, Figure 3) - our reproduction reports the same shape.",
        ),
    ],
    lead_size=14.5,
    desc_size=12,
    gap=0.16,
)
notes(
    s,
    "Team's view (Andrei Mihai VISALON + Antonio LIPAN), each strength pinned to a "
    "receipt we measured or ran ourselves: F2 = tau2-bench/RESULTS.md:66; reproduction "
    "and gates = RESULTS.md §1/§7 (2,104 + 2,852 sims, verify_fullrun.py exit 0 at "
    ":100/:189); generator reuse = tau2-bench/poc/ecommerce4/README.md (120 tasks, "
    "728/728 checks on v2.0.0 @ cc1df47); paper's own audit = §4.3 + Table 2; pass^k = "
    "§4.1 + Figure 3. Paper-side claims (§3.2 contract, §4.3 audit) come from the "
    "paper; the evidence that they matter comes from our runs. Presenter: Part 1.",
)

# ================= SLIDE 13 — weaknesses, our view (P1) =================
s = slide()
header(
    s,
    "OUR VIEW OF THE PAPER · WEAKNESSES",
    "Weaknesses - each backed by a measured receipt",
    "P1",
    page=13,
    source="Sources: our receipts cited per row - tau2-bench/RESULTS.md §3/§7, "
    "DECISION.md §9, paper Table 1 and §5",
)
kv_rows(
    s,
    M,
    1.8,
    CW,
    [
        (
            "Communication scoring is brittle at the string level",
            "The shipped harness scores the paper's communication-info check as a "
            "literal substring match; on our custom domain every failure of both models "
            "is a pure wording miss with the database correct (13/14 GLM, 12/12 grok, "
            "zero wrong writes; F1; RESULTS.md §3, §7.3).",
        ),
        (
            "The user simulator drifts, and the paper says so",
            "Our only database mismatch in 56 GLM units came from the simulated user "
            "changing its mind (cancel to re-order) - a drift the gold database cannot "
            "model (RESULTS.md §3). The paper concedes: 'Works remains to be done to "
            "improve the user simulator' (§5).",
        ),
        (
            "Saturation risk on the older domains",
            "Paper gpt-4.1 already scores 74% (retail) and 56% (airline); our "
            "model-substituted pair lands 81-89% pass^1 there (RESULTS.md §1, §7.1) - "
            "little headroom left to separate frontier models.",
        ),
        (
            "Small task counts, wide uncertainty",
            "Airline ships 50 tasks and each pass^4 rests on 4 trials per task "
            "(Table 1, §4.1); our rigor note requires confidence intervals before any "
            "comparison is quoted as ranking (DECISION.md §9).",
        ),
        (
            "Harness churn between versions",
            "v1.0.1 and v2.0.0 differ enough (task loaders, policies) that a cross-model "
            "table mixing them is confounded - we banned the mix and owe a same-version "
            "rerun (F3; RESULTS.md §7.2 caveats).",
        ),
    ],
    lead_size=14.5,
    desc_size=12,
    gap=0.16,
)
notes(
    s,
    "Team's view (Part 1 presenters), each weakness pinned to a receipt: substring "
    "scoring = the repo's CommunicateEvaluator (communicate_scoring=substring, pinned "
    "in both our batches), artifact measured at RESULTS.md:51-64 (GLM 13/14) and "
    ":140-148 (grok 12/12); user-simulator drift = RESULTS.md §3 Finding 1 "
    "(coupon_task_2 trial 1) and paper §5 quote; saturation = paper §4.2 (74/56) vs "
    "our RESULTS.md §1/§7.1 (GLM 87.06/89.0 pass^1 retail/airline; grok 81.14/79.0); "
    "task counts = paper Table 1 (50 airline tasks) + §4.1 (four runs); our CI rule = "
    "DECISION.md §9.1 and Condition 3; version confound = RESULTS.md §7.2 caveats "
    "(F3). The substring weakness is a harness-implementation point (v2.0.0), not a "
    "claim the paper text makes - present it as such. Presenter: Part 1.",
)

# ================= SLIDE 14 — paper vs our contribution (P1) =================
s = slide()
header(
    s,
    "BRIDGE · PART 1 → PART 2",
    "What the paper ships vs what we add",
    "P1",
    page=14,
    source="Sources: paper §3-§4 (left column) · our lanes' RESULTS files and "
    "ecommerce4 README (right column)",
)
rect(s, M, 1.8, 5.98, 4.45, CARD, radius=0.05)
add_text(
    s, M + 0.3, 2.0, 5.38, 0.3, para("The paper ships (§3-§4)", size=14.5, bold=True, color=PRIMARY)
)
yy = 2.42
for txt in [
    "a dual-control Dec-POMDP harness where agent and user\nboth act (§3.1);",
    "three domains - retail, airline, telecom - with telecom's\n30 user tools "
    "(Table 1);",
    "a compositional, auto-verified task generator (2,285 tasks;\n§3.2);",
    "a human-audited user-simulator quality measurement (§4.3);",
    "four-model pass^k results incl. the 18/25-pt dual-control\ndrop (§4.2, Figure 4).",
]:
    yy += bullet(s, M + 0.3, yy, 5.38, txt, size=12, ls=1.15, hh=0) + 0.14
rect(s, 6.8, 1.8, 5.98, 4.45, ACC_TINT, radius=0.05)
add_text(
    s, 7.1, 2.0, 5.38, 0.3, para("We add (Part 2, slides 15-29)", size=14.5, bold=True, color=ACC_DEEP)
)
yy = 2.42
for txt in [
    "an end-to-end reproduction with two substituted models\n(4,956 gated sims) beside "
    "the paper's numbers;",
    "an autopsy of the evaluator: the substring artifact on\ntwo models (F1);",
    "a controlled chunked-judge experiment on 148 public\ntraces (F5);",
    "a cross-taxonomy study of two failure taxonomies over\n33,889 sessions (F7/F8);",
    "a new dual-control store domain: generated tasks +\ncustomer-side tools "
    "(v1 built, uncalibrated).",
]:
    yy += bullet(s, 7.1, yy, 5.38, txt, size=12, ls=1.15, hh=0) + 0.14
rect(s, M, 6.42, CW, 0.62, CARD, radius=0.12)
add_text(
    s,
    M + 0.3,
    6.42,
    CW - 0.6,
    0.62,
    para(
        "Same benchmark, same scorer discipline: our numbers stand beside the paper's, "
        "never replacing them - and Part 2 says which model produced every number.",
        size=12,
        color=TEXT,
        ls=1.1,
    ),
    anchor=MSO_ANCHOR.MIDDLE,
)
notes(
    s,
    "Left column is paper content (§3.1 Dec-POMDP, Table 1, §3.2 generator, §4.3 "
    "audit, §4.2 results). Right column is the team's contribution, each item "
    "delivered in a Part-2 slide: reproduction (slide 15), evaluator audit (16), TRAIL "
    "instrument + judge experiment (17-20), contributions v1 (21-22), cross-taxonomy "
    "(23-24), honesty + pilot (25-26), demo/budget/limitations (27-29). Model "
    "substitution (grok-4.7, GLM-5.3 instead of the paper's gpt-4.1/o4-mini) is the "
    "framing rule from DECISION.md Condition 6 - no funded frontier key exists. "
    "Presenter: Part 1 closes here; Part 2 (Victor MURA + Natalia MOROZ) takes over.",
)

# ================= SLIDE 15 — reproduction, gated (P2) =================
s = slide()
header(
    s,
    "THE CONTRIBUTION · REPRODUCTION",
    "tau2-bench reproduced end-to-end, gated green",
    "P2",
    page=15,
    source="Source: tau2-bench/RESULTS.md §1 (lines 16-25), §7.1 (lines 110-119), "
    ":100, :189 · paper column: paper §4.2 / Figure 3",
)
stat_card(
    s,
    M,
    1.7,
    3.94,
    1.15,
    "2,104",
    "GLM-5.3 sims - v1.0.1, 8 domains, k=4, seed 300 (§1 table total)",
    vsize=23,
)
stat_card(
    s,
    M + 4.145,
    1.7,
    3.94,
    1.15,
    "2,852",
    "grok-4.7 sims - v2.0.0, 8 domains, k=4 (4,956 total)",
    vsize=23,
)
stat_card(
    s,
    M + 8.29,
    1.7,
    3.94,
    1.15,
    "93 + 176 PASS",
    "offline verify gates, both exit 0, 0 FAIL - VERIFY OK (both batches)",
    vcolor=ACC_DEEP,
    vsize=23,
)
rows = [
    ("Domain", "GLM v1.0.1 pass^4", "grok v2.0.0 pass^4", "paper gpt-4.1 pass^1"),
    ("mock", "0.6000", "0.8000", "-"),
    ("airline", "0.8600", "0.6000", "0.56"),
    ("retail", "0.7281", "0.5789", "0.74"),
    ("telecom", "0.8421", "0.5351", "0.34"),
    ("telecom-workflow", "0.8333", "0.6053", "-"),
    ("banking_knowledge", "0.1649", "0.0825", "-"),
    ("intake", "- (v2.0.0 only)", "0.1950", "-"),
    ("ecommerce_poc (inherited)", "0.8462", "-", "-"),
    ("ecommerce2 (our v1 domain)", "0.5714", "-", "-"),
    ("ecommerce3 (v2.0.0 port)", "-", "0.7857", "-"),
]
gt = s.shapes.add_table(11, 4, Inches(M), Inches(3.0), Inches(CW), Inches(3.35)).table
gt.first_row = True
gt.horz_banding = False
for i, wd in enumerate([3.6, 2.9, 2.9, 2.83]):
    gt.columns[i].width = Inches(wd)
for ri, row in enumerate(rows):
    gt.rows[ri].height = Inches(0.3)
    for ci, val in enumerate(row):
        c = gt.cell(ri, ci)
        if ri == 0:
            set_cell(c, val, size=11.5, bold=True, color=BG_LIGHT, fill=PRIMARY)
        else:
            hi = row[0].startswith("ecommerce2") or row[0].startswith("ecommerce3")
            set_cell(
                c,
                val,
                size=11.5,
                bold=ci == 0,
                color=ACC_INK if hi and ci == 0 else (PRIMARY if ci == 0 else TEXT),
                fill=ACC_TINT if hi else (BG_LIGHT if ri % 2 == 1 else CARD),
                align=PP_ALIGN.LEFT if ci == 0 else PP_ALIGN.CENTER,
            )
add_text(
    s,
    M,
    6.44,
    CW,
    0.6,
    para(
        "pass^k = the probability that all k reruns of a task succeed (harness estimator "
        "C(s,k)/C(n,k), averaged over tasks); k=4, seed 300.\n"
        "Custom domains: ecommerce_poc = inherited prototype · ecommerce2 = our v1 domain "
        "· ecommerce3 = its v2.0.0 port; all momentstudio-derived.\n"
        "Rows mix two harness versions - banned for model comparisons (Condition 3); the "
        "paper column is gpt-4.1 pass^1, a reference point.",
        size=10.5,
        color=BODY,
        ls=1.12,
    ),
)
notes(
    s,
    "Source: tau2-bench/RESULTS.md - GLM headline table §1 (lines 16-25), grok "
    "headline table §7.1 (lines 110-119), gate receipts :100 (93 PASS / 0 FAIL, v1.0.1 "
    "batch) and :189 (176 PASS / 0 FAIL, covers BOTH batches). Sims reconciliation "
    "(2026-12-16): the §1 table sums to 2,104 and the lane's results/summary.json plus "
    "every per-domain results.json were re-summed this pass: 2,104 exactly (grok: "
    "2,852); RESULTS.md:29's prose '2,344' is 240 higher and does not reconcile - the "
    "table and artifacts win, and RESULTS.md stays as recorded (evidence file). Paper "
    "column: §4.2 prose (74% retail / 56% airline / 34% telecom with gpt-4.1 in both "
    "roles) - pass^1, different models, different k: a baseline to stand beside, not a "
    "controlled comparison (RESULTS.md §1 'Paper anchor' paragraph). Domain list: mock "
    "+ the 5 shipped domains the paper's harness carries beyond the paper's three "
    "(telecom-workflow, banking_knowledge, intake are repository additions) + our "
    "custom domains (§2). Version confound: RESULTS.md §7.2 caveats; Condition 3: "
    "DECISION.md §4. Precision: our columns are the receipts' exact values at four "
    "decimals; the paper column is quoted at the paper's two-decimal precision. "
    "Presenter: Part 2 (Victor MURA + Natalia MOROZ).",
)

# ================= SLIDE 16 — evaluator audit: substring artifact (P2) =================
s = slide()
header(
    s,
    "THE CONTRIBUTION · EVALUATOR AUDIT (FINDING F1)",
    "Perfect actions, failed runs - the scorer's fault",
    "P2",
    page=16,
    source="Source: tau2-bench/RESULTS.md:51-64 (GLM 13/14), :140-148 (grok 12/12)",
)
stat_card(
    s,
    M,
    1.75,
    3.94,
    1.45,
    "13 / 14",
    "GLM-5.3 failing units that are pure COMMUNICATE-substring misses (custom domain)",
    vsize=24,
)
stat_card(
    s,
    M + 4.145,
    1.75,
    3.94,
    1.45,
    "12 / 12",
    "grok-4.7 failing units - identical taxonomy, deterministic per task",
    vsize=24,
)
stat_card(
    s,
    M + 8.29,
    1.75,
    3.94,
    1.45,
    "0 wrong writes",
    "zero failed write-action checks; the DB is correct on all 13 + 12 misses",
    vcolor=ACC_DEEP,
    vsize=24,
)
rect(s, M, 3.32, CW, 0.6, CARD, radius=0.16)
add_text(
    s,
    M + 0.25,
    3.32,
    CW - 0.5,
    0.6,
    para(
        "Reading the cards: a unit = one scored task-trial · db_match = True means the "
        "final database state matched the expected state.\n[DB, COMMUNICATE] = the "
        "domain's two reward criteria families (slide 7).",
        size=11,
        color=BODY,
        ls=1.15,
    ),
    anchor=MSO_ANCHOR.MIDDLE,
)
kv_rows(
    s,
    M,
    4.08,
    7.0,
    [
        (
            "What the scorer does",
            "The harness's CommunicateEvaluator (substring mode, pinned in both our "
            "runs) matches the expected info as a literal substring - acceptable "
            "wording still fails.",
        ),
        (
            "What we measured",
            "Both models hold a perfect action policy against the store's rules; "
            "pass^4 is dominated by substring luck, and the cross-model delta is all "
            "wording.",
        ),
        (
            "What is owed before we quote it",
            "Today the finding rests on one self-authored domain (n=1); Condition 2 "
            "runs the autopsy on the SHIPPED airline domain (50 of 50 tasks scored "
            "[DB, COMMUNICATE]) first.",
        ),
    ],
    lead_size=13,
    desc_size=11.5,
    gap=0.12,
)
rect(s, 7.85, 4.08, 4.93, 2.37, CARD, radius=0.05)
add_text(s, 8.15, 4.26, 4.35, 0.3, para("Why it matters", size=14.5, bold=True, color=PRIMARY))
yy = 4.64
for txt in [
    "A benchmark that fails correct agents on phrasing measures the evaluator, "
    "not the agent.",
    "The harness itself ships a semantic scorer option in v2.0.0 - our A/B "
    "quantifies what that fix was worth.",
    "Demo beat: this slide plus slides 18-19 run fully offline - no key needed at "
    "defense time.",
]:
    yy += bullet(s, 8.15, yy, 4.35, txt, size=11.5, ls=1.14, hh=0) + 0.12
notes(
    s,
    "Source: tau2-bench/RESULTS.md:51-64 (GLM custom-domain autopsy, 13/14 failing "
    "units) and :140-148 (grok analyze_failures3.py over 56 ecommerce3 sims: 44 pass, "
    "12 fail, all 12 substring misses, db_match=True, zero failed action checks). GLM "
    "detail: 0 failed write-action checks over all 56 units; DB matched on 13 of the 14 "
    "failing units - the 14th (coupon_task_2, trial 1) is user-simulator drift, not a "
    "wrong write (RESULTS.md §3, Finding 1). Condition 2 and the airline fact (50 of 50 "
    "tasks use [DB, COMMUNICATE]; retail 0/114): DECISION.md §4 and research-sota.md "
    "§1.4 (line 62). Not on the slide: RESULTS.md §9 adds a third agent model "
    "(nemotron-3-ultra, 56 sims, not enrolled in the offline gate) with the same shape - "
    "16/16 failures carry a substring miss, 0 failed action checks, DB matched 15/16. "
    "The five reward criteria families are the paper's §3.3 (slide 7). Presenter: "
    "Part 2.",
)

# ================= SLIDE 17 — TRAIL as an instrument (P2) =================
s = slide()
header(
    s,
    "THE CONTRIBUTION · A SECOND INSTRUMENT: TRAIL",
    "TRAIL: low agreement, loud noise floor",
    "P2",
    page=17,
    source="Sources: trail/RESULTS.md §1 (lines 31-37) · DECISION.md §10.1 (cross-model "
    "agreement)",
)
rect(s, M, 1.72, CW, 0.92, CARD, radius=0.08)
add_text(
    s,
    M + 0.25,
    1.72,
    CW - 0.5,
    0.92,
    para(
        "Reading this slide: weighted F1 = agreement on the error CATEGORY · location "
        "accuracy = the judge points at the right span ·\njoint = both right · Jaccard "
        "= label-set overlap · GAIA and SWE Bench = two public agent-benchmark trace "
        "sets (117 + 31 traces)\nanyone can download - the public half of TRAIL's "
        "data.",
        size=11,
        color=BODY,
        ls=1.15,
    ),
    anchor=MSO_ANCHOR.MIDDLE,
)
stat_row4(
    s,
    2.8,
    1.62,
    [
        (
            "148",
            "public gold traces:\n117 GAIA + 31 SWE -\nthe benchmark half\nanyone can "
            "touch",
            PRIMARY,
        ),
        (
            "0.0905",
            "union-148 joint accuracy of the\npaper-style flat judge\n(glm-5.3 / "
            "nemotron mix)",
            PRIMARY,
        ),
        (
            "2.1x",
            "annotator noise floor:\nsingle-model location acc\n0.4419 (glm-5.3, n=33) "
            "vs\n0.2064 (nemotron, n=147)",
            ACC_DEEP,
        ),
        (
            "0.4517",
            "mean Jaccard, glm vs grok\nfull-overlap labels\n(n=206 same-hash pairs)",
            PRIMARY,
        ),
    ],
    vsize=24,
)
kv_rows(
    s,
    M,
    4.62,
    7.0,
    [
        (
            "Gold agreement is the ceiling, not the floor",
            "Weighted F1 0.3683, location 0.2472, joint 0.0905 across the 148 released "
            "traces - judging agent failures is genuinely hard, even for frontier "
            "models.",
        ),
        (
            "Single-annotator labels are evidence, not truth",
            "Same-task location accuracy differs 2.1x between frontier annotators, and "
            "several cross-model kappa values are negative - which is why the semester "
            "plan adds a 2-annotator human audit.",
        ),
    ],
    lead_size=14,
    desc_size=12,
    gap=0.18,
)
rect(s, 7.85, 4.62, 4.93, 1.83, CARD, radius=0.05)
add_text(s, 8.15, 4.8, 4.35, 0.3, para("TRAIL in one line", size=14.5, bold=True, color=PRIMARY))
add_text(
    s,
    8.15,
    5.18,
    4.35,
    1.15,
    para(
        "A 20-class error taxonomy + LLM judge for agent traces (Patronus AI, "
        "arXiv:2505.08638). Supporting lane for the course - gated public-repo leg "
        "only: its corpus half is private journals no teammate can access, so every "
        "TRAIL number here is the public gold set or a published aggregate.",
        size=11.5,
        color=TEXT,
        ls=1.16,
    ),
)
notes(
    s,
    "Source: trail/RESULTS.md §1 (lines 31-37): union-148 weighted F1 0.3683 / location "
    "0.2472 / joint 0.0905; single-model glm-5.3 (n=33) 0.3953/0.4419/0.1251 and "
    "nemotron-ultra (n=147) 0.3537/0.2064/0.0709. Cross-model Jaccard 0.4517 / "
    "exact-set 0.2573 (n=206): DECISION.md §10.1, receipts in INTEGRITY.md §5b. "
    "Negative kappas: trail/RESULTS.md:129-131. kappa = chance-corrected agreement "
    "(defined here in the notes; slide 23 uses it again). The 2-annotator human audit "
    "is Condition 5 (slide 26). Presenter: Part 2.",
)

# ================= SLIDE 18 — judge experiment I: controlled (P2) =================
s = slide()
header(
    s,
    "THE CONTRIBUTION · JUDGE EXPERIMENT I",
    "~90% of the lift is the model;\nlocation is the architecture",
    "P2",
    page=18,
    source="Source: trail/fullrun_hierarchical_judge.md §2-§3 (table lines 81-83; "
    "effects lines 103-104, 125)",
)
rows = [
    ("Judge configuration", "Model", "wF1", "Location", "Joint"),
    ("Flat (paper artifact)", "glm-5.3 / nemotron mix", "0.3683", "0.2472", "0.0905"),
    ("Flat control - paper prompt + flat capping", "grok-4.7 xhigh", "0.4920", "0.3858", "0.2065"),
    ("Hierarchical - windows, votes, reconcile", "grok-4.7 xhigh", "0.4489", "0.5406", "0.2190"),
]
gt = s.shapes.add_table(4, 5, Inches(M), Inches(1.95), Inches(CW), Inches(1.95)).table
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
add_text(
    s,
    M,
    4.0,
    CW,
    0.3,
    para(
        "Wilcoxon = a paired test over the same 148 traces; p < 0.05 = unlikely by "
        "chance · xhigh = the judge model's reasoning-effort setting.",
        size=11.5,
        color=BODY,
    ),
)
stat_card(
    s,
    M,
    4.45,
    3.94,
    1.3,
    "0.0905 → 0.2190",
    "headline joint-accuracy lift over the paper flat artifact (148-trace gold set)",
    vsize=19,
)
stat_card(
    s,
    M + 4.145,
    4.45,
    3.94,
    1.3,
    "~90% model",
    "the same-model flat control alone gives 0.1160 of the 0.1285 lift; the "
    "architecture's residual is +0.0125 (Wilcoxon p=0.80, n=148)",
    vcolor=ACC_DEEP,
    vsize=19,
)
stat_card(
    s,
    M + 8.29,
    4.45,
    3.94,
    1.3,
    "+0.155 location",
    "0.3858 to 0.5406, +40% relative - significant, Wilcoxon p=1.1e-08 (better on 65 / worse on 9)",
    vsize=19,
)
rect(s, M, 5.95, CW, 0.9, ACC_TINT, radius=0.1)
add_text(
    s,
    M + 0.3,
    5.95,
    CW - 0.6,
    0.9,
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
    "Condition 11: DECISION.md §4. Presenter: Part 2.",
)

# ================= SLIDE 19 — judge experiment II: mechanism (P2) =================
s = slide()
header(
    s,
    "THE CONTRIBUTION · JUDGE EXPERIMENT II · MECHANISM",
    "Windows, votes, reconcile -\nand why errors land in the right span",
    "P2",
    page=19,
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
bx, by, bw, bh, gap = M, 1.95, 2.78, 1.62, 0.37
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
    3.85,
    3.94,
    1.32,
    "0.3858 → 0.5406",
    "location accuracy, flat control vs hierarchical (same model, same 148 traces)",
    vsize=19,
)
stat_card(
    s,
    M + 4.145,
    3.85,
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
    3.85,
    3.94,
    1.32,
    "p = 1.1e-08",
    "Wilcoxon on the location effect - better on 65 traces, worse on 9",
    vsize=19,
)
rect(s, M, 5.4, CW, 1.3, CARD, radius=0.06)
add_text(
    s,
    M + 0.3,
    5.58,
    CW - 0.6,
    0.3,
    para("The mechanism, in one sentence", size=14, bold=True, color=PRIMARY),
)
add_text(
    s,
    M + 0.3,
    5.94,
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
    "Reconciliation drop rate 13%: same file §3. Presenter: Part 2.",
)

# ================= SLIDE 20 — judge experiment III: the price (P2) =================
s = slide()
header(
    s,
    "THE CONTRIBUTION · JUDGE EXPERIMENT III · THE PRICE",
    "Chunked judging costs precision and tokens",
    "P2",
    page=20,
    source="Source: trail/fullrun_hierarchical_judge.md §3 (findings 3-4; effects lines 103-107)",
)
stat_card(
    s,
    M,
    1.85,
    3.94,
    1.35,
    "0.4920 → 0.4489",
    "weighted F1, flat control vs hierarchical - chunking trades category precision for location",
    vsize=20,
)
stat_card(
    s,
    M + 4.145,
    1.85,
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
    1.85,
    3.94,
    1.35,
    "1.62x tokens",
    "68.7K vs 42.5K tokens/trace, and 2.93 calls/trace vs 1 - the architecture is not free",
    vsize=20,
)
kv_rows(
    s,
    M,
    3.5,
    7.0,
    [
        (
            "Macro-F1 is 0.391 - with no same-model baseline",
            "Macro-F1 averages classes equally, weighted F1 by support. The only flat "
            "macro-F1 on record is 0.297, from the glm/nemotron artifact - a different "
            "model, so that gap is not evidence for chunking (Condition 11).",
        ),
        (
            "When chunking is worth it",
            "When you need WHERE the failure is (debugging, triage, span-level "
            "feedback) and can afford the tokens; flat judging remains the cheaper "
            "instrument for aggregate class rates.",
        ),
        (
            "How we ship it",
            "Package the figures with the control adjacent (Condition 11) and reproduce "
            "the flat control on the public gold set over a $0 model-substituted path "
            "(a later packaging work package).",
        ),
    ],
    lead_size=14,
    desc_size=11.5,
    gap=0.16,
)
rect(s, 7.85, 3.5, 4.93, 2.85, CARD, radius=0.05)
add_text(s, 8.15, 3.7, 4.35, 0.3, para("The one-line summary", size=14.5, bold=True, color=PRIMARY))
add_text(
    s,
    8.15,
    4.15,
    4.35,
    1.9,
    para(
        # 14 pt, broken by hand: at this width the free wrap leaves lines at 97-99%
        "Finding F5: chunked judging fixes LOCATION,\nnot category agreement; ~90% of the "
        "joint\ngain is the model. It is quotable only with\nthe control attached - that "
        "discipline is why\nslide 18 shows all three rows, always.",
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
    "mixes model and architecture. F5 status + Condition 11: DECISION.md §10.3, §4; F5 "
    "is worded there with ~93% for the model share, the multiplicative-scale figure, "
    "and the summary card uses the plain share of the gain, 90.3% (see the notes of "
    "slide 18). Presenter: Part 2.",
)

# ================= SLIDE 21 — the two contributions, v1 built (P2) =================
s = slide()
header(
    s,
    "THE CONTRIBUTION · TWO MEASURED GAPS, TWO BUILDS",
    "Two measured gaps, two contributions - v1 built",
    "P2",
    page=21,
    source="Sources: DECISION.md §3-§4 · tau2-bench/RESULTS.md:66 (F2) · "
    "tau2-bench/poc/ecommerce4/README.md · AI_USAGE.md row 17",
)
cards = [
    (
        "Gap 1 - novelty (measured)",
        "The inherited estate is 14 hand-written custom tasks derived from our own "
        "momentstudio codebase - the project's internal review judged that they do not "
        "clear the novelty bar as a semester contribution.",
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
    "the pilot (Condition 4, slide 26) and the human audit (Condition 5). Presenter: "
    "Part 2.",
)

# ================= SLIDE 22 — generator design (P2) =================
s = slide()
header(
    s,
    "THE CONTRIBUTION · THE GENERATOR (VERSION 1, BUILT)",
    "Three functions, five checks, 120 validated tasks",
    "P2",
    page=22,
    source="Sources: DECISION.md §3 weeks 5-6 + Condition 1 · "
    "tau2-bench/poc/ecommerce4/README.md",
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
for txt in [
    "A task is written only after its replay passes five checks: broken before, no "
    "prefix fix, fixed after (the harness's own verify_task pattern), no spare step, "
    "every issue present.",
    "Pinned harness (v2.0.0 @ cc1df47): 728/728 checks - evaluator 1.0 on each "
    "reference, 0.0 on the empty run, a full orchestrated replay, a negative control.",
    "Fixes an authoring bug we inherited: today's date is now a field of the store "
    "database, so the date anchor cannot drift.",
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
    "prefix fix, fixed after) - the same verify-your-tasks pattern the paper's §3.2 "
    "describes (slide 6); current-date anchor bug at tau2-bench/RESULTS.md:62, "
    "coupon/VAT grep verification at research-sota.md:172. Version 1 (taskgen/, "
    "2026-12-05): tau2-bench/poc/ecommerce4/README.md - 14 issues in 5 groups, 674 "
    "combinations, 120 tasks at seed 20261205 (14/27/27/26/26 over 1-5 issues); "
    "receipts 720/720 per-task checks (setup, solvability, evaluator 1.0, empty 0.0, "
    "engine parity, orchestrated run) + 8 set checks = 728/728 on v2.0.0 @ cc1df47, "
    "and the repository gate at 100% coverage. Written by an AI workflow at the "
    "owner's request (AI_USAGE.md row 17). Not calibrated: no model has run on it. "
    "Presenter: Part 2.",
)

# ================= SLIDE 23 — cross-examination I: the join (P2) =================
s = slide()
header(
    s,
    "THE CONTRIBUTION · CROSS-EXAMINATION I (FINDINGS F7)",
    "Same failing sessions, different blind spots",
    "P2",
    page=23,
    source="Sources: corpus/CROSS_TAXONOMY.md:69-86 (join), :132 and :174 "
    "(associations) · HARNESS_INSIGHTS.md §4",
)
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
add_text(
    s,
    M,
    3.5,
    CW,
    0.3,
    para(
        "OR = odds ratio (how many times more likely the pair occurs than independent) "
        "· lift = versus statistical independence · rho = Spearman rank correlation.",
        size=11.5,
        color=BODY,
    ),
)
rect(s, M, 3.9, 5.98, 2.65, CARD, radius=0.05)
add_text(s, M + 0.3, 4.1, 5.38, 0.3, para("The 2x2, in full", size=14.5, bold=True, color=PRIMARY))
rows = [
    ("", "TRAIL flagged", "TRAIL clean"),
    ("MAST flagged", "519 (60.3%)", "157 (18.2%)"),
    ("MAST clean", "70 (8.1%)", "115 (13.4%)"),
]
gt = s.shapes.add_table(3, 3, Inches(M + 0.3), Inches(4.5), Inches(5.38), Inches(1.5)).table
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
    6.12,
    5.38,
    0.4,
    para("per-session severity correlates (Spearman rho = 0.376)", size=12, color=BODY),
)
rect(s, 6.8, 3.9, 5.98, 2.65, CARD, radius=0.05)
add_text(
    s, 7.1, 4.1, 5.38, 0.3, para("Two instruments, two monopolies", size=14.5, bold=True, color=PRIMARY)
)
yy = 4.52
for txt in [
    "TRAIL monopolizes infrastructure classes (provider failures, resource "
    "exhaustion) - MAST's modes do not model them.",
    "MAST monopolizes process pathology (step repetition, premature termination) - "
    "TRAIL's classes under-represent loops.",
    "So neither taxonomy subsumes the other; quoting rankings (not rates) is the "
    "honest cross-examination (Condition 12).",
]:
    yy += bullet(s, 7.1, yy, 5.38, txt, size=12, ls=1.15, hh=0) + 0.13
notes(
    s,
    "Sources: corpus/CROSS_TAXONOMY.md:69-86 (2x2 join: both-flagged 519 (60.3%), "
    "MAST-only 157 (18.2%), TRAIL-only 70 (8.1%), both-clean 115 (13.4%); kappa 0.333; "
    "Spearman 0.376), :132 and :174-177 (pair-level associations, written mode x class: "
    "MAST 1.5 Unaware of Termination x Resource Abuse - 56 of 108 sessions, lift 3.21, "
    "OR 8.69, q=1.4e-18. The 1.5 and 2.2 in that list are MAST mode numbers, not "
    "multipliers: mode 1.5 also pairs with Context Handling Failures / Goal Deviation / "
    "Task Orchestration, mode 2.2 with Instruction Non-compliance), restated in "
    "HARNESS_INSIGHTS.md §4-§5 and trail/RESULTS.md. kappa = chance-corrected "
    "agreement. Aggregates-only floor: DECISION.md Condition 13. Presenter: Part 2.",
)

# ================= SLIDE 24 — cross-examination II: fleet profile (P2) =================
s = slide()
header(
    s,
    "THE CONTRIBUTION · CROSS-EXAMINATION II (FINDING F8)",
    "One failure surface, 33,889 annotated sessions",
    "P2",
    page=24,
    source="Sources: HARNESS_INSIGHTS.md §2-§3, §5 (R1-R5) · mastscope/RESULTS.md:18, :85 "
    "(33,889)",
)
rect(s, M, 1.7, CW, 0.88, CARD, radius=0.08)
add_text(
    s,
    M + 0.25,
    1.7,
    CW - 0.5,
    0.88,
    para(
        "Where the sessions come from: the owner's own historical AI-assistant logs (about 45 "
        "runtimes - Claude,\nCodex, ZCode, Gemini, Grok, Cursor, ...), deduplicated by "
        "content hash. 'MAST-ok' = successfully annotated; a lane = one runtime\nfamily; "
        "'gated' = re-checked offline. Privacy floor: aggregates only, n<5 suppressed "
        "(Condition 13).",
        size=11.5,
        color=BODY,
        ls=1.15,
    ),
    anchor=MSO_ANCHOR.MIDDLE,
)
stat_row4(
    s,
    2.74,
    1.5,
    [
        ("33,889", "sessions with ≥1 user and ≥1\nassistant message - the whole\ncorpus "
         "annotation set (gated)", PRIMARY),
        ("65.2%", "of MAST-ok sessions carry ≥1\nfailure mode; 79.5% of TRAIL-ok\ncarry "
         "≥1 error class", PRIMARY),
        (
            "34.5%",
            "task_completed=yes: 11,209 of\n32,540 MAST-ok sessions\n(9,830 no, 11,501 no "
            "verdict)",
            ACC_DEEP,
        ),
        (
            "1.91 vs 2.45+",
            "labels per session, best lane vs\nfleet mean - the density spread\nbehind the "
            "two regimes",
            PRIMARY,
        ),
    ],
    vsize=23,
)
rect(s, M, 4.42, 5.98, 2.2, CARD, radius=0.05)
add_text(
    s, M + 0.3, 4.6, 5.38, 0.3, para("Two failure regimes", size=14.5, bold=True, color=PRIMARY)
)
yy = 4.98
for txt in [
    "Interactive Claude lane: 71% completion at the fleet's lowest error density "
    "(1.91 labels/session).",
    "Vault / rollout / automation lanes: 0-42% completion with Step Repetition at "
    "72.6-91.7% - the loop regime.",
    "Root-cause split: Reasoning 58.5% vs System Execution 23.0%; HIGH impact 38.9%.",
]:
    yy += bullet(s, M + 0.3, yy, 5.38, txt, size=11.5, ls=1.12, hh=0) + 0.09
rect(s, 6.8, 4.42, 5.98, 2.2, CARD, radius=0.05)
add_text(
    s, 7.1, 4.6, 5.38, 0.3, para("Top-5 ranked recommendations (R1-R5)", size=14.5, bold=True, color=PRIMARY)
)
recs = [
    ("R1", "repetition / loop circuit breaker - highest volume, every runtime"),
    ("R2", "explicit termination conditions; infra failures non-fatal"),
    ("R3", "gate 'done' behind an executed verification step"),
    ("R4", "fix tool-result consumption (TRAIL's #1 real-traffic class)"),
    ("R5", "clarify-first on under-specified tasks - biggest attached family"),
]
yy = 4.98
for tag, txt in recs:
    chip(s, 7.1, yy, 0.34, tag, fsize=11, radius=0.24)
    add_text(
        s, 7.56, yy - 0.01, 5.0, 0.34, para(txt, size=11.5, color=TEXT), anchor=MSO_ANCHOR.MIDDLE
    )
    yy += 0.32
notes(
    s,
    "Sources: HARNESS_INSIGHTS.md §2-§3 (65.2% / mean 2.45; 79.5% / mean 2.22; 34.5% "
    "completion = 11,209 yes / 9,830 no / 11,501 no verdict of 32,540; two regimes "
    "71% @ 1.91 labels/session vs 0-42% (except vm-backup, 66%) @ 72.6-91.7% Step "
    "Repetition; Reasoning 58.5% / System Execution 23.0%; HIGH impact 38.9%), §5 "
    "lines 145-192 (R1-R5). Corpus base: mastscope/RESULTS.md:18 and :85 (33,889 "
    "annotation targets); corpus inventory (124,327 records, ~45 runtimes, sha256 "
    "dedup): CORPUS.md / README.md. Privacy: aggregates only, n<5 suppressed "
    "(HARNESS_INSIGHTS.md §7 / Condition 13). Presenter: Part 2.",
)

# ================= SLIDE 25 — instrument honesty (P2) =================
s = slide()
header(
    s,
    "THE CONTRIBUTION · INSTRUMENT HONESTY (FINDING F6)",
    "Rankings, not rates -\nand a gate that rejected its own taxonomy",
    "P2",
    page=25,
    source="Sources: trail/RESULTS.md:135 (restating fullrun/sensitivity.md, not in the "
    "public repo) · mastscope/RESULTS.md:335-336 · DECISION.md §9, Condition 12",
)
rect(s, M, 1.85, 5.98, 2.4, CARD, radius=0.05)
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
    1.55,
    para(
        "The corpus-wide TRAIL class-share verdict: 5/5 top-5 class shares and 3/3 "
        "impact shares of the earlier snapshot fall OUTSIDE the bootstrap 95% "
        "confidence interval computed at full N (total-variation distance 0.4898, vs "
        "0.0861 between the two earlier snapshots). Per-class rates are directional; "
        "the RANKING of top classes is the robust part.",
        size=12.5,
        color=TEXT,
        ls=1.18,
    ),
)
rect(s, 6.8, 1.85, 5.98, 2.4, CARD, radius=0.05)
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
    1.55,
    para(
        "AdaMAST - the MAST paper's own automated annotator - was run head-to-head "
        "against our fixed MAST-14 labels on a 520-session stratified sample. Its own "
        "agreement gate scored kappa 0.315 against the kappa\u00a0≥\u00a00.75\u00a0bar"
        "\u00a0→\u00a0review_required: the tool rejected its own induced taxonomy - a "
        "negative result we keep, not hide. Overlap with MAST-14: Jaccard 0.150 "
        "(their published 0.14).",
        size=12.5,
        color=TEXT,
        ls=1.18,
    ),
)
kv_rows(
    s,
    M,
    4.5,
    CW,
    [
        (
            "Why we report confidence intervals",
            "A 95% bootstrap confidence interval is the range the value would fall in "
            "for 95% of resampled sweeps. Every pass^k on these slides is a point "
            "estimate from ONE sweep (seed 300, k=4); no cross-model delta becomes a "
            "model-ranking claim until the same-version rerun lands with bootstrap "
            "intervals (Condition 3) and the discrimination pilot (Condition 4).",
        ),
        (
            "The discipline, stated on the slide",
            "Rankings over rates (Condition 12); control adjacent (Condition 11); "
            "aggregates only with n<5 suppressed (Condition 13); no cell with n<5 may "
            "anchor a claim (the rigor note's small-cell scan flagged 142 table "
            "cells).",
        ),
    ],
    lead_size=14.5,
    desc_size=12.5,
    gap=0.28,
)
notes(
    s,
    "Sources: trail/RESULTS.md:135, restating trail/fullrun/sensitivity.md (not in "
    "the public repo - its numbers are restated in the committed files): 5/5 top-5 "
    "class shares and 3/3 impact shares at snapshot C fall outside the bootstrap 95% "
    "CI of D, the full-N single-model batch; L1(C,D)=0.4898 vs L1(B,C)=0.0861 - on "
    "the slide 'L1' is spelled out as total-variation distance to avoid colliding "
    "with the demo fallback numbering of slide 27. AdaMAST: mastscope/RESULTS.md §9 "
    "(lines 329-338) - kappa 0.315 / coverage 0.969 -> review_required, Jaccard 0.150 "
    "vs published 0.14; the 0.75 target is stated in "
    "mastscope/fullrun/adamast_comparison.md:10. Small-cell scan + CI policy: "
    "DECISION.md §9. Presenter: Part 2.",
)

# ================= SLIDE 26 — evaluation design: the pilot (P2) =================
s = slide()
header(
    s,
    "THE CONTRIBUTION · EVALUATION DESIGN (CONDITION 4)",
    "The discrimination pilot:\nbenchmarks must separate models",
    "P2",
    page=26,
    source="Sources: DECISION.md Condition 4, §3 weeks 9-10, §9 (statistical rigor) · "
    "paper Table 2 (16%/6% thresholds)",
)
design = [
    ("≥ 2", "frontier-tier agent models - same pinned harness version for both (Condition 3)"),
    ("3", "seeds per model - pass^1 AND pass^4 reported with bootstrap confidence intervals"),
    (
        "4,956",
        "on-disk k=4 sims (2,104 GLM + 2,852 grok) sizing "
        "the power analysis - no new sweeps needed to plan",
    ),
]
cx = M
for v, d in design:
    rect(s, cx, 1.85, 3.94, 1.75, CARD, radius=0.06)
    add_text(s, cx + 0.24, 2.1, 3.46, 0.6, para(v, size=30, bold=True, color=PRIMARY))
    add_text(s, cx + 0.24, 2.78, 3.46, 0.75, para(d, size=12, color=BODY, ls=1.16))
    cx += 4.145
kv_rows(
    s,
    M,
    3.8,
    7.0,
    [
        (
            "Why a pilot first",
            "Prior-session airline/retail pass^1 of 0.87-0.89 says current models may "
            "already saturate the shipped domains - CRAB-Bench, another benchmark "
            "study, argues the same.\nNo benchmark claim is quotable until "
            "discrimination is shown.",
        ),
        (
            "The honest fallback",
            "If the new domain still saturates, we fall back to the benchmark-validity "
            "study\n(substring-vs-semantic A/B + airline autopsy) - never a reskin "
            "claim.",
        ),
        (
            "The human leg",
            "2-annotator user-simulator audit on the new domain, targeting "
            "user-simulator error rates no worse than the paper's telecom audit: 16% "
            "total / 6% critical (paper Table 2, slide 11). Two annotators per "
            "conversation, ~110-120 min/trace divided across all four members -\nthe "
            "project's first human-validated label (Condition 5).",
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
    1.9,
    para(
        "Any new wave of per-domain significance tests states a correction - the "
        "cross-taxonomy engine already applies Benjamini-Hochberg false-discovery-rate "
        "correction in the continuous-integration suite (a 29-test suite). Per-domain "
        "pass^k comparisons without correction stay descriptive.",
        size=14,
        color=TEXT,
        ls=1.28,
    ),
)
notes(
    s,
    "Source: DECISION.md - Condition 4 (>=2 frontier models x 3 seeds x pass^1/pass^4 "
    "+ confidence intervals + power analysis from on-disk k=4 data; the on-disk total "
    "is the reconciled 2,104 + 2,852 = 4,956, not the memo's prose 5,196 built on the "
    "RESULTS.md:29 figure), Condition 5 (2-annotator audit; telecom 16%/6% target, "
    "which is paper Table 2's telecom row: 16% total / 6% critical user-simulator "
    "errors), Condition 3 (one version per comparison), §3 weeks 9-10, §9 (saturation "
    "0.87-0.89; CRAB-Bench saturation charge; BH-FDR in corpus/cross_taxonomy_join.py, "
    "29-test continuous-integration suite). Presenter: Part 2.",
)

# ================= SLIDE 27 — the demo (P2) =================
s = slide()
header(
    s,
    "THE CONTRIBUTION · THE DEMO (CONDITION 10)",
    "Demo insurance: live first, offline always",
    "P2",
    page=27,
    source="Sources: DECISION.md §8, §11.4 · tau2-bench/SMOKE.md:159 and §4 "
    "(gold-replay 10/10)",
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
        "The judge-anatomy walk (slides 16 → 19): one ecommerce3 trace where the DB is "
        "right and the substring scorer misses, plus the controlled three-row judge "
        "table. Zero keys, survives any outage.",
        size=12.5,
        color=TEXT,
        ls=1.2,
    ),
)
layers = [
    (
        "1",
        "offline gold-replay - reference trajectories replayed\nthrough the harness's "
        "own evaluator,\nall checks PASS, exit 0, zero keys",
    ),
    ("2", "recorded fallback - full demo video + terminal transcript, inventoried in the repo"),
    ("3", "static artifacts - printed RESULTS tables, VERIFY OK gate receipts, pass^k slides"),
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
    7.1,  # the same 0.3in inset as the fallback rows above
    5.85,
    5.38,
    0.6,
    para(
        "Every layer rehearsed once in weeks 11-13; the live demo runs only if the "
        "probe passes.",
        size=12.5,
        bold=True,
        color=ACC_INK,
        ls=1.1,
    ),
    anchor=MSO_ANCHOR.MIDDLE,
)
notes(
    s,
    "Sources: DECISION.md §8 (layered fallback table + rules; the layers are numbered "
    "Fallback 1-3 on this slide - DECISION.md calls them L1-L3, renamed here so 'L1' "
    "cannot be misread as the distance metric of slide 25), §11.4 (demo plan incl. the "
    "offline judge-anatomy beat), Condition 10; gold-replay receipt tau2-bench/"
    "SMOKE.md:159 (10/10 PASS, exit 0, the 2026-10-24 receipt). Fallback 1 re-run "
    "this pass (2026-12-16) on the lane working copy, offline and key-free "
    "(PYTHONDONTWRITEBYTECODE, output to a temp folder, nothing written in the "
    "working copy): poc/load_ecommerce3.py now carries a larger task set and "
    "reports ALL PASS (67/67 checks), exit 0 - receipt in AI_USAGE.md row 20. "
    "Recording the fallback-2 demo video and rehearsing on the defense machine are "
    "HUMAN-REQUIRED (DECISION.md §8). "
    "ecommerce3 0.7857: tau2-bench/RESULTS.md:112. Presenter: Part 2.",

)

# ================= SLIDE 28 — budget & provenance (P2) =================
s = slide()
header(
    s,
    "THE CONTRIBUTION · BUDGET & PROVENANCE (CONDITIONS 6-7)",
    "A proven $0 path,\npriced honestly against the paper protocol",
    "P2",
    page=28,
    source="Sources: DECISION.md Conditions 6-7, §5.4, §6 (provenance table) · "
    "AI_USAGE.md · paper §4.1 (costs)",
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
    # what DECISION.md marks as a human decision here (Condition 6), in plain words
    para(
        "Open: the USD payer and the funding instrument - a team decision (HUMAN-REQUIRED)",
        size=12,
        color=BODY,
    ),
)
rect(s, 6.8, 1.85, 5.98, 2.6, CARD, radius=0.05)
add_text(s, 7.1, 2.05, 5.38, 0.3, para("Framing discipline", size=14.5, bold=True, color=PRIMARY))
yy = 2.42
for txt in [
    "No funded frontier key exists today (all five provider keys failed auth probes) - "
    "so every reproduction claim stays MODEL-SUBSTITUTED until one appears.",
    "Every judge / user-sim call is priced with --dry-run before committing (the "
    "flat control measured 42.5K tokens/trace).",
    "LiteLLM has no price map for glm-5.3 / grok-4.7 on our endpoints: tokens are "
    "measured and reported, cost is not.",
]:
    yy += bullet(s, 7.1, yy, 5.38, txt, size=11.5, ls=1.12, hh=0) + 0.1
rect(s, M, 4.63, CW, 2.19, CARD, radius=0.05)
add_text(
    s,
    M + 0.3,
    4.81,
    CW - 0.6,
    0.3,
    para("Provenance pack - exists before week 3", size=14.5, bold=True, color=PRIMARY),
)
yy = 5.18
for txt in [
    "AI_USAGE.md per the lab standard: a full AI-involvement inventory for every "
    "asset, v1 builds included.",
    "Disclosure: custom e-commerce VAT/coupon rules derive from the team's own "
    "momentstudio codebase - inherited estate,\nscoped TEAM-new vs inherited for the "
    "professor (Condition 7).",
    "Hygiene: the 35 lane files embedding the OS username will be scrubbed before any "
    "repo sharing,\nand the verify gate will be re-run GREEN at submission - no stale "
    "artifacts (Condition 9).",
]:
    yy += bullet(s, M + 0.3, yy, CW - 0.6, txt, size=12, ls=1.12, hh=0) + 0.1
notes(
    s,
    "Sources: DECISION.md Condition 6 ($300-400 paper-protocol pilot vs proven $0 "
    "path; USD by funding instrument and named payer - a human decision, hence the "
    "plain 'Open' line; --dry-run pricing), Condition 7 (provenance pack / "
    "AI_USAGE.md / momentstudio disclosure / not-presented-elsewhere check), "
    "Condition 9 (35 username files: grep -rlI receipt in §4.9), §5.4 ($0 path "
    "carried the sweep), §1 blockers (all five provider keys failed auth), "
    "tau2-bench/RESULTS.md:86,174 (no price map; tokens measured). Paper's own "
    "costing (~$40 all domains one trial, $0.086/$0.059 per task): paper §4.1. The "
    "not-presented-in-another-course check against the TSS lab's pricing/VAT module "
    "is HUMAN-REQUIRED (AI_USAGE.md §3; the report carries the section). "
    "Presenter: Part 2.",
)

# ================= SLIDE 29 — limitations & risks (P2) =================
s = slide()
header(
    s,
    "THE CONTRIBUTION · LIMITATIONS & RISKS",
    "What could sink this -\nand the mitigation on record",
    "P2",
    page=29,
    source="Sources: DECISION.md §5.1 (threats), §9 (rigor), §11.5 (risk table), "
    "Conditions 3/4/13",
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
        "the slide itself\n(slide 18 shows all three rows)",
    ),
    (
        "Private-content spill via taxonomy slides",
        "high",
        "Condition 13: aggregates only, n<5 suppressed, no MASTscope derived artifacts",
    ),
    (
        "Unstable class rates challenged at defense",
        "medium",
        "Condition 12: show rankings + the instability receipt (slide 25), not bare rates",
    ),
    (
        "Version confound re-entering a cross-model table",
        "medium",
        "Condition 3: one harness version per comparison; confound slide explicit (slide 15)",
    ),
    (
        "Schedule: the plan consumes nearly all four students' capacity",
        "medium",
        "Demote the two integration packages to appendix first;\nthen the descope "
        "candidates with professor sign-off",
    ),
    (
        "Demo key / provider failure",
        "low",
        "three fallback layers + the offline judge-anatomy beat (slide 27)",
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
        "Every mitigation is a numbered condition in the project's decision memo - the "
        "plan and the presentation share one spine.",
        size=12,
        color=BODY,
    ),
)
notes(
    s,
    "Sources: DECISION.md §11.5 risk table (verbatim exposures), §5.1 (CRAB-Bench "
    "saturation charge, prior-session pass^1 0.87-0.89), §9 (rigor), §11.2 (the "
    "3-in-1 plan totals ~55.0 person-weeks of 56 nominal for four students; the first "
    "demotion candidates are the two integration work packages, -4.5 pw), Conditions "
    "3/4/11/12/13. Slide numbers on the face point at this deck's slides 15/18/25/27. "
    "Presenter: Part 2.",
)

# ================= SLIDE 30 — close (dark, full team) =================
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
rect(s, M, 1.9, 5.98, 3.25, CARD_DARK, line=LINE_DARK, radius=0.06)
add_text(
    s,
    M + 0.3,
    2.1,
    5.38,
    0.3,
    para("All eight findings (gated on disk)", size=14.5, bold=True, color=ACCENT),
)
yy = 2.48
for txt in [
    "F1 - substring evaluator artifact, two models",
    "F2 - dual-control signature failure measured",
    "F3 - cross-model table version-confounded",
    "F4 - judge agreement low, annotator-dependent",
    "F5 - chunking fixes location, not category",
    "F6 - corpus class shares unstable at full N",
    "F7 - two taxonomies, private catchments",
    "F8 - fleet failure profile, five ranked fixes",
]:
    yy += bullet(s, M + 0.3, yy, 5.38, txt, size=11.5, color=ON_DARK, dot=ACCENT, ls=1.05, hh=0) + 0.06
rect(s, 6.8, 1.9, 5.98, 3.25, CARD_DARK, line=LINE_DARK, radius=0.06)
add_text(
    s, 7.1, 2.1, 5.38, 0.3, para("What we build this semester", size=14.5, bold=True, color=ACCENT)
)
yy = 2.52
for txt in [
    "WP1 - pinned harness, same-version rerun, gates",
    "WP2 - generator: v1 AI-built, 120 tasks, 728/728 checks",
    "WP3 - shopper-app tools: v1 AI-built; demo layers next",
    "WP4 - pilot + confidence intervals + judge A/B + audit",
    "WP5/WP6 - judge-validity + taxonomy packaging (demotable)",
]:
    yy += bullet(s, 7.1, yy, 5.38, txt, size=11.5, color=ON_DARK, dot=ACCENT, ls=1.08, hh=0) + 0.12
rect(s, M, 5.35, CW, 0.95, CARD_DARK, line=LINE_DARK, radius=0.08)
add_text(
    s,
    M + 0.3,
    5.35,
    CW - 0.6,
    0.95,
    para(
        runs=[
            (
                "Review the paper - reproduce the benchmark - audit its judge two ways - "
                "cross-examine two failure taxonomies. ",
                dict(bold=True, color=ON_DARK),
            ),
            (
                "Graded deliverables stay anchored on tau2 (Conditions 1-10); TRAIL/MAST "
                "ride as gated supporting evidence (11-13). Upstream errata filed as #635.",
                dict(color=MUT_DARK),
            ),
        ],
        size=13,
        ls=1.2,
    ),
    anchor=MSO_ANCHOR.MIDDLE,
)
add_text(s, M, 6.5, CW, 0.55, para("Thank you - questions?", size=26, bold=True, color=ON_DARK))
add_text(
    s,
    M,
    7.05,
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
    "All eight findings, one line each, as promised on slide 2 (codes) and measured in "
    "Part 2 (F2: slide 16's gap card; F3: slide 15's confound note). Sources: "
    "DECISION.md §10.3 (F1-F8 status table with receipts), §11.3 (outline), §11.2 "
    "(WP1-WP6 work packages), §11.6 (recommendation), §6 provenance table (upstream "
    "errata #635). WP2/WP3 status: version 1 written by an AI workflow at the owner's "
    "request on 2026-12-05 (AI_USAGE.md row 17; tau2-bench/poc/ecommerce4/README.md); "
    "what remains is the team's - checking and extending it, calibration, the pilot "
    "and the demo. Open human items: record the fallback-2 demo video and rehearse "
    "(DECISION.md §8), assign the work packages to the four named students (DECISION.md "
    "§7 HUMAN-REQUIRED), and the not-presented-elsewhere check (Condition 7). "
    "Presenters: Part 1 + Part 2 (full team).",
)

prs.save(OUT)
print(f"saved {OUT} slides: {len(prs.slides)}")
