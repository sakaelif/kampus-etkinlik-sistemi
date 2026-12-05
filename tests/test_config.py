"""Ortam bazlı uygulama yapılandırması testleri."""

from pathlib import Path

import pytest

from app import create_app


def _ortami_ayarla(
    monkeypatch: pytest.MonkeyPatch,
    ortam: str,
    anahtar: str | None,
) -> None:
    """Test için yalnızca gerekli ortam değişkenlerini ayarlar."""
    monkeypatch.setenv("APP_ENV", ortam)
    if anahtar is None:
        monkeypatch.delenv("SECRET_KEY", raising=False)
    else:
        monkeypatch.setenv("SECRET_KEY", anahtar)


@pytest.mark.parametrize(
    "ortam, testing, debug, secure",
    [
        ("development", False, True, False),
        ("testing", True, False, False),
        ("production", False, False, True),
    ],
)
def test_ortam_yapilandirmalari_ayrilir(
    monkeypatch: pytest.MonkeyPatch,
    ortam: str,
    testing: bool,
    debug: bool,
    secure: bool,
) -> None:
    """Development, testing ve production ayarlarını doğrular."""
    _ortami_ayarla(monkeypatch, ortam, f"{ortam}-icin-guclu-test-anahtari")

    uygulama = create_app()

    assert uygulama.config["ORTAM"] == ortam
    assert uygulama.testing is testing
    assert uygulama.debug is debug
    assert uygulama.config["SESSION_COOKIE_SECURE"] is secure
    assert uygulama.config["SESSION_COOKIE_HTTPONLY"] is True
    assert uygulama.config["SESSION_COOKIE_SAMESITE"] == "Lax"


def test_bilinmeyen_ortam_reddedilir(monkeypatch: pytest.MonkeyPatch) -> None:
    """Bilinmeyen APP_ENV değerinin development'a düşmediğini doğrular."""
    _ortami_ayarla(monkeypatch, "bilinmeyen", "guclu-test-anahtari")

    with pytest.raises(RuntimeError, match="Bilinmeyen APP_ENV"):
        create_app()


def test_gecersiz_test_ortami_override_de_reddedilir(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Fabrika override'ının da desteklenen ortamlarla sınırlı olduğunu doğrular."""
    _ortami_ayarla(monkeypatch, "testing", "guclu-test-anahtari")

    with pytest.raises(RuntimeError, match="Geçersiz uygulama ortamı"):
        create_app({"ORTAM": "gecersiz"})


@pytest.mark.parametrize(
    "anahtar",
    [
        None,
        "",
        "   ",
        "yalnizca-gelistirme-icin-degistirin",
        "buraya-guclu-bir-anahtar-yazin",
    ],
    ids=["yok", "bos", "bosluk", "development-ornegi", "belgelenen-ornek"],
)
def test_uretimde_gecersiz_gizli_anahtar_reddedilir(
    monkeypatch: pytest.MonkeyPatch,
    anahtar: str | None,
) -> None:
    """Üretimde eksik, boş veya örnek SECRET_KEY değerlerini reddeder."""
    _ortami_ayarla(monkeypatch, "production", anahtar)

    with pytest.raises(RuntimeError, match="SECRET_KEY"):
        create_app()


def test_development_ortaminda_anahtar_zorunludur(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Development ortamında bilinen sabit fallback kullanılmadığını doğrular."""
    _ortami_ayarla(monkeypatch, "development", None)

    with pytest.raises(RuntimeError, match="SECRET_KEY"):
        create_app()


def test_gecerli_uretim_anahtariyla_debug_kapali_acilir(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Geçerli üretim anahtarıyla güvenli üretim ayarlarını doğrular."""
    _ortami_ayarla(monkeypatch, "production", "uretime-ozel-cok-guclu-anahtar-123")

    uygulama = create_app()

    assert uygulama.debug is False
    assert uygulama.testing is False
    assert uygulama.config["SESSION_COOKIE_SECURE"] is True


@pytest.mark.parametrize(
    "uzunluk, gecerli",
    [(31, False), (32, True)],
    ids=["otuz-bir", "otuz-iki"],
)
def test_uretim_anahtari_uzunluk_siniri(
    monkeypatch: pytest.MonkeyPatch,
    uzunluk: int,
    gecerli: bool,
) -> None:
    """Production SECRET_KEY için 31/32 karakter sınırını doğrular."""
    _ortami_ayarla(monkeypatch, "production", "x" * uzunluk)

    if gecerli:
        assert create_app().config["SECRET_KEY"] == "x" * uzunluk
    else:
        with pytest.raises(RuntimeError, match="en az 32"):
            create_app()


@pytest.mark.parametrize(
    "alan, deger, mesaj",
    [
        ("DEBUG", True, "DEBUG"),
        ("TESTING", True, "TESTING"),
        ("SESSION_COOKIE_SECURE", False, "Secure"),
        ("SESSION_COOKIE_HTTPONLY", False, "HttpOnly"),
        ("SESSION_COOKIE_SAMESITE", "None", "SameSite"),
    ],
)
def test_uretim_guvenlik_override_degerleri_reddedilir(
    monkeypatch: pytest.MonkeyPatch,
    alan: str,
    deger: object,
    mesaj: str,
) -> None:
    """Test override'larının production güvenliğini gevşetemediğini doğrular."""
    _ortami_ayarla(monkeypatch, "production", "x" * 32)

    with pytest.raises(RuntimeError, match=mesaj):
        create_app({alan: deger})


def test_yeni_fabrika_cagrisi_guncel_ortam_degiskenlerini_okur(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    """Import anı değerlerinin sonraki uygulamalara sızmadığını doğrular."""
    _ortami_ayarla(monkeypatch, "development", "ilk-guclu-anahtar")
    monkeypatch.setenv("VERITABANI", str(tmp_path / "ilk.db"))
    monkeypatch.setenv("TIMEZONE", "Europe/Istanbul")
    ilk = create_app()

    monkeypatch.setenv("SECRET_KEY", "ikinci-guclu-anahtar")
    monkeypatch.setenv("VERITABANI", str(tmp_path / "ikinci.db"))
    monkeypatch.setenv("TIMEZONE", "UTC")
    ikinci = create_app()

    assert ilk.config["SECRET_KEY"] == "ilk-guclu-anahtar"
    assert ikinci.config["SECRET_KEY"] == "ikinci-guclu-anahtar"
    assert ilk.config["VERITABANI"] != ikinci.config["VERITABANI"]
    assert ilk.config["TIMEZONE"] == "Europe/Istanbul"
    assert ikinci.config["TIMEZONE"] == "UTC"


def test_test_yapilandirmasi_normal_uygulamaya_sizmaz(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Test override değerlerinin sonraki fabrika çağrısını etkilemediğini doğrular."""
    _ortami_ayarla(monkeypatch, "development", "normal-guclu-anahtar")
    test_uygulamasi = create_app(
        {"ORTAM": "testing", "TESTING": True, "DEBUG": False, "SECRET_KEY": "test"}
    )
    normal_uygulama = create_app()

    assert test_uygulamasi.testing is True
    assert normal_uygulama.testing is False
    assert normal_uygulama.debug is True
