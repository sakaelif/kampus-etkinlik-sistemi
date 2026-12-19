"""Oturum açmış kullanıcılar için yayınlanmış etkinlik listesi ve kategori filtresi."""

import sqlite3

from flask import Blueprint, current_app, render_template, request
from werkzeug.wrappers import Response

from guvenlik import erisim_kontrolu, guncel_kullanici
from veritabani import veritabani_baglantisi
from zaman import utc_zamanini_turkiyeye, veritabani_metninden

etkinlik_goruntuleme = Blueprint("etkinlik_goruntuleme", __name__)


@etkinlik_goruntuleme.get("/etkinlikler")
def liste() -> Response | str | tuple[str, int]:
    """Yalnız onaylanmış etkinlikleri seçilen kategoriyle salt okunur listeler."""
    yanit = erisim_kontrolu(guncel_kullanici())
    if yanit is not None:
        return yanit
    with veritabani_baglantisi(current_app.config["VERITABANI"]) as baglanti:
        kategoriler = baglanti.execute(
            "SELECT id, ad FROM kategoriler ORDER BY ad, id"
        ).fetchall()
        try:
            secili_kategori = _kategori_sec(
                request.args.get("kategori", "").strip(), kategoriler
            )
        except ValueError as hata:
            return render_template(
                "etkinlik/liste.html",
                kategoriler=kategoriler,
                secili_kategori=None,
                etkinlikler=[],
                hata=str(hata),
            ), 400
        satirlar = baglanti.execute(
            """
            SELECT e.id, e.baslik, e.aciklama, e.konum,
                   e.baslangic_zamani, e.bitis_zamani, k.ad AS kategori_adi
            FROM etkinlikler AS e
            JOIN kategoriler AS k ON k.id = e.kategori_id
            WHERE e.durum = ? AND (? IS NULL OR e.kategori_id = ?)
            ORDER BY e.baslangic_zamani, e.id
            """,
            ("onaylandi", secili_kategori, secili_kategori),
        ).fetchall()
    etkinlikler = []
    for satir in satirlar:
        etkinlik = dict(satir)
        etkinlik["baslangic"] = utc_zamanini_turkiyeye(
            veritabani_metninden(satir["baslangic_zamani"])
        )
        etkinlik["bitis"] = utc_zamanini_turkiyeye(
            veritabani_metninden(satir["bitis_zamani"])
        )
        etkinlikler.append(etkinlik)
    return render_template(
        "etkinlik/liste.html",
        kategoriler=kategoriler,
        secili_kategori=secili_kategori,
        etkinlikler=etkinlikler,
    )


def _kategori_sec(deger: str, kategoriler: list[sqlite3.Row]) -> int | None:
    """Boş seçimi tümüne, yalnız gerçek DB seçeneklerini kategori kimliğine çevirir."""
    if not deger:
        return None
    for kategori in kategoriler:
        if deger == str(kategori["id"]):
            return int(kategori["id"])
    raise ValueError("Geçerli bir kategori seçin.")
