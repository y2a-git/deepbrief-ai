from io import BytesIO
from xml.sax.saxutils import escape
from docx import Document
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib.pagesizes import A4

def clean(text):
    return "".join(c for c in text if c in "\n\t" or (ord(c) >= 32 and not 0xD800 <= ord(c) <= 0xDFFF and ord(c) not in (0xFFFE, 0xFFFF)))

def export_docx(topic, report):
    doc = Document()
    doc.add_heading(clean(topic), 0)
    for line in clean(report).splitlines():
        if line.startswith("#"):
            doc.add_heading(line.lstrip("# ").strip(), level=2)
        elif line.strip():
            doc.add_paragraph(line)
    out = BytesIO()
    doc.save(out)
    return out.getvalue()

def export_pdf(topic, report):
    out = BytesIO()
    styles = getSampleStyleSheet()
    story = [Paragraph(escape(clean(topic)), styles["Title"])]
    for line in clean(report).splitlines():
        if line.strip():
            heading = line.startswith("#")
            story.append(Paragraph(escape(line.lstrip("# ").strip() if heading else line), styles["Heading2" if heading else "BodyText"]))
            story.append(Spacer(1, 5))
    SimpleDocTemplate(out, pagesize=A4).build(story)
    return out.getvalue()
