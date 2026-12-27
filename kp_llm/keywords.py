"""Deterministic keyword fallback for questions typed in Hindi (Devanagari) or Kannada script (batch 3b).

Used by the Ask tab when the local model cannot map a question (invalid output twice, or the model is unavailable
while understanding the question). It only picks topics from the fixed event list and, for a few family words,
a relation; the "Understood as" card always lets the user correct it. EDIT FREELY: add words to the lists below
(more specific phrases first - the first topic whose word appears wins, several topics may be found).
"""
from __future__ import annotations

import re
from datetime import date
from typing import Optional

# topic -> words (substring match, case-insensitive for Roman letters). Order matters: specific before general.
KEYWORDS = [
    ("second_marriage", ["दूसरी शादी", "दूसरा विवाह", "दूसरे विवाह", "ಎರಡನೇ ಮದುವೆ", "ಎರಡನೆಯ ಮದುವೆ"]),
    ("divorce", ["तलाक", "तलाक़", "अलगाव", "ವಿಚ್ಛೇದನ", "ಡಿವೋರ್ಸ್", "ಬೇರ್ಪಡು"]),
    ("love_relationship", ["प्यार", "प्रेम", "ಪ್ರೀತಿ", "ಪ್ರೇಮ"]),
    ("marriage", ["शादी", "विवाह", "ब्याह", "ಮದುವೆ", "ವಿವಾಹ", "ಕಲ್ಯಾಣ"]),
    ("government_job", ["सरकारी नौकरी", "सरकारी नौकरी", "ಸರ್ಕಾರಿ ಕೆಲಸ", "ಸರ್ಕಾರಿ ಉದ್ಯೋಗ"]),
    ("promotion", ["पदोन्नति", "प्रमोशन", "तरक्की", "तरक़्क़ी", "ಬಡ್ತಿ", "ಪ್ರಮೋಷನ್"]),
    ("salary_increase", ["तनख्वाह", "तनख़्वाह", "वेतन", "सैलरी", "ಸಂಬಳ", "ವೇತನ"]),
    ("job_loss", ["नौकरी छूट", "नौकरी जाएगी", "ಕೆಲಸ ಹೋಗ", "ಕೆಲಸ ಕಳೆದು"]),
    ("business_start", ["व्यवसाय", "व्यापार", "बिज़नेस", "बिजनेस", "धंधा", "ವ್ಯಾಪಾರ", "ವ್ಯವಹಾರ ಆರಂಭ", "ಬಿಸಿನೆಸ್"]),
    ("job_change", ["नौकरी बदल", "नौकरी कब बदल", "नौकरी बदलेगी", "नई नौकरी", "ಕೆಲಸ ಬದಲ", "ಉದ್ಯೋಗ ಬದಲ", "ಹೊಸ ಕೆಲಸ"]),
    ("career", ["नौकरी", "करियर", "कैरियर", "कामकाज", "ಕೆಲಸ", "ಉದ್ಯೋಗ", "ವೃತ್ತಿ"]),
    ("foreign_settlement", ["विदेश में बस", "विदेश में स्थाय", "ವಿದೇಶದಲ್ಲಿ ನೆಲೆ", "ವಿದೇಶದಲ್ಲಿ ವಾಸ"]),
    ("foreign_travel", ["विदेश", "परदेश", "ವಿದೇಶ", "ಪರದೇಶ"]),
    ("surgery", ["ऑपरेशन", "आपरेशन", "शल्य", "ಶಸ್ತ್ರಚಿಕಿತ್ಸೆ", "ಆಪರೇಷನ್"]),
    ("recovery", ["ठीक कब", "स्वस्थ कब", "ಗುಣಮುಖ", "ಚೇತರಿಕೆ"]),
    ("disease", ["बीमारी", "रोग", "ಕಾಯಿಲೆ", "ಅನಾರೋಗ್ಯ", "ರೋಗವಿದೆ", "ರೋಗ ಬರ"]),
    ("health_good", ["स्वास्थ्य", "सेहत", "तबीयत", "ಆರೋಗ್ಯ"]),
    ("exam_pass", ["परीक्षा", "एग्जाम", "ಪರೀಕ್ಷೆ"]),
    ("education", ["पढ़ाई", "पढाई", "शिक्षा", "ಓದು", "ವಿದ್ಯಾಭ್ಯಾಸ", "ವಿದ್ಯೆ", "ಶಿಕ್ಷಣ"]),
    ("childbirth", ["संतान", "बच्चा होगा", "बच्चे का जन्म", "ಸಂತಾನ", "ಮಗು ಆಗ", "ಮಕ್ಕಳಾಗ"]),
    ("vehicle_purchase", ["गाड़ी", "गाडी", "वाहन", "कार ", "ವಾಹನ", "ಗಾಡಿ", "ಕಾರು"]),
    ("property_sale", ["संपत्ति बेच", "घर बेच", "ज़मीन बेच", "ಆಸ್ತಿ ಮಾರ", "ಮನೆ ಮಾರ"]),
    ("property_purchase", ["घर", "मकान", "संपत्ति", "ज़मीन", "जमीन", "फ्लैट", "ಮನೆ", "ಆಸ್ತಿ", "ಜಮೀನು", "ನಿವೇಶನ", "ಸೈಟ್"]),
    ("loan_approval", ["ऋण", "लोन", "कर्ज", "कर्ज़", "ಸಾಲ", "ಲೋನ್"]),
    ("legal_victory", ["मुकदमा", "मुक़दमा", "मुकदमे", "मुक़दमे", "केस", "अदालत", "कोर्ट", "ನ್ಯಾಯಾಲಯ", "ಕೋರ್ಟ್", "ಕೇಸ್", "ಪ್ರಕರಣ"]),
    ("wealth", ["धन", "पैसा", "पैसे", "दौलत", "ಹಣ", "ಸಂಪತ್ತು", "ದುಡ್ಡು"]),
    ("spiritual_progress", ["आध्यात्म", "अध्यात्म", "ಆಧ್ಯಾತ್ಮ"]),
]
# family words -> relation (rotation); the event itself is still found above
RELATIONS = [
    ("child", ["बेटे", "बेटा", "बेटी", "बच्चे की", "बच्चे का", "ಮಗನ", "ಮಗಳ", "ಮಗುವಿನ", "ಮಗನಿಗೆ", "ಮಗಳಿಗೆ"]),
    ("spouse", ["पत्नी", "पति", "जीवनसाथी", "ಹೆಂಡತಿ", "ಗಂಡನ", "ಪತ್ನಿ", "ಪತಿಯ", "ಸಂಗಾತಿ"]),
    ("mother", ["मां", "माँ", "माता", "ಅಮ್ಮ", "ತಾಯಿ"]),
    ("father", ["पिता", "पापा", "ಅಪ್ಪ", "ತಂದೆ"]),
]
GENERAL_WORDS = ["कुंडली क्या कहती", "मेरा भविष्य", "जीवन के बारे में", "ಜಾತಕ ಏನು ಹೇಳ", "ನನ್ನ ಭವಿಷ್ಯ", "ಜೀವನದ ಬಗ್ಗೆ"]


def keyword_topics(question: str) -> list[tuple[str, Optional[str]]]:
    """[(topic, relation)] found in the question (at most 4; general reading when only general words match)."""
    q = " " + (question or "").lower() + " "
    rel = next((r for r, ws in RELATIONS if any(w in q for w in ws)), None)
    out, used = [], []
    for topic, words in KEYWORDS:
        hit = next((w for w in words if w.lower() in q), None)
        if hit and not any(hit in u for u in used):        # "सरकारी नौकरी" also contains "नौकरी"
            out.append(topic)
            used.append(hit)
    # relationship events about a parent / spouse make no sense -> the native
    topics = [(t, None if (t in ("marriage", "divorce", "love_relationship", "second_marriage", "childbirth")
                           and rel in ("spouse", "mother", "father")) or t == "childbirth" else rel) for t in out[:4]]
    if not topics and any(w in q for w in GENERAL_WORDS):
        topics = [("general_reading", rel)]
    return topics


def keyword_intents(question: str, today: date, allow_sensitive: bool = False):
    """Intents for the Ask pipeline (manual-style, default 5-year range from today), or [] when nothing matches."""
    from .interpret import manual_intents
    found = keyword_topics(question)
    if not found:
        return []
    its = manual_intents([{"topic": t, "relation": r} for t, r in found], today)
    for it in its:
        it.mapping_note = "keyword match (local AI did not map this question) — please check, and correct if needed"
    return its
