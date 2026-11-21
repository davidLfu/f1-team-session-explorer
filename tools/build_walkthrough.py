"""Render docs/walkthrough.md. Optional documentation dependency: reportlab."""
from pathlib import Path
import re
from xml.sax.saxutils import escape
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, PageBreak, Preformatted

ROOT=Path(__file__).resolve().parents[1]
styles=getSampleStyleSheet()
styles.add(ParagraphStyle(name='CoverTitle',fontName='Helvetica-Bold',fontSize=25,leading=29,spaceAfter=14,textColor=colors.HexColor('#18392c')))
styles.add(ParagraphStyle(name='SectionTitle',fontName='Helvetica-Bold',fontSize=15,leading=19,spaceAfter=14,textColor=colors.HexColor('#18392c')))
styles.add(ParagraphStyle(name='Subhead',fontName='Helvetica-Bold',fontSize=11.5,leading=15,spaceBefore=9,spaceAfter=6,textColor=colors.HexColor('#18392c')))
styles.add(ParagraphStyle(name='Copy',fontName='Helvetica',fontSize=10,leading=14.1,spaceAfter=9))
styles.add(ParagraphStyle(name='CodeBlock',fontName='Courier',fontSize=8,leading=11,spaceBefore=4,spaceAfter=13,backColor=colors.HexColor('#eff3ef'),borderPadding=7))

def footer(canvas,doc):
    canvas.setStrokeColor(colors.HexColor('#cad6cd'))
    canvas.line(50,40,562,40)
    canvas.setFont('Helvetica',8)
    canvas.setFillColor(colors.HexColor('#59675d'))
    canvas.drawString(50,27,'DAVID FU  |  PROJECT WALKTHROUGH')
    canvas.drawRightString(562,27,str(doc.page))

def render(root):
    text=(root/'docs/walkthrough.md').read_text(encoding='utf-8')
    flow=[]
    for i,section in enumerate(text.split('\n---\n')):
        if i: flow.append(PageBreak())
        blocks=re.split(r'(```[^\n]*\n.*?\n```)',section,flags=re.S)
        for block in blocks:
            if block.startswith('```'):
                code='\n'.join(block.splitlines()[1:-1])
                flow.append(Preformatted(code,styles['CodeBlock']))
                continue
            for para in re.split(r'\n\s*\n',block.strip()):
                if not para.strip(): continue
                for chunk in re.split(r'(?m)(?=^#{1,3} )',para):
                    chunk=chunk.strip()
                    if not chunk: continue
                    if chunk.startswith('### '): kind='Subhead'; chunk=chunk[4:]
                    elif chunk.startswith('## '): kind='SectionTitle'; chunk=chunk[3:]
                    elif chunk.startswith('# '): kind='CoverTitle'; chunk=chunk[2:]
                    else: kind='Copy'
                    flow.append(Paragraph(escape(chunk).replace('\n',' '),styles[kind]))
    target=root/'docs/walkthrough.pdf'
    SimpleDocTemplate(str(target),pagesize=(612,792),leftMargin=50,rightMargin=50,topMargin=43,bottomMargin=55,title=text.splitlines()[0][2:]+' - Walkthrough',author='David Fu').build(flow,onFirstPage=footer,onLaterPages=footer)
    print(target)

if __name__=='__main__': render(ROOT)
