"""Parsel AI yasal metinleri."""

LEGAL_CONTACT = {
    "operator": "Zafer Karaca (ZK)",
    "address": "İstanbul, Türkiye",
    "email": "zafer@zaferkaraca.net",
    "site": "https://parsel.zk.net.tr",
    "updated": "18.12.2026",
}

LEGAL_PAGES = {
    "kvkk": {
        "title": "KVKK Aydınlatma Metni",
        "sections": [
            {
                "title": "1. Veri Sorumlusu",
                "paragraphs": [
                    "6698 sayılı Kişisel Verilerin Korunması Kanunu (KVKK) kapsamında veri sorumlusu, Parsel AI hizmetini işleten Zafer Karaca (ZK) olup iletişim bilgileri bu sayfanın sonunda yer almaktadır.",
                ],
            },
            {
                "title": "2. İşlenen Veriler",
                "bullets": [
                    "Hesap ve iletişim verileri: ad soyad, kullanıcı adı, e-posta adresi, rol bilgisi, şifre özeti (hash), oturum ve doğrulama kayıtları.",
                    "Kullanım verileri: sorgu geçmişi, parsel/il/ilçe/mahalle bilgisi, üretilen video ve görsel çıktılar, yüklenen belge ve medyalar, işlem ve hata kayıtları.",
                    "Teknik veriler: IP adresi, tarayıcı bilgisi, çerez kayıtları, güvenlik ve erişim logları.",
                    "İletişim kayıtları: destek talepleri, e-posta yazışmaları, geri bildirim ve şikâyet başvuruları.",
                ],
            },
            {
                "title": "3. İşleme Amaçları",
                "bullets": [
                    "Hesabın oluşturulması, doğrulanması, yönetimi ve kullanıcı onay süreçlerinin yürütülmesi.",
                    "Parsel sorgu, imar araştırması, harita/görsel üretimi, video üretimi ve yapay zekâ destekli analiz hizmetlerinin sunulması.",
                    "Hizmet güvenliği, yetkisiz erişimin önlenmesi, hata ayıklama ve performans iyileştirme.",
                    "Talep ve şikâyetlerin yanıtlanması, sözleşmesel yükümlülüklerin ve yasal saklama yükümlülüklerinin yerine getirilmesi.",
                    "Açık rıza verilmesi hâlinde ticari elektronik ileti ve kampanya bilgilendirmesi yapılması.",
                ],
            },
            {
                "title": "4. Hukuki Sebepler",
                "paragraphs": [
                    "Veriler; sözleşmenin kurulması veya ifası (KVKK m.5/2-c), hukuki yükümlülüklerin yerine getirilmesi (m.5/2-ç), meşru menfaat (m.5/2-f) ve gerektiğinde açık rıza (m.5/1) hukuki sebeplerine dayanılarak işlenir. Pazarlama amaçlı elektronik ileti gönderimi için ayrıca açık rıza alınır.",
                ],
            },
            {
                "title": "5. Aktarım",
                "paragraphs": [
                    "Veriler; barındırma, ağ/CDN, e-posta, yedekleme ve ödeme hizmeti sağlayıcıları ile yapay zekâ/görüntü işleme ve seslendirme sağlayıcılarına, yalnızca hizmetin gerektirdiği ölçüde ve gizlilik yükümlülükleri çerçevesinde aktarılabilir. Yurt dışına aktarım yapılması hâlinde KVKK m.9'daki şartlara uyulur. Yetkili kamu kurumlarına mevzuat uyarınca bilgi verilebilir.",
                ],
            },
            {
                "title": "6. Saklama Süresi",
                "paragraphs": [
                    "Kişisel veriler, işleme amacının gerektirdiği süre boyunca ve ilgili mevzuatta öngörülen zamanaşımı/saklama süreleri sonuna kadar saklanır. Hesap kapatıldığında veya talep üzerine veriler, yasal zorunluluklar saklı kalmak kaydıyla silinir, yok edilir veya anonim hâle getirilir. Oturum, güvenlik ve erişim logları sınırlı süreyle tutulur.",
                ],
            },
            {
                "title": "7. Güvenlik",
                "paragraphs": [
                    "Şifreler açık metin olarak saklanmaz; geri döndürülemeyen özetleme (Parsel AI'da PBKDF2-SHA256) yöntemi kullanılır. Yetkisiz erişimi önlemek için erişim kontrolü, rol bazlı yetkilendirme, TLS ve sunucu güvenlik önlemleri uygulanır.",
                ],
            },
            {
                "title": "8. Haklarınız",
                "paragraphs": [
                    "KVKK m.11 uyarınca kişisel verilerinizin işlenip işlenmediğini öğrenme, işlenmişse buna ilişkin bilgi talep etme, işleme amacını ve amacına uygun kullanılıp kullanılmadığını öğrenme, yurt içinde/yurt dışında aktarıldığı üçüncü kişileri bilme, eksik/yanlış işlenen verilerin düzeltilmesini, silinmesini veya yok edilmesini, işlemeye itiraz etme ve zararın giderilmesini talep etme haklarına sahipsiniz.",
                    "Başvurularınızı zafer@zaferkaraca.net adresine kimliğinizi tespit edici bilgilerle iletebilirsiniz. Talepler en geç 30 gün içinde yanıtlanır.",
                ],
            },
        ],
    },
    "gizlilik": {
        "title": "Gizlilik ve Çerez Politikası",
        "sections": [
            {
                "title": "1. Genel",
                "paragraphs": [
                    "Bu politika, Parsel AI üzerinden toplanan bilgilerin nasıl kullanıldığını, çerezleri ve üçüncü taraflarla ilişkileri açıklar. Kişisel verilerin işlenmesine ilişkin ayrıntılı bilgi için KVKK Aydınlatma Metni'ni inceleyin.",
                ],
            },
            {
                "title": "2. Çerezler",
                "bullets": [
                    "Zorunlu çerezler: oturum yönetimi, güvenlik, form doğrulama ve tercihlerin hatırlanması için kullanılır.",
                    "Analitik/performans çerezleri: sayfa kullanımı ve hata analizi için kullanılabilir; tarayıcı ayarlarınızdan silinebilir.",
                    "Çerezleri tarayıcı ayarlarınızdan silebilir veya engelleyebilirsiniz; ancak zorunlu çerezlerin engellenmesi bazı özellikleri etkileyebilir.",
                ],
            },
            {
                "title": "3. Sunucu Kayıtları ve Güvenlik",
                "paragraphs": [
                    "Güvenlik, hata ayıklama ve kötüye kullanımın önlenmesi için IP adresi, istek zamanı, tarayıcı bilgisi ve işlem kayıtları sınırlı süreyle tutulur. Yetkisiz erişime karşı erişim kontrolleri ve günlükleme uygulanır.",
                ],
            },
            {
                "title": "4. Üçüncü Taraflar",
                "paragraphs": [
                    "Barındırma, e-posta, alan adı/CDN, yedekleme, ödeme, harita/kadastro kaynakları, görüntü işleme, yapay zekâ analizi ve seslendirme hizmetleri için hizmet sağlayıcıları kullanılabilir. Bu sağlayıcılar verileri yalnızca hizmetin gerektirdiği ölçüde işler. Üçüncü taraf sitelerin kendi gizlilik politikaları geçerlidir.",
                ],
            },
            {
                "title": "5. Haklarınız ve İletişim",
                "paragraphs": [
                    "Gizlilik talepleriniz için KVKK Aydınlatma Metni'ndeki başvuru yöntemini kullanabilir veya zafer@zaferkaraca.net adresine yazabilirsiniz. Bu politika gerektiğinde güncellenir; güncel sürüm bu sayfada yayımlanır.",
                ],
            },
        ],
    },
    "kullanim-kosullari": {
        "title": "Kullanım Koşulları",
        "sections": [
            {
                "title": "1. Kabul",
                "paragraphs": [
                    "Parsel AI'a erişerek veya hesap oluşturarak bu Kullanım Koşulları'nı, Gizlilik ve Çerez Politikası'nı ve KVKK Aydınlatma Metni'ni okuduğunuzu ve kabul ettiğinizi beyan edersiniz. Koşulları kabul etmiyorsanız hizmeti kullanmayınız.",
                ],
            },
            {
                "title": "2. Hizmet",
                "paragraphs": [
                    "Parsel AI; TKGM parsel sorgu, belediye imar araştırması, uydu görüntüsü, harita/3D görsel üretimi, video üretimi ve yapay zekâ destekli analiz araçları sunar. Sunulan bilgi ve çıktılar bilgilendirme amaçlıdır; resmî tapu, kadastro, imar veya hukuki belge niteliği taşımaz. Resmî işlemler öncesinde ilgili kurumlardan teyit alınması gerekir.",
                ],
            },
            {
                "title": "3. Hesap ve Güvenlik",
                "bullets": [
                    "Hesap bilgilerinizin doğru ve güncel olmasından, şifrenizin gizliliğinden ve hesabınız üzerinden yapılan işlemlerden siz sorumlusunuz.",
                    "Hesabınızda yetkisiz kullanım fark ederseniz derhal zafer@zaferkaraca.net adresine bildirim yapmalısınız.",
                    "Yönetici onayı, e-posta doğrulaması ve kötüye kullanım incelemesi süreçlerinde erişim geçici olarak kısıtlanabilir.",
                ],
            },
            {
                "title": "4. Kullanıcı İçerikleri ve Şikâyet",
                "paragraphs": [
                    "Hesabınıza yüklediğiniz belge, görsel, medya ve metinlerin haklarına sahip olduğunuzu veya gerekli izinleri aldığınızı kabul edersiniz. Hukuka aykırı, üçüncü kişilerin haklarını ihlal eden veya kötüye kullanım niteliği taşıyan içerikler yasaktır.",
                    "Şikâyet, telif hakkı ihlali veya içerik kaldırma taleplerinizi zafer@zaferkaraca.net adresine konu ve ilgili bağlantıyı belirterek iletebilirsiniz. Talepler makul süre içinde incelenir; gerekli görülen içerikler kaldırılabilir veya erişim kısıtlanabilir.",
                ],
            },
            {
                "title": "5. Yasaklı Kullanım",
                "bullets": [
                    "Sisteme zarar verme, izinsiz erişim, otomatik aşırı yük bindirme, güvenlik önlemlerini aşma veya tersine mühendislik.",
                    "Başka kişilerin kişisel verilerini izinsiz yükleme, paylaşma veya hukuka aykırı amaçla kullanma.",
                    "Hizmeti üçüncü kişilerin haklarını ihlal edecek veya mevzuata aykırı olacak şekilde kullanma.",
                ],
            },
            {
                "title": "6. Fikri Mülkiyet ve Sorumluluk",
                "paragraphs": [
                    "Parsel AI yazılımı, arayüzü, markası ve içerikleri ZK'ya aittir. Kullanıcı tarafından yüklenen içeriklerin hakları kullanıcıda kalır; hizmetin sunulması için gerekli sınırlı işleme izni verilmiş sayılır. Hizmetin kesintisiz veya hatasız olacağı taahhüt edilmez; üçüncü taraf kaynaklardan kaynaklanan veri gecikmesi/hatalarından sorumluluk kabul edilmez.",
                ],
            },
            {
                "title": "7. Değişiklikler ve Uygulanacak Hukuk",
                "paragraphs": [
                    "Koşullar gerektiğinde güncellenebilir; önemli değişiklikler bu sayfada yayımlanır. Bu koşullardan doğan uyuşmazlıklarda Türkiye Cumhuriyeti hukuku uygulanır; İstanbul mahkemeleri yetkilidir.",
                ],
            },
        ],
    },
    "iletisim": {
        "title": "İletişim ve Künye",
        "sections": [
            {
                "title": "İşletme / Veri Sorumlusu",
                "paragraphs": [
                    "Parsel AI hizmetini işleten: Zafer Karaca (ZK)",
                    "Adres: İstanbul, Türkiye",
                    "E-posta: zafer@zaferkaraca.net",
                    "Web: https://parsel.zk.net.tr",
                ],
            },
            {
                "title": "Başvuru ve Şikâyetler",
                "paragraphs": [
                    "KVKK başvuruları, destek talepleri, içerik şikâyetleri, telif bildirimleri ve güvenlik bildirimleri için zafer@zaferkaraca.net adresini kullanabilirsiniz. Talebinizde konuyu, hesapla ilgili bilgileri ve gerekli belge/bağlantıları paylaşmanız süreci hızlandırır.",
                    "Başvurular en geç 30 gün içinde yanıtlanır; eksik bilgi olması hâlinde ek bilgi istenebilir.",
                ],
            },
        ],
    },
}
