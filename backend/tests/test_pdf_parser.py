import pytest
import pymupdf
from app.pdf_parser import parse_pdf, PdfError, MAX_FILE_BYTES, normalize_text


def test_extracts_pages_text_and_geometry(make_pdf):
    data = make_pdf(
        [
            ["Alex Morgan", "EXPERIENCE", "- Built 12 REST APIs."],
            ["SKILLS", "Python, FastAPI"],
        ]
    )
    result = parse_pdf(data, "resume.PDF", "application/pdf")
    assert result.page_count == 2
    assert "Built 12 REST APIs." in result.full_text
    ids = [b.id for p in result.pages for b in p.blocks]
    assert len(ids) == len(set(ids))
    for page in result.pages:
        for block in page.blocks:
            assert 0 <= block.x0 < block.x1 <= block.page_width
            assert 0 <= block.y0 < block.y1 <= block.page_height
            assert block.page_number == page.page_number


def test_rotated_geometry_is_unrotated(make_pdf):
    result = parse_pdf(make_pdf([["Hello resume"]], rotation=90), "resume.pdf")
    assert result.pages[0].rotation == 90
    assert result.pages[0].width == 595
    assert result.pages[0].height == 842
    assert result.pages[0].blocks[0].page_width == 595


def test_normalizes_whitespace_without_destroying_lines():
    assert (
        normalize_text("  Built\t APIs\r\n  - Worked   well  ")
        == "Built APIs\n- Worked well"
    )


@pytest.mark.parametrize(
    "data,name,mime,code",
    [
        (b"not a pdf", "resume.pdf", "application/pdf", "NOT_A_PDF"),
        (b"%PDF-1.7 broken", "resume.txt", "text/plain", "NOT_A_PDF"),
        (b"%PDF-1.7 broken", "resume.pdf", "application/pdf", "CORRUPTED_PDF"),
        (b"", "resume.pdf", "application/pdf", "NOT_A_PDF"),
    ],
)
def test_malformed_inputs(data, name, mime, code):
    with pytest.raises(PdfError) as error:
        parse_pdf(data, name, mime)
    assert error.value.code == code


def test_bad_content_type(make_pdf):
    with pytest.raises(PdfError) as error:
        parse_pdf(make_pdf([["Hello"]]), "resume.pdf", "text/plain")
    assert error.value.code == "NOT_A_PDF"


def test_size_checked_before_parser():
    with pytest.raises(PdfError) as error:
        parse_pdf(b"%PDF-" + b"a" * MAX_FILE_BYTES, "resume.pdf")
    assert error.value.code == "FILE_TOO_LARGE"
    assert error.value.status == 413


def test_exact_size_limit_allowed(make_pdf):
    data = make_pdf([["Alex Morgan"]])
    result = parse_pdf(data + b" " * (MAX_FILE_BYTES - len(data)), "resume.pdf")
    assert result.page_count == 1


def test_password_protected(make_pdf):
    with pytest.raises(PdfError) as error:
        parse_pdf(make_pdf([["Private"]], encrypted=True), "resume.pdf")
    assert error.value.code == "PASSWORD_PROTECTED_PDF"


def test_no_text_message_explains_ocr(make_pdf):
    with pytest.raises(PdfError) as error:
        parse_pdf(make_pdf([[]]), "scan.pdf")
    assert error.value.code == "NO_EXTRACTABLE_TEXT"
    assert "OCR" in error.value.message


def test_image_only_pdf():
    with pymupdf.open() as doc:
        page = doc.new_page()
        # A one-pixel PPM image with no text layer.
        page.insert_image(
            pymupdf.Rect(20, 20, 200, 200), stream=b"P6\n1 1\n255\n\xff\xff\xff"
        )
        data = doc.tobytes()
    with pytest.raises(PdfError, match="OCR"):
        parse_pdf(data, "scan.pdf")


def test_zero_page_pdf():
    data = b"%PDF-1.4\n1 0 obj\n<< /Type /Catalog /Pages 2 0 R >>\nendobj\n2 0 obj\n<< /Type /Pages /Kids [] /Count 0 >>\nendobj\ntrailer\n<< /Root 1 0 R /Size 3 >>\n%%EOF"
    with pytest.raises(PdfError) as error:
        parse_pdf(data, "empty.pdf")
    assert error.value.code == "ZERO_PAGE_PDF"


def test_unexpected_parser_failure_is_sanitized_and_closed(monkeypatch):
    class FailingDoc:
        needs_pass = False
        page_count = 1
        is_repaired = False
        closed = False

        def __enter__(self):
            return self

        def __exit__(self, *args):
            self.closed = True

        def __iter__(self):
            raise RuntimeError("sensitive internal value")

    doc = FailingDoc()
    monkeypatch.setattr(pymupdf, "open", lambda **kwargs: doc)
    with pytest.raises(PdfError) as error:
        parse_pdf(b"%PDF-1.7", "resume.pdf")
    assert error.value.code == "PDF_PARSER_ERROR"
    assert "sensitive" not in error.value.message
    assert doc.closed


def test_link_annotations_and_blank_page_warning():
    with pymupdf.open() as pdf:
        page = pdf.new_page()
        page.insert_text((40, 40), "GitHub")
        page.insert_link(
            {
                "kind": pymupdf.LINK_URI,
                "from": pymupdf.Rect(40, 20, 120, 50),
                "uri": "https://github.com/alex",
            }
        )
        pdf.new_page()
        data = pdf.tobytes()
    result = parse_pdf(data, "resume.pdf")
    assert result.links[0].url == "https://github.com/alex"
    assert result.page_count == 2
    assert any("Page 2" in w for w in result.warnings)
