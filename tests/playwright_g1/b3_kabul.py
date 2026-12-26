"""G1 ekranlarını gerçek Playwright assertion'larıyla doğrular."""

import argparse
import json
from importlib import import_module
from pathlib import Path
from typing import Any

from ornek_veri import HTML, PAROLA


def ekran_kaydet(page: Any, cikti: Path, genislik: int, ad: str) -> None:
    """Ekran taşmasını doğrular ve yalnız harici çıktı dizinine kaydeder."""
    page.wait_for_load_state("load")
    assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
    page.screenshot(path=str(cikti / f"{genislik}-{ad}.png"), full_page=True)


def giris(page: Any, base: str, expect: Any) -> None:
    """Anonim detay erişimini ve gerçek öğrenci girişini sınar."""
    page.goto(base + "/etkinlikler/2")
    expect(page).to_have_url(base + "/giris")
    page.get_by_label("E-posta", exact=True).fill("ogrenci@example.test")
    page.get_by_label("Parola", exact=True).fill(PAROLA)
    page.get_by_role("button", name="Giriş yap", exact=True).click()
    expect(page).to_have_url(base + "/")
    page.get_by_role("link", name="Etkinlikleri görüntüle").click()
    expect(page).to_have_url(base + "/etkinlikler")


def aktif_detay(page: Any, base: str, expect: Any, cikti: Path, genislik: int) -> None:
    """Aktif liste, gerçek kategori formu ve dolu detay kartını kontrol eder."""
    kartlar = page.locator(".yayin-karti")
    expect(kartlar.locator("h2")).to_have_text(["Bilim Buluşması", "Spor Günü"])
    expect(page.locator("main")).not_to_contain_text("Gizli ")
    expect(page.locator("main")).to_contain_text("Yer var")
    ekran_kaydet(page, cikti, genislik, "aktif")
    page.get_by_label("Kategori", exact=True).select_option("1")
    page.get_by_role("button", name="Filtrele").click()
    expect(kartlar.locator("h2")).to_have_text(["Bilim Buluşması"])
    page.get_by_role("link", name="Etkinlik detayını görüntüle").click()
    expect(page).to_have_url(base + "/etkinlikler/2")
    expect(page.locator("h1")).to_have_text("Bilim Buluşması")
    for metin in (
        "Teknoloji",
        "Kampüste bir araya geliyoruz.",
        "Merkez Salon",
        "14:00",
        "16:00",
        "Toplam kontenjan",
        "Onaylı katılımcı",
        "Kalan kontenjan",
        "Dolu",
    ):
        expect(page.locator("main")).to_contain_text(metin)
    expect(page.locator("main dd")).to_have_text(
        [
            "Bu etkinlik bir kulübe bağlı değil.",
            "Merkez Salon",
            page.locator("main time").nth(0).inner_text(),
            page.locator("main time").nth(1).inner_text(),
            "1",
            "1",
            "0",
            "Dolu",
        ]
    )
    ekran_kaydet(page, cikti, genislik, "detay")


def arsiv_detay(page: Any, expect: Any, cikti: Path, genislik: int) -> None:
    """Arşiv kartı ve detayda geçmiş durumunu, tarihsel boş yeri doğrular."""
    page.get_by_role("link", name="Etkinlik listesine dön").click()
    page.get_by_role("link", name="Arşiv", exact=True).click()
    expect(page.locator(".yayin-karti h2")).to_have_text(["Geçmiş Yayın"])
    expect(page.locator("main")).to_contain_text("Etkinlik sona erdi.")
    expect(page.locator("main")).not_to_contain_text("Yer var")
    expect(page.locator(".yayin-karti dd").last).to_have_text("Etkinlik sona erdi.")
    ekran_kaydet(page, cikti, genislik, "arsiv")
    page.get_by_role("link", name="Etkinlik detayını görüntüle").click()
    expect(page.get_by_text("Geçmiş etkinlik", exact=True)).to_be_visible()
    expect(page.locator("main dd").last).to_have_text("Etkinlik sona erdi.")
    expect(page.locator("main")).not_to_contain_text("Yer var")
    expect(page.locator("main dd").nth(6)).to_have_text("30")
    ekran_kaydet(page, cikti, genislik, "gecmis-detay")
    page.get_by_role("link", name="Arşive dön").click()


def bos_hata_cikis(
    page: Any, base: str, expect: Any, cikti: Path, genislik: int
) -> None:
    """Boş filtreler, 400/404 ve çıkış sonrası erişim sınırını kontrol eder."""
    page.get_by_label("Kategori", exact=True).select_option("2")
    page.get_by_role("button", name="Filtrele").click()
    expect(
        page.get_by_text("Bu kategoride arşivlenmiş etkinlik bulunmuyor.")
    ).to_be_visible()
    ekran_kaydet(page, cikti, genislik, "bos-arsiv")
    page.goto(base + "/etkinlikler?kategori=2")
    expect(
        page.get_by_text("Bu kategoride yayınlanmış etkinlik bulunmuyor.")
    ).to_be_visible()
    ekran_kaydet(page, cikti, genislik, "bos-aktif")
    for yol in ("/etkinlikler?kategori=999999", "/etkinlikler/arsiv?kategori=999999"):
        assert page.goto(base + yol).status == 400
        expect(page.get_by_role("alert")).to_have_text("Geçerli bir kategori seçin.")
    ekran_kaydet(page, cikti, genislik, "hata")
    assert page.goto(base + "/etkinlikler/4").status == 404
    assert page.goto(base + "/etkinlikler/999999").status == 404
    page.goto(base + "/etkinlikler")
    page.get_by_role("button", name="Çıkış yap").click()
    page.goto(base + "/etkinlikler/arsiv")
    expect(page).to_have_url(base + "/giris")


def kontrol(
    page: Any, base: str, expect: Any, cikti: Path, genislik: int, mod: str
) -> None:
    """İzole veri senaryolarını gerçek tarayıcıda doğrular."""
    giris(page, base, expect)
    if mod in ("bos", "gizli"):
        expect(page.locator(".yayin-karti")).to_have_count(0)
        expect(
            page.get_by_text("Henüz yayınlanmış etkinlik bulunmuyor.")
        ).to_be_visible()
        page.get_by_role("link", name="Arşiv", exact=True).click()
        expect(page.get_by_text("Arşivde henüz etkinlik yok.")).to_be_visible()
    elif mod == "html":
        page.get_by_role("link", name="Etkinlik detayını görüntüle").click()
        expect(page.locator("h1")).to_have_text(HTML)
        assert page.evaluate("window.b3ScriptRan === undefined")
    else:
        aktif_detay(page, base, expect, cikti, genislik)
        arsiv_detay(page, expect, cikti, genislik)
        bos_hata_cikis(page, base, expect, cikti, genislik)


def main() -> None:
    """Yalnız izole sunucu koşucusu çağırdığında Playwright'ı yükler."""
    parser = argparse.ArgumentParser()
    parser.add_argument("--base-url", required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument(
        "--mode", choices=["normal", "bos", "gizli", "html"], default="normal"
    )
    parser.add_argument("--channel", default="")
    args = parser.parse_args()
    cikti = args.output.resolve()
    if cikti.is_relative_to(Path(__file__).resolve().parents[2]):
        raise SystemExit("Çıktı dizini repo dışında olmalıdır.")
    cikti.mkdir(parents=True, exist_ok=True)
    pw_api = import_module("playwright.sync_api")
    with pw_api.sync_playwright() as pw:
        browser = pw.chromium.launch(channel=args.channel or None, headless=True)
        sonuclar = []
        for genislik in [1366, 768, 375, 320] if args.mode == "normal" else [375]:
            ctx = browser.new_context(viewport={"width": genislik, "height": 900})
            try:
                kontrol(
                    ctx.new_page(),
                    args.base_url,
                    pw_api.expect,
                    cikti,
                    genislik,
                    args.mode,
                )
                sonuclar.append(
                    {"width": genislik, "scenario": args.mode, "status": "PASS"}
                )
            finally:
                ctx.close()
        browser.close()
    (cikti / "sonuc.json").write_text(
        json.dumps(sonuclar, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print("PASS", args.mode, len(sonuclar))


if __name__ == "__main__":
    main()
