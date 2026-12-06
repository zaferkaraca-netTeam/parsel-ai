"""Türkçe yer adları için güvenli başlık biçimlendirme."""
import re
from typing import Any

# Kaynak veride ASCII'ye düşmüş yaygın yer adları.
_CORRECTIONS = {
    "istanbul": "İstanbul",
    "ıstanbul": "İstanbul",
    "kadiköy": "Kadıköy",
    "bakirköy": "Bakırköy",
    "sariyer": "Sarıyer",
    "bostanci": "Bostancı",
    "ıbrahimağa": "İbrahimağa",
    "ibrahimağa": "İbrahimağa",
    "kozyataği": "Kozyatağı",
    "kavakli dere": "Kavaklı Dere",
    "kavaklı dere": "Kavaklı Dere",
    "ümraniye": "Ümraniye",
    "keçiören": "Keçiören",
    "çankaya": "Çankaya",
    "etimesgut": "Etimesgut",
    "polatli": "Polatlı",
    "polatlı": "Polatlı",
    "akyurt": "Akyurt",
    "mamak": "Mamak",
    "altindağ": "Altındağ",
    "altındağ": "Altındağ",
}


def _lower(value: str) -> str:
    return value.replace("I", "ı").replace("İ", "i").lower()


def _upper_first(value: str) -> str:
    if not value:
        return value
    first = value[0]
    if first == "i":
        first = "İ"
    elif first == "ı":
        first = "I"
    else:
        first = first.upper()
    return first + value[1:]


def tr_title(value: Any) -> str:
    """Türkçe kurallarıyla başlık biçimlendirir; parantez/tireyi korur."""
    if value is None:
        return ""
    text = str(value).strip()
    if not text:
        return ""
    text = _lower(text)
    correction = _CORRECTIONS.get(text)
    if correction:
        return correction

    def fix_word(match: re.Match[str]) -> str:
        word = match.group(0)
        key = _lower(word)
        known = _CORRECTIONS.get(key)
        if known:
            return known
        return _upper_first(key)

    return re.sub(r"[^\W\d_]+", fix_word, text, flags=re.UNICODE)
