import hashlib
import re
import unicodedata

PUNCT = set("!\"#$%&'()*+,-./:;<=>?@[\\]^_`{|}~")
CJK_PUNCT = set("，。！？；：、“”‘’（）【】《》〈〉—…·")


def fingerprint(stem: str) -> str:
    text = unicodedata.normalize("NFKC", stem or "")
    text = re.sub(r"\s+", "", text)
    text = "".join(ch for ch in text if ch not in PUNCT and ch not in CJK_PUNCT)
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def decide(memory: dict | None, confidence: float, threshold: float) -> str:
    if memory is None:
        return "solve"
    if confidence >= threshold:
        return "reuse"
    return "verify"
