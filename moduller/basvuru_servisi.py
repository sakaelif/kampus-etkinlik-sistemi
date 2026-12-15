"""Katılım başvurularına ait veritabanı işlemleri."""

import sqlite3
from pathlib import Path

from veritabani import veritabani_baglantisi


def basvuru_yap(
    veritabani_yolu: Path,
    kullanici_id: int,
    etkinlik_id: int,
    basvuru_tarihi: str,
) -> int:
    """Öğrencinin etkinliğe yeni veya yeniden başvuru yapmasını sağlar."""
    with veritabani_baglantisi(veritabani_yolu) as baglanti:
        baglanti.execute("BEGIN IMMEDIATE")

        etkinlik = baglanti.execute(
            """
            SELECT kontenjan, durum
            FROM etkinlikler
            WHERE id = ?
            """,
            (etkinlik_id,),
        ).fetchone()

        if etkinlik is None or etkinlik["durum"] != "onaylandi":
            raise ValueError("Etkinlik başvuruya açık değil.")

        onayli_sayisi = baglanti.execute(
            """
            SELECT COUNT(*)
            FROM katilim_basvurulari
            WHERE etkinlik_id = ? AND durum = 'onaylandi'
            """,
            (etkinlik_id,),
        ).fetchone()[0]

        if onayli_sayisi >= etkinlik["kontenjan"]:
            raise ValueError("Etkinliğin kontenjanı dolu.")

        mevcut = baglanti.execute(
            """
            SELECT id, durum
            FROM katilim_basvurulari
            WHERE kullanici_id = ? AND etkinlik_id = ?
            """,
            (kullanici_id, etkinlik_id),
        ).fetchone()

        if mevcut is not None:
            if mevcut["durum"] not in ("reddedildi", "iptal_edildi"):
                raise ValueError("Bu etkinliğe zaten başvurdunuz.")

            baglanti.execute(
                """
                UPDATE katilim_basvurulari
                SET durum = 'beklemede',
                    basvuru_tarihi = ?,
                    karar_veren_id = NULL,
                    karar_tarihi = NULL,
                    katilim_numarasi = NULL,
                    qr_token = NULL,
                    yoklama_tarihi = NULL,
                    yoklama_yapan_id = NULL
                WHERE id = ?
                """,
                (basvuru_tarihi, mevcut["id"]),
            )
            return mevcut["id"]

        try:
            imlec = baglanti.execute(
                """
                INSERT INTO katilim_basvurulari (
                    kullanici_id,
                    etkinlik_id,
                    durum,
                    basvuru_tarihi
                )
                VALUES (?, ?, 'beklemede', ?)
                """,
                (kullanici_id, etkinlik_id, basvuru_tarihi),
            )
        except sqlite3.IntegrityError as hata:
            raise ValueError("Başvuru kaydı oluşturulamadı.") from hata

        return int(imlec.lastrowid)
