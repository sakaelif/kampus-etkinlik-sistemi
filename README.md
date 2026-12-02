# Kampüs Etkinlik Sistemi

Kampüs Etkinlik Sistemi, üniversite öğrencilerinin kampüs etkinliklerini takip
edebilmesi, etkinliklere katılım başvurusu yapabilmesi ve öğrenci kulüplerinin
faaliyetlerini yönetebilmesi için geliştirilecek web tabanlı bir platformdur.

Bu depo şu anda iki geliştiricinin birlikte kullanacağı **başlangıç
altyapısını** içerir. Aşağıda planlanan özelliklerin hiçbiri henüz
uygulanmamıştır.

## Planlanan temel özellikler

- Öğrenci ve yönetici kullanıcı giriş sistemi
- Kullanıcı yetkilendirme işlemleri
- Etkinliklerin listelenmesi
- Etkinliklerin kategorilere göre filtrelenmesi
- Etkinlik detaylarının görüntülenmesi
- Etkinliklere katılım başvurusu yapılması
- Katılım başvurularının iptal edilmesi
- Etkinlik kontenjanı ve katılımcı sayısının takibi
- Öğrenci kulüplerinin ve kulüp faaliyetlerinin görüntülenmesi
- Yönetici paneli üzerinden etkinliklerin eklenmesi, düzenlenmesi ve silinmesi
- Yönetici paneli üzerinden kulüplerin eklenmesi, düzenlenmesi ve silinmesi
- Etkinlik katılımcılarının ve başvuruların yönetilmesi
- Etkinlik, kategori, başvuru ve katılımcı istatistiklerinin görüntülenmesi

## Teknolojiler

- Python 3.10 veya üstü
- Flask ve Jinja
- SQLite (`sqlite3`)
- HTML ve CSS
- pytest ve pytest-cov
- Ruff ve mypy

## Kurulum

Windows PowerShell üzerinde:

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

macOS veya Linux üzerinde:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
```

## Uygulamayı çalıştırma

Sanal ortam etkinken:

```powershell
python -m flask --app app run --debug
```

Ardından `http://127.0.0.1:5000/` adresi tarayıcıda açılır. Bu komut Flask'ın
geliştirme sunucusunu başlatır; üretim ortamı için tasarlanmamıştır.

## Test ve kalite kontrolleri

```powershell
python -m pytest -v
python -m pytest --cov=app --cov=veritabani --cov-branch --cov-report=term-missing
python -m ruff check .
python -m ruff format --check .
python -m mypy
```

Veritabanı testi pytest'in `tmp_path` dizininde yeni bir SQLite dosyası
oluşturur. Bu nedenle testler `kampus.db` dosyasına veya gerçek uygulama
verilerine dokunmaz.

## Önerilen ortak veritabanı taslağı

Aşağıdaki tasarım bir sonraki geliştirme aşamaları için öneridir. Tablolar bu
altyapı aşamasında bilerek oluşturulmamıştır.

| Tablo | Temel alanlar | İlişkiler ve kurallar |
| --- | --- | --- |
| `kullanicilar` | `id`, `ad_soyad`, `eposta`, `parola_ozeti`, `rol` | `eposta` benzersiz; rol öğrenci veya yönetici |
| `kategoriler` | `id`, `ad` | `ad` benzersiz |
| `kulupler` | `id`, `ad`, `aciklama` | Kulüp adı benzersiz olabilir |
| `etkinlikler` | `id`, `baslik`, `aciklama`, `tarih`, `konum`, `kontenjan`, `kategori_id`, `kulup_id` | Kategoriye ve düzenleyen kulübe yabancı anahtar |
| `katilim_basvurulari` | `id`, `kullanici_id`, `etkinlik_id`, `durum`, `basvuru_tarihi` | Kullanıcı-etkinlik çifti benzersiz olmalı |

Önerilen ilişkiler: bir kategori ve bir kulüp birden çok etkinliğe sahip
olabilir; bir kullanıcı birden çok etkinliğe başvurabilir; bir etkinliğin de
birden çok başvurusu olabilir. Katılımcı sayısı, onaylı başvurulardan sorguyla
hesaplanabilir. Böylece aynı bilgi iki yerde tutulup tutarsız hâle gelmez.

Her SQLite bağlantısında yabancı anahtar denetimi açılır. Tablo komutları
uygulanırken değişikliklerin `commit` edilmesi ve kullanıcı girdilerinin SQL
metnine eklenmeyip `?` yer tutucularıyla parametre olarak verilmesi gerekir.

## Proje yapısı

```text
kampus-etkinlik-sistemi/
|-- app.py
|-- veritabani.py
|-- templates/
|   |-- base.html
|   `-- ana_sayfa.html
|-- static/
|   `-- stil.css
|-- tests/
|   |-- test_app.py
|   `-- test_veritabani.py
|-- mypy.ini
|-- pytest.ini
|-- requirements.txt
|-- ruff.toml
`-- README.md
```

`ders_notlari/`, `.venv/`, yerel SQLite dosyaları, önbellekler ve gizli ortam
dosyaları `.gitignore` ile Git takibinin dışında tutulur.
