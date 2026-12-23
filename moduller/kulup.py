"""Oturumlu kullanıcılar için kulüp ve yayınlanmış etkinlik görünümleri."""

import sqlite3

from flask import Blueprint, abort, current_app, render_template
from werkzeug.wrappers import Response

from guvenlik import erisim_kontrolu, guncel_kullanici
from moduller.etkinlik_goruntuleme import _etkinlik_gorunumu
from veritabani import veritabani_baglantisi
from zaman import utc_simdi, veritabani_metnine

kulup = Blueprint("kulup", __name__)


def _kulupleri_oku(baglanti: sqlite3.Connection) -> list[sqlite3.Row]:
    return baglanti.execute(
        "SELECT id, ad, aciklama FROM kulupler ORDER BY ad, id"
    ).fetchall()


def _kulubu_oku(baglanti: sqlite3.Connection, kulup_id: int) -> sqlite3.Row:
    if not 0 < kulup_id <= 2**63 - 1:
        abort(404)
    satir: sqlite3.Row | None = baglanti.execute(
        "SELECT id, ad, aciklama FROM kulupler WHERE id = ?", (kulup_id,)
    ).fetchone()
    if satir is None:
        abort(404)
    return satir


@kulup.get("/kulupler")
def liste() -> Response | str:
    """Oturumlu kullanıcılara kulüpleri listeler."""
    yanit = erisim_kontrolu(guncel_kullanici())
    if yanit is not None:
        return yanit
    with veritabani_baglantisi(current_app.config["VERITABANI"]) as baglanti:
        kulupler = _kulupleri_oku(baglanti)
    return render_template("kulup/liste.html", kulupler=kulupler)


@kulup.get("/kulupler/<int:kulup_id>")
def detay(kulup_id: int) -> Response | str:
    """Kulübün onaylı etkinliklerini UTC bitiş sınırına göre gösterir."""
    yanit = erisim_kontrolu(guncel_kullanici())
    if yanit is not None:
        return yanit
    with veritabani_baglantisi(current_app.config["VERITABANI"]) as baglanti:
        kayit = _kulubu_oku(baglanti, kulup_id)
        simdi = veritabani_metnine(utc_simdi())
        satirlar = baglanti.execute(
            """
            SELECT e.id, e.baslik, e.konum, e.baslangic_zamani,
                   e.bitis_zamani, k.ad AS kategori_adi
            FROM etkinlikler AS e
            JOIN kategoriler AS k ON k.id = e.kategori_id
            WHERE e.kulup_id = ? AND e.durum = ?
            ORDER BY e.baslangic_zamani, e.id
            """,
            (kulup_id, "onaylandi"),
        ).fetchall()
    aktifler = [_etkinlik_gorunumu(s) for s in satirlar if s["bitis_zamani"] > simdi]
    gecmisler = [_etkinlik_gorunumu(s) for s in satirlar if s["bitis_zamani"] <= simdi]
    return render_template(
        "kulup/detay.html", kulup=kayit, aktifler=aktifler, gecmisler=gecmisler
    )
