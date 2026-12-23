"""Multilingual UI translation helper (English, Telugu, Hindi).

Validation decisions remain 100% deterministic and independent of translation.
Dynamic titles, explanations, badges, and recommended actions are translated at render time.
"""
import re
from flask import session

DEFAULT_TRANSLATIONS = {
    "en": {
        "brand_tagline": "Smarter Validation. Better Applications. Zero Avoidable Errors.",
        "nav_home": "Home",
        "nav_services": "Services",
        "nav_how_it_works": "How It Works",
        "nav_features": "Features",
        "nav_about": "About",
        "nav_dashboard": "Dashboard",
        "nav_admin": "Admin",
        "nav_login": "Login",
        "nav_register": "Register",
        "nav_logout": "Logout",
        "cta_validate": "Validate Your Application",
        "cta_explore": "Explore Services",
        "disclaimer_short": "Pre-submission validation assistant only. Does not replace official government portals or guarantee approval.",
        "hero_title": "Catch Avoidable Errors Before You Submit",
        "hero_subtitle": "SevaSetu AI reads your supporting documents, compares them semantically against your application data, explains every mismatch clearly, and keeps every correction under your control.",
        "dashboard_welcome": "Welcome back",
        "total_apps": "Total Applications",
        "draft_apps": "Drafts",
        "validated_apps": "Recently Validated",
        "attention_apps": "Needs Attention",
        "btn_new_app": "Start New Validation",
        "btn_revalidate": "Revalidate",
        "btn_upload_doc": "Upload Document",
        "btn_download_pdf": "Download PDF Report",
        "assistant_title": "SevaSetu AI Assistant",
        "assistant_placeholder": "Ask why an error occurred, what a field means, or which document is needed...",
        # Semantic Field Comparison Matrix
        "cmp_matrix_title": "Semantic Field Comparison Matrix",
        "cmp_col_type": "Type",
        "cmp_col_canonical": "Canonical Field",
        "cmp_col_source_a": "Source A (Original Label)",
        "cmp_col_source_b": "Source B (Original Label)",
        "cmp_col_result": "Result",
        "cmp_col_explanation": "Explanation",
        "cmp_empty": "Upload a supporting document and click Revalidate to see semantic field comparisons.",
        "cmp_source_form": "Application Form",
        # Validation Findings
        "val_findings_title": "Validation Findings (Prioritized)",
        "val_col_severity": "Severity",
        "val_col_status": "Status",
        "val_col_issue": "Issue",
        "val_col_action": "Recommended Action",
        "val_empty": "Click Revalidate to run validation rules.",
        "report_issues_title": "Detected Issues & Checks",
        "report_cmp_title": "Cross-Document Comparisons",
        "report_cmp_empty": "No cross-document comparisons in this validation session.",
        # Badges
        "badge_manual_vs_doc": "MANUAL VS DOC",
        "badge_doc_vs_doc": "DOC VS DOC",
        "badge_banking": "BANKING",
        "badge_match": "MATCH",
        "badge_mismatch": "MISMATCH",
        "badge_review": "REVIEW",
        "badge_unverified": "UNVERIFIED",
        "badge_valid": "VALID",
        "badge_invalid": "INVALID",
        "badge_missing": "MISSING",
        "badge_warning": "WARNING",
        "badge_critical": "CRITICAL",
        "badge_high": "HIGH",
        "badge_medium": "MEDIUM",
        "badge_low": "LOW",
        "badge_info": "INFO",
        # Service Catalog & Filter UI
        "catalog_title": "Application Service Catalog",
        "catalog_sub": "Select a service to start a guided pre-submission validation with dynamic fields and configurable rules.",
        "search_placeholder": "Search services (e.g., EAPCET, Scholarship, Income)...",
        "all_categories": "All Categories",
        "btn_filter": "Filter",
        "btn_reset": "Reset",
        "lbl_eligibility": "Eligibility:",
        "lbl_required_docs": "Required Docs:",
        "lbl_none_configured": "None configured",
        "lbl_rules": "Rules",
        "btn_start_validation": "Start Validation →",
        "btn_view_services": "View Services →",
        "catalog_empty": "No services matched your filter criteria.",
        # AI Correction Assistant & OCR Review
        "ai_assistant_heading": "Intelligent Correction Assistant",
        "ai_pending": "Pending",
        "ai_current": "Current:",
        "ai_doc_value": "Document Value",
        "btn_accept_suggested": "Use Document Value",
        "btn_keep_existing": "Keep My Entry",
        "btn_save_manual": "Save Manual Edit",
        "ph_custom_value": "Enter custom value",
        "ai_no_suggestions": "No pending correction suggestions.",
        "checklist_heading": "Smart Document Checklist & Upload",
        "lbl_document": "Document",
        "lbl_req": "Req",
        "badge_mandatory": "Mandatory",
        "badge_optional": "Optional",
        "badge_uploaded": "Uploaded",
        "lbl_quality": "Quality",
        "lbl_conf": "Conf",
        "lbl_view_extracted": "View Extracted Field(s)",
        "lbl_uploaded_docs": "Uploaded Documents",
        "lbl_no_docs": "No documents uploaded yet.",
        "lbl_remove": "Remove",
    },
    "te": {
        "brand_tagline": "తెలివైన ధృవీకరణ. మెరుగైన దరఖాస్తులు. నివారించదగిన లోపాలు లేకుండా.",
        "nav_home": "హోమ్",
        "nav_services": "సేవలు",
        "nav_how_it_works": "ఎలా పనిచేస్తుంది",
        "nav_features": "ఫీచర్లు",
        "nav_about": "గురించి",
        "nav_dashboard": "డాష్‌బోర్డ్",
        "nav_admin": "అడ్మిన్",
        "nav_login": "లాగిన్",
        "nav_register": "నమోదు",
        "nav_logout": "లాగ్‌అవుట్",
        "cta_validate": "మీ దరఖాస్తును ధృవీకరించండి",
        "cta_explore": "సేవలను చూడండి",
        "disclaimer_short": "ఇది సమర్పణకు ముందు ధృవీకరణ సహాయకం మాత్రమే. అధికారిక ప్రభుత్వ పోర్టల్‌లకు ప్రత్యామ్నాయం కాదు.",
        "hero_title": "దరఖాస్తు సమర్పించే ముందే లోపాలను గుర్తించండి",
        "hero_subtitle": "సేవాసేతు AI మీ పత్రాలను చదివి, మీరు నమోదు చేసిన వివరాలతో పోల్చి, ప్రతి తేడాను సరళంగా వివరిస్తుంది.",
        "dashboard_welcome": "తిరిగి స్వాగతం",
        "total_apps": "మొత్తం దరఖాస్తులు",
        "draft_apps": "డ్రాఫ్ట్‌లు",
        "validated_apps": "ధృవీకరించినవి",
        "attention_apps": "శ్రద్ధ అవసరమైనవి",
        "btn_new_app": "కొత్త ధృవీకరణ ప్రారంభించండి",
        "btn_revalidate": "మళ్లీ ధృవీకరించండి",
        "btn_upload_doc": "పత్రం అప్‌లోడ్ చేయండి",
        "btn_download_pdf": "PDF నివేదిక డౌన్‌లోడ్",
        "assistant_title": "సేవాసేతు AI సహాయకుడు",
        "assistant_placeholder": "లోపం ఎందుకు వచ్చిందో లేదా ఏ పత్రం అవసరమో అడగండి...",
        # Semantic Field Comparison Matrix
        "cmp_matrix_title": "సెమాంటిక్ ఫీల్డ్ పోలిక పట్టిక",
        "cmp_col_type": "రకం",
        "cmp_col_canonical": "క్యానోనికల్ ఫీల్డ్",
        "cmp_col_source_a": "మూలం A (అసలు లేబుల్)",
        "cmp_col_source_b": "మూలం B (అసలు లేబుల్)",
        "cmp_col_result": "ఫలితం",
        "cmp_col_explanation": "వివరణ",
        "cmp_empty": "సెమాంటిక్ ఫీల్డ్ పోలికలను చూడటానికి పత్రాన్ని అప్‌లోడ్ చేసి 'మళ్లీ ధృవీకరించండి' పై క్లిక్ చేయండి.",
        "cmp_source_form": "దరఖాస్తు ఫారమ్",
        # Validation Findings
        "val_findings_title": "ధృవీకరణ ఫలితాలు (ప్రాధాన్యత క్రమంలో)",
        "val_col_severity": "తీవ్రత",
        "val_col_status": "స్థితి",
        "val_col_issue": "సమస్య",
        "val_col_action": "సూచించిన చర్య",
        "val_empty": "ధృవీకరణ నియమాలను అమలు చేయడానికి 'మళ్లీ ధృవీకరించండి' పై క్లిక్ చేయండి.",
        "report_issues_title": "గుర్తించిన సమస్యలు & తనిఖీలు",
        "report_cmp_title": "పత్రాల మధ్య పోలికలు",
        "report_cmp_empty": "ఈ ధృవీకరణ సెషన్‌లో పత్రాల మధ్య పోలికలు లేవు.",
        # Badges
        "badge_manual_vs_doc": "ఫారమ్ vs పత్రం",
        "badge_doc_vs_doc": "పత్రం vs పత్రం",
        "badge_banking": "బ్యాంకింగ్",
        "badge_match": "సరిపోయింది",
        "badge_mismatch": "సరిపోలలేదు",
        "badge_review": "సమీక్ష అవసరం",
        "badge_unverified": "ధృవీకరించబడలేదు",
        "badge_valid": "సరైనది",
        "badge_invalid": "తప్పు",
        "badge_missing": "లోపించింది",
        "badge_warning": "హెచ్చరిక",
        "badge_critical": "క్లిష్టమైనది",
        "badge_high": "అధికం",
        "badge_medium": "మధ్యస్థం",
        "badge_low": "తక్కువ",
        "badge_info": "సమాచారం",
        # Service Catalog & Filter UI
        "catalog_title": "దరఖాస్తు సేవల జాబితా",
        "catalog_sub": "డైనమిక్ ఫీల్డ్‌లు మరియు నియమాలతో సమర్పణకు ముందు ధృవీకరణను ప్రారంభించడానికి సేవను ఎంచుకోండి.",
        "search_placeholder": "సేవలను వెతకండి (ఉదా: EAPCET, స్కాలర్‌షిప్, ఆదాయం)...",
        "all_categories": "అన్ని వర్గాలు",
        "btn_filter": "ఫిల్టర్",
        "btn_reset": "రీసెట్",
        "lbl_eligibility": "అర్హత:",
        "lbl_required_docs": "అవసరమైన పత్రాలు:",
        "lbl_none_configured": "ఏవీ కాన్ఫిగర్ చేయబడలేదు",
        "lbl_rules": "నియమాలు",
        "btn_start_validation": "ధృవీకరణ ప్రారంభించండి →",
        "btn_view_services": "సేవలను చూడండి →",
        "catalog_empty": "మీ ఫిల్టర్‌కు సరిపోలే సేవలు ఏవీ లేవు.",
        # AI Correction Assistant & OCR Review
        "ai_assistant_heading": "తెలివైన సవరణ సహాయకుడు (AI Insights)",
        "ai_pending": "పెండింగ్‌లో ఉన్నాయి",
        "ai_current": "ప్రస్తుత విలువ:",
        "ai_doc_value": "పత్రం విలువ",
        "btn_accept_suggested": "పత్రం విలువను ఉపయోగించండి",
        "btn_keep_existing": "నా నమోదును ఉంచండి",
        "btn_save_manual": "స్వయంగా సవరించి సేవ్ చేయండి",
        "ph_custom_value": "కొత్త విలువను నమోదు చేయండి",
        "ai_no_suggestions": "పెండింగ్‌లో ఉన్న సవరణ సూచనలు ఏవీ లేవు.",
        "checklist_heading": "స్మార్ట్ డాక్యుమెంట్ చెక్‌లిస్ట్ & అప్‌లోడ్",
        "lbl_document": "పత్రం",
        "lbl_req": "అవసరం",
        "badge_mandatory": "తప్పనిసరి",
        "badge_optional": "ఐచ్ఛికం",
        "badge_uploaded": "అప్‌లోడ్ అయింది",
        "lbl_quality": "నాణ్యత",
        "lbl_conf": "విశ్వసనీయత",
        "lbl_view_extracted": "సేకరించిన ఫీల్డ్‌లను చూడండి",
        "lbl_uploaded_docs": "అప్‌లోడ్ చేసిన పత్రాలు",
        "lbl_no_docs": "ఇంకా పత్రాలు ఏవీ అప్‌లోడ్ చేయలేదు.",
        "lbl_remove": "తొలగించండి",
    },
    "hi": {
        "brand_tagline": "स्मार्ट सत्यापन। बेहतर आवेदन। शून्य टालने योग्य त्रुटियां।",
        "nav_home": "होम",
        "nav_services": "सेवाएं",
        "nav_how_it_works": "यह कैसे काम करता है",
        "nav_features": "विशेषताएं",
        "nav_about": "परिचय",
        "nav_dashboard": "डैशबोर्ड",
        "nav_admin": "एडमिन",
        "nav_login": "लॉगिन",
        "nav_register": "पंजीकरण",
        "nav_logout": "लॉगआउट",
        "cta_validate": "अपना आवेदन सत्यापित करें",
        "cta_explore": "सेवाएं देखें",
        "disclaimer_short": "यह केवल पूर्व-प्रस्तुति सत्यापन सहायक है। यह आधिकारिक सरकारी पोर्टल का विकल्प नहीं है।",
        "hero_title": "आवेदन जमा करने से पहले टालने योग्य त्रुटियां पकड़ें",
        "hero_subtitle": "सेवासेतु AI आपके दस्तावेज़ों को पढ़ता है, आपके दर्ज विवरणों से उनकी तुलना करता है, और हर अंतर को सरल भाषा में समझाता है।",
        "dashboard_welcome": "वापसी पर स्वागत है",
        "total_apps": "कुल आवेदन",
        "draft_apps": "ड्राफ्ट",
        "validated_apps": "सत्यापित आवेदन",
        "attention_apps": "ध्यान आवश्यक",
        "btn_new_app": "नया सत्यापन शुरू करें",
        "btn_revalidate": "पुनः सत्यापित करें",
        "btn_download_pdf": "PDF रिपोर्ट डाउनलोड करें",
        "btn_upload_doc": "दस्तावेज़ अपलोड करें",
        "assistant_title": "सेवासेतु AI सहायक",
        "assistant_placeholder": "त्रुटि क्यों आई या कौन सा दस्तावेज़ चाहिए, पूछें...",
        # Semantic Field Comparison Matrix
        "cmp_matrix_title": "सेमांटिक फ़ील्ड तुलना मैट्रिक्स",
        "cmp_col_type": "प्रकार",
        "cmp_col_canonical": "कैनोनिकल फ़ील्ड",
        "cmp_col_source_a": "स्रोत A (मूल लेबल)",
        "cmp_col_source_b": "स्रोत B (मूल लेबल)",
        "cmp_col_result": "परिणाम",
        "cmp_col_explanation": "व्याख्या",
        "cmp_empty": "सेमांटिक फ़ील्ड तुलना देखने के लिए दस्तावेज़ अपलोड करें और 'पुनः सत्यापित करें' पर क्लिक करें।",
        "cmp_source_form": "आवेदन फ़ॉर्म",
        # Validation Findings
        "val_findings_title": "सत्यापन निष्कर्ष (प्राथमिकता के अनुसार)",
        "val_col_severity": "गंभीरता",
        "val_col_status": "स्थिति",
        "val_col_issue": "समस्या",
        "val_col_action": "अनुशंसित कार्रवाई",
        "val_empty": "सत्यापन नियम चलाने के लिए 'पुनः सत्यापित करें' पर क्लिक करें।",
        "report_issues_title": "पहचानी गई समस्याएं और जांच",
        "report_cmp_title": "दस्तावेज़ तुलना",
        "report_cmp_empty": "इस सत्यापन सत्र में कोई दस्तावेज़ तुलना नहीं है।",
        # Badges
        "badge_manual_vs_doc": "फ़ॉर्म बनाम दस्तावेज़",
        "badge_doc_vs_doc": "दस्तावेज़ बनाम दस्तावेज़",
        "badge_banking": "बैंकिंग",
        "badge_match": "मेल खाता है",
        "badge_mismatch": "मेल नहीं खाता",
        "badge_review": "समीक्षा आवश्यक",
        "badge_unverified": "असत्यापित",
        "badge_valid": "मान्य",
        "badge_invalid": "अमान्य",
        "badge_missing": "अनुपलब्ध",
        "badge_warning": "चेतावनी",
        "badge_critical": "गंभीर",
        "badge_high": "उच्च",
        "badge_medium": "मध्यम",
        "badge_low": "निम्न",
        "badge_info": "जानकारी",
        # Service Catalog & Filter UI
        "catalog_title": "आवेदन सेवा सूची",
        "catalog_sub": "डायनामिक फ़ील्ड और नियमों के साथ पूर्व-प्रस्तुति सत्यापन शुरू करने के लिए कोई सेवा चुनें।",
        "search_placeholder": "सेवाएं खोजें (जैसे EAPCET, छात्रवृत्ति, आय)...",
        "all_categories": "सभी श्रेणियां",
        "btn_filter": "फ़िल्टर",
        "btn_reset": "रीसेट",
        "lbl_eligibility": "पात्रता:",
        "lbl_required_docs": "आवश्यक दस्तावेज़:",
        "lbl_none_configured": "कोई निर्धारित नहीं",
        "lbl_rules": "नियम",
        "btn_start_validation": "सत्यापन शुरू करें →",
        "btn_view_services": "सेवाएं देखें →",
        "catalog_empty": "आपके फ़िल्टर से कोई सेवा मेल नहीं खाई।",
        # AI Correction Assistant & OCR Review
        "ai_assistant_heading": "इंटेलिजेंट सुधार सहायक (AI Insights)",
        "ai_pending": "लंबित",
        "ai_current": "वर्तमान मान:",
        "ai_doc_value": "दस्तावेज़ मान",
        "btn_accept_suggested": "दस्तावेज़ मान का उपयोग करें",
        "btn_keep_existing": "मेरी प्रविष्टि रखें",
        "btn_save_manual": "मैन्युअल संपादन सहेजें",
        "ph_custom_value": "कस्टम मान दर्ज करें",
        "ai_no_suggestions": "कोई लंबित सुधार सुझाव नहीं है।",
        "checklist_heading": "स्मार्ट दस्तावेज़ चेकलिस्ट और अपलोड",
        "lbl_document": "दस्तावेज़",
        "lbl_req": "अनिवार्यता",
        "badge_mandatory": "अनिवार्य",
        "badge_optional": "वैकल्पिक",
        "badge_uploaded": "अपलोड किया गया",
        "lbl_quality": "गुणवत्ता",
        "lbl_conf": "विश्वास",
        "lbl_view_extracted": "निकाले गए फ़ील्ड देखें",
        "lbl_uploaded_docs": "अपलोड किए गए दस्तावेज़",
        "lbl_no_docs": "अभी तक कोई दस्तावेज़ अपलोड नहीं किया गया है।",
        "lbl_remove": "हटाएं",
    },
}

LANG_NAMES = {"en": "English", "te": "తెలుగు", "hi": "हिन्दी"}


def get_current_lang() -> str:
    lang = session.get("lang", "en")
    return lang if lang in ("en", "te", "hi") else "en"


def translate(key: str, lang: str | None = None, db_overrides: dict | None = None) -> str:
    lang = lang or get_current_lang()
    if db_overrides and key in db_overrides:
        return db_overrides[key]
    return DEFAULT_TRANSLATIONS.get(lang, {}).get(
        key, DEFAULT_TRANSLATIONS["en"].get(key, key)
    )


def translate_badge(value: str | None, lang: str | None = None) -> str:
    lang = lang or get_current_lang()
    if not value:
        return ""
    norm = str(value).lower().strip().replace(" ", "_")
    key = f"badge_{norm}"
    if key in DEFAULT_TRANSLATIONS.get(lang, {}):
        return DEFAULT_TRANSLATIONS[lang][key]
    return str(value).replace("_", " ").upper()


def _translate_reason_suffix(text: str, lang: str) -> str:
    """Translate standard comparison reason sentences into Telugu or Hindi."""
    if not text or lang == "en":
        return text

    m_sim = re.search(r"Possible spelling/initial variation \((\d+(?:\.\d+)?)% similar\)\. Please verify manually\.", text)
    if m_sim:
        pct = m_sim.group(1)
        if lang == "te":
            return f"అక్షరక్రమం/ఇనీషియల్ తేడా ఉండవచ్చు ({pct}% సారూప్యత). దయచేసి స్వయంగా పరిశీలించండి."
        return f"वर्तनी/इनिशियल में अंतर संभव है ({pct}% समानता)। कृपया मैन्युअल रूप से सत्यापित करें।"

    m_diff = re.search(r"Names differ significantly \((\d+(?:\.\d+)?)% similar\)\.", text)
    if m_diff:
        pct = m_diff.group(1)
        if lang == "te":
            return f"పేర్లు గణనీయంగా భిన్నంగా ఉన్నాయి ({pct}% సారూప్యత)."
        return f"नामों में काफी अंतर है ({pct}% समानता)।"

    m_dates = re.search(r"Dates differ \(([^)]+) vs ([^)]+)\)\.", text)
    if m_dates:
        a, b = m_dates.group(1), m_dates.group(2)
        if lang == "te":
            return f"తేదీలు భిన్నంగా ఉన్నాయి ({a} vs {b})."
        return f"तिथियां भिन्न हैं ({a} बनाम {b})।"

    m_gen = re.search(r"Values differ \((\d+(?:\.\d+)?)% similar\)\.", text)
    if m_gen:
        pct = m_gen.group(1)
        if lang == "te":
            return f"విలువలు భిన్నంగా ఉన్నాయి ({pct}% సారూప్యత)."
        return f"मान भिन्न हैं ({pct}% समानता)।"

    if "Values match after case, spacing, and punctuation normalization." in text:
        return (
            "కేస్, స్పేసింగ్ మరియు విరామ చిహ్నాల సాధారణీకరణ తర్వాత విలువలు సరిపోయాయి."
            if lang == "te"
            else "केस, स्पेसिंग और विराम चिह्नों के मानकीकरण के बाद मान मेल खाते हैं।"
        )
    if "Normalized dates match identically." in text:
        return (
            "సాధారణీకరించిన తేదీలు సరిగ్గా సరిపోయాయి."
            if lang == "te"
            else "मानकीकृत तिथियां पूरी तरह मेल खाती हैं।"
        )
    if "Normalized mobile numbers match." in text:
        return (
            "సాధారణీకరించిన మొబైల్ నంబర్లు సరిపోయాయి."
            if lang == "te"
            else "मानकीकृत मोबाइल नंबर मेल खाते हैं।"
        )
    if "Field label mapping is ambiguous" in text:
        return (
            "ఫీల్డ్ లేబుల్ మ్యాపింగ్ అస్పష్టంగా ఉంది. దయచేసి స్వయంగా సమీక్షించండి."
            if lang == "te"
            else "फ़ील्ड लेबल मैपिंग अस्पष्ट है। कृपया मैन्युअल रूप से समीक्षा करें।"
        )
    if "IFSC codes match." in text:
        return "IFSC కోడ్‌లు సరిపోయాయి." if lang == "te" else "IFSC कोड मेल खाते हैं।"
    if "IFSC codes differ." in text:
        return "IFSC కోడ్‌లు భిన్నంగా ఉన్నాయి." if lang == "te" else "IFSC कोड भिन्न हैं।"
    if "Normalized numeric values match." in text:
        return (
            "సాధారణీకరించిన సంఖ్యా విలువలు సరిపోయాయి."
            if lang == "te"
            else "मानकीकृत संख्यात्मक मान मेल खाते हैं।"
        )
    if "Numeric values differ." in text:
        return "సంఖ్యా విలువలు భిన్నంగా ఉన్నాయి." if lang == "te" else "संख्यात्मक मान भिन्न हैं।"
    return text


def translate_comparison(cmp_obj, lang: str | None = None) -> dict:
    """Return localized display strings for a FieldComparison object while preserving original labels/values."""
    lang = lang or get_current_lang()
    src_a_name = (
        translate("cmp_source_form", lang)
        if cmp_obj.source_a_name == "Application Form"
        else cmp_obj.source_a_name
    )
    if lang == "en":
        return {
            "source_a_name": src_a_name,
            "explanation": cmp_obj.explanation or "",
        }

    # Build localized explanation using the comparison metadata directly
    if cmp_obj.comparison_type == "doc_vs_doc":
        if lang == "te":
            head = (
                f"క్యానోనికల్ ఫీల్డ్ '{cmp_obj.canonical_key}' కోసం అప్‌లోడ్ చేసిన పత్రాల మధ్య విభేదం: "
                f"{cmp_obj.source_a_name} ({cmp_obj.source_a_label}: '{cmp_obj.source_a_value}') vs "
                f"{cmp_obj.source_b_name} ({cmp_obj.source_b_label}: '{cmp_obj.source_b_value}')."
            )
        else:
            head = (
                f"कैनोनिकल फ़ील्ड '{cmp_obj.canonical_key}' के लिए अपलोड किए गए दस्तावेज़ों में अंतर: "
                f"{cmp_obj.source_a_name} ({cmp_obj.source_a_label}: '{cmp_obj.source_a_value}') बनाम "
                f"{cmp_obj.source_b_name} ({cmp_obj.source_b_label}: '{cmp_obj.source_b_value}')।"
            )
    else:
        if lang == "te":
            head = (
                f"మీ దరఖాస్తులోని '{cmp_obj.source_a_label}' ను {cmp_obj.source_b_name} లోని '{cmp_obj.source_b_label}' తో పోల్చాము, "
                f"ఎందుకంటే రెండూ '{cmp_obj.canonical_key}' క్యానోనికల్ ఫీల్డ్‌కు మ్యాప్ అవుతాయి (alias v{cmp_obj.alias_version})."
            )
        else:
            head = (
                f"आपके आवेदन के '{cmp_obj.source_a_label}' की तुलना {cmp_obj.source_b_name} के '{cmp_obj.source_b_label}' से की गई, "
                f"क्योंकि दोनों कैनोनिकल फ़ील्ड '{cmp_obj.canonical_key}' से मैप होते हैं (alias v{cmp_obj.alias_version})।"
            )

    tail = _translate_reason_suffix(cmp_obj.explanation or "", lang)
    if tail == (cmp_obj.explanation or ""):
        tail = ""
    return {
        "source_a_name": src_a_name,
        "explanation": f"{head} {tail}".strip(),
    }


def translate_validation_result(r, lang: str | None = None) -> dict:
    """Return localized title, message, and recommended_action for a ValidationResult row."""
    lang = lang or get_current_lang()
    title = r.title or ""
    msg = r.message or ""
    action = r.recommended_action or ""
    if lang == "en":
        return {"title": title, "message": msg, "recommended_action": action}

    # --- Titles ---
    if title.startswith("Document Quality Alert: "):
        fname = title.replace("Document Quality Alert: ", "", 1)
        title = f"పత్రం నాణ్యత హెచ్చరిక: {fname}" if lang == "te" else f"दस्तावेज़ गुणवत्ता चेतावनी: {fname}"
    elif title.startswith("Valid Field: "):
        lbl = title.replace("Valid Field: ", "", 1)
        title = f"సరైన ఫీల్డ్: {lbl}" if lang == "te" else f"मान्य फ़ील्ड: {lbl}"
    elif title.startswith("Missing Required Field: "):
        lbl = title.replace("Missing Required Field: ", "", 1)
        title = f"తప్పనిసరి ఫీల్డ్ లోపించింది: {lbl}" if lang == "te" else f"आवश्यक फ़ील्ड अनुपलब्ध: {lbl}"
    elif title.startswith("Missing Mandatory Document: "):
        lbl = title.replace("Missing Mandatory Document: ", "", 1)
        title = f"తప్పనిసరి పత్రం లోపించింది: {lbl}" if lang == "te" else f"अनिवार्य दस्तावेज़ अनुपलब्ध: {lbl}"
    elif title.startswith("Optional Document: "):
        lbl = title.replace("Optional Document: ", "", 1)
        title = f"ఐచ్ఛిక పత్రం: {lbl}" if lang == "te" else f"वैकल्पिक दस्तावेज़: {lbl}"
    elif title.startswith("Validation Failed: "):
        lbl = title.replace("Validation Failed: ", "", 1)
        title = f"ధృవీకరణ విఫలమైంది: {lbl}" if lang == "te" else f"सत्यापन विफल: {lbl}"
    elif title.startswith("Format Valid: "):
        lbl = title.replace("Format Valid: ", "", 1)
        title = f"ఫార్మాట్ సరైనది: {lbl}" if lang == "te" else f"प्रारूप मान्य: {lbl}"
    elif title.endswith(" Needs Review"):
        lbl = title[:-len(" Needs Review")]
        title = f"{lbl} సమీక్ష అవసరం" if lang == "te" else f"{lbl} समीक्षा आवश्यक"
    elif title.endswith(" Mismatch"):
        lbl = title[:-len(" Mismatch")]
        title = f"{lbl} సరిపోలలేదు" if lang == "te" else f"{lbl} मेल नहीं खाता"
    elif title.startswith("Multi-Document Conflict: "):
        lbl = title.replace("Multi-Document Conflict: ", "", 1)
        title = f"బహుళ పత్రాల విభేదం: {lbl}" if lang == "te" else f"बहु-दस्तावेज़ अंतर: {lbl}"

    # --- Messages ---
    if "No embedded text layer found in PDF" in msg:
        msg = (
            "PDF లో టెక్స్ట్ లేయర్ కనుగొనబడలేదు (ఇది స్కాన్ చేసిన చిత్రం కావచ్చు). దయచేసి టెక్స్ట్-సెర్చబుల్ PDF లేదా స్పష్టమైన JPG/PNG స్కాన్ అప్‌లోడ్ చేయండి."
            if lang == "te"
            else "PDF में टेक्स्ट लेयर नहीं मिली (यह स्कैन की गई छवि हो सकती है)। कृपया टेक्स्ट-सर्च करने योग्य PDF या स्पष्ट JPG/PNG स्कैन अपलोड करें।"
        )
    elif "is blurry or difficult to read" in msg:
        msg = (
            "మీరు అప్‌లోడ్ చేసిన పత్రం మసకగా లేదా చదవడానికి కష్టంగా ఉంది. దయచేసి స్పష్టమైన కాపీని అప్‌లోడ్ చేయండి."
            if lang == "te"
            else "आपका अपलोड किया गया दस्तावेज़ धुंधला या पढ़ने में कठिन है। कृपया स्पष्ट संस्करण अपलोड करें।"
        )
    elif "is present and uses a valid calendar date." in msg:
        lbl = msg.split("'", 2)[1] if "'" in msg else ""
        msg = (
            f"'{lbl}' నమోదు చేయబడింది మరియు సరైన క్యాలెండర్ తేదీ ఫార్మాట్‌లో ఉంది."
            if lang == "te"
            else f"'{lbl}' दर्ज है और मान्य कैलेंडर तिथि प्रारूप में है।"
        )
    elif "is populated and passed format checks." in msg:
        lbl = msg.split("'", 2)[1] if "'" in msg else ""
        msg = (
            f"'{lbl}' నమోదు చేయబడింది మరియు ఫార్మాట్ తనిఖీల్లో ఉత్తీర్ణమైంది."
            if lang == "te"
            else f"'{lbl}' भरा गया है और प्रारूप जांच में पास हो गया है।"
        )
    elif "has not been uploaded yet." in msg:
        doc = msg.replace(" has not been uploaded yet.", "").strip()
        msg = f"{doc} ఇంకా అప్‌లోడ్ చేయబడలేదు." if lang == "te" else f"{doc} अभी तक अपलोड नहीं किया गया है।"
    elif msg.startswith("Application '") and " vs " in msg:
        m = re.match(r"Application '([^']*)' vs (.+?) '([^']*)' \(([^)]+)\)\.", msg)
        if m:
            va, doc_lbl, vb, res = m.groups()
            res_tr = translate_badge(res, lang)
            msg = (
                f"దరఖాస్తు '{va}' vs {doc_lbl} '{vb}' ({res_tr})."
                if lang == "te"
                else f"आवेदन '{va}' बनाम {doc_lbl} '{vb}' ({res_tr})।"
            )

    # --- Recommended Actions ---
    if action == "Upload a clearer, well-lit scan or text-searchable PDF.":
        action = (
            "స్పష్టమైన, మంచి వెలుతురు గల స్కాన్ లేదా టెక్స్ట్-సెర్చబుల్ PDF ను అప్‌లోడ్ చేయండి."
            if lang == "te"
            else "स्पष्ट, अच्छी रोशनी वाला स्कैन या टेक्स्ट-सर्च करने योग्य PDF अपलोड करें।"
        )
    elif action == "No action needed unless it differs from your supporting documents.":
        action = (
            "మీ సహాయక పత్రాలతో విభేదించకపోతే ఎటువంటి చర్య అవసరం లేదు."
            if lang == "te"
            else "यदि यह आपके सहायक दस्तावेज़ों से भिन्न नहीं है तो किसी कार्रवाई की आवश्यकता नहीं है।"
        )
    elif action == "No action required.":
        action = "ఎటువంటి చర్య అవసరం లేదు." if lang == "te" else "किसी कार्रवाई की आवश्यकता नहीं है।"
    elif action.startswith("Compare your original ") and " and confirm which value is correct." in action:
        m = re.match(r"Compare your original (.+?) with your application entry and confirm which value is correct\.", action)
        if m:
            doc_lbl = m.group(1)
            action = (
                f"మీ అసలు {doc_lbl} ను మీ దరఖాస్తు వివరాలతో పోల్చి, ఏ విలువ సరైనదో నిర్ధారించండి."
                if lang == "te"
                else f"अपने मूल {doc_lbl} की तुलना अपने आवेदन विवरण से करें और पुष्टि करें कि कौन सा मान सही है।"
            )
    elif action.startswith("Enter your ") and "accurately as shown on your official documents." in action:
        lbl = action.replace("Enter your ", "", 1).replace(" accurately as shown on your official documents.", "")
        action = (
            f"మీ అధికారిక పత్రాలలో ఉన్న విధంగా {lbl} ను సరిగ్గా నమోదు చేయండి."
            if lang == "te"
            else f"अपने आधिकारिक दस्तावेज़ों के अनुसार {lbl} सही-सही दर्ज करें।"
        )
    elif action.startswith("Upload a clear "):
        action = (
            "స్పష్టమైన పత్రం కాపీని అప్‌లోడ్ చేయండి."
            if lang == "te"
            else "दस्तावेज़ की स्पष्ट प्रति अपलोड करें।"
        )

    return {"title": title, "message": msg, "recommended_action": action}


CATEGORY_TRANSLATIONS = {
    "certificates": {
        "te": ("ప్రభుత్వ ధృవీకరణ పత్రాలు", "ఆదాయం, కులం, నివాస, జనన ధృవీకరణ పత్రాలు మరియు రేషన్ కార్డులు."),
        "hi": ("सरकारी प्रमाण पत्र", "आय, जाति, समुदाय, निवास, जन्म प्रमाण पत्र और राशन कार्ड।"),
    },
    "entrance-exams": {
        "te": ("ప్రవేశ పరీక్షలు", "AP EAPCET/EAMCET, JEE Main, NEET UG, CUET, ECET, ICET మరియు PGECET."),
        "hi": ("प्रवेश परीक्षाएं", "AP EAPCET/EAMCET, JEE Main, NEET UG, CUET, ECET, ICET और PGECET।"),
    },
    "scholarships": {
        "te": ("స్కాలర్‌షిప్‌లు & విద్య", "జాతీయ/రాష్ట్ర స్కాలర్‌షిప్‌లు, ఫీజు రీయింబర్స్‌మెంట్ మరియు కళాశాల ప్రవేశాలు."),
        "hi": ("छात्रवृत्ति और शिक्षा", "राष्ट्रीय/राज्य छात्रवृत्ति, शुल्क प्रतिपूर्ति, कॉलेज और विश्वविद्यालय प्रवेश।"),
    },
    "recruitment": {
        "te": ("నియామకాలు & ఉపాధి", "UPSC, SSC, రైల్వే, బ్యాంకింగ్, రాష్ట్ర PSC, పోలీసు మరియు ఉపాధ్యాయ నియామకాలు."),
        "hi": ("भर्ती और रोजगार", "UPSC, SSC, रेलवे, बैंकिंग, राज्य PSC, पुलिस और शिक्षण भर्ती।"),
    },
    "banking": {
        "te": ("బ్యాంకింగ్ & ఆర్థిక వివరాలు", "ఖాతా సంఖ్య, IFSC, పాస్‌బుక్ పేరు ధృవీకరణ మరియు DBT తనిఖీలు."),
        "hi": ("बैंकिंग और वित्तीय विवरण", "खाता संख्या, IFSC, पासबुक धारक सत्यापन और DBT तत्परता जांच।"),
    },
    "welfare": {
        "te": ("సంక్షేమ & ప్రజా సేవలు", "పెన్షన్ దరఖాస్తులు, గృహనిర్మాణ పథకాలు, ఉపాధి నమోదు మరియు సంక్షేమ పథకాలు."),
        "hi": ("कल्याण और लोक सेवाएं", "पेंशन आवेदन, आवास योजनाएं, रोजगार पंजीकरण और कल्याण योजनाएं।"),
    },
}

SERVICE_TRANSLATIONS = {
    "ap-eapcet": {
        "te": (
            "AP EAPCET / EAMCET",
            "ఇంజనీరింగ్, అగ్రికల్చర్ & ఫార్మసీ ప్రవేశ పరీక్ష సమర్పణకు ముందు తనిఖీ.",
            "పరీక్ష సంవత్సరానికి కనీసం 16 సంవత్సరాల వయస్సు మరియు 10+2 పూర్తి/చదువుతూ ఉండాలి.",
        ),
        "hi": (
            "AP EAPCET / EAMCET",
            "इंजीनियरिंग, कृषि और फार्मेसी प्रवेश परीक्षा की पूर्व-प्रस्तुति जांच।",
            "आवेदक की आयु कम से कम 16 वर्ष होनी चाहिए और 10+2 उत्तीर्ण/अध्ययनरत होना चाहिए।",
        ),
    },
    "jee-main": {
        "te": (
            "JEE Main",
            "జాతీయ ఇంజనీరింగ్ ప్రవేశ దరఖాస్తు ధృవీకరణ & పత్రాల పోలిక.",
            "12వ తరగతి లేదా తత్సమాన పరీక్ష ఉత్తీర్ణులై లేదా చదువుతూ ఉండాలి.",
        ),
        "hi": (
            "JEE Main",
            "राष्ट्रीय इंजीनियरिंग प्रवेश आवेदन सत्यापन और दस्तावेज़ क्रॉस-चेक।",
            "कक्षा 12 या समकक्ष परीक्षा उत्तीर्ण या उपस्थित।",
        ),
    },
    "neet-ug": {
        "te": (
            "NEET UG",
            "వయస్సు మరియు పత్రాల తనిఖీతో వైద్య ప్రవేశ సమర్పణకు ముందు ధృవీకరణ.",
            "కనీస వయస్సు 17 సంవత్సరాలు.",
        ),
        "hi": (
            "NEET UG",
            "आयु और दस्तावेज़ जांच के साथ मेडिकल प्रवेश पूर्व-प्रस्तुति सत्यापन।",
            "न्यूनतम आयु 17 वर्ष।",
        ),
    },
    "income-certificate": {
        "te": (
            "ఆదాయ ధృవీకరణ పత్రం",
            "రాష్ట్ర రెవెన్యూ ఆదాయ ధృవీకరణ పత్రం దరఖాస్తు ధృవీకరణ.",
            "అధికారిక కుటుంబ ఆదాయ ధృవీకరణ పత్రం కోరే పౌరులకు అందుబాటులో ఉంది.",
        ),
        "hi": (
            "आय प्रमाण पत्र",
            "राज्य राजस्व आय प्रमाण पत्र आवेदन सत्यापन।",
            "आधिकारिक पारिवारिक आय प्रमाणन चाहने वाले निवासियों के लिए खुला।",
        ),
    },
    "caste-certificate": {
        "te": (
            "కుల / సముదాయ ధృవీకరణ పత్రం",
            "కుల మరియు సముదాయ ధృవీకరణ పత్రం కోసం సమర్పణకు ముందు తనిఖీ.",
            "కుల/సముదాయ ధృవీకరణ కోరే పౌరులకు వర్తిస్తుంది.",
        ),
        "hi": (
            "जाति / समुदाय प्रमाण पत्र",
            "जाति और समुदाय प्रमाण पत्र अनुरोधों के लिए पूर्व-प्रस्तुति जांच।",
            "जाति/समुदाय सत्यापन का अनुरोध करने वाले नागरिकों के लिए लागू।",
        ),
    },
    "post-matric-scholarship": {
        "te": (
            "పోస్ట్-మెట్రిక్ స్కాలర్‌షిప్",
            "ఆదాయం, కళాశాల మరియు DBT బ్యాంక్ తనిఖీలతో స్కాలర్‌షిప్ ధృవీకరణ.",
            "వార్షిక కుటుంబ ఆదాయ పరిమితి వర్తిస్తుంది (డెమో నియమం: <= INR 2,50,000).",
        ),
        "hi": (
            "पोस्ट-मैट्रिक छात्रवृत्ति",
            "आय, संस्थान और DBT बैंक जांच के साथ छात्रवृत्ति सत्यापन।",
            "योजना के नियमों के अनुसार वार्षिक पारिवारिक आय सीमा लागू (डेमो नियम: <= INR 2,50,000)।",
        ),
    },
    "dbt-bank-verification": {
        "te": (
            "DBT బ్యాంకింగ్ వివరాల తనిఖీ",
            "బ్యాంక్ ఖాతా ఫార్మాట్, IFSC మరియు పాస్‌బుక్ పేరు సరిపోలికను ధృవీకరించండి.",
            "ఫార్మాట్ మరియు పత్రాల పోలిక మాత్రమే. ప్రత్యక్ష బ్యాంక్ ధృవీకరణకు అధికారిక API అవసరం.",
        ),
        "hi": (
            "DBT बैंकिंग विवरण जांच",
            "बैंक खाता प्रारूप, IFSC और पासबुक धारक नाम की एकरूपता सत्यापित करें।",
            "केवल प्रारूप और दस्तावेज़ तुलना। लाइव बैंक स्वामित्व सत्यापन के लिए अधिकृत बैंकिंग API आवश्यक है।",
        ),
    },
    "ssc-cgl": {
        "te": (
            "SSC / ప్రభుత్వ నియామకం",
            "పేరు, పుట్టిన తేదీ, వయస్సు అర్హత మరియు పత్రాల కోసం నియామక దరఖాస్తు తనిఖీ.",
            "సాధారణ వయస్సు పరిమితి 18–32 సంవత్సరాలు (అడ్మిన్ ద్వారా మార్చవచ్చు).",
        ),
        "hi": (
            "SSC / सरकारी भर्ती",
            "नाम, जन्म तिथि, आयु पात्रता और प्रमाण पत्रों के लिए भर्ती आवेदन जांच।",
            "सामान्य आयु सीमा 18–32 वर्ष (एडमिन द्वारा कॉन्फ़िगर करने योग्य)।",
        ),
    },
    "pension-scheme": {
        "te": (
            "సామాజిక భద్రతా పెన్షన్",
            "వయస్సు మరియు బ్యాంక్ DBT ధృవీకరణతో సంక్షేమ పెన్షన్ తనిఖీ.",
            "డెమో నియమం: దరఖాస్తుదారు వయస్సు 60+ సంవత్సరాలు ఉండాలి.",
        ),
        "hi": (
            "सामाजिक सुरक्षा पेंशन",
            "आयु और बैंक DBT सत्यापन के साथ कल्याण पेंशन पूर्व-प्रस्तुति जांच।",
            "डेमो नियम: आवेदक की आयु 60+ वर्ष होनी चाहिए।",
        ),
    },
}

DOC_NAME_TRANSLATIONS = {
    "ssc_memo": {"te": "SSC మార్కుల మెమో", "hi": "SSC अंक पत्र"},
    "birth_cert": {"te": "జనన ధృవీకరణ పత్రం", "hi": "जन्म प्रमाण पत्र"},
    "caste_cert": {"te": "కుల / వర్గ ధృవీకరణ పత్రం", "hi": "जाति / श्रेणी प्रमाण पत्र"},
    "income_cert": {"te": "ఆదాయ ధృవీకరణ పత్రం", "hi": "आय प्रमाण पत्र"},
    "income_proof": {"te": "ఆదాయ ఆధారం / జీతం స్లిప్", "hi": "आय प्रमाण / वेतन पर्ची"},
    "bank_passbook": {"te": "బ్యాంక్ పాస్‌బుక్ / స్టేట్‌మెంట్", "hi": "बैंक पासबुक / विवरण"},
    "id_proof": {"te": "గుర్తింపు పత్రం (డెమో)", "hi": "पहचान प्रमाण (डेमो)"},
}


def translate_category(cat, lang: str | None = None) -> dict:
    lang = lang or get_current_lang()
    if lang in ("te", "hi") and cat.slug in CATEGORY_TRANSLATIONS:
        name, desc = CATEGORY_TRANSLATIONS[cat.slug][lang]
        return {"name": name, "description": desc}
    return {"name": cat.name, "description": cat.description or ""}


def translate_service(svc, lang: str | None = None) -> dict:
    lang = lang or get_current_lang()
    if lang in ("te", "hi") and svc.slug in SERVICE_TRANSLATIONS:
        name, short_desc, elig = SERVICE_TRANSLATIONS[svc.slug][lang]
        return {"name": name, "short_description": short_desc, "eligibility_summary": elig}
    return {
        "name": svc.name,
        "short_description": svc.short_description,
        "eligibility_summary": svc.eligibility_summary or "",
    }


def translate_doc_name(doc_req, lang: str | None = None) -> str:
    lang = lang or get_current_lang()
    if lang in ("te", "hi") and doc_req.doc_type in DOC_NAME_TRANSLATIONS:
        return DOC_NAME_TRANSLATIONS[doc_req.doc_type][lang]
    return doc_req.display_name


FIELD_NAME_TRANSLATIONS = {
    "full_name": {"en": "Full Name", "te": "పూర్తి పేరు", "hi": "पूरा नाम"},
    "father_name": {"en": "Father's Name", "te": "తండ్రి పేరు", "hi": "पिता का नाम"},
    "dob": {"en": "Date of Birth", "te": "పుట్టిన తేదీ", "hi": "जन्म तिथि"},
    "gender": {"en": "Gender", "te": "లింగం", "hi": "लिंग"},
    "mobile": {"en": "Mobile Number", "te": "మొబైల్ నంబర్", "hi": "मोबाइल नंबर"},
    "email": {"en": "Email Address", "te": "ఇమెయిల్ చిరునామా", "hi": "ईमेल पता"},
    "address": {"en": "Address", "te": "చిరునామా", "hi": "पता"},
    "pin_code": {"en": "PIN Code", "te": "పిన్ కోడ్", "hi": "पिन कोड"},
    "category": {"en": "Category", "te": "వర్గం", "hi": "श्रेणी"},
    "institution_name": {"en": "Institution Name", "te": "సంస్థ పేరు", "hi": "संस्थान का नाम"},
    "annual_income": {"en": "Annual Income", "te": "వార్షిక ఆదాయం", "hi": "वार्षिक आय"},
    "account_holder_name": {"en": "Account Holder Name", "te": "ఖాతాదారుని పేరు", "hi": "खाताधारक का नाम"},
    "account_number": {"en": "Account Number", "te": "ఖాతా సంఖ్య", "hi": "खाता संख्या"},
    "ifsc_code": {"en": "IFSC Code", "te": "IFSC కోడ్", "hi": "IFSC कोड"},
    "bank_name": {"en": "Bank Name", "te": "బ్యాంక్ పేరు", "hi": "बैंक का नाम"},
}


def translate_suggestion(s, lang: str | None = None) -> dict:
    """Return simple, jargon-free explanation & title in English, Telugu, or Hindi."""
    lang = lang or get_current_lang()
    fk = s.field_key or ""
    field_info = FIELD_NAME_TRANSLATIONS.get(fk, {})
    field_lbl = field_info.get(lang) or fk.replace("_", " ").title()
    doc_name = s.source_document or (
        "document" if lang == "en" else ("పత్రం" if lang == "te" else "दस्तावेज़")
    )
    is_review = "review" in (s.error_type or "")

    if lang == "te":
        title = f"{field_lbl} — {'దయచేసి సరిచూసుకోండి' if is_review else 'సరిపోలలేదు'}"
        msg = (
            f"మీరు నమోదు చేసిన {field_lbl} మీ {doc_name} లోని విలువతో కొంచెం భిన్నంగా ఉంది. దయచేసి ఏది సరైనదో నిర్ధారించండి."
            if is_review
            else f"మీరు నమోదు చేసిన {field_lbl} మీ {doc_name} లోని విలువతో సరిపోలడం లేదు."
        )
        return {"title": title, "reason": msg}

    if lang == "hi":
        title = f"{field_lbl} — {'कृपया जांचें' if is_review else 'मेल नहीं खाता'}"
        msg = (
            f"आपके द्वारा दर्ज किया गया {field_lbl} आपके {doc_name} में पाए गए मान से थोड़ा अलग है। कृपया पुष्टि करें कि कौन सा सही है।"
            if is_review
            else f"आपके द्वारा दर्ज किया गया {field_lbl} आपके {doc_name} में पाए गए मान से मेल नहीं खाता।"
        )
        return {"title": title, "reason": msg}

    # English (jargon-free!)
    title = f"{field_lbl} — {'Please Review' if is_review else 'Mismatch'}"
    msg = (
        f"The {field_lbl} you entered looks slightly different from the one found in your {doc_name}. Please check which one is correct."
        if is_review
        else f"The {field_lbl} you entered does not match the one found in your {doc_name}."
    )
    return {"title": title, "reason": msg}
