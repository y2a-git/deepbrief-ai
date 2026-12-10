"""In-memory Word and PDF rendering for a DeepBrief report."""

import re
from io import BytesIO
from pathlib import Path
from xml.sax.saxutils import escape

import reportlab
from docx import Document
from docx.shared import Inches, Pt
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import Paragraph, SimpleDocTemplate

ESCAPED_MARKDOWN = re.compile(r"\\([\\\x60*_{}\[\]<>#!|~])")
MAX_EXPORT_CHARS = 80000


def clean(text):
    if not isinstance(text, str):
        return ""
    return "".join(
        char
        for char in text[:MAX_EXPORT_CHARS]
        if char in "\n\t\r"
        or ord(char) >= 32
        and not 0xD800 <= ord(char) <= 0xDFFF
        and ord(char) not in (0xFFFE, 0xFFFF)
    )


def report_lines(report):
    for raw in clean(report).splitlines():
        line = raw.strip()
        if not line:
            continue
        heading = line.startswith("#")
        text = line.lstrip("# ").strip() if heading else line
        text = ESCAPED_MARKDOWN.sub(r"\1", text)
        if text:
            yield heading, text


def export_docx(topic, report):
    doc = Document()
    section = doc.sections[0]
    section.top_margin = section.bottom_margin = Inches(0.7)
    normal = doc.styles["Normal"]
    normal.font.size = Pt(11)
    normal.paragraph_format.space_after = Pt(8)
    doc.add_heading(clean(topic).strip()[:2000] or "Research briefing", 0)
    for heading, text in report_lines(report):
        if heading:
            doc.add_heading(text, level=1)
        elif text.startswith("- "):
            doc.add_paragraph(text[2:], style="List Bullet")
        else:
            doc.add_paragraph(text)
    out = BytesIO()
    doc.save(out)
    return out.getvalue()


def export_pdf(topic, report):
    out = BytesIO()
    styles = getSampleStyleSheet()
    fonts = Path(reportlab.__file__).parent / "fonts"
    pdfmetrics.registerFont(TTFont("BriefingVera", str(fonts / "Vera.ttf")))
    pdfmetrics.registerFont(TTFont("BriefingVeraBold", str(fonts / "VeraBd.ttf")))
    styles["BodyText"].fontName = "BriefingVera"
    for style in ("Title", "Heading2"):
        styles[style].fontName = "BriefingVeraBold"
    styles["Title"].alignment = TA_LEFT
    styles["Title"].spaceAfter = 18
    styles["BodyText"].leading = 15
    styles["BodyText"].spaceAfter = 8
    title = clean(topic).strip()[:2000] or "Research briefing"
    story = [Paragraph(escape(title), styles["Title"])]
    for heading, text in report_lines(report):
        story.append(
            Paragraph(escape(text), styles["Heading2" if heading else "BodyText"])
        )

    def page_number(canvas, document):
        canvas.setFont("BriefingVera", 9)
        canvas.drawRightString(A4[0] - 48, 28, str(document.page))

    document = SimpleDocTemplate(
        out,
        title="DeepBrief research briefing",
        pagesize=A4,
        leftMargin=48,
        rightMargin=48,
        topMargin=45,
        bottomMargin=48,
    )
    document.build(story, onFirstPage=page_number, onLaterPages=page_number)
    return out.getvalue()
