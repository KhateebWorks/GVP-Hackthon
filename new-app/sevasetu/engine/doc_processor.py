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

from PIL import Image, ImageFilter, ImageOps, ImageStat
from pypdf import PdfReader

from sevasetu.engine.semantic_mapper import SemanticFieldMapper

try:
    import pypdfium2 as pdfium
except ImportError:
    pdfium = None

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


def _preprocess_for_ocr(img: Image.Image) -> Image.Image:
    """Apply lightweight preprocessing suitable for scanned docs and phone photos."""
    gray = img.convert("L")
    contrasted = ImageOps.autocontrast(gray)
    return contrasted.filter(ImageFilter.SHARPEN)


def _ocr_image(img: Image.Image) -> tuple[str, float]:
    """Run Tesseract OCR on a PIL image and return (text, mean_confidence)."""
    proc = _preprocess_for_ocr(img)
    data = pytesseract.image_to_data(proc, output_type=pytesseract.Output.DICT)
    confs = []
    for txt, c in zip(data.get("text", []), data.get("conf", [])):
        if not txt or not txt.strip():
            continue
        try:
            ci = float(c)
            if ci >= 0:
                confs.append(ci)
        except (TypeError, ValueError):
            pass
    raw_text = pytesseract.image_to_string(proc).strip()
    mean_conf = round(sum(confs) / len(confs), 1) if confs else 0.0
    return raw_text, mean_conf


def _split_relation_and_address(value: str) -> tuple[str, str | None]:
    """Split Aadhaar/certificate lines like 'Mohammed Abdul Aslam, 4-34, Sundar Nagar'
    into clean person name ('Mohammed Abdul Aslam') and trailing address ('4-34, Sundar Nagar').
    """
    cleaned = value.strip()
    # Split on comma first if trailing text looks like an address or multiple parts
    if "," in cleaned:
        first, rest = cleaned.split(",", 1)
        first = first.strip()
        rest = rest.strip()
        if first and rest:
            return first, rest
    # Split before house/door number markers like 'H.No', 'D.No', 'Plot', or '4-34'
    m = re.match(r"^([A-Za-z.\s]{3,45}?)\s+(?=(?:\d+[-/]\d+|H\.?\s*No|D\.?\s*No|Door\s+No|Plot\s+No)\b)(.+)$", cleaned, re.IGNORECASE)
    if m:
        return m.group(1).strip(), m.group(2).strip()
    return cleaned, None


def _parse_key_values_from_text(
    text: str,
    base_confidence: float,
    service_id: int | None = None,
    doc_type: str | None = None,
) -> list[ExtractedField]:
    """Extract 'Label: Value' pairs plus real-world Indian document patterns and map via SemanticFieldMapper."""
    mapper = SemanticFieldMapper(service_id=service_id, doc_type=doc_type)
    extracted: list[ExtractedField] = []
    seen = set()
    found_canonical = set()

    def _add_field(label: str, value: str, mapping_override=None, conf_scale: float = 0.98):
        val = value.strip()
        if not val:
            return
        norm_pair = (label.lower(), val.lower())
        if norm_pair in seen:
            return
        seen.add(norm_pair)
        mapping = mapping_override or mapper.resolve(label)
        if mapping.status == "unmapped" and len(label.split()) > 4:
            return
        conf = round(base_confidence * (conf_scale if mapping.status == "mapped" else 0.72), 1)
        needs_review = (mapping.status == "ambiguous") or (conf < 75.0)
        if mapping.canonical_key:
            found_canonical.add(mapping.canonical_key)
        extracted.append(ExtractedField(
            original_label=label,
            value=val,
            canonical_key=mapping.canonical_key,
            confidence=conf,
            mapping_status=mapping.status,
            alias_version=mapping.alias_version,
            needs_manual_review=needs_review,
        ))

    # 1. Explicit 'Label: Value' or 'Label - Value' lines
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

        # Clean real-world Aadhaar/certificate S/O, D/O, W/O, C/O lines that bundle address
        if re.match(r"^(s/o|d/o|w/o|c/o|so|do)$", label.lower().replace(" ", "")):
            person_name, trailing_addr = _split_relation_and_address(value)
            _add_field(label, person_name)
            if trailing_addr and len(trailing_addr) >= 5:
                _add_field("Address", trailing_addr, conf_scale=0.88)
            continue

        _add_field(label, value)

    # 2. Unlabeled real-world fallback patterns (IFSC, DOB, Gender, PIN, Mobile)
    if "ifsc_code" not in found_canonical:
        m_ifsc = re.search(r"\b([A-Z]{4}0[A-Z0-9]{6})\b", text.upper())
        if m_ifsc:
            _add_field("IFSC", m_ifsc.group(1), conf_scale=0.90)

    if "date_of_birth" not in found_canonical:
        m_dob = re.search(r"(?:dob|date\s+of\s+birth|birth\s+date)[^\d]{0,12}(\d{2}[/-]\d{2}[/-]\d{4})", text, re.IGNORECASE)
        if m_dob:
            _add_field("DOB", m_dob.group(1), conf_scale=0.88)

    if "gender" not in found_canonical:
        m_gen = re.search(r"\b(Female|Male)\b", text, re.IGNORECASE)
        if m_gen:
            _add_field("Gender", m_gen.group(1).title(), conf_scale=0.85)

    if "pin_code" not in found_canonical:
        m_pin = re.search(r"\b([1-9]\d{5})\b", text)
        if m_pin:
            _add_field("PIN Code", m_pin.group(1), conf_scale=0.80)

    if "mobile_number" not in found_canonical:
        m_mob = re.search(r"\b([6-9]\d{9})\b", text)
        if m_mob:
            _add_field("Mobile", m_mob.group(1), conf_scale=0.82)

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
                # Scanned PDF fallback: render pages with pypdfium2 + run Tesseract OCR if installed
                if pdfium is not None and is_tesseract_available(tesseract_cmd):
                    pdf_doc = pdfium.PdfDocument(str(path))
                    ocr_texts = []
                    ocr_confs = []
                    max_pages = min(len(pdf_doc), 5)
                    for idx in range(max_pages):
                        page = pdf_doc[idx]
                        pil_img = page.render(scale=2.0).to_pil()
                        ptxt, pconf = _ocr_image(pil_img)
                        if ptxt:
                            ocr_texts.append(ptxt)
                        if pconf > 0:
                            ocr_confs.append(pconf)
                    raw_text = "\n".join(ocr_texts).strip()
                    avg_conf = round(sum(ocr_confs) / len(ocr_confs), 1) if ocr_confs else 0.0
                    if raw_text:
                        fields = _parse_key_values_from_text(raw_text, avg_conf or 70.0, service_id, doc_type)
                        q_status = "good" if avg_conf >= 75 else "warning"
                        q_issues = [] if q_status == "good" else [
                            "Scanned PDF extracted via OCR with moderate confidence. Please verify extracted fields manually."
                        ]
                        return ProcessedDocument(
                            quality_status=q_status,
                            quality_score=round(max(50.0, min(95.0, avg_conf)), 1),
                            quality_issues=q_issues,
                            page_count=pages,
                            ocr_engine="pypdfium2+tesseract",
                            ocr_confidence=avg_conf,
                            raw_text=raw_text,
                            extracted_fields=fields,
                        )
                return ProcessedDocument(
                    quality_status="warning",
                    quality_score=55.0,
                    quality_issues=[
                        "No embedded text layer found in PDF (it may be a scanned image). "
                        "Install Tesseract OCR for automatic scanned-PDF extraction, or upload a text-searchable PDF."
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
                raw_text, ocr_conf = _ocr_image(img)
                if ocr_conf == 0.0:
                    ocr_conf = q_score * 0.6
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
