"""Mevcut iş kayıtlarındaki il/ilçe/mahalle adlarını Türkçe biçime çevirir."""
import json
import os
from datetime import datetime, timezone
import sqlite3
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from app.services import render  # noqa: E402
from app.tr_text import tr_title  # noqa: E402

DB_PATH = Path(os.getenv("PARSEL_DB", "/var/lib/parsel-ai/parsel.db"))
DATA_DIR = Path(os.getenv("PARSEL_DATA_DIR", "/var/lib/parsel-ai"))
TITLE_KEYS = {"il", "ilce", "mahalle", "idari_mahalle", "tapu_mahalle", "ilce_ad", "mahalle_ad", "place"}


def walk(value):
    if isinstance(value, dict):
        return {key: (tr_title(item) if key in TITLE_KEYS and isinstance(item, str) else walk(item)) for key, item in value.items()}
    if isinstance(value, list):
        return [walk(item) for item in value]
    return value


def rebuild_bundle(job_dir: Path) -> None:
    if not job_dir.is_dir():
        return
    with zipfile.ZipFile(job_dir / "bundle.zip", "w", zipfile.ZIP_DEFLATED) as archive:
        for path in sorted(job_dir.rglob("*")):
            if path.is_file() and path.name != "bundle.zip":
                archive.write(path, path.relative_to(job_dir))


def main() -> None:
    if not DB_PATH.is_file():
        raise SystemExit(f"DB bulunamadı: {DB_PATH}")
    with sqlite3.connect(DB_PATH) as database:
        database.row_factory = sqlite3.Row
        rows = database.execute("SELECT id, input_json, result_json FROM jobs").fetchall()
        changed = 0
        for row in rows:
            try:
                input_data = json.loads(row["input_json"]) if row["input_json"] else {}
                result = json.loads(row["result_json"]) if row["result_json"] else None
            except (TypeError, ValueError):
                continue
            if not result:
                continue
            new_result = walk(result)
            if new_result != result:
                database.execute(
                    "UPDATE jobs SET result_json = ?, updated_at = ? WHERE id = ?",
                    (json.dumps(new_result, ensure_ascii=False, default=str), datetime.now(timezone.utc).isoformat(), row["id"]),
                )
                job_dir = DATA_DIR / "jobs" / row["id"]
                if job_dir.is_dir():
                    (job_dir / "data.json").write_text(json.dumps(new_result, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
                    storyboard = new_result.get("storyboard")
                    if storyboard:
                        (job_dir / "storyboard.json").write_text(json.dumps(storyboard, ensure_ascii=False, indent=2), encoding="utf-8")
                    render.write_report(job_dir / "report.md", new_result)
                    rebuild_bundle(job_dir)
                changed += 1
        database.commit()
    print(f"Güncellenen iş: {changed}")


if __name__ == "__main__":
    main()
