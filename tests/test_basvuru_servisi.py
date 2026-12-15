"""Katılım başvurusu servis testleri."""

from pathlib import Path
import pytest
from moduller.basvuru_servisi import basvuru_yap
from veritabani import veritabani_baglantisi


def test_ogrenci_etkinlige_basvuru_yapabilir(
    test_veritabani: Path,
    ornek_ogrenci: int,
) -> None:
    """Öğrencinin başvurusunun beklemede oluşturulduğunu doğrular."""

    # Arrange: Örnek etkinliği oluştur.
    with veritabani_baglantisi(test_veritabani) as baglanti:
        kategori_id = baglanti.execute("SELECT id FROM kategoriler LIMIT 1").fetchone()[
            "id"
        ]

        imlec = baglanti.execute(
            """
            INSERT INTO etkinlikler (
                baslik,
                aciklama,
                baslangic_zamani,
                bitis_zamani,
                konum,
                kontenjan,
                kategori_id,
                olusturan_id,
                durum,
                olusturma_tarihi
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                "Python Atölyesi",
                "Javascript kodlama atölyesi.",
                "2027-01-10T10:00:00Z",
                "2027-01-10T12:00:00Z",
                "Afyon Kocatepe Üniversitesi",
                30,
                kategori_id,
                ornek_ogrenci,
                "onaylandi",
                "2026-12-12T10:00:00Z",
            ),
        )
        etkinlik_id = int(imlec.lastrowid)

    # Act: Başvuru yap.
    basvuru_id = basvuru_yap(
        test_veritabani,
        ornek_ogrenci,
        etkinlik_id,
        "2026-12-12T11:00:00Z",
    )

    # Assert: Başvurunun veritabanına kaydedildiğini doğrula.
    with veritabani_baglantisi(test_veritabani) as baglanti:
        basvuru = baglanti.execute(
            "SELECT * FROM katilim_basvurulari WHERE id = ?",
            (basvuru_id,),
        ).fetchone()

    assert basvuru is not None
    assert basvuru["kullanici_id"] == ornek_ogrenci
    assert basvuru["etkinlik_id"] == etkinlik_id
    assert basvuru["durum"] == "beklemede"


def test_ogrenci_ayni_etkinlige_ikinci_kez_basvuramaz(
    test_veritabani: Path,
    ornek_ogrenci: int,
) -> None:
    """Bekleyen başvurunun tekrar oluşturulmasını engeller."""

    with veritabani_baglantisi(test_veritabani) as baglanti:
        kategori_id = baglanti.execute("SELECT id FROM kategoriler LIMIT 1").fetchone()[
            "id"
        ]

        imlec = baglanti.execute(
            """
            INSERT INTO etkinlikler (
                baslik, aciklama, baslangic_zamani, bitis_zamani,
                konum, kontenjan, kategori_id, olusturan_id,
                durum, olusturma_tarihi
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                "SQL Atölyesi",
                "SQL eğitimi.",
                "2027-01-10T10:00:00Z",
                "2027-01-10T12:00:00Z",
                "Afyon Kocatepe Üniversitesi",
                20,
                kategori_id,
                ornek_ogrenci,
                "onaylandi",
                "2026-12-12T10:00:00Z",
            ),
        )
        etkinlik_id = int(imlec.lastrowid)

    basvuru_yap(
        test_veritabani,
        ornek_ogrenci,
        etkinlik_id,
        "2026-12-12T11:00:00Z",
    )

    with pytest.raises(ValueError, match="zaten başvurdunuz"):
        basvuru_yap(
            test_veritabani,
            ornek_ogrenci,
            etkinlik_id,
            "2026-12-12T12:00:00Z",
        )


def test_kontenjan_doldugunda_basvuru_engellenir(
    test_veritabani: Path,
    ornek_ogrenci: int,
    ornek_sorumlu: int,
) -> None:
    """Kontenjan dolduğunda yeni başvuru yapılmasını engeller."""

    with veritabani_baglantisi(test_veritabani) as baglanti:
        kategori_id = baglanti.execute("SELECT id FROM kategoriler LIMIT 1").fetchone()[
            "id"
        ]

        imlec = baglanti.execute(
            """
            INSERT INTO etkinlikler (
                baslik, aciklama, baslangic_zamani, bitis_zamani,
                konum, kontenjan, kategori_id, olusturan_id,
                durum, olusturma_tarihi
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                "Veritabanı Atölyesi",
                "Veritabanı eğitimi.",
                "2027-01-10T10:00:00Z",
                "2027-01-10T12:00:00Z",
                "Üniversite",
                1,
                kategori_id,
                ornek_sorumlu,
                "onaylandi",
                "2026-12-12T10:00:00Z",
            ),
        )
        etkinlik_id = int(imlec.lastrowid)

        baglanti.execute(
            """
          
INSERT INTO katilim_basvurulari (
    kullanici_id,
    etkinlik_id,
    durum,
    basvuru_tarihi,
    katilim_numarasi,
    qr_token
)
VALUES (?, ?, 'onaylandi', ?, ?, ?)



            """,
            (
                ornek_sorumlu,
                etkinlik_id,
                "2026-12-12T11:00:00Z",
                "KAT-TEST-001",
                "test-qr-token-001",
            ),
        )

    with pytest.raises(ValueError, match="kontenjanı dolu"):
        basvuru_yap(
            test_veritabani,
            ornek_ogrenci,
            etkinlik_id,
            "2026-12-12T12:00:00Z",
        )


def test_reddedilen_basvuru_yeniden_yapilabilir(
    test_veritabani: Path,
    ornek_ogrenci: int,
) -> None:
    """Reddedilen başvurunun yeni kayıt oluşturmadan yenilendiğini doğrular."""

    with veritabani_baglantisi(test_veritabani) as baglanti:
        kategori_id = baglanti.execute("SELECT id FROM kategoriler LIMIT 1").fetchone()[
            "id"
        ]

        imlec = baglanti.execute(
            """
            INSERT INTO etkinlikler (
                baslik, aciklama, baslangic_zamani, bitis_zamani,
                konum, kontenjan, kategori_id, olusturan_id,
                durum, olusturma_tarihi
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                "Web Geliştirme",
                "HTML ve CSS atölyesi.",
                "2027-01-10T10:00:00Z",
                "2027-01-10T12:00:00Z",
                "Üniversite",
                20,
                kategori_id,
                ornek_ogrenci,
                "onaylandi",
                "2026-12-12T10:00:00Z",
            ),
        )
        etkinlik_id = int(imlec.lastrowid)

        imlec = baglanti.execute(
            """
            INSERT INTO katilim_basvurulari (
                kullanici_id, etkinlik_id, durum, basvuru_tarihi
            )
            VALUES (?, ?, 'reddedildi', ?)
            """,
            (
                ornek_ogrenci,
                etkinlik_id,
                "2026-12-11T10:00:00Z",
            ),
        )
        eski_basvuru_id = int(imlec.lastrowid)

    yeni_basvuru_id = basvuru_yap(
        test_veritabani,
        ornek_ogrenci,
        etkinlik_id,
        "2026-12-12T12:00:00Z",
    )

    with veritabani_baglantisi(test_veritabani) as baglanti:
        basvuru_sayisi = baglanti.execute(
            """
            SELECT COUNT(*)
            FROM katilim_basvurulari
            WHERE kullanici_id = ? AND etkinlik_id = ?
            """,
            (ornek_ogrenci, etkinlik_id),
        ).fetchone()[0]

        basvuru = baglanti.execute(
            "SELECT * FROM katilim_basvurulari WHERE id = ?",
            (yeni_basvuru_id,),
        ).fetchone()

    assert yeni_basvuru_id == eski_basvuru_id
    assert basvuru_sayisi == 1
    assert basvuru["durum"] == "beklemede"
    assert basvuru["basvuru_tarihi"] == "2026-12-12T12:00:00Z"
