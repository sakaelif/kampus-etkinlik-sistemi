"""G1 kayıt, kimlik, yetki ve yönetici istatistikleri tarayıcı kabulü."""

import argparse
import json
from importlib import import_module
from pathlib import Path
from typing import Any

from b3_kabul import ekran_kaydet
from b4_kabul import giris
from ornek_veri import PAROLA


def cikis(page: Any, base: str, expect: Any) -> None:
    """CSRF reddini, geçerli çıkışı ve sonraki erişim sınırını doğrular."""
    for veri in ({}, {"_csrf_token": "gecersiz-test-tokeni"}):
        assert page.request.post(base + "/cikis", form=veri).status == 400
    sayfa = page.goto(base + "/kulupler")
    assert sayfa.status == 200
    expect(page).to_have_url(base + "/kulupler")
    page.get_by_role("button", name="Çıkış yap").click()
    expect(page).to_have_url(base + "/giris")
    page.goto(base + "/kulupler")
    expect(page).to_have_url(base + "/giris")


def kayit_formu(page: Any, base: str, ad: str, no: str, eposta: str) -> int:
    """Gerçek kayıt formuna girişleri yazar ve gönderir."""
    page.goto(base + "/giris?gorunum=kayit")
    page.get_by_label("Ad soyad").fill(ad)
    page.get_by_label("Öğrenci numarası").fill(no)
    page.get_by_label("E-posta").fill(eposta)
    page.get_by_label("Parola", exact=True).fill(PAROLA)
    with page.expect_response(
        lambda r: r.url == base + "/kayit" and r.request.method == "POST"
    ) as yanit:
        page.get_by_role("button", name="Kayıt ol").click()
    return int(yanit.value.status)


def kayitlar(page: Any, base: str, expect: Any, cikti: Path, genislik: int) -> str:
    """Geçerli kayıt, geçersiz alan ve iki benzersizlik ihlalini sınar."""
    eposta = f"b5-{genislik}@example.test"
    no = f"B5-{genislik}"
    page.goto(base + "/")
    ekran_kaydet(page, cikti, genislik, "anonim-ana-sayfa")
    page.keyboard.press("Tab")
    expect(page.locator(".site-basligi")).to_be_focused()
    assert (
        page.evaluate("getComputedStyle(document.activeElement).outlineStyle") != "none"
    )
    kayit_baglantisi = page.get_by_role("link", name="Öğrenci kaydı")
    kayit_baglantisi.focus()
    page.keyboard.press("Enter")
    expect(page).to_have_url(base + "/giris?gorunum=kayit")
    ekran_kaydet(page, cikti, genislik, "kayit")
    assert kayit_formu(page, base, "   ", no, eposta) == 400
    expect(page.get_by_role("alert")).to_contain_text("boş olamaz")
    assert kayit_formu(page, base, f"B5 Öğrenci {genislik}", no, eposta) == 302
    expect(page).to_have_url(base + "/giris")
    expect(
        page.get_by_role("status").filter(has_text="başarıyla oluşturuldu")
    ).to_be_visible()
    assert kayit_formu(page, base, "Tekrar", no + "-2", eposta) == 400
    expect(page.get_by_role("alert")).to_contain_text("kullanımda")
    assert kayit_formu(page, base, "Tekrar", no, "tekrar-" + eposta) == 400
    expect(page.get_by_role("alert")).to_contain_text("kullanımda")
    return eposta


def hatali_girisler(page: Any, base: str, expect: Any, eposta: str) -> None:
    """Yanlış parola ve doğru parolayla yanlış rol seçimini doğrular."""
    page.goto(base + "/giris")
    page.get_by_label("E-posta", exact=True).fill(eposta)
    page.get_by_label("Parola", exact=True).fill("Yanlis-Parola")
    page.get_by_role("button", name="Giriş yap", exact=True).click()
    expect(page.get_by_role("alert")).to_contain_text("geçersiz")
    page.get_by_role("link", name="Yönetici girişi").click()
    page.get_by_label("E-posta", exact=True).fill(eposta)
    page.get_by_label("Parola", exact=True).fill(PAROLA)
    page.get_by_role("button", name="Giriş yap", exact=True).click()
    expect(page.get_by_role("alert")).to_contain_text("geçersiz")
    page.goto(base + "/yonetici")
    expect(page).to_have_url(base + "/giris")


def sayimlari_dogrula(page: Any, expect: Any, toplam: int, sorumlu: int) -> None:
    """Örnek SQLite kayıtlarının gerçek panel sayımlarını doğrular."""
    sayilar = {
        "kullanicilar-toplam": toplam,
        "kullanicilar-ogrenci": toplam - 1,
        "kullanicilar-yonetici": 1,
        "kullanicilar-sorumlu": sorumlu,
        "etkinlikler-toplam": 8,
        "etkinlikler-onaylandi": 3,
        "etkinlikler-aktif": 2,
        "etkinlikler-gecmis": 1,
        "etkinlikler-iptal_edildi": 1,
        "kategoriler-toplam": 7,
        "kulupler-toplam": 2,
        "basvurular-toplam": 3,
        "basvurular-onaylandi": 2,
        "basvurular-beklemede": 1,
        "katilim-onayli": 2,
        "katilim-yoklama": 1,
        "oneriler-toplam": 3,
        "oneriler-kabul_edildi": 1,
        "oneriler-reddedildi": 1,
        "oneriler-beklemede": 1,
    }
    for alan, deger in sayilar.items():
        expect(page.locator(f"#{alan}")).to_have_text(str(deger))


def yetki_akisi(
    admin: Any, ogrenci: Any, base: str, expect: Any, eposta: str, toplam: int
) -> None:
    """Açık öğrenci oturumunda verme/kaldırma ve yetkisiz POST'u doğrular."""
    satir = admin.get_by_role("row").filter(has_text=eposta)
    form = satir.locator("form")
    yol = form.get_attribute("action")
    assert yol is not None
    token = ogrenci.locator(
        'form[action="/cikis"] input[name="_csrf_token"]'
    ).input_value()
    assert ogrenci.request.post(base + yol, form={"_csrf_token": token}).status == 403
    expect(
        ogrenci.get_by_role("link", name="Sorumlu paneli", exact=True)
    ).to_have_count(0)
    form.get_by_role("button").click()
    expect(
        admin.get_by_role("status").filter(has_text="yetkisi verildi")
    ).to_be_visible()
    sayimlari_dogrula(admin, expect, toplam, 1)
    ogrenci.reload()
    ogrenci.get_by_role("link", name="Sorumlu paneli", exact=True).click()
    expect(ogrenci).to_have_url(base + "/sorumlu")
    form.get_by_role("button").click()
    expect(
        admin.get_by_role("status").filter(has_text="yetkisi kaldırıldı")
    ).to_be_visible()
    sayimlari_dogrula(admin, expect, toplam, 0)
    ogrenci.goto(base + "/")
    expect(
        ogrenci.get_by_role("link", name="Sorumlu paneli", exact=True)
    ).to_have_count(0)
    assert ogrenci.goto(base + "/sorumlu").status == 403


def kontrol(browser: Any, base: str, expect: Any, cikti: Path, genislik: int) -> None:
    """Öğrenci ve yönetici oturumlarını ayrı tarayıcı bağlamlarında kullanır."""
    with (
        browser.new_context(viewport={"width": genislik, "height": 900}) as ctx,
        browser.new_context(viewport={"width": genislik, "height": 900}) as admin_ctx,
    ):
        page, admin = ctx.new_page(), admin_ctx.new_page()
        giris(admin, base, expect, "admin@example.test", yonetici_mi=True)
        toplam = int(admin.locator("#kullanicilar-toplam").inner_text())
        sayimlari_dogrula(admin, expect, toplam, 0)
        eposta = kayitlar(page, base, expect, cikti, genislik)
        hatali_girisler(page, base, expect, eposta)
        page.goto(base + "/giris")
        ekran_kaydet(page, cikti, genislik, "giris")
        giris(page, base, expect, eposta)
        ekran_kaydet(page, cikti, genislik, "ogrenci-ana-sayfa")
        assert page.goto(base + "/yonetici").status == 403
        page.goto(base + "/")
        admin.reload()
        sayimlari_dogrula(admin, expect, toplam + 1, 0)
        ekran_kaydet(admin, cikti, genislik, "istatistik-panel")
        yetki_akisi(admin, page, base, expect, eposta, toplam + 1)
        admin.get_by_role("link", name="Kulüp Yönetimi", exact=True).click()
        expect(admin).to_have_url(base + "/yonetici/kulupler")
        admin.goto(base + "/yonetici")
        admin.locator("main").get_by_role("link", name="Etkinlik Yönetimi").click()
        expect(admin).to_have_url(base + "/yonetici/etkinlikler")
        page.goto(base + "/")
        cikis(page, base, expect)
        cikis(admin, base, expect)


def main() -> None:
    """Dört genişlikte bağımsız tarayıcı bağlamları ile kabulü yürütür."""
    parser = argparse.ArgumentParser()
    parser.add_argument("--base-url", required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--channel", default="")
    args = parser.parse_args()
    cikti = args.output.resolve()
    if cikti.is_relative_to(Path(__file__).resolve().parents[2]):
        raise SystemExit("Çıktı repo dışında olmalıdır.")
    cikti.mkdir(parents=True, exist_ok=True)
    api = import_module("playwright.sync_api")
    sonuclar = []
    with api.sync_playwright() as pw:
        browser = pw.chromium.launch(channel=args.channel or None, headless=True)
        for genislik in (1366, 768, 375, 320):
            kontrol(browser, args.base_url, api.expect, cikti, genislik)
            sonuclar.append({"width": genislik, "status": "PASS"})
            print("PASS", genislik, flush=True)
        browser.close()
    (cikti / "sonuc.json").write_text(json.dumps(sonuclar, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
