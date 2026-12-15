"""Etkinlik arşivi ve kontenjan için ortak sorgu kuralları."""

import sqlite3
from datetime import datetime

from flask import abort

from zaman import veritabani_metnine


def onayli_katilimci_sayisi(baglanti: sqlite3.Connection, etkinlik_id: int) -> int:
    """Yalnızca onaylanmış katılımları sayar."""
    return int(
        baglanti.execute(
            "SELECT COUNT(*) FROM katilim_basvurulari "
            "WHERE etkinlik_id = ? AND durum = 'onaylandi'",
            (etkinlik_id,),
        ).fetchone()[0]
    )


def kontenjani_dogrula(
    baglanti: sqlite3.Connection, etkinlik_id: int, yeni_kontenjan: int
) -> None:
    """Yazma işlemi içinden çağrıldığında onaylı katılımın altına inmeyi engeller."""
    if yeni_kontenjan < onayli_katilimci_sayisi(baglanti, etkinlik_id):
        abort(409, description="Kontenjan onaylanmış katılımcı sayısından az olamaz.")


def arsiv_etkinliklerini_oku(
    baglanti: sqlite3.Connection, simdi: datetime
) -> list[sqlite3.Row]:
    """Bitişi geçmiş yayımlanmış etkinlikleri ve güncel katılım sayılarını getirir."""
    return baglanti.execute(
        """
        SELECT e.id, e.baslik, e.aciklama, e.konum, e.baslangic_zamani,
               e.bitis_zamani, e.kontenjan, k.ad AS kategori_adi,
               (SELECT COUNT(*) FROM katilim_basvurulari AS b
                WHERE b.etkinlik_id = e.id AND b.durum = 'onaylandi')
               AS katilimci_sayisi
        FROM etkinlikler AS e JOIN kategoriler AS k ON k.id = e.kategori_id
        WHERE e.durum = 'onaylandi' AND e.bitis_zamani <= ?
        ORDER BY e.bitis_zamani DESC, e.id DESC
        """,
        (veritabani_metnine(simdi),),
    ).fetchall()
