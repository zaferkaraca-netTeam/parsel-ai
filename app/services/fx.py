import os
import re
import time

import httpx

_URL = "https://www.doviz.com/doviz-cevirici/1-dolar-ne-kadar"
_FALLBACK = 51.04
_CACHE_SECONDS = 900
_cache_value: float | None = None
_cache_at = 0.0


def _env_fallback() -> float:
    try:
        return float(os.getenv("PARSEL_USD_TRY_KAPALICARSI", str(_FALLBACK)) or _FALLBACK)
    except (TypeError, ValueError):
        return _FALLBACK


def _parse(text: str) -> float | None:
    match = re.search(
        r"Kapal[ıi][cç]ar[şs][ıi]\s+Amerikan\s+Dolar[ıi].*?al[ıi][şs]\s*([\d.,]+)\s*;\s*sat[ıi][şs]\s*([\d.,]+)",
        text,
        re.S,
    )
    if not match:
        return None
    raw = match.group(2).strip().replace(".", "").replace(",", ".")
    try:
        value = float(raw)
    except ValueError:
        return None
    return value if value > 0 else None


def usd_try_selling() -> float:
    global _cache_value, _cache_at
    now = time.time()
    if _cache_value and now - _cache_at < _CACHE_SECONDS:
        return _cache_value
    try:
        response = httpx.get(
            _URL,
            headers={"User-Agent": "Mozilla/5.0 (compatible; ParselAI/1.0)"},
            timeout=12,
            follow_redirects=True,
        )
        response.raise_for_status()
        value = _parse(response.text)
        if value:
            _cache_value = value
            _cache_at = now
            return value
    except Exception:
        pass
    if _cache_value:
        return _cache_value
    return _env_fallback()
