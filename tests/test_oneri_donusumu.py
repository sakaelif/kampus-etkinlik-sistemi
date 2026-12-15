"""Kabul edilen öğrenci önerilerinin etkinliğe dönüşüm testleri."""

import sqlite3
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest
from flask import Flask
from flask.testing import FlaskClient

from guvenlik import CSRF_OTURUM_ANAHTARI
from veritabani import veritabani_baglantisi


def _oturum_ac(istemci: FlaskClient, kimlik: int) -> str:
    """Test kullanıcısı için oturum ve CSRF tokenı oluşturur."""
    token = "oneri-donusum-test-token"
    with istemci.session_transaction() as oturum:
        oturum["kullanici_id"] = kimlik
        oturum[CSRF_OTURUM_ANAHTARI] = token
    return token


def _oneri_ekle(yol: Path, ogrenci: int, durum: str = "kabul_edildi") -> int:
    """Geçici veritabanına belirtilen durumda bir öneri ekler."""
    with veritabani_baglantisi(yol) as baglanti:
        kategori = baglanti.execute(
            "SELECT id FROM kategoriler WHERE ad = 'Teknoloji'"
        ).fetchone()
        assert kategori is not None
        imlec = baglanti.execute(
            """
            INSERT INTO etkinlik_onerileri
                (kullanici_id, baslik, aciklama, kategori_id, durum, olusturma_tarihi)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (
                ogrenci,
                "Bilim Söyleşisi",
                "Öğrenci önerisi",
                kategori["id"],
                durum,
                "2026-01-01T09:00:00Z",
            ),
        )
        assert imlec.lastrowid is not None
        return imlec.lastrowid


def _form(yol: Path, token: str) -> dict[str, str]:
    """Geçerli etkinlik formunu ve CSRF tokenını döndürür."""
    with veritabani_baglantisi(yol) as baglanti:
        kategori = baglanti.execute(
            "SELECT id FROM kategoriler WHERE ad = 'Teknoloji'"
        ).fetchone()
        assert kategori is not None
    return {
        "_csrf_token": token,
        "baslik": "Bilim Söyleşisi",
        "aciklama": "Öğrenci önerisi",
        "kategori_id": str(kategori["id"]),
        "kulup_id": "",
        "konum": "Konferans Salonu",
        "kontenjan": "30",
        "baslangic_zamani": "2027-01-10T14:00",
        "bitis_zamani": "2027-01-10T16:00",
    }


def test_kabul_edilen_oneri_onaya_gider_ve_sorumlu_atanir(
    istemci: FlaskClient, test_veritabani: Path, ornek_ogrenci: int, ornek_sorumlu: int
) -> None:
    """Öneri formu doldurur, bağlantı ve öz atama birlikte kaydedilir."""
    oneri = _oneri_ekle(test_veritabani, ornek_ogrenci)
    token = _oturum_ac(istemci, ornek_sorumlu)
    adres = f"/sorumlu/oneriler/{oneri}/etkinlik-olustur"
    assert "Bilim Söyleşisi" in istemci.get("/sorumlu").get_data(as_text=True)
    form = istemci.get(adres)
    assert form.status_code == 200
    assert "Bilim Söyleşisi" in form.get_data(as_text=True)
    yanit = istemci.post(adres, data=_form(test_veritabani, token))
    assert yanit.status_code == 302
    with veritabani_baglantisi(test_veritabani) as baglanti:
        kayit = baglanti.execute(
            """
            SELECT e.*, es.kullanici_id AS sorumlu_id, es.atayan_id
            FROM etkinlik_onerileri AS o
            JOIN etkinlikler AS e ON e.id = o.etkinlik_id
            JOIN etkinlik_sorumlulari AS es ON es.etkinlik_id = e.id
            WHERE o.id = ?
            """,
            (oneri,),
        ).fetchone()
    assert kayit is not None
    assert kayit["durum"] == "onay_bekliyor"
    assert (
        kayit["olusturan_id"]
        == kayit["sorumlu_id"]
        == kayit["atayan_id"]
        == ornek_sorumlu
    )
    assert kayit["baslangic_zamani"] == "2027-01-10T11:00:00Z"
    assert istemci.post(adres, data=_form(test_veritabani, token)).status_code == 409
    assert istemci.get(adres).status_code == 409
    assert adres not in istemci.get("/sorumlu").get_data(as_text=True)


@pytest.mark.parametrize("durum", ["beklemede", "reddedildi"])
def test_kabul_edilmeyen_oneri_donusturulemez(
    istemci: FlaskClient,
    test_veritabani: Path,
    ornek_ogrenci: int,
    ornek_sorumlu: int,
    durum: str,
) -> None:
    """Bekleyen ve reddedilen önerilere GET ve POST erişimi engellenir."""
    oneri = _oneri_ekle(test_veritabani, ornek_ogrenci, durum)
    token = _oturum_ac(istemci, ornek_sorumlu)
    adres = f"/sorumlu/oneriler/{oneri}/etkinlik-olustur"
    assert istemci.get(adres).status_code == 409
    assert istemci.post(adres, data=_form(test_veritabani, token)).status_code == 409
    assert "Bilim Söyleşisi" not in istemci.get("/sorumlu").get_data(as_text=True)


def test_yetki_csrf_ve_olmayan_oneri_denetlenir(
    istemci: FlaskClient,
    test_veritabani: Path,
    ornek_ogrenci: int,
    ornek_sorumlu: int,
    ornek_yonetici: int,
) -> None:
    """Anonim, yetkisiz ve CSRF'siz istekler dönüşüm yapamaz."""
    oneri = _oneri_ekle(test_veritabani, ornek_ogrenci)
    adres = f"/sorumlu/oneriler/{oneri}/etkinlik-olustur"
    assert istemci.get(adres).status_code == 302
    for kimlik in (ornek_ogrenci, ornek_yonetici):
        token = _oturum_ac(istemci, kimlik)
        assert istemci.get(adres).status_code == 403
        assert (
            istemci.post(adres, data=_form(test_veritabani, token)).status_code == 403
        )
    token = _oturum_ac(istemci, ornek_sorumlu)
    assert istemci.get("/sorumlu/oneriler/999999/etkinlik-olustur").status_code == 404
    veri = _form(test_veritabani, token)
    del veri["_csrf_token"]
    assert istemci.post(adres, data=veri).status_code == 400


def test_form_gecersizse_veya_yetki_kaldirilirsa_kayit_yapilmaz(
    istemci: FlaskClient, test_veritabani: Path, ornek_ogrenci: int, ornek_sorumlu: int
) -> None:
    """Form doğrulaması ve POST anındaki güncel yetki denetimi kayıtları korur."""
    oneri = _oneri_ekle(test_veritabani, ornek_ogrenci)
    token = _oturum_ac(istemci, ornek_sorumlu)
    adres = f"/sorumlu/oneriler/{oneri}/etkinlik-olustur"
    veri = _form(test_veritabani, token)
    veri["kontenjan"] = "0"
    assert istemci.post(adres, data=veri).status_code == 400
    assert istemci.get(adres).status_code == 200
    with veritabani_baglantisi(test_veritabani) as baglanti:
        baglanti.execute(
            "UPDATE kullanicilar SET sorumlu_yetkisi = 0 WHERE id = ?", (ornek_sorumlu,)
        )
    assert istemci.post(adres, data=_form(test_veritabani, token)).status_code == 403
    with veritabani_baglantisi(test_veritabani) as baglanti:
        assert baglanti.execute("SELECT COUNT(*) FROM etkinlikler").fetchone()[0] == 0
        assert (
            baglanti.execute(
                "SELECT etkinlik_id FROM etkinlik_onerileri WHERE id = ?", (oneri,)
            ).fetchone()[0]
            is None
        )


def test_baglanti_yazimi_basarisizsa_etkinlik_ve_atama_geri_alinir(
    istemci: FlaskClient, test_veritabani: Path, ornek_ogrenci: int, ornek_sorumlu: int
) -> None:
    """Öneri bağlantısı yazılamazsa önceki eklemeler geri alınır."""
    oneri = _oneri_ekle(test_veritabani, ornek_ogrenci)
    token = _oturum_ac(istemci, ornek_sorumlu)
    with veritabani_baglantisi(test_veritabani) as baglanti:
        baglanti.execute(
            """
            CREATE TRIGGER oneri_test_hatasi BEFORE UPDATE OF etkinlik_id
            ON etkinlik_onerileri BEGIN SELECT RAISE(ABORT, 'test hatası'); END
            """
        )
    with pytest.raises(sqlite3.IntegrityError):
        istemci.post(
            f"/sorumlu/oneriler/{oneri}/etkinlik-olustur",
            data=_form(test_veritabani, token),
        )
    with veritabani_baglantisi(test_veritabani) as baglanti:
        assert baglanti.execute("SELECT COUNT(*) FROM etkinlikler").fetchone()[0] == 0
        assert (
            baglanti.execute("SELECT COUNT(*) FROM etkinlik_sorumlulari").fetchone()[0]
            == 0
        )
        assert (
            baglanti.execute(
                "SELECT etkinlik_id FROM etkinlik_onerileri WHERE id = ?", (oneri,)
            ).fetchone()[0]
            is None
        )


def test_es_zamanli_istekler_tek_etkinlik_olusturur(
    uygulama: Flask, test_veritabani: Path, ornek_ogrenci: int, ornek_sorumlu: int
) -> None:
    """Aynı öneriye paralel iki POST yalnızca bir etkinlik üretir."""
    oneri = _oneri_ekle(test_veritabani, ornek_ogrenci)

    def gonder(_: int) -> int:
        with uygulama.test_client() as istemci:
            token = _oturum_ac(istemci, ornek_sorumlu)
            return istemci.post(
                f"/sorumlu/oneriler/{oneri}/etkinlik-olustur",
                data=_form(test_veritabani, token),
            ).status_code

    with ThreadPoolExecutor(max_workers=2) as havuz:
        sonuclar = list(havuz.map(gonder, range(2)))
    assert sorted(sonuclar) == [302, 409]
    with veritabani_baglantisi(test_veritabani) as baglanti:
        assert baglanti.execute("SELECT COUNT(*) FROM etkinlikler").fetchone()[0] == 1
        assert (
            baglanti.execute("SELECT COUNT(*) FROM etkinlik_sorumlulari").fetchone()[0]
            == 1
        )
