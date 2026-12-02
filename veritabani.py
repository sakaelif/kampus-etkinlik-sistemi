"""SQLite veritabanı bağlantısı için ortak yardımcılar."""

import sqlite3
from pathlib import Path


def baglan(veritabani_yolu: str | Path) -> sqlite3.Connection:
    """Verilen SQLite dosyasına yabancı anahtar denetimiyle bağlanır."""
    baglanti = sqlite3.connect(str(veritabani_yolu))
    baglanti.row_factory = sqlite3.Row
    baglanti.execute("PRAGMA foreign_keys = ON")
    return baglanti
