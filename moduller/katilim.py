"""Öğrenci katılım başvuruları Blueprint'i."""

from flask import Blueprint, abort, current_app, render_template, session
from pathlib import Path
from veritabani import veritabani_baglantisi
from datetime import datetime, timezone

from flask import flash, redirect, url_for

from moduller.basvuru_servisi import basvuru_yap

katilim = Blueprint("katilim", __name__)


@katilim.get("/basvurularim")
def basvurularim() -> str:
    """Oturum açmış öğrencinin kendi başvurularını listeler."""
    kullanici_id = session.get("kullanici_id")

    if not isinstance(kullanici_id, int):
        abort(401)

    with veritabani_baglantisi(current_app.config["VERITABANI"]) as baglanti:

        basvurular = baglanti.execute(
            """
    SELECT
        kb.id,
        kb.etkinlik_id,
        kb.durum,
        kb.basvuru_tarihi,
        kb.karar_tarihi,
        e.baslik AS etkinlik_basligi,
        e.baslangic_zamani
    FROM katilim_basvurulari AS kb
    JOIN etkinlikler AS e ON e.id = kb.etkinlik_id
    WHERE kb.kullanici_id = ?
    ORDER BY kb.basvuru_tarihi DESC
    """,
            (kullanici_id),
        ).fetchall()


@katilim.post("/etkinlikler/<int:etkinlik_id>/basvur")
def etkinlige_basvur() -> str:
    """Oturum açmış öğrencinin etkinliğe başvurmasını sağlar."""
    kullanici_id = session.get("kullanici_id")

    if not isinstance(kullanici_id, int):
        abort(401)

    try:
        basvuru_yap(
            Path(current_app.config["VERITABANI"]),
            kullanici_id,
            etkinlik_id,
            datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        )
    except ValueError as hata:
        flash(str(hata), "hata")
    else:
        flash("Etkinlik başvurunuz alındı.", "basari")

    return redirect(url_for("katilim.basvurularim"))
