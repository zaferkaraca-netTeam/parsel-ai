import os
from typing import Any

import httpx

BASE_URL = os.getenv("PARSEL_VOICE_SERVICE_URL", "http://172.18.0.1:8105").rstrip("/")


def list_profiles() -> list[dict[str, Any]]:
    try:
        response = httpx.get(f"{BASE_URL}/profiles", timeout=15)
        response.raise_for_status()
        profiles = response.json().get("profiles") or []
        return [
            {
                "id": str(item.get("id") or ""),
                "name": str(item.get("name") or "Ses profili"),
                "created_at": item.get("created_at"),
                "reference": item.get("reference"),
            }
            for item in profiles
            if item.get("id")
        ]
    except Exception:
        return []


def delete_profile(profile_id: str) -> bool:
    try:
        response = httpx.delete(f"{BASE_URL}/profiles/{profile_id}", timeout=30)
        return response.status_code < 300
    except Exception:
        return False


def create_profile(name: str, filename: str, data: bytes) -> dict[str, Any] | None:
    try:
        response = httpx.post(
            f"{BASE_URL}/profiles",
            data={"name": name},
            files={"file": (filename or "reference.wav", data, "audio/wav")},
            timeout=180,
        )
        response.raise_for_status()
        payload = response.json()
        if not payload.get("id"):
            return None
        return {"id": str(payload["id"]), "name": str(payload.get("name") or name)}
    except Exception:
        return None


def synthesize(text: str, profile_id: str, language: str = "tr", speed: float = 0.95) -> bytes | None:
    if not profile_id or not (text or "").strip():
        return None
    try:
        response = httpx.post(
            f"{BASE_URL}/tts",
            json={"text": text, "profile_id": profile_id, "language": language, "speed": speed},
            timeout=1200,
        )
        response.raise_for_status()
        return response.content
    except Exception:
        return None
