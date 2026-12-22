"""OCR & document extraction engine.

Uses:
- pypdf for text-layer extraction from PDFs
- Tesseract (via pytesseract) when the Tesseract binary is installed on the host
- Image readability diagnostics (resolution, contrast, brightness, blur variance)
- Graceful fallback reporting when Tesseract binary is unavailable (never fabricates OCR text!)
"""
import hashlib
import shutil
from datetime import date
from pathlib import Path
from typing import Optional

from PIL import Image, ImageStat

from sevasetu.ocr.parser import classify_document, extract_structured_fields, parse_date_string


def tesseract_available() -> bool:
    try:
        import pytesseract
        cmd = getattr(pytesseract.pytesseract, "tesseract_cmd", "tesseract")
        if cmd and Path(cmd).exists():
            return True
        return shutil.which("tesseract") is not None
    except Exception:
        return False


def compute_sha256(file_path: Path) -> str:
    h = hashlib.sha256()
    with open(file_path, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def assess_image_readability(img: Image.Image) -> tuple[float, bool, list[str]]:
    """Compute heuristic readability score (0-100) based on dimensions, contrast, and brightness."""
    notes = []
    gray = img.convert("L")
    w, h = gray.size
    stat = ImageStat.Stat(gray)
    mean_b = stat.mean[0]
    std_c = stat.stddev[0]

    score = 100.0
    if w < 300 or h < 200:
        score -= 40
        notes.append("Image resolution is very low.")
    elif w < 600 or h < 400:
        score -= 15
        notes.append("Image resolution is modest; higher resolution improves OCR.")

    if std_c < 18:
        score -= 45
        notes.append("Image appears washed out, blank, or extremely low contrast.")
    elif std_c < 30:
        score -= 18
        notes.append("Low text contrast detected.")

    if mean_b < 45:
        score -= 35
        notes.append("Image is very dark.")
    elif mean_b > 248:
        score -= 30
        notes.append("Image is nearly blank white.")

    # Simple edge-energy sharpness estimate
    try:
        small = gray.resize((min(w, 320), min(h, 240)))
        px = list(small.getdata())
        sw, sh = small.size
        diffs = 0
        count = 0
        for y in range(sh - 1):
            row = y * sw
            for x in range(sw - 1):
                diffs += abs(px[row + x] - px[row + x + 1]) + abs(px[row + x] - px[row + sw + x])
                count += 2
        avg_edge = diffs / max(count, 1)
        if avg_edge < 3.0:
            score -= 30
            notes.append("Very few crisp text edges detected (possible blur or blank scan).")
    except Exception:
        pass

    score = max(0.0, min(100.0, round(score, 1)))
    is_readable = score >= 45.0
    return score, is_readable, notes


def extract_from_pdf(file_path: Path) -> dict:
    try:
        from pypdf import PdfReader
        reader = PdfReader(str(file_path))
        if len(reader.pages) == 0:
            return {
                "ok": False,
                "ocr_engine": "pypdf",
                "ocr_status": "corrupted",
                "extracted_text": "",
                "readability_score": 0.0,
                "is_readable": False,
                "notes": ["PDF contains no pages."],
            }
        chunks = []
        for page in reader.pages[:10]:
            try:
                t = page.extract_text() or ""
                if t.strip():
                    chunks.append(t)
            except Exception:
                continue
        text = "\n".join(chunks).strip()
        if text:
            score = min(98.0, 68.0 + min(30.0, len(text) / 15.0))
            return {
                "ok": True,
                "ocr_engine": "pypdf_text_layer",
                "ocr_status": "completed",
                "extracted_text": text,
                "readability_score": round(score, 1),
                "is_readable": len(text) >= 15,
                "notes": ["Extracted directly from embedded PDF text layer."],
            }
        return {
            "ok": True,
            "ocr_engine": "pypdf_scanned_no_tesseract",
            "ocr_status": "incomplete_extraction",
            "extracted_text": "",
            "readability_score": 30.0,
            "is_readable": False,
            "notes": ["PDF appears to be a scanned image without an embedded text layer. Install Tesseract OCR for scanned PDF extraction or enter fields manually."],
        }
    except Exception as exc:
        return {
            "ok": False,
            "ocr_engine": "pypdf",
            "ocr_status": "corrupted",
            "extracted_text": "",
            "readability_score": 0.0,
            "is_readable": False,
            "notes": [f"PDF could not be read: {exc}"],
        }


def extract_from_image(file_path: Path) -> dict:
    try:
        with Image.open(file_path) as img:
            img.verify()
        with Image.open(file_path) as img:
            score, is_readable, notes = assess_image_readability(img)
            # Check optional embedded metadata (synthetic demo PNGs carry standard PNG text info only if readable)
            info_text = ""
            if hasattr(img, "info") and isinstance(img.info, dict):
                info_text = img.info.get("sevasetu_demo_ocr_text", "")

            if tesseract_available():
                import pytesseract
                text = pytesseract.image_to_string(img) or ""
                text = text.strip()
                engine = "tesseract_ocr"
                status = "completed" if len(text) >= 15 else "incomplete_extraction"
                if not text:
                    notes.append("Tesseract OCR returned no readable text.")
                    is_readable = False
                return {
                    "ok": True,
                    "ocr_engine": engine,
                    "ocr_status": status,
                    "extracted_text": text,
                    "readability_score": score,
                    "is_readable": is_readable,
                    "notes": notes,
                }
            elif info_text and is_readable:
                notes.append("Tesseract binary not installed on host; extracted embedded synthetic demo text layer.")
                return {
                    "ok": True,
                    "ocr_engine": "synthetic_demo_layer (tesseract_not_installed)",
                    "ocr_status": "completed",
                    "extracted_text": info_text.strip(),
                    "readability_score": score,
                    "is_readable": is_readable,
                    "notes": notes,
                }
            else:
                notes.append("Tesseract OCR binary is not installed on this machine. Please upload text-searchable PDFs, install Tesseract OCR, or confirm extracted fields manually.")
                return {
                    "ok": True,
                    "ocr_engine": "readability_only (tesseract_not_installed)",
                    "ocr_status": "engine_unavailable" if is_readable else "unreadable",
                    "extracted_text": "",
                    "readability_score": score,
                    "is_readable": is_readable,
                    "notes": notes,
                }
    except Exception as exc:
        return {
            "ok": False,
            "ocr_engine": "pillow",
            "ocr_status": "corrupted",
            "extracted_text": "",
            "readability_score": 0.0,
            "is_readable": False,
            "notes": [f"Image file appears corrupted or invalid: {exc}"],
        }


def process_document(file_path: Path, declared_doc_type: str = "") -> dict:
    """Full document intelligence pipeline: extraction -> classification -> parsing -> expiry check."""
    ext = file_path.suffix.lower().lstrip(".")
    if ext == "pdf":
        raw = extract_from_pdf(file_path)
    elif ext in ("jpg", "jpeg", "png"):
        raw = extract_from_image(file_path)
    else:
        raw = {
            "ok": False,
            "ocr_engine": "none",
            "ocr_status": "unsupported_format",
            "extracted_text": "",
            "readability_score": 0.0,
            "is_readable": False,
            "notes": [f"Unsupported document extension: .{ext}"],
        }

    text = raw.get("extracted_text", "")
    extracted_fields = extract_structured_fields(text) if text else {}
    detected_class = classify_document(text, declared_doc_type)

    expiry_dt: Optional[date] = None
    is_expired = False
    if extracted_fields.get("expiry_date"):
        expiry_dt = parse_date_string(extracted_fields["expiry_date"])
        if expiry_dt and expiry_dt < date.today():
            is_expired = True

    return {
        "ok": raw["ok"],
        "ocr_engine": raw["ocr_engine"],
        "ocr_status": raw["ocr_status"],
        "extracted_text": text,
        "extracted_fields": extracted_fields,
        "detected_doc_class": detected_class,
        "readability_score": raw["readability_score"],
        "is_readable": raw["is_readable"],
        "notes": raw.get("notes", []),
        "expiry_date": expiry_dt,
        "is_expired": is_expired,
        "disclaimer": "OCR extraction assists review only and does NOT prove document authenticity.",
    }
