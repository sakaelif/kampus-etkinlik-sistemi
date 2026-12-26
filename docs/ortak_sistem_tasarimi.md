# Kampüs Etkinlik Sistemi — Ortak Sistem Tasarımı

## 1. Amaç ve kapsam

Sistem, üniversite öğrencilerinin kampüs etkinliklerini takip etmesini,
başvurularını yönetmesini ve öğrenci kulübü faaliyetlerine erişmesini; yönetici
ve yetkilendirilmiş öğrencilerin de kontrollü bir yayın süreci yürütmesini
sağlayacaktır. Bu belge üç geliştiricinin ortak teknik sözleşmesidir.

Şu anda tamamlanan bölüm yalnızca uygulama fabrikası, Blueprint paketi, ortak
şablon ve stil, güvenlik temelleri, dokuz tabloluk şema, CLI kurulum komutları,
test altyapısı, Docker ve kalite otomasyonudur. Aşağıdaki fonksiyonel özellikler
planlanmıştır; henüz geliştirilmemiştir.

## 2. Fonksiyonel gereksinimler (42 madde)

1. **FG-01:** Öğrenci kendi hesabını oluşturabilir.
2. **FG-02:** Kullanıcı giriş ve çıkış yapabilir.
3. **FG-03:** Öğrenci ve yönetici rolleri ayrılır.
4. **FG-04:** Öğrenci numarası zorunlu ve benzersizdir.
5. **FG-05:** Yayınlanmış etkinlikler listelenir.
6. **FG-06:** Etkinlikler kategoriye göre filtrelenir.
7. **FG-07:** Etkinlik ayrıntıları görüntülenir.
8. **FG-08:** Öğrenci etkinliğe katılım başvurusu yapabilir.
9. **FG-09:** Öğrenci kendi başvurularını takip edebilir.
10. **FG-10:** Öğrenci kendi katılım başvurusunu iptal edebilir.
11. **FG-11:** Reddedilmiş veya iptal edilmiş başvuru yeniden yapılabilir.
12. **FG-12:** Etkinlik kontenjanı ve onaylı katılımcı sayısı takip edilir.
13. **FG-13:** Kontenjan dolduğunda yeni başvurular engellenir.
14. **FG-14:** Öğrenci kulüpleri ve kulüp etkinlikleri görüntülenir.
15. **FG-15:** Yönetici kulüp ekler, düzenler ve güvenli biçimde siler.
16. **FG-16:** Yönetici etkinlik oluşturur, düzenler ve güvenli biçimde siler.
17. **FG-17:** Yönetici katılım başvurularını ve katılımcıları yönetir.
18. **FG-18:** Onaylanan katılımcıya benzersiz katılım numarası verilir.
19. **FG-19:** Onaylanan katılımcıya benzersiz QR kod oluşturulur.
20. **FG-20:** Öğrenci kendi katılım numarası ve QR biletini görüntüler.
21. **FG-21:** Katılım numarası veya QR kod ile katılımcı doğrulanır.
22. **FG-22:** Etkinlik devam ederken gerçek yoklama alınır.
23. **FG-23:** Aynı katılımcı için birden fazla yoklama engellenir.
24. **FG-24:** Yönetici öğrenciye etkinlik sorumlusu yetkisi verir.
25. **FG-25:** Yönetici etkinlik sorumlusu yetkisini kaldırır.
26. **FG-26:** Yönetici etkinliğe bir veya birden fazla sorumlu atar.
27. **FG-27:** Yetkili etkinlik sorumlusu yeni etkinlik oluşturur.
28. **FG-28:** Sorumlu yalnızca kendisine atanmış etkinlikleri yönetir.
29. **FG-29:** Sorumlu etkinliği yönetici onayına gönderir.
30. **FG-30:** Yönetici etkinliği onaylar veya reddeder.
31. **FG-31:** Yönetici etkinlik hakkında düzeltme ve geri bildirim verir.
32. **FG-32:** Sorumlu yönetici geri bildirimlerini görüntüler.
33. **FG-33:** Reddedilen/düzeltme istenen etkinlik yeniden onaya gönderilir.
34. **FG-34:** Yayınlanmış etkinlik için değişiklik talebi oluşturulur.
35. **FG-35:** Yönetici etkinlik değişiklik talebini değerlendirir.
36. **FG-36:** Yönetici yayınlanmış etkinliği iptal eder.
37. **FG-37:** Geçmiş etkinlikler arşivlenir ve görüntülenir.
38. **FG-38:** Öğrenci yeni etkinlik önerisi gönderir.
39. **FG-39:** Öğrenci kendi etkinlik önerilerini takip eder.
40. **FG-40:** Yönetici etkinlik önerilerini değerlendirip yanıtlar.
41. **FG-41:** Kabul edilen etkinlik önerisi etkinliğe dönüştürülür.
42. **FG-42:** Yönetim panelinde sistem istatistikleri görüntülenir.

## 3. Fonksiyonel olmayan gereksinimler (21 madde)

1. **FOG-01:** Arayüz kullanıcı dostu ve anlaşılırdır.
2. **FOG-02:** Tasarım mobil uyumludur.
3. **FOG-03:** Parolalar güvenli şekilde özetlenerek saklanır.
4. **FOG-04:** Kimlik doğrulama ve yetkilendirme kontrolleri uygulanır.
5. **FOG-05:** Kullanıcı girdileri sunucu tarafında doğrulanır.
6. **FOG-06:** Anlaşılır işlem ve hata mesajları gösterilir.
7. **FOG-07:** SQL değerleri parametreli sorgularla aktarılır.
8. **FOG-08:** Veritabanı bütünlüğü korunur.
9. **FOG-09:** QR tokenları tahmin edilemez ve benzersizdir.
10. **FOG-10:** QR kod içinde kişisel veri bulunmaz.
11. **FOG-11:** Eş zamanlı başvurularda kontenjan aşımı engellenir.
12. **FOG-12:** Yoklama zamanı sunucu tarafında doğrulanır.
13. **FOG-13:** Kod okunabilir, modüler ve test edilebilirdir.
14. **FOG-14:** Kod PEP 8 ve PEP 257 standartlarına uyar.
15. **FOG-15:** Otomatik testler bulunur.
16. **FOG-16:** Test veritabanları gerçek veritabanından bağımsızdır.
17. **FOG-17:** Satır ve dal kapsamı ölçülür.
18. **FOG-18:** Statik analiz ve tip kontrolü uygulanır.
19. **FOG-19:** Uygulama Docker ile çalıştırılabilir.
20. **FOG-20:** Veritabanı Docker named volume ile kalıcıdır.
21. **FOG-21:** Kurulum, çalıştırma ve teknik dokümantasyon bulunur.

## 4. Ayrıntılı iş kuralları

### Kullanıcılar ve yetkiler

- Öğrenciler hesap oluşturacak; öğrenci numarası zorunlu ve benzersiz olacaktır.
- Öğrenci ve yönetici giriş/çıkış yapabilecektir. Ziyaretçi rolü olmayacaktır.
- Temel roller yalnızca `ogrenci` ve `yonetici` olacaktır.
- Etkinlik sorumlusu ayrı rol değil, `sorumlu_yetkisi=1` olan öğrencidir.
- Yönetici bu ek yetkiyi verecek ve kaldıracaktır.
- Etkinlik içerikleri oturum açmış kullanıcılara sunulacaktır.
- E-posta doğrulama, öğrencilik doğrulaması, parola sıfırlama ve parola
  değiştirme yöntemleri ekipçe kesinleşmediği için zorunlu kapsam değildir.

İlk yönetici normal kayıt ekranından değil, `flask yonetici-olustur` komutuyla
oluşturulur. Parola gizli terminal girdisinden alınır ve Werkzeug ile özetlenir.
Komut mevcut hesabı veya parolayı değiştirmez.

### Etkinlik yaşam döngüsü

- Yayınlanmış etkinlikler listelenecek, kategoriyle filtrelenecek ve ayrıntıları
  gösterilecektir.
- Yönetici etkinlik ekleyebilecek, düzenleyebilecek, iptal edebilecek ve henüz
  geçmiş kaydı oluşmamış taslakları güvenli kurallarla silebilecektir.
- Yalnızca yönetici öğrenciye genel sorumlu yetkisi verir/kaldırır ve başka bir
  öğrenciyi etkinliğe sorumlu atar/kaldırır.
- Yetkili öğrenci etkinlik oluşturduğunda kendisi aynı transaction içinde
  sorumlu kaydedilir. Bu otomatik kayıtta `atayan_id=olusturan_id` kullanılır;
  bu teknik kayıt öğrenciye başkasını atama yetkisi vermez.
- Sorumlu işlemi için hem güncel `sorumlu_yetkisi=1` hem de etkinlik bazlı atama
  aranır. Genel yetki kaldırılırsa eski atama tek başına yeterli değildir.
- Durum akışı `taslak → onay_bekliyor → onaylandi` şeklindedir. Yönetici ayrıca
  `reddedildi` veya `duzeltme_bekliyor` kararı verebilir. Bu iki durum yeniden
  `onay_bekliyor` durumuna gönderilebilir.
- Her yönetici kararı `etkinlik_geri_bildirimleri` içinde geçmiş olarak tutulur.
- Yayınlanmış etkinlikte değişiklik doğrudan ana kayda yazılmaz;
  `etkinlik_degisim_talepleri` kaydı açılır. Onayda değişiklik ve talep durumu
  tek transaction içinde güncellenir.
- Aynı etkinliğin yalnızca bir aktif değişiklik talebi olabilir.
- İptal işlemi fiziksel silme yerine `iptal_edildi` durumu ve gerekçesiyle
  saklanır. Geçmiş arşivi ayrı tablo değil, `bitis_zamani` üzerinden hesaplanır.

### Katılım, kontenjan, QR ve yoklama

- Başvuru durumları `beklemede`, `onaylandi`, `reddedildi`, `iptal_edildi`
  değerleridir. Aynı öğrenci-etkinlik çifti tek satırdır.
- Reddedilen veya iptal edilen kayıt yeni satır açılmadan tekrar `beklemede`
  yapılır. Önceki QR ve katılım numarası temizlenir.
- Bekleyen başvurular kontenjanı azaltmaz. Katılımcı sayısı yalnızca
  `durum='onaylandi'` kayıtlarından hesaplanır; ayrı katılımcı/istatistik tablosu
  tutulmaz.
- Kontenjan dolduğunda yeni başvuru alınmaz ve bekleyen başvuru onaylanamaz.
  Kontenjan, mevcut onaylı katılımcı sayısının altına indirilemez.
- Kesinleştirme sırasında `BEGIN IMMEDIATE` ile yazma kilidi alınır; kesin kayıt
  sayısı ve kontenjan aynı transaction içinde yeniden okunur. Yer varsa durum,
  benzersiz katılım numarası ve `secrets` ile üretilen QR tokenı birlikte yazılır.
- QR görseli `qrcode` ile kişisel veri içermeyen token üzerinden üretilecektir.
  İptal/reddetmede token geçersiz kılınır; yeniden kesinleşmede yeni değer
  üretilir. Kamera kullanılamadığında manuel katılım numarasıyla doğrulama
  alternatifi bulunur.
- Yoklama, doğru etkinliğe ait onaylı kayıtta, başlangıç dahil ve bitiş hariç
  (`baslangic <= simdi < bitis`) alınır. Yalnız yönetici veya ilgili etkinliğe
  atanmış ve genel yetkisi güncel olarak aktif sorumlu yoklama alabilir. İkinci
  yoklama reddedilir. Kamera okuyucu JavaScript kütüphanesi özellik aşamasında
  seçilecektir.

Başvuruların yönetici onayıyla kesinleştiği model esas alınmıştır; bu karar son
ekip onayına açıktır.

### Kulüpler ve öğrenci önerileri

- Kulüpler listelenecek; ayrıntı, geçmiş ve yaklaşan etkinlikleri gösterilecektir.
- Yönetici kulüp ekleme, düzenleme ve güvenli silme işlemlerini yapacaktır.
- Öğrenci öneri gönderecek ve kendi önerilerini takip edecektir. Yönetici
  `beklemede`, `kabul_edildi`, `reddedildi` durumlarıyla yanıtlayacaktır.
- Kabul edilen öneri sorumlu tarafından en fazla bir etkinliğe dönüştürülür;
  `etkinlik_id` aynı öneri satırında tutulur ve etkinlik yine yayın onayına gider.

### İstatistikler

Etkinlik, kategori, kullanıcı, kulüp, başvuru, kesin katılım, yoklama ve öneri
istatistikleri temel tablolardan sorguyla hesaplanır. Türetilmiş sayılar ayrı
tablolarda saklanmaz.

## 5. Ortak kalite ilkeleri

- Mobil uyumlu, UTF-8 ve erişilebilir HTML5 arayüz.
- Parametreli SQL, Jinja otomatik HTML kaçışı ve bütün POST formlarında CSRF.
- SQLite yabancı anahtarları her bağlantıda açık olmalıdır.
- Testler gerçek veritabanına dokunmamalı ve birbirinden bağımsız olmalıdır.
- Ruff, mypy strict, pytest, satır/dal kapsamı ve Docker build CI'da çalışmalıdır.
- Gerçek sırlar, yerel veriler, ders notları ve sanal ortam Git/Docker dışında
  tutulmalıdır.

## 6. Veri modeli

### `kullanicilar`

Kimlik, ad soyad, benzersiz e-posta, parola özeti, rol, sorumlu yetkisi ve UTC
kayıt zamanı tutulur. Öğrencide boş olmayan benzersiz öğrenci numarası zorunlu;
yöneticide `NULL` olmalıdır. Sorumlu yetkisi yalnızca 0/1 ve öğrenci için 1'dir.

### `kategoriler`

Benzersiz ad taşır. Başlangıç değerleri: Teknoloji, Eğitim, Spor, Kültür ve
Sanat, Kariyer, Sosyal Sorumluluk ve Diğer.

### `kulupler`

Benzersiz ad ve açıklama taşır.

### `etkinlikler`

Başlık, açıklama, UTC başlangıç/bitiş, konum, pozitif tam sayı kontenjan,
kategori, isteğe bağlı kulüp, oluşturan, durum ve inceleme/iptal geçmişini taşır.
Bitiş başlangıçtan sonra olmalıdır. İptal alanları yalnızca iptal durumunda ve
birlikte doludur.

### `etkinlik_sorumlulari`

Etkinlik, sorumlu öğrenci, atayan kullanıcı ve atanma zamanı tutulur. Yönetici
atamasında `atayan_id` yöneticidir; yetkili öğrenci kendi etkinliğini
oluşturduğunda otomatik kayıtta `atayan_id=kullanici_id` olur.
Etkinlik-kullanıcı çifti benzersizdir. Yetki kuralları Flask işlem katmanında
güncel kullanıcı kayıtları okunarak uygulanacaktır.

### `katilim_basvurulari`

Tek öğrenci-etkinlik satırında durum, karar, benzersiz katılım numarası ve QR
tokenı ile yoklama bilgileri tutulur. Tokenlar yalnızca onaylı kayıtta, yoklama
alanları birlikte ve yalnızca onaylı kayıtta bulunabilir.

### `etkinlik_geri_bildirimleri`

Etkinlik, yönetici, mesaj, karar ve zaman tutulur. Değişiklik talebine bağlıysa
bileşik yabancı anahtar geri bildirimin aynı etkinliğe ait olmasını sağlar.

### `etkinlik_onerileri`

Öğrenci, içerik, kategori, durum, yönetici yanıtı ve dönüştürülen etkinlik
tutulur. Tek `etkinlik_id` alanı ve benzersizlik, bir önerinin birden fazla
etkinliğe bağlanmasını engeller.

### `etkinlik_degisim_talepleri`

Yayınlanan kayda uygulanması önerilen bütün yeni alanlar, gerekçe, durum ve
inceleme bilgisi tutulur. Kısmi benzersiz indeks bir etkinlikte ikinci aktif
talebi engeller.

Yabancı anahtarlarda `CASCADE` kullanılmaz. Geçmişi olan üst kayıtların
kontrolsüz fiziksel silinmesi SQLite tarafından reddedilir. Sık filtrelenen
yabancı anahtarlar, durumlar ve bitiş zamanı için sınırlı indeksler bulunur.

## 7. Ortak tarih ve saat standardı

Veritabanında bütün anlar karşılaştırılabilir UTC ISO 8601 biçiminde,
`YYYY-MM-DDTHH:MM:SSZ` olarak tutulur. Kullanıcı girdisi Türkiye saati kabul
edilip Python standart kütüphanesindeki `zoneinfo.ZoneInfo("Europe/Istanbul")`
ile UTC'ye çevrilir; gösterimde ters dönüşüm yapılır. Sunucu işletim sisteminin
yerel saatine güvenilmez. Windows ortamında IANA verisini garanti etmek için
`tzdata` bağımlılığı kullanılır. `zaman.py` tam takvim/biçim doğrulamasını yapar;
SQLite kısıtları ayrıca UTC metin yapısını ve temel tarih-saat geçerliliğini
denetler. Yoklama aralığı başlangıç dahil, bitiş hariçtir.

## 8. Ortak Python ve route sözleşmeleri

- `create_app(test_config=None)` her çağrıda bağımsız uygulama oluşturur.
- Özellikler `moduller/` altında Blueprint olarak geliştirilir; ortak kayıt
  `blueprintleri_kaydet` içinde yapılır.
- Adlar Türkçe fakat ASCII `snake_case`; sabitler büyük harftir.
- Route'larda yalnızca GET ve POST kullanılır. Şablonlarda adresler `url_for`
  ile üretilir. Ayrı REST API, PUT ve DELETE yoktur.
- Başarılı form POST'u tekrar gönderimi önlemek için yönlendirme yapar. Geçersiz
  form 400 ile aynı formu ve açık hata mesajını döndürür.
- Yetkisiz anonim istek giriş sayfasına; oturumlu fakat yetkisiz istek 403'e
  yönlendirilmeden cevap verir. Nihai route'lar eklenirken bu standart uygulanır.
- Session içinde kullanıcı kimlik ve yetkilendirme verisi olarak yalnız
  `kullanici_id` tutulur; CSRF tokenı gibi gerekli güvenlik ve framework verileri
  de session içinde bulunabilir. Rol ve sorumlu yetkisi gibi değişebilir
  yetkiler her kritik istekte veritabanından yeniden okunur.

`baglan` satırları `sqlite3.Row` yapar ve foreign key denetimini açar.
`veritabani_baglantisi` başarıda commit, hatada rollback yapar ve her durumda
bağlantıyı kapatır. SQL değerleri yalnızca `?` parametreleriyle aktarılır.

## 9. Güvenlik standardı

- Üretimde en az 32 karakterlik güçlü `SECRET_KEY` zorunludur; örnek anahtarla
  uygulama açılmaz. Uzunluk tek başına rastgelelik garantisi değildir; anahtar
  `secrets.token_urlsafe(48)` ile üretilmelidir.
- Oturum çerezi HttpOnly ve SameSite=Lax; üretimde Secure'dur.
- POST formları oturumdaki `secrets.token_urlsafe` CSRF tokenını gizli
  `_csrf_token` alanında gönderir. Eksik/yanlış token 400 döndürür.
- Parolalar Werkzeug ile özetlenir; kaynakta veya logda açık metin bulunmaz.
- Jinja otomatik kaçışı kapatılmaz ve kullanıcı verisinde `safe` kullanılmaz.
- Hata mesajı kullanıcıya işlem sonucunu anlatır, SQL veya gizli ayrıntı sızdırmaz.

## 10. Frontend standardı ve planlanan sayfalar

Ortak `base.html` header, gezinme, içerik bloğu, footer ve CSS'i sağlar. Stil
dosyası renk değişkenleri, formlar, butonlar, tablolar, kartlar, mesajlar ve
mobil kuralları içerir. Gerekli JavaScript `static/js/` altında tutulur.

Planlanan 16 içerik sayfası:

1. `ana_sayfa.html` — Ana sayfa
2. `kullanici/giris_kayit.html` — Giriş ve öğrenci kaydı
3. `etkinlik/liste.html` — Etkinlik listesi ve geçmiş arşiv
4. `etkinlik/detay.html` — Etkinlik detayı
5. `kulup/liste.html` — Öğrenci kulüpleri
6. `kulup/detay.html` — Kulüp detayı
7. `katilim/basvurularim.html` — Başvurular ve QR bileti
8. `oneri/onerilerim.html` — Öğrenci önerileri
9. `sorumlu/panel.html` — Etkinlik sorumlusu paneli
10. `etkinlik/form.html` — Etkinlik oluşturma ve düzenleme
11. `katilim/katilimcilar.html` — Katılımcılar ve yoklama
12. `yonetici/panel.html` — Yönetici paneli ve istatistikler
13. `yonetici/etkinlikler.html` — Etkinlik yönetimi
14. `yonetici/kulupler.html` — Kulüp yönetimi
15. `yonetici/basvurular.html` — Başvuru yönetimi
16. `yonetici/oneriler.html` — Öneri yönetimi

`base.html` planlanan içerik sayfası sayısına dahil değildir. Liste hedef
ekranları gösterir. Mevcut ana dalda G1 ve G2 ekranları çalışır. G3 başvuru,
QR/kamera, yoklama ve öneri ekranlarının ana dala entegrasyonu beklenir.
Sunucu tarafı HTML için mevcut Jinja şablonları korunur.

## 11. Test, kalite ve Docker

Pytest her test için `tmp_path` üzerinde yeni şema ve bağımsız uygulama kurar.
Fixture kullanıcıları gerçek kişisel bilgi içermez. Sınırlar parametrik testlerle
denetlenir. Ruff'ın mevcut kural aileleri ve karmaşıklık 5 sınırı, mypy strict,
satır/dal kapsamı korunur.

GitHub Actions push ve pull request olaylarında mevcut kalite adımlarına
ek olarak G1 tarayıcı koşucularını headless Chromium ile çalıştırır.
Koşucular geçici SQLite kullanır. Codegen test hazırlamak için isteğe
bağlıdır. Günlük geliştirme sanal ortamda Flask ve SQLite ile yapılabilir.

Dockerfile Python 3.14 ve root olmayan kullanıcıyla Waitress üretim sunucusunu
çalıştırır. Compose geliştirmede yalnızca gerekli kaynakları salt okunur bind eder
ve SQLite dosyasını
`kampus_verisi` named volume'ünde `/app/data` altında korur. SQLite için ayrı
container yoktur. Gerçek `.env`, yerel veriler, ders notları ve önbellekler
Docker bağlamına alınmaz.

## 12. Ayrıntılı veritabanı sözleşmesi

| Tablo | Alanlar ve nullable alanlar | Benzersizlik, CHECK ve ilişkiler | İndeks/işlem sözleşmesi |
| --- | --- | --- | --- |
| `kullanicilar` | `id INTEGER PK`; `ad_soyad`, `eposta`, `parola_ozeti`, `rol`, `kayit_tarihi` zorunlu; `ogrenci_numarasi` yöneticide NULL; `sorumlu_yetkisi` 0/1 | E-posta ve öğrenci numarası UNIQUE; roller `ogrenci/yonetici`; öğrenci numarası öğrenci için zorunlu; yalnız öğrenci sorumlu olabilir | Rol/yetki her kritik istekte yeniden okunur |
| `kategoriler` | `id INTEGER PK`, boş olmayan `ad` | `ad UNIQUE` | Başlangıçta yedi kategori, `INSERT OR IGNORE` |
| `kulupler` | `id INTEGER PK`, boş olmayan `ad`, `aciklama` | `ad UNIQUE` | Geçmiş ilişkisi varsa fiziksel silme reddedilir |
| `etkinlikler` | `id INTEGER PK`; `baslik`, `aciklama`, `baslangic_zamani`, `bitis_zamani`, `konum`, `kontenjan`, `kategori_id`, `olusturan_id`, `durum`, `olusturma_tarihi` zorunlu; `kulup_id`, `inceleyen_id`, `inceleme_tarihi`, `iptal_eden_id`, `iptal_tarihi`, `iptal_gerekcesi` nullable | Kategori, kulüp ve kullanıcı FK'leri; durum `taslak/onay_bekliyor/onaylandi/reddedildi/duzeltme_bekliyor/iptal_edildi`; pozitif tam kontenjan; bitiş başlangıçtan sonra; iptal ve inceleme alanları birlikte tutarlı | Kategori, kulüp, oluşturan ve `(durum, bitis_zamani)` indeksleri; kontenjan azaltımı işlem katmanında onaylı sayının altına inemez |
| `etkinlik_sorumlulari` | `id INTEGER PK`; `etkinlik_id`, `kullanici_id`, `atayan_id`, `atanma_tarihi` zorunlu | Üç FK; `(etkinlik_id, kullanici_id) UNIQUE`; UTC atanma zamanı | Kullanıcı indeksi; genel yetki ve atama birlikte doğrulanır; otomatik öz atamada `atayan_id=kullanici_id` |
| `katilim_basvurulari` | `id INTEGER PK`; `kullanici_id`, `etkinlik_id`, `durum`, `basvuru_tarihi` zorunlu; `karar_veren_id`, `karar_tarihi`, `katilim_numarasi`, `qr_token`, `yoklama_tarihi`, `yoklama_yapan_id` nullable | Kullanıcı-etkinlik UNIQUE; durum `beklemede/onaylandi/reddedildi/iptal_edildi`; katılım/QR ayrı ayrı UNIQUE ve yalnız onaylı kayıtta boş olmayan; karar ve yoklama alanları çiftler halinde | `(etkinlik_id, durum)` indeksi; kesinleştirme `BEGIN IMMEDIATE` içinde kontenjanı yeniden hesaplar |
| `etkinlik_onerileri` | `id INTEGER PK`; `kullanici_id`, `baslik`, `aciklama`, `kategori_id`, `durum`, `olusturma_tarihi` zorunlu; `yonetici_yaniti`, `inceleyen_id`, `inceleme_tarihi`, `etkinlik_id` nullable | Kullanıcı/kategori/inceleyen/etkinlik FK'leri; durum `beklemede/kabul_edildi/reddedildi`; `etkinlik_id UNIQUE`; inceleme alanları birlikte; yalnız kabul edilmiş öneri etkinliğe bağlanır | Kullanıcı indeksi; dönüşüm en fazla bir kez işlem katmanında yapılır |
| `etkinlik_degisim_talepleri` | `id INTEGER PK`; `etkinlik_id`, `talep_eden_id`, `yeni_baslik`, `yeni_aciklama`, `yeni_baslangic_zamani`, `yeni_bitis_zamani`, `yeni_konum`, `yeni_kontenjan`, `yeni_kategori_id`, `degisiklik_gerekcesi`, `durum`, `olusturma_tarihi` zorunlu; `yeni_kulup_id`, `inceleyen_id`, `inceleme_tarihi` nullable | İlgili FK'ler; `UNIQUE(id, etkinlik_id)` bileşik hedef; durum `onay_bekliyor/onaylandi/reddedildi/duzeltme_bekliyor`; pozitif tam kontenjan; bitiş başlangıçtan sonra; inceleme alanları birlikte | Talep eden indeksi; kısmi UNIQUE indeks etkinlik başına tek aktif talep sağlar |
| `etkinlik_geri_bildirimleri` | `id INTEGER PK`; `etkinlik_id`, `yonetici_id`, `mesaj`, `karar`, `tarih` zorunlu; `degisim_talebi_id` nullable | Etkinlik/yönetici FK'leri; karar `onay/ret/duzeltme`; `(degisim_talebi_id, etkinlik_id)` bileşik FK talep ile etkinliğin aynı olmasını sağlar | Etkinlik indeksi; bütün kararlar geçmiş olarak korunur |

Şema zorunlu metinlerde boşluk, tab, CR ve LF değerlerini reddeder. Tam takvim
doğrulaması ve kullanıcı girdisinin Türkiye saatinden UTC'ye çevrilmesi
`zaman.py` ve ilerideki form/servis katmanının sorumluluğudur. Tablolar arası
rol, yetki, kontenjan ve doğru etkinlikte yoklama gibi kurallar gereksiz trigger
yerine transaction kullanan Flask işlem katmanında uygulanacaktır.

## 13. Planlanan route sözleşmesi

Bu route'lar henüz geliştirilmiş değildir. GET veri değiştirmez; bütün POST
formları CSRF kullanır. Başarılı POST genellikle 302 yönlendirme, hatalı girdi
400, oturumsuz erişim girişe yönlendirme, oturumlu yetkisiz erişim 403, eksik
kayıt 404 döndürür.

### Ortak ve öğrenci

`GET /`, `GET/POST /giris`, `POST /kayit`, `POST /cikis`,
`GET /etkinlikler`, `GET /etkinlikler/<id>`,
`POST /etkinlikler/<id>/basvur`, `GET /kulupler`, `GET /kulupler/<id>`,
`GET /basvurularim`, `POST /basvurularim/<id>/iptal`,
`GET /basvurularim/<id>/qr`, `GET /onerilerim`, `POST /oneriler/yeni`.
`GET /`, `GET/POST /giris` ve öğrenci kaydı için `POST /kayit` anonim erişime
açıktır. `POST /cikis` mevcut oturuma yöneliktir. Diğer öğrenci işlemleri oturum
gerektirir; kişisel başvuru, öneri ve QR kayıtları yalnız sahibi tarafından
görülür veya değiştirilir.

### Etkinlik sorumlusu

`GET /sorumlu`, `GET/POST /sorumlu/etkinlikler/yeni`,
`GET/POST /sorumlu/etkinlikler/<id>/duzenle`,
`POST /sorumlu/etkinlikler/<id>/onaya-gonder`,
`GET/POST /sorumlu/etkinlikler/<id>/degisim-talebi`,
`POST /sorumlu/degisim-talepleri/<id>/yeniden-gonder`,
`GET /sorumlu/etkinlikler/<id>/katilimcilar`,
`POST /sorumlu/etkinlikler/<id>/yoklama`,
`GET/POST /sorumlu/oneriler/<id>/etkinlik-olustur`.
Yeni etkinlik oluşturma ve öneriyi etkinliğe dönüştürme işlemleri güncel genel
sorumlu yetkisi gerektirir; henüz etkinlik bulunmadığından önceden atama aranmaz.
Mevcut etkinliği düzenleme, onaya gönderme, değişiklik talebi, katılımcı ve
yoklama işlemlerinde hem güncel genel yetki hem ilgili etkinlik ataması aranır.

### Yönetici

`GET /yonetici`, `GET /yonetici/etkinlikler`,
`GET/POST /yonetici/etkinlikler/ekle`,
`GET/POST /yonetici/etkinlikler/<id>/duzenle`,
`POST /yonetici/etkinlikler/<id>/sil|onayla|reddet|duzeltme-iste|iptal`,
`POST /yonetici/etkinlikler/<id>/sorumlu-ata|sorumlu-kaldir`,
`POST /yonetici/kullanicilar/<id>/sorumlu-yap|sorumlu-yetkisini-kaldir`,
`POST /yonetici/degisim-talepleri/<id>/onayla|reddet|duzeltme-iste`,
`GET /yonetici/kulupler`, `POST /yonetici/kulupler/ekle`,
`POST /yonetici/kulupler/<id>/duzenle|sil`, `GET /yonetici/basvurular`,
`POST /yonetici/basvurular/<id>/onayla|reddet`,
`GET /yonetici/etkinlikler/<id>/katilimcilar`,
`POST /yonetici/etkinlikler/<id>/yoklama`, `GET /yonetici/oneriler`,
`POST /yonetici/oneriler/<id>/kabul-et|reddet`.
Bu adresler yalnız güncel rolü `yonetici` olan kullanıcı içindir.

Listede parola yönetimi ve e-posta/öğrencilik doğrulama route'ları yoktur;
bunlar ekip kararı beklediğinden eksiklik değil, açık tasarım kararıdır.

## 14. Henüz kesinleşmemiş ekip kararları

- Katılımın doğrudan mı yönetici onayıyla mı kesinleşeceği (mevcut şema ve
  tasarım yönetici onayını varsayar, fakat bu nihai ekip kararı değildir).
- Üniversite e-postası zorunluluğu, e-posta ve öğrencilik doğrulaması.
- Parola sıfırlama ve parola değiştirme akışları.
- QR kamera okuyucu JavaScript kütüphanesi.
- Zorunlu minimum coverage yüzdesi.

## 15. Şema sürümü, Docker ve veri koruma sınırları

`CREATE TABLE IF NOT EXISTS` mevcut tabloyu yeni kısıtlarla dönüştürmez. Şema
değiştiğinde eski geliştirme veritabanı otomatik silinmez veya resetlenmez.
Güvenli geçiş için önce yedek alınmalı, şema sürümü karşılaştırılmalı, ayrı
migration SQL'i test veritabanında denenmeli ve ancak kullanıcı onayıyla gerçek
veriye uygulanmalıdır. Bu projede henüz migration framework yoktur.

Compose tüm proje kökünü bağlamaz; gerekli kaynakları salt okunur bağlar ve
`/app/data` için named volume kullanır. Normal `docker compose down` volume'ü
korur; `down -v` proje verisini sileceği için kullanılmaz. Üretim imajı geçerli
SECRET_KEY ile Waitress çalıştırır, debug kapalıdır ve root olmayan kullanıcı
kullanır.

Gerçek yayın hedefi, öğretmenin belirttiği Ubuntu Server 26.04 sürümü
doğrulanarak sanal makine, domain ve HTTPS ile kurulacaktır. QR kamera
okuyucu tarayıcıda güvenli bağlam ve kamera izni gerektirir.
[Kamera erişimi belgesi](https://developer.mozilla.org/en-US/docs/Web/API/MediaDevices/getUserMedia)
