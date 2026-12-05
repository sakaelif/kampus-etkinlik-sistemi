"""Ortak ve birbirinden yalıtılmış pytest fixture'ları."""

from pathlib import Path

import pytest
from flask import Flask
from flask.testing import FlaskClient
from werkzeug.security import generate_password_hash

from app import create_app
from veritabani import veritabani_baglantisi, veritabani_baslat


@pytest.fixture
def test_veritabani(tmp_path: Path) -> Path:
    """Her test için şeması kurulmuş bağımsız SQLite dosyası döndürür."""
    yol = tmp_path / "test.db"
    veritabani_baslat(yol)
    return yol


@pytest.fixture
def uygulama(test_veritabani: Path) -> Flask:
    """Geçici veritabanına bağlı bağımsız Flask uygulaması oluşturur."""
    return create_app(
        {
            "TESTING": True,
            "DEBUG": False,
            "SECRET_KEY": "testlere-ozel-guvenli-anahtar",
            "VERITABANI": str(test_veritabani),
            "ORTAM": "testing",
        }
    )


@pytest.fixture
def istemci(uygulama: Flask) -> FlaskClient:
    """Bağımsız Flask test istemcisi döndürür."""
    return uygulama.test_client()


def _kullanici_ekle(
    veritabani: Path,
    ad_soyad: str,
    eposta: str,
    rol: str,
    ogrenci_numarasi: str | None,
    sorumlu_yetkisi: int = 0,
) -> int:
    """Yalnızca fixture'lar için örnek kullanıcı ekler."""
    with veritabani_baglantisi(veritabani) as baglanti:
        imlec = baglanti.execute(
            """
            INSERT INTO kullanicilar (
                ad_soyad, ogrenci_numarasi, eposta, parola_ozeti,
                rol, sorumlu_yetkisi, kayit_tarihi
            ) VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                ad_soyad,
                ogrenci_numarasi,
                eposta,
                generate_password_hash("Test-Parolasi-123"),
                rol,
                sorumlu_yetkisi,
                "2026-01-01T09:00:00Z",
            ),
        )
        kullanici_id = imlec.lastrowid
    assert kullanici_id is not None
    return kullanici_id


@pytest.fixture
def ornek_ogrenci(test_veritabani: Path) -> int:
    """Örnek öğrenci kaydının kimliğini döndürür."""
    return _kullanici_ekle(
        test_veritabani,
        "Örnek Öğrenci",
        "ogrenci@example.test",
        "ogrenci",
        "20260001",
    )


@pytest.fixture
def ornek_sorumlu(test_veritabani: Path) -> int:
    """Sorumlu yetkili örnek öğrencinin kimliğini döndürür."""
    return _kullanici_ekle(
        test_veritabani,
        "Örnek Sorumlu",
        "sorumlu@example.test",
        "ogrenci",
        "20260002",
        1,
    )


@pytest.fixture
def ornek_yonetici(test_veritabani: Path) -> int:
    """Örnek yönetici kaydının kimliğini döndürür."""
    return _kullanici_ekle(
        test_veritabani,
        "Örnek Yönetici",
        "yonetici@example.test",
        "yonetici",
        None,
    )
