"""Extract original-PDF text and evidence coordinates; no OCR or persistence."""

import re
import unicodedata
from threading import Lock
import pymupdf
from .errors import ApplicationError
from .models import ResumeDocument, ResumePage, ResumeTextBlock, ResumeLink

MAX_FILE_BYTES = 10 * 1024 * 1024
MAX_PAGES = 30
MAX_EXTRACTED_CHARS = 200_000
MAX_TEXT_BLOCKS = 5000
MAX_LINKS = 500
MAX_TEXT_LINES = 10000


class PdfError(ApplicationError):
    pass


# PyMuPDF does not support concurrent use from multiple threads in one process.
_PARSER_LOCK = Lock()


def normalize_text(text: str) -> str:
    text = (
        unicodedata.normalize("NFKC", text)
        .replace("\x00", "")
        .replace("\r\n", "\n")
        .replace("\r", "\n")
    )
    return "\n".join(
        re.sub(r"[^\S\n]+", " ", line).strip() for line in text.splitlines()
    ).strip()


def _parse_pdf(
    data: bytes, filename: str, content_type: str | None = None
) -> ResumeDocument:
    if len(data) > MAX_FILE_BYTES:
        raise PdfError("FILE_TOO_LARGE", "The PDF must be 10 MB or smaller.", 413)
    if not filename.lower().endswith(".pdf") or not data.lstrip().startswith(b"%PDF-"):
        raise PdfError(
            "NOT_A_PDF",
            "Select a valid PDF file. Renaming another file to .pdf is not enough.",
            415,
        )
    if content_type not in (None, "", "application/pdf", "application/octet-stream"):
        raise PdfError("NOT_A_PDF", "Only PDF uploads are supported.", 415)
    try:
        with pymupdf.open(stream=data, filetype="pdf") as pdf:
            if pdf.needs_pass:
                raise PdfError(
                    "PASSWORD_PROTECTED_PDF",
                    "This PDF is password-protected. Upload an unlocked copy.",
                )
            if pdf.page_count == 0:
                raise PdfError("ZERO_PAGE_PDF", "The PDF contains no pages.")
            if pdf.page_count > MAX_PAGES:
                raise PdfError(
                    "PDF_COMPLEXITY_LIMIT",
                    "Use a resume PDF with 30 pages or fewer.",
                    413,
                )
            pages, links, warnings = [], [], []
            characters = block_count = line_count = 0
            if pdf.is_repaired:
                warnings.append(
                    "The PDF structure needed repair. Check the extracted text against your original PDF."
                )
            for index, page in enumerate(pdf):
                # Text bboxes are unrotated. Derotate page.rect for matching dimensions.
                rect = page.rect * page.derotation_matrix
                width, height = float(rect.width), float(rect.height)
                if (
                    min(width, height) < 36
                    or max(width, height) > 14400
                    or max(width, height) / min(width, height) > 12
                ):
                    raise PdfError(
                        "PDF_GEOMETRY_LIMIT",
                        "This PDF has unsupported page dimensions. Export a standard resume page size.",
                        413,
                    )
                blocks = []
                for raw in page.get_text("blocks", sort=True):
                    if raw[6] != 0:
                        continue
                    text = normalize_text(raw[4])
                    if not text:
                        continue
                    characters += len(text)
                    block_count += 1
                    line_count += len(text.splitlines())
                    if (
                        characters > MAX_EXTRACTED_CHARS
                        or block_count > MAX_TEXT_BLOCKS
                    ):
                        raise PdfError(
                            "PDF_COMPLEXITY_LIMIT",
                            "This PDF exceeds the resume text complexity limit. Export a simpler PDF.",
                            413,
                        )
                    blocks.append(
                        ResumeTextBlock(
                            id=f"p{index + 1}-b{int(raw[5])}",
                            text=text,
                            page_number=index + 1,
                            x0=raw[0],
                            y0=raw[1],
                            x1=raw[2],
                            y1=raw[3],
                            page_width=width,
                            page_height=height,
                        )
                    )
                page_text = "\n\n".join(block.text for block in blocks)
                if not page_text:
                    warnings.append(
                        f"Page {index + 1} has no extractable text; no OCR was performed on this page."
                    )
                pages.append(
                    ResumePage(
                        page_number=index + 1,
                        width=width,
                        height=height,
                        rotation=page.rotation,
                        text=page_text,
                        blocks=blocks,
                    )
                )
                for link in page.get_links():
                    url = link.get("uri", "")
                    if url.lower().startswith(("https://", "http://")):
                        if len(links) >= MAX_LINKS:
                            raise PdfError(
                                "PDF_COMPLEXITY_LIMIT",
                                "This PDF contains too many links for a resume. Export a simpler PDF.",
                                413,
                            )
                        links.append(
                            ResumeLink(
                                url=url, page_number=index + 1, source="pdf_link"
                            )
                        )
            full_text = "\n\n".join(p.text for p in pages if p.text)
            if not full_text:
                raise PdfError(
                    "NO_EXTRACTABLE_TEXT",
                    "This PDF contains no extractable text. It may be scanned or image-only. OCR is not supported yet and can be added later; upload a text-based PDF.",
                )
            return ResumeDocument(
                page_count=len(pages),
                full_text=full_text,
                pages=pages,
                links=links,
                warnings=warnings,
            )
    except PdfError:
        raise
    except (pymupdf.FileDataError, pymupdf.EmptyFileError, ValueError) as exc:
        raise PdfError(
            "CORRUPTED_PDF",
            "This PDF could not be read. Export a fresh PDF and try again.",
        ) from exc
    except Exception as exc:
        # Never return parser internals or resume values in error messages.
        raise PdfError(
            "PDF_PARSER_ERROR",
            "The PDF parser encountered an unexpected error. Try a fresh PDF export.",
            500,
        ) from exc


def parse_pdf(
    data: bytes, filename: str, content_type: str | None = None
) -> ResumeDocument:
    with _PARSER_LOCK:
        # Native parser diagnostics may contain attacker-controlled PDF values.
        pymupdf.TOOLS.mupdf_display_errors(False)
        pymupdf.TOOLS.mupdf_display_warnings(False)
        pymupdf.TOOLS.reset_mupdf_warnings()
        try:
            return _parse_pdf(data, filename, content_type)
        finally:
            pymupdf.TOOLS.reset_mupdf_warnings()
