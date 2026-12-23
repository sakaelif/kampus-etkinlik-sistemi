"""Yönetici paneli için mevcut SQLite kayıtlarından salt okunur sayımlar."""

import sqlite3

from zaman import utc_simdi, veritabani_metnine


def istatistikleri_oku(baglanti: sqlite3.Connection) -> dict[str, object]:
    """Kullanıcı, etkinlik, dağılım, katılım ve öneri istatistiklerini hesaplar."""
    kullanicilar = baglanti.execute(
        """
        SELECT COUNT(*) AS toplam,
               COUNT(CASE WHEN rol = ? THEN 1 END) AS ogrenci,
               COUNT(CASE WHEN rol = ? THEN 1 END) AS yonetici,
               COUNT(CASE WHEN rol = ? AND sorumlu_yetkisi = 1 THEN 1 END) AS sorumlu
        FROM kullanicilar
        """,
        ("ogrenci", "yonetici", "ogrenci"),
    ).fetchone()
    simdi = veritabani_metnine(utc_simdi())
    etkinlikler = baglanti.execute(
        """
        SELECT COUNT(*) AS toplam,
               COUNT(CASE WHEN durum = ? THEN 1 END) AS taslak,
               COUNT(CASE WHEN durum = ? THEN 1 END) AS onay_bekliyor,
               COUNT(CASE WHEN durum = ? THEN 1 END) AS onaylandi,
               COUNT(CASE WHEN durum = ? THEN 1 END) AS reddedildi,
               COUNT(CASE WHEN durum = ? THEN 1 END) AS duzeltme_bekliyor,
               COUNT(CASE WHEN durum = ? THEN 1 END) AS iptal_edildi,
               COUNT(CASE WHEN durum = ? AND bitis_zamani > ? THEN 1 END) AS aktif,
               COUNT(CASE WHEN durum = ? AND bitis_zamani <= ? THEN 1 END) AS gecmis,
               COUNT(CASE WHEN kulup_id IS NULL THEN 1 END) AS kulupsuz
        FROM etkinlikler
        """,
        (
            "taslak",
            "onay_bekliyor",
            "onaylandi",
            "reddedildi",
            "duzeltme_bekliyor",
            "iptal_edildi",
            "onaylandi",
            simdi,
            "onaylandi",
            simdi,
        ),
    ).fetchone()
    kategoriler = baglanti.execute(
        """
        SELECT k.id, k.ad, COUNT(e.id) AS sayi
        FROM kategoriler AS k LEFT JOIN etkinlikler AS e ON e.kategori_id = k.id
        GROUP BY k.id, k.ad ORDER BY k.ad, k.id
        """
    ).fetchall()
    kulupler = baglanti.execute(
        """
        SELECT k.id, k.ad, COUNT(e.id) AS sayi
        FROM kulupler AS k LEFT JOIN etkinlikler AS e ON e.kulup_id = k.id
        GROUP BY k.id, k.ad ORDER BY k.ad, k.id
        """
    ).fetchall()
    basvurular = baglanti.execute(
        """
        SELECT COUNT(*) AS toplam,
               COUNT(CASE WHEN durum = ? THEN 1 END) AS beklemede,
               COUNT(CASE WHEN durum = ? THEN 1 END) AS onaylandi,
               COUNT(CASE WHEN durum = ? THEN 1 END) AS reddedildi,
               COUNT(CASE WHEN durum = ? THEN 1 END) AS iptal_edildi,
               COUNT(CASE WHEN durum = ? AND yoklama_tarihi IS NOT NULL
                          AND yoklama_yapan_id IS NOT NULL THEN 1 END) AS yoklama
        FROM katilim_basvurulari
        """,
        ("beklemede", "onaylandi", "reddedildi", "iptal_edildi", "onaylandi"),
    ).fetchone()
    oneriler = baglanti.execute(
        """
        SELECT COUNT(*) AS toplam,
               COUNT(CASE WHEN durum = ? THEN 1 END) AS beklemede,
               COUNT(CASE WHEN durum = ? THEN 1 END) AS kabul_edildi,
               COUNT(CASE WHEN durum = ? THEN 1 END) AS reddedildi
        FROM etkinlik_onerileri
        """,
        ("beklemede", "kabul_edildi", "reddedildi"),
    ).fetchone()
    return {
        "kullanicilar": kullanicilar,
        "etkinlikler": etkinlikler,
        "kategoriler": kategoriler,
        "kulupler": kulupler,
        "basvurular": basvurular,
        "oneriler": oneriler,
    }
