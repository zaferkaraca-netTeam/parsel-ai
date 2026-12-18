import hashlib
import html
import json
import logging
import os
import re
import secrets
import shutil
import smtplib
import sqlite3
import subprocess
import threading
import traceback
import uuid
import zipfile
from datetime import datetime, timezone, timedelta
from email.message import EmailMessage
from io import BytesIO
from pathlib import Path
from typing import Any, Optional
from urllib.parse import quote, urlencode

import markdown
from PIL import Image
from fastapi import Depends, FastAPI, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse, PlainTextResponse, RedirectResponse, Response
from fastapi.security import HTTPBasic, HTTPBasicCredentials
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from pydantic import BaseModel

from .legal_content import LEGAL_CONTACT, LEGAL_PAGES
from .services import brand_video, fx, gemini_script, hepsiemlak, mpt_video, pipeline, render, studio, tkgm, voice_profiles, youtube_oauth, youtube_package
from .tr_text import tr_title

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = Path(os.getenv("PARSEL_DATA_DIR", "/var/lib/parsel-ai"))
DB_PATH = Path(os.getenv("PARSEL_DB", str(DATA_DIR / "parsel.db")))
ADMIN_USER = os.getenv("PARSEL_ADMIN_USER", "admin")
ADMIN_PASSWORD = os.getenv("PARSEL_ADMIN_PASSWORD", "")
CAGRI_USER = "cagri"
CAGRI_PASSWORD = os.getenv("PARSEL_USER_CAGRI_PASSWORD", "")
FULYA_USER = "fulya"
FULYA_PASSWORD = os.getenv("PARSEL_USER_FULYA_PASSWORD", "")
EDIZ_USER = "ediz"
EDIZ_PASSWORD = os.getenv("PARSEL_USER_EDIZ_PASSWORD", "")
GOOGLE_MAPS_API_KEY = os.getenv("GOOGLE_MAPS_API_KEY", "")
USER_COST_MULTIPLIER = float(os.getenv("PARSEL_USER_COST_MULTIPLIER", "1.85") or "1.85")
GOOGLE_SITE_VERIFICATION = os.getenv("PARSEL_GOOGLE_SITE_VERIFICATION", "")
PUBLIC_URL = os.getenv("PARSEL_PUBLIC_URL", "https://parsel.zk.net.tr").rstrip("/")
SMTP_HOST = os.getenv("PARSEL_SMTP_HOST", "")
SMTP_PORT = int(os.getenv("PARSEL_SMTP_PORT", "587") or "587")
SMTP_USER = os.getenv("PARSEL_SMTP_USER", "")
SMTP_PASSWORD = os.getenv("PARSEL_SMTP_PASSWORD", "")
SMTP_FROM_EMAIL = os.getenv("PARSEL_SMTP_FROM_EMAIL", SMTP_USER or "no-reply@parsel.zk.net.tr")
SMTP_FROM_NAME = os.getenv("PARSEL_SMTP_FROM_NAME", "Parsel AI")
ADMIN_EMAIL = os.getenv("PARSEL_ADMIN_EMAIL", "")
SAMPLE_JOB_ID = os.getenv("PARSEL_SAMPLE_JOB_ID", "45dbf9488029450393fdbccb02d58b57")

INTEGRATIONS = [
    {
        "mark": "TKGM",
        "tone": "blue",
        "name": "TKGM Parsel Sorgu",
        "category": "Kadastro",
        "description": "Parsel geometrisi, ada/parsel ve idari yapı bilgisi.",
        "url": "https://parselsorgu.tkgm.gov.tr/",
    },
    {
        "mark": "G",
        "tone": "green",
        "name": "Google Maps Platform",
        "category": "Görüntü",
        "description": "Uydu görüntüsü, sokak görünümü, adres ve yükseklik.",
        "url": "https://developers.google.com/maps",
    },
    {
        "mark": "E",
        "tone": "red",
        "name": "Etimesgut KEOS",
        "category": "İmar",
        "description": "Etimesgut NetGIS plan fonksiyonu ve kısıt kayıtları.",
        "url": "https://keos.etimesgut.bel.tr/keos/",
    },
    {
        "mark": "Ü",
        "tone": "orange",
        "name": "Ümraniye E-İmar",
        "category": "İmar",
        "description": "Ümraniye plan fonksiyonu, TAKS/KAKS ve plan notları.",
        "url": "https://webgis.umraniye.bel.tr/imardurumu/index.aspx",
    },
    {
        "mark": "Ç",
        "tone": "pink",
        "name": "Çankaya E-İmar",
        "category": "İmar",
        "description": "Çankaya E-İmar plan fonksiyonu ve yapılaşma bilgileri.",
        "url": "https://imardurumu.cankaya.bel.tr/",
    },
    {
        "mark": "A",
        "tone": "blue",
        "name": "Akyurt E-İmar",
        "category": "İmar",
        "description": "Akyurt Netcad E-İmar plan fonksiyonu ve yapılaşma bilgileri.",
        "url": "http://keos.akyurt.bel.tr/imardurumu/",
    },
    {
        "mark": "K",
        "tone": "green",
        "name": "Keçiören E-İmar",
        "category": "İmar",
        "description": "Keçiören Netcad E-İmar TAKS/KAKS ve plan bilgileri.",
        "url": "https://keos.kecioren.bel.tr/imardurumu/",
    },
    {
        "mark": "P",
        "tone": "red",
        "name": "Polatlı E-İmar",
        "category": "İmar",
        "description": "Polatlı Netcad E-İmar plan fonksiyonu ve yapılaşma bilgileri.",
        "url": "https://keos.polatli.bel.tr/imardurumu/",
    },
    {
        "mark": "AL",
        "tone": "orange",
        "name": "Altındağ Kent Rehberi",
        "category": "İmar",
        "description": "Altındağ Kent Rehberi plan fonksiyonu ve yapılaşma bilgileri.",
        "url": "https://kentrehberi.altindag.bel.tr/",
    },
    {
        "mark": "M",
        "tone": "yellow",
        "name": "Mamak EÇAP",
        "category": "İmar",
        "description": "Mamak EÇAP plan fonksiyonu, TAKS/KAKS ve yapılaşma bilgileri.",
        "url": "https://ims.mamak.bel.tr/Projects/MAMAK/Pages/ECAP.aspx",
    },
    {
        "mark": "İST",
        "tone": "teal",
        "name": "İstanbul Netcad E-İmar",
        "category": "İmar",
        "description": "26 ilçede Netcad E-İmar plan fonksiyonu ve yapılaşma bilgileri.",
        "url": "/app",
    },
    {
        "mark": "ANT",
        "tone": "teal",
        "name": "Antalya Netcad E-İmar",
        "category": "İmar",
        "description": "9 ilçede Netcad/E-ÇAP plan fonksiyonu ve yapılaşma bilgileri.",
        "url": "/app",
    },
    {
        "mark": "BRS",
        "tone": "blue",
        "name": "Bursa Netcad E-İmar",
        "category": "İmar",
        "description": "10 ilçede Netcad ve özel e-İmar plan fonksiyonu ve yapılaşma bilgileri.",
        "url": "/app",
    },
    {
        "mark": "ED",
        "tone": "green",
        "name": "Edirne E-İmar",
        "category": "İmar",
        "description": "Edirne Merkez'de Netcad E-İmar plan fonksiyonu ve yapılaşma bilgileri.",
        "url": "/app",
    },
    {
        "mark": "GS",
        "tone": "blue",
        "name": "GiSoft CBS E-İmar",
        "category": "İmar",
        "description": "5 ilçede GiSoft CBS üzerinden imar durumu ve plan bilgileri.",
        "url": "/app",
    },
    {
        "mark": "E",
        "tone": "orange",
        "name": "Esenyurt E-İmar",
        "category": "İmar",
        "description": "Esenyurt özel E-İmar plan fonksiyonu, TAKS/KAKS ve parsel bilgileri.",
        "url": "https://e-imar.esenyurt.bel.tr/",
    },
    {
        "mark": "MPT",
        "tone": "violet",
        "name": "MoneyPrinterTurbo",
        "category": "Video",
        "description": "Sesli, altyazılı 16:9 ve 9:16 tanıtım videoları.",
        "url": "/app",
    },
    {
        "mark": "XTTS",
        "tone": "teal",
        "name": "XTTS Ses Profilleri",
        "category": "Ses",
        "description": "Referans sesinizle kişisel seslendirme profili.",
        "url": "/profile",
    },
    {
        "mark": "KS",
        "tone": "yellow",
        "name": "Kayıt Stüdyosu",
        "category": "Ses",
        "description": "Müşteriye özel ses kaydı toplama ve yönetim akışı.",
        "url": "https://kayit.zk.net.tr/",
    },
]

PENDING_DISTRICTS = [
    {
        "province": "Ankara",
        "count": 18,
        "note": "12 ilçede anonim online imar yok; 3 ilçe e-Devlet, Gölbaşı bakımda, Nallıhan ve Kahramankazan giriş istiyor.",
        "districts": [
            "Ayaş", "Bala", "Beypazarı", "Çamlıdere", "Çubuk", "Elmadağ",
            "Evren", "Gölbaşı", "Güdül", "Haymana", "Kahramankazan", "Kalecik",
            "Kızılcahamam", "Nallıhan", "Pursaklar", "Sincan", "Şereflikoçhisar",
            "Yenimahalle",
        ],
    },
    {
        "province": "İstanbul",
        "count": 7,
        "note": "Esenler, Fatih ve Tuzla D-İMAR girişi istiyor; Adalar, Arnavutköy ve Silivri özel/e-belediye; Üsküdar yalnızca kent rehberi.",
        "districts": ["Adalar", "Arnavutköy", "Esenler", "Fatih", "Silivri", "Tuzla", "Üsküdar"],
    },
    {
        "province": "Antalya",
        "count": 10,
        "note": "Alanya, Aksu, Döşemealtı, Finike, Kaş, Kepez, Konyaaltı, Manavgat ve Muratpaşa entegre; diğer 10 ilçede doğrulanmış anonim e-imar bulunmuyor.",
        "districts": [
            "Akseki", "Demre", "Elmalı", "Gazipaşa", "Gündoğmuş", "İbradı",
            "Kemer", "Korkuteli", "Kumluca", "Serik",
        ],
    },
    {
        "province": "Bursa",
        "count": 7,
        "note": "10 ilçe entegre; Gemlik, İznik, Yenişehir, Orhaneli, Keles, Harmancık ve Büyükorhan için doğrulanmış anonim e-imar bulunmuyor.",
        "districts": ["Gemlik", "İznik", "Yenişehir", "Orhaneli", "Keles", "Harmancık", "Büyükorhan"],
    },
    {
        "province": "Edirne",
        "count": 8,
        "note": "Edirne Merkez entegre; diğer 8 ilçede doğrulanmış anonim e-imar bulunmuyor.",
        "districts": ["Enez", "Havsa", "İpsala", "Keşan", "Lalapaşa", "Meriç", "Süloğlu", "Uzunköprü"],
    },
]

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
logger = logging.getLogger("parsel-ai")

app = FastAPI(title="Parsel AI", docs_url=None, redoc_url=None)
app.mount("/static", StaticFiles(directory=str(BASE_DIR / "static")), name="static")
def format_tl(value: Any) -> str:
    try:
        text = f"{float(value):,.2f}"
        return "₺" + text.replace(",", "X").replace(".", ",").replace("X", ".")
    except (TypeError, ValueError):
        return "—"


templates = Jinja2Templates(directory=str(BASE_DIR / "templates"))
templates.env.filters["tr_title"] = tr_title
templates.env.globals["format_tl"] = format_tl
templates.env.globals["status_label"] = lambda value: STATUS_LABELS.get(str(value), str(value or "—"))
templates.env.filters["urlencode"] = quote
security = HTTPBasic(auto_error=False)
SESSION_COOKIE = "parsel_session"
SESSION_DAYS = 7
STATUS_LABELS = {
    "queued": "Sırada",
    "running": "İşleniyor",
    "done": "Tamamlandı",
    "failed": "Hata",
}
JOB_TIMEOUT = timedelta(minutes=10)


class VideoRequest(BaseModel):
    aspect: str = "9:16"
    engine: str = "mpt"
    force: bool = False


class JobInput(BaseModel):
    il_id: str | None = None
    ilce_id: str | None = None
    mahalle_id: str | None = None
    il: str | None = None
    ilce: str | None = None
    mahalle: str | None = None
    ada: str | None = None
    parsel: str | None = None
    building_name: str | None = None
    price: str | None = None
    source: str | None = None
    lat: float | None = None
    lon: float | None = None


def now() -> str:
    return datetime.now(timezone.utc).isoformat()


def conn() -> sqlite3.Connection:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    database = sqlite3.connect(DB_PATH, timeout=30)
    database.row_factory = sqlite3.Row
    database.execute("PRAGMA journal_mode=WAL")
    return database


def _hash_password(password: str) -> str:
    iterations = 200_000
    salt = secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), bytes.fromhex(salt), iterations).hex()
    return f"pbkdf2_sha256${iterations}${salt}${digest}"


def _verify_password(password: str, stored: str) -> bool:
    try:
        scheme, iteration_text, salt, expected = stored.split("$", 3)
        if scheme != "pbkdf2_sha256":
            return False
        digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), bytes.fromhex(salt), int(iteration_text)).hex()
        return secrets.compare_digest(digest, expected)
    except (TypeError, ValueError):
        return False


def _upsert_user(database: sqlite3.Connection, username: str, password: str, role: str, display_name: str) -> None:
    now_value = now()
    row = database.execute("SELECT username FROM users WHERE username = ?", (username,)).fetchone()
    if row:
        database.execute(
            "UPDATE users SET password_hash = ?, role = ?, display_name = ?, updated_at = ? WHERE username = ?",
            (_hash_password(password), role, display_name, now_value, username),
        )
    else:
        database.execute(
            "INSERT INTO users (username, password_hash, role, display_name, created_at, updated_at) VALUES (?, ?, ?, ?, ?, ?)",
            (username, _hash_password(password), role, display_name, now_value, now_value),
        )


def init_db() -> None:
    with conn() as database:
        database.execute(
            """
            CREATE TABLE IF NOT EXISTS users (
                username TEXT PRIMARY KEY,
                password_hash TEXT NOT NULL,
                role TEXT NOT NULL DEFAULT 'user',
                display_name TEXT,
                voice_profile TEXT,
                voice_profile_name TEXT,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            )
            """
        )
        database.execute(
            """
            CREATE TABLE IF NOT EXISTS sessions (
                token TEXT PRIMARY KEY,
                username TEXT NOT NULL,
                created_at TEXT NOT NULL,
                expires_at TEXT NOT NULL
            )
            """
        )
        database.execute(
            """
            CREATE TABLE IF NOT EXISTS jobs (
                id TEXT PRIMARY KEY,
                status TEXT NOT NULL,
                step TEXT NOT NULL,
                input_json TEXT NOT NULL,
                result_json TEXT,
                error TEXT,
                owner TEXT,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            )
            """
        )
        user_columns = {row["name"] for row in database.execute("PRAGMA table_info(users)")}
        for column in ("voice_profile", "voice_profile_name"):
            if column not in user_columns:
                database.execute(f"ALTER TABLE users ADD COLUMN {column} TEXT")
        if "active" not in user_columns:
            database.execute("ALTER TABLE users ADD COLUMN active INTEGER NOT NULL DEFAULT 1")
        for column, definition in {
            "email": "TEXT",
            "email_verified": "INTEGER NOT NULL DEFAULT 0",
            "email_token": "TEXT",
            "email_token_expires": "TEXT",
            "approved_at": "TEXT",
            "approved_by": "TEXT",
        }.items():
            if column not in user_columns:
                database.execute(f"ALTER TABLE users ADD COLUMN {column} {definition}")
        database.execute("CREATE UNIQUE INDEX IF NOT EXISTS idx_users_email ON users(email) WHERE email IS NOT NULL AND email != ''")
        database.execute(
            "CREATE TABLE IF NOT EXISTS profile_aliases ("
            "profile_id TEXT PRIMARY KEY, name TEXT NOT NULL, updated_at TEXT NOT NULL)"
        )
        database.execute(
            """
            CREATE TABLE IF NOT EXISTS brand_profiles (
                username TEXT PRIMARY KEY,
                opening_1 TEXT,
                opening_2 TEXT,
                closing_1 TEXT,
                closing_2 TEXT,
                opening_start REAL,
                opening_end REAL,
                closing_start REAL,
                closing_end REAL,
                logo TEXT,
                whatsapp TEXT,
                logo_position TEXT,
                whatsapp_position TEXT,
                updated_at TEXT NOT NULL
            )
            """
        )
        brand_columns = {row["name"] for row in database.execute("PRAGMA table_info(brand_profiles)")}
        for column in ("opening_start", "opening_end", "closing_start", "closing_end"):
            if column not in brand_columns:
                database.execute(f"ALTER TABLE brand_profiles ADD COLUMN {column} REAL")
        for column in ("logo_position", "whatsapp_position"):
            if column not in brand_columns:
                database.execute(f"ALTER TABLE brand_profiles ADD COLUMN {column} TEXT")
        database.execute(
            """
            CREATE TABLE IF NOT EXISTS studio_shares (
                token TEXT PRIMARY KEY,
                owner TEXT,
                title TEXT,
                data_json TEXT NOT NULL,
                created_at TEXT NOT NULL
            )
            """
        )
        database.execute(
            """
            CREATE TABLE IF NOT EXISTS youtube_accounts (
                username TEXT PRIMARY KEY,
                channel_id TEXT,
                channel_title TEXT,
                access_token TEXT,
                refresh_token TEXT,
                token_expires_at TEXT,
                scope TEXT,
                connected_at TEXT,
                updated_at TEXT NOT NULL
            )
            """
        )
        database.execute(
            """
            CREATE TABLE IF NOT EXISTS usage_events (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                job_id TEXT,
                owner TEXT,
                provider TEXT NOT NULL,
                kind TEXT NOT NULL,
                units REAL NOT NULL DEFAULT 0,
                unit_name TEXT NOT NULL DEFAULT '',
                cost_usd REAL NOT NULL DEFAULT 0,
                metadata_json TEXT,
                created_at TEXT NOT NULL
            )
            """
        )
        database.execute("CREATE INDEX IF NOT EXISTS idx_usage_owner_created ON usage_events(owner, created_at)")
        database.execute(
            "CREATE UNIQUE INDEX IF NOT EXISTS idx_usage_local_once ON usage_events(job_id) "
            "WHERE provider = 'Local LLM' AND kind = 'storyboard'"
        )
        columns = {row["name"] for row in database.execute("PRAGMA table_info(jobs)")}
        if "owner" not in columns:
            database.execute("ALTER TABLE jobs ADD COLUMN owner TEXT")
        database.execute("UPDATE jobs SET owner = ? WHERE owner IS NULL OR owner = ''", (ADMIN_USER,))
        if ADMIN_PASSWORD:
            _upsert_user(database, ADMIN_USER, ADMIN_PASSWORD, "admin", "Admin")
        if CAGRI_PASSWORD:
            _upsert_user(database, CAGRI_USER, CAGRI_PASSWORD, "user", "Çağrı")
        if FULYA_PASSWORD:
            _upsert_user(database, FULYA_USER, FULYA_PASSWORD, "user", "Fulya")
        if EDIZ_PASSWORD:
            _upsert_user(database, EDIZ_USER, EDIZ_PASSWORD, "user", "Ediz")


def _basic_user(credentials: Optional[HTTPBasicCredentials]) -> Optional[dict[str, Any]]:
    if credentials is None:
        return None
    with conn() as database:
        row = database.execute(
            "SELECT username, password_hash, role, display_name, voice_profile, voice_profile_name FROM users WHERE username = ? AND active = 1",
            (credentials.username.strip(),),
        ).fetchone()
    if not row or not _verify_password(credentials.password, row["password_hash"]):
        return None
    return dict(row)


def _session_user(request: Request) -> Optional[dict[str, Any]]:
    token = request.cookies.get(SESSION_COOKIE)
    if not token:
        return None
    with conn() as database:
        row = database.execute(
            "SELECT u.username, u.role, u.display_name, u.voice_profile, u.voice_profile_name "
            "FROM sessions s JOIN users u ON u.username = s.username "
            "WHERE s.token = ? AND s.expires_at > ? AND u.active = 1",
            (token, now()),
        ).fetchone()
    return dict(row) if row else None


class AuthRequired(Exception):
    pass


def require_auth(
    request: Request,
    credentials: Optional[HTTPBasicCredentials] = Depends(security),
) -> dict[str, Any]:
    user = _session_user(request)
    if user:
        return user
    if request.url.path.startswith("/api/"):
        user = _basic_user(credentials)
        if user:
            return user
    if request.url.path.startswith("/api/"):
        raise HTTPException(
            status_code=401,
            detail="Yetkisiz",
            headers={"WWW-Authenticate": 'Basic realm="Parsel AI"'},
        )
    raise AuthRequired()

def require_admin(user: dict[str, Any] = Depends(require_auth)) -> dict[str, Any]:
    if user.get("role") != "admin":
        raise HTTPException(status_code=403, detail="Bu işlem için admin yetkisi gerekir.")
    return user

def _authenticate(username: str, password: str) -> Optional[dict[str, Any]]:
    with conn() as database:
        row = database.execute(
            "SELECT username, password_hash, role, display_name, voice_profile, voice_profile_name FROM users WHERE username = ? AND active = 1",
            (username.strip(),),
        ).fetchone()
    if not row or not _verify_password(password, row["password_hash"]):
        return None
    return dict(row)


def _create_session(username: str) -> str:
    token = secrets.token_urlsafe(32)
    created = now()
    expires = (datetime.now(timezone.utc) + timedelta(days=SESSION_DAYS)).isoformat()
    with conn() as database:
        database.execute("DELETE FROM sessions WHERE expires_at <= ?", (created,))
        database.execute(
            "INSERT INTO sessions (token, username, created_at, expires_at) VALUES (?, ?, ?, ?)",
            (token, username, created, expires),
        )
    return token


def _safe_next(value: str | None) -> str:
    target = (value or "/").strip()
    return target if target.startswith("/") and not target.startswith("//") else "/"


def _set_session_cookie(response, token: str) -> None:
    response.set_cookie(
        SESSION_COOKIE,
        token,
        max_age=SESSION_DAYS * 86400,
        httponly=True,
        secure=True,
        samesite="lax",
        path="/",
    )


def get_profile_aliases() -> dict[str, str]:
    with conn() as database:
        rows = database.execute("SELECT profile_id, name FROM profile_aliases").fetchall()
    return {str(row["profile_id"]): str(row["name"]) for row in rows}


def rename_profile_alias(profile_id: str, name: str) -> None:
    with conn() as database:
        database.execute(
            "INSERT INTO profile_aliases (profile_id, name, updated_at) VALUES (?, ?, ?) "
            "ON CONFLICT(profile_id) DO UPDATE SET name = excluded.name, updated_at = excluded.updated_at",
            (profile_id, name, now()),
        )


def delete_profile_alias(profile_id: str) -> None:
    with conn() as database:
        database.execute("DELETE FROM profile_aliases WHERE profile_id = ?", (profile_id,))


def voice_profile_list() -> list[dict[str, Any]]:
    aliases = get_profile_aliases()
    result = []
    for item in voice_profiles.list_profiles():
        profile = dict(item)
        profile["name"] = aliases.get(profile["id"], profile.get("name") or "Ses profili")
        created = profile.get("created_at")
        if isinstance(created, (int, float)) and created > 0:
            profile["created_label"] = datetime.fromtimestamp(created).strftime("%d.%m")
        else:
            profile["created_label"] = ""
        result.append(profile)
    return result


def list_users() -> list[dict[str, Any]]:
    with conn() as database:
        rows = database.execute(
            "SELECT username, role, display_name, email, email_verified, voice_profile, voice_profile_name, created_at, active, approved_at, approved_by FROM users ORDER BY active ASC, username"
        ).fetchall()
    return [dict(row) for row in rows]


def set_user_voice_profile(username: str, profile_id: str, profile_name: str) -> None:
    with conn() as database:
        database.execute(
            "UPDATE users SET voice_profile = ?, voice_profile_name = ?, updated_at = ? WHERE username = ?",
            (profile_id or None, profile_name or None, now(), username),
        )


def effective_voice_profile(user: dict[str, Any]) -> tuple[str | None, str | None]:
    if user.get("voice_profile"):
        return user.get("voice_profile"), user.get("voice_profile_name")
    with conn() as database:
        row = database.execute(
            "SELECT voice_profile, voice_profile_name FROM users "
            "WHERE role = 'admin' AND active = 1 AND voice_profile IS NOT NULL AND voice_profile != '' "
            "ORDER BY username = ? DESC, username LIMIT 1",
            (ADMIN_USER,),
        ).fetchone()
    if not row:
        return None, None
    return row["voice_profile"], row["voice_profile_name"]


def _find_account(username: str) -> dict[str, Any] | None:
    with conn() as database:
        row = database.execute(
            "SELECT username, password_hash, role, display_name, email, email_verified, active "
            "FROM users WHERE username = ?",
            (username.strip(),),
        ).fetchone()
    return dict(row) if row else None


def _send_email(to_email: str, subject: str, text: str, html_body: str | None = None) -> bool:
    if not to_email:
        return False
    if not SMTP_HOST:
        logger.warning("SMTP yapılandırılmadığı için e-posta gönderilemedi: %s", subject)
        return False
    message = EmailMessage()
    message["Subject"] = subject
    message["From"] = f"{SMTP_FROM_NAME} <{SMTP_FROM_EMAIL}>" if SMTP_FROM_NAME else SMTP_FROM_EMAIL
    message["To"] = to_email
    message.set_content(text)
    if html_body:
        message.add_alternative(html_body, subtype="html")
    try:
        if SMTP_PORT == 465:
            server = smtplib.SMTP_SSL(SMTP_HOST, SMTP_PORT, timeout=20)
        else:
            server = smtplib.SMTP(SMTP_HOST, SMTP_PORT, timeout=20)
            server.ehlo()
            if SMTP_PORT != 25:
                server.starttls()
                server.ehlo()
        if SMTP_USER:
            server.login(SMTP_USER, SMTP_PASSWORD)
        server.send_message(message)
        server.quit()
        return True
    except Exception:
        logger.exception("E-posta gönderimi başarısız: %s", to_email)
        return False


def _verification_email(username: str, email: str, token: str) -> bool:
    link = f"{PUBLIC_URL}/verify-email?token={quote(token)}"
    subject = "Parsel AI · E-posta adresinizi doğrulayın"
    text = (
        "Merhaba,\n\n"
        "Parsel AI hesabınızı oluşturduğunuz için teşekkürler.\n"
        f"E-posta adresinizi doğrulamak için: {link}\n\n"
        "Bağlantı 24 saat geçerlidir. Doğrulama sonrası hesabınız admin onayına düşer.\n\n"
        "Parsel AI"
    )
    body = (
        "<p>Merhaba,</p>"
        "<p>Parsel AI hesabınızı oluşturduğunuz için teşekkürler.</p>"
        f'<p><a href="{html.escape(link)}">E-posta adresimi doğrula</a></p>'
        "<p>Bağlantı 24 saat geçerlidir. Doğrulama sonrası hesabınız admin onayına düşer.</p>"
        "<p>Parsel AI</p>"
    )
    return _send_email(email, subject, text, body)


def _admin_notice_email(username: str, email: str) -> None:
    if not ADMIN_EMAIL:
        return
    _send_email(
        ADMIN_EMAIL,
        "Parsel AI · Yeni kayıt onay bekliyor",
        f"{username} ({email}) e-posta adresini doğruladı. /users üzerinden onaylayabilirsiniz.",
        f"<p><b>{html.escape(username)}</b> ({html.escape(email)}) e-posta adresini doğruladı.</p>"
        '<p><a href="' + html.escape(PUBLIC_URL + "/users") + '">Kullanıcıları aç</a></p>',
    )


def _welcome_email(username: str, email: str) -> None:
    _send_email(
        email,
        "Parsel AI · Hesabınız açıldı",
        "Merhaba,\n\nHesabınız admin tarafından onaylandı. Artık giriş yapabilirsiniz: "
        f"{PUBLIC_URL}/login\n\nParsel AI",
        f'<p>Merhaba,</p><p>Hesabınız onaylandı. <a href="{html.escape(PUBLIC_URL + "/login")}">Giriş yapın</a>.</p>',
    )


def get_job(job_id: str) -> dict[str, Any] | None:
    with conn() as database:
        row = database.execute("SELECT * FROM jobs WHERE id = ?", (job_id,)).fetchone()
    if not row:
        return None
    item = dict(row)
    item["input"] = json.loads(item["input_json"])
    item["result"] = json.loads(item["result_json"]) if item["result_json"] else None
    if item["result"]:
        parcel = item["result"].get("parcel") or {}
        for key in ("il", "ilce", "mahalle", "idari_mahalle", "tapu_mahalle"):
            if parcel.get(key):
                parcel[key] = tr_title(parcel[key])
    return item


def can_access(user: dict[str, Any], job: dict[str, Any]) -> bool:
    return user.get("role") == "admin" or job.get("owner") == user.get("username")


def list_jobs_for(user: dict[str, Any], limit: int = 200) -> list[dict[str, Any]]:
    with conn() as database:
        if user.get("role") == "admin":
            rows = database.execute(
                "SELECT * FROM jobs ORDER BY created_at DESC LIMIT ?", (limit,)
            ).fetchall()
        else:
            rows = database.execute(
                "SELECT * FROM jobs WHERE owner = ? ORDER BY created_at DESC LIMIT ?",
                (user.get("username"), limit),
            ).fetchall()
    jobs = []
    for row in rows:
        item = dict(row)
        item["result"] = json.loads(item["result_json"]) if item["result_json"] else None
        try:
            item["input"] = json.loads(item["input_json"])
        except Exception:
            item["input"] = {}
        parcel = dict((item["result"] or {}).get("parcel") or {})
        source = item["input"] or {}
        for key in ("il", "ilce", "mahalle", "ada", "parsel"):
            if not parcel.get(key) and source.get(key):
                parcel[key] = source.get(key)
        if not parcel.get("ada") and not parcel.get("lat") and source.get("lat") is not None:
            parcel["lat"] = source.get("lat")
            parcel["lon"] = source.get("lon")
        for key in ("il", "ilce", "mahalle", "idari_mahalle", "tapu_mahalle"):
            if parcel.get(key):
                parcel[key] = tr_title(parcel[key])
        item["parcel"] = parcel
        jobs.append(item)
    return jobs


def error_user_message(raw: str | None) -> str:
    text = str(raw or "")
    lowered = text.casefold()
    if ("tkgm" in lowered or "parsel" in lowered) and ("404" in lowered or "bulunamad" in lowered):
        return "Bu ada/parsel TKGM'de bulunamadı. Ada, parsel ve mahalleyi kontrol edin."
    return "İşlem tamamlanamadı. Bilgileri kontrol edip tekrar deneyin. Sorun devam ederse yöneticinize başvurun."


def expire_stale_jobs() -> int:
    cutoff = (datetime.now(timezone.utc) - JOB_TIMEOUT).isoformat()
    with conn() as database:
        cursor = database.execute(
            "UPDATE jobs SET status = 'failed', step = 'Zaman aşımı', error = ?, updated_at = ? "
            "WHERE status = 'running' AND updated_at < ?",
            ("Zaman aşımı: iş 10 dakikadan uzun süre tamamlanmadı.", now(), cutoff),
        )
        count = cursor.rowcount or 0
    if count:
        logger.warning("timed out %s stale jobs", count)
    return count


def _timeout_loop() -> None:
    while True:
        try:
            expire_stale_jobs()
        except Exception:
            logger.exception("stale job timeout worker failed")
        threading.Event().wait(60)


_timeout_thread_started = False


def start_timeout_worker() -> None:
    global _timeout_thread_started
    if _timeout_thread_started:
        return
    _timeout_thread_started = True
    threading.Thread(target=_timeout_loop, name="job-timeout", daemon=True).start()


def query_jobs(
    user: dict[str, Any],
    q: str = "",
    status: str = "",
    owner: str = "",
    page: int = 1,
    page_size: int = 25,
) -> tuple[list[dict[str, Any]], int]:
    clauses = []
    values: list[Any] = []
    if user.get("role") != "admin":
        clauses.append("owner = ?")
        values.append(user.get("username"))
    elif owner:
        clauses.append("owner = ?")
        values.append(owner)
    if status in STATUS_LABELS:
        clauses.append("status = ?")
        values.append(status)
    if q.strip():
        needle = f"%{q.strip()}%"
        clauses.append("(input_json LIKE ? OR result_json LIKE ? OR id LIKE ?)")
        values.extend([needle, needle, needle])
    where = (" WHERE " + " AND ".join(clauses)) if clauses else ""
    with conn() as database:
        total = database.execute(f"SELECT COUNT(*) FROM jobs{where}", values).fetchone()[0]
        rows = database.execute(
            f"SELECT * FROM jobs{where} ORDER BY created_at DESC LIMIT ? OFFSET ?",
            [*values, page_size, max(0, (page - 1) * page_size)],
        ).fetchall()
    jobs = []
    for row in rows:
        item = dict(row)
        item["result"] = json.loads(item["result_json"]) if item["result_json"] else None
        try:
            item["input"] = json.loads(item["input_json"])
        except Exception:
            item["input"] = {}
        parcel = dict((item["result"] or {}).get("parcel") or {})
        source = item["input"] or {}
        for key in ("il", "ilce", "mahalle", "ada", "parsel"):
            if not parcel.get(key) and source.get(key):
                parcel[key] = source.get(key)
        if not parcel.get("ada") and not parcel.get("lat") and source.get("lat") is not None:
            parcel["lat"] = source.get("lat")
            parcel["lon"] = source.get("lon")
        for key in ("il", "ilce", "mahalle", "idari_mahalle", "tapu_mahalle"):
            if parcel.get(key):
                parcel[key] = tr_title(parcel[key])
        item["parcel"] = parcel
        jobs.append(item)
    return jobs, total


def set_job(job_id: str, status: str | None = None, step: str | None = None, result: Any = None, error: str | None = None) -> None:
    fields = ["updated_at = ?"]
    values: list[Any] = [now()]
    if status is not None:
        fields.append("status = ?")
        values.append(status)
    if step is not None:
        fields.append("step = ?")
        values.append(step)
    if result is not None:
        fields.append("result_json = ?")
        values.append(json.dumps(result, ensure_ascii=False, default=str))
    if error is not None:
        fields.append("error = ?")
        values.append(error)
    values.append(job_id)
    with conn() as database:
        database.execute(f"UPDATE jobs SET {', '.join(fields)} WHERE id = ?", values)


def run_job(job_id: str, payload: dict[str, Any]) -> None:
    try:
        set_job(job_id, status="running", step="Başlatılıyor")
        result = pipeline.run(job_id, payload, DATA_DIR, lambda text: set_job(job_id, step=text))
        set_job(job_id, status="done", step="Tamamlandı", result=result)
    except Exception as exc:
        logger.error("job %s failed: %s\n%s", job_id, exc, traceback.format_exc())
        set_job(job_id, status="failed", step="Hata", error=str(exc))


def create_job(payload: dict[str, Any], owner: str) -> str:
    payload = dict(payload)
    for key in ("il", "ilce", "mahalle"):
        if payload.get(key):
            payload[key] = tr_title(payload[key])
    job_id = uuid.uuid4().hex
    stamp = now()
    with conn() as database:
        database.execute(
            "INSERT INTO jobs (id, status, step, input_json, owner, created_at, updated_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
            (job_id, "queued", "Sırada", json.dumps(payload, ensure_ascii=False), owner, stamp, stamp),
        )
    threading.Thread(target=run_job, args=(job_id, payload), daemon=True).start()
    return job_id


def _thumbnail(job_id: str, filename: str) -> str | None:
    if not filename.lower().endswith((".png", ".jpg", ".jpeg", ".webp")):
        return None
    source = DATA_DIR / "jobs" / job_id / "assets" / filename
    if not source.is_file():
        return None
    target_dir = DATA_DIR / "jobs" / job_id / "thumbs"
    target_dir.mkdir(exist_ok=True)
    target = target_dir / f"{Path(filename).stem}.webp"
    if not target.is_file() or target.stat().st_mtime < source.stat().st_mtime:
        try:
            with Image.open(source) as image:
                image = image.convert("RGB")
                image.thumbnail((480, 480), Image.Resampling.LANCZOS)
                image.save(target, "WEBP", quality=82, method=4)
        except Exception:
            return None
    return f"/jobs/{job_id}/thumbs/{quote(target.name)}"


def asset_urls(job_id: str, result: dict[str, Any] | None) -> list[dict[str, str]]:
    if not result:
        return []
    labels = result.get("assets") or {}
    assets = []
    for name, label in labels.items():
        thumb = _thumbnail(job_id, name)
        path = DATA_DIR / "jobs" / job_id / "assets" / name
        version = f"?v={int(path.stat().st_mtime)}" if path.is_file() else ""
        item = {
            "name": name,
            "label": label,
            "url": f"/jobs/{job_id}/files/{quote(name)}{version}",
            "is_image": name.lower().endswith((".png", ".jpg", ".jpeg", ".webp", ".gif")),
        }
        if thumb:
            item["thumb_url"] = thumb
        assets.append(item)
    return assets


def asset_file_count(job_id: str) -> int:
    assets_dir = DATA_DIR / "jobs" / job_id / "assets"
    if not assets_dir.is_dir():
        return 0
    return len([
        path for path in assets_dir.iterdir()
        if path.is_file() and not path.name.startswith(".") and path.suffix.lower() != ".mp4"
    ])


def unique_sources(result: dict[str, Any] | None) -> list[dict[str, Any]]:
    seen = set()
    items = []
    for source in (result or {}).get("sources") or []:
        key = (source.get("name"), source.get("url"))
        if key in seen:
            continue
        seen.add(key)
        items.append(source)
    return items


def _probe_seconds(path: Path) -> float | None:
    if not path.is_file():
        return None
    try:
        result = subprocess.run(
            ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "default=nw=1:nk=1", str(path)],
            capture_output=True,
            text=True,
            timeout=12,
        )
        if result.returncode == 0:
            return float((result.stdout or "0").strip())
    except Exception:
        pass
    return None


def _download_name(job: dict[str, Any], filename: str) -> str:
    result = job.get("result") or {}
    parcel = result.get("parcel") or {}
    parts = []
    for key in ("ada", "parsel"):
        value = re.sub(r"[^0-9A-Za-z._-]+", "_", str(parcel.get(key) or "").strip()).strip("._-")
        if value:
            parts.append(value)
    prefix = "_".join(parts)
    return f"{prefix}_{filename}" if prefix else filename


_video_running: set[tuple[str, str]] = set()
_video_lock = threading.Lock()


def video_variants(result: dict[str, Any] | None) -> dict[str, dict[str, Any]]:
    if not result:
        return {}
    variants = {str(key): dict(value) for key, value in (result.get("video_variants") or {}).items() if isinstance(value, dict)}
    legacy = result.get("video") or {}
    if legacy.get("file"):
        aspect = str(legacy.get("aspect") or "16:9")
        variants.setdefault(aspect, {**legacy, "status": legacy.get("status") or "done", "aspect": aspect})
    return variants


def _rebuild_bundle(job_id: str) -> None:
    job_dir = DATA_DIR / "jobs" / job_id
    if not job_dir.is_dir():
        return
    with zipfile.ZipFile(job_dir / "bundle.zip", "w", zipfile.ZIP_DEFLATED) as archive:
        for path_item in sorted(job_dir.rglob("*")):
            if path_item.is_file() and path_item.name != "bundle.zip":
                archive.write(path_item, path_item.relative_to(job_dir))


def video_variant_key(aspect: str, engine: str) -> str:
    return aspect if engine == "mpt" else f"{aspect}:{engine}"


def _update_video_variant(job_id: str, variant_key: str, update: dict[str, Any]) -> None:
    job = get_job(job_id)
    if not job:
        return
    result = job.get("result") or {}
    variants = video_variants(result)
    existing = variants.get(variant_key) or {}
    aspect = str(existing.get("aspect") or variant_key.split(":", 1)[0])
    variants[variant_key] = {**existing, **update, "aspect": aspect}
    result["video_variants"] = variants
    set_job(job_id, result=result)


VIDEO_PROVIDERS = {
    "brand": "Marka şablonu · Yerel + ElevenLabs",
    "mpt": "MoneyPrinter — tamamen yerel",
    "elevenlabs": "Yerel + ElevenLabs",
    "gemini": "Gemini + ElevenLabs",
}


def _video_worker(job_id: str, aspect: str, variant_key: str, voice_profile: str | None = None, voice_profile_name: str | None = None, engine: str = "mpt") -> None:
    try:
        job = get_job(job_id)
        if not job or job.get("status") != "done":
            raise RuntimeError("İş tamamlanmadan video üretilemez.")
        data = dict(job.get("result") or {})
        data["price"] = (job.get("input") or {}).get("price") or ""
        assets_dir = DATA_DIR / "jobs" / job_id / "assets"
        brand = None
        middle_budget = None
        if engine == "brand":
            brand = brand_profile(job.get("owner") or "")
            if not brand.get("ready"):
                raise RuntimeError("Marka profili tamamlanmamış: açılış, kapanış ve WhatsApp gerekli.")
            middle_budget = brand_video.timeline(brand)["middle_budget"]
            if aspect == "9:16":
                youtube_package.clear(assets_dir)
                current = get_job(job_id)
                current_result = current.get("result") or {}
                current_assets = current_result.get("assets") or {}
                if any(name in current_assets for name in youtube_package.PACKAGE_FILES):
                    for name in youtube_package.PACKAGE_FILES:
                        current_assets.pop(name, None)
                    current_result["assets"] = current_assets
                    set_job(job_id, result=current_result)
                _rebuild_bundle(job_id)
        meta = mpt_video.generate(
            job_id,
            data,
            DATA_DIR,
            aspect,
            lambda state: _update_video_variant(job_id, variant_key, state),
            voice_profile=voice_profile,
            voice_profile_name=voice_profile_name,
            engine=engine,
            brand=brand,
            middle_budget=middle_budget,
        )
        for usage in meta.get("usage") or []:
            record_usage(job_id, job.get("owner") or "", usage)
        local_usage = ((data.get("agent") or {}).get("usage") or {})
        if local_usage and not data.get("local_usage_recorded"):
            record_usage(job_id, job.get("owner") or "", local_usage)
            current = get_job(job_id)
            current_result = current.get("result") or {}
            current_result["local_usage_recorded"] = True
            set_job(job_id, result=current_result)
        if engine == "brand":
            audio_file = meta.get("audio_file")
            composed = brand_video.compose(
                assets_dir / meta["file"],
                brand,
                data,
                aspect,
                assets_dir,
                middle_audio=Path(audio_file) if audio_file else None,
            )
            meta.pop("audio_file", None)
            meta.update(composed)
            if aspect == "9:16":
                try:
                    meta["youtube"] = youtube_package.generate(data, brand, assets_dir, assets_dir)
                except Exception:
                    logger.exception("youtube package generation failed for job %s", job_id)
                    youtube_package.clear(assets_dir)
                    meta["youtube_error"] = "YouTube paketi oluşturulamadı."
        job = get_job(job_id)
        result = job.get("result") or {}
        variants = video_variants(result)
        previous = dict(variants.get(variant_key) or {})
        if engine == "brand" and aspect == "9:16":
            previous.pop("youtube", None)
            previous.pop("youtube_error", None)
            previous.pop("youtube_url", None)
            previous.pop("youtube_video_id", None)
            previous.pop("youtube_privacy", None)
        variants[variant_key] = {**previous, **meta, "status": "done", "progress": 100, "error": None, "aspect": aspect}
        result["video_variants"] = variants
        result.setdefault("assets", {})[meta["file"]] = (
            f"{meta.get('provider') or VIDEO_PROVIDERS.get(engine, 'MoneyPrinterTurbo')} "
            + ("16:9 video" if aspect == "16:9" else "9:16 Shorts")
        )
        for name, label in (meta.get("youtube") or {}).items():
            result["assets"][name] = label
        if aspect == "16:9" and engine == "mpt":
            result["video"] = {key: meta.get(key) for key in ("provider", "task_id", "file", "aspect", "width", "height", "duration", "narration")}
        set_job(job_id, result=result)
        _rebuild_bundle(job_id)
    except Exception as exc:
        logger.error("video job %s %s failed: %s", job_id, aspect, traceback.format_exc())
        _update_video_variant(job_id, variant_key, {"status": "failed", "error": str(exc), "progress": 0})
    finally:
        with _video_lock:
            _video_running.discard((job_id, variant_key))

def reset_interrupted_videos() -> None:
    with conn() as database:
        rows = database.execute(
            "SELECT id, result_json FROM jobs WHERE result_json IS NOT NULL"
        ).fetchall()
        changed = 0
        for row in rows:
            try:
                result = json.loads(row["result_json"])
            except Exception:
                continue
            variants = result.get("video_variants") or {}
            touched = False
            for aspect, variant in variants.items():
                if isinstance(variant, dict) and variant.get("status") in {"queued", "processing"}:
                    variant["status"] = "failed"
                    variant["progress"] = 0
                    variant["error"] = "Sunucu yeniden başlatıldığı için video üretimi kesildi. Lütfen tekrar üret."
                    touched = True
            if touched:
                database.execute(
                    "UPDATE jobs SET result_json = ?, updated_at = ? WHERE id = ?",
                    (json.dumps(result, ensure_ascii=False, default=str), now(), row["id"]),
                )
                changed += 1
    if changed:
        logger.warning("reset interrupted video variants for %s jobs", changed)


@app.on_event("startup")
def startup() -> None:
    init_db()
    expire_stale_jobs()
    reset_interrupted_videos()
    start_timeout_worker()


@app.exception_handler(AuthRequired)
def auth_required_handler(request: Request, _: AuthRequired):
    if request.url.path.startswith("/api/"):
        return JSONResponse(
            {"detail": "Yetkisiz"},
            status_code=401,
            headers={"WWW-Authenticate": 'Basic realm="Parsel AI"'},
        )
    return RedirectResponse(f"/login?next={quote(request.url.path)}", status_code=303)


def _login_error(username: str, password: str) -> str:
    account = _find_account(username)
    if account and _verify_password(password, account["password_hash"]) and not account.get("active"):
        if account.get("email_verified"):
            return "Hesabınız admin onayı bekliyor. Onaylandığında giriş yapabilirsiniz."
        return "Önce e-posta adresinizi doğrulayın. Doğrulama bağlantısı e-postanıza gönderildi."
    return "Kullanıcı adı veya şifre hatalı."


@app.get("/login", response_class=HTMLResponse)
def login_page(request: Request, next: str = "/app", error: str | None = None):
    if _session_user(request):
        return RedirectResponse("/app", status_code=303)
    return templates.TemplateResponse(
        request,
        "login.html",
        {"next": _safe_next(next), "error": error, "services": INTEGRATIONS},
    )


@app.post("/login", response_class=HTMLResponse)
def login_submit(
    request: Request,
    username: str = Form(...),
    password: str = Form(...),
    next: str = Form("/app"),
):
    user = _authenticate(username, password)
    if not user:
        return templates.TemplateResponse(
            request,
            "login.html",
            {"next": _safe_next(next), "error": _login_error(username, password), "services": INTEGRATIONS, "imar_count": len([item for item in INTEGRATIONS if item.get("category") == "İmar"])},
            status_code=401,
        )
    token = _create_session(user["username"])
    response = RedirectResponse(_safe_next(next), status_code=303)
    _set_session_cookie(response, token)
    return response


@app.get("/register", response_class=HTMLResponse)
def register_page(request: Request):
    if _session_user(request):
        return RedirectResponse("/app", status_code=303)
    return templates.TemplateResponse(request, "register.html", {"page": "register"})


@app.post("/register", response_class=HTMLResponse)
def register_submit(
    request: Request,
    username: str = Form(...),
    display_name: str = Form(""),
    email: str = Form(...),
    password: str = Form(...),
    password2: str = Form(""),
):
    username = username.strip().lower()
    email = email.strip().lower()
    display_name = display_name.strip() or username
    error = None
    if not re.fullmatch(r"[a-z0-9._-]{3,32}", username):
        error = "Kullanıcı adı 3-32 karakter olmalı; harf, rakam, nokta, tire ve alt çizgi kullanın."
    elif not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email):
        error = "Geçerli bir e-posta adresi girin."
    elif len(password) < 8:
        error = "Şifre en az 8 karakter olmalı."
    elif password != password2:
        error = "Şifreler birbiriyle eşleşmiyor."
    if error:
        return templates.TemplateResponse(request, "register.html", {"page": "register", "error": error}, status_code=400)

    with conn() as database:
        if database.execute("SELECT 1 FROM users WHERE username = ?", (username,)).fetchone():
            error = "Bu kullanıcı adı zaten kullanılıyor."
        elif database.execute("SELECT 1 FROM users WHERE email = ? AND email != ''", (email,)).fetchone():
            error = "Bu e-posta adresi zaten kayıtlı."
    if error:
        return templates.TemplateResponse(request, "register.html", {"page": "register", "error": error}, status_code=409)

    token = secrets.token_urlsafe(32)
    expires = (datetime.now(timezone.utc) + timedelta(hours=24)).isoformat()
    with conn() as database:
        database.execute(
            "INSERT INTO users (username, password_hash, role, display_name, email, email_verified, "
            "email_token, email_token_expires, active, created_at, updated_at) "
            "VALUES (?, ?, 'user', ?, ?, 0, ?, ?, 0, ?, ?)",
            (username, _hash_password(password), display_name, email, token, expires, now(), now()),
        )
    if not _verification_email(username, email, token):
        with conn() as database:
            database.execute("DELETE FROM users WHERE username = ? AND active = 0 AND email_verified = 0", (username,))
        return templates.TemplateResponse(
            request,
            "register.html",
            {"page": "register", "error": "Doğrulama e-postası gönderilemedi. Lütfen tekrar deneyin veya yöneticiyle iletişime geçin."},
            status_code=503,
        )
    return templates.TemplateResponse(request, "register.html", {"page": "sent", "email": email})


@app.get("/verify-email", response_class=HTMLResponse)
def verify_email(request: Request, token: str = ""):
    with conn() as database:
        account = database.execute(
            "SELECT username, email, email_token_expires FROM users "
            "WHERE email_token = ? AND email_verified = 0",
            (token,),
        ).fetchone() if token else None
        if not account or not account["email_token_expires"] or account["email_token_expires"] < now():
            return templates.TemplateResponse(
                request,
                "verify.html",
                {"page": "invalid", "error": "Doğrulama bağlantısı geçersiz veya süresi dolmuş."},
                status_code=400,
            )
        database.execute(
            "UPDATE users SET email_verified = 1, email_token = NULL, email_token_expires = NULL, updated_at = ? "
            "WHERE username = ?",
            (now(), account["username"]),
        )
    _admin_notice_email(account["username"], account["email"])
    return templates.TemplateResponse(request, "verify.html", {"page": "verified", "account": dict(account)})


@app.post("/users/{username}/approve")
def user_approve(username: str, user: dict[str, Any] = Depends(require_admin)):
    target = _find_account(username)
    if not target:
        raise HTTPException(status_code=404, detail="Kullanıcı bulunamadı.")
    if target.get("active"):
        return RedirectResponse("/users", status_code=303)
    if not target.get("email_verified"):
        return RedirectResponse("/users?error=E-posta%20do%C4%9Frulanmadan%20onaylanamaz", status_code=303)
    with conn() as database:
        database.execute(
            "UPDATE users SET active = 1, approved_at = ?, approved_by = ?, updated_at = ? WHERE username = ?",
            (now(), user["username"], now(), username),
        )
    _welcome_email(username, target.get("email") or "")
    return RedirectResponse("/users", status_code=303)


@app.post("/logout")
def logout(request: Request):
    token = request.cookies.get(SESSION_COOKIE)
    if token:
        with conn() as database:
            database.execute("DELETE FROM sessions WHERE token = ?", (token,))
    response = RedirectResponse("/login", status_code=303)
    response.delete_cookie(SESSION_COOKIE, path="/")
    return response


def record_usage(job_id: str, owner: str, usage: dict[str, Any]) -> None:
    provider = str(usage.get("provider") or "unknown")
    kind = str(usage.get("kind") or "unknown")
    units = float(usage.get("units") or 0)
    cost = float(usage.get("cost_usd") or 0)
    with conn() as database:
        insert = "INSERT OR IGNORE" if provider == "Local LLM" and kind == "storyboard" else "INSERT"
        database.execute(
            f"{insert} INTO usage_events (job_id, owner, provider, kind, units, unit_name, cost_usd, metadata_json, created_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (job_id, owner, provider, kind, units, str(usage.get("unit_name") or ""), cost,
             json.dumps(usage, ensure_ascii=False, default=str), now()),
        )


def usage_summary(owner: str | None = None) -> dict[str, Any]:
    clauses = []
    values: list[Any] = []
    if owner:
        clauses.append("owner = ?")
        values.append(owner)
    where = (" WHERE " + " AND ".join(clauses)) if clauses else ""
    with conn() as database:
        rows = database.execute(
            "SELECT provider, unit_name, SUM(units) AS units, SUM(cost_usd) AS cost_usd, COUNT(*) AS requests "
            f"FROM usage_events{where} GROUP BY provider, unit_name ORDER BY cost_usd DESC",
            values,
        ).fetchall()
        total = database.execute(
            f"SELECT COALESCE(SUM(cost_usd), 0) AS cost_usd, COUNT(*) AS requests FROM usage_events{where}",
            values,
        ).fetchone()
    return {
        "rows": [dict(row) for row in rows],
        "total_usd": float(total["cost_usd"] or 0),
        "requests": int(total["requests"] or 0),
        "all_users": owner is None,
    }


def usage_by_user() -> list[dict[str, Any]]:
    with conn() as database:
        rows = database.execute(
            "SELECT owner, provider, unit_name, SUM(units) AS units, SUM(cost_usd) AS cost_usd, COUNT(*) AS requests "
            "FROM usage_events GROUP BY owner, provider, unit_name ORDER BY owner, cost_usd DESC"
        ).fetchall()
    users = {item["username"]: item for item in list_users()}
    grouped: dict[str, dict[str, Any]] = {
        username: {
            "username": username,
            "display_name": item.get("display_name") or username,
            "role": item.get("role") or "user",
            "requests": 0,
            "cost_usd": 0.0,
            "providers": [],
        }
        for username, item in users.items()
    }
    for row in rows:
        owner = str(row["owner"] or "bilinmeyen")
        entry = grouped.setdefault(owner, {
            "username": owner,
            "display_name": users.get(owner, {}).get("display_name") or owner,
            "role": users.get(owner, {}).get("role") or "user",
            "requests": 0,
            "cost_usd": 0.0,
            "providers": [],
        })
        entry["requests"] += int(row["requests"] or 0)
        entry["cost_usd"] += float(row["cost_usd"] or 0)
        entry["providers"].append({
            "provider": row["provider"],
            "unit_name": row["unit_name"],
            "units": float(row["units"] or 0),
            "cost_usd": float(row["cost_usd"] or 0),
            "requests": int(row["requests"] or 0),
        })
    return sorted(grouped.values(), key=lambda item: (-item["cost_usd"], item["username"]))


def usage_for_job(job_id: str) -> dict[str, Any]:
    with conn() as database:
        row = database.execute(
            "SELECT COALESCE(SUM(cost_usd), 0) AS cost_usd, COALESCE(SUM(units), 0) AS units, "
            "COUNT(*) AS requests FROM usage_events WHERE job_id = ?",
            (job_id,),
        ).fetchone()
    return {"cost_usd": float(row["cost_usd"] or 0), "units": float(row["units"] or 0), "requests": int(row["requests"] or 0)}


def with_user_price(usage: dict[str, Any], user: dict[str, Any]) -> dict[str, Any]:
    result = dict(usage)
    multiplier = 1.0 if user.get("role") == "admin" else USER_COST_MULTIPLIER
    result["price_multiplier"] = multiplier
    base_total = float(result.get("total_usd", result.get("cost_usd", 0)) or 0)
    result["display_total_usd"] = base_total * multiplier
    rows = []
    for row in result.get("rows") or []:
        item = dict(row)
        item["display_cost_usd"] = float(item.get("cost_usd") or 0) * multiplier
        rows.append(item)
    result["rows"] = rows
    return result


BRAND_DIR = DATA_DIR / "brands"
BRAND_CLIP_FIELDS = ("opening_1", "opening_2", "closing_1", "closing_2")


def _brand_dir(username: str) -> Path:
    safe = re.sub(r"[^a-z0-9._-]+", "_", (username or "").lower()).strip("._-") or "user"
    path = BRAND_DIR / safe
    path.mkdir(parents=True, exist_ok=True)
    return path


def brand_profile(username: str) -> dict[str, Any]:
    with conn() as database:
        row = database.execute("SELECT * FROM brand_profiles WHERE username = ?", (username,)).fetchone()
    item = dict(row) if row else {}
    directory = _brand_dir(username)
    for field in (*BRAND_CLIP_FIELDS, "logo"):
        name = str(item.get(field) or "")
        if name and (directory / name).is_file():
            item[field] = name
        else:
            item[field] = ""
    item["opening"] = item.get("opening_1") or item.get("opening_2") or ""
    item["closing"] = item.get("closing_1") or item.get("closing_2") or ""
    item["logo_position"] = brand_video.normalize_position(item.get("logo_position"), brand_video.DEFAULT_LOGO_POSITION)
    item["whatsapp_position"] = brand_video.normalize_position(item.get("whatsapp_position"), brand_video.DEFAULT_WHATSAPP_POSITION)
    item["ready"] = bool(item["opening"] and item["closing"] and item.get("whatsapp"))
    item["directory"] = str(directory)
    for field in ("opening", "closing"):
        window = None
        try:
            window = brand_video.clip_window(item, field)
        except Exception:
            pass
        item[f"{field}_duration"] = window["duration"] if window else 0.0
        item[f"{field}_start"] = window["start"] if window else 0.0
        item[f"{field}_end"] = window["end"] if window else 0.0
        item[f"{field}_trimmed"] = bool(window and window["trimmed"])
    return item


def brand_file_path(username: str, field: str) -> Path | None:
    allowed = set(BRAND_CLIP_FIELDS) | {"opening", "closing", "logo"}
    if field not in allowed:
        return None
    profile = brand_profile(username)
    name = str(profile.get(field) or "")
    if not name:
        return None
    path = Path(profile["directory"]) / name
    return path if path.is_file() else None


def youtube_account(username: str) -> dict[str, Any]:
    with conn() as database:
        row = database.execute("SELECT * FROM youtube_accounts WHERE username = ?", (username,)).fetchone()
    return dict(row) if row else {}


def youtube_public_account(username: str) -> dict[str, Any]:
    account = youtube_account(username)
    if not account:
        return {}
    return {
        "channel_id": account.get("channel_id"),
        "channel_title": account.get("channel_title"),
        "connected_at": account.get("connected_at"),
    }


def _youtube_store_account(username: str, token: dict[str, Any], channel: dict[str, str]) -> None:
    expires = datetime.now(timezone.utc) + timedelta(seconds=max(0, int(token.get("expires_in") or 0) - 30))
    with conn() as database:
        existing = database.execute(
            "SELECT refresh_token FROM youtube_accounts WHERE username = ?", (username,)
        ).fetchone()
        refresh = token.get("refresh_token") or (existing["refresh_token"] if existing else None)
        database.execute(
            "INSERT INTO youtube_accounts (username, channel_id, channel_title, access_token, refresh_token, "
            "token_expires_at, scope, connected_at, updated_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?) "
            "ON CONFLICT(username) DO UPDATE SET channel_id=excluded.channel_id, channel_title=excluded.channel_title, "
            "access_token=excluded.access_token, refresh_token=excluded.refresh_token, "
            "token_expires_at=excluded.token_expires_at, scope=excluded.scope, updated_at=excluded.updated_at",
            (
                username, channel.get("channel_id") or None, channel.get("channel_title") or None,
                token.get("access_token") or None, refresh, expires.isoformat(),
                token.get("scope") or "", now(), now(),
            ),
        )


def youtube_access_token(username: str) -> str:
    account = youtube_account(username)
    if not account:
        raise RuntimeError("YouTube hesabı bağlı değil.")
    access = str(account.get("access_token") or "")
    refresh = str(account.get("refresh_token") or "")
    expires_raw = str(account.get("token_expires_at") or "")
    try:
        expires = datetime.fromisoformat(expires_raw)
    except ValueError:
        expires = datetime.min.replace(tzinfo=timezone.utc)
    if access and expires > datetime.now(timezone.utc) + timedelta(seconds=60):
        return access
    if not refresh:
        raise RuntimeError("YouTube oturumu yenilenemedi; tekrar bağlanın.")
    token = youtube_oauth.refresh_token(refresh)
    access = str(token.get("access_token") or "")
    if not access:
        raise RuntimeError("YouTube erişim anahtarı alınamadı.")
    with conn() as database:
        new_expires = datetime.now(timezone.utc) + timedelta(seconds=max(0, int(token.get("expires_in") or 0) - 30))
        database.execute(
            "UPDATE youtube_accounts SET access_token=?, token_expires_at=?, updated_at=? WHERE username=?",
            (access, new_expires.isoformat(), now(), username),
        )
    return access


def _video_duration(raw: bytes) -> float | None:
    try:
        result = subprocess.run(
            ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "default=nw=1:nk=1", "pipe:0"],
            input=raw,
            capture_output=True,
            timeout=20,
        )
        if result.returncode == 0:
            return float((result.stdout or b"0").decode().strip())
    except Exception:
        pass
    return None


def _video_has_audio(path: Path) -> bool:
    try:
        result = subprocess.run(
            ["ffprobe", "-v", "error", "-select_streams", "a:0", "-show_entries", "stream=codec_type", "-of", "csv=p=0", str(path)],
            capture_output=True,
            text=True,
            timeout=15,
        )
        return "audio" in (result.stdout or "").lower()
    except Exception:
        return False


@app.get("/usage", response_class=HTMLResponse)
def usage_page(request: Request, user: dict[str, Any] = Depends(require_admin)):
    entries = usage_by_user()
    return templates.TemplateResponse(
        request,
        "usage.html",
        {
            "current_user": user,
            "users_usage": entries,
            "total_requests": sum(item["requests"] for item in entries),
            "total_cost": sum(item["cost_usd"] for item in entries),
            "usd_try": fx.usd_try_selling(),
        },
    )


@app.get("/profile/brand/file/{field}")
def profile_brand_file(field: str, user: dict[str, Any] = Depends(require_auth)):
    path = brand_file_path(user["username"], field)
    if not path:
        raise HTTPException(status_code=404, detail="Marka dosyası bulunamadı.")
    return FileResponse(path)


@app.get("/profile/youtube/connect")
def youtube_connect(user: dict[str, Any] = Depends(require_auth)):
    if not youtube_oauth.configured():
        return RedirectResponse(
            f"/profile?youtube_error={quote('YouTube OAuth yapılandırılmamış. Yönetici ayarlarını kontrol edin.')}#youtube",
            status_code=303,
        )
    try:
        state = youtube_oauth.sign_state(user["username"])
        return RedirectResponse(youtube_oauth.authorization_url(state), status_code=303)
    except Exception as exc:
        return RedirectResponse(f"/profile?youtube_error={quote(str(exc))}#youtube", status_code=303)


@app.get("/profile/youtube/callback")
def youtube_callback(
    request: Request,
    code: str | None = None,
    state: str | None = None,
    error: str | None = None,
):
    if error:
        return RedirectResponse(f"/profile?youtube_error={quote(error)}#youtube", status_code=303)
    try:
        if not code or not state:
            raise RuntimeError("YouTube yetkilendirme cevabı eksik.")
        username = youtube_oauth.verify_state(state)
        session_user = _session_user(request)
        if session_user and session_user.get("username") != username:
            raise RuntimeError("YouTube oturumu bu kullanıcıya ait değil.")
        token = youtube_oauth.exchange_code(code)
        access = str(token.get("access_token") or "")
        if not access:
            raise RuntimeError("Google erişim anahtarı döndürmedi.")
        channel = youtube_oauth.channel_info(access)
        _youtube_store_account(username, token, channel)
    except Exception as exc:
        return RedirectResponse(f"/profile?youtube_error={quote(str(exc))}#youtube", status_code=303)
    return RedirectResponse("/profile?youtube=connected#youtube", status_code=303)


@app.post("/profile/youtube/disconnect")
def youtube_disconnect(user: dict[str, Any] = Depends(require_auth)):
    account = youtube_account(user["username"])
    if account:
        token = str(account.get("refresh_token") or account.get("access_token") or "")
        if token:
            youtube_oauth.revoke(token)
        with conn() as database:
            database.execute("DELETE FROM youtube_accounts WHERE username = ?", (user["username"],))
    return RedirectResponse("/profile?youtube=disconnected#youtube", status_code=303)


@app.post("/profile/brand")
async def profile_brand_update(
    user: dict[str, Any] = Depends(require_auth),
    opening_1: Optional[UploadFile] = File(None),
    opening_2: Optional[UploadFile] = File(None),
    closing_1: Optional[UploadFile] = File(None),
    closing_2: Optional[UploadFile] = File(None),
    logo: Optional[UploadFile] = File(None),
    whatsapp: str = Form(""),
    opening_start: str = Form(""),
    opening_end: str = Form(""),
    closing_start: str = Form(""),
    closing_end: str = Form(""),
    logo_position: str = Form(brand_video.DEFAULT_LOGO_POSITION),
    whatsapp_position: str = Form(brand_video.DEFAULT_WHATSAPP_POSITION),
):
    directory = _brand_dir(user["username"])
    profile = brand_profile(user["username"])
    uploads: dict[str, str] = {}
    for field, upload in (("opening_1", opening_1), ("opening_2", opening_2), ("closing_1", closing_1), ("closing_2", closing_2)):
        if not upload or not upload.filename:
            continue
        raw = await upload.read()
        if not raw:
            continue
        duration = _video_duration(raw)
        if duration is None or duration < 5 or duration > 20:
            return RedirectResponse("/profile?error=M%C3%BC%C5%9Fteri%20klipleri%205%E2%80%9320%20saniye%20olmal%C4%B1", status_code=303)
        name = f"{field}{Path(upload.filename).suffix.lower() or '.mp4'}"
        target = directory / name
        target.write_bytes(raw)
        if not _video_has_audio(target):
            target.unlink(missing_ok=True)
            return RedirectResponse("/profile?error=M%C3%BC%C5%9Fteri%20kliplerinde%20ses%20olmal%C4%B1", status_code=303)
        uploads[field] = name
    if logo and logo.filename:
        raw = await logo.read()
        if raw:
            try:
                with Image.open(BytesIO(raw)) as image:
                    image.convert("RGBA").save(directory / "logo.png", "PNG")
                uploads["logo"] = "logo.png"
            except Exception:
                return RedirectResponse("/profile?error=Logo%20PNG%2FJPEG%20olarak%20okunamad%C4%B1", status_code=303)
    fields = {**profile, **uploads}
    trim_values: dict[str, float | None] = {}
    trim_inputs = {
        "opening": (opening_start, opening_end),
        "closing": (closing_start, closing_end),
    }
    for category, (raw_start, raw_end) in trim_inputs.items():
        selected_before = str(profile.get(category) or "")
        selected_after = str(fields.get(category) or "")
        selected_changed = selected_after != selected_before or (selected_after and selected_after in uploads.values())
        if not selected_after or selected_changed:
            trim_values[f"{category}_start"] = None
            trim_values[f"{category}_end"] = None
            continue
        raw_start = (raw_start or "").strip()
        raw_end = (raw_end or "").strip()
        if not raw_start and not raw_end:
            trim_values[f"{category}_start"] = None
            trim_values[f"{category}_end"] = None
            continue
        try:
            start = float(raw_start.replace(",", "."))
            end = float(raw_end.replace(",", "."))
        except ValueError:
            return RedirectResponse(
                f"/profile?error={quote(f'{category} için başlangıç ve bitiş saniyesini birlikte girin.')}#marka",
                status_code=303,
            )
        duration = _probe_seconds(directory / selected_after)
        if duration is None:
            return RedirectResponse(
                f"/profile?error={quote(f'{category} klibi okunamadı.')}#marka",
                status_code=303,
            )
        if start < 0 or end > duration + 0.05 or end - start < 0.5:
            return RedirectResponse(
                f"/profile?error={quote(f'{category} aralığı 0–{duration:.1f} sn içinde ve en az 0,5 sn olmalı.')}#marka",
                status_code=303,
            )
        trim_values[f"{category}_start"] = round(start, 3)
        trim_values[f"{category}_end"] = round(end, 3)
    fields.update(trim_values)
    fields["logo_position"] = brand_video.normalize_position(logo_position, brand_video.DEFAULT_LOGO_POSITION)
    fields["whatsapp_position"] = brand_video.normalize_position(whatsapp_position, brand_video.DEFAULT_WHATSAPP_POSITION)
    with conn() as database:
        database.execute(
            "INSERT INTO brand_profiles (username, opening_1, opening_2, closing_1, closing_2, "
            "opening_start, opening_end, closing_start, closing_end, logo, whatsapp, "
            "logo_position, whatsapp_position, updated_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?) "
            "ON CONFLICT(username) DO UPDATE SET opening_1=excluded.opening_1, opening_2=excluded.opening_2, "
            "closing_1=excluded.closing_1, closing_2=excluded.closing_2, "
            "opening_start=excluded.opening_start, opening_end=excluded.opening_end, "
            "closing_start=excluded.closing_start, closing_end=excluded.closing_end, "
            "logo=excluded.logo, whatsapp=excluded.whatsapp, logo_position=excluded.logo_position, "
            "whatsapp_position=excluded.whatsapp_position, updated_at=excluded.updated_at",
            (
                user["username"], fields.get("opening_1") or None, fields.get("opening_2") or None,
                fields.get("closing_1") or None, fields.get("closing_2") or None,
                fields.get("opening_start"), fields.get("opening_end"),
                fields.get("closing_start"), fields.get("closing_end"),
                fields.get("logo") or None, (whatsapp or fields.get("whatsapp") or "").strip()[:40],
                fields.get("logo_position"), fields.get("whatsapp_position"), now(),
            ),
        )
    return RedirectResponse("/profile?saved=1#marka", status_code=303)


@app.get("/profile", response_class=HTMLResponse)
def profile_page(
    request: Request,
    user: dict[str, Any] = Depends(require_auth),
    saved: str | None = None,
    error: str | None = None,
    youtube: str | None = None,
    youtube_error: str | None = None,
):
    profiles = voice_profile_list()
    current = next((item for item in profiles if item["id"] == user.get("voice_profile")), None)
    return templates.TemplateResponse(
        request,
        "profile.html",
        {
            "current_user": user,
            "profiles": profiles,
            "current_profile": current,
            "assigned_profile_ids": {str(item.get("voice_profile")) for item in list_users() if item.get("voice_profile")},
            "brand": brand_profile(user["username"]),
            "brand_positions": list(brand_video.BADGE_POSITIONS.items()),
            "usage": with_user_price(usage_summary(None if user.get("role") == "admin" else user["username"]), user),
            "usd_try": fx.usd_try_selling(),
            "saved": saved,
            "error": error,
            "youtube": youtube,
            "youtube_error": youtube_error,
            "youtube_account": youtube_public_account(user["username"]),
            "youtube_oauth_ready": youtube_oauth.configured(),
            "youtube_redirect_uri": youtube_oauth.REDIRECT_URI,
        },
    )


@app.post("/profile")
def profile_select(
    user: dict[str, Any] = Depends(require_auth),
    profile_id: str = Form(""),
):
    if not profile_id:
        set_user_voice_profile(user["username"], "", "")
        return RedirectResponse("/profile?saved=1", status_code=303)
    profiles = voice_profile_list()
    selected = next((item for item in profiles if item["id"] == profile_id), None)
    if not selected:
        return RedirectResponse("/profile?error=Profil%20bulunamad%C4%B1", status_code=303)
    set_user_voice_profile(user["username"], selected["id"], selected["name"])
    return RedirectResponse("/profile?saved=1", status_code=303)


def _audio_duration(raw: bytes) -> float | None:
    try:
        result = subprocess.run(
            ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "default=nw=1:nk=1", "pipe:0"],
            input=raw,
            capture_output=True,
            timeout=15,
        )
        if result.returncode == 0:
            return float((result.stdout or b"0").decode().strip())
    except Exception:
        pass
    return None


@app.post("/profile/create")
async def profile_create(
    user: dict[str, Any] = Depends(require_auth),
    name: str = Form(""),
    file: UploadFile = File(...),
):
    raw = await file.read()
    if not raw:
        return RedirectResponse("/profile?error=Bo%C5%9F%20dosya", status_code=303)
    duration = _audio_duration(raw)
    if duration is None or duration < 10 or duration > 60:
        return RedirectResponse("/profile?error=Referans%20ses%2010%E2%80%9360%20saniye%20olmal%C4%B1", status_code=303)
    created = voice_profiles.create_profile(name.strip() or "Ses profili", file.filename or "reference.wav", raw)
    if not created:
        return RedirectResponse("/profile?error=Ses%20profili%20olu%C5%9Fturulamad%C4%B1", status_code=303)
    set_user_voice_profile(user["username"], created["id"], created["name"])
    return RedirectResponse("/profile?saved=1", status_code=303)


@app.get("/profile/{profile_id}/preview")
def profile_preview(profile_id: str, _: dict[str, Any] = Depends(require_auth)):
    selected = next((item for item in voice_profile_list() if item["id"] == profile_id), None)
    if not selected:
        raise HTTPException(status_code=404, detail="Profil bulunamadı.")
    audio, _ = voice_profiles.synthesize_local_with_usage("Merhaba, bu ses profili önizlemesidir.", profile_id)
    if not audio:
        raise HTTPException(status_code=502, detail="Yerel ses önizlemesi oluşturulamadı; ElevenLabs çağrısı yapılmadı.")
    return Response(content=audio, media_type="audio/wav")


@app.post("/profile/{profile_id}/rename")
def profile_rename(
    profile_id: str,
    user: dict[str, Any] = Depends(require_auth),
    name: str = Form(""),
):
    selected = next((item for item in voice_profile_list() if item["id"] == profile_id), None)
    if not selected:
        return RedirectResponse("/profile?error=Profil%20bulunamad%C4%B1", status_code=303)
    if not name.strip():
        return RedirectResponse("/profile?error=Profil%20ad%C4%B1%20bo%C5%9F%20olamaz", status_code=303)
    rename_profile_alias(profile_id, name.strip()[:120])
    if user.get("voice_profile") == profile_id:
        set_user_voice_profile(user["username"], profile_id, name.strip()[:120])
    return RedirectResponse("/profile?saved=1", status_code=303)


@app.post("/profile/{profile_id}/delete")
def profile_delete(profile_id: str, _: dict[str, Any] = Depends(require_auth)):
    if any(item.get("voice_profile") == profile_id for item in list_users()):
        return RedirectResponse("/profile?error=Profil%20bir%20kullan%C4%B1c%C4%B1ya%20atanm%C4%B1%C5%9F", status_code=303)
    if not voice_profiles.delete_profile(profile_id):
        return RedirectResponse("/profile?error=Profil%20silinemedi", status_code=303)
    delete_profile_alias(profile_id)
    return RedirectResponse("/profile?saved=1", status_code=303)


@app.get("/users", response_class=HTMLResponse)
def users_page(
    request: Request,
    user: dict[str, Any] = Depends(require_admin),
    error: str | None = None,
):
    return templates.TemplateResponse(
        request,
        "users.html",
        {
            "current_user": user,
            "users": list_users(),
            "profiles": voice_profile_list(),
            "error": error,
        },
    )


@app.post("/users")
def user_create(
    user: dict[str, Any] = Depends(require_admin),
    display_name: str = Form(""),
    username: str = Form(...),
    password: str = Form(...),
    role: str = Form("user"),
):
    username = username.strip().lower()
    if not re.fullmatch(r"[a-z0-9._-]{3,32}", username):
        return RedirectResponse("/users?error=Ge%C3%A7ersiz%20kullan%C4%B1c%C4%B1%20ad%C4%B1", status_code=303)
    if role not in {"admin", "user"}:
        role = "user"
    if len(password) < 6:
        return RedirectResponse("/users?error=%C5%9Eifre%20en%20az%206%20karakter%20olmal%C4%B1", status_code=303)
    if any(item["username"] == username for item in list_users()):
        return RedirectResponse("/users?error=Kullan%C4%B1c%C4%B1%20zaten%20var", status_code=303)
    with conn() as database:
        database.execute(
            "INSERT INTO users (username, password_hash, role, display_name, active, created_at, updated_at) "
            "VALUES (?, ?, ?, ?, 1, ?, ?)",
            (username, _hash_password(password), role, display_name.strip() or username, now(), now()),
        )
    return RedirectResponse("/users", status_code=303)


@app.post("/users/{username}/update")
def user_update(
    username: str,
    user: dict[str, Any] = Depends(require_admin),
    display_name: str = Form(""),
    role: str = Form("user"),
    password: str = Form(""),
    active: str = Form("0"),
):
    target = next((item for item in list_users() if item["username"] == username), None)
    if not target:
        raise HTTPException(status_code=404, detail="Kullanıcı bulunamadı.")
    if role not in {"admin", "user"}:
        role = "user"
    is_active = 1 if active == "1" else 0
    if username == user["username"] and not is_active:
        return RedirectResponse("/users?error=Kendinizi%20pasifle%C5%9Ftiremezsiniz", status_code=303)
    fields = ["display_name = ?", "role = ?", "active = ?", "updated_at = ?"]
    values: list[Any] = [display_name.strip() or username, role, is_active, now()]
    if password.strip():
        if len(password) < 6:
            return RedirectResponse("/users?error=%C5%9Eifre%20en%20az%206%20karakter%20olmal%C4%B1", status_code=303)
        fields.append("password_hash = ?")
        values.append(_hash_password(password))
    values.append(username)
    with conn() as database:
        database.execute(f"UPDATE users SET {', '.join(fields)} WHERE username = ?", values)
        if not is_active:
            database.execute("DELETE FROM sessions WHERE username = ?", (username,))
    return RedirectResponse("/users", status_code=303)


@app.post("/users/{username}/voice-profile")
def user_voice_profile(
    username: str,
    user: dict[str, Any] = Depends(require_admin),
    profile_id: str = Form(""),
):
    target = next((item for item in list_users() if item["username"] == username), None)
    if not target:
        raise HTTPException(status_code=404, detail="Kullanıcı bulunamadı.")
    if not profile_id:
        set_user_voice_profile(username, "", "")
        return RedirectResponse("/users", status_code=303)
    selected = next((item for item in voice_profile_list() if item["id"] == profile_id), None)
    if not selected:
        return RedirectResponse("/users?error=Profil%20bulunamad%C4%B1", status_code=303)
    set_user_voice_profile(username, selected["id"], selected["name"])
    return RedirectResponse("/users", status_code=303)


@app.get("/robots.txt", response_class=PlainTextResponse)
def robots():
    body = "\n".join([
        "User-agent: *",
        "Allow: /$",
        "Allow: /static/",
        "Allow: /sample/",
        "Disallow: /app",
        "Disallow: /register",
        "Disallow: /verify-email",
        "Disallow: /queries",
        "Disallow: /users",
        "Disallow: /profile",
        "Disallow: /jobs/",
        "Disallow: /api/",
        "Disallow: /login",
        "",
        "Sitemap: https://parsel.zk.net.tr/sitemap.xml",
        "",
    ])
    return PlainTextResponse(body, headers={"Cache-Control": "public, max-age=3600"})


@app.get("/sitemap.xml")
def sitemap():
    today = now().split("T", 1)[0]
    body = (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
        '  <url><loc>https://parsel.zk.net.tr/</loc>'
        f'<lastmod>{today}</lastmod><changefreq>weekly</changefreq><priority>1.0</priority></url>\n'
        '</urlset>\n'
    )
    return Response(body, media_type="application/xml", headers={"Cache-Control": "public, max-age=3600"})


@app.get("/favicon.ico")
def favicon():
    return FileResponse(
        BASE_DIR / "static" / "favicon.ico",
        media_type="image/x-icon",
        headers={"Cache-Control": "public, max-age=604800"},
    )


@app.get("/apple-touch-icon.png")
def apple_touch_icon():
    return FileResponse(
        BASE_DIR / "static" / "apple-touch-icon.png",
        media_type="image/png",
        headers={"Cache-Control": "public, max-age=604800"},
    )


@app.middleware("http")
async def seo_headers(request: Request, call_next):
    response = await call_next(request)
    path = request.url.path
    private = path in {"/login", "/register", "/verify-email"} or path.startswith(("/app", "/queries", "/users", "/profile", "/jobs", "/api"))
    if private:
        response.headers["X-Robots-Tag"] = "noindex, nofollow"
    if path == "/":
        response.headers["Link"] = '<https://parsel.zk.net.tr/sitemap.xml>; rel="sitemap"'
    return response


@app.get("/health")
def health() -> dict[str, Any]:
    return {
        "status": "ok",
        "service": "parsel-ai",
        "time": now(),
        "google_key": bool(GOOGLE_MAPS_API_KEY),
    }


def sample_context() -> dict[str, Any] | None:
    job = get_job(SAMPLE_JOB_ID)
    if not job or job.get("status") != "done" or not job.get("result"):
        return None
    result = job["result"]
    variants = video_variants(result)
    assets = result.get("assets") or {}
    videos = []
    for aspect in ("16:9", "9:16"):
        brand_key = f"{aspect}:brand"
        variant_key = brand_key if (variants.get(brand_key) or {}).get("status") == "done" else aspect
        variant = variants.get(variant_key) or {}
        filename = str(variant.get("file") or "")
        if variant.get("status") != "done" or not filename:
            continue
        path = DATA_DIR / "jobs" / SAMPLE_JOB_ID / "assets" / filename
        if not path.is_file():
            continue
        version = int(path.stat().st_mtime)
        poster = ""
        still = DATA_DIR / "jobs" / SAMPLE_JOB_ID / "assets" / "video_still.png"
        if still.is_file():
            poster = f"/sample/files/{quote('video_still.png')}?v={int(still.stat().st_mtime)}"
        videos.append({
            "aspect": aspect,
            "label": ("16:9 marka tanıtım" if aspect == "16:9" else "9:16 marka Shorts") if variant_key == brand_key else ("16:9 tanıtım" if aspect == "16:9" else "9:16 Shorts / Reels"),
            "url": f"/sample/files/{quote(filename)}?v={version}",
            "poster": poster,
            "duration": variant.get("duration"),
            "width": variant.get("width"),
            "height": variant.get("height"),
        })
    if not videos:
        return None
    parcel = result.get("parcel") or {}
    zoning = result.get("zoning") or {}
    plan = (zoning.get("plan") or [{}])[0] if zoning.get("plan") else {}
    il = tr_title(parcel.get("il"))
    ilce = tr_title(parcel.get("ilce"))
    mahalle = tr_title(parcel.get("mahalle"))
    ada = parcel.get("ada") or ""
    parsel = parcel.get("parsel") or ""
    area = parcel.get("alan_text") or parcel.get("alan")
    image = ""
    for candidate in ("satellite_overlay.png", "satellite_context.png", "parcel_plan.png"):
        if candidate in assets and (DATA_DIR / "jobs" / SAMPLE_JOB_ID / "assets" / candidate).is_file():
            image = f"/sample/files/{quote(candidate)}?v={int((DATA_DIR / 'jobs' / SAMPLE_JOB_ID / 'assets' / candidate).stat().st_mtime)}"
            break
    return {
        "title": f"{il} / {ilce} / {mahalle} · {ada}/{parsel}",
        "eyebrow": "ÖRNEK SORGU",
        "area": area,
        "plan": plan.get("label") or "İmar bilgisi",
        "plan_source": zoning.get("source") or "Belediye imar kaydı",
        "image": image,
        "videos": videos,
        "disclaimer": zoning.get("disclaimer") or "Bilgi amaçlıdır; resmî imar belgesi değildir.",
    }


@app.get("/sample/files/{filename}")
def sample_file(filename: str):
    if Path(filename).name != filename:
        raise HTTPException(status_code=400, detail="Geçersiz dosya.")
    job = get_job(SAMPLE_JOB_ID)
    if not job or not job.get("result"):
        raise HTTPException(status_code=404, detail="Örnek sorgu bulunamadı.")
    result = job["result"]
    allowed = set((result.get("assets") or {}).keys())
    for variant in video_variants(result).values():
        if variant.get("file"):
            allowed.add(str(variant["file"]))
    allowed.add("video_still.png")
    if filename not in allowed:
        raise HTTPException(status_code=404, detail="Dosya bulunamadı.")
    path = DATA_DIR / "jobs" / SAMPLE_JOB_ID / "assets" / filename
    if not path.is_file():
        raise HTTPException(status_code=404, detail="Dosya bulunamadı.")
    return FileResponse(path, headers={"Cache-Control": "public, max-age=3600"})


def _render_legal(request: Request, slug: str):
    page = LEGAL_PAGES[slug]
    return templates.TemplateResponse(
        request,
        "legal.html",
        {"slug": slug, "page": page, "contact": LEGAL_CONTACT, "updated": LEGAL_CONTACT["updated"]},
    )


@app.get("/kvkk", response_class=HTMLResponse)
def legal_kvkk(request: Request):
    return _render_legal(request, "kvkk")


@app.get("/gizlilik", response_class=HTMLResponse)
def legal_privacy(request: Request):
    return _render_legal(request, "gizlilik")


@app.get("/kullanim-kosullari", response_class=HTMLResponse)
def legal_terms(request: Request):
    return _render_legal(request, "kullanim-kosullari")


@app.get("/iletisim", response_class=HTMLResponse)
def legal_contact(request: Request):
    return _render_legal(request, "iletisim")


@app.get("/", response_class=HTMLResponse)
def landing(request: Request):
    return templates.TemplateResponse(
        request,
        "landing.html",
        {
            "current_user": _session_user(request),
            "services": INTEGRATIONS,
            "pending_districts": PENDING_DISTRICTS,
            "imar_count": len([item for item in INTEGRATIONS if item.get("category") == "İmar"]),
            "coverage_count": 59,
            "sample": sample_context(),
            "google_site_verification": GOOGLE_SITE_VERIFICATION,
        },
    )


@app.get("/app", response_class=HTMLResponse)
def app_page(request: Request, user: dict[str, Any] = Depends(require_auth)):
    return templates.TemplateResponse(
        request,
        "index.html",
        {"current_user": user, "services": INTEGRATIONS, "google_key": GOOGLE_MAPS_API_KEY},
    )


def _studio_payload_from_job(job: dict[str, Any]) -> dict[str, Any] | None:
    result = job.get("result") or {}
    if not result:
        return None
    parcel = result.get("parcel") or {}
    geometry = parcel.get("geometry")
    if not geometry:
        ring = (result.get("geometry") or {}).get("ring") or []
        if len(ring) >= 3:
            geometry = {"type": "Polygon", "coordinates": [ring]}
    if not geometry:
        return None
    display = dict(parcel)
    title = result.get("building_name") or f"Ada {display.get('ada') or '—'} / Parsel {display.get('parsel') or '—'}"
    subtitle = " / ".join(str(item) for item in [display.get("il"), display.get("ilce"), display.get("mahalle")] if item)
    try:
        data = studio.summarize_geometry(geometry, str(title), "job")
    except studio.StudioError:
        return None
    data["subtitle"] = subtitle
    data["job_id"] = job.get("id")
    data["is_share"] = False
    data["share_token"] = None
    return data


def _studio_job_options(user: dict[str, Any]) -> list[dict[str, Any]]:
    options = []
    for item in list_jobs_for(user, limit=120):
        result = item.get("result") or {}
        if item.get("status") != "done" or not result.get("parcel", {}).get("geometry"):
            continue
        parcel = result.get("parcel") or {}
        title = result.get("building_name") or f"Ada {parcel.get('ada') or '—'} / Parsel {parcel.get('parsel') or '—'}"
        place = " / ".join(str(value) for value in [parcel.get("il"), parcel.get("ilce"), parcel.get("mahalle")] if value)
        options.append({"id": item["id"], "title": title, "place": place, "owner": item.get("owner") or ""})
    return options[:40]


@app.get("/studio", response_class=HTMLResponse)
def studio_page(
    request: Request,
    job: str | None = None,
    user: dict[str, Any] = Depends(require_auth),
):
    studio_data = None
    error = None
    if job:
        item = get_job(job)
        if not item:
            error = "İş bulunamadı."
        elif not can_access(user, item):
            error = "Bu işe erişim yetkiniz yok."
        else:
            studio_data = _studio_payload_from_job(item)
            if not studio_data:
                error = "Bu işin parsel geometrisi 3D stüdyo için uygun değil."
    return templates.TemplateResponse(
        request,
        "studio.html",
        {
            "current_user": user,
            "studio_data": studio_data,
            "jobs": _studio_job_options(user),
            "selected_job": job or "",
            "is_share": False,
            "error": error,
        },
    )


@app.get("/studio/s/{token}", response_class=HTMLResponse)
def studio_share_page(request: Request, token: str):
    with conn() as database:
        row = database.execute("SELECT * FROM studio_shares WHERE token = ?", (token,)).fetchone()
    if not row:
        raise HTTPException(status_code=404, detail="Paylaşım bulunamadı.")
    try:
        data = json.loads(row["data_json"])
    except Exception as exc:
        raise HTTPException(status_code=404, detail="Paylaşım okunamadı.") from exc
    data["is_share"] = True
    data["share_token"] = token
    data["job_id"] = None
    return templates.TemplateResponse(
        request,
        "studio.html",
        {
            "current_user": _session_user(request),
            "studio_data": data,
            "jobs": [],
            "selected_job": "",
            "is_share": True,
            "error": None,
        },
    )


@app.post("/api/studio/parse")
async def studio_parse(
    file: UploadFile = File(...),
    user: dict[str, Any] = Depends(require_auth),
):
    content = await file.read(studio.MAX_UPLOAD_BYTES + 1)
    try:
        data = studio.parse_upload(file.filename or "parsel.geojson", content)
    except studio.StudioError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    data["job_id"] = None
    data["is_share"] = False
    data["share_token"] = None
    return JSONResponse(data)


@app.post("/api/studio/share")
async def studio_share(
    request: Request,
    user: dict[str, Any] = Depends(require_auth),
):
    try:
        payload = await request.json()
    except Exception as exc:
        raise HTTPException(status_code=400, detail="Geçersiz istek.") from exc
    try:
        data = studio.normalize_share(payload if isinstance(payload, dict) else {})
    except studio.StudioError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    token = secrets.token_urlsafe(12)
    data.pop("is_share", None)
    with conn() as database:
        database.execute(
            "INSERT INTO studio_shares (token, owner, title, data_json, created_at) VALUES (?, ?, ?, ?, ?)",
            (token, user["username"], data.get("title") or "Parsel", json.dumps(data, ensure_ascii=False), now()),
        )
    return JSONResponse({"token": token, "url": f"{PUBLIC_URL}/studio/s/{token}"})


@app.get("/queries", response_class=HTMLResponse)
def queries_page(
    request: Request,
    user: dict[str, Any] = Depends(require_auth),
    q: str = "",
    status: str = "",
    owner: str = "",
    page: int = 1,
):
    page = max(1, page)
    page_size = 25
    jobs, total = query_jobs(user, q, status, owner, page, page_size)
    pages = max(1, (total + page_size - 1) // page_size)
    if page > pages:
        page = pages
        jobs, total = query_jobs(user, q, status, owner, page, page_size)
    base = {k: v for k, v in {"q": q, "status": status, "owner": owner}.items() if v}
    page_links = []
    for number in range(max(1, page - 2), min(pages, page + 2) + 1):
        params = dict(base, page=number)
        page_links.append({"number": number, "url": "/queries?" + urlencode(params)})
    return templates.TemplateResponse(
        request,
        "queries.html",
        {
            "current_user": user,
            "jobs": jobs,
            "total": total,
            "page": page,
            "pages": pages,
            "page_links": page_links,
            "filters": {"q": q, "status": status, "owner": owner},
            "users": list_users() if user.get("role") == "admin" else [],
            "status_labels": STATUS_LABELS,
        },
    )


@app.post("/jobs/{job_id}/delete")
def delete_job(job_id: str, user: dict[str, Any] = Depends(require_admin)):
    job = get_job(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="İş bulunamadı.")
    with conn() as database:
        database.execute("DELETE FROM jobs WHERE id = ?", (job_id,))
    shutil.rmtree(DATA_DIR / "jobs" / job_id, ignore_errors=True)
    return RedirectResponse("/queries", status_code=303)


@app.get("/api/geo/provinces")
def api_provinces(_: str = Depends(require_auth)):
    try:
        return {"items": tkgm.provinces()}
    except Exception as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc


@app.get("/api/geo/districts/{il_id}")
def api_districts(il_id: str, _: str = Depends(require_auth)):
    try:
        return {"items": tkgm.districts(il_id)}
    except Exception as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc


@app.get("/api/geo/neighborhoods/{ilce_id}")
def api_neighborhoods(ilce_id: str, _: str = Depends(require_auth)):
    try:
        return {"items": tkgm.neighborhoods(ilce_id)}
    except Exception as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc


@app.post("/api/jobs")
def api_create_job(payload: JobInput, user: dict[str, Any] = Depends(require_auth)):
    data = payload.model_dump(exclude_none=True)
    has_coord = data.get("lat") is not None and data.get("lon") is not None
    has_parcel = data.get("mahalle_id") and data.get("ada") and data.get("parsel")
    if not has_coord and not has_parcel:
        raise HTTPException(status_code=422, detail="Ada/parsel veya koordinat bilgisi gerekli.")
    job_id = create_job(data, user["username"])
    return {"id": job_id, "url": f"/jobs/{job_id}"}


@app.post("/api/jobs/{job_id}/video")
def api_create_video(job_id: str, payload: VideoRequest, user: dict[str, Any] = Depends(require_auth)):
    aspect = payload.aspect.strip()
    engine = (payload.engine or "mpt").strip().lower()
    if aspect not in {"16:9", "9:16"}:
        raise HTTPException(status_code=422, detail="Geçersiz video oranı.")
    if engine not in VIDEO_PROVIDERS:
        raise HTTPException(status_code=422, detail="Geçersiz video motoru.")
    if engine in {"brand", "elevenlabs", "gemini"} and not voice_profiles.elevenlabs_ready():
        raise HTTPException(status_code=422, detail="ElevenLabs API anahtarı veya varsayılan sesi tanımlı değil.")
    if engine == "gemini" and not gemini_script.ready():
        raise HTTPException(status_code=422, detail="GOOGLE_API_KEY tanımlı değil.")
    job = get_job(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="İş bulunamadı.")
    if not can_access(user, job):
        raise HTTPException(status_code=403, detail="Bu işe erişim yetkiniz yok.")
    if job.get("status") != "done":
        raise HTTPException(status_code=409, detail="Video için işin tamamlanması gerekir.")
    if engine == "brand" and not brand_profile(job.get("owner") or user["username"]).get("ready"):
        raise HTTPException(status_code=422, detail="Marka profili tamamlanmamış: açılış, kapanış ve WhatsApp gerekli.")
    variants = video_variants(job.get("result"))
    variant_key = video_variant_key(aspect, engine)
    existing = variants.get(variant_key) or {}
    if existing.get("status") in {"queued", "processing"}:
        return {"status": existing.get("status"), "aspect": aspect, "engine": engine, "video": existing}
    if existing.get("status") == "done" and not payload.force:
        return {"status": "done", "aspect": aspect, "engine": engine, "video": existing}
    key = (job_id, variant_key)
    with _video_lock:
        if key in _video_running:
            return {"status": "processing", "aspect": aspect, "engine": engine, "video": existing}
        _video_running.add(key)
    result = job.get("result") or {}
    variants = video_variants(result)
    voice_profile, voice_profile_name = effective_voice_profile(user)
    variants[variant_key] = {
        "status": "queued",
        "progress": 0,
        "aspect": aspect,
        "engine": engine,
        "provider": VIDEO_PROVIDERS[engine],
        "error": None,
        "voice_profile": voice_profile if engine == "mpt" else None,
        "voice_profile_name": voice_profile_name if engine == "mpt" else "ElevenLabs",
    }
    result["video_variants"] = variants
    set_job(job_id, result=result)
    threading.Thread(
        target=_video_worker,
        args=(job_id, aspect, variant_key, voice_profile, voice_profile_name, engine),
        daemon=True,
    ).start()
    return {"status": "queued", "aspect": aspect, "engine": engine}


@app.post("/jobs/{job_id}/regenerate")
def regenerate_job_video(
    job_id: str,
    aspect: str = Form("16:9"),
    engine: str = Form("mpt"),
    user: dict[str, Any] = Depends(require_auth),
):
    try:
        api_create_video(job_id, VideoRequest(aspect=aspect, engine=engine, force=True), user)
    except HTTPException as exc:
        return RedirectResponse(f"/queries?regen_error={quote(str(exc.detail))}", status_code=303)
    return RedirectResponse(f"/jobs/{job_id}", status_code=303)


@app.get("/api/jobs/{job_id}")
def api_job(job_id: str, user: dict[str, Any] = Depends(require_auth)):
    job = get_job(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="İş bulunamadı.")
    if not can_access(user, job):
        raise HTTPException(status_code=403, detail="Bu işe erişim yetkiniz yok.")
    result = job["result"]
    if result:
        result = {**result, "video_variants": video_variants(result)}
    return {
        "id": job["id"],
        "status": job["status"],
        "step": job["step"],
        "error": job["error"] if user.get("role") == "admin" else None,
        "error_user": error_user_message(job["error"]),
        "result": result,
        "assets": asset_urls(job_id, job["result"]),
        "created_at": job["created_at"],
        "updated_at": job["updated_at"],
    }


@app.post("/jobs/{job_id}/market-research")
def job_market_research(
    job_id: str,
    user: dict[str, Any] = Depends(require_auth),
):
    job = get_job(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="İş bulunamadı.")
    if not can_access(user, job):
        raise HTTPException(status_code=403, detail="Bu işe erişim yetkiniz yok.")
    result = job.get("result") or {}
    data = dict(result)
    data["price"] = (job.get("input") or {}).get("price") or ""
    try:
        research = hepsiemlak.search(data)
    except Exception as exc:
        return RedirectResponse(f"/jobs/{job_id}?market_error={quote(str(exc))}#market", status_code=303)
    result["market_research"] = research
    set_job(job_id, result=result)
    return RedirectResponse(f"/jobs/{job_id}?market=saved#market", status_code=303)


@app.post("/jobs/{job_id}/agent-summary")
def job_agent_summary(
    job_id: str,
    summary: str = Form(""),
    user: dict[str, Any] = Depends(require_auth),
):
    job = get_job(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="İş bulunamadı.")
    if not can_access(user, job):
        raise HTTPException(status_code=403, detail="Bu işe erişim yetkiniz yok.")
    text = (summary or "").strip()
    if not text:
        return RedirectResponse(f"/jobs/{job_id}?summary_error={quote('Ajan özeti boş olamaz.')}#summary", status_code=303)
    result = job.get("result") or {}
    agent = result.setdefault("agent", {})
    agent["summary"] = text[:4000]
    agent["summary_edited"] = True
    agent["summary_edited_at"] = now()
    agent["summary_edited_by"] = user["username"]
    result["agent"] = agent
    set_job(job_id, result=result)
    job_dir = DATA_DIR / "jobs" / job_id
    (job_dir / "data.json").write_text(json.dumps(result, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
    render.write_report(job_dir / "report.md", result)
    _rebuild_bundle(job_id)
    return RedirectResponse(f"/jobs/{job_id}?summary=saved#summary", status_code=303)


@app.get("/jobs/{job_id}", response_class=HTMLResponse)
def job_page(
    request: Request,
    job_id: str,
    user: dict[str, Any] = Depends(require_auth),
    youtube: str | None = None,
    youtube_error: str | None = None,
    asset_status: str | None = None,
    asset_error: str | None = None,
    summary: str | None = None,
    summary_error: str | None = None,
    market: str | None = None,
    market_error: str | None = None,
):
    job = get_job(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="İş bulunamadı.")
    if not can_access(user, job):
        raise HTTPException(status_code=403, detail="Bu işe erişim yetkiniz yok.")
    result = job["result"]
    input_data = job.get("input") or {}
    display = dict((result or {}).get("parcel") or {})
    for key in ("il", "ilce", "mahalle"):
        if not display.get(key) and input_data.get(key):
            display[key] = input_data.get(key)
    if not display.get("ada") and input_data.get("ada"):
        display["ada"] = input_data.get("ada")
    if not display.get("parsel") and input_data.get("parsel"):
        display["parsel"] = input_data.get("parsel")
    if not display.get("lat") and input_data.get("lat") is not None:
        display["lat"] = input_data.get("lat")
        display["lon"] = input_data.get("lon")
    for key in ("il", "ilce", "mahalle", "idari_mahalle", "tapu_mahalle"):
        if display.get(key):
            display[key] = tr_title(display[key])

    variants = video_variants(result)
    for variant in variants.values():
        if isinstance(variant, dict) and variant.get("status") == "done" and not variant.get("duration") and variant.get("file"):
            variant["duration"] = _probe_seconds(DATA_DIR / "jobs" / job_id / "assets" / variant["file"]) or 0
        if isinstance(variant, dict):
            variant["display_cost_usd"] = float(variant.get("cost_usd") or 0) * (1.0 if user.get("role") == "admin" else USER_COST_MULTIPLIER)
    job_voice_name = next(
        (item.get("voice_profile_name") for item in variants.values() if item.get("voice_profile_name")),
        user.get("voice_profile_name"),
    )
    zoning = (result or {}).get("zoning") or {}
    geometry_area = ((result or {}).get("geometry") or {}).get("area_m2")
    zoning_area = (zoning.get("parcel") or {}).get("alan_m2") if zoning.get("status") == "found" else None
    area_diff = None
    if geometry_area and zoning_area:
        diff = abs(float(zoning_area) - float(geometry_area))
        if diff > 0.5:
            area_diff = {"difference": diff, "percent": diff / float(geometry_area) * 100}

    report_html = ""
    if result:
        report_path = DATA_DIR / "jobs" / job_id / "report.md"
        if report_path.exists():
            report_text = report_path.read_text(encoding="utf-8")
            # Kaynak listesi sayfadaki kaynak paneliyle tekrarlanmasın.
            report_text = report_text.split("\n## Kaynaklar\n", 1)[0]
            report_html = markdown.markdown(report_text, extensions=["tables", "fenced_code"])
    raw_error = job.get("error")
    return templates.TemplateResponse(
        request,
        "job.html",
        {
            "job": job,
            "result": result,
            "display": display,
            "assets": asset_urls(job_id, result),
            "asset_count": asset_file_count(job_id),
            "sources": unique_sources(result),
            "video_variants": variants,
            "job_voice_name": job_voice_name,
            "elevenlabs_ready": voice_profiles.elevenlabs_ready(),
            "gemini_ready": gemini_script.ready(),
            "brand_ready": brand_profile(job.get("owner") or user["username"]).get("ready"),
            "video_engines": ["brand", "mpt", "elevenlabs", "gemini"],
            "video_engine_labels": {"brand": "Marka şablonu", "mpt": "MoneyPrinter · yerel", "elevenlabs": "Yerel + ElevenLabs", "gemini": "Gemini + ElevenLabs"},
            "job_usage": with_user_price(usage_for_job(job_id), user),
            "usd_try": fx.usd_try_selling(),
            "area_diff": area_diff,
            "report_html": report_html,
            "current_user": user,
            "google_key": GOOGLE_MAPS_API_KEY,
            "user_error": error_user_message(raw_error),
            "raw_error": raw_error,
            "youtube_account": youtube_public_account(user["username"]),
            "youtube_oauth_ready": youtube_oauth.configured(),
            "youtube": youtube,
            "youtube_error": youtube_error,
            "asset_status": asset_status,
            "asset_error": asset_error,
            "summary": summary,
            "summary_error": summary_error,
            "market": market,
            "market_error": market_error,
            "market_research": (result or {}).get("market_research"),
            "hepsiemlak_ready": hepsiemlak.configured(),
        },
    )


@app.post("/jobs/{job_id}/youtube")
def youtube_publish(
    job_id: str,
    privacy: str = Form("public"),
    user: dict[str, Any] = Depends(require_auth),
):
    job = get_job(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="İş bulunamadı.")
    if not can_access(user, job):
        raise HTTPException(status_code=403, detail="Bu işe erişim yetkiniz yok.")
    result = job.get("result") or {}
    variants = video_variants(result)
    variant_key = "9:16:brand"
    variant = variants.get(variant_key) or {}
    if variant.get("status") != "done" or not variant.get("file"):
        return RedirectResponse(f"/jobs/{job_id}?youtube_error={quote('Önce 9:16 marka videosunu üretin.')}#youtube-package", status_code=303)
    assets_dir = DATA_DIR / "jobs" / job_id / "assets"
    video_path = assets_dir / str(variant.get("file"))
    title_path = assets_dir / "youtube_title.txt"
    description_path = assets_dir / "youtube_description.txt"
    if not video_path.is_file() or not title_path.is_file() or not description_path.is_file():
        return RedirectResponse(f"/jobs/{job_id}?youtube_error={quote('YouTube paketi eksik; videoyu yeniden üretin.')}#youtube-package", status_code=303)
    if privacy not in {"private", "unlisted", "public"}:
        privacy = "public"
    try:
        data = dict(result)
        data["price"] = (job.get("input") or {}).get("price") or ""
        title = title_path.read_text(encoding="utf-8").strip()
        description = description_path.read_text(encoding="utf-8").strip()
        hashtags = youtube_package.hashtags(data)
        hashtag_line = " ".join(hashtags)
        if hashtag_line and "#Shorts" not in description:
            description = f"{description}\n\n{hashtag_line}"
        token = youtube_access_token(user["username"])
        uploaded = youtube_oauth.upload_video(
            token,
            video_path,
            title,
            description,
            privacy,
            tags=youtube_package.tags(data),
            cover_path=assets_dir / "cover.jpg",
        )
    except Exception as exc:
        return RedirectResponse(f"/jobs/{job_id}?youtube_error={quote(str(exc))}#youtube-package", status_code=303)
    uploaded["published_at"] = now()
    uploaded["published_by"] = user["username"]
    result.setdefault("youtube_uploads", []).append(uploaded)
    variant["youtube_url"] = uploaded["url"]
    variant["youtube_video_id"] = uploaded["video_id"]
    variant["youtube_privacy"] = uploaded["privacy_status"]
    result["video_variants"] = variants
    set_job(job_id, result=result)
    return RedirectResponse(f"/jobs/{job_id}?youtube=published#youtube-package", status_code=303)


@app.post("/jobs/{job_id}/retry")
def job_retry(job_id: str, user: dict[str, Any] = Depends(require_auth)):
    job = get_job(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="İş bulunamadı.")
    if not can_access(user, job):
        raise HTTPException(status_code=403, detail="Bu işe erişim yetkiniz yok.")
    new_id = create_job(job.get("input") or {}, user["username"])
    return RedirectResponse(f"/jobs/{new_id}", status_code=303)


@app.get("/jobs/{job_id}/thumbs/{filename}")
def job_thumb(job_id: str, filename: str, user: dict[str, Any] = Depends(require_auth)):
    if Path(filename).name != filename:
        raise HTTPException(status_code=400, detail="Geçersiz dosya.")
    job = get_job(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="İş bulunamadı.")
    if not can_access(user, job):
        raise HTTPException(status_code=403, detail="Bu işe erişim yetkiniz yok.")
    path = DATA_DIR / "jobs" / job_id / "thumbs" / filename
    if not path.is_file():
        raise HTTPException(status_code=404, detail="Dosya bulunamadı.")
    return FileResponse(path)


def video_alias_parts(variant: dict[str, Any]) -> tuple[str, str]:
    aspect = str(variant.get("aspect") or "16:9")
    engine = str(variant.get("engine") or "mpt").lower()
    base = "9x16" if aspect == "9:16" else "16x9"
    suffix = {"mpt": "", "elevenlabs": "-eleven", "gemini": "-gemini", "brand": "-brand"}.get(engine, f"-{engine}")
    return base + suffix, engine


def _find_job_by_public_prefix(short: str) -> dict[str, Any] | None:
    if not re.fullmatch(r"[a-f0-9]{8,16}", short):
        return None
    with conn() as database:
        rows = database.execute("SELECT id FROM jobs WHERE id LIKE ? LIMIT 2", (short + "%",)).fetchall()
    if len(rows) != 1:
        return None
    return get_job(rows[0]["id"])


@app.get("/v/{short}/{filename}")
def public_video_alias(short: str, filename: str):
    if not filename.lower().endswith(".mp4") or Path(filename).name != filename:
        raise HTTPException(status_code=404, detail="Video bulunamadı.")
    job = _find_job_by_public_prefix(short)
    if not job:
        raise HTTPException(status_code=404, detail="Video bulunamadı.")
    label = filename[:-4]
    for variant in video_variants(job.get("result")).values():
        if not isinstance(variant, dict) or not variant.get("file"):
            continue
        alias, _ = video_alias_parts(variant)
        if alias != label:
            continue
        path = DATA_DIR / "jobs" / job["id"] / "assets" / str(variant["file"])
        if not path.is_file():
            raise HTTPException(status_code=404, detail="Video bulunamadı.")
        return FileResponse(path, media_type="video/mp4", headers={"Cache-Control": "public, max-age=3600"})
    raise HTTPException(status_code=404, detail="Video bulunamadı.")


@app.get("/p/{job_id}/{filename}")
def public_video_file(job_id: str, filename: str):
    if Path(filename).name != filename or not filename.lower().endswith(".mp4"):
        raise HTTPException(status_code=400, detail="Geçersiz dosya.")
    job = get_job(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="İş bulunamadı.")
    allowed = {
        str(variant.get("file"))
        for variant in video_variants(job.get("result")).values()
        if isinstance(variant, dict) and variant.get("file")
    }
    if filename not in allowed:
        raise HTTPException(status_code=404, detail="Video bulunamadı.")
    path = DATA_DIR / "jobs" / job_id / "assets" / filename
    if not path.is_file():
        raise HTTPException(status_code=404, detail="Video bulunamadı.")
    return FileResponse(path, media_type="video/mp4", headers={"Cache-Control": "public, max-age=3600"})


@app.post("/jobs/{job_id}/assets")
async def job_asset_upload(
    job_id: str,
    files: list[UploadFile] = File(...),
    user: dict[str, Any] = Depends(require_auth),
):
    job = get_job(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="İş bulunamadı.")
    if not can_access(user, job):
        raise HTTPException(status_code=403, detail="Bu işe erişim yetkiniz yok.")
    assets_dir = DATA_DIR / "jobs" / job_id / "assets"
    assets_dir.mkdir(parents=True, exist_ok=True)
    prepared: list[tuple[str, str, bytes]] = []
    for upload in files:
        if not upload or not upload.filename:
            continue
        raw = await upload.read()
        if not raw or len(raw) > 25 * 1024 * 1024:
            return RedirectResponse(f"/jobs/{job_id}?asset_error={quote('Görsel 25 MB sınırını aşıyor.')}#assets", status_code=303)
        suffix = Path(upload.filename).suffix.lower()
        if suffix not in {".png", ".jpg", ".jpeg", ".webp"}:
            return RedirectResponse(f"/jobs/{job_id}?asset_error={quote('Yalnızca PNG, JPEG veya WEBP yükleyin.')}#assets", status_code=303)
        try:
            with Image.open(BytesIO(raw)) as image:
                image.verify()
        except Exception:
            return RedirectResponse(f"/jobs/{job_id}?asset_error={quote('Dosya geçerli bir görsel değil.')}#assets", status_code=303)
        stem = re.sub(r"[^A-Za-z0-9._-]+", "_", Path(upload.filename).stem).strip("._-")[:50] or "gorsel"
        name = f"upload_{uuid.uuid4().hex[:10]}_{stem}{suffix}"
        prepared.append((name, f"Yüklenen görsel · {Path(upload.filename).stem[:60]}", raw))
    if not prepared:
        return RedirectResponse(f"/jobs/{job_id}?asset_error={quote('Yüklenecek görsel seçilmedi.')}#assets", status_code=303)
    with conn() as database:
        row = database.execute("SELECT result_json FROM jobs WHERE id = ?", (job_id,)).fetchone()
        result = json.loads(row["result_json"]) if row and row["result_json"] else {}
        assets = result.setdefault("assets", {})
        for name, label, raw in prepared:
            (assets_dir / name).write_bytes(raw)
            assets[name] = label
        database.execute(
            "UPDATE jobs SET result_json = ?, updated_at = ? WHERE id = ?",
            (json.dumps(result, ensure_ascii=False), now(), job_id),
        )
    _rebuild_bundle(job_id)
    return RedirectResponse(f"/jobs/{job_id}?asset_status=uploaded#assets", status_code=303)


@app.post("/jobs/{job_id}/assets/{filename}/delete")
def job_asset_delete(
    job_id: str,
    filename: str,
    user: dict[str, Any] = Depends(require_auth),
):
    if Path(filename).name != filename:
        raise HTTPException(status_code=400, detail="Geçersiz dosya.")
    job = get_job(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="İş bulunamadı.")
    if not can_access(user, job):
        raise HTTPException(status_code=403, detail="Bu işe erişim yetkiniz yok.")
    suffix = Path(filename).suffix.lower()
    if suffix not in {".png", ".jpg", ".jpeg", ".webp", ".gif"}:
        raise HTTPException(status_code=400, detail="Yalnızca görseller silinebilir.")
    assets_dir = DATA_DIR / "jobs" / job_id / "assets"
    target = assets_dir / filename
    if not target.is_file():
        raise HTTPException(status_code=404, detail="Görsel bulunamadı.")
    target.unlink(missing_ok=True)
    (DATA_DIR / "jobs" / job_id / "thumbs" / f"{Path(filename).stem}.webp").unlink(missing_ok=True)
    with conn() as database:
        row = database.execute("SELECT result_json FROM jobs WHERE id = ?", (job_id,)).fetchone()
        result = json.loads(row["result_json"]) if row and row["result_json"] else {}
        (result.setdefault("assets", {})).pop(filename, None)
        database.execute(
            "UPDATE jobs SET result_json = ?, updated_at = ? WHERE id = ?",
            (json.dumps(result, ensure_ascii=False), now(), job_id),
        )
    _rebuild_bundle(job_id)
    return RedirectResponse(f"/jobs/{job_id}?asset_status=deleted#assets", status_code=303)


@app.get("/jobs/{job_id}/files/{filename}")
def job_file(job_id: str, filename: str, download: bool = False, user: dict[str, Any] = Depends(require_auth)):
    if Path(filename).name != filename:
        raise HTTPException(status_code=400, detail="Geçersiz dosya.")
    job = get_job(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="İş bulunamadı.")
    if not can_access(user, job):
        raise HTTPException(status_code=403, detail="Bu işe erişim yetkiniz yok.")
    path = DATA_DIR / "jobs" / job_id / "assets" / filename
    if not path.is_file():
        raise HTTPException(status_code=404, detail="Dosya bulunamadı.")
    if download:
        return FileResponse(path, filename=_download_name(job, filename))
    return FileResponse(path)


@app.get("/jobs/{job_id}/download/{filename}")
def job_download(job_id: str, filename: str, user: dict[str, Any] = Depends(require_auth)):
    if Path(filename).name != filename:
        raise HTTPException(status_code=400, detail="Geçersiz dosya.")
    job = get_job(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="İş bulunamadı.")
    if not can_access(user, job):
        raise HTTPException(status_code=403, detail="Bu işe erişim yetkiniz yok.")
    result = job.get("result") or {}
    meta_files = {"bundle.zip", "report.md", "data.json", "storyboard.json"}
    if filename in meta_files:
        path = DATA_DIR / "jobs" / job_id / filename
    elif filename in (result.get("assets") or {}):
        path = DATA_DIR / "jobs" / job_id / "assets" / filename
    else:
        raise HTTPException(status_code=400, detail="Geçersiz dosya.")
    if not path.is_file():
        raise HTTPException(status_code=404, detail="Dosya bulunamadı.")
    return FileResponse(path, filename=_download_name(job, filename))


@app.exception_handler(HTTPException)
def http_error(request: Request, exc: HTTPException):
    if exc.status_code == 401:
        return JSONResponse({"detail": exc.detail}, status_code=401, headers=exc.headers)
    return JSONResponse({"detail": exc.detail}, status_code=exc.status_code)
