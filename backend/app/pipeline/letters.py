"""Generate a downloadable letter from text the student reviewed."""

from functools import lru_cache
from hashlib import sha256
from io import BytesIO
from pathlib import Path
from xml.sax.saxutils import escape

from docx import Document
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer


class UnsupportedLetterText(ValueError):
    pass


@lru_cache(maxsize=8)
def letter_font(configured_path: str) -> str:
    import reportlab

    font = Path(configured_path) if configured_path else Path(reportlab.__file__).with_name("fonts") / "Vera.ttf"
    name = "SupportLetter" + sha256(str(font).encode()).hexdigest()[:12]
    pdfmetrics.registerFont(TTFont(name, str(font)))
    return name


def make_pdf(recipient: str, subject: str, body: str, font_path: str) -> bytes:
    name = letter_font(font_path)
    font = pdfmetrics.getFont(name)
    lines = [f"To: {recipient}", f"Subject: {subject}", "", *body.splitlines()]
    if any(ord(char) not in font.face.charWidths for line in lines for char in line if not char.isspace()):
        raise UnsupportedLetterText("This PDF font cannot display all characters. Download the Word letter instead.")
    style = ParagraphStyle("Letter", fontName=name, fontSize=11, leading=16, splitLongWords=True)
    buffer = BytesIO()
    blocks = [
        Paragraph(escape(line).replace("\t", "    "), style) if line.strip() else Spacer(1, 10)
        for line in lines
    ]
    SimpleDocTemplate(buffer, pagesize=A4, title="Student support letter").build(blocks)
    return buffer.getvalue()


def make_docx(recipient: str, subject: str, body: str) -> bytes:
    document = Document()
    document.add_paragraph(f"To: {recipient}")
    document.add_paragraph(f"Subject: {subject}")
    document.add_paragraph()
    for line in body.splitlines():
        document.add_paragraph(line)
    buffer = BytesIO()
    document.save(buffer)
    return buffer.getvalue()
