import json
import os
from typing import Any

import httpx

from . import costs

BASE_URL = os.getenv("PARSEL_VOICE_SERVICE_URL", "http://172.18.0.1:8105").rstrip("/")
ELEVENLABS_API_KEY = os.getenv("PARSEL_ELEVENLABS_API_KEY", "")
ELEVENLABS_VOICE_ID = os.getenv("PARSEL_ELEVENLABS_VOICE_ID", "")
ELEVENLABS_MODEL = os.getenv("PARSEL_ELEVENLABS_MODEL", "eleven_multilingual_v2")
ELEVENLABS_PROFILE_ID = os.getenv("PARSEL_ELEVENLABS_PROFILE_ID", "6c043b8a0bee")
try:
    ELEVENLABS_VOICE_MAP = json.loads(os.getenv("PARSEL_ELEVENLABS_VOICE_MAP", "{}") or "{}")
except (TypeError, ValueError):
    ELEVENLABS_VOICE_MAP = {}
if not isinstance(ELEVENLABS_VOICE_MAP, dict):
    ELEVENLABS_VOICE_MAP = {}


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


def _elevenlabs_request(text: str, profile_id: str) -> tuple[bytes | None, dict | None]:
    voice_id = str(ELEVENLABS_VOICE_MAP.get(profile_id) or "")
    if not voice_id and profile_id == ELEVENLABS_PROFILE_ID:
        voice_id = ELEVENLABS_VOICE_ID
    if not ELEVENLABS_API_KEY or not voice_id:
        return None, None
    try:
        response = httpx.post(
            f"https://api.elevenlabs.io/v1/text-to-speech/{voice_id}",
            params={"output_format": "mp3_44100_128"},
            headers={"xi-api-key": ELEVENLABS_API_KEY, "Content-Type": "application/json"},
            json={
                "text": text,
                "model_id": ELEVENLABS_MODEL,
                "voice_settings": {
                    "stability": 0.5,
                    "similarity_boost": 0.75,
                    "style": 0.0,
                    "use_speaker_boost": True,
                },
            },
            timeout=300,
        )
        response.raise_for_status()
        credits = None
        try:
            credits = int(response.headers.get("character-cost") or 0)
        except (TypeError, ValueError):
            credits = None
        return (response.content or None), costs.elevenlabs_usage(text, credits)
    except Exception:
        return None, None


def _elevenlabs_synthesize(text: str, profile_id: str) -> bytes | None:
    return _elevenlabs_request(text, profile_id)[0]

def elevenlabs_ready() -> bool:
    return bool(ELEVENLABS_API_KEY and (ELEVENLABS_VOICE_ID or ELEVENLABS_VOICE_MAP.get(ELEVENLABS_PROFILE_ID)))


def synthesize_elevenlabs_with_usage(text: str, profile_id: str | None = None) -> tuple[bytes | None, dict | None]:
    if not (text or "").strip():
        return None, None
    return _elevenlabs_request(text, profile_id or ELEVENLABS_PROFILE_ID)


def synthesize_elevenlabs(text: str, profile_id: str | None = None) -> bytes | None:
    return synthesize_elevenlabs_with_usage(text, profile_id)[0]


def synthesize_with_usage(text: str, profile_id: str, language: str = "tr", speed: float = 0.95) -> tuple[bytes | None, dict | None]:
    if not profile_id or not (text or "").strip():
        return None, None
    audio, usage = _elevenlabs_request(text, profile_id)
    if audio:
        return audio, usage
    try:
        response = httpx.post(
            f"{BASE_URL}/tts",
            json={"text": text, "profile_id": profile_id, "language": language, "speed": speed},
            timeout=1200,
        )
        response.raise_for_status()
        return response.content, None
    except Exception:
        return None, None


def synthesize_local_with_usage(text: str, profile_id: str, language: str = "tr", speed: float = 0.95) -> tuple[bytes | None, None]:
    if not profile_id or not (text or "").strip():
        return None, None
    try:
        response = httpx.post(
            f"{BASE_URL}/tts",
            json={"text": text, "profile_id": profile_id, "language": language, "speed": speed},
            timeout=1200,
        )
        response.raise_for_status()
        return response.content, None
    except Exception:
        return None, None


def synthesize(text: str, profile_id: str, language: str = "tr", speed: float = 0.95) -> bytes | None:
    return synthesize_with_usage(text, profile_id, language, speed)[0]
