"""Explainable AI Assistance Module (multilingual EN/TE/HI).

Provides plain-language answers using deterministic rules & predefined explanations.
Optionally integrates with an external LLM API when configured, but NEVER depends on it.
"""


KNOWLEDGE_RESPONSES = {
    "en": {
        "dob": "Date of Birth mismatches are critical because authorities use your Birth Certificate or Class 10 Memo as the primary age proof. Check the exact date format (YYYY-MM-DD vs DD-MM-YYYY) and confirm which record is officially accurate.",
        "name": "Name mismatches often happen due to initials (e.g., 'Sree Hasini' vs 'Sree Hasini R'), extra spaces, or spelling differences. Verify against your official certificate before deciding whether to accept a suggestion or keep your entry.",
        "ifsc": "An IFSC code must be 11 characters: 4 letters for the bank, the digit '0' in the 5th position, and 6 alphanumeric characters for the branch (e.g., SBIN0001234). Note: format checking does not confirm live account status.",
        "bank": "SevaSetu AI checks account number format (9–18 digits), IFSC syntax, and compares the Account Holder Name against your uploaded passbook. Account numbers are masked and we never ask for PIN, OTP, CVV, or passwords.",
        "blur": "If a document is flagged as blurry or low resolution, retake the photo in bright lighting with a steady camera so all text edges are sharp, then re-upload.",
        "missing": "Check the Smart Document Checklist on your application page. Mandatory documents are marked with a red badge and must be uploaded before you can reach a high readiness score.",
        "score": "Your Readiness Score starts at 100 and deducts points transparently for missing fields, failed rules, missing mandatory documents, poor document quality, and cross-document mismatches. Unverifiable external checks carry zero penalty.",
        "default": "SevaSetu AI checks your application in four steps: field rules, document quality & OCR extraction, semantic cross-verification across documents, and transparent readiness scoring. Ask me about 'name mismatch', 'date of birth', 'IFSC', 'blurry document', 'missing document', or 'readiness score'.",
    },
    "te": {
        "dob": "పుట్టిన తేదీ తేడాలు చాలా ముఖ్యమైనవి. మీ SSC మెమో లేదా జనన ధృవీకరణ పత్రంలోని తేదీతో పోల్చి సరైన తేదీని నిర్ధారించండి.",
        "name": "ఇనీషియల్స్ లేదా స్పెల్లింగ్ తేడాల వల్ల పేరు సరిపోలకపోవచ్చు. మీ అధికారిక పత్రాన్ని చూసి సరిచేయండి.",
        "ifsc": "IFSC కోడ్ 11 అక్షరాలు ఉండాలి (ఉదా: SBIN0001234). 5వ స్థానం '0' ఉండాలి.",
        "bank": "మేము ఖాతా సంఖ్య ఫార్మాట్, IFSC, మరియు పాస్‌బుక్ పేరును మాత్రమే తనిఖీ చేస్తాము. మేము ఎప్పుడూ PIN, OTP లేదా CVV అడగము.",
        "blur": "పత్రం మసకగా ఉంటే, మంచి వెలుతురులో స్పష్టంగా ఫోటో తీసి మళ్లీ అప్‌లోడ్ చేయండి.",
        "missing": "మీ దరఖాస్తు పేజీలోని డాక్యుమెంట్ చెక్‌లిస్ట్‌ను చూడండి. తప్పనిసరి పత్రాలను అప్‌లోడ్ చేయండి.",
        "score": "రెడీనెస్ స్కోర్ 100 నుండి ప్రారంభమవుతుంది. లోపాల ఆధారంగా పాయింట్లు తగ్గించబడతాయి.",
        "default": "సేవాసేతు AI మీ దరఖాస్తులోని లోపాలను గుర్తించి సరళంగా వివరిస్తుంది. 'పేరు', 'పుట్టిన తేదీ', 'IFSC', 'మసక పత్రం', లేదా 'స్కోర్' గురించి అడగండి.",
    },
    "hi": {
        "dob": "जन्म तिथि में अंतर महत्वपूर्ण है। कृपया अपने जन्म प्रमाण पत्र या कक्षा 10 की मार्कशीट से सही तिथि की पुष्टि करें।",
        "name": "नाम में अंतर अक्सर इनिशियल या वर्तनी की गलती से होता है। आधिकारिक दस्तावेज़ से मिलान करके निर्णय लें।",
        "ifsc": "IFSC कोड 11 अक्षरों का होता है (जैसे SBIN0001234), जिसमें 5वां अक्षर '0' होता है।",
        "bank": "हम केवल खाता संख्या प्रारूप, IFSC और पासबुक नाम का मिलान करते हैं। हम कभी PIN, OTP या CVV नहीं मांगते।",
        "blur": "यदि दस्तावेज़ धुंधला है, तो अच्छी रोशनी में स्पष्ट फोटो लेकर पुनः अपलोड करें।",
        "missing": "अपनी एप्लिकेशन पेज पर डॉक्यूमेंट चेकलिस्ट देखें और सभी अनिवार्य दस्तावेज़ अपलोड करें।",
        "score": "रेडिनेस स्कोर 100 से शुरू होता है और त्रुटियों व अधूरे दस्तावेज़ों के आधार पर पारदर्शी रूप से कटता है।",
        "default": "सेवासेतु AI आपके आवेदन की जांच करता है और हर त्रुटि समझाता है। आप 'नाम', 'जन्म तिथि', 'IFSC', 'धुंधला दस्तावेज़' या 'स्कोर' के बारे में पूछ सकते हैं।",
    },
}


def answer_assistant_question(question: str, lang: str = "en", context: dict | None = None) -> dict:
    """Return an explainable answer using deterministic rule-based knowledge (LLM-free fallback)."""
    q = (question or "").lower().strip()
    bank = KNOWLEDGE_RESPONSES.get(lang, KNOWLEDGE_RESPONSES["en"])

    if any(w in q for w in ("dob", "birth", "date", "age", "పుట్టిన", "जन्म")):
        reply = bank["dob"]
        topic = "date_of_birth"
    elif any(w in q for w in ("name", "initial", "spell", "పేరు", "नाम")):
        reply = bank["name"]
        topic = "applicant_name"
    elif any(w in q for w in ("ifsc",)):
        reply = bank["ifsc"]
        topic = "ifsc_code"
    elif any(w in q for w in ("bank", "account", "passbook", "dbt", "బ్యాంక్", "बैंक")):
        reply = bank["bank"]
        topic = "banking"
    elif any(w in q for w in ("blur", "unreadable", "quality", "clear", "మసక", "धुंधला")):
        reply = bank["blur"]
        topic = "document_quality"
    elif any(w in q for w in ("missing", "document", "upload", "checklist", "పత్రం", "दस्तावेज़")):
        reply = bank["missing"]
        topic = "missing_documents"
    elif any(w in q for w in ("score", "readiness", "points", "స్కోర్", "स्कोर")):
        reply = bank["score"]
        topic = "readiness_score"
    else:
        reply = bank["default"]
        topic = "general"

    # Enrich with live application context if provided
    if context and context.get("readiness_score") is not None and topic in ("readiness_score", "general"):
        reply += f" (Current application readiness score: {context['readiness_score']}/100.)"

    return {
        "answer": reply,
        "topic": topic,
        "engine": "deterministic-rule-assistant",
        "language": lang,
        "note": "Generated using SevaSetu AI built-in explainable knowledge base (no paid external AI required).",
    }
