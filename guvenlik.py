"""Ortak web güvenliği yardımcıları."""

import secrets
import sqlite3
from collections.abc import Callable
from typing import TypeGuard

from flask import Flask, abort, current_app, redirect, request, session, url_for
from werkzeug.wrappers import Response

from veritabani import veritabani_baglantisi

CSRF_OTURUM_ANAHTARI = "_csrf_token"


def csrf_token_uret() -> str:
    """Oturum için güvenli bir CSRF tokenı üretir veya mevcut tokenı döndürür."""
    token = session.get(CSRF_OTURUM_ANAHTARI)
    if not _ascii_token_gecerli(token):
        token = secrets.token_urlsafe(32)
        session[CSRF_OTURUM_ANAHTARI] = token
    return token


def csrf_token_dogrula(token: object) -> bool:
    """Gönderilen CSRF tokenını oturumdaki değerle sabit sürede karşılaştırır."""
    beklenen = session.get(CSRF_OTURUM_ANAHTARI)
    if not _ascii_token_gecerli(beklenen):
        return False
    if not _ascii_token_gecerli(token):
        return False
    return secrets.compare_digest(beklenen.encode(), token.encode())


def _ascii_token_gecerli(token: object) -> TypeGuard[str]:
    """Tokenın boş olmayan ASCII metni olduğunu doğrular."""
    return isinstance(token, str) and bool(token.strip()) and token.isascii()


def csrf_korumasini_kaydet(app: Flask) -> None:
    """Bütün POST form istekleri için ortak CSRF korumasını kaydeder."""

    @app.before_request
    def csrf_kontrolu() -> None:
        if request.method == "POST" and not csrf_token_dogrula(
            request.form.get("_csrf_token")
        ):
            abort(400)

    @app.context_processor
    def csrf_sablon_degiskeni() -> dict[str, Callable[[], str]]:
        return {"csrf_token": csrf_token_uret}

    @app.context_processor
    def kullanici_sablon_degiskeni() -> dict[str, sqlite3.Row | None]:
        return {"aktif_kullanici": guncel_kullanici()}


def guncel_kullanici(
    baglanti: sqlite3.Connection | None = None,
) -> sqlite3.Row | None:
    """Oturumdaki geçerli kimliği güncel, parola özetsiz kullanıcıya dönüştürür."""
    kimlik = session.get("kullanici_id")
    # bool bir int alt türüdür; SQLite kimliği pozitif signed 64-bit olmalıdır.
    if type(kimlik) is not int or not 0 < kimlik <= 2**63 - 1:
        return None
    if baglanti is not None:
        return _kullaniciyi_oku(baglanti, kimlik)
    with veritabani_baglantisi(current_app.config["VERITABANI"]) as yeni_baglanti:
        return _kullaniciyi_oku(yeni_baglanti, kimlik)


def _kullaniciyi_oku(baglanti: sqlite3.Connection, kimlik: int) -> sqlite3.Row | None:
    """Genel kullanıcı görünümünü yalnızca gerekli sütunlarla sorgular."""
    kullanici: sqlite3.Row | None = baglanti.execute(
        """
        SELECT id, ad_soyad, ogrenci_numarasi, eposta, rol, sorumlu_yetkisi
        FROM kullanicilar WHERE id = ?
        """,
        (kimlik,),
    ).fetchone()
    return kullanici


def ogrenci_mi(kullanici: sqlite3.Row | None) -> bool:
    """Verilen güncel kullanıcının öğrenci rolünde olup olmadığını döndürür."""
    return bool(kullanici is not None and kullanici["rol"] == "ogrenci")


def yonetici_mi(kullanici: sqlite3.Row | None) -> bool:
    """Verilen güncel kullanıcının yönetici rolünde olup olmadığını döndürür."""
    return bool(kullanici is not None and kullanici["rol"] == "yonetici")


def genel_sorumlu_mu(kullanici: sqlite3.Row | None) -> bool:
    """Yalnızca genel sorumlu yetkisi bulunan öğrenciler için True döndürür."""
    return bool(
        kullanici is not None
        and ogrenci_mi(kullanici)
        and kullanici["sorumlu_yetkisi"] == 1
    )


def erisim_kontrolu(
    kullanici: sqlite3.Row | None,
    *,
    roller: tuple[str, ...] = (),
    sorumlu: bool = False,
) -> Response | None:
    """Anonimi girişe yönlendirir; istenen rol veya genel yetki yoksa 403 verir."""
    if kullanici is None:
        return redirect(url_for("kullanici.giris_kayit"))
    if (roller or sorumlu) and not (
        kullanici["rol"] in roller or (sorumlu and genel_sorumlu_mu(kullanici))
    ):
        abort(403)
    return None
