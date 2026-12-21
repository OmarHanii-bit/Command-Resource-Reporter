#!/usr/bin/env python3
"""
Generate the filled course Project Template for Command Resource Reporter (#98).

The layout mirrors the one-page landscape course template: a Team Grade table
with blank evaluator columns, followed by the nine-member Team Members table
with IDs, groups, and blank individual grading columns.

Regenerate with:

    python docs/templates/generate_template.py

Output:
    docs/templates/CRR_Project_Template_Filled.docx
"""

from pathlib import Path

from docx import Document
from docx.enum.section import WD_ORIENT
from docx.enum.table import WD_ALIGN_VERTICAL, WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Pt, RGBColor

OUT = Path(__file__).resolve().parent / "CRR_Project_Template_Filled.docx"

NAVY = "1F3864"
BLUE = "2E75B6"
BORDER = "A6A6A6"
LAST_ROW = "F2F2F2"
INK = RGBColor(0x00, 0x00, 0x00)
WHITE = RGBColor(0xFF, 0xFF, 0xFF)
NAVY_RGB = RGBColor(0x1F, 0x38, 0x64)
MUTED = RGBColor(0x59, 0x59, 0x59)
FONT = "Calibri"

TEAM = [
    ("Omar Hani Mohamed", "692400470", "F1"),
    ("Mariam Yasser Abobakr", "692400268", "C1"),
    ("Habiba Mohamed Omar", "692400714", "C4"),
    ("Basmala Darwish", "692400400", "C4"),
    ("Mariam Wagih", "692400619", "C4"),
    ("Haneen Gamal", "692400593", "C4"),
    ("MennaAllah Gamal Ali", "692400739", "C4"),
    ("Eslam Mohamed Abdelmoniem", "692400314", "C1"),
    ("Ahmed Mohamed Ahmed Sharaf", "692400377", "C1"),
]


def shade(cell, fill):
    tc_pr = cell._tc.get_or_add_tcPr()
    for old in tc_pr.findall(qn("w:shd")):
        tc_pr.remove(old)
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), fill)
    tc_pr.append(shd)


def set_cell_margins(cell, top=40, bottom=40, left=80, right=80):
    tc_pr = cell._tc.get_or_add_tcPr()
    mar = OxmlElement("w:tcMar")
    for tag, value in (("top", top), ("left", left), ("bottom", bottom), ("right", right)):
        el = OxmlElement(f"w:{tag}")
        el.set(qn("w:w"), str(value))
        el.set(qn("w:type"), "dxa")
        mar.append(el)
    tc_pr.append(mar)


def set_cell_text(cell, text, *, bold=False, color=INK, size=10.5,
                  align=WD_ALIGN_PARAGRAPH.LEFT):
    cell.text = ""
    p = cell.paragraphs[0]
    p.alignment = align
    p.paragraph_format.space_before = Pt(0)
    p.paragraph_format.space_after = Pt(0)
    p.paragraph_format.line_spacing = 1.0
    lines = str(text).split("\n")
    for i, line in enumerate(lines):
        if i:
            p.add_run().add_break()
        run = p.add_run(line)
        run.font.name = FONT
        run.font.size = Pt(size)
        run.font.bold = bold
        run.font.color.rgb = color
    cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER


def set_table_borders(table, color=BORDER, size=4):
    tbl_pr = table._tbl.tblPr
    borders = OxmlElement("w:tblBorders")
    for edge in ("top", "left", "bottom", "right", "insideH", "insideV"):
        el = OxmlElement(f"w:{edge}")
        el.set(qn("w:val"), "single")
        el.set(qn("w:sz"), str(size))
        el.set(qn("w:space"), "0")
        el.set(qn("w:color"), color)
        borders.append(el)
    tbl_pr.append(borders)


def set_fixed_layout(table):
    tbl_pr = table._tbl.tblPr
    layout = OxmlElement("w:tblLayout")
    layout.set(qn("w:type"), "fixed")
    tbl_pr.append(layout)


def set_col_widths(table, widths):
    table.autofit = False
    set_fixed_layout(table)
    for row in table.rows:
        for cell, width in zip(row.cells, widths):
            cell.width = width
    for col, width in zip(table.columns, widths):
        col.width = width


def row_height(row, inches):
    tr_pr = row._tr.get_or_add_trPr()
    h = OxmlElement("w:trHeight")
    h.set(qn("w:val"), str(int(inches * 1440)))
    h.set(qn("w:hRule"), "atLeast")
    tr_pr.append(h)


def repeat_header(row):
    tr_pr = row._tr.get_or_add_trPr()
    el = OxmlElement("w:tblHeader")
    el.set(qn("w:val"), "true")
    tr_pr.append(el)


def add_paragraph_border_bottom(paragraph, color=NAVY, size=8, space=4):
    p_pr = paragraph._p.get_or_add_pPr()
    p_bdr = OxmlElement("w:pBdr")
    bottom = OxmlElement("w:bottom")
    bottom.set(qn("w:val"), "single")
    bottom.set(qn("w:sz"), str(size))
    bottom.set(qn("w:space"), str(space))
    bottom.set(qn("w:color"), color)
    p_bdr.append(bottom)
    p_pr.append(p_bdr)


def add_heading(doc, text, size=12.5, before=10, after=4):
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(before)
    p.paragraph_format.space_after = Pt(after)
    run = p.add_run(text)
    run.font.name = FONT
    run.font.size = Pt(size)
    run.font.bold = True
    run.font.color.rgb = NAVY_RGB
    return p


def main():
    doc = Document()

    section = doc.sections[0]
    section.orientation = WD_ORIENT.LANDSCAPE
    section.page_width = Inches(11.69)
    section.page_height = Inches(8.27)
    section.left_margin = Inches(0.75)
    section.right_margin = Inches(0.75)
    section.top_margin = Inches(0.55)
    section.bottom_margin = Inches(0.50)

    normal = doc.styles["Normal"]
    normal.font.name = FONT
    normal.font.size = Pt(10.5)
    normal.element.rPr.rFonts.set(qn("w:eastAsia"), FONT)

    # Title
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_after = Pt(10)
    run = p.add_run("PROJECT TEMPLATE")
    run.font.name = FONT
    run.font.size = Pt(20)
    run.font.bold = True
    run.font.color.rgb = NAVY_RGB

    # Project name
    p = doc.add_paragraph()
    p.paragraph_format.space_after = Pt(2)
    run = p.add_run("Project Name: Command Resource Reporter (#98)")
    run.font.name = FONT
    run.font.size = Pt(12)
    run.font.bold = True
    run.font.color.rgb = INK
    add_paragraph_border_bottom(p)

    # Team Grade table
    add_heading(doc, "Team Grade (all members)", before=12, after=4)
    grade = doc.add_table(rows=2, cols=5)
    grade.alignment = WD_TABLE_ALIGNMENT.CENTER
    set_table_borders(grade)
    grade_widths = [Inches(0.50), Inches(3.74), Inches(1.15), Inches(1.75), Inches(3.05)]
    grade_headers = ["#", "Criteria", "Max Mark", "Team Mark", "Notes"]
    for c, text in enumerate(grade_headers):
        cell = grade.cell(0, c)
        shade(cell, NAVY)
        set_cell_margins(cell)
        set_cell_text(
            cell, text, bold=True, color=WHITE, size=10.5,
            align=WD_ALIGN_PARAGRAPH.CENTER if c != 1 else WD_ALIGN_PARAGRAPH.LEFT,
        )
    row_height(grade.rows[0], 0.30)
    grade_row = ["1", "Project operational and correct", "7", "", ""]
    for c, text in enumerate(grade_row):
        cell = grade.cell(1, c)
        set_cell_margins(cell)
        set_cell_text(
            cell, text, bold=False, color=INK, size=10.5,
            align=WD_ALIGN_PARAGRAPH.CENTER if c != 1 else WD_ALIGN_PARAGRAPH.LEFT,
        )
    row_height(grade.rows[1], 0.30)
    set_col_widths(grade, grade_widths)

    # Team Members table
    add_heading(doc, "Team Members:", before=12, after=4)
    members = doc.add_table(rows=1 + len(TEAM), cols=9)
    members.alignment = WD_TABLE_ALIGNMENT.CENTER
    set_table_borders(members)
    member_widths = [
        Inches(0.42), Inches(2.55), Inches(1.15), Inches(0.72),
        Inches(0.95), Inches(1.10), Inches(1.10), Inches(1.10), Inches(1.10),
    ]
    member_headers = [
        "#", "Name", "ID", "Group",
        "Presentation\n(3)", "Code\nUnderstanding\n(5)",
        "Concept\nUnderstanding\n(5)", "Individual\nTotal (13)", "Final (20)",
    ]
    for c, text in enumerate(member_headers):
        cell = members.cell(0, c)
        shade(cell, NAVY if c < 4 else BLUE)
        set_cell_margins(cell, top=50, bottom=50)
        set_cell_text(
            cell, text, bold=True, color=WHITE, size=9.5,
            align=WD_ALIGN_PARAGRAPH.CENTER if c != 1 else WD_ALIGN_PARAGRAPH.LEFT,
        )
    row_height(members.rows[0], 0.62)
    repeat_header(members.rows[0])

    for i, (name, student_id, group) in enumerate(TEAM, start=1):
        values = [str(i), name, student_id, group, "", "", "", "", ""]
        for c, text in enumerate(values):
            cell = members.cell(i, c)
            if i == len(TEAM):
                shade(cell, LAST_ROW)
            set_cell_margins(cell)
            set_cell_text(
                cell, text, bold=False, color=INK, size=10,
                align=WD_ALIGN_PARAGRAPH.CENTER if c in (0, 2, 3) or c >= 4
                else WD_ALIGN_PARAGRAPH.LEFT,
            )
        row_height(members.rows[i], 0.34)
    set_col_widths(members, member_widths)

    # Footer note
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(12)
    run = p.add_run(
        "CSC4041 · Systems Programming · Fall 2026 · Project 98 · "
        "9 members — grading columns left blank for the evaluator."
    )
    run.font.name = FONT
    run.font.size = Pt(8.5)
    run.font.italic = True
    run.font.color.rgb = MUTED

    # Core properties
    cp = doc.core_properties
    cp.title = "Command Resource Reporter (#98) — Project Template"
    cp.subject = "CSC4041 Systems Programming Project 98"
    cp.author = "Systems Group Project Team"
    cp.keywords = "Project Template, CRR, team roster, grading"
    cp.comments = "Filled from the course Project Template with the nine-member roster; grading columns are blank."

    OUT.parent.mkdir(parents=True, exist_ok=True)
    doc.save(OUT)
    print(f"Wrote {OUT}")


if __name__ == "__main__":
    main()
