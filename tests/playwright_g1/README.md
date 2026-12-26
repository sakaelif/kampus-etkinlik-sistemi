# G1 etkinlik görüntüleme kabul testleri

Bu dizindeki koşucu pytest'ten bağımsızdır. Projenin normal pytest çalıştırması Playwright kurulumu gerektirmez.

Proje kökünden, Flask bağımlılıklarının kurulu olduğu Python ortamıyla çalıştırın.
Playwright aynı ortamda kuruluysa `--browser-python` seçeneğine gerek yoktur.

```powershell
.\.venv\Scripts\python.exe tests/playwright_g1/yerel_kontrol.py --output C:\Temp\b3-kabul --channel msedge
```

Linux örneği (varsayılan Playwright Chromium):

```bash
.venv/bin/python tests/playwright_g1/yerel_kontrol.py --output /tmp/b3-kabul
```

Çıktı için repo dışında yeni bir dizin verin. Playwright ayrı bir Python ortamında mevcutsa `--browser-python` ile o yorumlayıcının yolunu belirtin. Chromium için ilgili tarayıcının önceden kurulmuş olması gerekir; mevcut Edge kullanılıyorsa `--channel msedge` seçin.

Koşucu her senaryo için geçici SQLite dosyası ve yerel Flask sunucusu oluşturur. Normal, boş, yalnız gizli yayın ve HTML kaçışı senaryolarında gerçek form ve assertion kullanılır. Normal senaryo 1366, 768, 375 ve 320 px genişliklerde çalışır. Çalışma sonu SQLite dökümü karşılaştırılır. Ekran görüntüleri ve loglar sadece belirtilen çıktı dizininde oluşur.

`b3_kabul.py` alt koşucusunu doğrudan yalnız izole test sunucusu için kullanın. `ornek_veri.py` sahte veri hazırlayıcısıdır. Gerçek uygulama veya mevcut veri içeren container için çalıştırılmamalıdır.

Sürümü sabitlenmiş test bağımlılığını proje kökünden
`python -m pip install -r requirements-playwright.txt` ile kurun. Chromium
için `python -m playwright install chromium` çalıştırın. GitHub Actions
Linux üzerinde tarayıcı sistem paketlerini `--with-deps` ile kurar ve B3,
B4, B5 koşucularını runner'ın geçici dizininde çalıştırır. Bir koşucu
başarısız olursa kalite işi başarısız olur.

## B4 kulüp yönetimi kabulü

Projeye ait Python ortamıyla, repo dışında yeni bir çıktı dizini belirterek çalıştırın.

```powershell
.\.venv\Scripts\python.exe tests/playwright_g1/b4_yerel_kontrol.py --output C:\Temp\b4-kabul --channel msedge
```

```bash
.venv/bin/python tests/playwright_g1/b4_yerel_kontrol.py --output /tmp/b4-kabul
```

Playwright ayrı bir ortamdaysa `--browser-python` ile yorumlayıcıyı belirtin.
Koşucu geçici SQLite veritabanı, örnek kullanıcılar ve yerel HTTP sunucusu kurar.
1366, 768, 375 ve 320 px genişliklerde öğrenci görünümü, yönetici erişimi,
ekleme, tekrar eden ad, required alanlar, düzenleme, onaylı silme ve ilişkili
kulübün korunması gerçek form etkileşimleriyle doğrulanır. Her genişlikte
ekran görüntüleri alınır; sonuçta SQLite bütünlüğü ve başlangıç dökümü karşılaştırılır.
`b4_kabul.py` yalnız izole test sunucusuna karşı doğrudan çalıştırılmalıdır.

## B5 kayıt, yetki ve istatistik kabulü

```powershell
.\.venv\Scripts\python.exe tests/playwright_g1/b5_yerel_kontrol.py --output C:\Temp\b5-kabul --channel msedge
```

```bash
.venv/bin/python tests/playwright_g1/b5_yerel_kontrol.py --output /tmp/b5-kabul
```

Koşucu dört ekran genişliğinde ayrı öğrenci ve yönetici tarayıcı bağlamları
kullanır. Geçerli ve hatalı kayıt, iki benzersizlik ihlali, yanlış parola,
yanlış giriş türü, çıkış, yetki verme/kaldırma, yetkisiz POST ve istatistikler
gerçek form etkileşimleriyle doğrulanır. Başlangıç kayıtları korunur; dört
yeni öğrenci kaydı ve parola özetleri ayrıca SQLite üzerinden denetlenir.
B5 ayrıca eksik ve yanlış CSRF tokenıyla çıkış denemelerini, oturumun
korunmasını ve geçerli çıkışı doğrular.
B3 ve B4 koşucuları kendi geçici verileriyle bağımsız çalıştırılmalıdır.
