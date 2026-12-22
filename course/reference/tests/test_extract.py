import io

import docx
import pytest
from fpdf import FPDF

from optistore.inventory.extract import TextStatus, extract_text
from optistore.storage.local import LocalProvider


def make_pdf(text: str | None) -> bytes:
    pdf = FPDF()
    pdf.add_page()
    if text:
        pdf.set_font("Helvetica", size=12)
        pdf.cell(text=text)
    return bytes(pdf.output())


def make_docx(paragraph: str, cells: list[str]) -> bytes:
    document = docx.Document()
    document.add_paragraph(paragraph)
    table = document.add_table(rows=1, cols=len(cells))
    for cell, text in zip(table.rows[0].cells, cells, strict=True):
        cell.text = text
    buffer = io.BytesIO()
    document.save(buffer)
    return buffer.getvalue()


@pytest.fixture
def extract(tmp_path):
    def run(name: str, content: bytes):
        (tmp_path / name).write_bytes(content)
        provider = LocalProvider(tmp_path)
        return extract_text(provider, provider.get_info(name))

    return run


@pytest.mark.parametrize("encoding", ["utf-8", "utf-8-sig", "cp1252"])
def test_plain_text_in_three_encodings(extract, encoding):
    result = extract("note.txt", "Été à Troyes".encode(encoding))

    assert (result.status, result.text) == (TextStatus.OK, "Été à Troyes")


def test_pdf(extract):
    result = extract("contract.PDF", make_pdf("The budget is 50 000 euros"))

    assert result.status == TextStatus.OK
    assert "budget" in result.text


def test_pdf_without_text_is_empty(extract):
    assert extract("scan.pdf", make_pdf(None)).status == TextStatus.EMPTY


def test_docx_with_a_table(extract):
    result = extract("notes.docx", make_docx("Meeting notes", ["Budget", "65 000"]))

    assert "Meeting notes" in result.text
    assert "Budget | 65 000" in result.text


@pytest.mark.parametrize("name", ["broken.pdf", "broken.docx"])
def test_a_broken_file_is_reported_not_raised(extract, name):
    result = extract(name, b"this is not a real document")

    assert result.status == TextStatus.FAILED
    assert result.error


def test_unknown_types_are_skipped(extract):
    assert extract("photo.jpg", b"\xff\xd8").status == TextStatus.UNSUPPORTED
