import unittest
from io import BytesIO

from docx import Document

from exports import export_docx, export_pdf


class ExportTests(unittest.TestCase):
    def test_docx(self):
        doc = Document(BytesIO(export_docx("Research", "## Findings\nA & B [1]\nhttps://example.org")))
        self.assertIn("A & B [1]", [p.text for p in doc.paragraphs])

    def test_pdf(self):
        data = export_pdf("Research", "## Findings\nA & B < C [1]")
        self.assertTrue(data.startswith(b"%PDF-"))
        self.assertIn(b"%%EOF", data[-32:])
