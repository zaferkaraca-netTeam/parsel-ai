import hashlib
import json
import logging
import os
import re
import secrets
import sqlite3
import threading
import traceback
import uuid
import zipfile
from datetime import datetime, timezone, timedelta
from pathlib import Path
from typing import Any, Optional
from urllib.parse import quote

import markdown
from fastapi import Depends, FastAPI, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse, RedirectResponse
from fastapi.security import HTTPBasic, HTTPBasicCredentials
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from pydantic import BaseModel

from .services import mpt_video, pipeline, tkgm, voice_profiles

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
]

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
logger = logging.getLogger("parsel-ai")

app = FastAPI(title="Parsel AI", docs_url=None, redoc_url=None)
app.mount("/static", StaticFiles(directory=str(BASE_DIR / "static")), name="static")
templates = Jinja2Templates(directory=str(BASE_DIR / "templates"))
security = HTTPBasic(auto_error=False)
SESSION_COOKIE = "parsel_session"
SESSION_DAYS = 7


class VideoRequest(BaseModel):
    aspect: str = "9:16"


class JobInput(BaseModel):
    il_id: str | None = None
    ilce_id: str | None = None
    mahalle_id: str | None = None
    ada: str | None = None
    parsel: str | None = None
    building_name: str | None = None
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
            "SELECT username, password_hash, role, display_name, voice_profile, voice_profile_name FROM users WHERE username = ?",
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
            "WHERE s.token = ? AND s.expires_at > ?",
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
            "SELECT username, password_hash, role, display_name, voice_profile, voice_profile_name FROM users WHERE username = ?",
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


def list_users() -> list[dict[str, Any]]:
    with conn() as database:
        rows = database.execute(
            "SELECT username, role, display_name, voice_profile, voice_profile_name, created_at FROM users ORDER BY username"
        ).fetchall()
    return [dict(row) for row in rows]


def set_user_voice_profile(username: str, profile_id: str, profile_name: str) -> None:
    with conn() as database:
        database.execute(
            "UPDATE users SET voice_profile = ?, voice_profile_name = ?, updated_at = ? WHERE username = ?",
            (profile_id or None, profile_name or None, now(), username),
        )


def get_job(job_id: str) -> dict[str, Any] | None:
    with conn() as database:
        row = database.execute("SELECT * FROM jobs WHERE id = ?", (job_id,)).fetchone()
    if not row:
        return None
    item = dict(row)
    item["input"] = json.loads(item["input_json"])
    item["result"] = json.loads(item["result_json"]) if item["result_json"] else None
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
        item["parcel"] = (item["result"] or {}).get("parcel") or {}
        jobs.append(item)
    return jobs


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
    job_id = uuid.uuid4().hex
    stamp = now()
    with conn() as database:
        database.execute(
            "INSERT INTO jobs (id, status, step, input_json, owner, created_at, updated_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
            (job_id, "queued", "Sırada", json.dumps(payload, ensure_ascii=False), owner, stamp, stamp),
        )
    threading.Thread(target=run_job, args=(job_id, payload), daemon=True).start()
    return job_id


def asset_urls(job_id: str, result: dict[str, Any] | None) -> list[dict[str, str]]:
    if not result:
        return []
    labels = result.get("assets") or {}
    return [
        {"name": name, "label": label, "url": f"/jobs/{job_id}/files/{quote(name)}"}
        for name, label in labels.items()
    ]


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


def _update_video_variant(job_id: str, aspect: str, update: dict[str, Any]) -> None:
    job = get_job(job_id)
    if not job:
        return
    result = job.get("result") or {}
    variants = video_variants(result)
    variants[aspect] = {**(variants.get(aspect) or {}), **update, "aspect": aspect}
    result["video_variants"] = variants
    set_job(job_id, result=result)


def _video_worker(job_id: str, aspect: str, voice_profile: str | None = None, voice_profile_name: str | None = None) -> None:
    try:
        job = get_job(job_id)
        if not job or job.get("status") != "done":
            raise RuntimeError("İş tamamlanmadan video üretilemez.")
        data = job.get("result") or {}
        meta = mpt_video.generate(
            job_id,
            data,
            DATA_DIR,
            aspect,
            lambda state: _update_video_variant(job_id, aspect, state),
            voice_profile=voice_profile,
            voice_profile_name=voice_profile_name,
        )
        job = get_job(job_id)
        result = job.get("result") or {}
        variants = video_variants(result)
        variants[aspect] = {**(variants.get(aspect) or {}), **meta, "status": "done", "progress": 100, "error": None, "aspect": aspect}
        result["video_variants"] = variants
        result.setdefault("assets", {})[meta["file"]] = (
            "MoneyPrinterTurbo 16:9 video" if aspect == "16:9" else "MoneyPrinterTurbo 9:16 Shorts"
        )
        if aspect == "16:9":
            result["video"] = {key: meta.get(key) for key in ("provider", "task_id", "file", "aspect", "width", "height", "duration", "narration")}
        set_job(job_id, result=result)
        _rebuild_bundle(job_id)
    except Exception as exc:
        logger.error("video job %s %s failed: %s", job_id, aspect, traceback.format_exc())
        _update_video_variant(job_id, aspect, {"status": "failed", "error": str(exc), "progress": 0})
    finally:
        with _video_lock:
            _video_running.discard((job_id, aspect))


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
    reset_interrupted_videos()


@app.exception_handler(AuthRequired)
def auth_required_handler(request: Request, _: AuthRequired):
    if request.url.path.startswith("/api/"):
        return JSONResponse(
            {"detail": "Yetkisiz"},
            status_code=401,
            headers={"WWW-Authenticate": 'Basic realm="Parsel AI"'},
        )
    return RedirectResponse(f"/login?next={quote(request.url.path)}", status_code=303)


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
            {"next": _safe_next(next), "error": "Kullanıcı adı veya şifre hatalı.", "services": INTEGRATIONS},
            status_code=401,
        )
    token = _create_session(user["username"])
    response = RedirectResponse(_safe_next(next), status_code=303)
    _set_session_cookie(response, token)
    return response


@app.post("/logout")
def logout(request: Request):
    token = request.cookies.get(SESSION_COOKIE)
    if token:
        with conn() as database:
            database.execute("DELETE FROM sessions WHERE token = ?", (token,))
    response = RedirectResponse("/login", status_code=303)
    response.delete_cookie(SESSION_COOKIE, path="/")
    return response


@app.get("/profile", response_class=HTMLResponse)
def profile_page(
    request: Request,
    user: dict[str, Any] = Depends(require_auth),
    saved: str | None = None,
    error: str | None = None,
):
    profiles = voice_profiles.list_profiles()
    current = next((item for item in profiles if item["id"] == user.get("voice_profile")), None)
    return templates.TemplateResponse(
        request,
        "profile.html",
        {
            "current_user": user,
            "profiles": profiles,
            "current_profile": current,
            "saved": saved,
            "error": error,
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
    profiles = voice_profiles.list_profiles()
    selected = next((item for item in profiles if item["id"] == profile_id), None)
    if not selected:
        return RedirectResponse("/profile?error=Profil%20bulunamad%C4%B1", status_code=303)
    set_user_voice_profile(user["username"], selected["id"], selected["name"])
    return RedirectResponse("/profile?saved=1", status_code=303)


@app.post("/profile/create")
async def profile_create(
    user: dict[str, Any] = Depends(require_auth),
    name: str = Form(""),
    file: UploadFile = File(...),
):
    raw = await file.read()
    if not raw:
        return RedirectResponse("/profile?error=Bo%C5%9F%20dosya", status_code=303)
    created = voice_profiles.create_profile(name.strip() or (user.get("display_name") or user["username"]), file.filename or "reference.wav", raw)
    if not created:
        return RedirectResponse("/profile?error=Ses%20profili%20olu%C5%9Fturulamad%C4%B1", status_code=303)
    set_user_voice_profile(user["username"], created["id"], created["name"])
    return RedirectResponse("/profile?saved=1", status_code=303)


@app.get("/users", response_class=HTMLResponse)
def users_page(
    request: Request,
    user: dict[str, Any] = Depends(require_admin),
):
    return templates.TemplateResponse(
        request,
        "users.html",
        {
            "current_user": user,
            "users": list_users(),
            "profiles": voice_profiles.list_profiles(),
        },
    )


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
    selected = next((item for item in voice_profiles.list_profiles() if item["id"] == profile_id), None)
    if not selected:
        return RedirectResponse("/users?error=Profil%20bulunamad%C4%B1", status_code=303)
    set_user_voice_profile(username, selected["id"], selected["name"])
    return RedirectResponse("/users", status_code=303)


@app.get("/health")
def health() -> dict[str, Any]:
    return {
        "status": "ok",
        "service": "parsel-ai",
        "time": now(),
        "google_key": bool(GOOGLE_MAPS_API_KEY),
    }


@app.get("/", response_class=HTMLResponse)
def landing(request: Request):
    return templates.TemplateResponse(
        request,
        "landing.html",
        {"current_user": _session_user(request), "services": INTEGRATIONS, "pending_districts": PENDING_DISTRICTS},
    )


@app.get("/app", response_class=HTMLResponse)
def app_page(request: Request, user: dict[str, Any] = Depends(require_auth)):
    return templates.TemplateResponse(
        request,
        "index.html",
        {"current_user": user, "services": INTEGRATIONS, "google_key": GOOGLE_MAPS_API_KEY},
    )


@app.get("/queries", response_class=HTMLResponse)
def queries_page(request: Request, user: dict[str, Any] = Depends(require_auth)):
    return templates.TemplateResponse(
        request,
        "queries.html",
        {"current_user": user, "jobs": list_jobs_for(user)},
    )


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
    if aspect not in {"16:9", "9:16"}:
        raise HTTPException(status_code=422, detail="Geçersiz video oranı.")
    job = get_job(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="İş bulunamadı.")
    if not can_access(user, job):
        raise HTTPException(status_code=403, detail="Bu işe erişim yetkiniz yok.")
    if job.get("status") != "done":
        raise HTTPException(status_code=409, detail="Video için işin tamamlanması gerekir.")
    variants = video_variants(job.get("result"))
    existing = variants.get(aspect) or {}
    if existing.get("status") in {"queued", "processing", "done"}:
        return {"status": existing.get("status"), "aspect": aspect, "video": existing}
    key = (job_id, aspect)
    with _video_lock:
        if key in _video_running:
            return {"status": "processing", "aspect": aspect, "video": existing}
        _video_running.add(key)
    result = job.get("result") or {}
    variants = video_variants(result)
    variants[aspect] = {
        "status": "queued",
        "progress": 0,
        "aspect": aspect,
        "provider": "MoneyPrinterTurbo",
        "error": None,
        "voice_profile": user.get("voice_profile"),
        "voice_profile_name": user.get("voice_profile_name"),
    }
    result["video_variants"] = variants
    set_job(job_id, result=result)
    threading.Thread(
        target=_video_worker,
        args=(job_id, aspect, user.get("voice_profile"), user.get("voice_profile_name")),
        daemon=True,
    ).start()
    return {"status": "queued", "aspect": aspect}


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
        "error": job["error"],
        "result": result,
        "assets": asset_urls(job_id, job["result"]),
        "created_at": job["created_at"],
        "updated_at": job["updated_at"],
    }


@app.get("/jobs/{job_id}", response_class=HTMLResponse)
def job_page(request: Request, job_id: str, user: dict[str, Any] = Depends(require_auth)):
    job = get_job(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="İş bulunamadı.")
    if not can_access(user, job):
        raise HTTPException(status_code=403, detail="Bu işe erişim yetkiniz yok.")
    result = job["result"]
    variants = video_variants(result)
    report_html = ""
    if result:
        report_path = DATA_DIR / "jobs" / job_id / "report.md"
        if report_path.exists():
            report_html = markdown.markdown(
                report_path.read_text(encoding="utf-8"), extensions=["tables", "fenced_code"]
            )
    return templates.TemplateResponse(
        request,
        "job.html",
        {
            "job": job,
            "result": result,
            "assets": asset_urls(job_id, result),
            "video_variants": variants,
            "report_html": report_html,
            "current_user": user,
            "google_key": GOOGLE_MAPS_API_KEY,
        },
    )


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
