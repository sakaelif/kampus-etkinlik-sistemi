"""CSRF güvenlik altyapısı regresyon testleri."""

import pytest
from flask import Flask, session

from guvenlik import CSRF_OTURUM_ANAHTARI, csrf_token_dogrula, csrf_token_uret


def _post_test_route_ekle(uygulama: Flask) -> None:
    """CSRF before_request davranışı için test route'u ekler."""

    @uygulama.post("/csrf-test")
    def csrf_test_formu() -> str:
        return "tamam"


@pytest.mark.parametrize(
    "token",
    [None, "", "   ", "yanlis", "ğüçersiz"],
    ids=["yok", "bos", "bosluk", "yanlis", "unicode"],
)
def test_gecersiz_csrf_tokenlari_http_400_dondurur(
    uygulama: Flask,
    token: str | None,
) -> None:
    """Eksik, boş, yanlış ve Unicode tokenların 500 yerine 400 döndürmesini doğrular."""
    _post_test_route_ekle(uygulama)
    istemci = uygulama.test_client()
    with istemci.session_transaction() as oturum:
        oturum[CSRF_OTURUM_ANAHTARI] = "gecerli-token"
    veri = {} if token is None else {"_csrf_token": token}

    yanit = istemci.post("/csrf-test", data=veri)

    assert yanit.status_code == 400


@pytest.mark.parametrize("token", [None, "", "  ", 123, object()])
def test_beklenmeyen_token_turleri_guvenle_reddedilir(
    uygulama: Flask,
    token: object,
) -> None:
    """Doğrulama fonksiyonunun beklenmeyen türlerde False döndürdüğünü doğrular."""
    with uygulama.test_request_context("/"):
        session[CSRF_OTURUM_ANAHTARI] = "gecerli-token"
        assert csrf_token_dogrula(token) is False


@pytest.mark.parametrize("oturum_tokeni", [None, "", "   ", 123])
def test_gecersiz_oturum_tokeni_reddedilir(
    uygulama: Flask,
    oturum_tokeni: object,
) -> None:
    """Session içindeki eksik veya geçersiz tokenın kabul edilmediğini doğrular."""
    with uygulama.test_request_context("/"):
        if oturum_tokeni is not None:
            session[CSRF_OTURUM_ANAHTARI] = oturum_tokeni
        assert csrf_token_dogrula("herhangi-bir-token") is False


def test_bos_oturum_tokeni_yeniden_uretilir(uygulama: Flask) -> None:
    """Boş session tokenının güvenli tokenla değiştirildiğini doğrular."""
    with uygulama.test_request_context("/"):
        session[CSRF_OTURUM_ANAHTARI] = "   "
        token = csrf_token_uret()
        assert token.strip()
        assert token != "   "


def test_baska_istemcinin_tokeni_reddedilir(uygulama: Flask) -> None:
    """Bir istemcinin CSRF tokenının başka oturumda kullanılamadığını doğrular."""
    _post_test_route_ekle(uygulama)
    ilk_istemci = uygulama.test_client()
    ikinci_istemci = uygulama.test_client()
    with ilk_istemci.session_transaction() as ilk_oturum:
        ilk_oturum[CSRF_OTURUM_ANAHTARI] = "ilk-istemci-tokeni"
    with ikinci_istemci.session_transaction() as ikinci_oturum:
        ikinci_oturum[CSRF_OTURUM_ANAHTARI] = "ikinci-istemci-tokeni"

    yanit = ikinci_istemci.post(
        "/csrf-test",
        data={"_csrf_token": "ilk-istemci-tokeni"},
    )

    assert yanit.status_code == 400


@pytest.mark.parametrize("gonderilen", ["ğüçersiz", "gecerli-ascii-token"])
def test_unicode_oturum_tokeni_reddedilir(
    uygulama: Flask,
    gonderilen: str,
) -> None:
    """Unicode session tokenının eşleşse bile kabul edilmediğini doğrular."""
    with uygulama.test_request_context("/"):
        session[CSRF_OTURUM_ANAHTARI] = "ğüçersiz"
        assert csrf_token_dogrula(gonderilen) is False


def test_unicode_oturum_tokeni_guvenli_ascii_tokenla_degistirilir(
    uygulama: Flask,
) -> None:
    """Üretim dışı session değerinin token_urlsafe tokenıyla yenilendiğini doğrular."""
    with uygulama.test_request_context("/"):
        session[CSRF_OTURUM_ANAHTARI] = "ğüçersiz"

        token = csrf_token_uret()

        assert token.isascii()
        assert token != "ğüçersiz"
        assert session[CSRF_OTURUM_ANAHTARI] == token


def test_gecerli_ascii_token_kabul_edilir(uygulama: Flask) -> None:
    """Geçerli ASCII tokenın sabit süreli karşılaştırmayla kabulünü doğrular."""
    with uygulama.test_request_context("/"):
        session[CSRF_OTURUM_ANAHTARI] = "gecerli-ascii-token"
        assert csrf_token_dogrula("gecerli-ascii-token") is True
