"""Data-blind PII scrubber, bounded image/PDF sanitizer, and fail-closed checks."""
from __future__ import annotations

import io
import re
from typing import Tuple

from fastapi import HTTPException, status
from PIL import Image, ImageOps
from pypdf import PdfReader


MAX_UPLOAD_BYTES = 5 * 1024 * 1024  # 5 MiB RAM ceiling
MAX_IMAGE_PIXELS = 25_000_000
MAX_PDF_PAGES = 10

Image.MAX_IMAGE_PIXELS = MAX_IMAGE_PIXELS

_DEVANAGARI_DIGITS = str.maketrans("०१२३४५६७८९", "0123456789")

_AADHAAR_RE = re.compile(r"\b[2-9]\d{3}[\s\-]?\d{4}[\s\-]?\d{4}\b")
_VID_RE = re.compile(r"\b\d{4}[\s\-]?\d{4}[\s\-]?\d{4}[\s\-]?\d{4}\b")
_PAN_RE = re.compile(r"\b[A-Z]{5}\d{4}[A-Z]\b", re.IGNORECASE)
_IN_PHONE_RE = re.compile(r"(?<!\d)(?:\+?91[\s\-]?|0)?[6-9]\d{9}(?!\d)")
_IFSC_RE = re.compile(r"\b[A-Z]{4}0[A-Z0-9]{6}\b", re.IGNORECASE)
_BANK_ACC_RE = re.compile(
    r"(?i)(?:account|a/c|acct|bank)[\s:#\-]*\d{9,18}\b"
)
_EMAIL_RE = re.compile(r"\b[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}\b")
_UPI_RE = re.compile(
    r"\b[a-zA-Z0-9.\-_]{2,}@(?:okaxis|okicici|okhdfcbank|oksbi|ybl|ibl|axl|paytm|upi)\b",
    re.IGNORECASE,
)


def normalize_digits(text: str) -> str:
    return text.translate(_DEVANAGARI_DIGITS)


def scrub_text_pii(text: str) -> Tuple[str, dict[str, int]]:
    """Mask Indian personal identifiers across Latin and Devanagari numerals.

    Returns (scrubbed_text, redaction_counts_by_type). Zero raw values are returned or logged.
    """
    if not text:
        return "", {}
    normalized = normalize_digits(text)
    counts: dict[str, int] = {}

    patterns = [
        ("VID", _VID_RE, "[REDACTED_VID]"),
        ("AADHAAR", _AADHAAR_RE, "[REDACTED_AADHAAR]"),
        ("PAN", _PAN_RE, "[REDACTED_PAN]"),
        ("BANK_ACCOUNT", _BANK_ACC_RE, "[REDACTED_BANK_ACCOUNT]"),
        ("IFSC", _IFSC_RE, "[REDACTED_IFSC]"),
        ("PHONE", _IN_PHONE_RE, "[REDACTED_PHONE]"),
        ("UPI", _UPI_RE, "[REDACTED_UPI]"),
        ("EMAIL", _EMAIL_RE, "[REDACTED_EMAIL]"),
    ]

    result = normalized
    for label, pattern, replacement in patterns:
        matches = len(pattern.findall(result))
        if matches:
            counts[label] = counts.get(label, 0) + matches
            result = pattern.sub(replacement, result)
    return result, counts


def sanitize_image_in_ram(raw_bytes: bytes, declared_content_type: str) -> tuple[bytes, str]:
    """Verify magic bytes, check dimensions <= 25MP, strip EXIF in RAM, and re-encode."""
    if len(raw_bytes) > MAX_UPLOAD_BYTES:
        raise HTTPException(
            status_code=status.HTTP_413_CONTENT_TOO_LARGE,
            detail={
                "error_code": "UPLOAD_TOO_LARGE",
                "message": "Uploaded image exceeds 5 MiB limit.",
            },
        )
    is_png = raw_bytes.startswith(b"\x89PNG\r\n\x1a\n")
    is_jpeg = raw_bytes.startswith(b"\xff\xd8\xff")
    is_webp = raw_bytes[:4] == b"RIFF" and raw_bytes[8:12] == b"WEBP"
    if not (is_png or is_jpeg or is_webp):
        raise HTTPException(
            status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            detail={
                "error_code": "UNSUPPORTED_MEDIA_TYPE",
                "message": "File magic bytes do not match PNG, JPEG, or WEBP.",
            },
        )
    try:
        with Image.open(io.BytesIO(raw_bytes)) as img:
            width, height = img.size
            if width * height > MAX_IMAGE_PIXELS:
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                    detail={
                        "error_code": "IMAGE_PIXEL_LIMIT_EXCEEDED",
                        "message": "Image resolution exceeds 25 megapixels.",
                    },
                )
            transposed = ImageOps.exif_transpose(img)
            mode = "RGBA" if is_png and transposed.mode in ("RGBA", "LA", "P") else "RGB"
            clean_img = transposed.convert(mode)
            out_buf = io.BytesIO()
            fmt = "PNG" if is_png else ("WEBP" if is_webp else "JPEG")
            clean_img.save(out_buf, format=fmt)
            mime = "image/png" if fmt == "PNG" else ("image/webp" if fmt == "WEBP" else "image/jpeg")
            return out_buf.getvalue(), mime
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail={
                "error_code": "MALICIOUS_OR_CORRUPT_IMAGE",
                "message": f"Image decoding failed safely: {type(exc).__name__}",
            },
        ) from exc


def extract_safe_pdf_text_in_ram(raw_bytes: bytes) -> str:
    """Validate PDF header, page count <= 10, absence of JS/embedded payloads, and extract text."""
    if len(raw_bytes) > MAX_UPLOAD_BYTES:
        raise HTTPException(
            status_code=status.HTTP_413_CONTENT_TOO_LARGE,
            detail={
                "error_code": "UPLOAD_TOO_LARGE",
                "message": "Uploaded PDF exceeds 5 MiB limit.",
            },
        )
    if not raw_bytes.lstrip().startswith(b"%PDF-"):
        raise HTTPException(
            status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            detail={
                "error_code": "UNSUPPORTED_MEDIA_TYPE",
                "message": "Uploaded file is not a valid PDF document.",
            },
        )
    dangerous_markers = (b"/JavaScript", b"/JS ", b"/JS(", b"/Launch", b"/EmbeddedFile")
    for marker in dangerous_markers:
        if marker in raw_bytes:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail={
                    "error_code": "MALICIOUS_PDF_CONTENT_REJECTED",
                    "message": "PDF contains active script, launch, or embedded-file objects.",
                },
            )
    try:
        reader = PdfReader(io.BytesIO(raw_bytes), strict=False)
        if reader.is_encrypted:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail={
                    "error_code": "ENCRYPTED_PDF_UNSUPPORTED",
                    "message": "Encrypted PDFs cannot be scanned in privacy-guarded RAM mode.",
                },
            )
        if len(reader.pages) > MAX_PDF_PAGES:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail={
                    "error_code": "PDF_PAGE_LIMIT_EXCEEDED",
                    "message": f"PDF exceeds maximum allowed {MAX_PDF_PAGES} pages.",
                },
            )
        chunks = [page.extract_text() or "" for page in reader.pages]
        return "\n".join(chunks).strip()
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail={
                "error_code": "CORRUPT_PDF_REJECTED",
                "message": f"PDF parsing failed safely: {type(exc).__name__}",
            },
        ) from exc
