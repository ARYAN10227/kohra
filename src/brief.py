"""The driver brief: a short spoken message built from the advice.

Code decides, AI only words. The template is always built first. Bedrock may reword it,
but its text is used only if every number in it is one the engine computed and every
stretch name is kept. Otherwise the template is used and the page says why.
"""

import re

DEVANAGARI_DIGITS = str.maketrans("०१२३४५६७८९", "0123456789")
NAMES_HI = {
    "Greater Noida": "ग्रेटर नोएडा", "Jewar": "जेवर", "Tappal": "टप्पल", "Tappal–Mant": "टप्पल–मांट",
    "Mant": "मांट", "Mathura": "मथुरा", "Baldev": "बलदेव", "Agra": "आगरा",
}


def _hhmm(iso):
    return iso[11:16] if iso else None


def _names(legs, lang):
    names = [leg["name"] for leg in legs]
    if lang == "hi":
        names = [NAMES_HI.get(n, n) for n in names]
    return ", ".join(names)


def template(advice, lang="hi"):
    dep = _hhmm(advice["departure"])
    red, amber = advice["red"], advice["amber"]
    clear = _hhmm(advice["earliest_clear"])
    if advice["verdict"] == "wait":
        km = f"{red[0]['from_km']}–{red[-1]['to_km']}"
        t1, t2 = _hhmm(red[0]["arrive"]), _hhmm(red[-1]["arrive"])
        if lang == "hi":
            when = f"लगभग {t1} बजे" if t1 == t2 else f"लगभग {t1} से {t2} के बीच"
            text = (f"कोहरा चेतावनी। {dep} बजे निकलने पर {_names(red, lang)} के पास, किलोमीटर {km} पर, "
                    f"{when} घना कोहरा मिलने की आशंका है।")
            text += f" बिना घने कोहरे के निकलने का सबसे पहला समय {clear} बजे है।" if clear else " अगले कुछ घंटों में कोहरा-मुक्त समय नहीं दिख रहा।"
        else:
            when = f"at about {t1}" if t1 == t2 else f"between about {t1} and {t2}"
            text = f"Fog warning. Leaving at {dep}, expect dense fog near {_names(red, lang)}, km {km}, {when}."
            text += f" The earliest departure without dense fog is {clear}." if clear else " No fog-free departure in the next few hours."
    elif advice["verdict"] == "caution":
        if lang == "hi":
            where = f" {_names(amber, lang)} पर कोहरा हो सकता है।" if amber else ""
            text = f"सावधानी। {dep} बजे निकलने पर घना कोहरा अपेक्षित नहीं है।{where} फ़ॉग लाइट जलाएँ और आगे की गाड़ी से दूरी रखें।"
        else:
            where = f" Fog is possible near {_names(amber, lang)}." if amber else ""
            text = f"Caution. Leaving at {dep}, no dense fog is expected.{where} Use fog lights and keep your distance."
    else:
        text = (f"{dep} बजे निकलने पर पूरे रास्ते घने कोहरे की आशंका नहीं है।" if lang == "hi"
                else f"Leaving at {dep}, no fog is expected on the route.")
    return text


def numbers_in(text):
    return re.findall(r"\d+", text.translate(DEVANAGARI_DIGITS))


def allowed_numbers(advice):
    """The only numbers a reworded brief may contain: those in the template (either language),
    with or without a leading zero."""
    tokens = set()
    for lang in ("hi", "en"):
        for n in numbers_in(template(advice, lang)):
            tokens.update({n, str(int(n))})
    return tokens


def check(text, advice, lang="hi"):
    """Return None if the AI text is safe to use, else the reason it is not."""
    if not text or len(text) > 600:
        return "empty or too long"
    allowed = allowed_numbers(advice)
    extra = [n for n in numbers_in(text) if n not in allowed]
    if extra:
        return f"number not from the engine: {extra[0]}"
    must_have = set(numbers_in(template(advice, lang)))
    missing = [n for n in must_have if n not in set(numbers_in(text))]
    if missing:
        return f"dropped a number: {missing[0]}"
    names = advice["red"] or advice["amber"]
    for leg in names:
        name = NAMES_HI.get(leg["name"], leg["name"]) if lang == "hi" else leg["name"]
        if name not in text:
            return f"dropped a place: {leg['name']}"
    return None


PROMPT = """You rewrite a fog warning for an Indian bus driver so it sounds natural when read aloud.
Language: {language}. Keep it to at most three short sentences.
Keep every number, time and place name exactly as written. Do not add any number, time, speed or advice that is not in the message.
Return only the rewritten message.

Message:
{text}"""


def bedrock_unavailable(exc):
    """One plain reason for a Bedrock call that failed. An account that is not allowed to use
    Bedrock answers AccessDeniedException or ValidationException "Operation not allowed"."""
    name = type(exc).__name__
    if name == "AccessDeniedException" or (name == "ValidationException" and "not allowed" in str(exc).lower()):
        return f"Bedrock not enabled on this AWS account ({name})"
    return f"Bedrock unavailable ({name})"


def word_with_bedrock(client, model_id, advice, lang="hi"):
    """Ask Bedrock to reword the template. Returns (text, source, reason)."""
    base = template(advice, lang)
    try:
        resp = client.converse(
            modelId=model_id,
            messages=[{"role": "user", "content": [{"text": PROMPT.format(
                language="Hindi (Devanagari script)" if lang == "hi" else "English", text=base)}]}],
            inferenceConfig={"maxTokens": 300, "temperature": 0.3},
        )
        text = resp["output"]["message"]["content"][0]["text"].strip()
    except Exception as exc:  # Bedrock blocked, throttled or slow: say so, use the template
        return base, "template", bedrock_unavailable(exc)
    reason = check(text, advice, lang)
    if reason:
        return base, "template", f"Bedrock text rejected: {reason}"
    return text, "bedrock", None


VOICES = {"hi": ("Kajal", "hi-IN"), "en": ("Kajal", "en-IN")}


def speak(polly, text, lang="hi"):
    voice, code = VOICES[lang]
    resp = polly.synthesize_speech(Text=text, OutputFormat="mp3", VoiceId=voice, LanguageCode=code, Engine="neural")
    return resp["AudioStream"].read()
