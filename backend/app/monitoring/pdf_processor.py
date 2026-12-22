from __future__ import annotations

import io
import shutil
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from pypdf import PdfReader

from app.config import get_settings
from app.core.security import sha256_bytes


@dataclass
class PDFExtractionResult:
    ok: bool
    sha256_hash: str
    file_size_bytes: int
    page_count: int
    method: str  # pypdf | ocr | pypdf_partial_ocr | failed
    ocr_used: bool
    text_uncertain: bool
    extracted_text: str
    pages: list[dict[str, Any]] = field(default_factory=list)
    error_message: str | None = None


def is_tesseract_available() -> bool:
    settings = get_settings()
    return shutil.which(settings.tesseract_cmd) is not None


def _ocr_image_bytes(image_bytes: bytes) -> tuple[str, bool]:
    """Run Tesseract OCR on embedded scanned image bytes when installed."""
    settings = get_settings()
    if not settings.enable_ocr or not is_tesseract_available():
        return "", False
    try:
        import pytesseract
        from PIL import Image

        pytesseract.pytesseract.tesseract_cmd = settings.tesseract_cmd
        with Image.open(io.BytesIO(image_bytes)) as img:
            text = pytesseract.image_to_string(img, lang=settings.ocr_languages)
            return text.strip(), True
    except Exception:
        return "", False


def extract_pdf_bytes(pdf_bytes: bytes, *, save_to: Path | None = None) -> PDFExtractionResult:
    """Extract page-level text from PDF with automatic OCR fallback for scanned pages."""
    digest = sha256_bytes(pdf_bytes)
    size = len(pdf_bytes)

    if save_to is not None:
        save_to.parent.mkdir(parents=True, exist_ok=True)
        save_to.write_bytes(pdf_bytes)

    try:
        reader = PdfReader(io.BytesIO(pdf_bytes))
    except Exception as exc:
        return PDFExtractionResult(
            ok=False,
            sha256_hash=digest,
            file_size_bytes=size,
            page_count=0,
            method="failed",
            ocr_used=False,
            text_uncertain=True,
            extracted_text="",
            error_message=f"Could not read PDF file: {exc}",
        )

    pages: list[dict[str, Any]] = []
    ocr_used = False
    low_text_pages = 0
    tesseract_ok = is_tesseract_available()

    for idx, page in enumerate(reader.pages, start=1):
        try:
            text = (page.extract_text() or "").strip()
        except Exception:
            text = ""

        page_method = "pypdf"
        page_uncertain = False

        # Likely scanned page if embedded text is minimal
        if len(text) < 40:
            low_text_pages += 1
            ocr_chunks: list[str] = []
            try:
                for img_file in getattr(page, "images", []):
                    chunk, ran = _ocr_image_bytes(img_file.data)
                    if ran:
                        ocr_used = True
                    if chunk:
                        ocr_chunks.append(chunk)
            except Exception:
                pass

            if ocr_chunks:
                text = "\n".join(ocr_chunks).strip()
                page_method = "ocr"
                page_uncertain = True  # Scanned OCR text always flagged as potentially uncertain
            elif len(text) < 10:
                page_uncertain = True
                page_method = "ocr_unavailable" if not tesseract_ok else "no_text_detected"

        pages.append(
            {
                "page_number": idx,
                "method": page_method,
                "uncertain": page_uncertain,
                "text": text[:12000],
            }
        )

    combined = "\n\n".join(
        f"[Page {p['page_number']}]\n{p['text']}" for p in pages if p["text"]
    ).strip()

    method = "pypdf"
    if ocr_used and low_text_pages == len(reader.pages):
        method = "ocr"
    elif ocr_used:
        method = "pypdf_partial_ocr"
    elif low_text_pages > 0 and len(combined) < 40:
        method = "failed"

    text_uncertain = ocr_used or (low_text_pages > 0 and len(combined) < 40)
    err = None
    if method == "failed":
        err = (
            "PDF appears to be scanned/image-only and OCR text could not be extracted."
            + ("" if tesseract_ok else " (Tesseract OCR binary is not installed on this server.)")
        )

    return PDFExtractionResult(
        ok=len(combined) > 0,
        sha256_hash=digest,
        file_size_bytes=size,
        page_count=len(reader.pages),
        method=method,
        ocr_used=ocr_used,
        text_uncertain=text_uncertain,
        extracted_text=combined[:60000],
        pages=pages,
        error_message=err,
    )
