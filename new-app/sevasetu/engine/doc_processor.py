"""AI Document Intelligence: upload validation, quality detection, PDF/OCR extraction,
and semantic field identification.

Uses free & open-source tools: pypdf, Pillow, and Tesseract OCR (via pytesseract)
when the Tesseract binary is installed. Fails gracefully with clear feedback when
a file is unreadable, blank, blurry, or Tesseract is unavailable.
"""
import hashlib
import os
import re
import shutil
from dataclasses import dataclass, field
from pathlib import Path

from PIL import Image, ImageFilter, ImageStat
from pypdf import PdfReader

from sevasetu.engine.semantic_mapper import SemanticFieldMapper

try:
    import pytesseract
except ImportError:
    pytesseract = None


ALLOWED_MIME_EXTENSIONS = {
    "pdf": "application/pdf",
    "jpg": "image/jpeg",
    "jpeg": "image/jpeg",
    "png": "image/png",
}


@dataclass
class ExtractedField:
    original_label: str
    value: str
    canonical_key: str | None
    confidence: float
    mapping_status: str  # mapped | ambiguous | unmapped
    alias_version: int
    needs_manual_review: bool


@dataclass
class ProcessedDocument:
    quality_status: str  # good | warning | poor | corrupt
    quality_score: float
    quality_issues: list[str] = field(default_factory=list)
    page_count: int = 1
    ocr_engine: str = "none"
    ocr_confidence: float = 0.0
    raw_text: str = ""
    extracted_fields: list[ExtractedField] = field(default_factory=list)


def sha256_file(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(8192), b""):
            h.update(chunk)
    return h.hexdigest()


def is_tesseract_available(configured_cmd: str = "") -> bool:
    if pytesseract is None:
        return False
    if configured_cmd and os.path.isfile(configured_cmd):
        pytesseract.pytesseract.tesseract_cmd = configured_cmd
        return True
    if shutil.which("tesseract"):
        return True
    win_default = r"C:\Program Files\Tesseract-OCR\tesseract.exe"
    if os.path.isfile(win_default):
        pytesseract.pytesseract.tesseract_cmd = win_default
        return True
    return False


def _assess_image_quality(img: Image.Image) -> tuple[str, float, list[str]]:
    issues = []
    score = 100.0
    w, h = img.size
    if w < 350 or h < 200:
        issues.append(f"Low resolution ({w}x{h}px). Upload a higher-resolution scan or photo.")
        score -= 30

    gray = img.convert("L")
    stat = ImageStat.Stat(gray)
    mean_b = stat.mean[0]
    std_b = stat.stddev[0]

    # Blank / near-uniform detection
    if std_b < 8.0:
        issues.append("The uploaded document appears blank or nearly uniform.")
        return "poor", 10.0, issues

    if mean_b < 45:
        issues.append("Image is very dark. Retake in better lighting.")
        score -= 25
    elif mean_b > 248 and std_b < 20:
        issues.append("Image is washed out / overexposed and may be unreadable.")
        score -= 35

    # Blur detection via FIND_EDGES variance proxy
    edges = gray.filter(ImageFilter.FIND_EDGES)
    edge_stat = ImageStat.Stat(edges)
    edge_var = edge_stat.var[0]
    if edge_var < 120:
        issues.append("Your uploaded document is blurry or difficult to read. Please upload a clearer version.")
        score -= 40
    elif edge_var < 260:
        issues.append("Slight blur detected — OCR results should be reviewed carefully.")
        score -= 15

    score = max(0.0, min(100.0, score))
    if score >= 80:
        status = "good"
    elif score >= 50:
        status = "warning"
    else:
        status = "poor"
    return status, round(score, 1), issues


def _parse_key_values_from_text(
    text: str,
    base_confidence: float,
    service_id: int | None = None,
    doc_type: str | None = None,
) -> list[ExtractedField]:
    """Extract 'Label: Value' pairs from OCR/PDF text and map via SemanticFieldMapper."""
    mapper = SemanticFieldMapper(service_id=service_id, doc_type=doc_type)
    extracted: list[ExtractedField] = []
    seen = set()

    # Match lines containing Label: Value or Label - Value
    for raw_line in text.splitlines():
        line = raw_line.strip()
        if not line or len(line) < 4:
            continue
        m = re.match(r"^([A-Za-z][A-Za-z0-9\s'’./()-]{1,42}?)\s*[:\-]\s*(.+)$", line)
        if not m:
            continue
        label = m.group(1).strip()
        value = m.group(2).strip()
        if not value or len(label) < 2:
            continue

        # Normalize key uniqueness
        norm_pair = (label.lower(), value.lower())
        if norm_pair in seen:
            continue
        seen.add(norm_pair)

        mapping = mapper.resolve(label)
        if mapping.status == "unmapped":
            # Only keep unmapped if label looks like a real field label (<= 4 words)
            if len(label.split()) > 4:
                continue

        conf = round(base_confidence * (0.98 if mapping.status == "mapped" else 0.72), 1)
        needs_review = (mapping.status == "ambiguous") or (conf < 75.0)
        extracted.append(ExtractedField(
            original_label=label,
            value=value,
            canonical_key=mapping.canonical_key,
            confidence=conf,
            mapping_status=mapping.status,
            alias_version=mapping.alias_version,
            needs_manual_review=needs_review,
        ))
    return extracted


def process_document(
    file_path: str,
    ext: str,
    service_id: int | None = None,
    doc_type: str | None = None,
    tesseract_cmd: str = "",
) -> ProcessedDocument:
    """Analyze quality, extract text (PDF or OCR), and identify semantic fields."""
    ext = ext.lower().lstrip(".")
    path = Path(file_path)

    if not path.exists() or path.stat().st_size == 0:
        return ProcessedDocument(
            quality_status="corrupt",
            quality_score=0.0,
            quality_issues=["The uploaded file is empty or missing."],
            ocr_engine="none",
        )

    if ext == "pdf":
        try:
            reader = PdfReader(str(path))
            pages = len(reader.pages)
            if pages == 0:
                return ProcessedDocument(
                    quality_status="corrupt",
                    quality_score=0.0,
                    quality_issues=["PDF contains zero pages."],
                    page_count=0,
                )
            texts = []
            for p in reader.pages:
                t = p.extract_text() or ""
                if t.strip():
                    texts.append(t)
            raw_text = "\n".join(texts).strip()
            if not raw_text:
                return ProcessedDocument(
                    quality_status="warning",
                    quality_score=55.0,
                    quality_issues=[
                        "No embedded text layer found in PDF (it may be a scanned image). "
                        "Please upload a text-searchable PDF or a clear JPG/PNG scan."
                    ],
                    page_count=pages,
                    ocr_engine="pypdf",
                    ocr_confidence=0.0,
                )
            fields = _parse_key_values_from_text(raw_text, 94.0, service_id, doc_type)
            q_status = "good" if len(raw_text) >= 30 else "warning"
            q_issues = [] if q_status == "good" else ["Very little text extracted — document may be incomplete."]
            return ProcessedDocument(
                quality_status=q_status,
                quality_score=95.0 if q_status == "good" else 65.0,
                quality_issues=q_issues,
                page_count=pages,
                ocr_engine="pypdf",
                ocr_confidence=94.0 if fields else 75.0,
                raw_text=raw_text,
                extracted_fields=fields,
            )
        except Exception as exc:
            return ProcessedDocument(
                quality_status="corrupt",
                quality_score=0.0,
                quality_issues=[f"PDF file appears corrupted or unreadable ({type(exc).__name__})."],
                ocr_engine="pypdf",
            )

    # Image processing (JPG / JPEG / PNG)
    try:
        with Image.open(str(path)) as img:
            img.load()
            q_status, q_score, q_issues = _assess_image_quality(img)
            raw_text = ""
            ocr_engine = "pillow-quality-only"
            ocr_conf = 0.0

            if is_tesseract_available(tesseract_cmd):
                ocr_engine = "tesseract"
                # Light preprocessing: grayscale + mild sharpen
                proc = img.convert("L").filter(ImageFilter.SHARPEN)
                data = pytesseract.image_to_data(proc, output_type=pytesseract.Output.DICT)
                words = []
                confs = []
                for txt, c in zip(data.get("text", []), data.get("conf", [])):
                    if txt and txt.strip():
                        words.append(txt.strip())
                    try:
                        ci = float(c)
                        if ci >= 0:
                            confs.append(ci)
                    except (TypeError, ValueError):
                        pass
                raw_text = pytesseract.image_to_string(proc).strip()
                ocr_conf = round(sum(confs) / len(confs), 1) if confs else (q_score * 0.6)
                if ocr_conf < 60:
                    q_issues.append("Low OCR confidence. Please verify extracted fields manually or upload a clearer image.")
                    if q_status == "good":
                        q_status = "warning"
            else:
                q_issues.append(
                    "Image quality check completed. Tesseract OCR binary is not installed on this host, "
                    "so automatic image text extraction is unavailable. Upload a text-searchable PDF or install Tesseract OCR."
                )

            fields = _parse_key_values_from_text(raw_text, ocr_conf or 70.0, service_id, doc_type) if raw_text else []
            return ProcessedDocument(
                quality_status=q_status,
                quality_score=q_score,
                quality_issues=q_issues,
                page_count=1,
                ocr_engine=ocr_engine,
                ocr_confidence=round(ocr_conf, 1),
                raw_text=raw_text,
                extracted_fields=fields,
            )
    except Exception as exc:
        return ProcessedDocument(
            quality_status="corrupt",
            quality_score=0.0,
            quality_issues=[f"Image file appears corrupted or invalid ({type(exc).__name__})."],
            ocr_engine="pillow",
        )
