"""SQLite bağlantı altyapısının testleri."""

import sqlite3
from contextlib import closing
from pathlib import Path

import pytest

from veritabani import baglan


def test_veritabani_baglantisi_gecici_dosyayi_kullanir(tmp_path: Path) -> None:
    """Test verisinin gerçek uygulama veritabanına yazılmadığını doğrular."""
    # Arrange
    test_veritabani = tmp_path / "test.db"

    # Act
    with closing(baglan(test_veritabani)) as baglanti, baglanti:
        baglanti.execute("CREATE TABLE ornekler (ad TEXT NOT NULL)")
        baglanti.execute("INSERT INTO ornekler (ad) VALUES (?)", ("Deneme",))
        satir = baglanti.execute("SELECT ad FROM ornekler").fetchone()

    # Assert
    assert test_veritabani.exists()
    assert satir is not None
    assert satir["ad"] == "Deneme"


def test_yabanci_anahtar_denetimi_etkindir(tmp_path: Path) -> None:
    """Her yeni bağlantıda yabancı anahtar denetiminin açık olduğunu doğrular."""
    # Arrange
    test_veritabani = tmp_path / "yabanci_anahtar.db"

    # Act
    with closing(baglan(test_veritabani)) as baglanti:
        durum = baglanti.execute("PRAGMA foreign_keys").fetchone()

    # Assert
    assert durum is not None
    assert durum[0] == 1


def test_gecersiz_yabanci_anahtar_reddedilir(tmp_path: Path) -> None:
    """Var olmayan üst kayda bağlı bir satırın eklenemediğini doğrular."""
    # Arrange
    test_veritabani = tmp_path / "gecersiz_yabanci_anahtar.db"

    with closing(baglan(test_veritabani)) as baglanti, baglanti:
        baglanti.execute("CREATE TABLE ust_kayitlar (id INTEGER PRIMARY KEY)")
        baglanti.execute(
            "CREATE TABLE alt_kayitlar ("
            "id INTEGER PRIMARY KEY, "
            "ust_id INTEGER REFERENCES ust_kayitlar(id)"
            ")"
        )

        # Act ve Assert
        with pytest.raises(sqlite3.IntegrityError):
            baglanti.execute("INSERT INTO alt_kayitlar (ust_id) VALUES (?)", (99,))
