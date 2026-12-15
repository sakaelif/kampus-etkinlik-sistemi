"""Etkinliğe özel sorumlu atama ve kaldırma testleri."""

from pathlib import Path

import pytest
from flask.testing import FlaskClient

from guvenlik import CSRF_OTURUM_ANAHTARI
from veritabani import veritabani_baglantisi


def _oturum_ac(istemci: FlaskClient, kullanici_id: int) -> str:
    """Test kullanıcısının oturumunu ve CSRF tokenını hazırlar."""
    token = "test-atama-csrf"
    with istemci.session_transaction() as oturum:
        oturum["kullanici_id"] = kullanici_id
        oturum[CSRF_OTURUM_ANAHTARI] = token
    return token


@pytest.fixture
def etkinlik_id(test_veritabani: Path, ornek_yonetici: int) -> int:
    """Atama testleri için geçici veritabanına bir taslak ekler."""
    with veritabani_baglantisi(test_veritabani) as baglanti:
        kategori = baglanti.execute("SELECT id FROM kategoriler LIMIT 1").fetchone()[0]
        imlec = baglanti.execute(
            """
            INSERT INTO etkinlikler (
                baslik, aciklama, baslangic_zamani, bitis_zamani, konum,
                kontenjan, kategori_id, olusturan_id, durum, olusturma_tarihi
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                "Atama etkinliği",
                "Açıklama",
                "2027-01-10T11:00:00Z",
                "2027-01-10T13:00:00Z",
                "Salon",
                20,
                kategori,
                ornek_yonetici,
                "taslak",
                "2026-12-15T10:00:00Z",
            ),
        )
        kimlik = imlec.lastrowid
    assert kimlik is not None
    return kimlik


def test_yonetici_sorumlu_atar_tekrari_onler_ve_kaldirir(
    istemci: FlaskClient,
    test_veritabani: Path,
    etkinlik_id: int,
    ornek_yonetici: int,
    ornek_sorumlu: int,
) -> None:
    """Atama kaydedilir, listelenir, tekrarlanmaz ve kaldırılabilir."""
    token = _oturum_ac(istemci, ornek_yonetici)
    veri = {"_csrf_token": token, "kullanici_id": str(ornek_sorumlu)}
    yol = f"/yonetici/etkinlikler/{etkinlik_id}"
    assert istemci.post(f"{yol}/sorumlu-ata", data=veri).status_code == 302
    assert istemci.post(f"{yol}/sorumlu-ata", data=veri).status_code == 302
    with veritabani_baglantisi(test_veritabani) as baglanti:
        atamalar = baglanti.execute("SELECT * FROM etkinlik_sorumlulari").fetchall()
    assert len(atamalar) == 1
    assert atamalar[0]["kullanici_id"] == ornek_sorumlu
    assert atamalar[0]["atayan_id"] == ornek_yonetici
    html = istemci.get("/yonetici/etkinlikler").get_data(as_text=True)
    assert "Örnek Sorumlu" in html
    assert "Atamayı kaldır" in html
    _oturum_ac(istemci, ornek_sorumlu)
    assert "Atama etkinliği" in istemci.get("/sorumlu").get_data(as_text=True)
    veri["_csrf_token"] = _oturum_ac(istemci, ornek_yonetici)
    assert istemci.post(f"{yol}/sorumlu-kaldir", data=veri).status_code == 302
    assert istemci.post(f"{yol}/sorumlu-kaldir", data=veri).status_code == 302
    with veritabani_baglantisi(test_veritabani) as baglanti:
        assert (
            baglanti.execute("SELECT COUNT(*) FROM etkinlik_sorumlulari").fetchone()[0]
            == 0
        )
    _oturum_ac(istemci, ornek_sorumlu)
    assert "Atama etkinliği" not in istemci.get("/sorumlu").get_data(as_text=True)


@pytest.mark.parametrize("islem", ["sorumlu-ata", "sorumlu-kaldir"])
def test_yetkisiz_ve_csrf_eksik_istekler_reddedilir(
    istemci: FlaskClient,
    etkinlik_id: int,
    ornek_sorumlu: int,
    ornek_yonetici: int,
    islem: str,
) -> None:
    """Genel sorumlu atama yapamaz ve yönetici CSRF olmadan işlem yapamaz."""
    yol = f"/yonetici/etkinlikler/{etkinlik_id}/{islem}"
    token = _oturum_ac(istemci, ornek_sorumlu)
    veri = {"_csrf_token": token, "kullanici_id": str(ornek_sorumlu)}
    assert istemci.post(yol, data=veri).status_code == 403
    _oturum_ac(istemci, ornek_yonetici)
    assert (
        istemci.post(yol, data={"kullanici_id": str(ornek_sorumlu)}).status_code == 400
    )


def test_atama_hedefleri_ve_kimlikler_dogrulanir(
    istemci: FlaskClient,
    etkinlik_id: int,
    ornek_yonetici: int,
    ornek_ogrenci: int,
) -> None:
    """Geçersiz, olmayan ve genel yetkisi bulunmayan hedefler reddedilir."""
    token = _oturum_ac(istemci, ornek_yonetici)
    yol = f"/yonetici/etkinlikler/{etkinlik_id}/sorumlu-ata"
    for hedef, durum in [
        ("", 400),
        ("-1", 400),
        ("9" * 30, 400),
        ("99999", 404),
        (str(ornek_ogrenci), 400),
        (str(ornek_yonetici), 400),
    ]:
        assert (
            istemci.post(
                yol, data={"_csrf_token": token, "kullanici_id": hedef}
            ).status_code
            == durum
        )
    assert (
        istemci.post(
            "/yonetici/etkinlikler/99999/sorumlu-ata",
            data={"_csrf_token": token, "kullanici_id": str(ornek_ogrenci)},
        ).status_code
        == 404
    )


def test_anonim_ve_gecersiz_etkinlik_kimligi_reddedilir(
    istemci: FlaskClient, ornek_yonetici: int, ornek_sorumlu: int
) -> None:
    """Anonim istek girişe yönlenir ve SQLite sınırı dışındaki kimlikler reddedilir."""
    istemci.get("/giris")
    with istemci.session_transaction() as oturum:
        token = oturum[CSRF_OTURUM_ANAHTARI]
    veri = {"_csrf_token": token, "kullanici_id": str(ornek_sorumlu)}
    yanit = istemci.post("/yonetici/etkinlikler/1/sorumlu-ata", data=veri)
    assert yanit.status_code == 302
    assert yanit.headers["Location"].endswith("/giris")
    veri["_csrf_token"] = _oturum_ac(istemci, ornek_yonetici)
    for kimlik in (0, 2**63):
        assert (
            istemci.post(
                f"/yonetici/etkinlikler/{kimlik}/sorumlu-ata", data=veri
            ).status_code
            == 404
        )


def test_genel_yetkisi_kaldirilan_atanamaz_ve_atamasi_kaldirilabilir(
    istemci: FlaskClient,
    test_veritabani: Path,
    etkinlik_id: int,
    ornek_yonetici: int,
    ornek_sorumlu: int,
) -> None:
    """Yetkisi kaldırılan öğrenciye atama yapılamaz, eski atama temizlenebilir."""
    token = _oturum_ac(istemci, ornek_yonetici)
    veri = {"_csrf_token": token, "kullanici_id": str(ornek_sorumlu)}
    yol = f"/yonetici/etkinlikler/{etkinlik_id}"
    assert istemci.post(f"{yol}/sorumlu-ata", data=veri).status_code == 302
    with veritabani_baglantisi(test_veritabani) as baglanti:
        baglanti.execute(
            "UPDATE kullanicilar SET sorumlu_yetkisi = 0 WHERE id = ?", (ornek_sorumlu,)
        )
    assert istemci.post(f"{yol}/sorumlu-ata", data=veri).status_code == 400
    assert "genel yetkisi kaldırılmış" in istemci.get("/yonetici/etkinlikler").get_data(
        as_text=True
    )
    assert istemci.post(f"{yol}/sorumlu-kaldir", data=veri).status_code == 302


def test_birden_fazla_sorumlu_bagimsiz_atanabilir(
    istemci: FlaskClient,
    test_veritabani: Path,
    etkinlik_id: int,
    ornek_yonetici: int,
    ornek_sorumlu: int,
    ornek_ogrenci: int,
) -> None:
    """Bir etkinliğe birden fazla sorumlu atanır ve biri bağımsız kaldırılır."""
    with veritabani_baglantisi(test_veritabani) as baglanti:
        baglanti.execute(
            "UPDATE kullanicilar SET sorumlu_yetkisi = 1 WHERE id = ?", (ornek_ogrenci,)
        )
    token = _oturum_ac(istemci, ornek_yonetici)
    yol = f"/yonetici/etkinlikler/{etkinlik_id}"
    for kimlik in (ornek_sorumlu, ornek_ogrenci):
        veri = {"_csrf_token": token, "kullanici_id": str(kimlik)}
        assert istemci.post(f"{yol}/sorumlu-ata", data=veri).status_code == 302
    assert (
        istemci.post(
            f"{yol}/sorumlu-kaldir",
            data={"_csrf_token": token, "kullanici_id": str(ornek_sorumlu)},
        ).status_code
        == 302
    )
    with veritabani_baglantisi(test_veritabani) as baglanti:
        kalan = baglanti.execute(
            "SELECT kullanici_id FROM etkinlik_sorumlulari WHERE etkinlik_id = ?",
            (etkinlik_id,),
        ).fetchall()
    assert [satir["kullanici_id"] for satir in kalan] == [ornek_ogrenci]
