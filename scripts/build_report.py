"""Generate a readable PDF from the maintained technical-report Markdown.

Requires reportlab (documentation-only dependency): pip install reportlab==4.4.4
"""
from pathlib import Path
import re
from xml.sax.saxutils import escape
from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, PageBreak, KeepTogether

ROOT = Path(__file__).resolve().parents[1]


def inline(text):
    text = escape(text).replace("≥", "&gt;=").replace("×", "x").replace("—", "-").replace("–", "-")
    text = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", text)
    return text


def page_decoration(canvas, doc):
    width, height = A4
    canvas.saveState()
    canvas.setStrokeColor(colors.HexColor("#D6E2E2"))
    canvas.line(19*mm, height-16*mm,width-19*mm,height-16*mm)
    canvas.setFont("Helvetica-Bold",8)
    canvas.setFillColor(colors.HexColor("#147D70"))
    canvas.drawString(19*mm,height-12*mm,"PALMTRACE  /  BIOMETRIC LAB")
    canvas.setFillColor(colors.HexColor("#6B7C82"))
    canvas.setFont("Helvetica",8)
    canvas.drawRightString(width-19*mm,height-12*mm,"DIGITAL IMAGE PROCESSING")
    canvas.line(19*mm,16*mm,width-19*mm,16*mm)
    canvas.drawString(19*mm,11*mm,"Educational prototype | Real-data evaluation pending")
    canvas.drawRightString(width-19*mm,11*mm,str(doc.page))
    canvas.restoreState()


def main():
    output = ROOT / "output" / "pdf" / "PalmTrace_Technical_Report.pdf"
    output.parent.mkdir(parents=True,exist_ok=True)
    styles = getSampleStyleSheet()
    styles.add(ParagraphStyle(name="ReportBody",fontName="Helvetica",fontSize=9.5,leading=14,
                              textColor=colors.HexColor("#263D45"),spaceAfter=9,splitLongWords=True))
    styles.add(ParagraphStyle(name="ReportH1",fontName="Helvetica-Bold",fontSize=38,leading=44,
                              textColor=colors.HexColor("#133B3B"),spaceBefore=24,spaceAfter=20))
    styles.add(ParagraphStyle(name="ReportH2",fontName="Helvetica-Bold",fontSize=19,leading=24,
                              textColor=colors.HexColor("#133B3B"),spaceAfter=16,keepWithNext=True))
    styles.add(ParagraphStyle(name="ReportH3",fontName="Helvetica-Bold",fontSize=11,leading=16,
                              textColor=colors.HexColor("#147D70"),spaceBefore=8,spaceAfter=7,keepWithNext=True))
    styles.add(ParagraphStyle(name="ReportBullet",parent=styles["ReportBody"],leftIndent=12,firstLineIndent=-8,spaceAfter=5))
    story = []
    text = (ROOT / "docs" / "TECHNICAL_REPORT.md").read_text(encoding="utf-8")
    for block in re.split(r"\n\s*\n",text):
        block = block.strip()
        if not block:
            continue
        if block == "<!-- pagebreak -->":
            story.append(PageBreak())
        elif block.startswith("# "):
            # Cover starts with adjacent H1/H2 lines.
            for line in block.splitlines():
                if line.startswith("## "):
                    story.append(Paragraph(inline(line[3:]),styles["ReportH2"]))
                elif line.startswith("# "):
                    story.append(Paragraph(inline(line[2:]),styles["ReportH1"]))
        elif block.startswith("## "):
            story.append(Paragraph(inline(block[3:]),styles["ReportH2"]))
        elif block.startswith("### "):
            story.append(Paragraph(inline(block[4:]),styles["ReportH3"]))
        elif block.startswith("- "):
            for line in block.splitlines():
                story.append(Paragraph("- "+inline(line[2:]),styles["ReportBullet"]))
        else:
            story.append(Paragraph(inline(block.replace("\n"," ")),styles["ReportBody"]))
    doc = SimpleDocTemplate(str(output),pagesize=A4,rightMargin=19*mm,leftMargin=19*mm,
                            topMargin=24*mm,bottomMargin=23*mm,
                            title="PalmTrace - Palm Biometric Authentication",author="PalmTrace project",
                            subject="Implementation report; participant evaluation pending")
    doc.build(story,onFirstPage=page_decoration,onLaterPages=page_decoration)
    print(output)


if __name__ == "__main__":
    main()
