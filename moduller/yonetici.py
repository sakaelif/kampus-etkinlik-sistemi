"""Yönetici paneli ve öğrenci hesaplarının salt okunur listesi."""

from flask import Blueprint, current_app, render_template
from werkzeug.wrappers import Response

from guvenlik import erisim_kontrolu, guncel_kullanici
from veritabani import veritabani_baglantisi

yonetici = Blueprint("yonetici", __name__)


@yonetici.get("/yonetici")
def panel() -> Response | str:
    """Yalnızca güncel yönetici rolüne sahip kullanıcıya öğrenci listesini sunar."""
    kullanici = guncel_kullanici()
    yanit = erisim_kontrolu(kullanici, roller=("yonetici",))
    if yanit is not None:
        return yanit

    with veritabani_baglantisi(current_app.config["VERITABANI"]) as baglanti:
        ogrenciler = baglanti.execute(
            """
            SELECT id, ad_soyad, ogrenci_numarasi, eposta, sorumlu_yetkisi
            FROM kullanicilar WHERE rol = ?
            ORDER BY ad_soyad, id
            """,
            ("ogrenci",),
        ).fetchall()
    return render_template("yonetici/panel.html", ogrenciler=ogrenciler)
