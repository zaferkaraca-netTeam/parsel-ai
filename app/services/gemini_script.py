import json
import os
from typing import Any

import httpx

from . import costs

GOOGLE_API_KEY = os.getenv("GOOGLE_API_KEY", "").strip()
MODEL = os.getenv("PARSEL_GEMINI_MODEL", "gemini-2.5-flash").strip()


def ready() -> bool:
    return bool(GOOGLE_API_KEY)


def _facts(data: dict[str, Any], narration: str) -> str:
    parcel = data.get("parcel") or {}
    geometry = data.get("geometry") or {}
    zoning = data.get("zoning") or data.get("keos") or {}
    plan = (zoning.get("plan") or [{}])[0]
    facts = {
        "il": parcel.get("il"),
        "ilce": parcel.get("ilce"),
        "mahalle": parcel.get("mahalle"),
        "ada": parcel.get("ada"),
        "parsel": parcel.get("parsel"),
        "alan_m2": parcel.get("alan") or geometry.get("area_m2"),
        "bina": data.get("building_name"),
        "plan_fonksiyonu": plan.get("label"),
        "max_kat": plan.get("max_floors"),
        "taks": zoning.get("taks"),
        "kaks": zoning.get("kaks"),
        "kaynak": zoning.get("source"),
        "mevcut_anlatim": narration,
    }
    return json.dumps(facts, ensure_ascii=False, default=str)


def generate_with_usage(data: dict[str, Any], narration: str) -> tuple[str | None, dict | None]:
    if not ready():
        return None, None
    prompt = (
        "Aşağıdaki parsel bilgilerini kullanarak Türkçe, akıcı ve kısa bir tanıtım "
        "anlatımı yaz. Yalnızca verilen bilgileri kullan; yeni imar, fiyat, kat veya "
        "hukuki iddia ekleme. 45-70 kelime arasında, iki-üç cümlelik bir metin olsun. "
        "Son cümlede bilgilerin bilgi amaçlı olduğunu ve resmî imar belgesi yerine "
        "geçmediğini belirt. Sadece anlatım metnini döndür; başlık, madde işareti veya "
        "açıklama ekleme.\n\n"
        f"VERİ: {_facts(data, narration)}"
    )
    try:
        response = httpx.post(
            f"https://generativelanguage.googleapis.com/v1beta/models/{MODEL}:generateContent",
            params={"key": GOOGLE_API_KEY},
            headers={"Content-Type": "application/json"},
            json={
                "contents": [{"parts": [{"text": prompt}]}],
                "generationConfig": {"temperature": 0.45, "maxOutputTokens": 350},
            },
            timeout=90,
        )
        response.raise_for_status()
        payload = response.json()
        text = "".join(
            part.get("text", "")
            for part in (payload.get("candidates") or [{}])[0].get("content", {}).get("parts", [])
        ).strip()
        text = text.strip("` \n\"'")
        usage_meta = payload.get("usageMetadata") or {}
        usage = costs.gemini_usage(
            usage_meta.get("promptTokenCount") or 0,
            usage_meta.get("candidatesTokenCount") or 0,
        )
        return (text or None), usage
    except Exception:
        return None, None


def generate(data: dict[str, Any], narration: str) -> str | None:
    return generate_with_usage(data, narration)[0]
