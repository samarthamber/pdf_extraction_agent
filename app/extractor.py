"""
Text extraction from PDF and image documents.

Uses PyMuPDF (fitz) for PDF extraction.
Images are handled with a graceful warning when extraction is not possible.
"""

import io
from typing import Tuple, List

try:
    import fitz  # PyMuPDF
    _PYMUPDF_AVAILABLE = True
except ImportError:
    _PYMUPDF_AVAILABLE = False


SUPPORTED_EXTENSIONS = {"pdf", "png", "jpg", "jpeg"}


def get_extension(filename: str) -> str:
    """Return the lowercased extension without the leading dot."""
    if "." not in filename:
        return ""
    return filename.rsplit(".", 1)[-1].lower()


def extract_text(file_bytes: bytes, filename: str) -> Tuple[str, int, List[str]]:
    """
    Extract raw text from a PDF or image file.

    Returns:
        (text, page_count, warnings)
    """
    ext = get_extension(filename)
    warnings: List[str] = []

    if ext not in SUPPORTED_EXTENSIONS:
        return "", 0, ["unsupported_file_type"]

    if ext == "pdf":
        return _extract_from_pdf(file_bytes, warnings)
    else:
        return _extract_from_image(file_bytes, ext, warnings)


def _extract_from_pdf(file_bytes: bytes, warnings: List[str]) -> Tuple[str, int, List[str]]:
    """Extract text from a PDF using PyMuPDF."""
    if not _PYMUPDF_AVAILABLE:
        warnings.append("pymupdf_not_installed")
        return "", 0, warnings

    try:
        doc = fitz.open(stream=file_bytes, filetype="pdf")
        page_count = doc.page_count
        texts = []
        for page in doc:
            texts.append(page.get_text())
        doc.close()

        full_text = "\n".join(texts).strip()

        if not full_text:
            warnings.append("low_text_coverage")

        return full_text, page_count, warnings

    except Exception as exc:
        warnings.append(f"pdf_extraction_error")
        return "", 0, warnings


def _extract_from_image(
    file_bytes: bytes, ext: str, warnings: List[str]
) -> Tuple[str, int, List[str]]:
    """
    Attempt text extraction from an image via PyMuPDF.
    PyMuPDF can open images and treat them as single-page documents.
    If that fails, return a clear warning.
    """
    if not _PYMUPDF_AVAILABLE:
        warnings.append("pymupdf_not_installed")
        warnings.append("low_text_coverage")
        return "", 1, warnings

    try:
        doc = fitz.open(stream=file_bytes, filetype=ext)
        texts = []
        for page in doc:
            texts.append(page.get_text())
        doc.close()

        full_text = "\n".join(texts).strip()

        if not full_text:
            warnings.append("low_text_coverage")

        return full_text, 1, warnings

    except Exception:
        warnings.append("low_text_coverage")
        return "", 1, warnings
