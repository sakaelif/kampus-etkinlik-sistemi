# Kampüs Etkinlik Sistemi

Üniversite öğrencilerinin kampüs etkinliklerini, kulüpleri ve katılım
başvurularını tek noktadan takip edebilmesi için geliştirilen Flask tabanlı web
uygulamasıdır. Şu anda yalnız ortak uygulama, güvenlik, veritabanı, test,
Docker ve kalite altyapısı tamamlanmıştır; aşağıdaki işlevler planlanmıştır.

## Planlanan temel özellikler

- Öğrenci kaydı ile öğrenci ve yönetici giriş/çıkış işlemleri
- Rol, kullanıcı yetkilendirmesi ve etkinlik bazlı sorumlu atamaları
- Etkinliklerin listelenmesi, kategoriye göre filtrelenmesi ve ayrıntılarının
  görüntülenmesi
- Etkinlik oluşturma, yönetici onayı, geri bildirim ve değişiklik talepleri
- Etkinliklere katılım başvurusu yapılması, başvurunun iptal edilmesi ve yeniden
  başvuru
- Etkinlik kontenjanı ve onaylı katılımcı sayısının güvenli takibi
- Benzersiz katılım numarası, QR kod ve etkinlik süresinde yoklama
- Öğrenci kulüplerinin, kulüp faaliyetlerinin ve etkinliklerinin görüntülenmesi
- Yönetici panelinden etkinliklerin eklenmesi, düzenlenmesi ve silinmesi
- Yönetici panelinden kulüplerin eklenmesi, düzenlenmesi ve silinmesi
- Etkinlik katılımcılarının ve katılım başvurularının yönetilmesi
- Öğrenci etkinlik önerileri ve yönetici değerlendirmesi
- Etkinlik, kategori, başvuru, katılımcı, kullanıcı, kulüp, yoklama ve öneri
  istatistiklerinin görüntülenmesi
- Mobil uyumlu 16 içerik sayfası

Bu özellikler henüz geliştirilmemiştir. Ayrıntılı kurallar, veri modeli ve
planlanan route'lar için [ortak sistem tasarımına](docs/ortak_sistem_tasarimi.md)
bakın.

## Teknolojiler ve tamamlanan altyapı

Python 3.14, Flask, Jinja, SQLite, HTML, CSS, JavaScript, Werkzeug, qrcode,
pytest, pytest-cov, Ruff, mypy, Docker, Waitress ve GitHub Actions kullanılır.
Tamamlanan altyapı şunlardır:

- `create_app()` uygulama fabrikası, Blueprint paketi ve ortak şablon
- Her uygulama oluşturuluşunda yeniden okunan ortam yapılandırması
- Oturum ayarları, genel CSRF koruması ve güvenli parola özeti
- Dokuz tabloluk, yedi başlangıç kategorili SQLite şeması
- Atomik ve tekrar çalıştırılabilir veritabanı başlatma komutu
- Doğrulamalı, gizli parola girdili ilk yönetici oluşturma komutu
- UTC/Türkiye saati yardımcıları ve `tzdata` desteği
- Bağımsız geçici veritabanları kullanan pytest altyapısı
- Root olmayan kullanıcı, named volume, Compose ve Waitress yapılandırması
- Yerel kalite komutları ve GitHub Actions iş akışı

## Proje yapısı

```text
├── .github/workflows/kalite.yml
├── docs/ortak_sistem_tasarimi.md
├── moduller/
├── static/css/ ve static/js/
├── templates/
├── tests/
│   ├── conftest.py
│   ├── test_app.py
│   ├── test_config.py
│   ├── test_guvenlik.py
│   ├── test_veritabani.py
│   ├── test_yonetici.py
│   └── test_zaman.py
├── app.py
├── config.py
├── guvenlik.py
├── veritabani.py
├── zaman.py
├── schema.sql
├── Dockerfile
├── compose.yaml
└── requirements.txt
```

## Yerel geliştirme kurulumu

Python 3.14 gereklidir. Windows PowerShell:

```powershell
py -3.14 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
Copy-Item .env.example .env
python -c "import secrets; print(secrets.token_urlsafe(48))"
```

Linux/macOS:

```bash
python3.14 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
cp .env.example .env
python -c "import secrets; print(secrets.token_urlsafe(48))"
```

Son komutun çıktısını `.env` içindeki `SECRET_KEY` yer tutucusunun yerine
yazın. Development dahil hiçbir ortam bilinen veya boş anahtarla başlamaz.
Production anahtarı en az 32 karakter olmalıdır; uzunluk tek başına yeterli
rastgelelik garantisi olmadığı için anahtarı belirtilen `secrets` komutuyla
üretin.
`.env` Git ve Docker imajı dışında kalır. Desteklenen `APP_ENV` değerleri
`development`, `testing` ve `production` değerleridir; `VERITABANI` SQLite
yolunu, `TIMEZONE` ise `Europe/Istanbul` değerini taşır.

Veritabanını oluşturun, ilk yöneticiyi ekleyin ve development sunucusunu açın:

```powershell
python -m flask --app app init-db
python -m flask --app app yonetici-olustur
python -m flask --app app run --debug
```

Ana sayfa `http://127.0.0.1:5000/` adresindedir. Flask development sunucusu
üretimde kullanılmaz.

## Tarih-saat ve şema geçişi

Kullanıcı girdileri `Europe/Istanbul` yerel saati kabul edilir; uygulama bunları
UTC'ye çevirir. Veritabanındaki bütün zamanlar `YYYY-MM-DDTHH:MM:SSZ` biçiminde
saklanır ve gösterimde Türkiye saatine dönüştürülür. `zaman.py` tam takvim ve
zaman dilimi doğrulamasını, SQLite ise yapısal biçim kontrollerini yapar.

`CREATE TABLE IF NOT EXISTS` mevcut tabloları yeni CHECK kısıtlarına otomatik
olarak taşımaz. Eski bir geliştirme veritabanı için önce yedek alınmalı, ayrı
migration SQL'i geçici bir kopyada denenmeli ve gerçek veriye ancak kullanıcı
onayıyla uygulanmalıdır. Bu projede henüz migration framework yoktur; gerçek
veritabanını silmek veya sıfırlamak güvenli bir güncelleme yöntemi değildir.

## Docker ile development ve production

`.env` hazırlandıktan sonra Compose development ortamı:

```powershell
docker compose config --quiet
docker compose build
docker compose run --rm uygulama python -m flask --app app init-db
docker compose run --rm uygulama python -m flask --app app yonetici-olustur
docker compose up
```

Port doluysa örneğin PowerShell'de `$env:KAMPUS_PORT='5057'` kullanın. Compose
kaynak dosyalarını salt okunur bağlar; SQLite verisini `kampus_verisi` named
volume'ünde tutar. `docker compose stop`, `docker compose down` ve sonrasındaki
`docker compose up --build` volume'ü korur. `docker compose down -v` veriyi
sildiği için gerçek proje verisinde kullanılmamalıdır. Testler gerçek volume
yerine geçici veritabanları kullanır:

```powershell
docker compose run --rm uygulama python -m pytest -v
```

Dockerfile'ın varsayılan production komutu root olmayan kullanıcıyla Waitress
çalıştırır. Compose development komutu bu varsayılanı Flask debug sunucusuyla
değiştirir. Production imajını Compose bind mount'ları olmadan çalıştırın:

```powershell
docker build -t kampus-etkinlik-sistemi .
$env:SECRET_KEY = python -c "import secrets; print(secrets.token_urlsafe(48))"
docker run --rm -p 127.0.0.1:8000:5000 -e APP_ENV=production `
  --env SECRET_KEY -e VERITABANI=/app/data/kampus.db `
  -v kampus_verisi:/app/data kampus-etkinlik-sistemi
```

Anahtar bu örnekte yalnız geçerli PowerShell sürecinin ortamında tutulur; kaynak
koda veya komut satırı değerine yazılmaz. Eksik, kısa veya örnek `SECRET_KEY`
ile production başlangıcı bilinçli olarak reddedilir. Production oturum çerezi
`Secure` olduğu için gerçek kullanım HTTPS gerektirir; yukarıdaki yerel HTTP
çağrısı yalnız ana sayfa smoke testidir ve güvenli production dağıtımı değildir.
Gerçek `.env`, yerel SQLite dosyaları, `.venv` ve `ders_notlari/` imaja
kopyalanmaz.

## Test ve kalite kontrolleri

Aktif `.venv` içinde:

```powershell
python -m pip check
python -m pytest -v
python -m pytest --cov=app --cov=config --cov=guvenlik --cov=veritabani --cov=moduller --cov=zaman --cov-branch --cov-report=term-missing --cov-report=json
python -m ruff check .
python -m ruff format --check .
python -m mypy
python -m flask --app app routes
```

GitHub Actions, push ve pull request'lerde Python 3.14 ile bağımlılık kurulumu,
`pip check`, pytest, satır/dal kapsamı, Ruff, Ruff format, mypy strict ve Docker
build adımlarını çalıştıracak şekilde yapılandırılmıştır. Uzak iş akışı ancak
commit/push sonrasında gerçekten çalışmış sayılır.

## Ortak geliştirme standartları

- Özellikler Blueprint olarak geliştirilir; yalnız GET ve POST kullanılır.
- Python adları Türkçe ASCII `snake_case`, kullanıcı metinleri doğru Türkçe ve
  bütün metin dosyaları UTF-8 olmalıdır.
- SQL değerleri parametreli sorgularla aktarılır; her POST formunda CSRF bulunur.
- Parolalar açık metin saklanmaz veya loglanmaz; gerçek sırlar commit edilmez.
- Testler `tmp_path` ile gerçek veritabanından bağımsız ve sırasız çalışır.
- Yeni modüller pytest-cov ve mypy strict kapsamına alınır; kalite kuralları
  geçmek amacıyla gevşetilmez.
- `ders_notlari/`, `.venv/`, `.env`, `data/`, SQLite yan dosyaları, önbellekler
  ve coverage raporları Git dışında tutulur.
