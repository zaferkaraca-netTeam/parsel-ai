from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from urllib.parse import urlencode

import httpx

AUTH_URL = "https://accounts.google.com/o/oauth2/v2/auth"
TOKEN_URL = "https://oauth2.googleapis.com/token"
REVOKE_URL = "https://oauth2.googleapis.com/revoke"
CHANNEL_URL = "https://www.googleapis.com/youtube/v3/channels"
UPLOAD_URL = "https://www.googleapis.com/upload/youtube/v3/videos"
SCOPE = "https://www.googleapis.com/auth/youtube.force-ssl"

CLIENT_ID = os.getenv("PARSEL_GOOGLE_OAUTH_CLIENT_ID", "").strip()
CLIENT_SECRET = os.getenv("PARSEL_GOOGLE_OAUTH_CLIENT_SECRET", "").strip()
REDIRECT_URI = os.getenv(
    "PARSEL_GOOGLE_OAUTH_REDIRECT_URI",
    "https://parsel.zk.net.tr/profile/youtube/callback",
).strip()
STATE_SECRET = os.getenv("PARSEL_OAUTH_STATE_SECRET", "").strip()


def configured() -> bool:
    return bool(CLIENT_ID and CLIENT_SECRET and REDIRECT_URI and STATE_SECRET)


def _b64(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).decode().rstrip("=")


def _unb64(value: str) -> bytes:
    return base64.urlsafe_b64decode(value + "=" * (-len(value) % 4))


def sign_state(username: str) -> str:
    if not STATE_SECRET:
        raise RuntimeError("YouTube OAuth state anahtarı tanımlı değil.")
    payload = _b64(json.dumps({
        "u": username,
        "iat": int(time.time()),
        "n": os.urandom(12).hex(),
    }, separators=(",", ":")).encode())
    signature = hmac.new(STATE_SECRET.encode(), payload.encode(), hashlib.sha256).digest()
    return f"{payload}.{_b64(signature)}"


def verify_state(state: str, max_age: int = 900) -> str:
    if not STATE_SECRET or not state:
        raise RuntimeError("Geçersiz OAuth state.")
    try:
        payload, signature = state.split(".", 1)
        expected = hmac.new(STATE_SECRET.encode(), payload.encode(), hashlib.sha256).digest()
        if not hmac.compare_digest(signature, _b64(expected)):
            raise ValueError("signature")
        data = json.loads(_unb64(payload))
        username = str(data.get("u") or "")
        issued = int(data.get("iat") or 0)
        if not username or abs(time.time() - issued) > max_age:
            raise ValueError("expired")
        return username
    except Exception as exc:
        raise RuntimeError("OAuth state doğrulanamadı.") from exc


def authorization_url(state: str) -> str:
    if not configured():
        raise RuntimeError("YouTube OAuth yapılandırılmamış.")
    query = urlencode({
        "client_id": CLIENT_ID,
        "redirect_uri": REDIRECT_URI,
        "response_type": "code",
        "scope": SCOPE,
        "access_type": "offline",
        "prompt": "consent",
        "include_granted_scopes": "true",
        "state": state,
    })
    return f"{AUTH_URL}?{query}"


def exchange_code(code: str) -> dict[str, Any]:
    with httpx.Client(timeout=30) as client:
        response = client.post(TOKEN_URL, data={
            "code": code,
            "client_id": CLIENT_ID,
            "client_secret": CLIENT_SECRET,
            "redirect_uri": REDIRECT_URI,
            "grant_type": "authorization_code",
        })
        response.raise_for_status()
        return response.json()


def refresh_token(refresh_token: str) -> dict[str, Any]:
    with httpx.Client(timeout=30) as client:
        response = client.post(TOKEN_URL, data={
            "refresh_token": refresh_token,
            "client_id": CLIENT_ID,
            "client_secret": CLIENT_SECRET,
            "grant_type": "refresh_token",
        })
        response.raise_for_status()
        return response.json()


def channel_info(access_token: str) -> dict[str, str]:
    with httpx.Client(timeout=30) as client:
        response = client.get(
            CHANNEL_URL,
            params={"part": "snippet", "mine": "true"},
            headers={"Authorization": f"Bearer {access_token}"},
        )
        response.raise_for_status()
        items = response.json().get("items") or []
        if not items:
            raise RuntimeError("Bu Google hesabına bağlı YouTube kanalı bulunamadı.")
        item = items[0]
        return {
            "channel_id": str(item.get("id") or ""),
            "channel_title": str((item.get("snippet") or {}).get("title") or ""),
        }


def revoke(token: str) -> None:
    try:
        with httpx.Client(timeout=15) as client:
            client.post(REVOKE_URL, data={"token": token})
    except Exception:
        pass


def upload_video(
    access_token: str,
    video_path: Path,
    title: str,
    description: str,
    privacy_status: str = "public",
    tags: list[str] | None = None,
    cover_path: Path | None = None,
) -> dict[str, str]:
    if privacy_status not in {"private", "unlisted", "public"}:
        privacy_status = "private"
    video_path = Path(video_path)
    if not video_path.is_file():
        raise RuntimeError("YouTube'a yüklenecek video bulunamadı.")
    metadata = {
        "snippet": {
            "title": str(title or "Parsel AI")[:100],
            "description": str(description or "")[:5000],
            "tags": [str(item) for item in (tags or []) if str(item).strip()][:15],
            "categoryId": "22",
        },
        "status": {
            "privacyStatus": privacy_status,
            "selfDeclaredMadeForKids": False,
        },
    }
    headers = {
        "Authorization": f"Bearer {access_token}",
        "Content-Type": "application/json; charset=UTF-8",
        "X-Upload-Content-Length": str(video_path.stat().st_size),
        "X-Upload-Content-Type": "video/mp4",
    }
    with httpx.Client(timeout=600, follow_redirects=True) as client:
        response = client.post(
            UPLOAD_URL,
            params={"uploadType": "resumable", "part": "snippet,status"},
            headers=headers,
            json=metadata,
        )
        response.raise_for_status()
        location = response.headers.get("location")
        if not location:
            raise RuntimeError("YouTube yükleme adresi alınamadı.")
        with video_path.open("rb") as handle:
            upload = client.put(
                location,
                content=handle.read(),
                headers={"Content-Type": "video/mp4"},
            )
        upload.raise_for_status()
        data = upload.json()
        video_id = str(data.get("id") or "")
        if not video_id:
            raise RuntimeError("YouTube video kimliği döndürmedi.")
        thumbnail_set = False
        if cover_path and Path(cover_path).is_file():
            try:
                with Path(cover_path).open("rb") as cover:
                    thumbnail = client.post(
                        "https://www.googleapis.com/upload/youtube/v3/thumbnails/set",
                        params={"videoId": video_id},
                        headers={"Authorization": f"Bearer {access_token}", "Content-Type": "image/jpeg"},
                        content=cover.read(),
                    )
                thumbnail_set = thumbnail.is_success
            except Exception:
                thumbnail_set = False
        return {
            "video_id": video_id,
            "url": f"https://www.youtube.com/watch?v={video_id}",
            "shorts_url": f"https://www.youtube.com/shorts/{video_id}",
            "privacy_status": privacy_status,
            "thumbnail_set": thumbnail_set,
        }
