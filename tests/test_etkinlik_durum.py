"""Etkinlik iptali, arşiv, taslak silme ve kontenjan sınırı testleri."""

from datetime import UTC, datetime
from importlib import import_module
from pathlib import Path

import pytest
from flask.testing import FlaskClient

from guvenlik import CSRF_OTURUM_ANAHTARI
from moduller.etkinlik_kurallari import onayli_katilimci_sayisi
from veritabani import veritabani_baglantisi


def _oturum_ac(istemci: FlaskClient, kullanici_id: int) -> str:
    """Test oturumunu ve CSRF tokenını hazırlar."""
    token = "durum-test-token"
    with istemci.session_transaction() as oturum:
        oturum["kullanici_id"] = kullanici_id
        oturum[CSRF_OTURUM_ANAHTARI] = token
    return token


def _etkinlik_ekle(
    yol: Path,
    kullanici_id: int,
    durum: str = "onaylandi",
    bitis: str = "2027-01-10T13:00:00Z",
) -> int:
    """Bağımsız test veritabanına etkinlik ekler."""
    with veritabani_baglantisi(yol) as baglanti:
        kategori = baglanti.execute("SELECT id FROM kategoriler LIMIT 1").fetchone()[0]
        imlec = baglanti.execute(
            """
            INSERT INTO etkinlikler (
                baslik, aciklama, baslangic_zamani, bitis_zamani, konum,
                kontenjan, kategori_id, olusturan_id, durum, olusturma_tarihi
            ) VALUES (?, 'Açıklama', '2027-01-10T11:00:00Z', ?, 'Salon',
                      10, ?, ?, ?, '2026-12-15T10:00:00Z')
            """,
            (f"Etkinlik {durum} {bitis}", bitis, kategori, kullanici_id, durum),
        )
        kimlik = imlec.lastrowid
    assert kimlik is not None
    return kimlik


def test_iptal_gecmisi_korur(
    istemci: FlaskClient,
    test_veritabani: Path,
    ornek_yonetici: int,
    ornek_ogrenci: int,
) -> None:
    """İptal etkinliği ve başvuru geçmişini korur, ikinci iptali engeller."""
    etkinlik_id = _etkinlik_ekle(test_veritabani, ornek_yonetici)
    with veritabani_baglantisi(test_veritabani) as baglanti:
        baglanti.execute(
            "INSERT INTO katilim_basvurulari "
            "(kullanici_id, etkinlik_id, durum, basvuru_tarihi, "
            "katilim_numarasi, qr_token) "
            "VALUES (?, ?, 'onaylandi', '2026-12-15T10:00:00Z', 'KAT-1', 'QR-1')",
            (ornek_ogrenci, etkinlik_id),
        )
    token = _oturum_ac(istemci, ornek_yonetici)
    yol = f"/yonetici/etkinlikler/{etkinlik_id}/iptal"
    assert (
        istemci.post(yol, data={"iptal_gerekcesi": "Salon kapalı"}).status_code == 400
    )
    assert istemci.post(yol, data={"_csrf_token": token}).status_code == 400
    veri = {"_csrf_token": token, "iptal_gerekcesi": "Salon kapalı"}
    assert istemci.post(yol, data=veri).status_code == 302
    assert istemci.post(yol, data=veri).status_code == 409
    with veritabani_baglantisi(test_veritabani) as baglanti:
        etkinlik = baglanti.execute("SELECT * FROM etkinlikler").fetchone()
        assert etkinlik["durum"] == "iptal_edildi"
        assert etkinlik["iptal_eden_id"] == ornek_yonetici
        assert etkinlik["iptal_gerekcesi"] == "Salon kapalı"
        assert etkinlik["iptal_tarihi"] is not None
        assert onayli_katilimci_sayisi(baglanti, etkinlik_id) == 1
    assert "Salon kapalı" in istemci.get("/yonetici/etkinlikler").get_data(as_text=True)


def test_iptal_yetki_ve_durum(
    istemci: FlaskClient, test_veritabani: Path, ornek_yonetici: int, ornek_ogrenci: int
) -> None:
    """Öğrenci iptal edemez ve taslak iptal edilemez."""
    etkinlik_id = _etkinlik_ekle(test_veritabani, ornek_yonetici, "taslak")
    yol = f"/yonetici/etkinlikler/{etkinlik_id}/iptal"
    token = _oturum_ac(istemci, ornek_ogrenci)
    veri = {"_csrf_token": token, "iptal_gerekcesi": "Gerekçe"}
    assert istemci.post(yol, data=veri).status_code == 403
    _oturum_ac(istemci, ornek_yonetici)
    assert istemci.post(yol, data=veri).status_code == 409
    assert (
        istemci.post("/yonetici/etkinlikler/99999/iptal", data=veri).status_code == 404
    )


def test_taslak_silme_kurallari(
    istemci: FlaskClient, test_veritabani: Path, ornek_yonetici: int, ornek_ogrenci: int
) -> None:
    """Geçmişi olan veya yayımlanmış etkinlik silinmez."""
    taslak = _etkinlik_ekle(test_veritabani, ornek_yonetici, "taslak")
    korunan = _etkinlik_ekle(test_veritabani, ornek_yonetici, "taslak")
    yayin = _etkinlik_ekle(test_veritabani, ornek_yonetici)
    with veritabani_baglantisi(test_veritabani) as baglanti:
        baglanti.execute(
            "INSERT INTO katilim_basvurulari "
            "(kullanici_id, etkinlik_id, durum, basvuru_tarihi) "
            "VALUES (?, ?, 'beklemede', '2026-12-15T10:00:00Z')",
            (ornek_ogrenci, korunan),
        )
    token = _oturum_ac(istemci, ornek_yonetici)
    veri = {"_csrf_token": token}
    assert (
        istemci.post(f"/yonetici/etkinlikler/{taslak}/sil", data=veri).status_code
        == 302
    )
    assert (
        istemci.post(f"/yonetici/etkinlikler/{korunan}/sil", data=veri).status_code
        == 409
    )
    assert (
        istemci.post(f"/yonetici/etkinlikler/{yayin}/sil", data=veri).status_code == 409
    )
    with veritabani_baglantisi(test_veritabani) as baglanti:
        assert baglanti.execute("SELECT COUNT(*) FROM etkinlikler").fetchone()[0] == 2
        assert (
            baglanti.execute("SELECT COUNT(*) FROM katilim_basvurulari").fetchone()[0]
            == 1
        )


def test_arsiv_bitis_siniri(
    istemci: FlaskClient,
    test_veritabani: Path,
    ornek_yonetici: int,
    ornek_ogrenci: int,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Bitiş anı arşive dahildir, gelecekteki ve taslak kayıtlar dışarıda kalır."""
    biten = _etkinlik_ekle(test_veritabani, ornek_yonetici)
    _etkinlik_ekle(test_veritabani, ornek_yonetici, bitis="2027-01-10T13:00:01Z")
    _etkinlik_ekle(test_veritabani, ornek_yonetici, "taslak")
    monkeypatch.setattr(
        import_module("moduller.etkinlik_durum"),
        "utc_simdi",
        lambda: datetime(2027, 1, 10, 13, tzinfo=UTC),
    )
    assert istemci.get("/etkinlikler/arsiv").status_code == 302
    _oturum_ac(istemci, ornek_ogrenci)
    metin = istemci.get("/etkinlikler/arsiv").get_data(as_text=True)
    assert "Etkinlik onaylandi 2027-01-10T13:00:00Z" in metin
    assert "2027-01-10T13:00:01Z" not in metin
    assert "Etkinlik taslak" not in metin
    assert biten > 0


def test_arsiv_bos(istemci: FlaskClient, ornek_ogrenci: int) -> None:
    """Boş arşiv anlaşılır bir mesaj gösterir."""
    _oturum_ac(istemci, ornek_ogrenci)
    assert "Arşivde henüz etkinlik yok" in istemci.get("/etkinlikler/arsiv").get_data(
        as_text=True
    )
