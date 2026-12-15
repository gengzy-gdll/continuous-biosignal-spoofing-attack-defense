"""Convert the final report Markdown to a properly-formatted Chinese .docx (for Feishu import)."""
import re
from docx import Document
from docx.shared import Pt, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.oxml.ns import qn
from docx.oxml import OxmlElement

MD = r"D:\博一上\课程\网络空间安全基础与前沿\大作业\连续认证攻防大作业-攻击复现报告-最终版.md"
OUT = r"D:\博一上\课程\网络空间安全基础与前沿\大作业\连续认证攻防大作业-攻击复现报告-最终版.docx"

BODY = '宋体'
HEAD = '黑体'
MONO = 'Consolas'

doc = Document()

# 默认样式
normal = doc.styles['Normal']
normal.font.name = BODY
normal.font.size = Pt(12)
normal._element.rPr.rFonts.set(qn('w:eastAsia'), BODY)


def set_font(run, name, east, size, color=None, bold=None):
    run.font.name = name
    r = run._element
    rPr = r.get_or_add_rPr()
    rFonts = rPr.get_or_add_rFonts()
    rFonts.set(qn('w:eastAsia'), east)
    run.font.size = Pt(size)
    if color:
        run.font.color.rgb = RGBColor(*color)
    if bold is not None:
        run.bold = bold


def add_heading(text, level):
    p = doc.add_paragraph()
    if level == 1:
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        set_font(p.add_run(text), HEAD, HEAD, 16, bold=True)
    elif level == 2:
        set_font(p.add_run(text), HEAD, HEAD, 14, color=(0x1F, 0x38, 0x64), bold=True)
    else:
        set_font(p.add_run(text), HEAD, HEAD, 12, color=(0x33, 0x33, 0x33), bold=True)
    p.paragraph_format.space_before = Pt(8)
    p.paragraph_format.space_after = Pt(4)
    return p


def add_runs_with_inline(p, text):
    # 处理 **bold** 与 `code`
    for tok in re.split(r'(\*\*.*?\*\*|`.*?`)', text):
        if not tok:
            continue
        if tok.startswith('**') and tok.endswith('**'):
            set_font(p.add_run(tok[2:-2]), BODY, BODY, 12, bold=True)
        elif tok.startswith('`') and tok.endswith('`'):
            set_font(p.add_run(tok[1:-1]), MONO, MONO, 10.5)
        else:
            set_font(p.add_run(tok), BODY, BODY, 12)


def add_body(text, indent=True):
    p = doc.add_paragraph()
    p.paragraph_format.line_spacing = 1.5
    if indent:
        p.paragraph_format.first_line_indent = Pt(24)  # 首行缩进两字符
    add_runs_with_inline(p, text)
    return p


def shade(cell, color):
    tcPr = cell._tc.get_or_add_tcPr()
    shd = OxmlElement('w:shd')
    shd.set(qn('w:val'), 'clear')
    shd.set(qn('w:fill'), color)
    tcPr.append(shd)


def add_table(rows):
    # rows: list of list[str]
    header = rows[0]
    t = doc.add_table(rows=0, cols=len(header))
    t.style = 'Table Grid'
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    # header
    h = t.add_row().cells
    for i, c in enumerate(header):
        h[i].text = ''
        p = h[i].paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        set_font(p.add_run(c), HEAD, HEAD, 11, bold=True)
        shade(h[i], 'D9E2F3')
    for r in rows[1:]:
        cells = t.add_row().cells
        for i, c in enumerate(r):
            cells[i].text = ''
            p = cells[i].paragraphs[0]
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            set_font(p.add_run(c), BODY, BODY, 11)
    doc.add_paragraph()


def cells_of(line):
    return [c.strip() for c in line.strip().strip('|').split('|')]


lines = open(MD, encoding='utf-8').read().splitlines()
i = 0
in_code = False
code_lines = []
while i < len(lines):
    ln = lines[i]
    if ln.startswith('```'):
        if in_code:
            p = doc.add_paragraph()
            p.paragraph_format.left_indent = Pt(12)
            set_font(p.add_run('\n'.join(code_lines)), MONO, MONO, 9)
            code_lines = []
            in_code = False
        else:
            in_code = True
        i += 1
        continue
    if in_code:
        code_lines.append(ln)
        i += 1
        continue
    if ln.startswith('|'):
        tbl = [ln]
        j = i + 1
        while j < len(lines) and lines[j].startswith('|'):
            tbl.append(lines[j]); j += 1
        rows = [cells_of(x) for x in tbl if not re.match(r'^\|[\s:\-|]+\|?$', x)]
        add_table(rows)
        i = j
        continue
    if ln.startswith('### '):
        add_heading(ln[4:], 3)
    elif ln.startswith('## '):
        add_heading(ln[3:], 2)
    elif ln.startswith('# '):
        add_heading(ln[2:], 1)
    elif ln.startswith('- '):
        p = doc.add_paragraph(ln[2:], style='List Bullet')
        p.paragraph_format.line_spacing = 1.5
        for r in p.runs:
            set_font(r, BODY, BODY, 12)
    elif ln.startswith('> '):
        p = doc.add_paragraph()
        p.paragraph_format.left_indent = Pt(18)
        p.paragraph_format.line_spacing = 1.5
        add_runs_with_inline(p, ln[2:])
    elif ln.strip() == '':
        pass
    else:
        add_body(ln)
    i += 1

doc.save(OUT)
print('saved:', OUT)
