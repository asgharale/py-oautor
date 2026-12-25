import re
import wave
from functools import lru_cache
from io import BytesIO
from pathlib import Path

from django.conf import settings

from .assessment import LOCALIZED_DIGITS


# Ganji uses eSpeak's Persian phonemizer. Clarify vowels only in math contexts.
MATH_READINGS = {
    "ارزش مکانی": "ارزشِ مکانی",
    "اعداد طبیعی": "اعدادِ طبیعی",
    "مضرب مشترک": "مضربِ مشترک",
    "عدد مرکب": "عددِ مرکب",
    "عامل اول": "عاملِ اول",
    "دهگان": "دَهگان",
    "صدگان": "صَدگان",
}


class SpeechUnavailable(Exception):
    pass


def voice_path():
    if not settings.PYOAUTOR_TTS_MODEL:
        return None
    model = Path(settings.PYOAUTOR_TTS_MODEL)
    if model.suffix == ".onnx" and model.is_file() and Path(str(model) + ".json").is_file():
        return model
    return None


def spoken_text(text):
    from num2words import num2words

    text = re.sub(r"!\[[^\]]*\]\([^)]*\)|##[^#]+##", "", text)
    text = re.sub(r"\[([^\]]+)\]\([^)]*\)", r"\1", text)
    def say_interval(match):
        begin, lower, upper, end = match.groups()
        left = "کروشه باز" if begin == "[" else "پرانتز باز"
        right = "کروشه بسته" if end == "]" else "پرانتز بسته"
        return f" {left} از {lower} تا {upper} {right} "

    text = re.sub(
        r"(?<=\$)([([])([^,$]+),\s*([^,$]+)([)\]])(?=\$)",
        lambda match: say_interval(match) if r"\infty" in match[0] else match[0],
        text,
    )
    text = text.translate(LOCALIZED_DIGITS).translate(str.maketrans("يك", "یک", "ـ"))
    text = text.replace(r"{,}", ",").replace("$", "")
    text = text.replace(r"\infty", " بی‌نهایت ").replace(r"\pi", " پی ").replace(r"\%", " درصد ")
    text = re.sub(r"\bگرد(?=\s+(?:کن|کرد|شد))", "گِرد", text)
    text = re.sub(r"\b(عدد|رقم|جایگاه)\s+(?=\d)", r"\1ِ ", text)
    for written, spoken in MATH_READINGS.items():
        text = re.sub(rf"\b{written}\b", spoken, text)
    text = re.sub(r"\\(?:left|right)\b", "", text)
    text = re.sub(r"\{(\([^{}]+\))\}(?=\^)", r"\1", text)
    text = re.sub(r"\\quad\s*\?\s*\\quad", " جای خالی ", text)
    text = re.sub(r"\|([^|]+)\|", r" قدر مطلقِ \1، ", text)
    text = re.sub(r"(?<=\d)\\frac", r" ضرب در \\frac", text)
    # Read inner fractions first, keeping the outer numerator and denominator distinct.
    while True:
        text, changes = re.subn(
            r"\\(?:d?frac)\{([^{}]+)\}\{([^{}]+)\}",
            r" کسرِ \1 روی \2، ", text,
        )
        if not changes:
            break
    text = re.sub(r"\\sqrt\{([^{}]+)\}", r" جذرِ \1 ", text)
    for symbol, phrase in {
        r"\leq": "کوچک‌تر یا مساوی", r"\geq": "بزرگ‌تر یا مساوی",
        r"\neq": "نامساوی با", ">": "بزرگ‌تر از", "<": "کوچک‌تر از",
    }.items():
        text = text.replace(symbol, f" {phrase} ")
    variables = {
        "x": "ایکس", "y": "وای", "z": "زِد", "a": "اِی", "b": "بی", "p": "پی",
        "c": "سی", "d": "دی", "m": "اِم", "n": "اِن", "q": "کیو", "r": "آر",
        "u": "یو", "C": "سی", "F": "اِف", "e": "ای", "f": "اِف", "g": "جی",
        "h": "اِچ", "i": "آی", "j": "جِی", "k": "کِی", "l": "اِل", "o": "اُ",
        "s": "اِس", "t": "تی", "v": "وی", "w": "دابلیو",
        "A": "اِی", "H": "اِچ", "I": "آی", "L": "اِل", "P": "پی", "V": "وی", "W": "دابلیو",
    }
    text = re.sub(r"\\operatorname\{([^{}]+)\}", r"\1", text)
    text = text.replace(r"\times", "×").replace(r"\cdot", "×").replace(r"\div", "÷")
    text = re.sub(r"(?<=[0-9a-zA-Z)])\s*(?=[a-zA-Z(])", " ضرب در ", text)
    text = re.sub(r"\b[a-zA-Z]\b", lambda m: variables.get(m[0], m[0]), text)
    text = text.replace("(", " پرانتز باز ").replace(")", " پرانتز بسته ")
    text = re.sub(r"\^(?:\{(\d+)\}|(\d+))", r" به توان \1\2 ", text)
    for symbol, spoken in {
        "×": " ضرب در ", "÷": " تقسیم بر ", "/": " تقسیم بر ",
        "+": " به علاوه ", "−": " منهای ", "-": " منهای ", "=": " مساوی است با ",
        "^": " به توان ", "%": " درصد ", "٪": " درصد ",
    }.items():
        text = text.replace(symbol, spoken)

    def say_number(match):
        whole, dot, decimal = match[0].replace(",", "").partition(".")
        if len(whole) > 18 or (len(whole) > 1 and whole.startswith("0")):
            name = " ".join(num2words(int(digit), lang="fa") for digit in whole)
        else:
            name = num2words(int(whole), lang="fa")
        if dot:
            name += " ممیز " + " ".join(num2words(int(digit), lang="fa") for digit in decimal)
        return name

    text = re.sub(r"\d+(?:,\d{3})*(?:\.\d+)?", say_number, text)
    text = re.sub(r"[{}*_#]", "", text)
    return " ".join(text.split())


@lru_cache(maxsize=1)
def load_voice(path):
    from piper_tts import PiperVoice

    return PiperVoice.load(path)


@lru_cache(maxsize=12)
def render_audio(path, text):
    from piper_tts import SynthesisConfig

    buffer = BytesIO()
    with wave.open(buffer, "wb") as target:
        load_voice(path).synthesize_wav(
            text, target, syn_config=SynthesisConfig(
                length_scale=1.12, noise_scale=0.45, noise_w_scale=0.35, sentence_silence=0.25,
            ),
        )
    return buffer.getvalue()


def synthesize(text):
    path = voice_path()
    if path is None or not text.strip() or len(text) > 700:
        raise SpeechUnavailable
    try:
        audio = render_audio(str(path), spoken_text(text))
    except (ImportError, OSError, ValueError, RuntimeError) as error:
        raise SpeechUnavailable from error
    if len(audio) <= 44:
        raise SpeechUnavailable
    return audio
