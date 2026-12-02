"""Flask uygulamasının başlangıç testleri."""

import pytest
from flask.testing import FlaskClient

from app import app


@pytest.fixture
def istemci(monkeypatch: pytest.MonkeyPatch) -> FlaskClient:
    """Yapılandırmayı test sonunda geri alan bir Flask istemcisi oluşturur."""
    monkeypatch.setitem(app.config, "TESTING", True)
    return app.test_client()


def test_ana_sayfa_basariyla_acilir(istemci: FlaskClient) -> None:
    """Ana sayfanın başarılı ve beklenen içerikle döndüğünü doğrular."""
    # Arrange: istemci fixture tarafından hazırlandı.

    # Act
    yanit = istemci.get("/")

    # Assert
    assert yanit.status_code == 200
    assert "Kampüs etkinliklerini" in yanit.get_data(as_text=True)


def test_ana_sayfa_ortak_sablonu_kullanir(istemci: FlaskClient) -> None:
    """Ana sayfanın ortak gezinme ve stil bağlantısını kullandığını doğrular."""
    # Arrange: istemci fixture tarafından hazırlandı.

    # Act
    html = istemci.get("/").get_data(as_text=True)

    # Assert
    assert 'href="/"' in html
    assert 'href="/static/stil.css"' in html
