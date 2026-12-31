"""Curated synthetic privacy notice fixtures with localized EN/HI/MR findings."""
from __future__ import annotations

SYNTHETIC_PRESETS: dict[str, dict] = {
    "telecom_signup_dark_patterns": {
        "source_title": "Synthetic Demo — Telecom App Onboarding Privacy Notice",
        "text": (
            "[SYNTHETIC DEMO NOTICE] By tapping Continue, you agree to Telecom Connectivity, "
            "Personalized Partner Ad Profiling (pre-selected: [x] Share browsing & purchase interests with third-party lenders), "
            "and Continuous 24/7 Background GPS Location Tracking bundled under one mandatory Continue button. "
            "No direct consent withdrawal toggle is available in app settings; contact legal post."
        ),
        "extracted_data_categories": [
            {
                "category": "SIM Connectivity & KYC Reference",
                "necessity": "MANDATORY_FOR_SERVICE",
                "evidence_quote": "you agree to Telecom Connectivity",
            },
            {
                "category": "Browsing & Purchase Interest Segments",
                "necessity": "POTENTIALLY_EXCESSIVE",
                "evidence_quote": "Share browsing & purchase interests with third-party lenders",
            },
            {
                "category": "Continuous 24/7 Background GPS",
                "necessity": "POTENTIALLY_EXCESSIVE",
                "evidence_quote": "Continuous 24/7 Background GPS Location Tracking",
            },
        ],
        "declared_purposes": [
            {
                "purpose": "Telecom SIM provisioning",
                "is_mandatory": True,
                "evidence_quote": "you agree to Telecom Connectivity",
            },
            {
                "purpose": "Third-party lender & ad profiling",
                "is_mandatory": False,
                "evidence_quote": "Personalized Partner Ad Profiling",
            },
        ],
        "issues_i18n": {
            "en": [
                {
                    "issue_type": "BUNDLED_CONSENT",
                    "severity": "HIGH",
                    "confidence": 0.94,
                    "evidence_quote": "bundled under one mandatory Continue button",
                    "interpretation": "Service onboarding and optional ad profiling are forced into one bundled action.",
                    "recommendation_localized": "Uncheck optional partner ad consent before continuing or ask for separate granular controls.",
                },
                {
                    "issue_type": "PRE_TICKED_CHECKBOX",
                    "severity": "HIGH",
                    "confidence": 0.96,
                    "evidence_quote": "(pre-selected: [x] Share browsing & purchase interests with third-party lenders)",
                    "interpretation": "Consent checkbox is pre-selected by default, contrary to unambiguous affirmative DPDP consent.",
                    "recommendation_localized": "Clear pre-ticked partner sharing option prior to submission.",
                },
                {
                    "issue_type": "EXCESSIVE_COLLECTION",
                    "severity": "CRITICAL",
                    "confidence": 0.91,
                    "evidence_quote": "Continuous 24/7 Background GPS Location Tracking",
                    "interpretation": "Continuous background GPS exceeds what is necessary for basic SIM voice/data connectivity.",
                    "recommendation_localized": "Restrict location permission to 'While using app' or Deny.",
                },
                {
                    "issue_type": "MISSING_WITHDRAWAL",
                    "severity": "HIGH",
                    "confidence": 0.89,
                    "evidence_quote": "No direct consent withdrawal toggle is available in app settings",
                    "interpretation": "Withdrawal appears significantly harder than giving consent (postal/legal barrier).",
                    "recommendation_localized": "Treat missing easy withdrawal as a high-friction privacy warning; review manually.",
                },
            ],
            "hi": [
                {
                    "issue_type": "BUNDLED_CONSENT",
                    "severity": "HIGH",
                    "confidence": 0.94,
                    "evidence_quote": "bundled under one mandatory Continue button",
                    "interpretation": "अनिवार्य सेवा और वैकल्पिक विज्ञापन प्रोफाइलिंग को एक ही बटन में बंडल किया गया है।",
                    "recommendation_localized": "आगे बढ़ने से पहले वैकल्पिक विज्ञापन साझाकरण की अलग सहमति मांगें या अस्वीकार करें।",
                },
                {
                    "issue_type": "PRE_TICKED_CHECKBOX",
                    "severity": "HIGH",
                    "confidence": 0.96,
                    "evidence_quote": "(pre-selected: [x] Share browsing & purchase interests with third-party lenders)",
                    "interpretation": "सहमति बॉक्स पहले से टिक किया हुआ है, जो स्पष्ट स्वतंत्र सहमति के विपरीत है।",
                    "recommendation_localized": "तृतीय-पक्ष साझाकरण वाला पूर्व-चयनित बॉक्स अनचेक करें।",
                },
                {
                    "issue_type": "EXCESSIVE_COLLECTION",
                    "severity": "CRITICAL",
                    "confidence": 0.91,
                    "evidence_quote": "Continuous 24/7 Background GPS Location Tracking",
                    "interpretation": "टेलीकॉम कनेक्टिविटी के लिए 24/7 पृष्ठभूमि जीपीएस ट्रैकिंग अत्यधिक प्रतीत होती है।",
                    "recommendation_localized": "स्थान अनुमति बंद रखें या केवल आवश्यकता पर सीमित करें।",
                },
                {
                    "issue_type": "MISSING_WITHDRAWAL",
                    "severity": "HIGH",
                    "confidence": 0.89,
                    "evidence_quote": "No direct consent withdrawal toggle is available in app settings",
                    "interpretation": "ऐप में सहमति वापस लेने का आसान विकल्प नहीं दिखाया गया है।",
                    "recommendation_localized": "मानवीय समीक्षा के बिना इसे सुरक्षित न मानें और वैकल्पिक सहमति से बचें।",
                },
            ],
            "mr": [
                {
                    "issue_type": "BUNDLED_CONSENT",
                    "severity": "HIGH",
                    "confidence": 0.94,
                    "evidence_quote": "bundled under one mandatory Continue button",
                    "interpretation": "अत्यावश्यक सेवा आणि ऐच्छिक जाहिरात प्रोफाइलिंग एकाच बटनात एकत्रित केले आहेत.",
                    "recommendation_localized": "पुढे जाण्यापूर्वी ऐच्छिक जाहिरात संमती वेगळी मागण्यास प्राधान्य द्या.",
                },
                {
                    "issue_type": "PRE_TICKED_CHECKBOX",
                    "severity": "HIGH",
                    "confidence": 0.96,
                    "evidence_quote": "(pre-selected: [x] Share browsing & purchase interests with third-party lenders)",
                    "interpretation": "सहमतीचा बॉक्स आधीच निवडलेला आहे, जे स्पष्ट संमतीच्या विरोधात आहे.",
                    "recommendation_localized": "तृतीय-पक्ष डेटा शेअरिंगचा आधीच टिक केलेला पर्याय काढून टाका.",
                },
                {
                    "issue_type": "EXCESSIVE_COLLECTION",
                    "severity": "CRITICAL",
                    "confidence": 0.91,
                    "evidence_quote": "Continuous 24/7 Background GPS Location Tracking",
                    "interpretation": "सिम कनेक्शनसाठी २४ तास बॅकग्राउंड जीपीएस ट्रॅकिंग अनावश्यक आहे.",
                    "recommendation_localized": "लोकेशन परवानगी बंद ठेवा किंवा मर्यादित करा.",
                },
                {
                    "issue_type": "MISSING_WITHDRAWAL",
                    "severity": "HIGH",
                    "confidence": 0.89,
                    "evidence_quote": "No direct consent withdrawal toggle is available in app settings",
                    "interpretation": "सहमती मागे घेण्याचा सोपा पर्याय सेटिंग्जमध्ये उपलब्ध नाही.",
                    "recommendation_localized": "या फॉर्मची मानवी तपासणी करा आणि ऐच्छिक परवानग्या नाकारा.",
                },
            ],
        },
        "summary_i18n": {
            "en": "High-risk onboarding screen detected: bundled consent, a pre-ticked partner ad sharing box, 24/7 background GPS tracking, and no easy withdrawal control. Review this draft before proceeding — AI scanning has not altered your live consent settings.",
            "hi": "यह सिंथेटिक नोटिस उच्च जोखिम दिखाता है: अनिवार्य और वैकल्पिक सहमति को एक साथ बंडल किया गया है, पार्टनर विज्ञापन बॉक्स पहले से टिक है, 24/7 जीपीएस मांगा गया है और निकासी कठिन है। एआई स्कैन ने आपकी वास्तविक सहमति सेटिंग्स में कोई बदलाव नहीं किया है।",
            "mr": "हा नमुना फॉर्म उच्च गोपनीयता जोखीम दर्शवतो: संमती एकत्र बांधली आहे, जाहिरात पर्याय आधीच निवडलेला आहे, २४ तास जीपीएस मागितले आहे आणि संमती मागे घेणे कठीण आहे. एआय स्कॅनने तुमच्या प्रत्यक्ष संमती सेटिंग्जमध्ये बदल केलेला नाही.",
        },
        "overall_risk_score": 88,
        "suggested_actions": [
            "Untick optional partner ad profiling before signing up.",
            "Deny continuous background GPS permission.",
            "Request granular withdrawal mechanism from provider.",
        ],
    },
    "transit_app_excessive_gps": {
        "source_title": "Synthetic Demo — Urban Bus Pass App Notice",
        "text": (
            "[SYNTHETIC DEMO NOTICE] Bus pass activation uses your QR ticket token. "
            "Additionally, we request access to your full Device Contact List and Background GPS while not travelling "
            "for unclear 'ecosystem enhancement' purposes."
        ),
        "extracted_data_categories": [
            {
                "category": "QR Bus Pass Verification Token",
                "necessity": "MANDATORY_FOR_SERVICE",
                "evidence_quote": "Bus pass activation uses your QR ticket token",
            },
            {
                "category": "Full Device Contact List",
                "necessity": "POTENTIALLY_EXCESSIVE",
                "evidence_quote": "request access to your full Device Contact List",
            },
            {
                "category": "Background GPS Outside Travel",
                "necessity": "POTENTIALLY_EXCESSIVE",
                "evidence_quote": "Background GPS while not travelling",
            },
        ],
        "declared_purposes": [
            {
                "purpose": "Bus pass activation",
                "is_mandatory": True,
                "evidence_quote": "Bus pass activation uses your QR ticket token",
            },
            {
                "purpose": "Ecosystem enhancement",
                "is_mandatory": False,
                "evidence_quote": "for unclear 'ecosystem enhancement' purposes",
            },
        ],
        "issues_i18n": {
            "en": [
                {
                    "issue_type": "EXCESSIVE_COLLECTION",
                    "severity": "HIGH",
                    "confidence": 0.92,
                    "evidence_quote": "request access to your full Device Contact List and Background GPS while not travelling",
                    "interpretation": "Device contacts and non-travel GPS are unnecessary for validating a municipal bus pass.",
                    "recommendation_localized": "Refuse contacts access and keep location off when not commuting.",
                },
                {
                    "issue_type": "UNCLEAR_PURPOSE",
                    "severity": "MEDIUM",
                    "confidence": 0.84,
                    "evidence_quote": "for unclear 'ecosystem enhancement' purposes",
                    "interpretation": "'Ecosystem enhancement' is overly vague compared to DPDP itemised purpose expectations.",
                    "recommendation_localized": "Request specific itemized purpose clarity before opting in.",
                },
            ],
            "hi": [
                {
                    "issue_type": "EXCESSIVE_COLLECTION",
                    "severity": "HIGH",
                    "confidence": 0.92,
                    "evidence_quote": "request access to your full Device Contact List and Background GPS while not travelling",
                    "interpretation": "बस पास के लिए पूरी संपर्क सूची और गैर-यात्रा जीपीएस की आवश्यकता नहीं होती।",
                    "recommendation_localized": "संपर्क अनुमति अस्वीकार करें और पृष्ठभूमि जीपीएस बंद रखें।",
                },
                {
                    "issue_type": "UNCLEAR_PURPOSE",
                    "severity": "MEDIUM",
                    "confidence": 0.84,
                    "evidence_quote": "for unclear 'ecosystem enhancement' purposes",
                    "interpretation": "'इकोसिस्टम सुधार' बहुत अस्पष्ट उद्देश्य है।",
                    "recommendation_localized": "स्पष्ट उद्देश्य जाने बिना वैकल्पिक अनुमति न दें।",
                },
            ],
            "mr": [
                {
                    "issue_type": "EXCESSIVE_COLLECTION",
                    "severity": "HIGH",
                    "confidence": 0.92,
                    "evidence_quote": "request access to your full Device Contact List and Background GPS while not travelling",
                    "interpretation": "बस पाससाठी संपूर्ण संपर्क यादी व प्रवासाव्यतिरिक्त जीपीएसची गरज नाही.",
                    "recommendation_localized": "संपर्क यादीची परवानगी नाकारा आणि अनावश्यक जीपीएस बंद ठेवा.",
                },
                {
                    "issue_type": "UNCLEAR_PURPOSE",
                    "severity": "MEDIUM",
                    "confidence": 0.84,
                    "evidence_quote": "for unclear 'ecosystem enhancement' purposes",
                    "interpretation": "'इकोसिस्टम सुधारणा' हा उद्देश अस्पष्ट आहे.",
                    "recommendation_localized": "स्पष्ट कारणाशिवाय ऐच्छिक संमती देऊ नका.",
                },
            ],
        },
        "summary_i18n": {
            "en": "Moderate-to-high risk transit notice: core bus pass token is valid, but asking for your full contacts list and off-trip GPS for 'ecosystem enhancement' is excessive and vague.",
            "hi": "मध्यम से उच्च जोखिम: बस पास टोकन ठीक है, लेकिन पूरी संपर्क सूची और यात्रा के बिना जीपीएस मांगना अत्यधिक और अस्पष्ट है।",
            "mr": "मध्यम ते उच्च जोखीम: बस पास टोकन आवश्यक असले तरी संपर्क यादी व प्रवासाबाहेरील जीपीएस मागणे अनावश्यक व अस्पष्ट आहे.",
        },
        "overall_risk_score": 74,
        "suggested_actions": [
            "Reject contact list permission.",
            "Restrict GPS access strictly to active trip lookup.",
        ],
    },
}
