"""Idempotent database seeder for synthetic citizens, fiduciaries, 7-yr notices, purposes, and audit baseline."""
from __future__ import annotations

import uuid
from datetime import datetime, timedelta, timezone

from argon2 import PasswordHasher
from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.core.security import (
    compute_audit_event_hash,
    compute_phone_hmac,
    sha256_hex,
    canonical_json_bytes,
    sign_ed25519_payload,
)
from app.db.models import (
    AdminOperator,
    AuditEvent,
    AuditHashRoot,
    ConsentNotice,
    ConsentPurpose,
    ConsentReceipt,
    Fiduciary,
    User,
    UserConsent,
    WebhookKeyState,
)


AARAV_ID = "11111111-1111-4111-8111-111111111111"
PRIYA_ID = "11111111-1111-4111-8111-111111111112"

FIDUCIARY_IDS = {
    "reliance": "22222222-2222-4222-8222-222222222201",
    "best": "22222222-2222-4222-8222-222222222202",
    "tata": "22222222-2222-4222-8222-222222222203",
}

PURPOSE_SPECS = [
    {
        "purpose_id": "33333333-3333-4333-8333-333333333301",
        "notice_version_id": "44444444-4444-4444-8444-444444444401",
        "fiduciary_slug": "reliance",
        "purpose_code": "JIO_TELECOM_KYC",
        "data_types": ["SIM Subscriber Token", "Verification Timestamp", "Billing Account Ref"],
        "processing_basis": "LEGITIMATE_USE",
        "legitimate_use_subground": "SEC_7E_LEGAL_DUTY",
        "service_criticality": "ESSENTIAL_FOR_SERVICE",
        "retention_constraint": "STATUTORY_RETENTION_HOLD",
        "is_mandatory": True,
        "risk_level": "LOW",
        "legal_hold_reason": "DPDP Sec 8(7) statutory retention + DoT Telecom Subscriber Verification record.",
        "legal_hold_basis": "DPDP Act Sec 8(7) / Indian Telegraph & DoT Licensing Directions (18-month minimum after SIM closure)",
        "hold_days": 540,
        "initial_consent": "GRANTED",
        "initial_processing": "ACTIVE",
        "initial_deletion": "BLOCKED_BY_LEGAL_HOLD",
        "initial_retention": "FIDUCIARY_LEGAL_HOLD",
        "title": {
            "en": "Jio Telecom SIM & KYC Verification",
            "hi": "जियो टेलीकॉम सिम और केवाईसी सत्यापन",
            "mr": "जिओ टेलिकॉम सिम आणि केवायसी पडताळणी",
        },
        "bullets": {
            "en": [
                "Required by telecom licensing law to keep your mobile connection active.",
                "Stored strictly as verification reference metadata in this Consent Manager (no raw Aadhaar/PAN stored here).",
                "Deletion is restricted during active statutory legal hold periods.",
            ],
            "hi": [
                "आपके मोबाइल कनेक्शन को सक्रिय रखने के लिए दूरसंचार लाइसेंसिंग कानून के तहत अनिवार्य।",
                "इस सहमति प्रबंधक में केवल संदर्भ मेटाडेटा संग्रहीत है (कोई मूल आधार/पैन नहीं)।",
                "कानूनी प्रतिधारण अवधि समाप्त होने से पहले इसे हटाया नहीं जा सकता।",
            ],
            "mr": [
                "तुमचे मोबाइल कनेक्शन सुरू ठेवण्यासाठी दूरसंचार कायद्यानुसार हे आवश्यक आहे.",
                "येथे कोणताही मूळ आधार किंवा पॅन क्रमांक साठवला जात नाही; फक्त संदर्भ नोंद ठेवली जाते.",
                "कायदेशीर मुदत संपेपर्यंत ही माहिती हटवता येत नाही.",
            ],
        },
        "consequence": {
            "en": "Cannot be withdrawn via optional consent toggle because telecom law mandates verification while line is active.",
            "hi": "लाइन सक्रिय रहने तक वैकल्पिक सहमति टॉगल द्वारा इसे वापस नहीं लिया जा सकता।",
            "mr": "सिम सुरू असेपर्यंत वैकल्पिक संमतीप्रमाणे हे बंद करता येत नाही.",
        },
    },
    {
        "purpose_id": "33333333-3333-4333-8333-333333333302",
        "notice_version_id": "44444444-4444-4444-8444-444444444402",
        "fiduciary_slug": "reliance",
        "purpose_code": "RELIANCE_RETAIL_LOYALTY",
        "data_types": ["Purchase Category Tags", "Lifestyle Preference Segments", "Cross-Brand Promotional ID"],
        "processing_basis": "CONSENT",
        "legitimate_use_subground": "NONE",
        "service_criticality": "OPTIONAL",
        "retention_constraint": "NONE_BEYOND_RULE4_AUDIT",
        "is_mandatory": False,
        "risk_level": "HIGH",
        "legal_hold_reason": None,
        "legal_hold_basis": None,
        "hold_days": None,
        "initial_consent": "GRANTED",
        "initial_processing": "ACTIVE",
        "initial_deletion": "NONE",
        "initial_retention": "STATUTORY_AUDIT_7YR",
        "title": {
            "en": "Reliance Retail Loyalty Profiling & Personalized Ads",
            "hi": "रिलायंस रिटेल लॉयल्टी प्रोफाइलिंग और व्यक्तिगत विज्ञापन",
            "mr": "रिलायन्स रिटेल लॉयल्टी प्रोफाइलिंग आणि वैयक्तिक जाहिराती",
        },
        "bullets": {
            "en": [
                "Tracks your retail shopping categories across Reliance Retail & partner coupons for ad targeting.",
                "High Risk Flag: Includes cross-channel behavioral profiling and third-party ad segments.",
                "Completely optional — withdrawing stops promotional profiling immediately without impacting your SIM or billing.",
            ],
            "hi": [
                "विज्ञापनों और कूपन के लिए रिलायंस रिटेल पर आपकी खरीदारी की श्रेणियों का विश्लेषण करता है।",
                "उच्च जोखिम चेतावनी: इसमें क्रॉस-चैनल व्यवहार प्रोफाइलिंग और भागीदार विज्ञापन शामिल हैं।",
                "पूरी तरह वैकल्पिक — इसे वापस लेने से आपका सिम या बिलिंग सेवा प्रभावित नहीं होगी।",
            ],
            "mr": [
                "जाहिराती आणि ऑफर्ससाठी तुमच्या खरेदीच्या सवयींचे विश्लेषण केले जाते.",
                "उच्च जोखीम सूचना: यात क्रॉस-चॅनेल प्रोफाइलिंग आणि जाहिरात विभागांचा समावेश आहे.",
                "पूर्णपणे ऐच्छिक — हे बंद केल्यास तुमच्या सिम किंवा बिलिंग सेवेवर परिणाम होणार नाही.",
            ],
        },
        "consequence": {
            "en": "Targeted retail ads stop; core Jio mobile and retail checkout continue normally.",
            "hi": "लक्षित रिटेल विज्ञापन बंद हो जाएंगे; जियो मोबाइल और खरीदारी सामान्य रूप से जारी रहेगी।",
            "mr": "वैयक्तिक जाहिराती थांबतील; तुमची जिओ सेवा व खरेदी नेहमीप्रमाणे सुरू राहील.",
        },
    },
    {
        "purpose_id": "33333333-3333-4333-8333-333333333303",
        "notice_version_id": "44444444-4444-4444-8444-444444444403",
        "fiduciary_slug": "reliance",
        "purpose_code": "RELIANCE_PARTNER_SMS",
        "data_types": ["Marketing Channel Segment", "Partner Offer Eligibility Token"],
        "processing_basis": "CONSENT",
        "legitimate_use_subground": "NONE",
        "service_criticality": "OPTIONAL",
        "retention_constraint": "NONE_BEYOND_RULE4_AUDIT",
        "is_mandatory": False,
        "risk_level": "HIGH",
        "legal_hold_reason": None,
        "legal_hold_basis": None,
        "hold_days": None,
        "initial_consent": "NOT_GRANTED",
        "initial_processing": "NOT_STARTED",
        "initial_deletion": "NONE",
        "initial_retention": "STATUTORY_AUDIT_7YR",
        "title": {
            "en": "Partner Telemarketing & Third-Party Promotional SMS",
            "hi": "पार्टनर टेलीमार्केटिंग और तृतीय-पक्ष प्रचार एसएमएस",
            "mr": "भागीदार टेलिमार्केटिंग आणि तृतीय-पक्ष प्रचार एसएमएस",
        },
        "bullets": {
            "en": [
                "Would share masked promotional segments with partnered lenders and retail merchants.",
                "Currently off (`NOT_GRANTED`) — you can explicitly mark `Deny Consent` to log formal non-consent.",
                "High Risk Flag: External partner promotional sharing carries broad re-contact risk.",
            ],
            "hi": [
                "भागीदार कंपनियों के साथ प्रचार संदेशों के लिए सेगमेंट साझा करने का अनुरोध।",
                "वर्तमान में बंद है — आप औपचारिक अस्वीकृति (`Deny Consent`) भी दर्ज कर सकते हैं।",
                "उच्च जोखिम चेतावनी: बाहरी भागीदारों से अधिक प्रचार कॉल/संदेश आ सकते हैं।",
            ],
            "mr": [
                "भागीदार कंपन्यांना जाहिरात संदेश पाठवण्यासाठी सेगमेंट शेअर करण्याची परवानगी.",
                "सध्या बंद आहे — तुम्ही औपचारिक नकार (`Deny Consent`) देखील नोंदवू शकता.",
                "उच्च जोखीम सूचना: बाह्य भागीदारांकडून प्रचार संदेश येऊ शकतात.",
            ],
        },
        "consequence": {
            "en": "No third-party promotional SMS or partner campaign messages will be triggered.",
            "hi": "कोई तृतीय-पक्ष प्रचार एसएमएस नहीं भेजा जाएगा।",
            "mr": "कोणतेही बाह्य जाहिरात एसएमएस पाठवले जाणार नाहीत.",
        },
    },
    {
        "purpose_id": "33333333-3333-4333-8333-333333333304",
        "notice_version_id": "44444444-4444-4444-8444-444444444404",
        "fiduciary_slug": "best",
        "purpose_code": "BEST_ELECTRICITY_BILLING",
        "data_types": ["Meter Consumer Reference", "Monthly Tariff Band", "GST Invoice Metadata"],
        "processing_basis": "LEGITIMATE_USE",
        "legitimate_use_subground": "SEC_7E_LEGAL_DUTY",
        "service_criticality": "ESSENTIAL_FOR_SERVICE",
        "retention_constraint": "STATUTORY_RETENTION_HOLD",
        "is_mandatory": True,
        "risk_level": "LOW",
        "legal_hold_reason": "Electricity Act tariff billing & MERC statutory financial ledger audit retention (7 years).",
        "legal_hold_basis": "DPDP Act Sec 8(7) + Maharashtra Electricity Regulatory Commission (MERC) Accounting Rules",
        "hold_days": 2555,
        "initial_consent": "GRANTED",
        "initial_processing": "ACTIVE",
        "initial_deletion": "BLOCKED_BY_LEGAL_HOLD",
        "initial_retention": "FIDUCIARY_LEGAL_HOLD",
        "title": {
            "en": "BEST Electricity Meter Billing & Statutory Receipts",
            "hi": "बेस्ट (BEST) बिजली मीटर बिलिंग और वैधानिक रसीदें",
            "mr": "बेस्ट (BEST) वीज मीटर बिलिंग आणि वैधानिक पावत्या",
        },
        "bullets": {
            "en": [
                "Essential for calculating Mumbai municipal electricity bills and issuing statutory receipts.",
                "Subject to statutory utility accounting retention; immediate erasure is restricted.",
                "Zero discretionary marketing or ad exposure weight.",
            ],
            "hi": [
                "बिजली बिल की गणना और वैधानिक रसीद जारी करने के लिए आवश्यक।",
                "उपयोगिता लेखा नियमों के तहत वैधानिक प्रतिधारण लागू है।",
                "कोई विज्ञापन या अनावश्यक जोखिम शामिल नहीं है।",
            ],
            "mr": [
                "वीज बिल मोजणी आणि वैधानिक पावत्या देण्यासाठी आवश्यक.",
                "वैधानिक लेखा नियमांमुळे तात्काळ डेटा हटवण्यावर मर्यादा आहे.",
                "कोणत्याही जाहिरातीसाठी या माहितीचा वापर केला जात नाही.",
            ],
        },
        "consequence": {
            "en": "Required under electricity supply & statutory billing regulations while meter connection is active.",
            "hi": "सक्रिय बिजली कनेक्शन के लिए वैधानिक बिलिंग नियमों के तहत अनिवार्य।",
            "mr": "सक्रिय वीज कनेक्शनसाठी वैधानिक बिलिंग नियमांनुसार आवश्यक.",
        },
    },
    {
        "purpose_id": "33333333-3333-4333-8333-333333333305",
        "notice_version_id": "44444444-4444-4444-8444-444444444405",
        "fiduciary_slug": "best",
        "purpose_code": "CHALO_BEST_BUS_PASS",
        "data_types": ["QR Bus Pass ID", "Pass Validity Zone", "Tap Validation Token"],
        "processing_basis": "LEGITIMATE_USE",
        "legitimate_use_subground": "SEC_7A_VOLUNTARY",
        "service_criticality": "ESSENTIAL_FOR_SERVICE",
        "retention_constraint": "NONE_BEYOND_RULE4_AUDIT",
        "is_mandatory": False,
        "risk_level": "LOW",
        "legal_hold_reason": None,
        "legal_hold_basis": None,
        "hold_days": None,
        "initial_consent": "GRANTED",
        "initial_processing": "ACTIVE",
        "initial_deletion": "NONE",
        "initial_retention": "STATUTORY_AUDIT_7YR",
        "title": {
            "en": "Chalo / BEST Digital Bus Pass Fulfillment (Sec 7(a))",
            "hi": "चलो / बेस्ट डिजिटल बस पास सेवा (धारा 7(क))",
            "mr": "चलो / बेस्ट डिजिटल बस पास सेवा (कलम ७(अ))",
        },
        "bullets": {
            "en": [
                "Processed under DPDP Section 7(a): you voluntarily provided pass details to get a specified bus pass.",
                "Even under Section 7(a) Legitimate Use, DPDP preserves your right to indicate non-consent & request cessation.",
                "Stopping processing will deactivate digital QR pass validation at next boarding.",
            ],
            "hi": [
                "डीपीडीपी धारा 7(क) के तहत संसाधित: आपने बस पास प्राप्त करने के लिए स्वेच्छा से जानकारी दी।",
                "धारा 7(क) वैध उपयोग के बावजूद, आप किसी भी समय असहमति दर्ज कर प्रक्रिया रोकने का अनुरोध कर सकते हैं।",
                "प्रक्रिया रोकने पर डिजिटल क्यूआर बस पास निष्क्रिय हो जाएगा।",
            ],
            "mr": [
                "डीपीडीपी कलम ७(अ) अंतर्गत प्रक्रिया: तुम्ही बस पास मिळवण्यासाठी स्वेच्छेने माहिती दिली आहे.",
                "कायदेशीर वापराखाली असले तरी, तुम्ही कधीही असहमती नोंदवून प्रक्रिया थांबवू शकता.",
                "प्रक्रिया थांबवल्यास डिजिटल क्यूआर बस पास बंद होईल.",
            ],
        },
        "consequence": {
            "en": "Indicating Section 7(a) non-consent stops pass telemetry processing and deactivates mobile QR pass renewal.",
            "hi": "धारा 7(क) असहमति दर्ज करने से बस पास प्रोसेसिंग बंद हो जाएगी और डिजिटल क्यूआर पास रुक जाएगा।",
            "mr": "कलम ७(अ) असहमती नोंदवल्यास डिजिटल बस पास प्रक्रिया थांबेल.",
        },
    },
    {
        "purpose_id": "33333333-3333-4333-8333-333333333306",
        "notice_version_id": "44444444-4444-4444-8444-444444444406",
        "fiduciary_slug": "best",
        "purpose_code": "BEST_ROUTE_ANALYTICS",
        "data_types": ["Coarse Bus Stop Origin-Destination", "Commute Time Bucket"],
        "processing_basis": "CONSENT",
        "legitimate_use_subground": "NONE",
        "service_criticality": "OPTIONAL",
        "retention_constraint": "NONE_BEYOND_RULE4_AUDIT",
        "is_mandatory": False,
        "risk_level": "MEDIUM",
        "legal_hold_reason": None,
        "legal_hold_basis": None,
        "hold_days": None,
        "initial_consent": "NOT_GRANTED",
        "initial_processing": "NOT_STARTED",
        "initial_deletion": "NONE",
        "initial_retention": "STATUTORY_AUDIT_7YR",
        "title": {
            "en": "Optional Commute Route & Crowding Telemetry",
            "hi": "वैकल्पिक यात्रा मार्ग और भीड़ विश्लेषण",
            "mr": "ऐच्छिक प्रवास मार्ग आणि गर्दी विश्लेषण",
        },
        "bullets": {
            "en": [
                "Optional telemetry to estimate bus crowding and route demand across BEST stops.",
                "Currently off; no continuous GPS coordinates are collected by the Consent Manager.",
                "Medium Risk Flag: Commute regularity can reveal home/work travel hours if enabled.",
            ],
            "hi": [
                "बसों में भीड़ का अनुमान लगाने हेतु वैकल्पिक मार्ग विश्लेषण।",
                "वर्तमान में बंद है; सहमति प्रबंधक कोई लगातार जीपीएस स्थान सहेजता नहीं है।",
                "मध्यम जोखिम: नियमित यात्रा पैटर्न दैनिक दिनचर्या दर्शा सकता है।",
            ],
            "mr": [
                "बसमधील गर्दीचा अंदाज घेण्यासाठी ऐच्छिक मार्ग विश्लेषण.",
                "सध्या बंद आहे; संमती व्यवस्थापक सततचे जीपीएस स्थान साठवत नाही.",
                "मध्यम जोखीम: नियमित प्रवासाच्या वेळा समजण्याची शक्यता असते.",
            ],
        },
        "consequence": {
            "en": "Standard bus ticket purchase and electricity billing continue unaffected.",
            "hi": "बस टिकट खरीद और बिजली बिलिंग पर कोई प्रभाव नहीं पड़ेगा।",
            "mr": "बस तिकीट आणि वीज बिलावर कोणताही परिणाम होणार नाही.",
        },
    },
    {
        "purpose_id": "33333333-3333-4333-8333-333333333307",
        "notice_version_id": "44444444-4444-4444-8444-444444444407",
        "fiduciary_slug": "tata",
        "purpose_code": "TATA_POWER_BILLING",
        "data_types": ["Utility Consumer Reference", "Outage Alert Status", "Statutory Payment Ledger"],
        "processing_basis": "LEGITIMATE_USE",
        "legitimate_use_subground": "SEC_7E_LEGAL_DUTY",
        "service_criticality": "ESSENTIAL_FOR_SERVICE",
        "retention_constraint": "STATUTORY_RETENTION_HOLD",
        "is_mandatory": True,
        "risk_level": "LOW",
        "legal_hold_reason": "Statutory electricity billing, tax audit, and grid safety outage dispatch records.",
        "legal_hold_basis": "DPDP Act Sec 8(7) + Income Tax & Utility Accounting Retention Schedules",
        "hold_days": 2555,
        "initial_consent": "GRANTED",
        "initial_processing": "ACTIVE",
        "initial_deletion": "BLOCKED_BY_LEGAL_HOLD",
        "initial_retention": "FIDUCIARY_LEGAL_HOLD",
        "title": {
            "en": "Tata Power Billing & Statutory Grid Outage Alerts",
            "hi": "टाटा पावर बिलिंग और वैधानिक बिजली कटौती अलर्ट",
            "mr": "टाटा पॉवर बिलिंग आणि वीज खंडित सूचना",
        },
        "bullets": {
            "en": [
                "Supports regulated household power billing and essential outage notifications.",
                "Subject to statutory utility tax and billing legal hold; cannot be immediately erased.",
                "Carries zero discretionary marketing profiling weight.",
            ],
            "hi": [
                "नियमित बिजली बिलिंग और आवश्यक बिजली कटौती सूचनाओं के लिए आवश्यक।",
                "कर और उपयोगिता कानून के तहत वैधानिक प्रतिधारण लागू है।",
                "विज्ञापन प्रोफाइलिंग के लिए उपयोग नहीं किया जाता।",
            ],
            "mr": [
                "नियमित वीज बिलिंग आणि अत्यावश्यक वीज खंडित सूचनांसाठी आवश्यक.",
                "कायदेशीर कर व लेखा नियमांमुळे तात्काळ डेटा हटवला जाऊ शकत नाही.",
                "जाहिरात प्रोफाइलिंगसाठी याचा वापर होत नाही.",
            ],
        },
        "consequence": {
            "en": "Cannot be disabled via optional toggle due to utility supply legal duties.",
            "hi": "विद्युत आपूर्ति के वैधानिक दायित्वों के कारण वैकल्पिक टॉगल द्वारा बंद नहीं किया जा सकता।",
            "mr": "वीज पुरवठ्याच्या कायदेशीर नियमांमुळे ऐच्छिक पर्यायाद्वारे बंद करता येत नाही.",
        },
    },
    {
        "purpose_id": "33333333-3333-4333-8333-333333333308",
        "notice_version_id": "44444444-4444-4444-8444-444444444408",
        "fiduciary_slug": "tata",
        "purpose_code": "TATA_NEU_PROFILING",
        "data_types": ["Cross-Brand Order Tags", "NeuCoins Spend Persona", "App Promo Interaction"],
        "processing_basis": "CONSENT",
        "legitimate_use_subground": "NONE",
        "service_criticality": "OPTIONAL",
        "retention_constraint": "NONE_BEYOND_RULE4_AUDIT",
        "is_mandatory": False,
        "risk_level": "HIGH",
        "legal_hold_reason": None,
        "legal_hold_basis": None,
        "hold_days": None,
        "initial_consent": "GRANTED",
        "initial_processing": "ACTIVE",
        "initial_deletion": "NONE",
        "initial_retention": "STATUTORY_AUDIT_7YR",
        "title": {
            "en": "Tata Neu Cross-App Affinity & NeuCoins Profiling",
            "hi": "टाटा न्यू क्रॉस-ऐप पसंद और न्यूकॉइन प्रोफाइलिंग",
            "mr": "टाटा न्यू क्रॉस-ॲप आवड आणि न्युकॉइन्स प्रोफाइलिंग",
        },
        "bullets": {
            "en": [
                "Combines shopping, travel, and grocery tags across Tata Neu ecosystem brands.",
                "High Risk Flag: Cross-ecosystem profiling elevates commercial behavioral exposure.",
                "Optional permission — withdrawing stops cross-brand profiling without touching Tata Power.",
            ],
            "hi": [
                "टाटा न्यू ब्रांड्स के बीच आपकी खरीदारी और यात्रा प्राथमिकताओं को जोड़ता है।",
                "उच्च जोखिम चेतावनी: क्रॉस-ब्रांड व्यवहार प्रोफाइलिंग गोपनीयता जोखिम बढ़ाती है।",
                "वैकल्पिक अनुमति — इसे हटाने पर टाटा पावर सेवा अप्रभावित रहती है।",
            ],
            "mr": [
                "टाटा न्यू मधील विविध ब्रँड्सच्या खरेदी सवयी एकत्रित केल्या जातात.",
                "उच्च जोखीम सूचना: क्रॉस-ब्रँड प्रोफाइलिंगमुळे गोपनीयतेची जोखीम वाढते.",
                "ऐच्छिक परवानगी — हे बंद केल्यास टाटा पॉवर सेवेवर परिणाम होणार नाही.",
            ],
        },
        "consequence": {
            "en": "Stops cross-brand Neu recommendations while keeping basic account login & power supply active.",
            "hi": "क्रॉस-ब्रांड सुझाव रुक जाएंगे; मूल खाता और बिजली सेवा जारी रहेगी।",
            "mr": "क्रॉस-ब्रँड शिफारसी थांबतील; मूलभूत खाते व वीज सेवा सुरू राहील.",
        },
    },
    {
        "purpose_id": "33333333-3333-4333-8333-333333333309",
        "notice_version_id": "44444444-4444-4444-8444-444444444409",
        "fiduciary_slug": "tata",
        "purpose_code": "TATA_PRODUCT_FEEDBACK",
        "data_types": ["Optional CSAT Survey Rating", "Feedback Channel Preference"],
        "processing_basis": "CONSENT",
        "legitimate_use_subground": "NONE",
        "service_criticality": "OPTIONAL",
        "retention_constraint": "NONE_BEYOND_RULE4_AUDIT",
        "is_mandatory": False,
        "risk_level": "LOW",
        "legal_hold_reason": None,
        "legal_hold_basis": None,
        "hold_days": None,
        "initial_consent": "GRANTED",
        "initial_processing": "ACTIVE",
        "initial_deletion": "NONE",
        "initial_retention": "STATUTORY_AUDIT_7YR",
        "title": {
            "en": "Optional Service Satisfaction Surveys",
            "hi": "वैकल्पिक सेवा संतुष्टि सर्वेक्षण",
            "mr": "ऐच्छिक सेवा समाधान सर्वेक्षण",
        },
        "bullets": {
            "en": [
                "Sends occasional post-support feedback rating prompts.",
                "Low risk and limited strictly to survey prompt frequency.",
                "Optional — can be withdrawn at any time in one tap.",
            ],
            "hi": [
                "सहायता कॉल के बाद कभी-कभार फीडबैक सर्वेक्षण भेजता है।",
                "कम जोखिम — केवल सर्वेक्षण आवृत्ति तक सीमित।",
                "वैकल्पिक — किसी भी समय एक टैप में वापस लिया जा सकता है।",
            ],
            "mr": [
                "सेवेनंतर अधूनमधून अभिप्राय सर्वेक्षण पाठवले जाते.",
                "कमी जोखीम — फक्त सर्वेक्षण मर्यादेपुरते मर्यादित.",
                "ऐच्छिक — कधीही एका टॅपमध्ये मागे घेता येते.",
            ],
        },
        "consequence": {
            "en": "Stops optional feedback emails/prompts immediately.",
            "hi": "वैकल्पिक फीडबैक संदेश तुरंत बंद हो जाएंगे।",
            "mr": "ऐच्छिक अभिप्राय संदेश त्वरित बंद होतील.",
        },
    },
]


def _make_notice_text(spec: dict, lang: str) -> str:
    title = spec["title"][lang]
    bullets = spec["bullets"][lang]
    consequence = spec["consequence"][lang]
    dtypes = ", ".join(spec["data_types"])
    return (
        f"[DPDP Notice v2.1 — {spec['purpose_code']} ({lang.upper()})]\n"
        f"Title: {title}\n"
        f"Processing Ground: {spec['processing_basis']} ({spec['legitimate_use_subground']})\n"
        f"Service Criticality: {spec['service_criticality']} | Retention: {spec['retention_constraint']}\n"
        f"Categorized Data Elements: {dtypes}\n"
        f"Summary Points:\n- " + "\n- ".join(bullets) + f"\nWithdrawal / Cessation Effect: {consequence}\n"
        f"Disclosure: Simulated fiduciary integration for DPDP prototype demonstration only; "
        f"Consent Manager retains 7-year Rule 4 audit/notice metadata without storing raw Aadhaar, PAN, or phone numbers."
    )


async def seed_demo_data(db: AsyncSession, settings: Settings) -> dict[str, int]:
    """Ensure canonical synthetic demo citizens, fiduciaries, 7-yr notices, purposes, audit chain, keys & admins exist."""
    if db.bind and db.bind.dialect.name == "postgresql":
        await db.execute(text("SELECT pg_advisory_xact_lock(27042027)"))
    now = datetime.now(timezone.utc)
    ph = PasswordHasher()

    # 1. Admin operators (supporting console RBAC)
    admin_defs = [
        (
            "66666666-6666-4666-8666-666666666601",
            settings.admin_demo_username,
            settings.admin_demo_password,
            "ADMIN",
        ),
        (
            "66666666-6666-4666-8666-666666666602",
            settings.admin_auditor_username,
            settings.admin_auditor_password,
            "AUDITOR",
        ),
        (
            "66666666-6666-4666-8666-666666666603",
            settings.admin_viewer_username,
            settings.admin_viewer_password,
            "DPO_VIEWER",
        ),
    ]
    for op_id, uname, pw, role in admin_defs:
        existing_op = await db.get(AdminOperator, op_id)
        if not existing_op:
            db.add(
                AdminOperator(
                    id=op_id,
                    username=uname,
                    password_hash=ph.hash(pw),
                    role=role,
                    is_active=True,
                    created_at=now,
                )
            )

    # 2. Webhook directional key states
    for key_row in settings.all_default_webhook_keys():
        existing_key = (
            await db.execute(
                select(WebhookKeyState).where(WebhookKeyState.kid == key_row["kid"])
            )
        ).scalar_one_or_none()
        if not existing_key:
            db.add(
                WebhookKeyState(
                    id=str(uuid.uuid4()),
                    fiduciary_slug=key_row["fiduciary_slug"],
                    direction=key_row["direction"],
                    kid=key_row["kid"],
                    status=key_row["status"],
                    activated_at=now,
                )
            )

    # 3. Synthetic demo citizens (transiently HMAC phone hashed; zero raw phone stored)
    citizen_defs = [
        (AARAV_ID, "+919000000001", "en", "Aarav (Demo)"),
        (PRIYA_ID, "+919000000002", "hi", "Priya (Demo)"),
    ]
    for uid, synth_phone, lang, alias in citizen_defs:
        existing_user = await db.get(User, uid)
        if not existing_user:
            db.add(
                User(
                    id=uid,
                    phone_hash=compute_phone_hmac(
                        synth_phone, settings.phone_pepper_key_v1
                    ),
                    phone_pepper_version=settings.active_phone_pepper_version,
                    preferred_lang=lang,
                    display_alias=alias,
                    is_demo_user=True,
                    created_at=now,
                    updated_at=now,
                )
            )

    # 4. Simulated Fiduciaries
    fiduciary_defs = [
        (
            FIDUCIARY_IDS["reliance"],
            "reliance",
            "Reliance (Jio / Retail Simulator)",
            "Telecom & Retail Ecosystem",
            f"{settings.fiduciary_simulator_base_url.rstrip('/')}/mock/reliance/webhook/consent",
            68,
        ),
        (
            FIDUCIARY_IDS["best"],
            "best",
            "BEST (Transit / Power Simulator)",
            "Public Transit & Utility Ecosystem",
            f"{settings.fiduciary_simulator_base_url.rstrip('/')}/mock/best/webhook/consent",
            78,
        ),
        (
            FIDUCIARY_IDS["tata"],
            "tata",
            "Tata (Neu / Power Simulator)",
            "Super-App & Power Ecosystem",
            f"{settings.fiduciary_simulator_base_url.rstrip('/')}/mock/tata/webhook/consent",
            70,
        ),
    ]
    for fid_id, slug, name, category, webhook_url, score in fiduciary_defs:
        if not await db.get(Fiduciary, fid_id):
            db.add(
                Fiduciary(
                    id=fid_id,
                    slug=slug,
                    name=name,
                    category=category,
                    webhook_url=webhook_url,
                    dpdp_score=score,
                    is_simulated=True,
                    created_at=now,
                )
            )

    await db.flush()

    # 5. Versioned 7-year ConsentNotices & ConsentPurposes
    for spec in PURPOSE_SPECS:
        fid_id = FIDUCIARY_IDS[spec["fiduciary_slug"]]
        nvid = spec["notice_version_id"]
        lang_pack = {
            lang: {
                "title": spec["title"][lang],
                "full_notice_text": _make_notice_text(spec, lang),
            }
            for lang in ("en", "hi", "mr")
        }
        notice_hash = sha256_hex(canonical_json_bytes(lang_pack))
        if not await db.get(ConsentNotice, nvid):
            db.add(
                ConsentNotice(
                    notice_version_id=nvid,
                    fiduciary_id=fid_id,
                    purpose_code=spec["purpose_code"],
                    notice_version="v2.1.0",
                    language_pack_i18n=lang_pack,
                    notice_snapshot_hash=notice_hash,
                    published_at=now - timedelta(days=2),
                    retention_until=now + timedelta(days=365 * 7),
                    created_at=now - timedelta(days=2),
                )
            )
        await db.flush()

        if not await db.get(ConsentPurpose, spec["purpose_id"]):
            expires_at = (
                now + timedelta(days=spec["hold_days"])
                if spec["hold_days"]
                else None
            )
            db.add(
                ConsentPurpose(
                    id=spec["purpose_id"],
                    fiduciary_id=fid_id,
                    purpose_code=spec["purpose_code"],
                    title_en=spec["title"]["en"],
                    title_hi=spec["title"]["hi"],
                    title_mr=spec["title"]["mr"],
                    data_type=spec["data_types"],
                    processing_basis=spec["processing_basis"],
                    legitimate_use_subground=spec["legitimate_use_subground"],
                    service_criticality=spec["service_criticality"],
                    retention_constraint=spec["retention_constraint"],
                    is_mandatory=spec["is_mandatory"],
                    legal_hold_reason=spec["legal_hold_reason"],
                    legal_hold_basis=spec["legal_hold_basis"],
                    legal_hold_expires_at=expires_at,
                    risk_level=spec["risk_level"],
                    plain_summary_i18n=spec["bullets"],
                    withdrawal_consequence_i18n=spec["consequence"],
                    default_notice_version_id=nvid,
                    created_at=now,
                )
            )

    await db.flush()

    # 6. Seed UserConsents + Per-User Audit Hash Chain + Receipts + Root Anchor
    for user_idx, uid in enumerate((AARAV_ID, PRIYA_ID)):
        existing_consents = (
            await db.execute(select(UserConsent.id).where(UserConsent.user_id == uid))
        ).all()
        if existing_consents:
            continue

        prefix = "55555555-5555-4555-8555-5555555555"
        seq = 1
        prev_hash: str | None = None
        last_hash: str | None = None

        for p_idx, spec in enumerate(PURPOSE_SPECS, start=1):
            suffix = f"{user_idx}{p_idx}"
            cid = f"{prefix}{suffix}"
            nvid = spec["notice_version_id"]
            notice_row = await db.get(ConsentNotice, nvid)
            nhash = notice_row.notice_snapshot_hash if notice_row else sha256_hex(spec["purpose_code"])
            en_text = (
                notice_row.language_pack_i18n["en"]["full_notice_text"]
                if notice_row
                else ""
            )

            uc = UserConsent(
                id=cid,
                user_id=uid,
                purpose_id=spec["purpose_id"],
                consent_status=spec["initial_consent"],
                processing_status=spec["initial_processing"],
                deletion_status=spec["initial_deletion"],
                retention_status=spec["initial_retention"],
                webhook_delivery_status="NOT_APPLICABLE",
                notice_version_id=nvid,
                notice_snapshot=en_text[:1000],
                notice_snapshot_hash=nhash,
                version=1,
                granted_at=(now - timedelta(days=1)) if spec["initial_consent"] == "GRANTED" else None,
                retention_expires_at=(
                    now + timedelta(days=spec["hold_days"])
                    if spec["hold_days"]
                    else now + timedelta(days=365 * 7)
                ),
                updated_at=now - timedelta(days=1),
            )
            db.add(uc)
            await db.flush()

            if spec["initial_consent"] == "GRANTED":
                ts = now - timedelta(hours=24 - p_idx)
                ts_iso = ts.isoformat()
                action_name = (
                    "CONSENT_GRANTED"
                    if spec["processing_basis"] == "CONSENT"
                    else "LAWFUL_BASIS_RECORDED"
                )
                new_state = {
                    "consent_status": spec["initial_consent"],
                    "processing_status": spec["initial_processing"],
                    "deletion_status": spec["initial_deletion"],
                    "retention_status": spec["initial_retention"],
                    "processing_basis": spec["processing_basis"],
                    "legitimate_use_subground": spec["legitimate_use_subground"],
                    "service_criticality": spec["service_criticality"],
                    "retention_constraint": spec["retention_constraint"],
                }
                fid_id = FIDUCIARY_IDS[spec["fiduciary_slug"]]
                corr_id = str(uuid.uuid5(uuid.NAMESPACE_DNS, f"seed-{uid}-{spec['purpose_code']}"))
                ev_hash = compute_audit_event_hash(
                    user_id=uid,
                    user_chain_seq=seq,
                    prev_event_hash=prev_hash,
                    fiduciary_id=fid_id,
                    consent_id=cid,
                    action=action_name,
                    prior_state=None,
                    new_state=new_state,
                    notice_version_id=nvid,
                    notice_snapshot_hash=nhash,
                    created_at_iso=ts_iso,
                )
                ev_id = str(uuid.uuid4())
                ev = AuditEvent(
                    id=ev_id,
                    user_id=uid,
                    fiduciary_id=fid_id,
                    consent_id=cid,
                    correlation_id=corr_id,
                    actor_type="CITIZEN" if spec["processing_basis"] == "CONSENT" else "SYSTEM",
                    actor_id=uid if spec["processing_basis"] == "CONSENT" else "system-seed",
                    action=action_name,
                    prior_state=None,
                    new_state=new_state,
                    notice_version_id=nvid,
                    notice_snapshot_hash=nhash,
                    sharing_metadata=None,
                    webhook_status="NOT_APPLICABLE",
                    user_chain_seq=seq,
                    prev_event_hash=prev_hash,
                    event_hash=ev_hash,
                    created_at=ts,
                )
                db.add(ev)
                await db.flush()

                receipt_payload = {
                    "receipt_version": "2.1.0",
                    "audit_event_id": ev_id,
                    "user_id": uid,
                    "fiduciary_slug": spec["fiduciary_slug"],
                    "purpose_code": spec["purpose_code"],
                    "action": action_name,
                    "processing_basis": spec["processing_basis"],
                    "notice_version_id": nvid,
                    "notice_snapshot_hash": nhash,
                    "event_hash": ev_hash,
                    "issued_at": ts_iso,
                }
                sig = sign_ed25519_payload(
                    receipt_payload, settings.receipt_ed25519_private_key
                )
                db.add(
                    ConsentReceipt(
                        id=str(uuid.uuid4()),
                        audit_event_id=ev_id,
                        user_id=uid,
                        fiduciary_id=fid_id,
                        receipt_type="GRANT_RECEIPT"
                        if spec["processing_basis"] == "CONSENT"
                        else "LEGAL_HOLD_NOTICE",
                        payload_json=receipt_payload,
                        payload_sha256=sha256_hex(canonical_json_bytes(receipt_payload)),
                        signature_alg="Ed25519",
                        key_id=settings.receipt_key_id,
                        signature_b64=sig,
                        anchor_status="SIMULATED_LOCAL",
                        issued_at=ts,
                    )
                )
                prev_hash = ev_hash
                last_hash = ev_hash
                seq += 1

        # Add one Rule 4 First Schedule Part B DATA_SHARING_RECORDED event on Reliance Retail Loyalty
        rel_loyalty_cid = f"{prefix}{user_idx}2"
        rel_loyalty_nvid = PURPOSE_SPECS[1]["notice_version_id"]
        rel_notice = await db.get(ConsentNotice, rel_loyalty_nvid)
        share_ts = now - timedelta(hours=6)
        share_ts_iso = share_ts.isoformat()
        share_meta = {
            "transferee_slug": "jio-adtech-simulator",
            "transferee_category": "AdTech Campaign Segment Processor (Simulated)",
            "purpose_code": "RELIANCE_RETAIL_LOYALTY",
            "shared_data_categories": ["ANONYMIZED_SEGMENT_TOKEN"],
            "is_simulated": True,
        }
        share_state = {
            "consent_status": "GRANTED",
            "processing_status": "ACTIVE",
            "sharing_recorded": True,
            "processing_basis": "CONSENT",
        }
        share_hash = compute_audit_event_hash(
            user_id=uid,
            user_chain_seq=seq,
            prev_event_hash=prev_hash,
            fiduciary_id=FIDUCIARY_IDS["reliance"],
            consent_id=rel_loyalty_cid,
            action="DATA_SHARING_RECORDED",
            prior_state={"consent_status": "GRANTED", "processing_status": "ACTIVE"},
            new_state=share_state,
            notice_version_id=rel_loyalty_nvid,
            notice_snapshot_hash=rel_notice.notice_snapshot_hash if rel_notice else sha256_hex("share"),
            created_at_iso=share_ts_iso,
        )
        db.add(
            AuditEvent(
                id=str(uuid.uuid4()),
                user_id=uid,
                fiduciary_id=FIDUCIARY_IDS["reliance"],
                consent_id=rel_loyalty_cid,
                correlation_id=str(uuid.uuid5(uuid.NAMESPACE_DNS, f"seed-share-{uid}")),
                actor_type="FIDUCIARY_SIMULATOR",
                actor_id="reliance-simulator",
                action="DATA_SHARING_RECORDED",
                prior_state={"consent_status": "GRANTED", "processing_status": "ACTIVE"},
                new_state=share_state,
                notice_version_id=rel_loyalty_nvid,
                notice_snapshot_hash=rel_notice.notice_snapshot_hash if rel_notice else None,
                sharing_metadata=share_meta,
                webhook_status="NOT_APPLICABLE",
                user_chain_seq=seq,
                prev_event_hash=prev_hash,
                event_hash=share_hash,
                created_at=share_ts,
            )
        )
        last_hash = share_hash

        # Anchor signed hash-root checkpoint (explicitly labeled SIMULATED_LOCAL)
        anchor_ts = now - timedelta(hours=5)
        root_payload = {
            "user_id": uid,
            "root_scope": "PER_USER_CHECKPOINT",
            "from_chain_seq": 1,
            "to_chain_seq": seq,
            "root_hash": last_hash,
            "event_count": seq,
            "anchor_uri": settings.audit_anchor_worm_uri,
            "anchored_at": anchor_ts.isoformat(),
        }
        db.add(
            AuditHashRoot(
                id=str(uuid.uuid4()),
                user_id=uid,
                root_scope="PER_USER_CHECKPOINT",
                from_chain_seq=1,
                to_chain_seq=seq,
                root_hash=last_hash or sha256_hex(uid),
                event_count=seq,
                key_id=settings.receipt_key_id,
                signature_b64=sign_ed25519_payload(
                    root_payload, settings.receipt_ed25519_private_key
                ),
                anchor_uri=settings.audit_anchor_worm_uri,
                anchor_mode="SIMULATED_LOCAL",
                anchored_at=anchor_ts,
            )
        )

    await db.commit()
    return {"users": len(citizen_defs), "fiduciaries": len(fiduciary_defs), "purposes": len(PURPOSE_SPECS)}
