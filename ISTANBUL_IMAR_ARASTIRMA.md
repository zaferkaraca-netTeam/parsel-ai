# İstanbul İmar Entegrasyon Araştırması

Araştırma tarihi: 2026-12-06  
Kapsam: İstanbul'un 39 ilçesi  
Not: URL'ler resmî belediye alan adlarından doğrulanmıştır. Üçüncü taraf imar siteleri kaynak olarak kullanılmamıştır.

## Mevcut entegrasyonlar

| İlçe | Kaynak | Durum |
|---|---|---|
| Ümraniye | WebGIS E-İmar | Entegre |
| Avcılar | Netcad E-İmar | Entegre |
| Bahçelievler | Netcad E-İmar | Entegre |
| Bakırköy | Netcad E-İmar | Entegre |
| Bayrampaşa | Netcad E-İmar | Entegre |
| Beşiktaş | Netcad E-İmar | Entegre |
| Beyoğlu | Netcad E-İmar | Entegre |
| Büyükçekmece | Netcad E-İmar | Entegre |
| Çatalca | Netcad E-İmar | Entegre |
| Çekmeköy | Netcad E-İmar | Entegre |
| Eyüpsultan | Netcad E-İmar | Entegre |
| Güngören | Netcad E-İmar | Entegre |
| Kadıköy | Netcad E-İmar | Entegre |
| Küçükçekmece | Netcad E-İmar | Entegre |
| Maltepe | Netcad E-İmar | Entegre |
| Pendik | Netcad E-İmar | Entegre |
| Sultangazi | Netcad E-İmar | Entegre |
| Şile | Netcad E-İmar | Entegre |
| Şişli | Netcad E-İmar | Entegre |
| Ataşehir | Netcad E-İmar | Entegre |
| Bağcılar | Netcad E-İmar | Entegre |
| Gaziosmanpaşa | Netcad E-İmar | Entegre |
| Sancaktepe | Netcad E-İmar | Entegre |
| Zeytinburnu | Netcad E-İmar | Entegre |
| Başakşehir | Netcad E-İmar | Entegre |
| Esenyurt | Esenyurt özel E-İmar | Entegre |
| Kartal | Netcad E-İmar | Entegre |
| Beylikdüzü | GiSoft CBS E-İmar | Entegre |
| Beykoz | GiSoft CBS E-İmar | Entegre |
| Kağıthane | GiSoft CBS E-İmar | Entegre |
| Sarıyer | GiSoft CBS E-İmar | Entegre |
| Sultanbeyli | GiSoft CBS E-İmar | Entegre |

Toplam: **32 ilçe**. 26 Netcad listesine Ümraniye dahildir; 32 = 26 Netcad + 5 GiSoft + 1 Esenyurt; kalan 7 ile 39 tamamlanır. Tamamı ortak `netcad.py` adapterini kullanıyor; İstanbul sayfalarındaki `Fonksiyon`, `Hesap Alanı`, `T.A.K.S`, `K.A.K.S (Emsal)` alanları da destekleniyor.

## Kalan 7 ilçe

| İlçe | Resmî URL | Platform / durum | Öncelik |
|---|---|---|---|
| Adalar | https://ebld.adalar.bel.tr/ | E-Belediye; doğrudan e-imar sorgusu doğrulanmadı | 5 |
| Arnavutköy | https://e-imar.arnavutkoy.bel.tr/ · https://www.arnavutkoy.bel.tr/hizmet-rehberi/1632/imar-durumu-ve-imar-harc-hesabi | Özel e-imar/online işlemler; API keşfi gerekli | 3 |
| Esenler | https://eimar.esenler.bel.tr/YapiBelgeleriWeb/Kullanici/ | D-İMAR; giriş/e-Devlet gerekli | 3 |
| Fatih | https://imar.fatih.bel.tr/YapiBelgeleriWeb/Kullanici/ | D-İMAR; giriş/e-Devlet gerekli | 3 |
| Silivri | https://ebys.silivri.bel.tr/ebelediye?e_imar= | CityPlus e-belediye; API keşfi gerekli | 3 |
| Tuzla | https://imar.tuzla.bel.tr/YapiBelgeleriWeb/Kullanici/ | D-İMAR; giriş/e-Devlet gerekli | 3 |
| Üsküdar | https://cbs.uskudar.bel.tr/eharita/ | Kent rehberi; ada/parsel + plan katmanı var, anonim TAKS/KAKS çıktısı yok | 2 |

## Ortak adapter adayları

### Netcad E-İmar (entegre)
- 26 ilçe: Ümraniye (ayrı adapter), Avcılar, Bahçelievler, Bakırköy, Bayrampaşa, Beşiktaş, Beyoğlu, Büyükçekmece, Çatalca, Çekmeköy, Eyüpsultan, Güngören, Kadıköy, Küçükçekmece, Maltepe, Pendik, Sultangazi, Şile, Şişli, Ataşehir, Bağcılar, Gaziosmanpaşa, Sancaktepe, Zeytinburnu, Başakşehir, Kartal.
- `service/imarsvc.aspx` + `imar.aspx` hattı; `svc_nonce` cookie'si ve farklı portlar (Çatalca `10443`, Güngören `3443`) destekleniyor.

### Kent rehberi / NetGIS
- Ataşehir, Bağcılar, Gaziosmanpaşa, Sancaktepe, Zeytinburnu ayrıca `/keos/` kent rehberi kullanıyor; ancak gerçek imar sorguları `/imardurumu/` Netcad hattında bulundu ve entegre edildi.

### GiSoft CBS E-İmar
- Beylikdüzü, Beykoz, Kağıthane, Sarıyer, Sultanbeyli.
- `X-Auth-Token` anonim oturumu + `rest/entity/cache/list` + PDF imar raporu; PDF metni `PyMuPDF` ile parse ediliyor.
- Test: Beylikdüzü 0/1167 → Belediye Hizmet Alanı, 3.794,29 m² parsel, 3.793,69 m² fonksiyon.

### Esenyurt özel E-İmar
- `Home/ParselleriGetir` + `ImarBelgesi` hattı; JSON `details` içinden fonksiyon, TAKS/KAKS, kat/yükseklik okunuyor. Test: 2/10 Yakuplu → Park, 1.827 m².

### D-İMAR / girişli
- Esenler, Fatih, Tuzla: `YapiBelgeleriWeb/Kullanici`; e-Devlet/hesap girişi olmadan anonim sorgu yok.

### Özel / GiSoft / e-belediye
- Adalar, Arnavutköy, Beykoz, Beylikdüzü, Kağıthane, Sarıyer, Silivri, Sultanbeyli, Üsküdar.
- Bazıları yalnızca kent rehberi/CBS; bazıları özel e-imar formu. Ortak adapter yok.

## Önerilen sıralama

1. **Faz 1:** 26 Netcad + Esenyurt + 5 GiSoft ilçesi tamamlandı; örnek ada/parsel E2E işleriyle doğrula.
2. **Faz 2:** D-İMAR 3 ilçe için resmî link/giriş fallback'i (Esenler, Fatih, Tuzla).
3. **Faz 3:** Kalan özel/e-belediye 3 ilçe (Adalar, Arnavutköy, Silivri) ve Üsküdar için API/yol keşfi.

## Açık noktalar

- Netcad İstanbul sayfalarının bir kısmı `1/1` örnek ada/parselde kayıt döndürmedi; gerçek TKGM parselleriyle E2E test edilmeli.
- Ataşehir, Bağcılar, Gaziosmanpaşa, Sancaktepe ve Zeytinburnu'nun `/keos/` kent rehberi sayfaları ayrıdır; imar için `/imardurumu/` kullanılıyor.
- GiSoft ilçelerinde imar verisi PDF raporundan okunuyor; rapor şablonu değişirse parser güncellenmeli.
- `Polatlı` (Ankara) son kontrolde 403 verdi; İstanbul Netcad hatlarında da rate-limit/403 görülebilir.
- `Beyoğlu` ve `Şişli` taban yolları standart dışı (`/imardurumu/`, `/imardurum/`); adapterde korunuyor.
- `Çatalca` ve `Güngören` standart dışı portlarda; sertifika doğrulaması kapalı.
- Sarıyer, Beykoz, Kağıthane, Sultanbeyli, Beylikdüzü bağlantıları kent rehberi/CBS olabilir; e-imar durum sorgusu ayrıca doğrulanmalı.
- D-İMAR ve e-Devlet gerektiren ilçelerde oturum olmadan anonim entegrasyon mümkün değil.
