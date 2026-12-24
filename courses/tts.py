import re
import wave
from functools import lru_cache
from io import BytesIO
from pathlib import Path

from django.conf import settings

from .assessment import LOCALIZED_DIGITS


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
    text = text.translate(LOCALIZED_DIGITS).replace(r"{,}", ",").replace("$", "")
    text = re.sub(r"\\(?:left|right)\b", "", text)
    text = re.sub(r"\\(?:d?frac)\{([^{}]+)\}\{([^{}]+)\}", r"\1 تقسیم بر \2", text)
    text = re.sub(r"\\sqrt\{([^{}]+)\}", r"جذر \1", text)
    text = re.sub(r"\^\{?2\}?(?!\d)", " به توان دو ", text)
    for symbol, spoken in {
        r"\times": " ضرب در ", r"\cdot": " ضرب در ", "×": " ضرب در ",
        r"\div": " تقسیم بر ", "÷": " تقسیم بر ", "/": " تقسیم بر ",
        "+": " به علاوه ", "−": " منهای ", "-": " منهای ", "=": " مساوی است با ",
        "^": " به توان ", "%": " درصد ", "٪": " درصد ",
    }.items():
        text = text.replace(symbol, spoken)

    def say_number(match):
        whole, dot, decimal = match[0].replace(",", "").partition(".")
        if len(whole) > 18 or len(decimal) > 12:
            return " ".join(num2words(int(digit), lang="fa") for digit in whole + decimal)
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
