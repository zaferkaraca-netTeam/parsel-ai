import json
import os
from typing import Any

import httpx

from . import costs


def _env(name: str, default: str) -> str:
    return os.getenv(name, default).strip()


def _zoning_notes(data: dict[str, Any]) -> str:
    zoning = data.get("zoning") or data.get("keos") or {}
    status = zoning.get("status")
    source = zoning.get("source") or "Belediye imar kaydı"
    disclaimer = zoning.get("disclaimer") or "Belediye imar kaydı bilgi amaçlıdır; resmî işlemlerde kullanılamaz."
    if status == "found":
        plans = zoning.get("plan") or []
        parts = []
        for plan in plans:
            label = plan.get("label") or plan.get("code") or "Plan fonksiyonu"
            floor = plan.get("max_floors")
            text = str(label)
            if floor:
                text += f" (kayıtta maks. {floor:g} kat)"
            parts.append(text)
        taks = zoning.get("taks")
        kaks = zoning.get("kaks")
        ratios = []
        if taks is not None:
            ratios.append(f"TAKS {taks:g}")
        if kaks is not None:
            ratios.append(f"KAKS {kaks:g}")
        details = "; ".join(parts) if parts else "plan fonksiyonu okunamadı"
        if ratios:
            details += "; " + ", ".join(ratios)
        return (
            f"{source} kaydına göre: {details}. "
            "Bu veri yalnızca bilgi amaçlıdır; resmî imar durumu, plan notları ve yapılaşma koşulları için "
            "belediyeden onaylı imar çekmesi alınmalıdır. "
            + disclaimer
        )
    if status == "not_applicable":
        return zoning.get("reason") or "Bu ilçe için imar entegrasyonu tanımlı değil; ilgili belediyenin resmî sorgusu gerekir."
    if status == "unavailable":
        return f"{source} sorgusu şu anda alınamadı. İmar durumu için ilgili belediyenin resmî sorgusu gerekir. " + disclaimer
    return "İmar durumu bu çalışmada resmî belediye servisinden doğrulanmadı. İlgili belediyenin imar durumu sorgusu ve plan notları kontrol edilmelidir."

def _fallback(data: dict[str, Any]) -> dict[str, Any]:
    parcel = data["parcel"]
    info = data["geometry"]
    place = " / ".join(str(part) for part in [parcel.get("il"), parcel.get("ilce"), parcel.get("mahalle")] if part)
    building = data.get("building_name")
    assets = data.get("assets") or {}
    scenes = [
        {
            "title": "Açılış",
            "description": f"{place} bölgesinde {building + ' / ' if building else ''}{parcel.get('ada')}/{parcel.get('parsel')} ada-parselin geniş uydu görünümü.",
            "asset": "satellite_wide.png",
        },
        {
            "title": "Parsel sınırı",
            "description": "Parsel poligonunun uydu görüntüsü üzerinde vurgulandığı yakın plan.",
            "asset": "satellite_overlay.png",
        },
        {
            "title": "Kadastral çizim",
            "description": f"{info['area_m2']:.0f} m² alan ve {info['perimeter_m']:.0f} m çevre bilgisiyle temiz geometrik pafta.",
            "asset": "parcel_plan.png",
        },
        {
            "title": "Sokak perspektifi",
            "description": "Parsel merkezinden temin edilebilen sokak görünümü; yoksa uydu görüntüsü kullanılır.",
            "asset": "streetview.png" if assets.get("streetview.png") else "satellite_close.png",
        },
        {
            "title": "Kapanış",
            "description": "Video için başlık, alan ve konum bilgisini taşıyan 16:9 kapak karesi.",
            "asset": "video_still.png",
        },
    ]
    plan_asset = "imar_plan.png" if assets.get("imar_plan.png") else ("keos_plan.png" if assets.get("keos_plan.png") else None)
    if plan_asset:
        source = (data.get("zoning") or data.get("keos") or {}).get("source") or "Belediye imar kaydı"
        scenes.insert(
            -1,
            {
                "title": "İmar özeti",
                "description": f"{source} kaydındaki plan fonksiyonu ve kayıttaki yapılaşma değerlerini gösteren bilgi kartı; resmî imar durumu değildir.",
                "asset": plan_asset,
            },
        )
    return {
        "summary": f"{place} konumundaki {building + ' olarak bilinen ' if building else ''}{parcel.get('ada')}/{parcel.get('parsel')} ada-parselin TKGM geometrisi ve Google uydu görüntüleri hazırlandı. Parsel {info['area_m2']:.0f} m², çevresi {info['perimeter_m']:.0f} m. Görsel paket video kurgusu için hazır; imar, risk ve değerleme başlıkları resmi kaynaklardan doğrulanmalıdır.",
        "video_scenes": scenes,
        "zoning_notes": _zoning_notes(data),
        "risk_notes": "Deprem, heyelan, sel ve diğer riskler için AFAD ve yetkili kurum haritaları ayrıca sorgulanmalıdır.",
        "valuation_notes": "Emsal ve değerleme analizi lisanslı veri ya da uzman görüşü gerektirir; bu çıktı fiyat tavsiyesi değildir.",
    }


def _prompt(data: dict[str, Any]) -> str:
    parcel = data["parcel"]
    info = data["geometry"]
    location = data.get("location") or {}
    places = data.get("nearby_places") or []
    zoning = data.get("zoning") or data.get("keos") or {}
    assets = data.get("assets") or {}
    compact = {
        "parcel": {
            "il": parcel.get("il"),
            "ilce": parcel.get("ilce"),
            "mahalle": parcel.get("mahalle"),
            "ada": parcel.get("ada"),
            "parsel": parcel.get("parsel"),
            "alan_m2": info.get("area_m2"),
            "cevre_m": info.get("perimeter_m"),
            "bina_adi": data.get("building_name"),
            "nitelik": parcel.get("nitelik"),
            "pafta": parcel.get("pafta"),
            "mevkii": parcel.get("mevkii"),
        },
        "adres": location.get("formatted_address"),
        "yukseklik_m": location.get("elevation"),
        "yakin_yerler": [item.get("name") for item in places[:10]],
        "imar": {
            "kaynak": zoning.get("source"),
            "status": zoning.get("status"),
            "plan": [
                {
                    "kod": item.get("code"),
                    "etiket": item.get("label"),
                    "alan_m2": item.get("area_m2"),
                    "maks_kat": item.get("max_floors"),
                }
                for item in (zoning.get("plan") or [])
            ][:6],
            "taks": zoning.get("taks"),
            "kaks": zoning.get("kaks"),
            "uyari": zoning.get("disclaimer"),
        },
        "gorseller": list(assets.keys()),
    }
    return (
        "Sen bir gayrimenkul görsel üretim ajanısın. Sana verilen parsel verisinden Türkçe, kısa ve "
        "kaynağa bağlı bir video üretim brifingi hazırla. Verilmeyen bilgiyi uydurma; emin olmadığın "
        "konuyu 'doğrulanmalı' diye işaretle. Yalnızca JSON döndür. Şema: "
        '{"summary":"2-3 cümle", "video_scenes":[{"title":"...", "description":"...", "asset":"..."}], '
        '"zoning_notes":"...", "risk_notes":"...", "valuation_notes":"..."}. '
        "Kurallar: summary yalnızca verilen veriyi özetlesin, yatırım tavsiyesi vermesin. "
        "zoning_notes, veride imar.status=found varsa yalnızca imar.plan içindeki kod/etiket/alan/maks_kat ve imar.taks/imar.kaks bilgisini özetlesin; "
        "maks_kat değerini 'kayıtta görünen değer' olarak aktarsın, 'izin verilmiştir' veya resmî hak tanımı yapmasın; "
        "resmî imar durumu olmadığını ve belediyeden onaylı imar çekmesi gerektiğini yazsın; imar kaydı dışında yorum uydurmasın. "
        "imar yoksa veya found değilse resmî belediye sorgusu gerektiğini yazsın. "
        "risk_notes yalnızca risk katmanlarının ayrıca resmi kaynaklardan sorgulanması gerektiğini yazsın; "
        "risk derecesi, güvenli/riskli yorumu veya teknik teşhis üretmesin. "
        "valuation_notes fiyat veya değer tahmini vermesin; lisanslı veri/uzman görüşü gerektiğini yazsın. "
        "video_scenes 5-6 sahne olsun; asset alanında şu dosyalardan birini kullan: "
        + ", ".join(assets.keys())
        + ". Veri: "
        + json.dumps(compact, ensure_ascii=False)
    )


def generate(data: dict[str, Any]) -> dict[str, Any]:
    fallback = _fallback(data)
    url = _env("PARSEL_LLM_URL", "http://172.17.0.1:11434/api/chat")
    model = _env("PARSEL_LLM_MODEL", "qwen3.8:27b-q4_K_M")
    try:
        response = httpx.post(
            url,
            json={
                "model": model,
                "stream": False,
                "format": "json",
                "options": {"temperature": 0.2, "num_predict": 1200},
                "messages": [
                    {"role": "system", "content": "Yalnızca geçerli JSON üret. Açıklama veya markdown kullanma. Verilmeyen bilgiyi uydurma."},
                    {"role": "user", "content": _prompt(data)},
                ],
            },
            timeout=210,
        )
        response.raise_for_status()
        payload = response.json()
        content = (payload.get("message") or {}).get("content") or "{}"
        parsed = json.loads(content)
        result = {
            "summary": str(parsed.get("summary") or fallback["summary"]),
            "video_scenes": parsed.get("video_scenes") or fallback["video_scenes"],
            "zoning_notes": str(parsed.get("zoning_notes") or fallback["zoning_notes"]),
            "risk_notes": str(parsed.get("risk_notes") or fallback["risk_notes"]),
            "valuation_notes": str(parsed.get("valuation_notes") or fallback["valuation_notes"]),
            "model": model,
            "generated_by": "llm",
            "usage": costs.local_usage(
                payload.get("prompt_eval_count") or 0,
                payload.get("eval_count") or 0,
                model,
            ),
        }
        zoning = data.get("zoning") or data.get("keos") or {}
        if zoning.get("status") == "found" and zoning.get("disclaimer") and zoning["disclaimer"] not in result["zoning_notes"]:
            result["zoning_notes"] = result["zoning_notes"].rstrip() + " " + zoning["disclaimer"]
        assets = set((data.get("assets") or {}).keys())
        clean_scenes = []
        for scene in result["video_scenes"][:6]:
            if not isinstance(scene, dict):
                continue
            asset = str(scene.get("asset") or "")
            if asset not in assets:
                asset = "satellite_overlay.png" if "satellite_overlay.png" in assets else next(iter(assets), "")
            clean_scenes.append(
                {
                    "title": str(scene.get("title") or "Sahne"),
                    "description": str(scene.get("description") or ""),
                    "asset": asset,
                }
            )
        if clean_scenes:
            result["video_scenes"] = clean_scenes
        return result
    except Exception:
        fallback["model"] = model
        fallback["generated_by"] = "fallback"
        return fallback
