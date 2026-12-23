"""Kulüp görüntüleme ve yönetim formu için gerçek tarayıcı kabulü."""

import argparse
import json
from importlib import import_module
from pathlib import Path
from typing import Any

from b3_kabul import ekran_kaydet
from ornek_veri import PAROLA


def giris(
    page: Any, base: str, expect: Any, eposta: str, yonetici_mi: bool = False
) -> None:
    """Gerçek giriş formuyla örnek kullanıcı oturumu açar."""
    page.goto(base + "/giris")
    if yonetici_mi:
        page.get_by_role("link", name="Yönetici girişi").click()
    page.get_by_label("E-posta", exact=True).fill(eposta)
    page.get_by_label("Parola", exact=True).fill(PAROLA)
    page.get_by_role("button", name="Giriş yap", exact=True).click()
    expect(page).to_have_url(base + ("/yonetici" if yonetici_mi else "/"))


def ogrenci(page: Any, base: str, expect: Any, cikti: Path, genislik: int) -> None:
    """Öğrenci oturumuyla kulüp ekranlarına erişimi doğrular."""
    page.goto(base + "/kulupler")
    expect(page).to_have_url(base + "/giris")
    giris(page, base, expect, "ogrenci@example.test")
    page.get_by_role("link", name="Kulüpler", exact=True).click()
    expect(page.get_by_role("heading", name="Bilim Kulübü")).to_be_visible()
    ekran_kaydet(page, cikti, genislik, "kulup-liste")
    page.locator('a[href="/kulupler/1"]').click()
    expect(page.locator("h1")).to_have_text("Bilim Kulübü")
    expect(page.locator("main")).to_contain_text("Bilim ve teknoloji topluluğu.")
    expect(page.locator("#etkinlikler-1 + .etkinlik-kartlari")).to_contain_text(
        "Bilim Buluşması"
    )
    expect(page.locator("#etkinlikler-2 + .etkinlik-kartlari")).to_contain_text(
        "Geçmiş Yayın"
    )
    expect(page.locator("main")).not_to_contain_text("Gizli ")
    expect(page.locator("main")).not_to_contain_text("Spor Günü")
    ekran_kaydet(page, cikti, genislik, "kulup-detay")
    page.locator('a[href="/etkinlikler/2"]').click()
    expect(page.locator("h1")).to_have_text("Bilim Buluşması")
    assert page.goto(base + "/yonetici/kulupler").status == 403
    page.goto(base + "/kulupler")
    page.get_by_role("button", name="Çıkış yap").click()


def ekleme(page: Any, expect: Any) -> Any:
    """Kulüp ekleme formunun geçerli ve geçersiz alanlarını doğrular."""
    form = page.locator('form[action="/yonetici/kulupler/ekle"]')
    form.get_by_role("button").click()
    assert form.locator('input[name="ad"]').evaluate("(e) => e.validity.valueMissing")
    form.get_by_label("Kulüp adı").fill("   ")
    form.get_by_label("Açıklama").fill("Örnek açıklama")
    form.get_by_role("button").click()
    expect(page.get_by_role("alert")).to_contain_text("zorunludur")
    form.get_by_label("Kulüp adı").fill("Tarayıcı Kulübü")
    form.get_by_label("Açıklama").fill("Örnek açıklama")
    form.get_by_role("button").click()
    expect(page.get_by_role("status").filter(has_text="Kulüp eklendi.")).to_be_visible()
    kart = page.locator("article").filter(
        has=page.get_by_role("heading", name="Tarayıcı Kulübü")
    )
    expect(kart).to_be_visible()
    form.get_by_label("Kulüp adı").fill("Tarayıcı Kulübü")
    form.get_by_label("Açıklama").fill("Tekrar")
    form.get_by_role("button").click()
    expect(page.get_by_role("alert")).to_contain_text("zaten kayıtlı")
    return kart


def yonetici(page: Any, base: str, expect: Any, cikti: Path, genislik: int) -> None:
    """Yönetici CRUD formları ve silme engelini gerçek etkileşimle doğrular."""
    giris(page, base, expect, "admin@example.test", yonetici_mi=True)
    page.get_by_role("link", name="Kulüp Yönetimi").click()
    ekran_kaydet(page, cikti, genislik, "kulup-yonetim")
    kart = ekleme(page, expect)
    kart.get_by_label("Kulüp adı").fill("Güncel Kulüp")
    kart.get_by_label("Açıklama").fill("Güncel açıklama")
    kart.get_by_role("button", name="Düzenle").click()
    expect(
        page.get_by_role("status").filter(has_text="Kulüp güncellendi.")
    ).to_be_visible()
    kart = page.locator("article").filter(
        has=page.get_by_role("heading", name="Güncel Kulüp")
    )
    expect(kart).to_contain_text("Güncel açıklama")
    kart.get_by_role("button", name="Kulübü sil").click()
    assert kart.get_by_role("checkbox").evaluate("(e) => e.validity.valueMissing")
    kart.get_by_role("checkbox").check()
    kart.get_by_role("button", name="Kulübü sil").click()
    expect(page.get_by_role("status").filter(has_text="Kulüp silindi.")).to_be_visible()
    expect(kart).to_have_count(0)
    bagli = page.locator("article").filter(
        has=page.get_by_role("heading", name="Bilim Kulübü")
    )
    bagli.get_by_role("checkbox").check()
    bagli.get_by_role("button", name="Kulübü sil").click()
    expect(page.get_by_role("alert")).to_contain_text("silinemez")
    expect(bagli).to_be_visible()
    ekran_kaydet(page, cikti, genislik, "silme-engeli")
    page.get_by_role("button", name="Çıkış yap").click()


def main() -> None:
    """Dört ekran genişliğinde gerçek tarayıcı kabulünü çalıştırır."""
    parser = argparse.ArgumentParser()
    parser.add_argument("--base-url", required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--channel", default="")
    args = parser.parse_args()
    cikti = args.output.resolve()
    if cikti.is_relative_to(Path(__file__).resolve().parents[2]):
        raise SystemExit("Çıktı dizini repo dışında olmalıdır.")
    cikti.mkdir(parents=True, exist_ok=True)
    api = import_module("playwright.sync_api")
    sonuclar = []
    with api.sync_playwright() as pw:
        browser = pw.chromium.launch(channel=args.channel or None, headless=True)
        for genislik in (1366, 768, 375, 320):
            with browser.new_context(
                viewport={"width": genislik, "height": 900}
            ) as ctx:
                page = ctx.new_page()
                ogrenci(page, args.base_url, api.expect, cikti, genislik)
                yonetici(page, args.base_url, api.expect, cikti, genislik)
                sonuclar.append({"width": genislik, "status": "PASS"})
                print("PASS", genislik, flush=True)
        browser.close()
    (cikti / "sonuc.json").write_text(json.dumps(sonuclar, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
