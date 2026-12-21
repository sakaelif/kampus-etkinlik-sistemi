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

Ortak Playwright bağımlılığı ve GitHub Actions kurulumu ekip onayıyla yapılacaktır.
