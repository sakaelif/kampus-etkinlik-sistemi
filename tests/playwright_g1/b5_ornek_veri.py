"""B5 kabulü için örnek istatistik kayıtları ve sonuç denetimi."""

import os
from pathlib import Path

from b4_ornek_veri import kulup_verisi_kur


def b5_verisi_kur(yol: Path) -> None:
    """B4 verisine geçmiş yoklama, bekleyen başvuru ve öneriler ekler."""
    from veritabani import veritabani_baglantisi

    kulup_verisi_kur(yol)
    with veritabani_baglantisi(yol) as db:
        ogrenci = db.execute(
            "SELECT id FROM kullanicilar WHERE rol='ogrenci'"
        ).fetchone()[0]
        admin = db.execute(
            "SELECT id FROM kullanicilar WHERE rol='yonetici'"
        ).fetchone()[0]
        db.execute(
            """INSERT INTO katilim_basvurulari(
               kullanici_id, etkinlik_id, durum, basvuru_tarihi,
               katilim_numarasi, qr_token, yoklama_tarihi, yoklama_yapan_id)
               SELECT ?, id, 'onaylandi', '2026-01-01T09:00:00Z',
               'B5-1', 'B5-Q1', baslangic_zamani, ?
               FROM etkinlikler WHERE id=1""",
            (ogrenci, admin),
        )
        db.execute(
            """INSERT INTO katilim_basvurulari(
               kullanici_id, etkinlik_id, durum, basvuru_tarihi)
               VALUES (?, 3, 'beklemede', '2026-01-01T09:00:00Z')""",
            (ogrenci,),
        )
        db.executemany(
            """INSERT INTO etkinlik_onerileri(
               kullanici_id, baslik, aciklama, kategori_id, durum, olusturma_tarihi)
               VALUES (?, ?, 'Örnek öneri', 1, ?, '2026-01-01T09:00:00Z')""",
            [(ogrenci, d, d) for d in ("beklemede", "kabul_edildi", "reddedildi")],
        )


def b5_sonucu_dogrula(yol: Path) -> None:
    """Dört yeni hesabın ve korunmuş örnek kayıtların bütünlüğünü doğrular."""
    from ornek_veri import PAROLA
    from werkzeug.security import check_password_hash

    from veritabani import veritabani_baglantisi

    with veritabani_baglantisi(yol) as db:
        kayitlar = db.execute(
            "SELECT * FROM kullanicilar WHERE eposta LIKE ?", ("b5-%@example.test",)
        ).fetchall()
        assert len(kayitlar) == 4
        for kayit in kayitlar:
            assert kayit["rol"] == "ogrenci" and kayit["sorumlu_yetkisi"] == 0
            assert check_password_hash(kayit["parola_ozeti"], PAROLA)
        assert db.execute("SELECT count(*) FROM kullanicilar").fetchone()[0] == 6
        assert db.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
        assert db.execute("PRAGMA foreign_key_check").fetchall() == []


if __name__ == "__main__":
    yol = Path(os.environ["VERITABANI"])
    if yol != Path("/app/data/kampus.db"):
        raise SystemExit("Yalnız izole Docker test veritabanı.")
    b5_verisi_kur(yol)
