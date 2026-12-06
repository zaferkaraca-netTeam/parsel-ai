# Ankara İmar Entegrasyon Araştırması

Araştırma tarihi: 2026-12-06  
Kapsam: Ankara'nın entegre olmayan ilçeleri  
Not: Aşağıdaki URL'ler resmî belediye sitelerinden ve resmî e-imar uygulamalarından doğrulanmıştır. Üçüncü taraf imar siteleri kaynak olarak kullanılmamıştır.

## Mevcut entegrasyonlar

| İlçe | Kaynak | Durum |
|---|---|---|
| Etimesgut | KEOS / NetGIS | Entegre |
| Çankaya | Çankaya E-İmar | Entegre |
| Mamak | Mamak EÇAP / WFS | Entegre |
| Akyurt | Netcad E-İmar | Faz 1 entegre |
| Keçiören | Netcad E-İmar | Faz 1 entegre |
| Polatlı | Netcad E-İmar | Faz 1 entegre |
| Altındağ | Teo Kent Rehberi (guest API) | Entegre |

## Kalan 18 ilçe

| İlçe | Resmî URL | Platform / durum | Öncelik |
|---|---|---|---|
| Ayaş | https://ayas.bel.tr/imarplanlari | Yalnızca imar planı duyuruları; anonim e-imar sorgusu bulunamadı | 5 |
| Bala | https://www.bala.bel.tr/ | Anonim online imar sorgusu bulunamadı | 5 |
| Beypazarı | https://bulutkbs.gov.tr/Rehber/#/app?69658034 | BulutKBS kent rehberi; doğrudan e-imar durum sorgusu değil | 4 |
| Çamlıdere | https://www.camlidere.bel.tr/ | Anonim online imar sorgusu bulunamadı | 5 |
| Çubuk | https://www.cubuk.bel.tr/birimler/imar-ve-sehircilik-mudurlugu/ | Yalnızca birim sayfası; anonim e-imar sorgusu yok | 5 |
| Elmadağ | https://bulutkbs.gov.tr/Rehber/#/app?65859045 | BulutKBS kent rehberi; doğrudan e-imar durum sorgusu değil | 4 |
| Evren | https://evren.bel.tr/sayfalar.asp?line=sayfalar/imarislemleri.htm | Yalnızca imar işlemleri sayfası | 5 |
| Gölbaşı | https://cbs.golbasi.bel.tr:8443/imardurumu/ | Netcad CBS; şu an `maintenance.aspx` (bakım) | 2 |
| Güdül | https://www.gudul.bel.tr/HOME/INDEX/HIZMETLERIMIZ/IMAR-ISLEMLERI | Yalnızca imar işlemleri sayfası | 5 |
| Haymana | https://www.haymana.bel.tr/imarplanlari | Yalnızca imar planı duyuruları | 5 |
| Kahramankazan | https://keos.kahramankazan.bel.tr:8880/keos/ · https://e-imar.kahramankazan.bel.tr:4443/YapiBelgeleriWeb/Kullanici | KEOS + D-İMAR; KEOS'a bu sunucudan timeout, D-İMAR giriş istiyor | 2 |
| Kalecik | https://www.kalecik.bel.tr/imarplanlari | Yalnızca imar planı duyuruları | 5 |
| Kızılcahamam | https://kizilcahamam.bel.tr/BirimDetayi/IMAR-VE-FEN-ISLERI-MUDURLUGU/40 | Yalnızca birim sayfası | 5 |
| Nallıhan | https://www.nallihan.bel.tr/imar-sorgulama · https://universe.nallihan.bel.tr/ | Next.js formu test amaçlı API döndürüyor (`api.nallihan.bel.tr`); gerçek e-İmar Universe/e-Devlet girişli | 2 |
| Pursaklar | https://imar.pursaklar.bel.tr/YapiBelgeleriWeb/Kullanici | D-İMAR; giriş/e-Devlet gerekiyor | 3 |
| Sincan | https://www.turkiye.gov.tr/sincan-belediyesi-eimar-8569 | e-Devlet girişi gerekiyor; belediye sitesi botlara WAF uyguluyor | 3 |
| Şereflikoçhisar | https://www.sereflikochisar.bel.tr/hizmet/imar-isleri.html | Yalnızca imar işleri sayfası | 5 |
| Yenimahalle | https://e-imar.yenimahalle.bel.tr/ · https://www.turkiye.gov.tr/yenimahalle-belediyesi-e-imar-8750 | E-İmar/D-İMAR girişi; e-Devlet gerekiyor | 3 |

## Ortak adapter adayları

### Netcad E-İmar (yüksek tekrar kullanım)
- Akyurt, Keçiören, Polatlı entegre edildi.

Keçiören ve Polatlı sayfaları Ümraniye'deki `service/imarsvc.aspx` ve `imar.aspx` hattına çok benziyor. Akyurt klasik Netcad E-İmar arayüzü; servis tarafı aynı aileden.

### Teo Kent Rehberi
- Altındağ: `kentrehberiservice.altindag.bel.tr` üzerinden guest oturum + `TeoQuery/SearchByQueryFilter` ile entegre edildi.

### NetGIS / KEOS
- Kahramankazan (KEOS; erişim sorunu doğrulanacak)

### Özel / tek seferlik
- Gölbaşı (Netcad CBS, bakımda)
- Nallıhan (Universe/e-Devlet girişi; yerel form test API'si)
- Pursaklar, Sincan, Yenimahalle (giriş/e-Devlet)

### Anonim online sorgu bulunamayanlar
- Ayaş, Bala, Beypazarı, Çamlıdere, Çubuk, Elmadağ, Evren, Güdül, Haymana, Kalecik, Kızılcahamam, Şereflikoçhisar

Bu ilçeler için kaynak olarak resmî plan/duyuru sayfası gösterilecek; resmî imar çekmesi için belediyeye başvuru notu verilecek.

## Önerilen entegrasyon sırası

1. **Faz 1:** Akyurt, Keçiören, Polatlı için Netcad E-İmar adapteri.
2. **Faz 2:** Nallıhan (gerçek e-İmar için giriş gerekli) ve Gölbaşı CBS (bakım bitince).
3. **Faz 3:** Altındağ Kent Rehberi entegre edildi; Kahramankazan KEOS bekliyor.
4. **Faz 4:** Sincan, Yenimahalle, Pursaklar için e-Devlet/girişli akış; anonim erişim yoksa yalnızca resmî link fallback.
5. **Faz 5:** Anonim online sorgusu olmayan 12 ilçe için plan/duyuru linki + “resmî imar çekmesi gerekir” fallback.

## Açık noktalar

- Akyurt HTTPS sertifikası/404 durumu; HTTP kullanılabilir ama kalıcı çözüm için belediyeye sorulmalı.
- Akyurt/Keçiören/Polatlı ve Altındağ için örnek ada/parsel E2E işleri oluşturulmalı.
- Gölbaşı bakım sayfası kalkınca CBS endpoint'i tekrar doğrulanmalı.
- Nallıhan `api.nallihan.bel.tr` yalnızca test/sample veri döndürüyor; gerçek sorgu `universe.nallihan.bel.tr` üzerinden e-Devlet/hesap girişi istiyor.
- Kahramankazan KEOS portuna erişim ağ/firewall kaynaklı olabilir; kullanıcı tarafından erişilebiliyorsa adapter yazılabilir.
- e-Devlet gerektiren ilçelerde oturum/SSO olmadan anonim entegrasyon mümkün değil.
