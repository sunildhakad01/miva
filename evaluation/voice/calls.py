"""Spoken booking calls: what the synthetic caller says and what must end up in the backend.

Names and numbers are synthetic. ``ref`` is the same sentence in Devanagari, because the STT is
always decoded as Hindi and writes English words in Devanagari. Dates assume TODAY.
"""

from __future__ import annotations

import datetime as dt

TODAY = dt.date(2026, 12, 22)  # Tuesday; the calls use the real clock, so run them on this day

HI = "नौ आठ सात छह पाँच चार तीन दो एक शून्य"
NAMES = ("need", "date", "time", "name", "phone")

# id, language of the call, Parler speaker, doctor, start, patient (Devanagari), phone, clips
CALLS = [
    (
        "hi1",
        "hi",
        "Divya",
        "D101",
        "2026-12-23T11:00",
        "रमेश यादव",
        "9876543210",
        {
            "need": ("नमस्ते, मुझे दिल के डॉक्टर को दिखाना है।", None),
            "date": ("मुझे कल आना है।", None),
            "time": ("सुबह ग्यारह बजे।", None),
            "name": ("मेरा नाम रमेश यादव है।", None),
            "phone": (HI + "।", None),
        },
    ),
    (
        "hi2",
        "hi",
        "Rohit",
        "D103",
        "2026-12-24T17:30",
        "दीपक चौहान",
        "9812312312",
        {
            "need": ("मुझे हड्डी के डॉक्टर से अपॉइंटमेंट लेना है।", None),
            "date": ("परसों का समय चाहिए।", None),
            "time": ("शाम को साढ़े पाँच बजे।", None),
            "name": ("मरीज़ का नाम दीपक चौहान है।", None),
            "phone": ("नौ आठ एक दो तीन एक दो तीन एक दो।", None),
        },
    ),
    (
        "hi3",
        "hi",
        "Aman",
        "D102",
        "2026-12-26T10:00",
        "नेहा जोशी",
        "9000011111",
        {
            "need": ("मुझे शनिवार को सुबह दस बजे त्वचा के डॉक्टर से मिलना है।", None),
            "date": ("शनिवार को आना है।", None),
            "time": ("सुबह दस बजे।", None),
            "name": ("मेरा नाम नेहा जोशी है।", None),
            "phone": ("नौ शून्य शून्य शून्य शून्य एक एक एक एक एक।", None),
        },
    ),
    (
        "en1",
        "en",
        "Thoma",
        "D101",
        "2026-12-23T11:00",
        "राहुल मेहरा",
        "9898989898",
        {
            "need": (
                "Hello, I would like to see a heart specialist.",
                "हेलो आई वुड लाइक टू सी अ हार्ट स्पेशलिस्ट",
            ),
            "date": ("I want to come tomorrow.", "आई वांट टू कम टुमॉरो"),
            "time": ("At eleven in the morning.", "एट इलेवन इन द मॉर्निंग"),
            "name": ("My name is Rahul Mehra.", "माय नेम इज राहुल मेहरा"),
            "phone": (
                "Nine eight nine eight nine eight nine eight nine eight.",
                "नाइन एट नाइन एट नाइन एट नाइन एट नाइन एट",
            ),
        },
    ),
    (
        "en2",
        "en",
        "Mary",
        "D102",
        "2026-12-26T10:00",
        "अनीता देसाई",
        "9123456780",
        {
            "need": (
                "I want to book an appointment with a skin doctor.",
                "आई वांट टू बुक एन अपॉइंटमेंट विद अ स्किन डॉक्टर",
            ),
            "date": ("On Saturday, please.", "ऑन सैटरडे प्लीज"),
            "time": ("Ten in the morning.", "टेन इन द मॉर्निंग"),
            "name": ("The patient's name is Anita Desai.", "द पेशेंट्स नेम इज अनीता देसाई"),
            "phone": (
                "Nine one two three four five six seven eight zero.",
                "नाइन वन टू थ्री फोर फाइव सिक्स सेवन एट जीरो",
            ),
        },
    ),
    (
        "en3",
        "en",
        "Thoma",
        "D105",
        "2026-12-28T17:30",
        "अर्जुन कपूर",
        "9345678901",
        {
            "need": (
                "Can I see a child specialist on Monday at five thirty in the evening?",
                "कैन आई सी अ चाइल्ड स्पेशलिस्ट ऑन मंडे एट फाइव थर्टी इन द इवनिंग",
            ),
            "date": ("On Monday, please.", "ऑन मंडे प्लीज"),
            "time": ("Five thirty in the evening.", "फाइव थर्टी इन द इवनिंग"),
            "name": ("The name is Arjun Kapoor.", "द नेम इज अर्जुन कपूर"),
            "phone": (
                "Nine three four five six seven eight nine zero one.",
                "नाइन थ्री फोर फाइव सिक्स सेवन एट नाइन जीरो वन",
            ),
        },
    ),
    (
        "mix1",
        "hi",
        "Rani",
        "D101",
        "2026-12-23T11:00",
        "विकास गुप्ता",
        "9765432108",
        {
            "need": (
                "मुझे cardiologist का appointment book करना है।",
                "मुझे कार्डियोलॉजिस्ट का अपॉइंटमेंट बुक करना है",
            ),
            "date": ("कल का appointment चाहिए।", "कल का अपॉइंटमेंट चाहिए"),
            "time": ("Morning में eleven बजे।", "मॉर्निंग में इलेवन बजे"),
            "name": ("मेरा नाम विकास गुप्ता है।", None),
            "phone": (
                "Nine seven six five four three two one zero eight.",
                "नाइन सेवन सिक्स फाइव फोर थ्री टू वन जीरो एट",
            ),
        },
    ),
    (
        "mix2",
        "hi",
        "Rohit",
        "D102",
        "2026-12-24T18:00",
        "पूजा सक्सेना",
        "9001122334",
        {
            "need": ("मुझे skin doctor से मिलना है।", "मुझे स्किन डॉक्टर से मिलना है"),
            "date": ("Thursday को आना है।", "थर्सडे को आना है"),
            "time": ("Evening में six बजे।", "इवनिंग में सिक्स बजे"),
            "name": ("Patient का नाम पूजा सक्सेना है।", "पेशेंट का नाम पूजा सक्सेना है"),
            "phone": (
                "Nine zero zero one one two two three three four.",
                "नाइन जीरो जीरो वन वन टू टू थ्री थ्री फोर",
            ),
        },
    ),
    (
        "mix3",
        "hi",
        "Divya",
        "D103",
        "2026-12-28T10:30",
        "अमित त्रिपाठी",
        "9445566778",
        {
            "need": (
                "Doctor Rakesh Mehta के साथ Monday को morning में ten thirty का appointment चाहिए।",
                "डॉक्टर राकेश मेहता के साथ मंडे को मॉर्निंग में टेन थर्टी का अपॉइंटमेंट चाहिए",
            ),
            "date": ("Monday को आना है।", "मंडे को आना है"),
            "time": ("Morning में ten thirty।", "मॉर्निंग में टेन थर्टी"),
            "name": ("मेरा नाम अमित त्रिपाठी है।", None),
            "phone": (
                "Nine four four five five six six seven seven eight.",
                "नाइन फोर फोर फाइव फाइव सिक्स सिक्स सेवन सेवन एट",
            ),
        },
    ),
]

# Written after the first run and before any fix, to test the fixes on calls they were not built on.
HELDOUT = [
    (
        "hi4",
        "hi",
        "Rohit",
        "D104",
        "2026-12-29T12:00",
        "सुरेश पाल",
        "9811100022",
        {
            "need": ("मुझे जनरल फिजिशियन को दिखाना है, अगले मंगलवार को।", None),
            "date": ("अगले मंगलवार को।", None),
            "time": ("दोपहर बारह बजे।", None),
            "name": ("सुरेश पाल।", None),
            "phone": ("नौ आठ एक एक एक शून्य शून्य शून्य दो दो।", None),
        },
    ),
    (
        "en4",
        "en",
        "Mary",
        "D103",
        "2026-12-24T12:00",
        "मीना अय्यर",
        "9887766554",
        {
            "need": (
                "I need an appointment with an orthopedic doctor on Thursday.",
                "आई नीड एन अपॉइंटमेंट विद एन ऑर्थोपेडिक डॉक्टर ऑन थर्सडे",
            ),
            "date": ("Thursday.", "थर्सडे"),
            "time": ("Twelve noon.", "ट्वेल्व नून"),
            "name": ("Meena Iyer.", "मीना अय्यर"),
            "phone": (
                "Nine eight eight seven seven six six five five four.",
                "नाइन एट एट सेवन सेवन सिक्स सिक्स फाइव फाइव फोर",
            ),
        },
    ),
    (
        "mix4",
        "hi",
        "Rani",
        "D105",
        "2026-12-23T17:00",
        "रिया शर्मा",
        "9654321098",
        {
            "need": (
                "मेरी बेटी के लिए child specialist का appointment चाहिए।",
                "मेरी बेटी के लिए चाइल्ड स्पेशलिस्ट का अपॉइंटमेंट चाहिए",
            ),
            "date": ("Tomorrow को।", "टुमॉरो को"),
            "time": ("Evening five बजे।", "इवनिंग फाइव बजे"),
            "name": ("उसका नाम रिया शर्मा है।", None),
            "phone": (
                "Nine six five four three two one zero nine eight.",
                "नाइन सिक्स फाइव फोर थ्री टू वन जीरो नाइन एट",
            ),
        },
    ),
]
COMMON = {
    "hi": {
        "yes": ("हाँ, बुक कर दीजिए।", None),
        "no": ("नहीं, यह गलत है।", None),
        "done": ("नहीं, धन्यवाद।", None),
    },
    "en": {
        "yes": ("Yes, please book it.", "यस प्लीज बुक इट"),
        "no": ("No, that is wrong.", "नो दैट इज रॉन्ग"),
        "done": ("No, thank you.", "नो थैंक यू"),
    },
}


def clips(call: tuple) -> dict[str, tuple[str, str]]:
    """All clips of one call: name -> (spoken text, Devanagari reference)."""
    both = {**call[7], **COMMON[call[1]]}
    return {k: (t, ref or t) for k, (t, ref) in both.items()}


def style(call_id: str) -> str:
    return {"hi": "Hindi", "en": "English", "mix": "Hinglish"}[call_id.rstrip("0123456789")]


def heldout(call_id: str) -> bool:
    return call_id in {c[0] for c in HELDOUT}
