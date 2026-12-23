"""Kulüp kabulü için izole B3 verisini genişletir."""

import os
from pathlib import Path

from ornek_veri import kur


def kulup_verisi_kur(yol: Path) -> None:
    """Bağlı yayınları ve uzun metinli ilişkisiz kulübü oluşturur."""
    from veritabani import veritabani_baglantisi

    kur(yol)
    with veritabani_baglantisi(yol) as db:
        db.executemany(
            "INSERT INTO kulupler (id, ad, aciklama) VALUES (?, ?, ?)",
            [
                (1, "Bilim Kulübü", "Bilim ve teknoloji topluluğu."),
                (2, "Uzun" * 30, "Açıklama" * 40),
            ],
        )
        db.execute("UPDATE etkinlikler SET kulup_id=1 WHERE id<>3")
        db.execute("UPDATE etkinlikler SET kulup_id=2 WHERE id=3")


if __name__ == "__main__":
    yol = Path(os.environ["VERITABANI"])
    if yol != Path("/app/data/kampus.db"):
        raise SystemExit("Yalnız izole Docker test veritabanı.")
    kulup_verisi_kur(yol)
