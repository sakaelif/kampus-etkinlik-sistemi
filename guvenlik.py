"""Ortak web güvenliği yardımcıları."""

import secrets
from collections.abc import Callable
from typing import TypeGuard

from flask import Flask, abort, request, session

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
