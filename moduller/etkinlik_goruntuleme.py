"""Oturum açmış kullanıcılar için yayınlanmış etkinlik listesi ve kategori filtresi."""

import sqlite3

from flask import Blueprint, abort, current_app, render_template, request
from werkzeug.wrappers import Response

from guvenlik import erisim_kontrolu, guncel_kullanici
from moduller.etkinlik_kurallari import onayli_katilimci_sayisi
from veritabani import veritabani_baglantisi
from zaman import (
    utc_simdi,
    utc_zamanini_turkiyeye,
    veritabani_metninden,
    veritabani_metnine,
)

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
            SELECT e.id, e.baslik, e.aciklama, e.konum, e.kontenjan,
                   e.baslangic_zamani, e.bitis_zamani, k.ad AS kategori_adi
            FROM etkinlikler AS e
            JOIN kategoriler AS k ON k.id = e.kategori_id
            WHERE e.durum = ? AND e.bitis_zamani > ?
              AND (? IS NULL OR e.kategori_id = ?)
            ORDER BY e.baslangic_zamani, e.id
            """,
            (
                "onaylandi",
                veritabani_metnine(utc_simdi()),
                secili_kategori,
                secili_kategori,
            ),
        ).fetchall()
        etkinlikler = [
            _katilim_gorunumu(satir, onayli_katilimci_sayisi(baglanti, satir["id"]))
            for satir in satirlar
        ]
    return render_template(
        "etkinlik/liste.html",
        kategoriler=kategoriler,
        secili_kategori=secili_kategori,
        etkinlikler=etkinlikler,
    )


@etkinlik_goruntuleme.get("/etkinlikler/<int:etkinlik_id>")
def detay(etkinlik_id: int) -> Response | str:
    """Oturumlu kullanıcılara yalnız yayınlanmış etkinliğin detayını sunar."""
    yanit = erisim_kontrolu(guncel_kullanici())
    if yanit is not None:
        return yanit
    if not 0 < etkinlik_id <= 2**63 - 1:
        abort(404)
    with veritabani_baglantisi(current_app.config["VERITABANI"]) as baglanti:
        satir = baglanti.execute(
            """
            SELECT e.id, e.baslik, e.aciklama, e.konum, e.kontenjan,
                   e.baslangic_zamani, e.bitis_zamani, k.ad AS kategori_adi,
                   e.kulup_id, kul.ad AS kulup_adi
            FROM etkinlikler AS e
            JOIN kategoriler AS k ON k.id = e.kategori_id
            LEFT JOIN kulupler AS kul ON kul.id = e.kulup_id
            WHERE e.id = ? AND e.durum = ?
            """,
            (etkinlik_id, "onaylandi"),
        ).fetchone()
        if satir is None:
            abort(404)
        etkinlik = _katilim_gorunumu(
            satir, onayli_katilimci_sayisi(baglanti, etkinlik_id)
        )
    return render_template(
        "etkinlik/detay.html",
        etkinlik=etkinlik,
        arsivde=satir["bitis_zamani"] <= veritabani_metnine(utc_simdi()),
    )


def arsiv_gorunumu(
    baglanti: sqlite3.Connection, satirlar: list[sqlite3.Row]
) -> str | tuple[str, int]:
    """G2 arşiv sorgusunun sonuçlarına C05 kategori filtresini ve sunumu uygular."""
    kategoriler = baglanti.execute(
        "SELECT id, ad FROM kategoriler ORDER BY ad, id"
    ).fetchall()
    try:
        secili_kategori = _kategori_sec(
            request.args.get("kategori", "").strip(), kategoriler
        )
    except ValueError as hata:
        return render_template(
            "etkinlik/arsiv.html",
            arsiv=True,
            kategoriler=kategoriler,
            secili_kategori=None,
            etkinlikler=[],
            hata=str(hata),
        ), 400
    kategori_adlari = {k["id"]: k["ad"] for k in kategoriler}
    etkinlikler = [
        _katilim_gorunumu(satir, satir["katilimci_sayisi"])
        for satir in satirlar
        if secili_kategori is None
        or satir["kategori_adi"] == kategori_adlari[secili_kategori]
    ]
    return render_template(
        "etkinlik/arsiv.html",
        arsiv=True,
        kategoriler=kategoriler,
        secili_kategori=secili_kategori,
        etkinlikler=etkinlikler,
    )


def _katilim_gorunumu(satir: sqlite3.Row, katilimci: int) -> dict[str, object]:
    """Gerçek sayıyı korur; aşım varsa kalan yer sıfır ve uyarı gösterilir."""
    etkinlik = _etkinlik_gorunumu(satir)
    etkinlik["katilimci_sayisi"] = katilimci
    etkinlik["kalan_kontenjan"] = max(0, satir["kontenjan"] - katilimci)
    etkinlik["kontenjan_asimi"] = katilimci > satir["kontenjan"]
    return etkinlik


def _etkinlik_gorunumu(satir: sqlite3.Row) -> dict[str, object]:
    """Mevcut UTC yardımcılarıyla ortak liste ve detay gösterimini hazırlar."""
    etkinlik = dict(satir)
    etkinlik["baslangic"] = utc_zamanini_turkiyeye(
        veritabani_metninden(satir["baslangic_zamani"])
    )
    etkinlik["bitis"] = utc_zamanini_turkiyeye(
        veritabani_metninden(satir["bitis_zamani"])
    )
    return etkinlik


def _kategori_sec(deger: str, kategoriler: list[sqlite3.Row]) -> int | None:
    """Boş seçimi tümüne, yalnız gerçek DB seçeneklerini kategori kimliğine çevirir."""
    if not deger:
        return None
    for kategori in kategoriler:
        if deger == str(kategori["id"]):
            return int(kategori["id"])
    raise ValueError("Geçerli bir kategori seçin.")
