"""Generate synthetic demo PDF and image documents for SevaSetu AI hackathon demos."""
from pathlib import Path

from PIL import Image, ImageFilter
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas


OUT_DIR = Path(__file__).resolve().parent.parent / "sample_docs"


def _make_pdf(filename: str, title: str, lines: list[str]) -> Path:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    path = OUT_DIR / filename
    c = canvas.Canvas(str(path), pagesize=A4)
    c.setFont("Helvetica-Bold", 15)
    c.drawString(50, 780, title)
    c.setFont("Helvetica", 10)
    c.drawString(50, 760, "SYNTHETIC DEMONSTRATION DOCUMENT - NOT AN OFFICIAL RECORD")
    y = 720
    c.setFont("Helvetica", 12)
    for line in lines:
        c.drawString(50, y, line)
        y -= 26
    c.save()
    return path


def generate_all():
    _make_pdf(
        "ssc_memo_matching.pdf",
        "SYNTHETIC SSC MARKS MEMO",
        [
            "Full Name: Sree Hasini",
            "Father's Name: Ramesh Kumar",
            "Date of Birth: 15-05-2005",
            "Gender: Female",
            "Category: BC-B",
            "Certificate Number: SSC-2021-884422",
            "School Name: Govt Junior College Visakhapatnam",
        ],
    )
    _make_pdf(
        "ssc_memo_name_mismatch.pdf",
        "SYNTHETIC SSC MARKS MEMO (NAME MISMATCH)",
        [
            "Full Name: Sree Hasini R",
            "Father's Name: Ramesh Kumar",
            "DOB: 15-05-2005",
            "Gender: Female",
            "Category: BC-B",
        ],
    )
    _make_pdf(
        "birth_cert_dob_mismatch.pdf",
        "SYNTHETIC BIRTH CERTIFICATE (DOB MISMATCH)",
        [
            "Name of Applicant: Sree Hasini",
            "Parent/Guardian Name: Ramesh Kumar",
            "Birth Date: 15-06-2005",
            "Gender: Female",
            "Certificate Number: BC-2005-110022",
        ],
    )
    _make_pdf(
        "bank_passbook_mismatch.pdf",
        "SYNTHETIC BANK PASSBOOK SUMMARY",
        [
            "Account Holder: Sree Hasini R",
            "A/C No: 123456789012",
            "IFSC Code: SBIN0001234",
            "Bank Name: State Bank of India",
        ],
    )
    _make_pdf(
        "income_certificate.pdf",
        "SYNTHETIC INCOME CERTIFICATE",
        [
            "Applicant Name: Sree Hasini",
            "Father Name: Ramesh Kumar",
            "Annual Income: 180000",
            "Certificate Number: INC-2026-993311",
        ],
    )

    # Generate blurry PNG for Scenario 5
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    blur_path = OUT_DIR / "blurry_scan.png"
    img = Image.new("RGB", (640, 320), color=(240, 240, 240))
    blurred = img.filter(ImageFilter.GaussianBlur(radius=6))
    blurred.save(str(blur_path))

    print(f"Generated synthetic documents in {OUT_DIR}")


if __name__ == "__main__":
    generate_all()
