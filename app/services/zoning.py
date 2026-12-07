from typing import Any

from . import altindag, bursa_eimar, cankaya, esenyurt, gisoft, keos, mamak, manavgat, netcad, umraniye

DISCLAIMER = "Belediye imar kaydı bilgi amaçlıdır; resmî işlemlerde kullanılamaz."

NETCAD_ISTANBUL: dict[str, tuple[str, str]] = {
    "avcilar": ("https://keos.avcilar.bel.tr/imardurumu/", "Avcılar Belediyesi E-İmar"),
    "bahcelievler": ("https://keos.bahcelievler.bel.tr/imardurumu/", "Bahçelievler Belediyesi E-İmar"),
    "bakirkoy": ("https://keos.bakirkoy.bel.tr/imardurumu/", "Bakırköy Belediyesi E-İmar"),
    "bayrampasa": ("https://keos.bayrampasa.bel.tr/imardurumu/", "Bayrampaşa Belediyesi E-İmar"),
    "besiktas": ("https://keos.besiktas.bel.tr/imardurumu/", "Beşiktaş Belediyesi E-İmar"),
    "beyoglu": ("https://cbs.beyoglu.bel.tr/imardurumu/", "Beyoğlu Belediyesi E-İmar"),
    "buyukcekmece": ("https://keos.bcekmece.bel.tr/imardurumu/", "Büyükçekmece Belediyesi E-İmar"),
    "catalca": ("https://keos.catalca.bel.tr:10443/imardurumu/", "Çatalca Belediyesi E-İmar"),
    "cekmekoy": ("https://webgis.cekmekoy.bel.tr/imardurumu/", "Çekmeköy Belediyesi E-İmar"),
    "eyupsultan": ("https://keos.eyupsultan.bel.tr/imardurumu/", "Eyüpsultan Belediyesi E-İmar"),
    "gungoren": ("https://keos.gungoren.bel.tr:3443/imardurumu/", "Güngören Belediyesi E-İmar"),
    "kadikoy": ("https://webgis.kadikoy.bel.tr/imardurumu/", "Kadıköy Belediyesi E-İmar"),
    "kucukcekmece": ("https://keos.kucukcekmece.bel.tr/imardurumu/", "Küçükçekmece Belediyesi E-İmar"),
    "maltepe": ("https://webgis.maltepe.bel.tr/imardurumu/", "Maltepe Belediyesi E-İmar"),
    "pendik": ("https://keos.pendik.bel.tr/imardurumu/", "Pendik Belediyesi E-İmar"),
    "sultangazi": ("https://webgis.sultangazi.bel.tr/imardurumu/", "Sultangazi Belediyesi E-İmar"),
    "sile": ("https://kentrehberi.sile.bel.tr/imardurumu/", "Şile Belediyesi E-İmar"),
    "sisli": ("https://kentrehberi.sisli.bel.tr/imardurum/", "Şişli Belediyesi E-İmar"),
    "atasehir": ("https://webgis.atasehir.bel.tr/imardurumu/", "Ataşehir Belediyesi E-İmar"),
    "bagcilar": ("https://bbgis.bagcilar.bel.tr/imardurumu/", "Bağcılar Belediyesi E-İmar"),
    "gaziosmanpasa": ("https://keos.gaziosmanpasa.bel.tr/imardurumu/", "Gaziosmanpaşa Belediyesi E-İmar"),
    "sancaktepe": ("https://webgis.sancaktepe.bel.tr/imardurumu/", "Sancaktepe Belediyesi E-İmar"),
    "zeytinburnu": ("https://sehirrehberi.zeytinburnu.bel.tr/imardurumu/", "Zeytinburnu Belediyesi E-İmar"),
    "basaksehir": ("https://webgis.basaksehir.bel.tr/imardurumu/", "Başakşehir Belediyesi E-İmar"),
    "kartal": ("https://belnet.kartal.bel.tr/imardurumu/", "Kartal Belediyesi E-İmar"),
}

NETCAD_ANTALYA: dict[str, tuple[str, str]] = {
    "alanya": ("https://keos.alanya.bel.tr/imardurumu/", "Alanya Belediyesi E-İmar"),
    "aksu": ("https://keos.aksu.bel.tr/imardurumu/", "Aksu Belediyesi E-İmar"),
    "dosemealti": ("https://keos.dosemealti.bel.tr/imardurumu/", "Döşemealtı Belediyesi E-İmar"),
    "finike": ("https://keos.finike.bel.tr/imardurumu/", "Finike Belediyesi E-İmar"),
    "kas": ("http://keos.kas.bel.tr/imardurumu/", "Kaş Belediyesi E-İmar"),
    "kepez": ("https://keos.kepez.bel.tr/imardurumu/", "Kepez Belediyesi E-İmar"),
    "konyaalti": ("https://harita.konyaalti.bel.tr/imardurumu/", "Konyaaltı Belediyesi E-İmar"),
    "muratpasa": ("https://keos.muratpasa-bld.gov.tr/imardurumu/", "Muratpaşa Belediyesi E-İmar"),
}

NETCAD_BURSA: dict[str, tuple[str, str]] = {
    "gursu": ("https://keos.gursu.bel.tr:446/imardurumu/", "Gürsu Belediyesi E-İmar"),
    "karacabey": ("https://keos.karacabey.bel.tr/imardurumu/", "Karacabey Belediyesi E-İmar"),
    "kestel": ("https://keos.kestel.bel.tr:444/imardurumu/", "Kestel Belediyesi E-İmar"),
    "mudanya": ("https://imar.mudanya.bel.tr:444/imardurumu/", "Mudanya Belediyesi E-İmar"),
    "mustafakemalpasa": ("http://keos.mustafakemalpasa.bel.tr/imardurumu/", "Mustafakemalpaşa Belediyesi E-İmar"),
    "nilufer": ("https://webgis.nilufer.bel.tr/imardurumu/", "Nilüfer Belediyesi E-İmar"),
    "orhangazi": ("https://keos.orhangazi.bel.tr/imardurumu/", "Orhangazi Belediyesi E-İmar"),
    "osmangazi": ("https://harita.osmangazi.bel.tr/imardurumu/", "Osmangazi Belediyesi E-İmar"),
    "yildirim": ("https://keos.yildirim.bel.tr/imardurumu/", "Yıldırım Belediyesi E-İmar"),
}

EDIRNE_MERKEZ = ("https://webgis.edirne.bel.tr/imardurumu/", "Edirne Belediyesi E-İmar")

FALLBACKS: dict[str, dict[str, str]] = {
    "ayas": {
        "url": "https://ayas.bel.tr/imarplanlari",
        "source": "Ayaş Belediyesi imar planları",
        "reason": "Ayaş için anonim online e-imar sorgusu bulunmuyor; resmî imar çekmesi için belediyeye başvurulmalı.",
    },
    "bala": {
        "url": "https://www.bala.bel.tr/",
        "source": "Bala Belediyesi",
        "reason": "Bala için anonim online imar sorgusu bulunmuyor; resmî imar çekmesi için belediyeye başvurulmalı.",
    },
    "beypazari": {
        "url": "https://bulutkbs.gov.tr/Rehber/#/app?69658034",
        "source": "Beypazarı BulutKBS Kent Rehberi",
        "reason": "Beypazarı BulutKBS kent rehberi doğrudan e-imar durum sorgusu sunmuyor; resmî imar çekmesi gerekir.",
    },
    "camlidere": {
        "url": "https://www.camlidere.bel.tr/",
        "source": "Çamlıdere Belediyesi",
        "reason": "Çamlıdere için anonim online imar sorgusu bulunmuyor; resmî imar çekmesi için belediyeye başvurulmalı.",
    },
    "cubuk": {
        "url": "https://www.cubuk.bel.tr/birimler/imar-ve-sehircilik-mudurlugu/",
        "source": "Çubuk Belediyesi İmar ve Şehircilik Müdürlüğü",
        "reason": "Çubuk için yalnızca birim sayfası var; anonim e-imar sorgusu bulunmuyor.",
    },
    "elmadag": {
        "url": "https://bulutkbs.gov.tr/Rehber/#/app?65859045",
        "source": "Elmadağ BulutKBS Kent Rehberi",
        "reason": "Elmadağ BulutKBS kent rehberi doğrudan e-imar durum sorgusu sunmuyor; resmî imar çekmesi gerekir.",
    },
    "evren": {
        "url": "https://evren.bel.tr/sayfalar.asp?line=sayfalar/imarislemleri.htm",
        "source": "Evren Belediyesi imar işlemleri",
        "reason": "Evren için yalnızca imar işlemleri sayfası var; anonim e-imar sorgusu bulunmuyor.",
    },
    "golbasi": {
        "url": "https://cbs.golbasi.bel.tr:8443/imardurumu/",
        "source": "Gölbaşı Belediyesi Netcad CBS",
        "reason": "Gölbaşı CBS imar sorgusu şu an bakım modunda; bakım sonrası tekrar denenecek.",
        "status": "unavailable",
    },
    "gudul": {
        "url": "https://www.gudul.bel.tr/HOME/INDEX/HIZMETLERIMIZ/IMAR-ISLEMLERI",
        "source": "Güdül Belediyesi imar işlemleri",
        "reason": "Güdül için yalnızca imar işlemleri sayfası var; anonim e-imar sorgusu bulunmuyor.",
    },
    "haymana": {
        "url": "https://www.haymana.bel.tr/imarplanlari",
        "source": "Haymana Belediyesi imar planları",
        "reason": "Haymana için yalnızca imar planı duyuruları var; anonim e-imar sorgusu bulunmuyor.",
    },
    "kahramankazan": {
        "url": "https://e-imar.kahramankazan.bel.tr:4443/YapiBelgeleriWeb/Kullanici",
        "source": "Kahramankazan D-İMAR",
        "reason": "Kahramankazan KEOS'a bu sunucudan erişilemiyor; D-İMAR giriş/e-Devlet istiyor.",
        "status": "unavailable",
    },
    "kalecik": {
        "url": "https://www.kalecik.bel.tr/imarplanlari",
        "source": "Kalecik Belediyesi imar planları",
        "reason": "Kalecik için yalnızca imar planı duyuruları var; anonim e-imar sorgusu bulunmuyor.",
    },
    "kizilcahamam": {
        "url": "https://kizilcahamam.bel.tr/BirimDetayi/IMAR-VE-FEN-ISLERI-MUDURLUGU/40",
        "source": "Kızılcahamam Belediyesi İmar ve Fen İşleri Müdürlüğü",
        "reason": "Kızılcahamam için yalnızca birim sayfası var; anonim e-imar sorgusu bulunmuyor.",
    },
    "nallihan": {
        "url": "https://universe.nallihan.bel.tr/",
        "source": "Nallıhan Universe E-İmar",
        "reason": "Nallıhan'ın gerçek e-imar sistemi Universe/e-Devlet girişi istiyor; belediye sitesindeki form yalnızca test verisi döndürüyor.",
        "status": "unavailable",
    },
    "pursaklar": {
        "url": "https://imar.pursaklar.bel.tr/YapiBelgeleriWeb/Kullanici",
        "source": "Pursaklar D-İMAR",
        "reason": "Pursaklar D-İMAR giriş/e-Devlet istiyor; anonim sorgu mümkün değil.",
    },
    "sincan": {
        "url": "https://www.turkiye.gov.tr/sincan-belediyesi-eimar-8569",
        "source": "Sincan Belediyesi e-Devlet E-İmar",
        "reason": "Sincan e-imar sorgusu e-Devlet girişi istiyor; anonim sorgu mümkün değil.",
    },
    "sereflikochisar": {
        "url": "https://www.sereflikochisar.bel.tr/hizmet/imar-isleri.html",
        "source": "Şereflikoçhisar Belediyesi imar işleri",
        "reason": "Şereflikoçhisar için yalnızca imar işleri sayfası var; anonim e-imar sorgusu bulunmuyor.",
    },
    "yenimahalle": {
        "url": "https://e-imar.yenimahalle.bel.tr/",
        "source": "Yenimahalle E-İmar",
        "reason": "Yenimahalle E-İmar giriş/e-Devlet istiyor; anonim sorgu mümkün değil.",
    },
    "adalar": {
        "url": "https://ebld.adalar.bel.tr/",
        "source": "Adalar E-Belediye",
        "reason": "Adalar için doğrudan anonim e-imar sorgusu doğrulanmadı; e-belediye/İmar Müdürlüğü üzerinden resmî başvuru gerekir.",
    },
    "arnavutkoy": {
        "url": "https://e-imar.arnavutkoy.bel.tr/",
        "source": "Arnavutköy Belediyesi E-İmar",
        "reason": "Arnavutköy özel e-imar/online işlemler ekranı kullanıyor; API entegrasyonu henüz eklenmedi.",
        "status": "unavailable",
    },
    "esenler": {
        "url": "https://eimar.esenler.bel.tr/YapiBelgeleriWeb/Kullanici/",
        "source": "Esenler Belediyesi D-İMAR",
        "reason": "Esenler D-İMAR giriş/e-Devlet istiyor; anonim sorgu mümkün değil.",
    },
    "fatih": {
        "url": "https://imar.fatih.bel.tr/YapiBelgeleriWeb/Kullanici/",
        "source": "Fatih Belediyesi D-İMAR",
        "reason": "Fatih D-İMAR giriş/e-Devlet istiyor; anonim sorgu mümkün değil.",
    },
    "silivri": {
        "url": "https://ebys.silivri.bel.tr/ebelediye?e_imar=",
        "source": "Silivri Belediyesi CityPlus E-Belediye",
        "reason": "Silivri CityPlus e-belediye kullanıyor; e-imar API'si henüz keşfedilmedi.",
        "status": "unavailable",
    },
    "tuzla": {
        "url": "https://imar.tuzla.bel.tr/YapiBelgeleriWeb/Kullanici/",
        "source": "Tuzla Belediyesi D-İMAR",
        "reason": "Tuzla D-İMAR giriş/e-Devlet istiyor; anonim sorgu mümkün değil.",
    },
    "uskudar": {
        "url": "https://cbs.uskudar.bel.tr/eharita/",
        "source": "Üsküdar Belediyesi Kent Rehberi",
        "reason": "Üsküdar kent rehberinde ada/parsel ve plan katmanları var; TAKS/KAKS içeren anonim e-imar çıktısı henüz doğrulanmadı.",
        "status": "unavailable",
    },
}


def _key(value: Any) -> str:
    text = str(value or "").strip().replace("İ", "i").casefold()
    for source, target in {"i̇": "i", "ı": "i", "ü": "u", "ş": "s", "ğ": "g", "ö": "o", "ç": "c", "â": "a", "î": "i"}.items():
        text = text.replace(source, target)
    return text


def lookup(parcel: dict[str, Any]) -> dict[str, Any]:
    ilce = str(parcel.get("ilce") or "").strip()
    if not str(parcel.get("ada") or "").strip() and str(parcel.get("parsel") or "").strip():
        parcel = {**parcel, "ada": "0"}
    key = _key(ilce)
    if key == "etimesgut":
        return keos.lookup(parcel)
    if key == "umraniye":
        return umraniye.lookup(parcel)
    if key == "cankaya":
        return cankaya.lookup(parcel)
    if key == "mamak":
        return mamak.lookup(parcel)
    if key == "altindag":
        return altindag.lookup(parcel)
    if key == "kecioren":
        return netcad.lookup(
            parcel,
            "https://keos.kecioren.bel.tr/imardurumu/",
            "Keçiören Belediyesi E-İmar",
        )
    if key == "polatli":
        return netcad.lookup(
            parcel,
            "https://keos.polatli.bel.tr/imardurumu/",
            "Polatlı Belediyesi E-İmar",
        )
    if key == "akyurt":
        return netcad.lookup(
            parcel,
            "http://keos.akyurt.bel.tr/imardurumu/",
            "Akyurt Belediyesi E-İmar",
        )
    if key in NETCAD_ISTANBUL:
        base, source = NETCAD_ISTANBUL[key]
        return netcad.lookup(parcel, base, source)
    if key in NETCAD_ANTALYA:
        base, source = NETCAD_ANTALYA[key]
        return netcad.lookup(parcel, base, source)
    if key == "manavgat":
        return manavgat.lookup(parcel)
    if key in NETCAD_BURSA:
        base, source = NETCAD_BURSA[key]
        return netcad.lookup(parcel, base, source)
    if key == "inegol":
        return bursa_eimar.lookup(parcel)
    if key == "edirne" or (key == "merkez" and _key(parcel.get("il")) == "edirne"):
        base, source = EDIRNE_MERKEZ
        return netcad.lookup(parcel, base, source)
    if key == "esenyurt":
        return esenyurt.lookup(parcel)
    if key in {"beylikduzu", "sariyer", "beykoz", "kagithane", "sultanbeyli"}:
        return gisoft.lookup(parcel)
    fallback = FALLBACKS.get(key)
    if fallback:
        return {
            "status": fallback.get("status", "not_applicable"),
            "provider": "fallback",
            "source": fallback["source"],
            "url": fallback["url"],
            "disclaimer": DISCLAIMER,
            "reason": fallback["reason"],
        }
    return {
        "status": "not_applicable",
        "provider": "generic",
        "source": "Belediye imar durumu",
        "url": "",
        "disclaimer": DISCLAIMER,
        "reason": f"{ilce or 'Bu ilçe'} için henüz bir imar entegrasyonu tanımlı değil. İlgili belediyenin resmî imar sorgusu gerekir.",
    }
