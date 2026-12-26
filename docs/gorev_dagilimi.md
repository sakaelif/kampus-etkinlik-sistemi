# Kampüs Etkinlik Sistemi — Görev Dağılımı

**Tarih:** 5 Aralık 2026

**Ortak başlangıç commit’i:** `07b3116`

**Durum:** Ortak altyapı tamamlandı ve ekip görev dağılımı kesinleşti.

Teknik kaynak: [Ortak sistem tasarımı](ortak_sistem_tasarimi.md). Bu belge görev sahipliğini belirler, yeni proje gereksinimi getirmez.

## Ekip üyeleri ve görev paketleri

| Ad Soyad | Görev paketi | FG | FOG takibi | HTML | DB tablosu |
| --- | --- | ---: | ---: | ---: | ---: |
| Elif SAKA | G1 — Kullanıcı, kulüp, etkinlik görüntüleme ve yönetim paneli | 12 | 7 | 8 | 3 |
| Merve Sena DOĞAN | G2 — Etkinlik, etkinlik sorumlusu ve onay yönetimi | 14 | 7 | 3 | 4 |
| Sümeyye UYSAL | G3 — Katılım, kontenjan, QR, yoklama ve öğrenci önerileri | 16 | 7 | 5 | 2 |
| **Toplam** | | **42** | **21** | **16** | **9** |

İsimleri ekip hangi paketi seçtiyse ona göre doldurun. Yedi FOG maddesi kişi başına birincil takip sorumluluğudur; herkes kendi modülünde geçerli tüm kalite standartlarına uyar. İş yükü teknik karmaşıklığa göre yaklaşık dengelenmiştir.

## Ortak çalışma kuralları

- Her geliştirici kendi özelliklerinin backend, HTML/CSS/JS, veritabanı işlemleri, güvenlik ve testlerinden sorumludur.
- Güncel `main` ile başlayın. Görev branch’lerinin isimleri, sayısı ve paket içi sırası geliştiricinin kararıdır. Birbirine bağımlı işler için ekipçe iletişim kurun. Küçük ve anlamlı commit’ler; pull request, ekip incelemesi ve yeşil Actions sonrası merge.
- Python 3.14, Flask `create_app`, Blueprint, mevcut Jinja altyapısı, HTML/CSS/JS, SQLite, pytest/pytest-cov, Ruff, mypy strict ve Docker korunur. Yalnız GET/POST; GET veri değiştirmez. POST CSRF, parametreli SQL, sunucu tarafı doğrulama ve güncel rol/yetki kontrolleri zorunludur.
- `schema.sql`, ortak API/fonksiyon imzaları, route sözleşmesi, bağımlılıklar ve ortak dosyalar haberleşmeden değiştirilmez. `ders_notlari/`, `.env`, `.venv`, gerçek veritabanları ve yerel raporlar Git’e eklenmez.
- GitHub Projects üzerinden planlanan görevleri takip edin. Issues yalnızca gerçek hata, eksiklik veya sonradan ortaya çıkan geliştirme ihtiyacı için açılır; her FG için ayrı Issue zorunlu değildir.
- Tamamlanma ölçütü: iş kuralları ve ekranlar, olumlu/olumsuz/sınır/entegrasyon testleri (geçici bağımsız DB), mevcut 138 altyapı testinin davranışlarını koruyan regresyon, satır/dal kapsamı, pip check, Ruff check/format, mypy strict, Docker doğrulaması, mobil görünüm, dokümantasyon, PR incelemesi ve Actions başarısı.

## Ortak ekip kararları

Teknik belgede açık kalan kararlar arasında başvuru onay modeli (mevcut sözleşme yönetici onayı varsayar), üniversite e-postası, e-posta ve öğrencilik doğrulaması, parola sıfırlama/değiştirme, QR kamera JS kütüphanesi ve minimum coverage eşiği bulunur.

Issue #10 kapsamında Jinja, SQLite, ortak güvenlik ve QR kamera gereksinimi
korunur. Docker dağıtım ve doğrulamada kullanılabilir. Ortak kalite iş akışı
mevcut G1 Playwright senaryolarını çalıştırır. G2 etkinlik iş kuralları ve G3
başvuru, QR/kamera, yoklama ve öneri görevleri kendi sahiplerinde kalır.

## Görev paketleri

### G1 — Elif SAKA

**Alan:** Kullanıcı, kulüp, etkinlik görüntüleme ve yönetim paneli.

#### Fonksiyonel gereksinimler

- FG-01: Öğrenci kendi hesabını oluşturabilir.
- FG-02: Kullanıcı giriş ve çıkış yapabilir.
- FG-03: Öğrenci ve yönetici rolleri ayrılır.
- FG-04: Öğrenci numarası zorunlu ve benzersizdir.
- FG-05: Yayınlanmış etkinlikler listelenir.
- FG-06: Etkinlikler kategoriye göre filtrelenir.
- FG-07: Etkinlik ayrıntıları görüntülenir.
- FG-14: Öğrenci kulüpleri ve kulüp etkinlikleri görüntülenir.
- FG-15: Yönetici kulüp ekler, düzenler ve güvenli biçimde siler.
- FG-24: Yönetici öğrenciye etkinlik sorumlusu yetkisi verir.
- FG-25: Yönetici etkinlik sorumlusu yetkisini kaldırır.
- FG-42: Yönetim panelinde sistem istatistikleri görüntülenir.

#### Yapılacak işler

- Öğrenci kaydı: zorunlu alanlar, e-posta normalizasyonu, benzersiz öğrenci numarası ve e-posta, parola özeti. Giriş/çıkış, oturumu girişte yenileme ve çıkışta temizleme.
- Ortak kimlik ve yetki yardımcıları: anonim/öğrenci/yönetici/genel sorumlu kontrolleri; değişebilir yetkileri güncel veritabanından oku. G2 ve G3 ile ortak imzaları erken belirle.
- Yayınlanmış etkinlik listesi, kategori filtresi ve detayları; G2 arşiv kurallarını ve G3 kontenjan/başvuru sözleşmesini kullan. Kulüp listesi ve detayında geçmiş/yaklaşan etkinlikleri göster.
- Yönetici kulüp ekleme, düzenleme ve güvenli silme; ilişkili geçmişi koru.
- Yönetici paneli: öğrenci listesi, genel sorumlu yetkisi verme/kaldırma, diğer yönetici ekranlarına bağlantılar; etkinlik, kategori, kullanıcı, kulüp, başvuru, onaylı katılım, yoklama ve öneri istatistikleri.
- Ana sayfa, ortak base.html, CSS, role göre navigasyon, mobil görünüm ve işlem mesajları. Diğer geliştiricilerle ortak görünüm sözleşmesini paylaş.

G1 planlama notu: B5 (feature/yonetici-istatistikleri), istatistik ve ortak
arayüzün yanı sıra önceki E1 entegrasyon ve E2 son kalite kontrol görevlerini
kapsayan son planlı geliştirme branch'idir. Bu kontroller C13 ve C14 olarak
B5 içinde yürütülür. Gerektiğinde ileride gerçek bir hata için düzeltme
branch'i açılabilir. G1, G2 ve G3 görev sahipliği korunur.

#### FOG birincil takip sorumluluğu

- FOG-01: Arayüz kullanıcı dostu ve anlaşılırdır.
- FOG-02: Tasarım mobil uyumludur.
- FOG-03: Parolalar güvenli şekilde özetlenerek saklanır.
- FOG-04: Kimlik doğrulama ve yetkilendirme kontrolleri uygulanır.
- FOG-06: Anlaşılır işlem ve hata mesajları gösterilir.
- FOG-13: Kod okunabilir, modüler ve test edilebilirdir.
- FOG-21: Kurulum, çalıştırma ve teknik dokümantasyon bulunur.

#### HTML içerik sayfaları

- `templates/ana_sayfa.html` — Ana sayfa
- `templates/kullanici/giris_kayit.html` — Giriş ve öğrenci kaydı
- `templates/etkinlik/liste.html` — Etkinlik listesi ve geçmiş arşiv
- `templates/etkinlik/detay.html` — Etkinlik detayı
- `templates/kulup/liste.html` — Öğrenci kulüpleri
- `templates/kulup/detay.html` — Kulüp detayı
- `templates/yonetici/panel.html` — Yönetici paneli ve istatistikler
- `templates/yonetici/kulupler.html` — Kulüp yönetimi

#### Veritabanı ve ortak dosya sorumluluğu

Birincil tablolar: `kullanicilar`, `kategoriler`, `kulupler`.

Ortak dosya takip sorumluluğu: `templates/base.html`, `static/css/stil.css`, `guvenlik.py`, `README.md`. Diğer modülleri sözleşmeye göre kullan; dosya sahipliği tek başına değişiklik yetkisi anlamına gelmez.

#### Route sorumluluğu

| Metot | Route |
| --- | --- |
| GET | `/` |
| GET/POST | `/giris` |
| POST | `/kayit` |
| POST | `/cikis` |
| GET | `/etkinlikler` |
| GET | `/etkinlikler/<id>` |
| GET | `/kulupler` |
| GET | `/kulupler/<id>` |
| GET | `/yonetici` |
| GET | `/yonetici/kulupler` |
| POST | `/yonetici/kulupler/ekle` |
| POST | `/yonetici/kulupler/<id>/duzenle` |
| POST | `/yonetici/kulupler/<id>/sil` |
| POST | `/yonetici/kullanicilar/<id>/sorumlu-yap` |
| POST | `/yonetici/kullanicilar/<id>/sorumlu-yetkisini-kaldir` |

#### Test ve kabul senaryoları

- Kayıt: başarı, eksik/boş/geçersiz alan, normalize e-posta ve öğrenci numarası tekrarları, parola sınırları ve özetleme.
- Giriş/çıkış: doğru/yanlış parola, olmayan hesap, session yenileme/temizleme.
- Yetki: anonim, öğrenci, yönetici, yetki verilen/kaldırılan sorumlu; yetkisiz POST.
- Etkinlik: yayın filtresi, kategori boş/geçerli/geçersiz, detay 404, yayınlanmamış kayıt erişimi, arşiv ve kontenjan gösterimi.
- Kulüp: CRUD, benzersizlik ve ilişkili kayıtların korunması.
- İstatistik: boş/dolu veritabanı, doğru sayımlar; CSRF, SQL injection girdileri, HTML kaçışı, form/yönlendirme ve mobil görünüm.

### G2 — Merve Sena DOĞAN

**Alan:** Etkinlik, etkinlik sorumlusu ve onay yönetimi.

#### Fonksiyonel gereksinimler

- FG-16: Yönetici etkinlik oluşturur, düzenler ve güvenli biçimde siler.
- FG-26: Yönetici etkinliğe bir veya birden fazla sorumlu atar.
- FG-27: Yetkili etkinlik sorumlusu yeni etkinlik oluşturur.
- FG-28: Sorumlu yalnızca kendisine atanmış etkinlikleri yönetir.
- FG-29: Sorumlu etkinliği yönetici onayına gönderir.
- FG-30: Yönetici etkinliği onaylar veya reddeder.
- FG-31: Yönetici etkinlik hakkında düzeltme ve geri bildirim verir.
- FG-32: Sorumlu yönetici geri bildirimlerini görüntüler.
- FG-33: Reddedilen/düzeltme istenen etkinlik yeniden onaya gönderilir.
- FG-34: Yayınlanmış etkinlik için değişiklik talebi oluşturulur.
- FG-35: Yönetici etkinlik değişiklik talebini değerlendirir.
- FG-36: Yönetici yayınlanmış etkinliği iptal eder.
- FG-37: Geçmiş etkinlikler arşivlenir ve görüntülenir.
- FG-41: Kabul edilen etkinlik önerisi etkinliğe dönüştürülür.

#### Yapılacak işler

- Yönetici etkinlik ekleme, listeleme, düzenleme ve güvenli taslak silme. Başlık, açıklama, konum, kategori, isteğe bağlı kulüp, pozitif tam sayı kontenjan ve UTC zaman doğrulaması.
- Sorumlu paneli, etkinliğe birden fazla sorumlu atama/kaldırma (yalnız yönetici), yetkili öğrencinin oluşturduğu etkinliğe aynı transaction içinde otomatik öz atama. Genel yetki ve ilgili etkinliğe atamayı birlikte denetle; yeni etkinlikte ön atama aranmaz.
- Taslak, onay bekliyor, onaylandı, reddedildi, düzeltme bekliyor, iptal edildi durumları. Onay, ret, düzeltme, geri bildirim geçmişi ve yeniden gönderim; geçersiz durum geçişlerini engelle.
- Yayınlanmış etkinliğin sorumlu tarafından değiştirilmesi için ayrı talep: tek aktif talep, eski yayını koru, onay/ret/düzeltme/yeniden gönderim; onayda değişiklik ve talebi atomik güncelle.
- Kontenjanı onaylı katılımcı sayısının altına indirme; G3 ile aynı transaction/kilit sözleşmesini kullan. Gerekçeli iptal ve geçmiş veriyi koruma; arşivi bitiş zamanından hesapla, G1 arayüzüne sun.
- G3 tarafından kabul edilen öneriyi yetkili sorumluya sun; en fazla bir kez, öneri bağlantısı ve etkinlik/öz atamayı aynı transaction içinde oluştur; normal yayın onayını uygula.

#### FOG birincil takip sorumluluğu

- FOG-05: Kullanıcı girdileri sunucu tarafında doğrulanır.
- FOG-07: SQL değerleri parametreli sorgularla aktarılır.
- FOG-08: Veritabanı bütünlüğü korunur.
- FOG-14: Kod PEP 8 ve PEP 257 standartlarına uyar.
- FOG-17: Satır ve dal kapsamı ölçülür.
- FOG-18: Statik analiz ve tip kontrolü uygulanır.
- FOG-19: Uygulama Docker ile çalıştırılabilir.

#### HTML içerik sayfaları

- `templates/sorumlu/panel.html` — Etkinlik sorumlusu paneli
- `templates/etkinlik/form.html` — Etkinlik oluşturma ve düzenleme
- `templates/yonetici/etkinlikler.html` — Etkinlik yönetimi

#### Veritabanı ve ortak dosya sorumluluğu

Birincil tablolar: `etkinlikler`, `etkinlik_sorumlulari`, `etkinlik_geri_bildirimleri`, `etkinlik_degisim_talepleri`.

Ortak dosya takip sorumluluğu: `schema.sql`, `veritabani.py`, `zaman.py`, `.github/workflows/kalite.yml`, `Dockerfile`, `compose.yaml`. Diğer modülleri sözleşmeye göre kullan; dosya sahipliği tek başına değişiklik yetkisi anlamına gelmez.

#### Route sorumluluğu

| Metot | Route |
| --- | --- |
| GET | `/sorumlu` |
| GET/POST | `/sorumlu/etkinlikler/yeni` |
| GET/POST | `/sorumlu/etkinlikler/<id>/duzenle` |
| POST | `/sorumlu/etkinlikler/<id>/onaya-gonder` |
| GET/POST | `/sorumlu/etkinlikler/<id>/degisim-talebi` |
| POST | `/sorumlu/degisim-talepleri/<id>/yeniden-gonder` |
| GET/POST | `/sorumlu/oneriler/<id>/etkinlik-olustur` |
| GET | `/yonetici/etkinlikler` |
| GET/POST | `/yonetici/etkinlikler/ekle` |
| GET/POST | `/yonetici/etkinlikler/<id>/duzenle` |
| POST | `/yonetici/etkinlikler/<id>/sil` |
| POST | `/yonetici/etkinlikler/<id>/onayla` |
| POST | `/yonetici/etkinlikler/<id>/reddet` |
| POST | `/yonetici/etkinlikler/<id>/duzeltme-iste` |
| POST | `/yonetici/etkinlikler/<id>/iptal` |
| POST | `/yonetici/etkinlikler/<id>/sorumlu-ata` |
| POST | `/yonetici/etkinlikler/<id>/sorumlu-kaldir` |
| POST | `/yonetici/degisim-talepleri/<id>/onayla` |
| POST | `/yonetici/degisim-talepleri/<id>/reddet` |
| POST | `/yonetici/degisim-talepleri/<id>/duzeltme-iste` |

#### Test ve kabul senaryoları

- Etkinlik oluşturma/düzenleme/silme: geçerli, eksik ve geçersiz alan; kontenjan, tarih ve saat sınırları; geçmiş kayıt koruması.
- Atama: tekli/çoklu/tekrar, otomatik öz atama, genel yetkisi kaldırılmış ve atanmamış sorumlu, yönetici dışı atama.
- Durum geçişleri, onay/ret/düzeltme, geri bildirim geçmişi, yeniden gönderim ve yetkisiz istek.
- Değişiklik: ikinci aktif talep, eski yayının korunması, transaction rollback, kontenjan azaltımı ve eş zamanlı onay.
- İptal, arşiv bitiş sınırı ve öneri dönüşümünde kabul durumu, tekillik, atomiklik ve yetki; CSRF.

### G3 — Sümeyye UYSAL

**Alan:** Katılım, kontenjan, QR, yoklama ve öğrenci önerileri.

#### Fonksiyonel gereksinimler

- FG-08: Öğrenci etkinliğe katılım başvurusu yapabilir.
- FG-09: Öğrenci kendi başvurularını takip edebilir.
- FG-10: Öğrenci kendi katılım başvurusunu iptal edebilir.
- FG-11: Reddedilmiş veya iptal edilmiş başvuru yeniden yapılabilir.
- FG-12: Etkinlik kontenjanı ve onaylı katılımcı sayısı takip edilir.
- FG-13: Kontenjan dolduğunda yeni başvurular engellenir.
- FG-17: Yönetici katılım başvurularını ve katılımcıları yönetir.
- FG-18: Onaylanan katılımcıya benzersiz katılım numarası verilir.
- FG-19: Onaylanan katılımcıya benzersiz QR kod oluşturulur.
- FG-20: Öğrenci kendi katılım numarası ve QR biletini görüntüler.
- FG-21: Katılım numarası veya QR kod ile katılımcı doğrulanır.
- FG-22: Etkinlik devam ederken gerçek yoklama alınır.
- FG-23: Aynı katılımcı için birden fazla yoklama engellenir.
- FG-38: Öğrenci yeni etkinlik önerisi gönderir.
- FG-39: Öğrenci kendi etkinlik önerilerini takip eder.
- FG-40: Yönetici etkinlik önerilerini değerlendirip yanıtlar.

#### Yapılacak işler

- Öğrenci başvurusu, kendi başvurularını/durumunu görüntüleme, iptal ve reddedilmiş/iptal edilmiş başvurunun aynı kayıt üzerinden yeniden yapılması. Yayınlanmamış, iptal edilmiş veya geçmiş etkinliğe uygunsuz başvuruyu engelle.
- Yönetici başvuru ve katılımcı yönetimi, onay/ret; bekleyen başvuru kontenjana dahil değildir. Dolu etkinlikte hem yeni başvuru hem kesinleştirme engellenir. BEGIN IMMEDIATE içinde güncel onaylı sayı/kontenjanı yeniden oku; G2 ile kontenjan değiştirme ve iptal işlemlerini koordine et.
- Onaylı başvuruda benzersiz katılım numarası ve secrets ile tahmin edilemeyen benzersiz QR tokenı oluştur; qrcode ile görsel üret. Kişisel veri içerme, yalnız sahibine göster. Ret/iptalde eski değerleri geçersiz kıl, yeniden onayda yenilerini üret.
- Yönetici veya güncel genel yetkisi olan atanmış sorumlu için katılımcı/yoklama ekranı; kamera okuyucu ve manuel numara alternatifi. Doğru etkinlik, onaylı başvuru ve başlangıç dahil–bitiş hariç zaman kuralı. Tekrarlanan/eş zamanlı yoklamayı önle; zamanı ve yapanı kaydet.
- Öğrenci önerisi oluşturma, kendi önerilerini/durumunu görüntüleme; yönetici listeleme, kabul/ret ve yanıt. Kabul edilmiş, dönüştürülmemiş önerileri G2 ile ortak sözleşme üzerinden sun. Etkinliğe dönüşüm işleminin birincil sahibi G2.

#### FOG birincil takip sorumluluğu

- FOG-09: QR tokenları tahmin edilemez ve benzersizdir.
- FOG-10: QR kod içinde kişisel veri bulunmaz.
- FOG-11: Eş zamanlı başvurularda kontenjan aşımı engellenir.
- FOG-12: Yoklama zamanı sunucu tarafında doğrulanır.
- FOG-15: Otomatik testler bulunur.
- FOG-16: Test veritabanları gerçek veritabanından bağımsızdır.
- FOG-20: Veritabanı Docker named volume ile kalıcıdır.

#### HTML içerik sayfaları

- `templates/katilim/basvurularim.html` — Başvurular ve QR bileti
- `templates/oneri/onerilerim.html` — Öğrenci önerileri
- `templates/katilim/katilimcilar.html` — Katılımcılar ve yoklama
- `templates/yonetici/basvurular.html` — Başvuru yönetimi
- `templates/yonetici/oneriler.html` — Öneri yönetimi

#### Veritabanı ve ortak dosya sorumluluğu

Birincil tablolar: `katilim_basvurulari`, `etkinlik_onerileri`.

Ortak dosya takip sorumluluğu: `tests/conftest.py`, `pytest.ini`, ortak test/entegrasyon takibi. Diğer modülleri sözleşmeye göre kullan; dosya sahipliği tek başına değişiklik yetkisi anlamına gelmez.

#### Route sorumluluğu

| Metot | Route |
| --- | --- |
| POST | `/etkinlikler/<id>/basvur` |
| GET | `/basvurularim` |
| POST | `/basvurularim/<id>/iptal` |
| GET | `/basvurularim/<id>/qr` |
| GET | `/onerilerim` |
| POST | `/oneriler/yeni` |
| GET | `/sorumlu/etkinlikler/<id>/katilimcilar` |
| POST | `/sorumlu/etkinlikler/<id>/yoklama` |
| GET | `/yonetici/basvurular` |
| POST | `/yonetici/basvurular/<id>/onayla` |
| POST | `/yonetici/basvurular/<id>/reddet` |
| GET | `/yonetici/etkinlikler/<id>/katilimcilar` |
| POST | `/yonetici/etkinlikler/<id>/yoklama` |
| GET | `/yonetici/oneriler` |
| POST | `/yonetici/oneriler/<id>/kabul-et` |
| POST | `/yonetici/oneriler/<id>/reddet` |

#### Test ve kabul senaryoları

- Başvuru: başarı, uygunsuz etkinlik, mükerrer başvuru, sahiplik, iptal ve yeniden başvuru.
- Kontenjan: boş/son yer/dolu; eş zamanlı yeni başvuru ve onay; dolu etkinlikte kesinleştirme reddi; G2 kontenjan değişikliği ile yarış.
- QR/numara: benzersizlik, geçerli/geçersiz değer, kişisel veri içermeme, sahiplik, eski tokenın reddi, yeniden onayda yenilenme.
- Yoklama: yanlış etkinlik, yetkisiz/atanmamış/yetkisi kaldırılmış sorumlu, geçersiz başvuru, başlangıç öncesi/anı ve bitiş öncesi/anı/sonrası; ikinci ve eş zamanlı yoklama.
- Öneri: başarı/eksik alan, sahiplik, kabul/ret/yanıt, yetkisiz erişim; G2 dönüşüm entegrasyonu.
- CSRF ve SQL injection girdileri; fiziksel kamera okutma, izin ve manuel alternatif tarayıcıda ayrıca test edilir.

## Modüller arası entegrasyon

| Sağlayan | Kullanan | Ortak sözleşme |
| --- | --- | --- |
| G1 | G2, G3 | Oturum, güncel rol ve genel sorumlu yetkisi |
| G2 | G1, G3 | Etkinlik bilgisi, yayın durumu ve zamanları |
| G2 | G1 | Arşiv sorgulama kuralları |
| G2 | G3 | Etkinlik bazlı sorumlu ataması |
| G3 | G1, G2 | Onaylı katılımcı sayısı ve kalan kontenjan |
| G3 | G2 | Kabul edilen ve henüz dönüştürülmemiş öneriler |
| G2 | G3 | Öneri dönüşümünün atomik sonucu |
| G2, G3 | G1 | Yönetim paneli istatistik verileri |

Ortak yardımcıların isimleri, parametreleri ve dönüş değerleri ekipçe erkenden kararlaştırılır. G1 yetki yardımcıları öncelikli entegrasyon bağımlılığıdır; diğer geliştiriciler bağımsız SQL/servis/form ve test çalışmalarına başlayabilir. G1 arşiv arayüzünü, G2 arşiv kurallarını sağlar. G3 başvuru/yoklama ekranını, G1 ve G2 ilgili ekranların bağlantılarını sağlar.

Ortak entegrasyon senaryoları: kayıt → giriş → etkinlik oluşturma ve onay → listeleme → başvuru ve onay → QR/yoklama; etkinlik değişikliği → kontenjan güvenliği; iptal → QR geçerliliği; yetki kaldırma → sorumlu işlemlerinin reddi; öneri → kabul → tek seferlik dönüşüm → yayın onayı. İptal sonrası ve yoklaması alınmış başvurunun iptal koşulları ekipçe netleştirilir; mevcut kayıt ve yoklama geçmişi kontrolsüz silinmez.

`app.py`, `moduller/__init__.py`, `requirements.txt`, `config.py`, `docs/ortak_sistem_tasarimi.md` ortak koordinasyonla değiştirilir. Herkes kendi modülünü coverage ve mypy kapsamına dahil eder. Son entegrasyon ve proje teslimi üç kişinin ortak sorumluluğudur.

## Kapsam doğrulaması

- 42/42 FG — her biri tek birincil sahip.
- 21/21 FOG — her biri tek birincil takip sorumlusu.
- 16/16 içerik sayfası — her biri tek birincil sahip; `base.html` bu sayıya dahil değildir.
- 9/9 veritabanı tablosu — her biri tek birincil sahip.
- 58 / 58 planlanan HTTP metot + route çifti — tamamı dağıtılmıştır.
- Yeni kapsam eklenmemiştir; açık kararlar ve ortak entegrasyon görevleri ayrıca belirtilmiştir.
