"""Flask uygulama fabrikası ve ortak web altyapısı testleri."""

from pathlib import Path

import pytest
from flask import Flask
from flask.testing import FlaskClient

from app import create_app
from guvenlik import CSRF_OTURUM_ANAHTARI, csrf_token_uret


def test_uygulama_basariyla_olusturulur(uygulama: Flask) -> None:
    """Uygulama fabrikasının bağımsız Flask örneği döndürdüğünü doğrular."""
    assert isinstance(uygulama, Flask)
    assert uygulama.testing is True


def test_ana_sayfa_basariyla_acilir(istemci: FlaskClient) -> None:
    """Ana sayfanın HTTP 200 ve HTML içerikle döndüğünü doğrular."""
    # Arrange: istemci fixture tarafından hazırlandı.

    # Act
    yanit = istemci.get("/")

    # Assert
    assert yanit.status_code == 200
    assert yanit.content_type.startswith("text/html")
    assert "Kampüs etkinliklerini" in yanit.get_data(as_text=True)


def test_ana_sayfa_ortak_sablonu_kullanir(istemci: FlaskClient) -> None:
    """Ana sayfanın ortak gezinme, footer ve stil bağlantısını doğrular."""
    # Arrange: istemci fixture tarafından hazırlandı.

    # Act
    html = istemci.get("/").get_data(as_text=True)

    # Assert
    assert 'href="/"' in html
    assert "<footer>" in html
    assert 'href="/static/css/stil.css"' in html


def test_css_dosyasi_sunulur(istemci: FlaskClient) -> None:
    """Ortak CSS dosyasının doğru içerik türüyle sunulduğunu doğrular."""
    # Act
    yanit = istemci.get("/static/css/stil.css")

    # Assert
    assert yanit.status_code == 200
    assert yanit.content_type.startswith("text/css")


def test_uygulama_orneklerinin_yapilandirmalari_karismaz(tmp_path: Path) -> None:
    """İki uygulama örneğinin yapılandırmasının birbirini etkilemediğini doğrular."""
    # Arrange ve Act
    ilk = create_app(
        {
            "TESTING": True,
            "SECRET_KEY": "ilk-test-anahtari",
            "VERITABANI": str(tmp_path / "ilk.db"),
        }
    )
    ikinci = create_app(
        {
            "TESTING": True,
            "SECRET_KEY": "ikinci-test-anahtari",
            "VERITABANI": str(tmp_path / "ikinci.db"),
        }
    )

    # Assert
    assert ilk.config["SECRET_KEY"] == "ilk-test-anahtari"
    assert ikinci.config["SECRET_KEY"] == "ikinci-test-anahtari"
    assert ilk.config["VERITABANI"] != ikinci.config["VERITABANI"]


def test_test_uygulamasi_gercek_veritabanina_yazmaz(
    uygulama: Flask,
    test_veritabani: Path,
) -> None:
    """Test uygulamasının yalnızca tmp_path veritabanını kullandığını doğrular."""
    assert Path(uygulama.config["VERITABANI"]) == test_veritabani
    assert test_veritabani.exists()


def test_csrf_tokeni_oturumda_uretilir_ve_yeniden_kullanilir(
    uygulama: Flask,
) -> None:
    """CSRF tokenının güvenli üretilip aynı oturumda sabit kaldığını doğrular."""
    with uygulama.test_request_context("/"):
        ilk_token = csrf_token_uret()
        ikinci_token = csrf_token_uret()

    assert len(ilk_token) >= 32
    assert ikinci_token == ilk_token


@pytest.mark.parametrize(
    "token, beklenen_kod",
    [(None, 400), ("yanlis-token", 400), ("gecerli-token", 200)],
    ids=["eksik", "gecersiz", "gecerli"],
)
def test_csrf_korumasi(
    uygulama: Flask,
    token: str | None,
    beklenen_kod: int,
) -> None:
    """POST isteklerinde geçerli ve geçersiz CSRF tokenlarını ayırır."""

    @uygulama.post("/test-form")
    def test_formu() -> str:
        return "tamam"

    istemci = uygulama.test_client()
    with istemci.session_transaction() as oturum:
        oturum[CSRF_OTURUM_ANAHTARI] = "gecerli-token"

    veri = {} if token is None else {"_csrf_token": token}
    yanit = istemci.post("/test-form", data=veri)

    assert yanit.status_code == beklenen_kod
