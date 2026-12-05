"""Her uygulama fabrikası çağrısında ortam yapılandırması üretir."""

import os
from collections.abc import Mapping

GELISTIRME_ORNEK_ANAHTARI = "yalnizca-gelistirme-icin-degistirin"
BELGELENEN_ORNEK_ANAHTAR = "buraya-guclu-bir-anahtar-yazin"
GECERLI_ORTAMLAR = {"development", "testing", "production"}
ORNEK_ANAHTARLAR = {GELISTIRME_ORNEK_ANAHTARI, BELGELENEN_ORNEK_ANAHTAR}
URETIM_ANAHTARI_MINIMUM_UZUNLUK = 32


def yapilandirma_uret() -> dict[str, object]:
    """Güncel ortam değişkenlerinden bağımsız bir yapılandırma döndürür."""
    ortam = os.getenv("APP_ENV", "development").strip().lower()
    if ortam not in GECERLI_ORTAMLAR:
        raise RuntimeError(f"Bilinmeyen APP_ENV değeri: {ortam!r}")

    return {
        "ORTAM": ortam,
        "SECRET_KEY": os.getenv("SECRET_KEY"),
        "VERITABANI": os.getenv("VERITABANI", "data/kampus.db"),
        "TIMEZONE": os.getenv("TIMEZONE", "Europe/Istanbul"),
        "TESTING": ortam == "testing",
        "DEBUG": ortam == "development",
        "SESSION_COOKIE_HTTPONLY": True,
        "SESSION_COOKIE_SAMESITE": "Lax",
        "SESSION_COOKIE_SECURE": ortam == "production",
    }


def yapilandirmayi_dogrula(yapilandirma: Mapping[str, object]) -> None:
    """Ortam ve gizli anahtar güvenlik kurallarını doğrular."""
    ortam = yapilandirma.get("ORTAM")
    if ortam not in GECERLI_ORTAMLAR:
        raise RuntimeError(f"Geçersiz uygulama ortamı: {ortam!r}")

    anahtar = yapilandirma.get("SECRET_KEY")
    if not isinstance(anahtar, str) or not anahtar.strip():
        raise RuntimeError(f"{ortam} ortamı için SECRET_KEY zorunludur.")
    if anahtar.strip() in ORNEK_ANAHTARLAR:
        raise RuntimeError("Örnek SECRET_KEY değeri kullanılamaz.")
    if ortam == "production":
        _uretim_yapilandirmasini_dogrula(yapilandirma, anahtar)


def _uretim_yapilandirmasini_dogrula(
    yapilandirma: Mapping[str, object],
    anahtar: str,
) -> None:
    """Production ortamının güvenlik ayarlarının gevşetilmesini engeller."""
    if len(anahtar.strip()) < URETIM_ANAHTARI_MINIMUM_UZUNLUK:
        raise RuntimeError("Production SECRET_KEY en az 32 karakter olmalıdır.")
    _uretim_bayraklarini_dogrula(yapilandirma)


def _uretim_bayraklarini_dogrula(yapilandirma: Mapping[str, object]) -> None:
    """Production bayraklarını beklenen güvenli değerlerle karşılaştırır."""
    kontroller: tuple[tuple[str, object, str], ...] = (
        ("DEBUG", False, "Production ortamında DEBUG kapalı olmalıdır."),
        ("TESTING", False, "Production ortamında TESTING kapalı olmalıdır."),
        (
            "SESSION_COOKIE_SECURE",
            True,
            "Production oturum çerezi Secure olmalıdır.",
        ),
        (
            "SESSION_COOKIE_HTTPONLY",
            True,
            "Production oturum çerezi HttpOnly olmalıdır.",
        ),
        (
            "SESSION_COOKIE_SAMESITE",
            "Lax",
            "Production oturum çerezi SameSite=Lax olmalıdır.",
        ),
    )
    for alan, beklenen, mesaj in kontroller:
        if yapilandirma.get(alan) != beklenen:
            raise RuntimeError(mesaj)
