"""Oturumlu kullanıcılar için kulüp ve yayınlanmış etkinlik görünümleri."""

import sqlite3

from flask import (
    Blueprint,
    abort,
    current_app,
    flash,
    redirect,
    render_template,
    request,
    url_for,
)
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


@kulup.get("/yonetici/kulupler")
def yonetim() -> Response | str:
    """Kulüp yönetimini yalnız güncel yönetici rolüne açar."""
    yanit = erisim_kontrolu(guncel_kullanici(), roller=("yonetici",))
    if yanit is not None:
        return yanit
    return _yonetim_gorunumu()


def _yonetim_gorunumu(hata: str = "") -> str:
    with veritabani_baglantisi(current_app.config["VERITABANI"]) as baglanti:
        kulupler = _kulupleri_oku(baglanti)
    return render_template("yonetici/kulupler.html", kulupler=kulupler, hata=hata)


def _formu_oku() -> tuple[str, str]:
    ad = request.form.get("ad", "").strip()
    aciklama = request.form.get("aciklama", "").strip()
    if not ad or not aciklama:
        raise ValueError("Kulüp adı ve açıklaması zorunludur.")
    return ad, aciklama


def _butunluk_mesaji(hata: sqlite3.IntegrityError) -> str:
    if hata.sqlite_errorcode == sqlite3.SQLITE_CONSTRAINT_UNIQUE:
        return "Bu kulüp adı zaten kayıtlı."
    return "Kulüp bilgileri veritabanı kurallarına uygun değil."


@kulup.post("/yonetici/kulupler/ekle")
def ekle() -> Response | tuple[str, int]:
    """Yazma kilidi altında yetki ve alanları doğrulayıp kulüp ekler."""
    try:
        with veritabani_baglantisi(current_app.config["VERITABANI"]) as baglanti:
            baglanti.execute("BEGIN IMMEDIATE")
            yanit = erisim_kontrolu(guncel_kullanici(baglanti), roller=("yonetici",))
            if yanit is not None:
                return yanit
            baglanti.execute(
                "INSERT INTO kulupler (ad, aciklama) VALUES (?, ?)", _formu_oku()
            )
    except ValueError as hata:
        return _yonetim_gorunumu(str(hata)), 400
    except sqlite3.IntegrityError as hata:
        return _yonetim_gorunumu(_butunluk_mesaji(hata)), 400
    flash("Kulüp eklendi.", "basari")
    return redirect(url_for("kulup.yonetim"))


@kulup.post("/yonetici/kulupler/<int:kulup_id>/duzenle")
def duzenle(kulup_id: int) -> Response | tuple[str, int]:
    """Mevcut kimliği ve etkinlik ilişkilerini koruyarak kulübü günceller."""
    try:
        with veritabani_baglantisi(current_app.config["VERITABANI"]) as baglanti:
            baglanti.execute("BEGIN IMMEDIATE")
            yanit = erisim_kontrolu(guncel_kullanici(baglanti), roller=("yonetici",))
            if yanit is not None:
                return yanit
            _kulubu_oku(baglanti, kulup_id)
            baglanti.execute(
                "UPDATE kulupler SET ad = ?, aciklama = ? WHERE id = ?",
                (*_formu_oku(), kulup_id),
            )
    except ValueError as hata:
        return _yonetim_gorunumu(str(hata)), 400
    except sqlite3.IntegrityError as hata:
        return _yonetim_gorunumu(_butunluk_mesaji(hata)), 400
    flash("Kulüp güncellendi.", "basari")
    return redirect(url_for("kulup.yonetim"))


def _iliski_var_mi(baglanti: sqlite3.Connection, kulup_id: int) -> bool:
    satir = baglanti.execute(
        """
        SELECT EXISTS (SELECT 1 FROM etkinlikler WHERE kulup_id = ?)
            OR EXISTS (
                SELECT 1 FROM etkinlik_degisim_talepleri WHERE yeni_kulup_id = ?
            )
        """,
        (kulup_id, kulup_id),
    ).fetchone()
    return bool(satir[0])


@kulup.post("/yonetici/kulupler/<int:kulup_id>/sil")
def sil(kulup_id: int) -> Response | tuple[str, int]:
    """Onaylanan ilişkisiz kulübü tek yazma transaction'ında siler."""
    try:
        with veritabani_baglantisi(current_app.config["VERITABANI"]) as baglanti:
            baglanti.execute("BEGIN IMMEDIATE")
            yanit = erisim_kontrolu(guncel_kullanici(baglanti), roller=("yonetici",))
            if yanit is not None:
                return yanit
            _kulubu_oku(baglanti, kulup_id)
            if request.form.get("onay") != "evet":
                return _yonetim_gorunumu("Silme işlemini onaylayın."), 400
            if _iliski_var_mi(baglanti, kulup_id):
                return _yonetim_gorunumu(
                    "Kulüp etkinlik veya değişiklik talebiyle ilişkili olduğu "
                    "için silinemez."
                ), 409
            baglanti.execute("DELETE FROM kulupler WHERE id = ?", (kulup_id,))
    except sqlite3.IntegrityError:
        return _yonetim_gorunumu("Kulüp ilişkili kayıtlar nedeniyle silinemedi."), 409
    flash("Kulüp silindi.", "basari")
    return redirect(url_for("kulup.yonetim"))
