#!/usr/bin/env python3
"""
Generate the technical presentation for the Command Resource Reporter (CRR).

The deck is intentionally data-driven from the checked-in report and verified
test run. It uses only python-pptx for generation; PowerPoint is used afterwards
to export a PDF. Regenerate with:

    python docs/presentation/generate_deck.py

Output:
    docs/presentation/CRR_Presentation.pptx
"""

from pathlib import Path
from pptx import Presentation
from pptx.util import Inches, Pt
from pptx.dml.color import RGBColor
from pptx.enum.text import PP_ALIGN, MSO_ANCHOR
from pptx.enum.shapes import MSO_SHAPE
from pptx.chart.data import CategoryChartData
from pptx.enum.chart import XL_CHART_TYPE
from pptx.oxml.ns import qn

# ---------------------------------------------------------------------------
# Palette and geometry
# ---------------------------------------------------------------------------
INK      = RGBColor(0x0B, 0x12, 0x20)
SLATE    = RGBColor(0x1E, 0x29, 0x3B)
MUTED    = RGBColor(0x64, 0x74, 0x8B)
SOFT     = RGBColor(0x94, 0xA3, 0xB8)
LIGHT    = RGBColor(0xE2, 0xE8, 0xF0)
PAPER    = RGBColor(0xF8, 0xFA, 0xFC)
WHITE    = RGBColor(0xFF, 0xFF, 0xFF)
CYAN     = RGBColor(0x06, 0xB6, 0xD4)
TEAL     = RGBColor(0x0D, 0x94, 0x88)
AMBER    = RGBColor(0xF5, 0x9E, 0x0B)
EMERALD  = RGBColor(0x10, 0xB9, 0x81)
RED      = RGBColor(0xEF, 0x44, 0x44)
BLUE     = RGBColor(0x3B, 0x82, 0xF6)
VIOLET   = RGBColor(0x8B, 0x5C, 0xF6)

W, H = 13.333, 7.5
M = 0.62
CW = W - 2 * M
FONT = "Segoe UI"
MONO = "Consolas"

ROOT = Path(__file__).resolve().parents[2]
SHOTS = ROOT / "docs" / "screenshots"
OUT = Path(__file__).resolve().parent / "CRR_Presentation.pptx"

TOTAL_SLIDES = 19


# ---------------------------------------------------------------------------
# Low-level helpers
# ---------------------------------------------------------------------------
def rgb_hex(color):
    return str(color)


def set_shape_fill(shape, color):
    shape.fill.solid()
    shape.fill.fore_color.rgb = color


def set_shape_line(shape, color, width=1.0):
    shape.line.color.rgb = color
    shape.line.width = Pt(width)


def no_line(shape):
    shape.line.fill.background()


def no_shadow(shape):
    shape.shadow.inherit = False


def style_paragraph(p, text, size=12, color=INK, bold=False, font=FONT,
                    align=PP_ALIGN.LEFT, space_before=0, space_after=0,
                    line_spacing=1.0, italic=False):
    p.alignment = align
    p.space_before = Pt(space_before)
    p.space_after = Pt(space_after)
    p.line_spacing = line_spacing
    run = p.add_run()
    run.text = text
    run.font.size = Pt(size)
    run.font.name = font
    run.font.bold = bold
    run.font.italic = italic
    run.font.color.rgb = color
    return run


def add_textbox(slide, x, y, w, h, paragraphs, anchor=MSO_ANCHOR.TOP,
                margins=(0, 0, 0, 0), wrap=True):
    box = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = box.text_frame
    tf.clear()
    tf.word_wrap = wrap
    tf.vertical_anchor = anchor
    tf.margin_left = Inches(margins[0])
    tf.margin_right = Inches(margins[1])
    tf.margin_top = Inches(margins[2])
    tf.margin_bottom = Inches(margins[3])
    for i, item in enumerate(paragraphs):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        style_paragraph(
            p,
            item.get("text", ""),
            size=item.get("size", 12),
            color=item.get("color", INK),
            bold=item.get("bold", False),
            font=item.get("font", FONT),
            align=item.get("align", PP_ALIGN.LEFT),
            space_before=item.get("space_before", 0),
            space_after=item.get("space_after", 0),
            line_spacing=item.get("line", 1.0),
            italic=item.get("italic", False),
        )
    return box


def shape_text(shape, paragraphs, anchor=MSO_ANCHOR.TOP,
               margins=(0.14, 0.14, 0.10, 0.10), wrap=True):
    tf = shape.text_frame
    tf.clear()
    tf.word_wrap = wrap
    tf.vertical_anchor = anchor
    tf.margin_left = Inches(margins[0])
    tf.margin_right = Inches(margins[1])
    tf.margin_top = Inches(margins[2])
    tf.margin_bottom = Inches(margins[3])
    for i, item in enumerate(paragraphs):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        style_paragraph(
            p,
            item.get("text", ""),
            size=item.get("size", 12),
            color=item.get("color", INK),
            bold=item.get("bold", False),
            font=item.get("font", FONT),
            align=item.get("align", PP_ALIGN.LEFT),
            space_before=item.get("space_before", 0),
            space_after=item.get("space_after", 0),
            line_spacing=item.get("line", 1.0),
            italic=item.get("italic", False),
        )


def add_rect(slide, x, y, w, h, fill=WHITE, line=None, radius=None,
             shape_type=MSO_SHAPE.ROUNDED_RECTANGLE):
    shp = slide.shapes.add_shape(shape_type, Inches(x), Inches(y), Inches(w), Inches(h))
    if fill is None:
        shp.fill.background()
    else:
        set_shape_fill(shp, fill)
    if line is None:
        no_line(shp)
    else:
        set_shape_line(shp, line)
    no_shadow(shp)
    if radius is not None and shape_type == MSO_SHAPE.ROUNDED_RECTANGLE:
        try:
            shp.adjustments[0] = radius
        except Exception:
            pass
    return shp


def add_circle(slide, x, y, d, fill, text=None, text_color=WHITE, size=10):
    c = slide.shapes.add_shape(MSO_SHAPE.OVAL, Inches(x), Inches(y), Inches(d), Inches(d))
    set_shape_fill(c, fill)
    no_line(c)
    no_shadow(c)
    if text is not None:
        shape_text(c, [{"text": text, "size": size, "color": text_color,
                        "bold": True, "align": PP_ALIGN.CENTER}],
                   anchor=MSO_ANCHOR.MIDDLE, margins=(0, 0, 0, 0))
    return c


def add_arrow(slide, x, y, w, h, color=LIGHT, direction="right"):
    shp_type = MSO_SHAPE.RIGHT_ARROW if direction == "right" else MSO_SHAPE.DOWN_ARROW
    a = slide.shapes.add_shape(shp_type, Inches(x), Inches(y), Inches(w), Inches(h))
    set_shape_fill(a, color)
    no_line(a)
    no_shadow(a)
    return a


def add_line(slide, x1, y1, x2, y2, color=LIGHT, width=1.0):
    line = slide.shapes.add_connector(1, Inches(x1), Inches(y1), Inches(x2), Inches(y2))
    line.line.color.rgb = color
    line.line.width = Pt(width)
    return line


def add_chip(slide, x, y, w, text, fill=PAPER, color=MUTED, border=LIGHT,
             size=9, bold=True):
    shp = add_rect(slide, x, y, w, 0.30, fill=fill, line=border, radius=0.35)
    shape_text(shp, [{"text": text, "size": size, "color": color, "bold": bold,
                      "align": PP_ALIGN.CENTER}],
               anchor=MSO_ANCHOR.MIDDLE, margins=(0.06, 0.06, 0.01, 0.01))
    return shp


def add_code_box(slide, x, y, w, h, lines, size=9.2, title=None,
                 fill=RGBColor(0x0F, 0x17, 0x2A), border=RGBColor(0x24, 0x32, 0x4A),
                 text_color=RGBColor(0xE2, 0xE8, 0xF0)):
    box = add_rect(slide, x, y, w, h, fill=fill, line=border, radius=0.06)
    tf = box.text_frame
    tf.clear()
    tf.word_wrap = True
    tf.vertical_anchor = MSO_ANCHOR.TOP
    tf.margin_left = Inches(0.16)
    tf.margin_right = Inches(0.12)
    tf.margin_top = Inches(0.10)
    tf.margin_bottom = Inches(0.08)
    first = True
    if title:
        p = tf.paragraphs[0]
        style_paragraph(p, title, size=8.5, color=SOFT, bold=True, font=FONT,
                        space_after=5)
        first = False
    for line in lines:
        p = tf.paragraphs[0] if first else tf.add_paragraph()
        first = False
        p.alignment = PP_ALIGN.LEFT
        p.space_after = Pt(1.0)
        p.line_spacing = 1.0
        run = p.add_run()
        run.text = line
        run.font.size = Pt(size)
        run.font.name = MONO
        run.font.color.rgb = text_color
    return box


def add_slide_base(prs, section, title, subtitle=None, number=None):
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    bg = slide.background.fill
    bg.solid()
    bg.fore_color.rgb = WHITE

    # Accent rule and section label
    add_rect(slide, M, 0.22, 0.55, 0.045, fill=CYAN, line=None,
             shape_type=MSO_SHAPE.RECTANGLE)
    add_textbox(slide, M, 0.30, 10.0, 0.24,
                [{"text": section.upper(), "size": 9, "color": CYAN, "bold": True}])

    # Title and subtitle
    title_size = 26 if len(title) <= 58 else 23
    add_textbox(slide, M, 0.54, CW, 0.58,
                [{"text": title, "size": title_size, "color": INK, "bold": True,
                  "line": 0.95}])
    content_top = 1.38
    if subtitle:
        add_textbox(slide, M, 1.13, CW, 0.34,
                    [{"text": subtitle, "size": 11.5, "color": MUTED, "line": 1.0}])
        content_top = 1.60

    # Footer
    add_rect(slide, M, 7.02, CW, 0.008, fill=LIGHT, line=None,
             shape_type=MSO_SHAPE.RECTANGLE)
    add_textbox(slide, M, 7.08, 9.5, 0.22,
                [{"text": "Command Resource Reporter  ·  Project 98  ·  CSC4041",
                  "size": 8.2, "color": SOFT}])
    if number is None:
        number = len(prs.slides)
    add_textbox(slide, W - M - 1.0, 7.08, 1.0, 0.22,
                [{"text": f"{number:02d} / {TOTAL_SLIDES}", "size": 8.2,
                  "color": SOFT, "align": PP_ALIGN.RIGHT}])
    return slide, content_top


def add_notes(slide, text):
    slide.notes_slide.notes_text_frame.text = text


def add_card(slide, x, y, w, h, title, body, accent=CYAN,
             title_size=12.5, body_size=9.6, fill=PAPER):
    card = add_rect(slide, x, y, w, h, fill=fill, line=LIGHT, radius=0.06)
    add_rect(slide, x, y, 0.055, h, fill=accent, line=None,
             shape_type=MSO_SHAPE.RECTANGLE)
    paragraphs = [{"text": title, "size": title_size, "color": INK, "bold": True,
                   "space_after": 5}]
    for line in body:
        paragraphs.append({"text": line, "size": body_size, "color": SLATE,
                           "space_after": 3, "line": 1.0})
    shape_text(card, paragraphs, anchor=MSO_ANCHOR.TOP,
               margins=(0.20, 0.14, 0.12, 0.08))
    return card


def add_table(slide, data, x, y, w, h, col_widths, font_size=9,
              header_size=9, header_fill=INK, header_color=WHITE,
              row_height=0.36, first_col_bold=False, align_center=None,
              accent_col=None):
    rows, cols = len(data), len(data[0])
    table_shape = slide.shapes.add_table(rows, cols, Inches(x), Inches(y),
                                         Inches(w), Inches(h))
    table = table_shape.table
    table.first_row = True
    table.horz_banding = False
    for i, width in enumerate(col_widths):
        table.columns[i].width = Inches(width)
    for r in range(rows):
        table.rows[r].height = Inches(row_height if r else max(0.32, row_height))
        for c in range(cols):
            cell = table.cell(r, c)
            cell.margin_left = Inches(0.07)
            cell.margin_right = Inches(0.05)
            cell.margin_top = Inches(0.02)
            cell.margin_bottom = Inches(0.02)
            cell.vertical_anchor = MSO_ANCHOR.MIDDLE
            cell.fill.solid()
            if r == 0:
                cell.fill.fore_color.rgb = header_fill
            else:
                cell.fill.fore_color.rgb = WHITE if r % 2 else PAPER
            tf = cell.text_frame
            tf.word_wrap = True
            p = tf.paragraphs[0]
            text = str(data[r][c])
            bold = (r == 0) or (first_col_bold and c == 0)
            color = header_color if r == 0 else INK if c == 0 else SLATE
            if accent_col is not None and c == accent_col and r > 0:
                color = accent_col if isinstance(accent_col, RGBColor) else color
            align = PP_ALIGN.LEFT
            if align_center and c in align_center:
                align = PP_ALIGN.CENTER
            style_paragraph(p, text,
                            size=header_size if r == 0 else font_size,
                            color=color, bold=bold, align=align, line_spacing=0.95)
    return table


def add_stat(slide, x, y, w, value, label, color=EMERALD, sub=None):
    add_textbox(slide, x, y, w, 0.72,
                [{"text": value, "size": 42, "color": color, "bold": True,
                  "line": 0.85}])
    add_textbox(slide, x, y + 0.70, w, 0.30,
                [{"text": label, "size": 10.5, "color": INK, "bold": True}])
    if sub:
        add_textbox(slide, x, y + 0.98, w, 0.34,
                    [{"text": sub, "size": 8.8, "color": MUTED, "line": 1.0}])


# ---------------------------------------------------------------------------
# Slide builders
# ---------------------------------------------------------------------------
def slide_title(prs):
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    bg = slide.background.fill
    bg.solid()
    bg.fore_color.rgb = INK

    # Faint technical grid
    for i in range(1, 9):
        x = 0.55 + i * 1.45
        add_line(slide, x, 0.0, x, H, color=RGBColor(0x14, 0x20, 0x35), width=0.6)
    for j in range(1, 5):
        y = 0.55 + j * 1.45
        add_line(slide, 0.0, y, W, y, color=RGBColor(0x14, 0x20, 0x35), width=0.6)

    add_rect(slide, 0.72, 1.00, 0.075, 1.42, fill=CYAN, line=None,
             shape_type=MSO_SHAPE.RECTANGLE)
    add_textbox(slide, 0.96, 0.92, 7.2, 0.26,
                [{"text": "CSC4041  ·  SYSTEMS PROGRAMMING  ·  PROJECT 98",
                  "size": 9.5, "color": CYAN, "bold": True}])
    add_textbox(slide, 0.96, 1.22, 7.1, 1.55,
                [{"text": "Command", "size": 46, "color": WHITE, "bold": True,
                  "line": 0.88},
                 {"text": "Resource Reporter", "size": 46, "color": WHITE,
                  "bold": True, "line": 0.88}])
    add_textbox(slide, 0.96, 2.92, 6.9, 0.72,
                [{"text": "A dependency-free C11 process supervisor for empirical time, CPU, memory, and I/O measurement.",
                  "size": 14.5, "color": RGBColor(0xCB, 0xD5, 0xE1), "line": 1.05}])
    add_rect(slide, 0.96, 3.82, 6.65, 0.012, fill=RGBColor(0x33, 0x41, 0x55),
             line=None, shape_type=MSO_SHAPE.RECTANGLE)
    add_textbox(slide, 0.96, 3.98, 6.8, 0.22,
                [{"text": "TEAM  ·  NINE MEMBERS", "size": 8.5, "color": SOFT,
                  "bold": True}])
    add_textbox(slide, 0.96, 4.22, 6.85, 1.15,
                [{"text": "Omar Hani Mohamed  ·  Eslam Mohamed Abdelmoniem  ·  Ahmed Mohamed Ahmed Sharaf",
                  "size": 9.2, "color": RGBColor(0xCB, 0xD5, 0xE1), "line": 1.25},
                 {"text": "Mariam Wagih  ·  Mariam Yasser Abobakr  ·  Haneen Gamal",
                  "size": 9.2, "color": RGBColor(0xCB, 0xD5, 0xE1), "line": 1.25},
                 {"text": "MennaAllah Gamal Ali  ·  Basmala Darwish  ·  Habiba Mohamed Omar",
                  "size": 9.2, "color": RGBColor(0xCB, 0xD5, 0xE1), "line": 1.25}])

    add_chip(slide, 0.96, 5.62, 1.78, "CLI + WIN32 GUI", fill=RGBColor(0x0F, 0x17, 0x2A),
             color=RGBColor(0xCB, 0xD5, 0xE1), border=RGBColor(0x33, 0x41, 0x55), size=8.3)
    add_chip(slide, 2.86, 5.62, 1.52, "98 / 98 TESTS", fill=RGBColor(0x0F, 0x17, 0x2A),
             color=EMERALD, border=RGBColor(0x33, 0x41, 0x55), size=8.3)
    add_chip(slide, 4.50, 5.62, 1.45, "PURE C11", fill=RGBColor(0x0F, 0x17, 0x2A),
             color=AMBER, border=RGBColor(0x33, 0x41, 0x55), size=8.3)

    # Terminal card
    term = add_rect(slide, 7.95, 1.28, 4.75, 4.02, fill=RGBColor(0x0F, 0x17, 0x2A),
                    line=RGBColor(0x24, 0x32, 0x4A), radius=0.035)
    # Window bar
    add_rect(slide, 7.95, 1.28, 4.75, 0.34, fill=RGBColor(0x15, 0x1F, 0x33),
             line=None, shape_type=MSO_SHAPE.RECTANGLE)
    for i, c in enumerate([RED, AMBER, EMERALD]):
        add_circle(slide, 8.10 + i * 0.17, 1.39, 0.075, c)
    add_textbox(slide, 8.65, 1.35, 3.8, 0.20,
                [{"text": "crr.exe  ·  bin\\cpu_burn.exe 300", "size": 7.8,
                  "color": SOFT, "font": MONO}])

    tf = term.text_frame
    tf.clear()
    tf.word_wrap = True
    tf.vertical_anchor = MSO_ANCHOR.TOP
    tf.margin_left = Inches(0.18)
    tf.margin_right = Inches(0.12)
    tf.margin_top = Inches(0.44)
    tf.margin_bottom = Inches(0.08)
    lines = [
        ("COMMAND RESOURCE USAGE REPORT (1.0.0)", SOFT, False, 8.2),
        ("", WHITE, False, 4),
        ("Status            SUCCESS (Exit Code: 0)", RGBColor(0xE2, 0xE8, 0xF0), False, 8.6),
        ("Wall-Clock        0.3516 s", RGBColor(0xE2, 0xE8, 0xF0), False, 8.6),
        ("User CPU          0.2906 s", RGBColor(0xE2, 0xE8, 0xF0), False, 8.6),
        ("Kernel CPU        0.0344 s", RGBColor(0xE2, 0xE8, 0xF0), False, 8.6),
        ("CPU Utilization   92.43 %", CYAN, True, 8.6),
        ("Peak RSS          4.15 MiB", EMERALD, True, 8.6),
        ("Peak Commit       1.86 MiB", RGBColor(0xE2, 0xE8, 0xF0), False, 8.6),
        ("Page Faults       3,168", RGBColor(0xE2, 0xE8, 0xF0), False, 8.6),
        ("Processes         2 tracked", RGBColor(0xE2, 0xE8, 0xF0), False, 8.6),
        ("", WHITE, False, 4),
        ("BENCHMARK  n=5  ·  mean 0.3516 s  ·  σ 0.0115 s", AMBER, True, 8.2),
        ("ANALYSIS   EMA α=0.30  ·  |z| ≥ 2.0  ·  threshold 0.5 s", VIOLET, True, 8.2),
    ]
    first = True
    for text, color, bold, size in lines:
        p = tf.paragraphs[0] if first else tf.add_paragraph()
        first = False
        p.alignment = PP_ALIGN.LEFT
        p.space_after = Pt(1.2)
        p.line_spacing = 1.0
        run = p.add_run()
        run.text = text
        run.font.name = MONO
        run.font.size = Pt(size)
        run.font.bold = bold
        run.font.color.rgb = color

    add_textbox(slide, 7.95, 5.42, 4.75, 0.24,
                [{"text": "Real output from the shipped CLI, not a mockup.",
                  "size": 7.8, "color": SOFT, "align": PP_ALIGN.RIGHT}])

    add_textbox(slide, 0.96, 6.60, 10.5, 0.22,
                [{"text": "Repository: github.com/OmarHanii-bit/Command-Resource-Reporter",
                  "size": 8.2, "color": CYAN}])

    add_textbox(slide, 0.96, 6.92, 6.0, 0.22,
                [{"text": "Fall 2026  ·  Systems Group Project Team", "size": 8.2,
                  "color": SOFT}])
    add_textbox(slide, W - M - 1.0, 6.92, 1.0, 0.22,
                [{"text": "01 / 19", "size": 8.2, "color": SOFT,
                  "align": PP_ALIGN.RIGHT}])

    add_notes(slide,
              "Open with the one-line definition: CRR runs a command and reports how much time, CPU, "
              "memory, I/O, and process-tree activity it consumed. It is written in pure C11 and ships "
              "both a CLI and a native Win32 GUI. The numbers on the right are from a real run of "
              "bin\\cpu_burn.exe 300. The deck follows the same structure as REPORT.md: problem, "
              "requirements, architecture, implementation, GUI, testing, build/run, limitations. "
              "The public repository is github.com/OmarHanii-bit/Command-Resource-Reporter.")


def slide_glance(prs):
    slide, top = add_slide_base(
        prs, "Executive summary", "One command. A complete resource profile.",
        "Measure the target, supervise the process tree, and explain the result — without a runtime or a mock.",
        number=2)

    cards = [
        ("MEASURE", CYAN, [
            "Wall-clock, user CPU, kernel CPU, CPU %",
            "Peak RSS, peak commit, page faults",
            "File/device I/O bytes and operations",
            "Recursive process-tree totals",
            "Same fields in human, JSON, CSV, and GUI",
        ]),
        ("SUPERVISE", AMBER, [
            "Create suspended, attach Job Object, then resume",
            "Timeout and cancel terminate the whole tree",
            "Non-blocking pipe drain prevents deadlock",
            "Bounded post-exit drain for detached children",
            "Typed status: timed out, cancelled, spawn failed",
        ]),
        ("EXPLAIN", EMERALD, [
            "Human table, RFC 8259 JSON, RFC 4180 CSV",
            "N-run mean, min, max, sample stddev",
            "EMA, Z-score, and threshold analysis",
            "Live GUI: raw/EMA, Z outliers, limit hits",
            "Analysis on stderr; reports stay parseable",
        ]),
    ]
    x = M
    for title, accent, bullets in cards:
        add_card(slide, x, top, 3.86, 2.75, title, bullets, accent=accent,
                 title_size=12, body_size=9.2)
        x += 4.13

    # KPI strip
    strip = add_rect(slide, M, 4.68, CW, 1.02, fill=INK, line=None, radius=0.05)
    kpis = [
        ("9", "team members"),
        ("2", "interfaces"),
        ("98 / 98", "core assertions"),
        ("57", "GUI checks"),
        ("0", "runtime dependencies"),
    ]
    x = M + 0.25
    widths = [1.75, 1.55, 2.25, 2.0, 2.7]
    for (value, label), w in zip(kpis, widths):
        add_textbox(slide, x, 4.83, w, 0.38,
                    [{"text": value, "size": 19, "color": WHITE, "bold": True}])
        add_textbox(slide, x, 5.22, w, 0.24,
                    [{"text": label, "size": 8.2, "color": SOFT}])
        x += w

    add_textbox(slide, M, 5.95, CW, 0.72,
                [{"text": "The systems idea: the measurement boundary is the process tree, not just the process you launched.",
                  "size": 13, "color": INK, "bold": True, "line": 1.05},
                 {"text": "A Job Object is created before the target runs; every descendant inherits it. The report is therefore tree-wide, not root-only.",
                  "size": 9.5, "color": MUTED, "line": 1.1, "space_before": 3}])

    add_notes(slide,
              "Three verbs: measure, supervise, explain. The differentiator is supervision: CRR is not a "
              "wrapper that reads one process after exit. It creates a Job Object, starts the target "
              "suspended, assigns it before it can spawn children, then resumes. That is why child "
              "processes and their memory/CPU/I/O are included. The KPI strip is the evidence base: "
              "98/98 core assertions, 57 GUI interaction checks, no runtime dependencies.")


def slide_problem(prs):
    slide, top = add_slide_base(
        prs, "Problem", "Windows developers lack a native, lightweight time -v.",
        "Shells report an exit code. Performance work needs time, CPU, memory, I/O, and the whole process tree.",
        number=3)

    # Left comparison
    add_textbox(slide, M, top, 5.6, 0.26,
                [{"text": "WHAT A SHELL TELLS YOU", "size": 8.5, "color": RED, "bold": True}])
    rows = [
        ("Exit status", "0 or non-zero", "Wall, CPU, memory, I/O", "Measured"),
        ("Child processes", "Invisible", "Tree-wide totals", "Job Object"),
        ("Repeated runs", "Manual", "Mean, σ, anomalies", "Built in"),
    ]
    add_table(slide, [["Signal", "Shell", "CRR", "Mechanism"]] + rows,
              M, top + 0.30, 5.85, 2.20, [1.15, 1.15, 1.55, 2.0],
              font_size=9.2, header_size=8.6, row_height=0.52,
              first_col_bold=True)

    add_textbox(slide, M, top + 2.70, 5.85, 0.50,
                [{"text": "The gap is not cosmetic: without the tree and the pipe drain, a measurement can be wrong or hang.",
                  "size": 9.2, "color": SLATE, "italic": True, "line": 1.1}])

    # Left explanatory card
    add_card(slide, M, top + 3.22, 5.85, 1.78,
             "Why the tree is the boundary",
             ["A build step is usually a driver plus compiler/linker children.",
              "Root-only accounting misses their CPU, commit, page faults, and I/O.",
              "Example from the acceptance run: six tracked processes and 107.03% aggregate CPU.",
              "The same Job Object also gives timeout and cancel a tree to terminate."],
             accent=CYAN, title_size=10.5, body_size=8.4)

    # Right hazards
    add_textbox(slide, 6.85, top, 5.85, 0.26,
                [{"text": "THREE SYSTEMS HAZARDS", "size": 8.5, "color": AMBER, "bold": True}])
    hazards = [
        ("01", "Process-tree race", "A child can spawn and exit before the supervisor discovers it.", "Attach the Job Object before ResumeThread.", "child_spawner tracks >= 2 processes.", CYAN),
        ("02", "Pipe deadlock", "A 4 KB Windows pipe fills; the child blocks on write while the parent waits.", "Drain stdout/stderr in the polling loop, even with no sink.", "200 KB flood completes in < 3 s.", AMBER),
        ("03", "False launch success", "A cmd.exe fallback can mask a missing executable as exit code 1.", "Classify launch errors; use the shell only for real shell lines.", "Missing command -> FAILED, exit 1.", RED),
    ]
    y = top + 0.30
    for num, title, problem, fix, evidence, accent in hazards:
        card = add_rect(slide, 6.85, y, 5.85, 1.34, fill=PAPER, line=LIGHT, radius=0.05)
        add_rect(slide, 6.85, y, 0.055, 1.34, fill=accent, line=None,
                 shape_type=MSO_SHAPE.RECTANGLE)
        add_circle(slide, 7.02, y + 0.17, 0.34, accent, num, size=8.5)
        add_textbox(slide, 7.48, y + 0.12, 5.0, 0.24,
                    [{"text": title, "size": 10.5, "color": INK, "bold": True}])
        add_textbox(slide, 7.48, y + 0.36, 5.0, 0.30,
                    [{"text": problem, "size": 8.4, "color": SLATE, "line": 1.0}])
        add_textbox(slide, 7.48, y + 0.70, 5.0, 0.30,
                    [{"text": "Fix: " + fix, "size": 8.4, "color": accent, "bold": True, "line": 1.0}])
        add_textbox(slide, 7.48, y + 1.00, 5.0, 0.24,
                    [{"text": "Evidence: " + evidence, "size": 7.8, "color": MUTED, "line": 1.0}])
        y += 1.47

    add_notes(slide,
              "Frame the problem in systems terms. A naive wrapper measures only the root process and "
              "does a blocking wait. That creates three concrete failure modes: the tree race, the pipe "
              "deadlock, and a false success when cmd.exe is used as a blanket fallback. Each hazard has "
              "a specific design response, shown on the right and later on the systems-engineering slide.")


def slide_requirements(prs):
    slide, top = add_slide_base(
        prs, "Requirements & scope", "What is in scope — and what is deliberately not.",
        "The project is an intermediate systems tool: correct process semantics first, analysis and GUI on top.",
        number=4)

    add_textbox(slide, M, top, 5.9, 0.26,
                [{"text": "FUNCTIONAL REQUIREMENTS · IMPLEMENTED", "size": 8.5,
                  "color": EMERALD, "bold": True}])
    groups = [
        ("EXECUTE", "Arbitrary command + args · working dir · timeout · capture/quiet · cancel"),
        ("MEASURE", "Wall · user/kernel CPU · CPU % · peak RSS · commit · faults · I/O · tree"),
        ("ANALYZE", "Repeat N · min/max/mean/stddev · EMA · Z-score · threshold · resource limits"),
        ("PRESENT", "Human / JSON / CSV · CLI + Win32 GUI · live charts · clipboard / file export"),
    ]
    y = top + 0.32
    for title, body in groups:
        row = add_rect(slide, M, y, 5.9, 0.80, fill=PAPER, line=LIGHT, radius=0.05)
        add_textbox(slide, M + 0.16, y + 0.14, 1.15, 0.22,
                    [{"text": title, "size": 8.3, "color": CYAN, "bold": True}])
        add_textbox(slide, M + 1.30, y + 0.13, 4.45, 0.52,
                    [{"text": body, "size": 8.8, "color": SLATE, "line": 1.0}])
        y += 0.90

    add_textbox(slide, 6.95, top, 5.75, 0.26,
                [{"text": "QUALITY BARS & HONEST CAVEATS", "size": 8.5,
                  "color": AMBER, "bold": True}])
    quality = [
        ("C11 only", "No C++, .NET, Python, Qt, or Electron at runtime. JSON/CSV/GUI built from scratch.", EMERALD),
        ("Robust errors", "Invalid input, missing commands, timeouts, unwritable reports, and cancelled runs are reported.", CYAN),
        ("Portable split", "Windows executor is the full path; POSIX fallback is present but not validated for this submission.", AMBER),
        ("Observer overhead", "Goal < 0.1% host CPU. Measured 0.04% for a 3 s run; short runs are dominated by fixed cost.", RED),
    ]
    y = top + 0.32
    for title, body, accent in quality:
        add_card(slide, 6.95, y, 5.75, 0.90, title, [body], accent=accent,
                 title_size=9.8, body_size=8.4)
        y += 1.00

    add_rect(slide, M, 6.18, CW, 0.62, fill=RGBColor(0xFF, 0xFB, 0xEB),
             line=RGBColor(0xFD, 0xE6, 0x8A), radius=0.05)
    add_textbox(slide, M + 0.18, 6.26, CW - 0.36, 0.46,
                [{"text": "OUT OF SCOPE:  hardware PMU counters (cache misses, branch mispredicts) · eBPF/kernel tracing · sandboxing · billing-grade accuracy.",
                  "size": 8.7, "color": RGBColor(0x92, 0x40, 0x0E), "bold": True, "line": 1.0}])

    add_notes(slide,
              "The requirements are grouped by user-visible capability. The important scope decision is "
              "that CRR is a measurement tool, not a profiler: it does not read PMU registers, it does not "
              "instrument source, and it is not a sandbox. The quality bars are stated with evidence, "
              "including the overhead caveat: the 0.1% goal is not universal for short commands.")


def slide_team(prs):
    slide, top = add_slide_base(
        prs, "Team & ownership", "Nine members, three squads, one integrated system.",
        "Names, IDs, groups, and module ownership match the course template and the source-file headers.",
        number=5)

    data = [
        ["Member", "ID", "Grp", "Role", "Primary modules"],
        ["Omar Hani Mohamed", "692400470", "F1", "Team lead & systems architect", "crr.h · crr_platform.h · CLI · build scripts"],
        ["Eslam Mohamed Abdelmoniem", "692400314", "C1", "Kernel & process lead", "Windows executor · process lifecycle"],
        ["Ahmed Mohamed Ahmed Sharaf", "692400377", "C1", "Job objects & tree accounting", "Job Objects · child_spawner workload"],
        ["Mariam Wagih", "692400619", "C4", "Memory & PSAPI specialist", "Peak RSS · commit · page faults · mem_burn"],
        ["Mariam Yasser Abobakr", "692400268", "C1", "Timer & benchmark statistics", "crr_stats.c/.h · EMA · Z-score · threshold"],
        ["Haneen Gamal", "692400593", "C4", "I/O & data formatters", "Pipe I/O · human/JSON/CSV serializers"],
        ["MennaAllah Gamal Ali", "692400739", "C4", "GUI front-end engineer", "Win32 GUI · resource file · manifest"],
        ["Basmala Darwish", "692400400", "C4", "Test harness & workloads", "Seven workloads · run_tests.bat"],
        ["Habiba Mohamed Omar", "692400714", "C4", "QA, verification & documentation", "test_runner.c · README.md · REPORT.md"],
    ]
    add_table(slide, data, M, top, CW, 4.55,
              [2.30, 0.98, 0.52, 3.05, 5.25],
              font_size=8.2, header_size=8.4, row_height=0.41,
              first_col_bold=True, align_center={2})
    add_textbox(slide, M, 6.22, CW, 0.52,
                [{"text": "Squads:  Kernel & Architecture (Omar, Eslam, Ahmed)  ·  Telemetry & Math (Mariam Wagih, Mariam Yasser, Haneen)  ·  UI, QA & Docs (MennaAllah, Basmala, Habiba).",
                  "size": 8.4, "color": SLATE, "line": 1.0},
                 {"text": "Filled course template with the same roster and blank grading columns: docs/templates/CRR_Project_Template_Filled.docx",
                  "size": 8.2, "color": CYAN, "bold": True, "space_before": 4}])

    add_notes(slide,
              "This is the team slide requested for the report/template. The roster matches the attached "
              "Project_Template.pdf: nine members, IDs, and groups F1/C1/C4. The role and module columns "
              "come from REPORT.md and the ownership headers at the top of each source file. The filled "
              "template keeps the original grading columns blank for the evaluator.")


def slide_architecture(prs):
    slide, top = add_slide_base(
        prs, "Architecture", "Three layers, one shared metrics contract.",
        "The CLI and GUI both call the same libcrr.a; there is no separate mock path.",
        number=6)

    # Layer labels
    add_textbox(slide, M, top, 1.1, 0.22,
                [{"text": "UI", "size": 8.2, "color": MUTED, "bold": True}])
    add_textbox(slide, M, top + 1.28, 1.1, 0.22,
                [{"text": "CORE", "size": 8.2, "color": MUTED, "bold": True}])
    add_textbox(slide, M, top + 3.22, 1.1, 0.22,
                [{"text": "OS", "size": 8.2, "color": MUTED, "bold": True}])

    # UI layer
    cli = add_rect(slide, 1.55, top, 4.95, 0.82, fill=RGBColor(0xEC, 0xFE, 0xFF),
                   line=CYAN, radius=0.06)
    add_textbox(slide, 1.75, top + 0.10, 4.55, 0.26,
                [{"text": "crr.exe  ·  CLI", "size": 11, "color": INK, "bold": True}])
    add_textbox(slide, 1.75, top + 0.38, 4.55, 0.30,
                [{"text": "src/cli/main.c  ·  options, reports, exit codes", "size": 8.2, "color": MUTED}])
    gui = add_rect(slide, 6.75, top, 5.95, 0.82, fill=RGBColor(0xEC, 0xFE, 0xFF),
                   line=CYAN, radius=0.06)
    add_textbox(slide, 6.95, top + 0.10, 5.55, 0.26,
                [{"text": "crr_gui.exe  ·  Win32 GUI", "size": 11, "color": INK, "bold": True}])
    add_textbox(slide, 6.95, top + 0.38, 5.55, 0.30,
                [{"text": "src/gui/gui_main.c  ·  chart.c  ·  resource.rc", "size": 8.2, "color": MUTED}])

    add_arrow(slide, 4.0, top + 0.90, 0.30, 0.28, color=LIGHT, direction="down")
    add_arrow(slide, 9.7, top + 0.90, 0.30, 0.28, color=LIGHT, direction="down")

    # Core library
    lib = add_rect(slide, 1.55, top + 1.28, 11.15, 1.65, fill=PAPER, line=LIGHT, radius=0.04)
    add_textbox(slide, 1.72, top + 1.38, 10.8, 0.24,
                [{"text": "libcrr.a  ·  shared C11 core", "size": 10.5, "color": INK, "bold": True}])
    modules = [
        ("EXECUTOR", "crr_executor_win.c\ncrr_executor_posix.c", "spawn · job · poll · timeout"),
        ("FORMATTER", "crr_formatter.c/.h", "human · JSON · CSV · units"),
        ("STATISTICS", "crr_stats.c/.h", "mean · σ · EMA · Z · threshold"),
    ]
    x = 1.75
    for name, files, desc in modules:
        box = add_rect(slide, x, top + 1.68, 3.45, 1.05, fill=WHITE, line=LIGHT, radius=0.05)
        add_textbox(slide, x + 0.14, top + 1.76, 3.15, 0.22,
                    [{"text": name, "size": 8.4, "color": CYAN, "bold": True}])
        add_textbox(slide, x + 0.14, top + 1.98, 3.15, 0.36,
                    [{"text": files, "size": 8.0, "color": INK, "font": MONO, "line": 1.0}])
        add_textbox(slide, x + 0.14, top + 2.36, 3.15, 0.24,
                    [{"text": desc, "size": 7.8, "color": MUTED}])
        x += 3.58

    add_arrow(slide, 4.0, top + 3.02, 0.30, 0.28, color=LIGHT, direction="down")
    add_arrow(slide, 9.7, top + 3.02, 0.30, 0.28, color=LIGHT, direction="down")

    # OS layer
    win = add_rect(slide, 1.55, top + 3.42, 6.55, 1.48, fill=RGBColor(0xF1, 0xF5, 0xF9),
                   line=LIGHT, radius=0.05)
    add_textbox(slide, 1.74, top + 3.50, 6.2, 0.24,
                [{"text": "WINDOWS NT  ·  full feature path", "size": 9.2, "color": INK, "bold": True}])
    add_textbox(slide, 1.74, top + 3.78, 6.2, 0.95,
                [{"text": "CreateProcessA (CREATE_SUSPENDED)  ·  Job Objects  ·  PSAPI\nQueryPerformanceCounter  ·  GetProcessTimes  ·  GetProcessIoCounters\nAnonymous pipes + PeekNamedPipe  ·  WaitForSingleObject", "size": 8.0, "color": SLATE, "font": MONO, "line": 1.25}])
    posix = add_rect(slide, 8.30, top + 3.42, 4.40, 1.48, fill=RGBColor(0xF1, 0xF5, 0xF9),
                     line=LIGHT, radius=0.05)
    add_textbox(slide, 8.48, top + 3.50, 4.05, 0.24,
                [{"text": "POSIX  ·  fallback path", "size": 9.2, "color": INK, "bold": True}])
    add_textbox(slide, 8.48, top + 3.78, 4.05, 0.95,
                [{"text": "fork + execl(/bin/sh -c)\nwait4 + getrusage\nclock_gettime(MONOTONIC)", "size": 8.0, "color": SLATE, "font": MONO, "line": 1.25}])

    add_textbox(slide, M, 6.55, CW, 0.34,
                [{"text": "Data contract: crr_options_t → crr_metrics_t → crr_stats_summary_t → human/JSON/CSV or GUI grid.",
                  "size": 9.2, "color": MUTED, "italic": True, "align": PP_ALIGN.CENTER}])

    add_notes(slide,
              "The architecture is deliberately narrow. The UI layer only parses input and renders output. "
              "The core library owns process supervision, statistics, and serialization. The OS layer is "
              "the only platform-specific code. The shared contract is crr_metrics_t, so a CLI run and a GUI "
              "run produce the same measurements and go through the same formatter.")


def slide_lifecycle(prs):
    slide, top = add_slide_base(
        prs, "Execution engine", "Attach accounting before the target can run.",
        "The Job Object is created first; the child is created suspended, assigned, and only then resumed.",
        number=7)

    steps = [
        ("1", "Validate", "Parse options, resolve command, check limits", CYAN),
        ("2", "Create job", "CreateJobObjectA(NULL, NULL)", TEAL),
        ("3", "Spawn suspended", "CreateProcessA(..., CREATE_SUSPENDED)", AMBER),
        ("4", "Assign", "AssignProcessToJobObject(job, process)", VIOLET),
        ("5", "Resume & poll", "Drain pipes, enforce timeout/cancel", BLUE),
        ("6", "Report", "Collect metrics, format, write", EMERALD),
    ]
    x = M
    w = 1.82
    gap = 0.13
    for i, (num, title, desc, accent) in enumerate(steps):
        box = add_rect(slide, x, top + 0.10, w, 1.32, fill=PAPER, line=LIGHT, radius=0.06)
        add_circle(slide, x + 0.12, top + 0.22, 0.30, accent, num, size=8.5)
        add_textbox(slide, x + 0.50, top + 0.22, w - 0.58, 0.26,
                    [{"text": title, "size": 9.4, "color": INK, "bold": True}])
        add_textbox(slide, x + 0.12, top + 0.62, w - 0.24, 0.62,
                    [{"text": desc, "size": 7.6, "color": SLATE, "line": 1.0}])
        if i < len(steps) - 1:
            add_arrow(slide, x + w + 0.01, top + 0.67, 0.11, 0.18, color=LIGHT, direction="right")
        x += w + gap

    # Code snippet
    code = [
        "HANDLE hJob = CreateJobObjectA(NULL, NULL);",
        "",
        "CreateProcessA(NULL, cmd, NULL, NULL, TRUE,",
        "               CREATE_SUSPENDED, NULL, cwd, &si, &pi);",
        "",
        "AssignProcessToJobObject(hJob, pi.hProcess);",
        "ResumeThread(pi.hThread);   /* descendants inherit the job */",
    ]
    add_code_box(slide, M, top + 1.72, 6.45, 2.00, code, size=9.0,
                 title="THE RACE-FREE SEQUENCE  ·  src/core/crr_executor_win.c")

    add_card(slide, M, top + 3.92, 6.45, 0.86,
             "Timeout and cancel",
             ["Terminate the whole job tree; report CRR_ERR_TIMED_OUT or CRR_ERR_CANCELLED.",
              "CLI timeout exit code: 124. A cancelled GUI run is not counted in benchmark statistics."],
             accent=RED, title_size=9.6, body_size=8.0)

    # Right callouts
    add_card(slide, 7.30, top + 1.72, 5.40, 1.18,
             "Why suspended?",
             ["A running process can spawn a child before AssignProcessToJobObject. Suspending closes that window.",
              "On resume, every descendant inherits the job and is accounted for."],
             accent=CYAN, title_size=10.5, body_size=8.4)
    add_card(slide, 7.30, top + 3.04, 5.40, 1.23,
             "What the loop does",
             ["Polls the process handle with a short timeout; drains stdout/stderr with PeekNamedPipe.",
              "Checks the timeout and the GUI cancel flag; on expiry, terminates the job tree.",
              "Collects GetProcessTimes, PSAPI, I/O, and job-wide totals after exit."],
             accent=AMBER, title_size=10.5, body_size=8.4)

    add_textbox(slide, M, 6.55, CW, 0.34,
                [{"text": "Failure paths close every handle, report a typed crr_status_t, and never leave a child running.",
                  "size": 9.0, "color": MUTED, "italic": True, "align": PP_ALIGN.CENTER}])

    add_notes(slide,
              "Walk the six steps. The critical detail is step 3 and 4: CreateProcessA with CREATE_SUSPENDED, "
              "then AssignProcessToJobObject, then ResumeThread. That is the race fix. The polling loop is "
              "where pipe drainage, timeout enforcement, and cancellation happen. The code snippet is "
              "simplified; the real function closes handles on every failure path.")


def slide_metrics(prs):
    slide, top = add_slide_base(
        prs, "Measurement model", "Nine signals, each tied to a native OS source.",
        "The report keeps physical memory (RSS) separate from commit charge and labels both.",
        number=8)

    data = [
        ["Metric", "Native source / API", "Unit", "Why it matters"],
        ["Wall-clock", "QueryPerformanceCounter · clock_gettime(MONOTONIC)", "s", "Real latency seen by the user"],
        ["User CPU", "GetProcessTimes · getrusage", "s", "Time in application code"],
        ["Kernel CPU", "GetProcessTimes · getrusage", "s", "Syscalls, I/O, paging"],
        ["CPU utilization", "total CPU / wall × 100", "%", "Saturation; can exceed 100% for a tree"],
        ["Peak RSS", "GetProcessMemoryInfo.PeakWorkingSetSize", "bytes", "Physical memory high-water mark"],
        ["Peak commit", "Job Object PeakJobMemoryUsed", "bytes", "Virtual commit / pagefile pressure"],
        ["Page faults", "PSAPI · job accounting", "count", "Memory-touch behavior"],
        ["I/O", "GetProcessIoCounters · job I/O", "bytes, ops", "Disk / device traffic"],
        ["Process tree", "Job Object TotalProcesses", "count", "Recursive accounting, not root-only"],
    ]
    add_table(slide, data, M, top, CW, 4.55,
              [1.55, 4.55, 0.95, 5.05],
              font_size=8.4, header_size=8.4, row_height=0.41,
              first_col_bold=True, align_center={2})

    add_rect(slide, M, 6.10, CW, 0.62, fill=RGBColor(0xEC, 0xFD, 0xF5),
             line=RGBColor(0xA7, 0xF3, 0xD0), radius=0.05)
    add_textbox(slide, M + 0.18, 6.18, CW - 0.36, 0.46,
                [{"text": "RSS is resident physical memory. Commit is virtual/pagefile-backed. A large allocation can raise commit without raising RSS — so CRR reports both.",
                  "size": 8.7, "color": RGBColor(0x06, 0x5F, 0x46), "bold": True, "line": 1.0}])

    add_notes(slide,
              "This table is the contract between the OS and the report. Every row maps to a specific API. "
              "The RSS-versus-commit distinction is a common source of wrong claims: PeakWorkingSetSize is "
              "physical memory, PeakJobMemoryUsed is commit charge. The GUI labels the second value 'Peak "
              "Commit / Pagefile' to keep that clear.")


def slide_stats(prs):
    slide, top = add_slide_base(
        prs, "Algorithm 1 · descriptive statistics", "Summarize N runs without numerical blow-up.",
        "Two passes, Bessel correction, O(N) time, O(1) auxiliary space — no temporary per-metric arrays.",
        number=9)

    # Formula card
    formula = add_rect(slide, M, top, 6.05, 2.35, fill=INK, line=None, radius=0.05)
    add_textbox(slide, M + 0.22, top + 0.14, 5.6, 0.22,
                [{"text": "SAMPLE MOMENTS", "size": 8.2, "color": CYAN, "bold": True}])
    add_textbox(slide, M + 0.22, top + 0.44, 5.6, 0.48,
                [{"text": "μ = (1/N) Σ xᵢ", "size": 22, "color": WHITE, "font": "Cambria Math", "bold": True}])
    add_textbox(slide, M + 0.22, top + 1.00, 5.6, 0.48,
                [{"text": "s = √( Σ(xᵢ − μ)² / (N − 1) )", "size": 19, "color": WHITE, "font": "Cambria Math", "bold": True}])
    add_textbox(slide, M + 0.22, top + 1.58, 5.6, 0.56,
                [{"text": "min = observed lower bound   ·   max = observed upper bound", "size": 9.0, "color": SOFT, "font": MONO}])

    # Why two passes
    add_card(slide, 6.95, top, 5.75, 2.35,
             "Why two passes?",
             ["One-pass Σx² − (Σx)²/N can lose precision when variance is tiny relative to the mean squared.",
              "Pass 1 computes μ; pass 2 sums squared deviations from μ.",
              "Bessel's N−1 makes the sample variance an unbiased estimator.",
              "Each metric is read directly from the run record; no nine temporary arrays.",
              "Ground-truth check in the suite: [1, 2, 3] → μ = 2.0, s = 1.0."],
             accent=EMERALD, title_size=11.5, body_size=8.6)

    # Example
    add_textbox(slide, M, top + 2.62, 5.9, 0.24,
                [{"text": "LIVE EXAMPLE  ·  -n 5  cpu_burn.exe 300", "size": 8.2, "color": AMBER, "bold": True}])
    data = [
        ["Statistic", "Wall time"],
        ["Mean", "0.3516 s"],
        ["Minimum", "0.3409 s"],
        ["Maximum", "0.3664 s"],
        ["Std. deviation", "0.0115 s"],
    ]
    add_table(slide, data, M, top + 2.90, 5.9, 1.95,
              [3.0, 2.9], font_size=9.0, header_size=8.6, row_height=0.34,
              first_col_bold=True, align_center={1})

    # Interpretation card
    add_card(slide, 6.95, top + 2.62, 5.75, 2.05,
             "What it answers",
             ["How long does the command usually take? (mean)",
              "How noisy is the measurement? (stddev)",
              "What are the observed extremes? (min/max)",
              "Is a change larger than normal run-to-run variation?",
              "The benchmark table reports all four for every scalar metric."],
             accent=CYAN, title_size=11.5, body_size=8.8)
    add_textbox(slide, 6.95, top + 4.80, 5.75, 0.40,
                [{"text": "Descriptive statistics do not explain why a run is slow; they establish the baseline that EMA, Z-score, and threshold analysis build on.",
                  "size": 8.4, "color": MUTED, "italic": True, "line": 1.0}])

    add_notes(slide,
              "This is the first of the four algorithms: descriptive statistics over N runs. The two-pass "
              "method is deliberate. A naive one-pass sum of squares can cancel catastrophically when the "
              "variance is small compared with the mean. Bessel's correction uses N-1. The implementation "
              "reads each metric from crr_metrics_t directly, so it does not allocate nine temporary arrays.")


def slide_algorithms(prs):
    slide, top = add_slide_base(
        prs, "Algorithms 2–4 · time-series analysis", "Three lenses on a repeated wall-time series.",
        "Each algorithm answers a different question; none of them is sufficient on its own.",
        number=10)

    cards = [
        ("EMA", "Trend smoothing", CYAN,
         "E₁ = x₁\nEₜ = αxₜ + (1−α)Eₜ₋₁",
         ["α = 0.30 in CRR", "Dampens short-lived noise", "Lower α = smoother, slower", "O(N) time · O(1) space"]),
        ("Z-SCORE", "Relative anomaly", AMBER,
         "zᵢ = (xᵢ − μ) / s\nflag if |zᵢ| ≥ 2.0",
         ["Sample stddev (N−1)", "Welford accumulation", "Constant series → z = 0", "O(N) time · O(1) space"]),
        ("THRESHOLD", "Absolute budget", EMERALD,
         "flag if xᵢ ≥ T\nT = user limit or mean",
         ["Equality counts as a hit", "Independent of distribution", "Needs a meaningful T", "O(N) time · O(1) space"]),
    ]
    x = M
    for title, subtitle, accent, formula, bullets in cards:
        card = add_rect(slide, x, top, 3.86, 3.55, fill=PAPER, line=LIGHT, radius=0.05)
        add_rect(slide, x, top, 3.86, 0.075, fill=accent, line=None,
                 shape_type=MSO_SHAPE.RECTANGLE)
        add_textbox(slide, x + 0.18, top + 0.18, 3.5, 0.26,
                    [{"text": title, "size": 9.0, "color": accent, "bold": True}])
        add_textbox(slide, x + 0.18, top + 0.44, 3.5, 0.24,
                    [{"text": subtitle, "size": 10.0, "color": MUTED}])
        add_rect(slide, x + 0.18, top + 0.82, 3.50, 0.95, fill=WHITE, line=LIGHT, radius=0.04)
        add_textbox(slide, x + 0.28, top + 0.90, 3.30, 0.78,
                    [{"text": formula, "size": 11.0, "color": INK, "font": "Cambria Math", "bold": True, "line": 1.15}])
        y = top + 1.95
        for b in bullets:
            add_textbox(slide, x + 0.20, y, 3.45, 0.24,
                        [{"text": "•  " + b, "size": 8.3, "color": SLATE}])
            y += 0.30
        x += 4.13

    add_rect(slide, M, 5.55, CW, 0.70, fill=INK, line=None, radius=0.05)
    add_textbox(slide, M + 0.22, 5.64, CW - 0.44, 0.52,
                [{"text": "EMA shows direction  ·  Z-score shows relative deviation  ·  threshold shows absolute budget.   A flag is a prompt for investigation, not proof of a regression.",
                  "size": 10.2, "color": WHITE, "bold": True, "align": PP_ALIGN.CENTER, "line": 1.0}])

    add_textbox(slide, M, 6.42, CW, 0.34,
                [{"text": "CLI defaults: α = 0.30  ·  |z| ≥ 2.0  ·  threshold = batch mean unless --wall-time-threshold is supplied.",
                  "size": 8.8, "color": MUTED, "align": PP_ALIGN.CENTER}])

    add_notes(slide,
              "These are the three added time-series algorithms. EMA is the online smoother: the first value "
              "seeds it, then each new sample is weighted by alpha. Z-score standardizes each sample by the "
              "batch mean and sample standard deviation; CRR uses Welford accumulation and flags |z| >= 2. "
              "Threshold detection is the simplest: compare each value to an absolute budget, with equality "
              "counting as a hit. All three are O(N) time and O(1) auxiliary space.")


def slide_algorithms_product(prs):
    slide, top = add_slide_base(
        prs, "Algorithms in the product", "Same math, different surfaces.",
        "The algorithms are not applied everywhere: each surface uses the lens that fits its data.",
        number=11)

    data = [
        ["Surface", "Stats", "EMA", "Z", "Thr.", "What the user sees"],
        ["CLI  -n N", "✓", "—", "—", "—", "Mean / min / max / stddev table"],
        ["CLI  --analyze", "✓", "✓", "✓", "✓", "Per-run EMA, Z-score, outlier, threshold on stderr"],
        ["GUI live dashboard", "—", "✓", "✓", "✓", "Raw + EMA CPU/RSS, limit line, live Z outliers, latest hit"],
        ["GUI Benchmark Lab", "✓", "✓", "✓", "✓", "Raw line, EMA, red outliers, purple threshold hits"],
        ["CPU / RSS limits", "—", "—", "—", "✓", "Live and completed-run OVER / HIGH warnings"],
        ["CRR self-performance", "—", "—", "—", "✓", "CRR CPU/RSS gauges, separate from target"],
    ]
    add_table(slide, data, M, top, CW, 2.95,
              [2.25, 0.72, 0.62, 0.52, 0.62, 7.37],
              font_size=8.6, header_size=8.4, row_height=0.38,
              first_col_bold=True, align_center={1, 2, 3, 4})

    add_textbox(slide, M, top + 3.22, 5.9, 0.24,
                [{"text": "SAMPLE  ·  5 RUNS, WALL TIME (s)", "size": 8.2, "color": AMBER, "bold": True}])
    code = [
        "Run  Measured   EMA      Z-score  Outlier  Threshold",
        "1    0.360756   0.360756  0.7975   no       no",
        "2    0.341830   0.355079 -0.8553   no       no",
        "3    0.366414   0.358479  1.2916   no       no",
        "4    0.340910   0.353208 -0.9356   no       no",
        "5    0.348210   0.351709 -0.2982   no       no",
    ]
    add_code_box(slide, M, top + 3.50, 7.55, 1.28, code, size=7.6,
                 title="stderr  ·  --analyze  ·  threshold 0.500000 s")

    add_card(slide, 8.38, top + 3.22, 4.32, 1.56,
             "Why stderr?",
             ["Analysis and live alerts are diagnostics.",
              "JSON/CSV on stdout or -o stay machine-readable.",
              "Exit status still reflects the child, not a warning."],
             accent=CYAN, title_size=10.5, body_size=8.4)

    add_textbox(slide, M, 6.56, CW, 0.28,
                [{"text": "The GUI calls the same crr_compute_ema(), crr_detect_zscore_outliers(), and crr_detect_threshold() routines as the CLI.",
                  "size": 8.6, "color": MUTED, "italic": True, "align": PP_ALIGN.CENTER}])

    add_notes(slide,
              "This matrix prevents a common overclaim: not every algorithm runs on every surface. The live "
              "dashboard applies EMA, Z-score, and threshold to its rolling 120-sample CPU/RSS window: raw + EMA "
              "lines, a dashed limit line when on scale, red circles for window outliers, and a purple square on "
              "the latest at/above-limit sample. The Benchmark Lab uses all four on completed runs. The CLI "
              "--analyze path uses all four and writes to stderr so JSON/CSV stay parseable. CPU/RSS limits are "
              "threshold checks; the CRR self-performance panel uses threshold gauges only. The sample table is "
              "from the verified run used elsewhere in the report.")


def slide_gui(prs):
    slide, top = add_slide_base(
        prs, "GUI · control panel", "A live dashboard over the same C core.",
        "Every control drives the real executor; the screenshot is generated by tools/capture_gui.ps1.",
        number=12)

    img_path = SHOTS / "03_gui_benchmark.png"
    img_w = 7.20
    img_h = img_w * 720 / 980
    pic = slide.shapes.add_picture(str(img_path), Inches(0.50), Inches(1.50),
                                   width=Inches(img_w), height=Inches(img_h))
    pic.line.color.rgb = LIGHT
    pic.line.width = Pt(1)

    # Numbered badges in the margins, so they never cover the screenshot text.
    left_badges = [(0.22, 1.86, "1"), (0.22, 2.31, "2"), (0.22, 2.73, "3"), (0.22, 4.12, "4")]
    right_badges = [(7.76, 2.80, "5"), (7.76, 5.38, "6")]
    for x, y, n in left_badges + right_badges:
        add_circle(slide, x, y, 0.24, INK, n, size=7.5)
    for x, y, n in left_badges:
        add_line(slide, x + 0.24, y + 0.12, 0.50, y + 0.12, color=SOFT, width=0.75)
    for x, y, n in right_badges:
        add_line(slide, 7.70, y + 0.12, x, y + 0.12, color=SOFT, width=0.75)

    # Right legend
    add_textbox(slide, 8.45, 1.50, 4.25, 0.24,
                [{"text": "WHAT TO POINT AT", "size": 8.4, "color": CYAN, "bold": True}])
    legend = [
        ("1", "Command, working directory, and four quick presets"),
        ("2", "Timeout / repeat count; Job Object and capture toggles"),
        ("3", "Run, Cancel, Clear, Expand Chart, Analysis Settings"),
        ("4", "12-row metrics ListView; benchmark rows switch to stats"),
        ("5", "Live raw + EMA CPU/RSS, limit line, Z/hit markers"),
        ("6", "Child output + full report; JSON / CSV / Copy Report"),
    ]
    y = 1.80
    for n, text in legend:
        add_circle(slide, 8.48, y + 0.02, 0.24, CYAN, n, size=7.5)
        add_textbox(slide, 8.82, y, 3.88, 0.44,
                    [{"text": text, "size": 8.4, "color": SLATE, "line": 1.0}])
        y += 0.52

    add_rect(slide, 8.45, 5.22, 4.25, 0.72, fill=RGBColor(0xEC, 0xFD, 0xF5),
             line=RGBColor(0xA7, 0xF3, 0xD0), radius=0.05)
    add_textbox(slide, 8.58, 5.30, 4.0, 0.56,
                [{"text": "Same metrics contract as the CLI. The GUI adds live sampling, charts, and exports.",
                  "size": 8.3, "color": RGBColor(0x06, 0x5F, 0x46), "bold": True, "line": 1.0}])

    add_textbox(slide, 0.50, 6.86, 7.20, 0.22,
                [{"text": "Figure 3 — three-run benchmark. The chart shows wall time, EMA, CPU, and peak RSS.",
                  "size": 7.8, "color": MUTED, "italic": True}])

    add_notes(slide,
              "Use the actual screenshot, not a mockup. The left side is the control strip: command, working "
              "directory, presets, timeout, repeat, child tracking, capture. The action row includes Run, "
              "Cancel, Clear, Expand Chart, and Analysis Settings. The left pane is a 12-row ListView. The "
              "right pane stacks the GDI chart over the original text report. The six callouts are the "
              "features an evaluator should try first.")


def slide_gui_async(prs):
    slide, top = add_slide_base(
        prs, "GUI · responsiveness & safety", "The UI thread never waits on the child.",
        "A worker thread owns the supervisor loop; the UI thread only renders messages and validates input.",
        number=13)

    # Sequence diagram
    add_textbox(slide, M, top, 5.7, 0.24,
                [{"text": "THREAD MODEL", "size": 8.4, "color": CYAN, "bold": True}])
    ui = add_rect(slide, M, top + 0.30, 2.55, 0.62, fill=RGBColor(0xEC, 0xFE, 0xFF),
                  line=CYAN, radius=0.05)
    add_textbox(slide, M + 0.14, top + 0.38, 2.25, 0.22,
                [{"text": "UI thread", "size": 10, "color": INK, "bold": True}])
    add_textbox(slide, M + 0.14, top + 0.60, 2.25, 0.22,
                [{"text": "message pump · controls", "size": 7.6, "color": MUTED}])
    worker = add_rect(slide, M + 3.15, top + 0.30, 2.55, 0.62, fill=RGBColor(0xFF, 0xFB, 0xEB),
                      line=AMBER, radius=0.05)
    add_textbox(slide, M + 3.29, top + 0.38, 2.25, 0.22,
                [{"text": "Worker thread", "size": 10, "color": INK, "bold": True}])
    add_textbox(slide, M + 3.29, top + 0.60, 2.25, 0.22,
                [{"text": "CreateThread · executor", "size": 7.6, "color": MUTED}])
    add_arrow(slide, M + 2.60, top + 0.50, 0.45, 0.18, color=LIGHT, direction="right")
    add_textbox(slide, M + 2.56, top + 0.70, 0.55, 0.20,
                [{"text": "spawn", "size": 6.8, "color": MUTED, "align": PP_ALIGN.CENTER}])

    steps = [
        ("WM_CRR_PROGRESS", "elapsed, CPU %, current RSS", CYAN),
        ("WM_CRR_FINISHED", "metrics + report buffer", EMERALD),
        ("Cancel flag", "executor terminates the job tree", RED),
        ("WM_DESTROY", "cancel · wait ≤ 5 s · close handle", VIOLET),
    ]
    y = top + 1.12
    for label, detail, accent in steps:
        row = add_rect(slide, M, y, 5.7, 0.46, fill=PAPER, line=LIGHT, radius=0.04)
        add_rect(slide, M, y, 0.05, 0.46, fill=accent, line=None,
                 shape_type=MSO_SHAPE.RECTANGLE)
        add_textbox(slide, M + 0.14, y + 0.11, 2.05, 0.22,
                    [{"text": label, "size": 8.2, "color": INK, "bold": True, "font": MONO}])
        add_textbox(slide, M + 2.25, y + 0.11, 3.30, 0.22,
                    [{"text": detail, "size": 7.8, "color": SLATE}])
        y += 0.53

    add_textbox(slide, M, top + 3.38, 5.7, 0.24,
                [{"text": "RESULT", "size": 8.4, "color": EMERALD, "bold": True}])
    add_textbox(slide, M, top + 3.64, 5.7, 0.68,
                [{"text": "Live status updates and charts remain responsive while the target runs; closing the window cannot free state under a running worker.",
                  "size": 9.0, "color": SLATE, "line": 1.1}])

    # Right: validation
    add_textbox(slide, 6.75, top, 5.95, 0.24,
                [{"text": "VALIDATION & FAILURE HANDLING", "size": 8.4, "color": AMBER, "bold": True}])
    validation = [
        ("Numeric fields", "Digits only; timeout ≤ 4,294,967 s; repeat 1–10,000. Invalid input opens a message naming the field and returns focus.", CYAN),
        ("Export gating", "Run, Cancel, and all exports share one enable/disable helper; no half-updated report can be saved mid-run.", EMERALD),
        ("Launch failure", "Missing executable → FAILED / ERROR, zero metrics, clear status. Not SUCCESS (Exit Code: 1).", RED),
        ("I/O errors", "Unwritable report path and clipboard failure are reported, not silently ignored.", AMBER),
    ]
    y = top + 0.30
    for title, body, accent in validation:
        add_card(slide, 6.75, y, 5.95, 0.78, title, [body], accent=accent,
                 title_size=9.4, body_size=8.2)
        y += 0.88

    add_rect(slide, M, 6.28, CW, 0.46, fill=INK, line=None, radius=0.05)
    add_textbox(slide, M + 0.15, 6.36, CW - 0.30, 0.30,
                [{"text": "57 scripted GUI interaction checks  ·  cancel, close-mid-run, export, resize, invalid input",
                  "size": 8.4, "color": WHITE, "bold": True, "align": PP_ALIGN.CENTER}])

    add_notes(slide,
              "The GUI is responsive because the supervisor loop runs on a worker thread. The worker posts "
              "WM_CRR_PROGRESS with elapsed/CPU/RSS and WM_CRR_FINISHED with the completed metrics. The UI "
              "thread never blocks. Cancellation is a flag checked by the executor. Shutdown cancels, waits "
              "up to five seconds, then closes the handle before freeing state. Validation is field-specific; "
              "exports are disabled during a run.")


def slide_hazards(prs):
    slide, top = add_slide_base(
        prs, "Systems engineering", "Four failure modes we designed out.",
        "Each hazard has a concrete mechanism, a fix, and a regression test — not just a happy-path demo.",
        number=14)

    hazards = [
        ("01", "Process-tree race", CYAN,
         "A child can spawn and exit before discovery.",
         "Create suspended → assign Job Object → resume.",
         "child_spawner tracks ≥ 2 processes; 6 assertions.",
         "Ordering beats polling."),
        ("02", "Pipe deadlock", AMBER,
         "4 KB pipe fills; child blocks on write.",
         "PeekNamedPipe drain in the polling loop, even with no sink.",
         "200 KB flood completes < 3 s; 3 assertions.",
         "Drain, don't wait."),
        ("03", "Orphan pipe hang", VIOLET,
         "Detached child keeps the pipe write end open.",
         "Post-exit drain polls and stops after 250 ms.",
         "8 s orphan returns in ~0.3 s; 2 assertions.",
         "Bound every wait."),
        ("04", "False launch success", RED,
         "cmd.exe fallback masks a missing executable.",
         "Classify CreateProcessA errors; shell only for shell lines.",
         "Missing command → FAILED (Launch Error), exit 1; 6 assertions.",
         "Never infer success from a fallback."),
    ]
    positions = [(M, top), (6.85, top), (M, top + 2.12), (6.85, top + 2.12)]
    for (num, title, accent, problem, fix, evidence, lesson), (x, y) in zip(hazards, positions):
        card = add_rect(slide, x, y, 5.85, 1.88, fill=PAPER, line=LIGHT, radius=0.05)
        add_rect(slide, x, y, 0.06, 1.88, fill=accent, line=None,
                 shape_type=MSO_SHAPE.RECTANGLE)
        add_circle(slide, x + 0.18, y + 0.16, 0.36, accent, num, size=8.5)
        add_textbox(slide, x + 0.66, y + 0.14, 4.9, 0.26,
                    [{"text": title, "size": 11.0, "color": INK, "bold": True}])
        add_textbox(slide, x + 0.66, y + 0.42, 4.95, 0.28,
                    [{"text": "Risk: " + problem, "size": 8.2, "color": SLATE}])
        add_textbox(slide, x + 0.66, y + 0.72, 4.95, 0.40,
                    [{"text": "Fix: " + fix, "size": 8.2, "color": accent, "bold": True, "line": 1.0}])
        add_textbox(slide, x + 0.66, y + 1.14, 4.95, 0.30,
                    [{"text": "Evidence: " + evidence, "size": 7.8, "color": MUTED, "line": 1.0}])
        add_textbox(slide, x + 0.66, y + 1.48, 4.95, 0.24,
                    [{"text": "Lesson: " + lesson, "size": 7.8, "color": accent, "italic": True}])

    add_rect(slide, M, 6.05, CW, 0.58, fill=RGBColor(0xFF, 0xF7, 0xED),
             line=RGBColor(0xFE, 0xD7, 0xAA), radius=0.05)
    add_textbox(slide, M + 0.18, 6.13, CW - 0.36, 0.42,
                [{"text": "Test-first hardening: 18 defects found and resolved, including JSON escaping, CSV quoting, pipe-drain deadlock, launch classification, GUI teardown, and job-wide I/O aggregation.",
                  "size": 8.5, "color": RGBColor(0x9A, 0x34, 0x12), "bold": True, "line": 1.0}])

    add_notes(slide,
              "These are the four systems hazards that matter most in this project. For each one, state the "
              "risk, the fix, and the regression evidence. The process-tree race is solved by ordering. The "
              "pipe deadlock is solved by draining even when no sink is attached. The orphan hang is solved "
              "by a bounded post-exit drain. The false success is solved by classifying launch errors and "
              "only using cmd.exe when the line is genuinely a shell line.")


def slide_testing(prs):
    slide, top = add_slide_base(
        prs, "Verification", "Real child processes. No mocked metrics.",
        "The test runner links the same libcrr.a as the shipped CLI and asserts on actual OS measurements.",
        number=15)

    # Top KPI band
    band = add_rect(slide, M, top, CW, 1.02, fill=INK, line=None, radius=0.05)
    kpis = [
        ("98 / 98", "core assertions", "17 suites · 0 failures", EMERALD),
        ("57", "GUI checks", "scripted interactions", CYAN),
        ("18", "defects fixed", "test-first hardening", AMBER),
    ]
    x = M + 0.35
    widths = [4.0, 3.6, 3.6]
    for (value, label, sub, color), w in zip(kpis, widths):
        add_textbox(slide, x, top + 0.12, w, 0.42,
                    [{"text": value, "size": 25, "color": color, "bold": True}])
        add_textbox(slide, x, top + 0.52, w, 0.22,
                    [{"text": label, "size": 8.8, "color": WHITE, "bold": True}])
        add_textbox(slide, x, top + 0.73, w, 0.20,
                    [{"text": sub, "size": 7.6, "color": SOFT}])
        x += w

    add_textbox(slide, M, top + 1.22, 5.7, 0.24,
                [{"text": "ASSERTIONS BY SUITE", "size": 8.2, "color": MUTED, "bold": True}])
    data = [
        ["Suite", "n"],
        ["EMA / Z-score / threshold", "21"],
        ["Error handling & validation", "15"],
        ["Serializer escaping", "8"],
        ["Byte & time formatters", "7"],
        ["Statistics", "6"],
        ["JSON & CSV", "6"],
        ["Missing command", "6"],
        ["Options", "5"],
        ["Job Object tree", "5"],
        ["Other 8 suites", "19"],
    ]
    add_table(slide, data, M, top + 1.50, 5.7, 3.30,
              [4.7, 1.0], font_size=8.0, header_size=8.0, row_height=0.28,
              first_col_bold=False, align_center={1})

    # Chart
    chart_data = CategoryChartData()
    chart_data.categories = [
        "Options", "Formatters", "Statistics", "Analysis", "JSON/CSV", "Escaping",
        "Errors", "Exit codes", "Wall time", "CPU", "RSS", "Timeout",
        "Capture", "Pipe drain", "Orphan", "Missing cmd", "Job tree",
    ]
    chart_data.add_series("Assertions", (5, 7, 6, 21, 6, 8, 15, 2, 3, 2, 2, 3, 2, 3, 2, 5, 6))
    gf = slide.shapes.add_chart(XL_CHART_TYPE.BAR_CLUSTERED, Inches(6.55), Inches(top + 1.18),
                                Inches(6.15), Inches(3.55), chart_data)
    chart = gf.chart
    chart.has_title = True
    chart.chart_title.text_frame.text = "98 assertions across 17 suites"
    for p in chart.chart_title.text_frame.paragraphs:
        for r in p.runs:
            r.font.size = Pt(10)
            r.font.bold = True
            r.font.name = FONT
            r.font.color.rgb = INK
    chart.has_legend = False
    chart.font.name = FONT
    chart.font.size = Pt(8)
    chart.font.color.rgb = SLATE
    plot = chart.plots[0]
    plot.gap_width = 35
    plot.has_data_labels = True
    plot.data_labels.font.size = Pt(7.5)
    plot.data_labels.font.name = FONT
    plot.data_labels.font.color.rgb = INK
    series = plot.series[0]
    series.format.fill.solid()
    series.format.fill.fore_color.rgb = CYAN
    chart.value_axis.maximum_scale = 25
    chart.value_axis.major_unit = 5
    chart.value_axis.has_major_gridlines = True
    chart.value_axis.major_gridlines.format.line.color.rgb = LIGHT
    chart.value_axis.tick_labels.font.size = Pt(7.5)
    chart.category_axis.tick_labels.font.size = Pt(7.2)
    chart.category_axis.format.line.color.rgb = LIGHT
    chart.value_axis.format.line.fill.background()

    add_textbox(slide, M, 6.58, CW, 0.30,
                [{"text": "Environment: Windows 11 x64 (build 26300)  ·  GCC 15.2.0 (MinGW-w64)  ·  build.bat  ·  bin\\test_runner.exe  ·  exit code 0.",
                  "size": 8.4, "color": MUTED, "align": PP_ALIGN.CENTER}])

    add_notes(slide,
              "The testing story is the strongest evidence in the deck. The runner links the same static "
              "library as the CLI, spawns real child processes, and checks real measurements. 98 assertions "
              "across 17 suites, 100% pass. The GUI has 57 scripted interaction checks. 18 defects were found "
              "and fixed. The bar chart shows where the assertions are concentrated: analysis, error handling, "
              "escaping, and the process tree.")


def slide_build(prs):
    slide, top = add_slide_base(
        prs, "Build & run", "From clean checkout to measured command in two steps.",
        "No package manager, no runtime, no generated project files — a C compiler and windres are enough.",
        number=16)

    add_textbox(slide, M, top, 5.8, 0.24,
                [{"text": "PREREQUISITES", "size": 8.4, "color": CYAN, "bold": True}])
    prereq = [
        ("OS", "Windows 10/11 x64 for the full feature set"),
        ("Compiler", "MinGW-w64 GCC with C11 support"),
        ("Binutils", "windres.exe (manifest/resources)"),
        ("Optional", "mingw32-make for the Makefile path"),
        ("Runtime", "None — no DLLs, frameworks, or package manager"),
    ]
    y = top + 0.32
    for k, v in prereq:
        add_textbox(slide, M, y, 1.05, 0.24,
                    [{"text": k.upper(), "size": 7.8, "color": MUTED, "bold": True}])
        add_textbox(slide, M + 1.12, y - 0.01, 4.6, 0.34,
                    [{"text": v, "size": 8.8, "color": SLATE, "line": 1.0}])
        y += 0.50

    add_textbox(slide, M, top + 2.95, 5.8, 0.24,
                [{"text": "TWO COMMANDS", "size": 8.4, "color": AMBER, "bold": True}])
    add_code_box(slide, M, top + 3.22, 5.8, 0.92,
                 ["build.bat", "run_tests.bat"], size=11.0,
                 title="cmd.exe  ·  repository root")
    add_textbox(slide, M, top + 4.25, 5.8, 0.46,
                [{"text": "Expected: TEST SUMMARY: Total: 98 | Passed: 98 | Failed: 0. The build creates bin\\crr.exe, bin\\crr_gui.exe, seven workloads, and bin\\test_runner.exe.",
                  "size": 8.2, "color": MUTED, "line": 1.05}])

    add_textbox(slide, 6.70, top, 5.95, 0.24,
                [{"text": "USAGE CHEAT SHEET", "size": 8.4, "color": EMERALD, "bold": True}])
    code = [
        "# single run, human report",
        "bin\\crr.exe -q -- bin\\mem_burn.exe 25",
        "",
        "# 5-run benchmark + analysis",
        "bin\\crr.exe -q -n 5 --analyze -- bin\\cpu_burn.exe 300",
        "",
        "# JSON export + timeout + tree tracking",
        "bin\\crr.exe -f json -o run.json -t 5s -- bin\\child_spawner.exe",
        "",
        "# GUI control panel",
        "bin\\crr_gui.exe",
    ]
    add_code_box(slide, 6.70, top + 0.32, 5.95, 2.55, code, size=8.3,
                 title="copy/paste examples")

    add_rect(slide, 6.70, top + 3.02, 5.95, 0.72, fill=RGBColor(0xEC, 0xFD, 0xF5),
             line=RGBColor(0xA7, 0xF3, 0xD0), radius=0.05)
    add_textbox(slide, 6.85, top + 3.10, 5.65, 0.56,
                [{"text": "Clean rebuild:  mingw32-make clean  &&  mingw32-make all",
                  "size": 8.8, "color": RGBColor(0x06, 0x5F, 0x46), "bold": True, "font": MONO},
                 {"text": "build.bat is the recommended one-click Windows path; the Makefile is the portable alternative.",
                  "size": 7.8, "color": RGBColor(0x06, 0x5F, 0x46), "line": 1.0, "space_before": 3}])

    add_card(slide, 6.70, top + 3.90, 5.95, 1.05,
             "Build pipeline",
             ["3 core objects → build/libcrr.a → bin/crr.exe → resource.o → bin/crr_gui.exe",
              "→ seven workloads → bin/test_runner.exe. Every stage fails fast with a clear message."],
             accent=CYAN, title_size=9.6, body_size=8.2)

    add_notes(slide,
              "The evaluator needs two commands: build.bat and run_tests.bat. The build uses GCC C11 and "
              "windres, and produces both interfaces plus the test runner and workloads. The usage examples "
              "cover a single run, a benchmark with analysis, a JSON export with timeout and tree tracking, "
              "and the GUI. The clean rebuild is optional.")


def slide_deliverables(prs):
    slide, top = add_slide_base(
        prs, "Deliverables", "Report, code, GUI, and template tell the same story.",
        "Traceability is explicit: each claim in the deck maps to a module and a test or screenshot.",
        number=17)

    data = [
        ["Requirement", "Implementation", "Evidence"],
        ["Execute / timeout / cancel", "crr_executor_win.c · CLI options", "Timeout suite · GUI cancel checks"],
        ["Peak RSS / commit / faults", "PSAPI · Job Object accounting", "RSS suite · 25 MiB workload"],
        ["Process-tree totals", "Job Objects · child_spawner", "Tree suite · 5 assertions"],
        ["Statistics / EMA / Z / threshold", "crr_stats.c/.h", "21 analysis assertions"],
        ["Human / JSON / CSV", "crr_formatter.c/.h", "Serialization + escaping suites"],
        ["GUI live dashboard / exports", "gui_main.c · chart.c", "57 GUI checks · 6 screenshots"],
    ]
    add_table(slide, data, M, top, CW, 3.05,
              [3.1, 3.5, 5.5], font_size=8.6, header_size=8.4, row_height=0.42,
              first_col_bold=True)

    add_textbox(slide, M, top + 3.28, 5.9, 0.24,
                [{"text": "REPORT MAP  ·  REPORT.md", "size": 8.4, "color": CYAN, "bold": True}])
    report_items = [
        "1  Title & team", "2  Overview", "3  Requirements", "4  Design", "5  Implementation",
        "6  GUI", "7  Testing", "8  Build/run", "9  Conclusion", "10 References",
    ]
    col1 = report_items[:5]
    col2 = report_items[5:]
    y = top + 3.56
    for a, b in zip(col1, col2):
        add_textbox(slide, M, y, 2.9, 0.26,
                    [{"text": a, "size": 8.6, "color": SLATE}])
        add_textbox(slide, M + 2.95, y, 2.9, 0.26,
                    [{"text": b, "size": 8.6, "color": SLATE}])
        y += 0.31

    add_textbox(slide, 6.85, top + 3.28, 5.8, 0.24,
                [{"text": "FILLED COURSE TEMPLATE", "size": 8.4, "color": AMBER, "bold": True}])
    card = add_rect(slide, 6.85, top + 3.56, 5.8, 1.68, fill=PAPER, line=LIGHT, radius=0.05)
    add_textbox(slide, 7.02, top + 3.66, 5.45, 0.26,
                [{"text": "Command Resource Reporter (#98)", "size": 10.0, "color": INK, "bold": True}])
    add_textbox(slide, 7.02, top + 3.94, 5.45, 1.25,
                [{"text": "9 members  ·  IDs  ·  groups F1/C1/C4", "size": 8.8, "color": SLATE},
                 {"text": "Team Grade table + individual grading columns", "size": 8.8, "color": SLATE, "space_before": 3},
                 {"text": "Blank marks for the evaluator", "size": 8.8, "color": SLATE, "space_before": 3},
                 {"text": "docs/templates/CRR_Project_Template_Filled.docx", "size": 7.8, "color": CYAN, "font": MONO, "space_before": 7},
                 {"text": "docs/presentation/CRR_Presentation.pptx", "size": 7.8, "color": CYAN, "font": MONO, "space_before": 2}])

    add_notes(slide,
              "This slide is the deliverable map. The report has ten sections, the code has the modules, "
              "the GUI has screenshots, and the template has the team roster and grading columns. The point "
              "is traceability: no claim is left without a file or a test. The filled template is generated "
              "from the same roster used in the report and on the team slide.")


def slide_limitations(prs):
    slide, top = add_slide_base(
        prs, "Honest status", "What works, what is bounded, what comes next.",
        "The report distinguishes measured evidence from goals and unvalidated paths.",
        number=18)

    add_textbox(slide, M, top, 5.9, 0.24,
                [{"text": "KNOWN LIMITATIONS", "size": 8.4, "color": RED, "bold": True}])
    limits = [
        "POSIX fallback is present but not built or run for this submission; it reports a reduced metric set.",
        "Windows-only GUI; ANSI APIs can misrender paths outside the active code page; font sizes do not scale with DPI.",
        "Observer overhead goal < 0.1% is not met for short runs: 0.98% host share for 100 ms, 0.04% for 3 s.",
        "A detached descendant that writes after the 250 ms drain window is not included in captured output.",
        "Commands run with the caller's permissions; CRR is a measurement tool, not a sandbox.",
        "GUI automation covers 57 interactions; some less common interactions remain manual.",
    ]
    y = top + 0.32
    for item in limits:
        add_textbox(slide, M, y, 0.18, 0.24,
                    [{"text": "•", "size": 10, "color": RED, "bold": True}])
        add_textbox(slide, M + 0.20, y - 0.01, 5.6, 0.44,
                    [{"text": item, "size": 8.5, "color": SLATE, "line": 1.0}])
        y += 0.55

    add_textbox(slide, 6.75, top, 5.9, 0.24,
                [{"text": "REALISTIC FUTURE WORK", "size": 8.4, "color": EMERALD, "bold": True}])
    future = [
        ("Linux depth", "eBPF tracing and process groups/cgroups for tree-wide timeout and accounting.", CYAN),
        ("Hardware counters", "PMU integration for IPC, cache misses, and branch mispredicts — requires privileged support.", AMBER),
        ("Platform polish", "UTF-8/W APIs, per-monitor DPI, and a validated POSIX executor.", VIOLET),
        ("Delivery", "More GUI automation, signed installer, and versioned JSON/CSV schemas.", EMERALD),
    ]
    y = top + 0.32
    for title, body, accent in future:
        add_card(slide, 6.75, y, 5.95, 0.88, title, [body], accent=accent,
                 title_size=9.8, body_size=8.4)
        y += 0.98

    add_rect(slide, M, 6.15, CW, 0.58, fill=RGBColor(0xFF, 0xF7, 0xED),
             line=RGBColor(0xFE, 0xD7, 0xAA), radius=0.05)
    add_textbox(slide, M + 0.18, 6.23, CW - 0.36, 0.42,
                [{"text": "The deck and report use the same wording for limitations: measured, bounded, or unvalidated — never presented as a guarantee.",
                  "size": 8.6, "color": RGBColor(0x9A, 0x34, 0x12), "bold": True, "line": 1.0}])

    add_notes(slide,
              "Do not hide the gaps. The POSIX path is a portability fallback, not a validated second platform. "
              "The GUI is Windows-only and uses ANSI APIs. The overhead goal is not universal: the measured "
              "host share is 0.98% for a 100 ms run and 0.04% for a 3 s run. The detached-descendant output "
              "is bounded by the 250 ms drain. CRR is not a sandbox. Future work is realistic, not a wish list.")


def slide_conclusion(prs):
    slide, top = add_slide_base(
        prs, "Conclusion", "A small tool that makes process cost visible.",
        "Correct systems behavior, useful analysis, and an evaluable deliverable.",
        number=19)

    cards = [
        ("CORRECT", CYAN, "Suspended launch + Job Objects + non-blocking pipe drain. The measurement boundary is the process tree."),
        ("USEFUL", EMERALD, "Descriptive statistics plus EMA, Z-score, and threshold analysis. Live GUI charts and structured exports."),
        ("EVALUABLE", AMBER, "Pure C11, two interfaces, 98/98 assertions, 57 GUI checks, a full report, and a filled team template."),
    ]
    x = M
    for title, accent, body in cards:
        add_card(slide, x, top, 3.86, 1.42, title, [body], accent=accent,
                 title_size=10.5, body_size=9.0)
        x += 4.13

    add_textbox(slide, M, top + 1.72, 7.1, 0.24,
                [{"text": "THREE-STEP DEMO", "size": 8.4, "color": CYAN, "bold": True}])
    demo = [
        ("1", "Single run", "bin\\crr.exe -q -- bin\\mem_burn.exe 25"),
        ("2", "Benchmark + analysis", "bin\\crr.exe -q -n 5 --analyze -- bin\\cpu_burn.exe 300"),
        ("3", "Live GUI", "bin\\crr_gui.exe  →  CPU Burn preset  →  Export JSON"),
    ]
    y = top + 2.02
    for num, title, cmd in demo:
        add_circle(slide, M, y + 0.04, 0.30, INK, num, size=8.5)
        add_textbox(slide, M + 0.42, y, 1.65, 0.24,
                    [{"text": title, "size": 8.8, "color": INK, "bold": True}])
        add_textbox(slide, M + 2.05, y, 5.0, 0.24,
                    [{"text": cmd, "size": 8.0, "color": SLATE, "font": MONO}])
        y += 0.46

    # Takeaway band
    add_rect(slide, M, 5.25, 7.1, 0.92, fill=PAPER, line=LIGHT, radius=0.05)
    add_rect(slide, M, 5.25, 0.06, 0.92, fill=CYAN, line=None,
             shape_type=MSO_SHAPE.RECTANGLE)
    add_textbox(slide, M + 0.22, 5.35, 6.70, 0.72,
                [{"text": "The takeaway", "size": 9.2, "color": CYAN, "bold": True},
                 {"text": "If a measurement can hang, miss children, or mistake a launch error for a result, it is not a measurement yet.",
                  "size": 10.0, "color": INK, "bold": True, "line": 1.05, "space_before": 3}])

    # Closing panel
    panel = add_rect(slide, 8.05, top + 1.72, 4.65, 2.65, fill=INK, line=None, radius=0.05)
    add_textbox(slide, 8.28, top + 1.90, 4.2, 0.30,
                [{"text": "PROJECT 98  ·  CSC4041", "size": 8.4, "color": CYAN, "bold": True}])
    add_textbox(slide, 8.28, top + 2.22, 4.2, 0.55,
                [{"text": "Questions?", "size": 28, "color": WHITE, "bold": True}])
    add_textbox(slide, 8.28, top + 2.84, 4.2, 0.90,
                [{"text": "Command Resource Reporter", "size": 10.5, "color": WHITE, "bold": True},
                 {"text": "CLI + Win32 GUI  ·  pure C11", "size": 8.8, "color": SOFT, "space_before": 4},
                 {"text": "Report · code · tests · template", "size": 8.8, "color": SOFT, "space_before": 2}])
    add_textbox(slide, 8.28, top + 3.82, 4.2, 0.30,
                [{"text": "Thank you.", "size": 11, "color": EMERALD, "bold": True}])

    add_textbox(slide, M, 6.78, CW, 0.22,
                [{"text": "Full evidence: REPORT.md  ·  README.md  ·  docs/screenshots/  ·  docs/presentation/  ·  docs/templates/",
                  "size": 8.0, "color": SOFT, "align": PP_ALIGN.CENTER}])

    add_notes(slide,
              "Close with the three-part claim: correct systems behavior, useful analysis, evaluable deliverable. "
              "Then run the three-step demo if time allows: a single run, a five-run analyzed benchmark, and "
              "the GUI with the CPU Burn preset and a JSON export. The full evidence is in REPORT.md, README.md, "
              "the screenshots, the presentation, and the filled template.")


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def main():
    prs = Presentation()
    prs.slide_width = Inches(W)
    prs.slide_height = Inches(H)

    slide_title(prs)
    slide_glance(prs)
    slide_problem(prs)
    slide_requirements(prs)
    slide_team(prs)
    slide_architecture(prs)
    slide_lifecycle(prs)
    slide_metrics(prs)
    slide_stats(prs)
    slide_algorithms(prs)
    slide_algorithms_product(prs)
    slide_gui(prs)
    slide_gui_async(prs)
    slide_hazards(prs)
    slide_testing(prs)
    slide_build(prs)
    slide_deliverables(prs)
    slide_limitations(prs)
    slide_conclusion(prs)

    # Core document properties
    cp = prs.core_properties
    cp.title = "Command Resource Reporter (CRR) — Technical Presentation"
    cp.subject = "CSC4041 Systems Programming Project 98"
    cp.author = "Systems Group Project Team"
    cp.keywords = "C11, process supervision, Job Objects, PSAPI, benchmarking, Win32 GUI"
    cp.comments = "Generated from REPORT.md and the verified 98/98 test run."

    OUT.parent.mkdir(parents=True, exist_ok=True)
    prs.save(OUT)
    print(f"Wrote {OUT} ({len(prs.slides)} slides)")


if __name__ == "__main__":
    main()
