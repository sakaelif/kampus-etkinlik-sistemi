"""Öğrenci kaydı, giriş ve güvenli oturum işlemleri."""

import sqlite3

from flask import (
    Blueprint,
    current_app,
    flash,
    redirect,
    render_template,
    request,
    session,
    url_for,
)
from werkzeug.security import check_password_hash, generate_password_hash
from werkzeug.wrappers import Response

from guvenlik import csrf_token_uret
from veritabani import (
    _eposta_normalize_et,
    _yonetici_girdilerini_dogrula,
    veritabani_baglantisi,
)
from zaman import utc_simdi, veritabani_metnine

kullanici = Blueprint("kullanici", __name__)


@kullanici.get("/giris")
def giris_kayit() -> str:
    """Ortak giriş ve öğrenci kayıt sayfasını gösterir."""
    gorunum = "kayit" if request.args.get("gorunum") == "kayit" else "giris"
    giris_turu = (
        "yonetici" if request.args.get("giris_turu") == "yonetici" else "ogrenci"
    )
    return render_template(
        "kullanici/giris_kayit.html", form={}, gorunum=gorunum, giris_turu=giris_turu
    )


@kullanici.post("/giris")
def giris() -> Response | tuple[str, int]:
    """Parolayı doğrular ve eski oturum verilerinden bağımsız giriş yapar."""
    eposta = request.form.get("eposta", "")
    giris_turu = request.form.get("giris_turu", "ogrenci")
    kimlik = None
    if giris_turu in ("ogrenci", "yonetici"):
        kimlik = _giris_kimligini_dogrula(
            eposta, request.form.get("parola", ""), giris_turu
        )
    if kimlik is None:
        return render_template(
            "kullanici/giris_kayit.html",
            form={},
            gorunum="giris",
            giris_turu="yonetici" if giris_turu == "yonetici" else "ogrenci",
            giris_eposta=eposta,
            giris_hatasi="E-posta, parola veya giriş türü geçersiz.",
        ), 400

    session.clear()
    session["kullanici_id"] = kimlik
    csrf_token_uret()
    flash("Başarıyla giriş yaptınız.", "basari")
    # Giriş türü ancak veritabanındaki gerçek rolle eşleşince bu noktaya ulaşır.
    hedef = "yonetici.panel" if giris_turu == "yonetici" else "ana.ana_sayfa"
    return redirect(url_for(hedef))


def _giris_kimligini_dogrula(eposta: str, parola: str, giris_turu: str) -> int | None:
    """Normalize e-posta ve değiştirilmeyen paroladan doğrulanmış kimlik üretir."""
    try:
        temiz_eposta = _eposta_normalize_et(eposta)
    except ValueError:
        return None
    if not parola:
        return None
    with veritabani_baglantisi(current_app.config["VERITABANI"]) as baglanti:
        kayit = baglanti.execute(
            "SELECT id, parola_ozeti, rol FROM kullanicilar WHERE eposta = ?",
            (temiz_eposta,),
        ).fetchone()
    if (
        kayit is None
        or not check_password_hash(kayit["parola_ozeti"], parola)
        or kayit["rol"] != giris_turu
    ):
        return None
    kimlik: int = kayit["id"]
    return kimlik


@kullanici.post("/cikis")
def cikis() -> Response:
    """CSRF doğrulamasından sonra anonim dahil mevcut oturumu temizler."""
    session.clear()
    flash("Başarıyla çıkış yaptınız.", "basari")
    return redirect(url_for("kullanici.giris_kayit"))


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
            "kullanici/giris_kayit.html", form=form, hata=str(hata), gorunum="kayit"
        ), 400
    except sqlite3.IntegrityError:
        return render_template(
            "kullanici/giris_kayit.html",
            form=form,
            gorunum="kayit",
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
