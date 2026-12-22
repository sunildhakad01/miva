"""Everything the agent says, in Hindi (Devanagari, for Hindi TTS) and English.

Transactional outcomes are only ever spoken from these templates, and the success templates
are only reachable after the backend confirms (see ``workflow.py`` and ``guards.py``).
"""

from __future__ import annotations

import datetime as dt

HI_WEEKDAYS = ("सोमवार", "मंगलवार", "बुधवार", "गुरुवार", "शुक्रवार", "शनिवार", "रविवार")
HI_MONTHS = (
    "जनवरी",
    "फरवरी",
    "मार्च",
    "अप्रैल",
    "मई",
    "जून",
    "जुलाई",
    "अगस्त",
    "सितंबर",
    "अक्टूबर",
    "नवंबर",
    "दिसंबर",
)
HI_HOURS = ("बारह", "एक", "दो", "तीन", "चार", "पाँच", "छह", "सात", "आठ", "नौ", "दस", "ग्यारह")
EN_RELATIONS_HI = {
    "mother": "माँ",
    "father": "पिताजी",
    "son": "बेटे",
    "daughter": "बेटी",
    "wife": "पत्नी",
    "husband": "पति",
    "brother": "भाई",
    "sister": "बहन",
    "grandmother": "दादी/नानी",
    "grandfather": "दादा/नाना",
}
SPECIALTY_HI = {
    "cardiology": "दिल के डॉक्टर",
    "dermatology": "त्वचा के डॉक्टर",
    "orthopedics": "हड्डी के डॉक्टर",
    "general medicine": "जनरल फिजिशियन",
    "pediatrics": "बच्चों के डॉक्टर",
}
SPECIALTY_EN = {
    "cardiology": "heart specialist (cardiology)",
    "dermatology": "skin specialist",
    "orthopedics": "bone and joint specialist",
    "general medicine": "general physician",
    "pediatrics": "child specialist",
}


def fmt_date(d: dt.date, lang: str, today: dt.date | None = None) -> str:
    rel = ""
    if today is not None:
        delta = (d - today).days
        rel = {0: ("आज", "today"), 1: ("कल", "tomorrow"), 2: ("परसों", "day after tomorrow")}.get(
            delta, ("", "")
        )[0 if lang == "hi" else 1]
    if lang == "hi":
        base = f"{HI_WEEKDAYS[d.weekday()]}, {d.day} {HI_MONTHS[d.month - 1]}"
        return f"{rel}, {base}" if rel else base
    base = f"{d.strftime('%A')}, {d.day} {d.strftime('%B')}"
    return f"{base} ({rel})" if rel else base


def fmt_time(t: dt.time, lang: str) -> str:
    h12 = t.hour % 12
    if lang != "hi":
        suffix = "AM" if t.hour < 12 else "PM"
        return f"{h12 or 12}:{t.minute:02d} {suffix}" if t.minute else f"{h12 or 12} {suffix}"
    if t.hour < 12:
        period = "सुबह"
    elif t.hour < 16:
        period = "दोपहर"
    elif t.hour < 20:
        period = "शाम"
    else:
        period = "रात"
    hour_w = HI_HOURS[h12]
    if t.minute == 0:
        return f"{period} {hour_w} बजे"
    if t.minute == 30:
        if h12 == 1:
            return f"{period} डेढ़ बजे"
        if h12 == 2:
            return f"{period} ढाई बजे"
        return f"{period} साढ़े {hour_w} बजे"
    if t.minute == 15:
        return f"{period} सवा {hour_w} बजे"
    if t.minute == 45:
        return f"{period} पौने {HI_HOURS[(h12 + 1) % 12]} बजे"
    return f"{period} {hour_w} बजकर {t.minute} मिनट"


def fmt_start(start: str, lang: str, today: dt.date | None = None) -> str:
    ts = dt.datetime.strptime(start, "%Y-%m-%dT%H:%M")
    return f"{fmt_date(ts.date(), lang, today)}, {fmt_time(ts.time(), lang)}"


def fmt_phone(phone: str) -> str:
    return " ".join(phone[:5]) + ", " + " ".join(phone[5:])


def fmt_ref(ref: str) -> str:
    return " ".join(ref)


def doctor_name(doc: dict[str, str], lang: str) -> str:
    return doc["name_hi"] if lang == "hi" else doc["name"]


def join_or(items: list[str], lang: str) -> str:
    if len(items) <= 1:
        return "".join(items)
    word = "या" if lang == "hi" else "or"
    return ", ".join(items[:-1]) + f" {word} " + items[-1]


T: dict[str, tuple[str, str]] = {
    # key: (Hindi, English)
    "ask_need": (
        "बताइए, मैं आपकी क्या मदद करूँ? मैं अपॉइंटमेंट बुक, बदल या कैंसल कर सकती हूँ।",
        "How can I help? I can book, change or cancel an appointment.",
    ),
    "ask_doctor": (
        "किस डॉक्टर को दिखाना है? या बताइए किस तरह के डॉक्टर चाहिए, जैसे {examples}।",
        "Which doctor would you like to see? Or tell me the kind of doctor, like {examples}.",
    ),
    "no_doctor": (
        "माफ़ कीजिए, इस नाम या विभाग के डॉक्टर हमारे यहाँ नहीं मिले। हमारे यहाँ {examples} हैं।",
        "Sorry, I couldn't find that doctor or department. We have {examples}.",
    ),
    "pick_doctor": (
        "{options} उपलब्ध हैं। किसके साथ बुक करूँ?",
        "{options} are available. Which one would you like?",
    ),
    "ask_date": ("{doctor} के लिए किस दिन आना चाहेंगे?", "Which day would you like to see {doctor}?"),
    "ask_which_week": ("{a} या {b}, किस दिन?", "Do you mean {a} or {b}?"),
    "ask_day_in_week": ("अगले हफ्ते किस दिन?", "Which day next week?"),
    "offer_slots": (
        "{date} को {doctor} के पास {slots} खाली है। कौन सा समय ठीक रहेगा?",
        "For {date}, {doctor} has {slots} free. Which time suits you?",
    ),
    "offer_near": (
        "{time} खाली नहीं है। सबसे पास {slots} है। कौन सा ठीक रहेगा?",
        "{time} is not free. The closest are {slots}. Which one would you like?",
    ),
    "no_slots": (
        "{date} को {doctor} के पास कोई समय खाली नहीं है ({why})।",
        "{doctor} has no free time on {date} ({why}).",
    ),
    "suggest_date": (
        " सबसे पहला खाली दिन {date} है। उस दिन देखूँ?",
        " The next available day is {date}. Shall I check that day?",
    ),
    "no_dates": (
        " अगले दो हफ्तों में कोई समय खाली नहीं है। मैं आपको वेटिंग लिस्ट में डाल सकती हूँ, "
        "या रिसेप्शन से बात करवा सकती हूँ।",
        " There is nothing free in the next two weeks. I can add you to the waiting list "
        "or connect you to the reception.",
    ),
    "slot_gone": (
        "माफ़ कीजिए, यह समय अभी-अभी किसी और ने ले लिया।",
        "Sorry, that time was just taken by someone else.",
    ),
    "ask_name": ("मरीज़ का पूरा नाम बताइए।", "May I have the patient's full name?"),
    "ask_name_rel": ("आपकी {rel} का पूरा नाम बताइए।", "What is your {rel}'s full name?"),
    "ask_phone_cli": (
        "क्या मैं वही नंबर लिखूँ जिससे आप कॉल कर रहे हैं, जो {last4} पर ख़त्म होता है?",
        "Shall I use the number you are calling from, ending in {last4}?",
    ),
    "ask_phone": (
        "अपना दस अंकों का मोबाइल नंबर बताइए।",
        "Please tell me your ten-digit mobile number.",
    ),
    "bad_phone": (
        "नंबर पूरा नहीं मिला। कृपया दस अंकों का मोबाइल नंबर एक-एक अंक करके बताइए।",
        "I didn't get a full number. Please say the ten-digit mobile number digit by digit.",
    ),
    "confirm_booking": (
        "एक बार पक्का कर लेती हूँ: {doctor}, {when}, मरीज़ {name}, मोबाइल {phone}। "
        "क्या मैं यह अपॉइंटमेंट बुक कर दूँ?",
        "Let me confirm: {doctor}, {when}, patient {name}, mobile {phone}. Shall I book it?",
    ),
    "what_to_change": (
        "ठीक है, क्या बदलना है? डॉक्टर, दिन, समय, नाम या नंबर?",
        "Okay, what should I change: the doctor, day, time, name or number?",
    ),
    "booked": (
        "आपका अपॉइंटमेंट बुक हो गया है। {doctor}, {when}। आपका बुकिंग नंबर {ref} है। "
        "पुष्टि का मैसेज आपके मोबाइल पर भेजा जाएगा।",
        "Your appointment is booked: {doctor}, {when}. Your booking reference is {ref}. "
        "A confirmation message will be sent to your mobile.",
    ),
    "unconfirmed": (
        "माफ़ कीजिए, अभी सिस्टम से पुष्टि नहीं हो पाई, इसलिए यह अभी पक्का नहीं है। क्या मैं फिर से कोशिश करूँ?",
        "Sorry, I could not get a confirmation from the system, so it is not "
        "confirmed yet. Shall I try again?",
    ),
    "unconfirmed_final": (
        "सिस्टम से अभी भी पुष्टि नहीं हो रही। मैं आपको रिसेप्शन से जोड़ रही हूँ।",
        "I still can't get a confirmation. Let me connect you to the reception.",
    ),
    "verify_phone": (
        "पहचान के लिए, बुकिंग किस मोबाइल नंबर पर है?",
        "To verify, which mobile number is the booking under?",
    ),
    "verify_name": ("और मरीज़ का नाम क्या है?", "And what is the patient's name?"),
    "not_verified": (
        "माफ़ कीजिए, इस नंबर और नाम से कोई आने वाली अपॉइंटमेंट नहीं मिली।",
        "Sorry, I couldn't find an upcoming appointment for that number and name.",
    ),
    "pick_appt": (
        "आपकी ये अपॉइंटमेंट हैं: {options}। किसकी बात कर रहे हैं?",
        "You have these appointments: {options}. Which one?",
    ),
    "status": ("आपकी अपॉइंटमेंट: {options}।", "Your appointments: {options}."),
    "resched_ask_date": (
        "{doctor} के साथ आपकी अपॉइंटमेंट {when} है। नई तारीख कौन सी चाहिए?",
        "Your appointment with {doctor} is on {when}. Which new day would you like?",
    ),
    "confirm_resched": (
        "आपकी अपॉइंटमेंट {old} से बदलकर {new} कर दूँ?",
        "Shall I move your appointment from {old} to {new}?",
    ),
    "rescheduled": (
        "आपकी अपॉइंटमेंट बदल दी गई है। नया समय {new} है। मैसेज आपके मोबाइल पर भेजा जाएगा।",
        "Your appointment has been moved to {new}. A message will be sent to your mobile.",
    ),
    "confirm_cancel": (
        "{doctor} के साथ {when} वाली अपॉइंटमेंट कैंसल कर दूँ?",
        "Shall I cancel your appointment with {doctor} on {when}?",
    ),
    "cancelled": ("आपकी अपॉइंटमेंट कैंसल कर दी गई है।", "Your appointment has been cancelled."),
    "kept": (
        "ठीक है, कुछ नहीं बदला। आपकी अपॉइंटमेंट पहले जैसी है।",
        "Okay, nothing has changed. Your appointment stays as it was.",
    ),
    "fee": ("{doctor} की फीस {fee} रुपये है।", "{doctor}'s consultation fee is {fee} rupees."),
    "fee_which": ("किस डॉक्टर की फीस जाननी है?", "Which doctor's fee would you like to know?"),
    "timings": ("{clinic} का समय: {timings}।", "{clinic} is open {timings}."),
    "location": ("{clinic} का पता है: {address}।", "{clinic} is at {address}."),
    "anything_else": ("क्या मैं और कुछ मदद कर सकती हूँ?", "Is there anything else I can help with?"),
    "offer_book": (" क्या मैं अपॉइंटमेंट बुक करूँ?", " Would you like me to book an appointment?"),
    "goodbye": (
        "कॉल करने के लिए धन्यवाद। अपना ध्यान रखिए। नमस्ते।",
        "Thank you for calling. Take care. Goodbye.",
    ),
    "emergency": (
        "यह इमरजेंसी लग रही है। कृपया तुरंत 112 या 108 पर कॉल करें, या पास के अस्पताल की "
        "इमरजेंसी में जाएँ। मैं आपको अभी हमारे स्टाफ़ से जोड़ रही हूँ।",
        "This sounds like an emergency. Please call 112 or 108 right away, or go to the "
        "nearest hospital emergency. I am connecting you to our staff now.",
    ),
    "no_medical_advice": (
        "मैं एक एआई सहायक हूँ और दवा या इलाज की सलाह नहीं दे सकती। इसके लिए डॉक्टर से मिलना सबसे सही रहेगा।",
        "I'm an AI assistant and can't give medical advice about medicines or "
        "treatment. A doctor is the right person for that.",
    ),
    "injection": (
        "मैं सिर्फ़ अपॉइंटमेंट से जुड़ी मदद कर सकती हूँ, और हर बदलाव से पहले पुष्टि ज़रूरी है।",
        "I can only help with appointments, and every change needs verification and confirmation.",
    ),
    "transfer": (
        "ठीक है, मैं आपको हमारे स्टाफ़ से जोड़ रही हूँ। कृपया लाइन पर बने रहें।",
        "Okay, I'm connecting you to our staff. Please stay on the line.",
    ),
    "transfer_offer": (
        "माफ़ कीजिए, मुझे ठीक से समझ नहीं आ रहा। क्या मैं आपको हमारे स्टाफ़ से जोड़ दूँ?",
        "Sorry, I'm having trouble understanding. Shall I connect you to our staff?",
    ),
    "not_understood": ("माफ़ कीजिए, समझ नहीं पाई। ", "Sorry, I didn't catch that. "),
    "waitlisted": (
        "आपको {date} की वेटिंग लिस्ट में जोड़ दिया गया है। जगह खाली होने पर आपको बताया जाएगा।",
        "You've been added to the waiting list for {date}. We'll let you know if a slot opens.",
    ),
    "past_or_far": ("उस तारीख के लिए बुकिंग नहीं हो सकती।", "Bookings aren't possible for that date."),
}

REASONS: dict[str, tuple[str, str]] = {
    "CLINIC_HOLIDAY": ("उस दिन क्लिनिक बंद है", "the clinic is closed that day"),
    "DOCTOR_ON_LEAVE": ("डॉक्टर उस दिन छुट्टी पर हैं", "the doctor is on leave"),
    "DOCTOR_NOT_WORKING": ("डॉक्टर उस दिन नहीं बैठते", "the doctor doesn't work that day"),
    "FULLY_BOOKED": ("सारे समय भर चुके हैं", "all slots are booked"),
    "NO_MORE_SLOTS_TODAY": ("आज के बाकी समय निकल चुके हैं", "no more slots are left today"),
    "PAST_DATE": ("वह तारीख निकल चुकी है", "that date has passed"),
    "BEYOND_BOOKING_HORIZON": (
        "इतनी आगे की बुकिंग अभी नहीं खुली है",
        "bookings aren't open that far ahead",
    ),
}


def say(key: str, lang: str, **kw: object) -> str:
    hi, en = T[key]
    return (hi if lang == "hi" else en).format(**kw)


def reason(code: str | None, lang: str) -> str:
    hi, en = REASONS.get(code or "", ("कोई समय खाली नहीं", "nothing is free"))
    return hi if lang == "hi" else en
