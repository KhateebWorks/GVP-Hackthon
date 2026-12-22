"""Database seeding for SevaSetu AI: roles, demo accounts, 6 service categories,
configurable services, dynamic fields, validation rules, document requirements,
semantic field aliases, and multilingual translations."""
from sevasetu.i18n import DEFAULT_TRANSLATIONS
from sevasetu.models import (
    DocumentRequirement,
    FieldAlias,
    Role,
    Service,
    ServiceCategory,
    ServiceField,
    ServiceVersion,
    Translation,
    User,
    ValidationRule,
    db,
)


CANONICAL_ALIASES = [
    # (canonical_key, alias_label, confidence, notes)
    ("applicant_name", "Candidate Name", "confirmed", "Standard exam form label"),
    ("applicant_name", "Full Name", "confirmed", "Standard certificate & form label"),
    ("applicant_name", "Applicant Name", "confirmed", "Standard portal label"),
    ("applicant_name", "Name of Applicant", "confirmed", "Certificate label"),
    ("applicant_name", "Name", "confirmed", "Short label when document context is applicant"),
    ("applicant_name", "Student Name", "confirmed", "Education/scholarship context"),
    ("applicant_name", "Beneficiary Name", "confirmed", "Welfare/DBT context"),
    ("father_name", "Father's Name", "confirmed", "Standard father name"),
    ("father_name", "Father Name", "confirmed", "Without apostrophe"),
    ("father_name", "Fathers Name", "confirmed", "OCR variant"),
    ("father_name", "S/O", "confirmed", "Son of prefix"),
    ("father_name", "D/O", "confirmed", "Daughter of prefix"),
    ("father_name", "Parent/Guardian Name", "ambiguous", "May refer to mother or guardian rather than father — mark Needs Review"),
    ("date_of_birth", "Date of Birth", "confirmed", "Standard DOB"),
    ("date_of_birth", "DOB", "confirmed", "Abbreviated DOB"),
    ("date_of_birth", "Birth Date", "confirmed", "Alternate phrasing"),
    ("date_of_birth", "Candidate's Date of Birth", "confirmed", "Exam form phrasing"),
    ("date_of_birth", "Applicant DOB", "confirmed", "Portal phrasing"),
    ("gender", "Gender", "confirmed", "Standard gender"),
    ("gender", "Sex", "confirmed", "Certificate label"),
    ("mobile_number", "Mobile Number", "confirmed", "Standard mobile"),
    ("mobile_number", "Contact Number", "confirmed", "Alternate label"),
    ("mobile_number", "Phone Number", "confirmed", "Alternate label"),
    ("mobile_number", "Mobile", "confirmed", "Short label"),
    ("email", "Email", "confirmed", "Email address"),
    ("email", "Email Address", "confirmed", "Full email label"),
    ("email", "E-Mail", "confirmed", "OCR hyphen variant"),
    ("address", "Address", "confirmed", "Residential address"),
    ("address", "Permanent Address", "confirmed", "Permanent address"),
    ("address", "Residential Address", "confirmed", "Certificate address"),
    ("pin_code", "PIN Code", "confirmed", "Indian postal code"),
    ("pin_code", "Pincode", "confirmed", "No space"),
    ("pin_code", "Postal Code", "confirmed", "Alternate label"),
    ("category", "Category", "confirmed", "Social category"),
    ("category", "Caste", "confirmed", "Certificate label"),
    ("category", "Community", "confirmed", "Community certificate"),
    ("certificate_number", "Certificate Number", "confirmed", "Official cert ID"),
    ("certificate_number", "Cert No", "confirmed", "Abbreviated cert ID"),
    ("certificate_number", "Certificate No", "confirmed", "Short cert ID"),
    ("registration_number", "Registration Number", "confirmed", "Reg ID"),
    ("registration_number", "Application Number", "ambiguous", "Equivalent only when service defines them as identical"),
    ("institution_name", "Institution Name", "confirmed", "School/College name"),
    ("institution_name", "College Name", "confirmed", "Higher education context"),
    ("institution_name", "School Name", "confirmed", "School context"),
    ("account_holder_name", "Bank Account Holder Name", "confirmed", "Full banking label"),
    ("account_holder_name", "Account Holder Name", "confirmed", "Passbook label"),
    ("account_holder_name", "Account Holder", "confirmed", "Short passbook label"),
    ("account_holder_name", "Name of Account Holder", "confirmed", "Bank statement label"),
    ("account_number", "Account Number", "confirmed", "Bank account number"),
    ("account_number", "A/C No", "confirmed", "Abbreviated account number"),
    ("account_number", "Account No", "confirmed", "Short account number"),
    ("ifsc_code", "IFSC Code", "confirmed", "IFSC code"),
    ("ifsc_code", "IFSC", "confirmed", "Short IFSC"),
    ("bank_name", "Bank Name", "confirmed", "Bank institution name"),
    ("annual_income", "Annual Income", "confirmed", "Yearly income"),
    ("annual_income", "Family Income", "confirmed", "Family annual income"),
]


CATEGORIES = [
    ("certificates", "Government Certificates", "Income, caste, community, residence, birth certificates, and ration cards.", "file-check", 1),
    ("entrance-exams", "Entrance Examinations", "AP EAPCET/EAMCET, JEE Main, NEET UG, CUET, ECET, ICET, and PGECET.", "graduation-cap", 2),
    ("scholarships", "Scholarships & Education", "National/State scholarships, fee reimbursement, college & university admissions.", "award", 3),
    ("recruitment", "Recruitment & Employment", "UPSC, SSC, Railway, Banking, State PSC, Police, and Teaching recruitment.", "briefcase", 4),
    ("banking", "Banking & Financial Details", "Account number, IFSC, passbook holder verification, and DBT readiness checks.", "landmark", 5),
    ("welfare", "Welfare & Public Services", "Pension applications, housing schemes, employment registration, and welfare schemes.", "shield-check", 6),
]


def _common_personal_fields(name_label="Full Name", dob_label="Date of Birth"):
    return [
        ("full_name", "applicant_name", name_label, "text", "Personal Details", "e.g., Sree Hasini", "Enter exactly as shown on your primary ID/certificate.", None, True, False, 1),
        ("father_name", "father_name", "Father's Name", "text", "Personal Details", "e.g., Ramesh Kumar", "Enter father's full name.", None, True, False, 2),
        ("dob", "date_of_birth", dob_label, "date", "Personal Details", "", "Use YYYY-MM-DD format.", None, True, False, 3),
        ("gender", "gender", "Gender", "select", "Personal Details", "", "Select gender.", ["Female", "Male", "Other"], True, False, 4),
        ("mobile", "mobile_number", "Mobile Number", "tel", "Contact Details", "10-digit mobile number", "Must be a valid 10-digit Indian mobile number.", None, True, False, 5),
        ("email", "email", "Email Address", "email", "Contact Details", "applicant@example.com", "Used for application alerts.", None, True, False, 6),
        ("address", "address", "Residential Address", "textarea", "Address Details", "House no., street, locality", "Include locality/village.", None, True, False, 7),
        ("state", "state", "State", "text", "Address Details", "e.g., Andhra Pradesh", "", None, True, False, 8),
        ("district", "district", "District", "text", "Address Details", "e.g., Visakhapatnam", "", None, True, False, 9),
        ("pin_code", "pin_code", "PIN Code", "text", "Address Details", "6-digit PIN code", "Valid Indian 6-digit PIN code.", None, True, False, 10),
    ]


SERVICES_SPEC = [
    {
        "category": "entrance-exams",
        "slug": "ap-eapcet",
        "name": "AP EAPCET / EAMCET",
        "short_description": "Engineering, Agriculture & Pharmacy entrance exam pre-submission check.",
        "description": "Validates candidate profile, DOB, category, SSC marks memo, and age eligibility before submitting to the exam portal.",
        "eligibility_summary": "Applicant must be at least 16 years old as of exam year and have completed/appearing in 10+2.",
        "fields": _common_personal_fields(name_label="Candidate Name", dob_label="Candidate's Date of Birth") + [
            ("category", "category", "Social Category", "select", "Academic & Category", "", "", ["OC", "BC-A", "BC-B", "BC-C", "BC-D", "BC-E", "SC", "ST", "EWS"], True, False, 11),
            ("institution_name", "institution_name", "College Name", "text", "Academic & Category", "Junior college / school name", "", None, True, False, 12),
            ("stream", "stream", "Exam Stream", "select", "Academic & Category", "", "", ["Engineering (E)", "Agriculture & Pharmacy (AP)"], True, False, 13),
        ],
        "rules": [
            ("mobile", "mobile_in", {}, "high", "Mobile number must be a valid 10-digit Indian number.", "Indian mobile numbers contain 10 digits starting with 6, 7, 8, or 9."),
            ("email", "email", {}, "high", "Enter a valid email address.", "Official hall ticket alerts require a valid email format."),
            ("pin_code", "pin_code", {}, "medium", "PIN code must be exactly 6 digits and cannot start with 0.", "Indian postal PIN codes are 6-digit numbers."),
            ("dob", "age_range", {"min_age": 16, "max_age": 35}, "critical", "Candidate age must be between 16 and 35 years for this exam check.", "Age outside the configured eligibility range may cause rejection."),
        ],
        "docs": [
            ("ssc_memo", "SSC Marks Memo", "10th class marks memorandum used to verify name, father's name, and DOB.", True, ["applicant_name", "father_name", "date_of_birth", "gender"]),
            ("birth_cert", "Birth Certificate", "Official birth certificate for DOB verification.", True, ["applicant_name", "date_of_birth", "father_name"]),
            ("caste_cert", "Caste / Category Certificate", "Required if claiming reservation category.", False, ["applicant_name", "category", "certificate_number"]),
        ],
    },
    {
        "category": "entrance-exams",
        "slug": "jee-main",
        "name": "JEE Main",
        "short_description": "National engineering entrance application validation & document cross-check.",
        "description": "Cross-checks candidate identity, DOB, and educational details across supporting certificates.",
        "eligibility_summary": "Passed or appearing in Class 12 equivalent examination.",
        "fields": _common_personal_fields(name_label="Candidate Name", dob_label="Date of Birth") + [
            ("category", "category", "Category", "select", "Academic Details", "", "", ["General", "Gen-EWS", "OBC-NCL", "SC", "ST"], True, False, 11),
            ("institution_name", "institution_name", "School / Institution Name", "text", "Academic Details", "", "", None, True, False, 12),
        ],
        "rules": [
            ("mobile", "mobile_in", {}, "high", "Invalid 10-digit Indian mobile number.", "Provide a valid 10-digit number."),
            ("email", "email", {}, "high", "Invalid email format.", "Provide a valid email address."),
            ("pin_code", "pin_code", {}, "medium", "Invalid 6-digit PIN code.", "PIN code must be 6 digits."),
            ("dob", "age_range", {"min_age": 15, "max_age": 40}, "high", "Check your Date of Birth — age seems outside typical range.", "Verify DOB against your Class 10 certificate."),
        ],
        "docs": [
            ("ssc_memo", "Class 10 Marks Memo", "Primary identity and DOB reference.", True, ["applicant_name", "father_name", "date_of_birth"]),
            ("id_proof", "ID Proof (Synthetic Demo)", "Supporting identity proof.", False, ["applicant_name", "date_of_birth", "address"]),
        ],
    },
    {
        "category": "entrance-exams",
        "slug": "neet-ug",
        "name": "NEET UG",
        "short_description": "Medical entrance pre-submission verification with age & document checks.",
        "description": "Validates NEET UG candidate particulars against Class 10 memo and category certificates.",
        "eligibility_summary": "Minimum age 17 years.",
        "fields": _common_personal_fields(name_label="Candidate Name", dob_label="Date of Birth") + [
            ("category", "category", "Category", "select", "Academic Details", "", "", ["UR", "EWS", "OBC-NCL", "SC", "ST"], True, False, 11),
        ],
        "rules": [
            ("mobile", "mobile_in", {}, "high", "Invalid mobile number.", "Enter a valid 10-digit mobile number."),
            ("email", "email", {}, "high", "Invalid email address.", "Enter a valid email address."),
            ("pin_code", "pin_code", {}, "medium", "Invalid PIN code.", "PIN code must be 6 digits."),
            ("dob", "age_range", {"min_age": 17, "max_age": 60}, "critical", "Minimum age requirement for NEET UG check is 17 years.", "Verify your DOB carefully."),
        ],
        "docs": [
            ("ssc_memo", "Class 10 Certificate", "Used to cross-verify name and DOB.", True, ["applicant_name", "date_of_birth", "father_name"]),
            ("caste_cert", "Category Certificate", "Optional for UR; required for reserved categories.", False, ["applicant_name", "category"]),
        ],
    },
    {
        "category": "certificates",
        "slug": "income-certificate",
        "name": "Income Certificate",
        "short_description": "State revenue income certificate application validation.",
        "description": "Checks applicant identity, family annual income, address, and supporting documents.",
        "eligibility_summary": "Open to residents seeking official family income certification.",
        "fields": _common_personal_fields(name_label="Applicant Name") + [
            ("annual_income", "annual_income", "Annual Family Income (INR)", "number", "Income Details", "e.g., 180000", "Enter total yearly family income in rupees.", None, True, False, 11),
        ],
        "rules": [
            ("mobile", "mobile_in", {}, "high", "Invalid 10-digit mobile number.", "Must be a valid Indian mobile number."),
            ("email", "email", {}, "medium", "Invalid email format.", "Enter a valid email."),
            ("pin_code", "pin_code", {}, "medium", "Invalid PIN code.", "Must be 6 digits."),
            ("annual_income", "numeric_range", {"min": 0, "max": 100000000}, "high", "Annual income must be a valid non-negative number.", "Check for extra digits or symbols."),
        ],
        "docs": [
            ("birth_cert", "Identity / Birth Certificate", "Used to verify applicant name and DOB.", True, ["applicant_name", "date_of_birth", "father_name"]),
            ("income_proof", "Income Proof / Salary Slip", "Supporting income document.", True, ["applicant_name", "annual_income", "certificate_number"]),
        ],
    },
    {
        "category": "certificates",
        "slug": "caste-certificate",
        "name": "Caste / Community Certificate",
        "short_description": "Pre-submission check for caste and community certificate requests.",
        "description": "Cross-checks applicant name, father's name, and claimed category across submitted certificates.",
        "eligibility_summary": "Applicable to citizens requesting caste/community verification.",
        "fields": _common_personal_fields(name_label="Name of Applicant") + [
            ("category", "category", "Claimed Category / Community", "select", "Community Details", "", "", ["OC", "BC-A", "BC-B", "BC-C", "BC-D", "BC-E", "SC", "ST", "EWS"], True, False, 11),
        ],
        "rules": [
            ("mobile", "mobile_in", {}, "high", "Invalid mobile number.", "10 digits required."),
            ("pin_code", "pin_code", {}, "medium", "Invalid PIN code.", "6 digits required."),
        ],
        "docs": [
            ("ssc_memo", "SSC / School Certificate", "Identity & category evidence.", True, ["applicant_name", "father_name", "date_of_birth", "category"]),
            ("birth_cert", "Birth Certificate", "DOB & parent name evidence.", False, ["applicant_name", "father_name", "date_of_birth"]),
        ],
    },
    {
        "category": "scholarships",
        "slug": "post-matric-scholarship",
        "name": "Post-Matric Scholarship",
        "short_description": "Scholarship validation with income, institution, and DBT bank checks.",
        "description": "Validates applicant identity, annual income eligibility, institution details, and bank passbook consistency for DBT.",
        "eligibility_summary": "Annual family income threshold applies per scheme rules (demo rule: <= INR 2,50,000).",
        "fields": _common_personal_fields(name_label="Student Name") + [
            ("category", "category", "Category", "select", "Scholarship & Academic", "", "", ["OC", "BC", "SC", "ST", "Minority", "EWS"], True, False, 11),
            ("institution_name", "institution_name", "Institution / College Name", "text", "Scholarship & Academic", "", "", None, True, False, 12),
            ("annual_income", "annual_income", "Annual Family Income (INR)", "number", "Scholarship & Academic", "e.g., 150000", "", None, True, False, 13),
            ("account_holder_name", "account_holder_name", "Bank Account Holder Name", "text", "Banking / DBT Details", "Exact name on bank passbook", "Never enter ATM PIN, UPI PIN, OTP, or CVV.", None, True, False, 14),
            ("account_number", "account_number", "Bank Account Number", "text", "Banking / DBT Details", "9 to 18 digits", "Masked automatically in reports and UI.", None, True, True, 15),
            ("ifsc_code", "ifsc_code", "IFSC Code", "text", "Banking / DBT Details", "e.g., SBIN0001234", "Format: 4 letters + 0 + 6 alphanumeric characters.", None, True, False, 16),
            ("bank_name", "bank_name", "Bank Name", "text", "Banking / DBT Details", "e.g., State Bank of India", "", None, False, False, 17),
        ],
        "rules": [
            ("mobile", "mobile_in", {}, "high", "Invalid mobile number.", "Enter a valid 10-digit Indian mobile number."),
            ("email", "email", {}, "high", "Invalid email address.", "Enter a valid email address."),
            ("pin_code", "pin_code", {}, "medium", "Invalid PIN code.", "Must be 6 digits."),
            ("annual_income", "numeric_range", {"min": 0, "max": 250000}, "critical", "Annual income exceeds demo scholarship eligibility threshold (INR 2,50,000).", "Verify family income certificate or check alternative schemes."),
            ("account_number", "bank_account", {}, "critical", "Bank account number must be 9 to 18 digits.", "Syntax check only — does not prove account existence."),
            ("ifsc_code", "ifsc", {}, "critical", "IFSC code must match format AAAA0XXXXXX.", "Format validation only — external bank API verification is not connected."),
        ],
        "docs": [
            ("ssc_memo", "SSC Marks Memo", "Identity & DOB verification.", True, ["applicant_name", "father_name", "date_of_birth"]),
            ("income_cert", "Income Certificate", "Annual income verification.", True, ["applicant_name", "annual_income", "certificate_number"]),
            ("bank_passbook", "Bank Passbook / Statement", "Account holder name, masked account number, and IFSC comparison.", True, ["account_holder_name", "account_number", "ifsc_code", "bank_name"]),
        ],
    },
    {
        "category": "banking",
        "slug": "dbt-bank-verification",
        "name": "DBT Banking Details Check",
        "short_description": "Verify bank account format, IFSC syntax, and passbook holder name consistency.",
        "description": "Dedicated banking validation module. Checks formats and compares entered details against uploaded bank passbook. Never requests PIN, OTP, CVV, or passwords.",
        "eligibility_summary": "Format and document comparison only. Live bank ownership verification requires an authorized banking API.",
        "fields": [
            ("full_name", "applicant_name", "Applicant Name", "text", "Identity", "e.g., Sree Hasini", "", None, True, False, 1),
            ("account_holder_name", "account_holder_name", "Bank Account Holder Name", "text", "Banking Details", "Exact name on passbook", "", None, True, False, 2),
            ("account_number", "account_number", "Bank Account Number", "text", "Banking Details", "9-18 digits", "Masked in UI & reports.", None, True, True, 3),
            ("ifsc_code", "ifsc_code", "IFSC Code", "text", "Banking Details", "e.g., SBIN0001234", "4 letters, literal 0, 6 alphanumeric.", None, True, False, 4),
            ("bank_name", "bank_name", "Bank Name", "text", "Banking Details", "e.g., State Bank of India", "", None, False, False, 5),
            ("mobile", "mobile_number", "Registered Mobile Number", "tel", "Identity", "10-digit mobile", "", None, True, False, 6),
        ],
        "rules": [
            ("mobile", "mobile_in", {}, "high", "Invalid 10-digit mobile number.", "Provide a valid 10-digit Indian mobile number."),
            ("account_number", "bank_account", {}, "critical", "Account number must contain 9 to 18 digits only.", "Format check only."),
            ("ifsc_code", "ifsc", {}, "critical", "Invalid IFSC format (expected 4 letters + '0' + 6 alphanumeric characters).", "IFSC syntax does not confirm live account validity."),
        ],
        "docs": [
            ("bank_passbook", "Bank Passbook / Statement", "Front page or statement showing Account Holder, A/C No., and IFSC.", True, ["account_holder_name", "account_number", "ifsc_code", "bank_name"]),
        ],
    },
    {
        "category": "recruitment",
        "slug": "ssc-cgl",
        "name": "SSC / Government Recruitment",
        "short_description": "Recruitment application check for name, DOB, age eligibility, and certificates.",
        "description": "Validates candidate particulars against SSC memo and category proof before final submission.",
        "eligibility_summary": "Typical age range 18–32 years (configurable by admin).",
        "fields": _common_personal_fields(name_label="Candidate Name") + [
            ("category", "category", "Reservation Category", "select", "Recruitment Details", "", "", ["UR", "OBC", "EWS", "SC", "ST"], True, False, 11),
            ("registration_number", "registration_number", "Registration Number", "text", "Recruitment Details", "Optional prior reg ID", "", None, False, False, 12),
        ],
        "rules": [
            ("mobile", "mobile_in", {}, "high", "Invalid 10-digit mobile number.", ""),
            ("email", "email", {}, "high", "Invalid email format.", ""),
            ("pin_code", "pin_code", {}, "medium", "Invalid PIN code.", ""),
            ("dob", "age_range", {"min_age": 18, "max_age": 32}, "critical", "Applicant age must be between 18 and 32 years (configurable rule).", "Check category relaxation rules on the official notification."),
        ],
        "docs": [
            ("ssc_memo", "SSC / Matriculation Certificate", "Official proof of DOB and candidate name.", True, ["applicant_name", "father_name", "date_of_birth"]),
            ("caste_cert", "Category Certificate", "Required for reserved categories.", False, ["applicant_name", "category"]),
        ],
    },
    {
        "category": "welfare",
        "slug": "pension-scheme",
        "name": "Social Security Pension",
        "short_description": "Welfare pension pre-submission check with age and bank DBT verification.",
        "description": "Checks identity, age eligibility, residential address, and DBT bank details.",
        "eligibility_summary": "Demo rule: Applicant age must be 60+ years.",
        "fields": _common_personal_fields(name_label="Beneficiary Name") + [
            ("account_holder_name", "account_holder_name", "Account Holder Name", "text", "Banking / DBT Details", "", "", None, True, False, 11),
            ("account_number", "account_number", "Bank Account Number", "text", "Banking / DBT Details", "9-18 digits", "", None, True, True, 12),
            ("ifsc_code", "ifsc_code", "IFSC Code", "text", "Banking / DBT Details", "e.g., SBIN0001234", "", None, True, False, 13),
        ],
        "rules": [
            ("mobile", "mobile_in", {}, "high", "Invalid mobile number.", ""),
            ("pin_code", "pin_code", {}, "medium", "Invalid PIN code.", ""),
            ("dob", "age_range", {"min_age": 60, "max_age": 120}, "critical", "Applicant must be at least 60 years old for this pension scheme check.", "Verify DOB against your birth/identity document."),
            ("account_number", "bank_account", {}, "critical", "Invalid bank account number format.", ""),
            ("ifsc_code", "ifsc", {}, "critical", "Invalid IFSC format.", ""),
        ],
        "docs": [
            ("birth_cert", "Age / Birth Proof", "Confirms beneficiary name and DOB.", True, ["applicant_name", "date_of_birth"]),
            ("bank_passbook", "Bank Passbook", "Verifies DBT account details.", True, ["account_holder_name", "account_number", "ifsc_code"]),
        ],
    },
]


def seed_database(enable_demo_users: bool = True) -> None:
    """Idempotently seed roles, demo accounts, categories, services, aliases, and translations."""
    # Roles
    for rname, rdesc in [("citizen", "Standard applicant / citizen"), ("admin", "System administrator")]:
        if not Role.query.filter_by(name=rname).first():
            db.session.add(Role(name=rname, description=rdesc))
    db.session.flush()

    citizen_role = Role.query.filter_by(name="citizen").first()
    admin_role = Role.query.filter_by(name="admin").first()

    # Demo users
    if enable_demo_users:
        if not User.query.filter_by(email="admin@sevasetu.ai").first():
            admin = User(
                role_id=admin_role.id,
                full_name="SevaSetu Administrator",
                email="admin@sevasetu.ai",
                preferred_language="en",
            )
            admin.set_password("Admin@123")
            db.session.add(admin)

        if not User.query.filter_by(email="demo@sevasetu.ai").first():
            demo = User(
                role_id=citizen_role.id,
                full_name="Sree Hasini",
                email="demo@sevasetu.ai",
                preferred_language="en",
                phone="9876543210",
            )
            demo.set_password("Demo@123")
            db.session.add(demo)
    db.session.flush()

    admin_user = User.query.filter_by(role_id=admin_role.id).first()

    # Categories
    cat_map = {}
    for slug, name, desc, icon, order in CATEGORIES:
        cat = ServiceCategory.query.filter_by(slug=slug).first()
        if not cat:
            cat = ServiceCategory(slug=slug, name=name, description=desc, icon=icon, display_order=order)
            db.session.add(cat)
            db.session.flush()
        cat_map[slug] = cat

    # Services
    for spec in SERVICES_SPEC:
        svc = Service.query.filter_by(slug=spec["slug"]).first()
        if svc:
            continue
        svc = Service(
            category_id=cat_map[spec["category"]].id,
            slug=spec["slug"],
            name=spec["name"],
            short_description=spec["short_description"],
            description=spec["description"],
            eligibility_summary=spec["eligibility_summary"],
            current_version=1,
            is_active=True,
        )
        db.session.add(svc)
        db.session.flush()

        for f in spec["fields"]:
            fk, ck, lbl, ftype, sec, ph, hlp, opts, req, sens, order = f
            db.session.add(ServiceField(
                service_id=svc.id, field_key=fk, canonical_key=ck, label=lbl,
                field_type=ftype, section=sec, placeholder=ph, help_text=hlp,
                options_json=opts, is_required=req, is_sensitive=sens, display_order=order,
            ))

        for fk, rtype, params, sev, msg, expl in spec["rules"]:
            db.session.add(ValidationRule(
                service_id=svc.id, field_key=fk, rule_type=rtype,
                rule_params_json=params, severity=sev, error_message=msg, explanation=expl,
            ))

        for idx, (dtype, dname, ddesc, mand, exp) in enumerate(spec["docs"], start=1):
            db.session.add(DocumentRequirement(
                service_id=svc.id, doc_type=dtype, display_name=dname,
                description=ddesc, is_mandatory=mand, expected_canonical_fields_json=exp,
                display_order=idx,
            ))

        db.session.add(ServiceVersion(
            service_id=svc.id,
            version_number=1,
            change_summary="Initial published configuration",
            published_by=admin_user.id if admin_user else None,
            is_published=True,
            config_snapshot={"fields_count": len(spec["fields"]), "rules_count": len(spec["rules"]), "docs_count": len(spec["docs"])},
        ))

    # Semantic Field Aliases
    if FieldAlias.query.count() == 0:
        for ck, alias, conf, notes in CANONICAL_ALIASES:
            db.session.add(FieldAlias(
                canonical_key=ck, alias_label=alias, confidence=conf, alias_version=1, notes=notes,
            ))

    # Multilingual Translations
    for lang, mapping in DEFAULT_TRANSLATIONS.items():
        for k, v in mapping.items():
            if not Translation.query.filter_by(lang_code=lang, t_key=k).first():
                db.session.add(Translation(lang_code=lang, t_key=k, t_value=v, category="ui"))

    db.session.commit()
