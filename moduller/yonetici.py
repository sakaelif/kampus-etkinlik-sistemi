"""Yönetici paneli, öğrenci listesi ve genel sorumlu yetki işlemleri."""

import sqlite3

from flask import (
    Blueprint,
    abort,
    current_app,
    flash,
    redirect,
    render_template,
    url_for,
)
from werkzeug.wrappers import Response

from guvenlik import erisim_kontrolu, guncel_kullanici
from moduller.istatistik import istatistikleri_oku
from veritabani import veritabani_baglantisi

yonetici = Blueprint("yonetici", __name__)


@yonetici.get("/yonetici")
def panel() -> Response | str:
    """Yalnız güncel yöneticiye öğrenci listesi ve sistem istatistiklerini sunar."""
    with veritabani_baglantisi(current_app.config["VERITABANI"]) as baglanti:
        baglanti.execute("BEGIN")
        yanit = erisim_kontrolu(guncel_kullanici(baglanti), roller=("yonetici",))
        if yanit is not None:
            return yanit
        ogrenciler = baglanti.execute(
            """
            SELECT id, ad_soyad, ogrenci_numarasi, eposta, sorumlu_yetkisi
            FROM kullanicilar WHERE rol = ?
            ORDER BY ad_soyad, id
            """,
            ("ogrenci",),
        ).fetchall()
        istatistikler = istatistikleri_oku(baglanti)
    return render_template(
        "yonetici/panel.html", ogrenciler=ogrenciler, istatistik=istatistikler
    )


@yonetici.post("/yonetici/kullanicilar/<int:kullanici_id>/sorumlu-yap")
def sorumlu_yap(kullanici_id: int) -> Response:
    """Güncel yönetici tarafından hedef öğrenciye genel sorumlu yetkisi verir."""
    return _sorumlu_yetkisini_degistir(kullanici_id, 1)


@yonetici.post("/yonetici/kullanicilar/<int:kullanici_id>/sorumlu-yetkisini-kaldir")
def sorumlu_yetkisini_kaldir(kullanici_id: int) -> Response:
    """Güncel yönetici tarafından yalnız öğrencinin genel yetkisini kaldırır."""
    return _sorumlu_yetkisini_degistir(kullanici_id, 0)


def _sorumlu_yetkisini_degistir(kullanici_id: int, yetki: int) -> Response:
    """Yazma kilidi altında güncel yönetici ve hedefi kontrol edip yetkiyi yazar."""
    with veritabani_baglantisi(current_app.config["VERITABANI"]) as baglanti:
        # Diğer yazıcılar, rol ve hedef kontrolü ile UPDATE arasına giremez.
        baglanti.execute("BEGIN IMMEDIATE")
        yanit = erisim_kontrolu(guncel_kullanici(baglanti), roller=("yonetici",))
        if yanit is not None:
            return yanit
        ogrenci = _hedef_ogrenciyi_oku(baglanti, kullanici_id)
        if ogrenci["sorumlu_yetkisi"] == yetki:
            mesaj = "Öğrencinin genel sorumlu yetkisi zaten istenen durumda."
        else:
            baglanti.execute(
                "UPDATE kullanicilar SET sorumlu_yetkisi = ? WHERE id = ?",
                (yetki, kullanici_id),
            )
            mesaj = (
                "Öğrenciye genel etkinlik sorumlusu yetkisi verildi."
                if yetki == 1
                else "Öğrencinin genel etkinlik sorumlusu yetkisi kaldırıldı."
            )
    # Başarı mesajı ancak transaction commit edildikten sonra oluşturulur.
    flash(mesaj, "basari")
    return redirect(url_for("yonetici.panel"))


def _hedef_ogrenciyi_oku(
    baglanti: sqlite3.Connection, kullanici_id: int
) -> sqlite3.Row:
    """SQLite aralığını, hedefin varlığını ve temel öğrenci rolünü doğrular."""
    if not 0 < kullanici_id <= 2**63 - 1:
        abort(400)
    ogrenci: sqlite3.Row | None = baglanti.execute(
        "SELECT rol, sorumlu_yetkisi FROM kullanicilar WHERE id = ?",
        (kullanici_id,),
    ).fetchone()
    if ogrenci is None:
        abort(404)
    if ogrenci["rol"] != "ogrenci":
        abort(400)
    return ogrenci
