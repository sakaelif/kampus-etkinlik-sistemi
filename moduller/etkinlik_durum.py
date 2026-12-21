"""Etkinlik iptali, güvenli taslak silme ve arşiv ekranı."""

import sqlite3

from flask import (
    Blueprint,
    abort,
    current_app,
    flash,
    redirect,
    request,
    url_for,
)
from werkzeug.wrappers import Response

from guvenlik import erisim_kontrolu, guncel_kullanici
from moduller.etkinlik_goruntuleme import arsiv_gorunumu
from moduller.etkinlik_kurallari import arsiv_etkinliklerini_oku
from veritabani import veritabani_baglantisi
from zaman import utc_simdi, veritabani_metnine

etkinlik_durum = Blueprint("etkinlik_durum", __name__)


def _yonetici_kimligini_oku(baglanti: sqlite3.Connection) -> int | Response:
    """Yazma işlemi sırasında güncel yönetici yetkisini doğrular."""
    kullanici = guncel_kullanici(baglanti)
    yanit = erisim_kontrolu(kullanici, roller=("yonetici",))
    if yanit is not None:
        return yanit
    if kullanici is None:
        abort(403)
    return int(kullanici["id"])


def _etkinligi_oku(baglanti: sqlite3.Connection, etkinlik_id: int) -> sqlite3.Row:
    """Kimliği geçerli olan etkinliği getirir."""
    if not 0 < etkinlik_id <= 2**63 - 1:
        abort(404)
    etkinlik: sqlite3.Row | None = baglanti.execute(
        "SELECT * FROM etkinlikler WHERE id = ?", (etkinlik_id,)
    ).fetchone()
    if etkinlik is None:
        abort(404)
    return etkinlik


@etkinlik_durum.post("/yonetici/etkinlikler/<int:etkinlik_id>/iptal")
def yonetici_iptal(etkinlik_id: int) -> Response:
    """Yayımlanmış etkinliği gerekçesiyle iptal eder ve geçmişi korur."""
    with veritabani_baglantisi(current_app.config["VERITABANI"]) as baglanti:
        baglanti.execute("BEGIN IMMEDIATE")
        yonetici_id = _yonetici_kimligini_oku(baglanti)
        if isinstance(yonetici_id, Response):
            return yonetici_id
        etkinlik = _etkinligi_oku(baglanti, etkinlik_id)
        if etkinlik["durum"] != "onaylandi":
            abort(409)
        gerekce = request.form.get("iptal_gerekcesi", "").strip()
        if not gerekce:
            abort(400)
        baglanti.execute(
            "UPDATE etkinlikler SET durum = 'iptal_edildi', iptal_eden_id = ?, "
            "iptal_tarihi = ?, iptal_gerekcesi = ? WHERE id = ?",
            (yonetici_id, veritabani_metnine(utc_simdi()), gerekce, etkinlik_id),
        )
    flash("Etkinlik iptal edildi. İlişkili kayıtlar korundu.", "basari")
    return redirect(url_for("etkinlik.yonetici_liste"))


def _gecmis_kaydi_var_mi(baglanti: sqlite3.Connection, etkinlik_id: int) -> bool:
    """Taslağa bağlanmış başvuru, öneri, talep veya geri bildirimi denetler."""
    return (
        baglanti.execute(
            """
            SELECT 1 FROM katilim_basvurulari WHERE etkinlik_id = ?
            UNION ALL SELECT 1 FROM etkinlik_onerileri WHERE etkinlik_id = ?
            UNION ALL SELECT 1 FROM etkinlik_degisim_talepleri WHERE etkinlik_id = ?
            UNION ALL SELECT 1 FROM etkinlik_geri_bildirimleri WHERE etkinlik_id = ?
            LIMIT 1
            """,
            (etkinlik_id,) * 4,
        ).fetchone()
        is not None
    )


@etkinlik_durum.post("/yonetici/etkinlikler/<int:etkinlik_id>/sil")
def yonetici_taslak_sil(etkinlik_id: int) -> Response:
    """Yalnız geçmiş kaydı bulunmayan taslağı güvenle siler."""
    with veritabani_baglantisi(current_app.config["VERITABANI"]) as baglanti:
        baglanti.execute("BEGIN IMMEDIATE")
        yonetici_id = _yonetici_kimligini_oku(baglanti)
        if isinstance(yonetici_id, Response):
            return yonetici_id
        etkinlik = _etkinligi_oku(baglanti, etkinlik_id)
        if etkinlik["durum"] != "taslak" or _gecmis_kaydi_var_mi(baglanti, etkinlik_id):
            abort(409)
        baglanti.execute(
            "DELETE FROM etkinlik_sorumlulari WHERE etkinlik_id = ?", (etkinlik_id,)
        )
        baglanti.execute("DELETE FROM etkinlikler WHERE id = ?", (etkinlik_id,))
    flash("Etkinlik taslağı silindi.", "basari")
    return redirect(url_for("etkinlik.yonetici_liste"))


@etkinlik_durum.get("/etkinlikler/arsiv")
def arsiv() -> str | Response | tuple[str, int]:
    """Oturum açmış kullanıcıya bitmiş yayımlanmış etkinlikleri gösterir."""
    with veritabani_baglantisi(current_app.config["VERITABANI"]) as baglanti:
        yanit = erisim_kontrolu(guncel_kullanici(baglanti))
        if yanit is not None:
            return yanit
        etkinlikler = arsiv_etkinliklerini_oku(baglanti, utc_simdi())
        return arsiv_gorunumu(baglanti, etkinlikler)
