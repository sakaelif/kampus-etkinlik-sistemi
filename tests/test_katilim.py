"""Öğrenci katılım başvuruları Blueprint'i."""

from datetime import datetime, timezone
from pathlib import Path

from flask import (
    Blueprint,
    Response,
    abort,
    current_app,
    flash,
    redirect,
    render_template,
    session,
    url_for,
)

from moduller.basvuru_servisi import basvuru_yap
from veritabani import veritabani_baglantisi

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
                id,
                etkinlik_id,
                durum,
                basvuru_tarihi,
                karar_tarihi
            FROM katilim_basvurulari
            WHERE kullanici_id = ?
            ORDER BY basvuru_tarihi DESC
            """,
            (kullanici_id,),
        ).fetchall()

    return render_template(
        "katilim/basvurularim.html",
        basvurular=basvurular,
    )


@katilim.post("/etkinlikler/<int:etkinlik_id>/basvur")
def etkinlige_basvur(etkinlik_id: int) -> Response:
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
