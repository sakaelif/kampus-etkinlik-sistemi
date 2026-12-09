"""Öğrenci kayıt ekranı ve güvenli hesap oluşturma işlemi."""

import sqlite3

from flask import (
    Blueprint,
    current_app,
    flash,
    redirect,
    render_template,
    request,
    url_for,
)
from werkzeug.security import generate_password_hash
from werkzeug.wrappers import Response

from veritabani import _yonetici_girdilerini_dogrula, veritabani_baglantisi
from zaman import utc_simdi, veritabani_metnine

kullanici = Blueprint("kullanici", __name__)


@kullanici.get("/giris")
def giris_kayit() -> str:
    """Ortak giriş ve kayıt sayfasının öğrenci kayıt bölümünü gösterir."""
    return render_template("kullanici/giris_kayit.html", form={})


@kullanici.post("/kayit")
def kayit() -> Response | tuple[str, int]:
    """Doğrulanmış öğrenciyi kaydeder veya formu güvenli hata mesajıyla döndürür."""
    form = {
        "ad_soyad": request.form.get("ad_soyad", ""),
        "ogrenci_numarasi": request.form.get("ogrenci_numarasi", ""),
        "eposta": request.form.get("eposta", ""),
    }
    try:
        _ogrenci_kaydet(form, request.form.get("parola", ""))
    except ValueError as hata:
        return render_template(
            "kullanici/giris_kayit.html", form=form, hata=str(hata)
        ), 400
    except sqlite3.IntegrityError:
        return render_template(
            "kullanici/giris_kayit.html",
            form=form,
            hata=(
                "Kayıt tamamlanamadı. E-posta veya öğrenci numarası kullanımda "
                "olabilir. Bilgilerinizi kontrol edin."
            ),
        ), 400

    flash("Öğrenci kaydınız başarıyla oluşturuldu.", "basari")
    return redirect(url_for("kullanici.giris_kayit"))


def _ogrenci_kaydet(form: dict[str, str], parola: str) -> None:
    """Mevcut doğrulama kuralları ve transaction ile yalnızca öğrenci ekler."""
    # CLI ile aynı ad, e-posta ve parola kurallarını yeniden kullanır.
    ad_soyad, eposta = _yonetici_girdilerini_dogrula(
        form["ad_soyad"], form["eposta"], parola
    )
    ogrenci_numarasi = form["ogrenci_numarasi"].strip()
    if not ogrenci_numarasi:
        raise ValueError("Öğrenci numarası boş olamaz.")

    parola_ozeti = generate_password_hash(parola)
    with veritabani_baglantisi(current_app.config["VERITABANI"]) as baglanti:
        # UNIQUE kısıtları eş zamanlı isteklerde de son kararı verir.
        baglanti.execute(
            """
            INSERT INTO kullanicilar (
                ad_soyad, ogrenci_numarasi, eposta, parola_ozeti,
                rol, sorumlu_yetkisi, kayit_tarihi
            ) VALUES (?, ?, ?, ?, 'ogrenci', 0, ?)
            """,
            (
                ad_soyad,
                ogrenci_numarasi,
                eposta,
                parola_ozeti,
                veritabani_metnine(utc_simdi()),
            ),
        )
