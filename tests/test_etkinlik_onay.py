"""Etkinlik onay, geri bildirim ve yeniden gönderim testleri."""

from pathlib import Path

import pytest
from flask.testing import FlaskClient

from guvenlik import CSRF_OTURUM_ANAHTARI
from veritabani import veritabani_baglantisi


def _oturum_ac(istemci: FlaskClient, kullanici_id: int) -> str:
    """Kullanıcı için test oturumu ve CSRF tokenı hazırlar."""
    token = "test-onay-csrf"
    with istemci.session_transaction() as oturum:
        oturum["kullanici_id"] = kullanici_id
        oturum[CSRF_OTURUM_ANAHTARI] = token
    return token


@pytest.fixture
def etkinlik_id(test_veritabani: Path, ornek_sorumlu: int) -> int:
    """Sorumluya atanmış bağımsız bir taslak oluşturur."""
    with veritabani_baglantisi(test_veritabani) as baglanti:
        kategori = baglanti.execute("SELECT id FROM kategoriler LIMIT 1").fetchone()[0]
        imlec = baglanti.execute(
            """
            INSERT INTO etkinlikler (
                baslik, aciklama, baslangic_zamani, bitis_zamani, konum,
                kontenjan, kategori_id, olusturan_id, durum, olusturma_tarihi
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'taslak', ?)
            """,
            (
                "Onay testi",
                "Açıklama",
                "2027-01-10T11:00:00Z",
                "2027-01-10T13:00:00Z",
                "Salon",
                20,
                kategori,
                ornek_sorumlu,
                "2026-12-15T10:00:00Z",
            ),
        )
        kimlik = imlec.lastrowid
        assert kimlik is not None
        baglanti.execute(
            """
            INSERT INTO etkinlik_sorumlulari
                (etkinlik_id, kullanici_id, atayan_id, atanma_tarihi)
            VALUES (?, ?, ?, ?)
            """,
            (kimlik, ornek_sorumlu, ornek_sorumlu, "2026-12-15T10:00:00Z"),
        )
    return kimlik


@pytest.mark.parametrize(
    ("islem", "durum", "karar"),
    [
        ("onayla", "onaylandi", "onay"),
        ("reddet", "reddedildi", "ret"),
        ("duzeltme-iste", "duzeltme_bekliyor", "duzeltme"),
    ],
)
def test_yonetici_karari_ve_geri_bildirim(
    istemci: FlaskClient,
    test_veritabani: Path,
    etkinlik_id: int,
    ornek_sorumlu: int,
    ornek_yonetici: int,
    islem: str,
    durum: str,
    karar: str,
) -> None:
    """Karar ve geri bildirim aynı işlemde kaydedilir."""
    token = _oturum_ac(istemci, ornek_sorumlu)
    yol = f"/sorumlu/etkinlikler/{etkinlik_id}/onaya-gonder"
    assert istemci.post(yol, data={"_csrf_token": token}).status_code == 302
    token = _oturum_ac(istemci, ornek_yonetici)
    karar_yolu = f"/yonetici/etkinlikler/{etkinlik_id}/{islem}"
    assert istemci.post(karar_yolu, data={"_csrf_token": token}).status_code == 400
    assert (
        istemci.post(
            karar_yolu, data={"_csrf_token": token, "mesaj": "İnceleme sonucu"}
        ).status_code
        == 302
    )
    assert (
        istemci.post(
            karar_yolu, data={"_csrf_token": token, "mesaj": "Tekrar"}
        ).status_code
        == 409
    )
    with veritabani_baglantisi(test_veritabani) as baglanti:
        etkinlik = baglanti.execute(
            "SELECT * FROM etkinlikler WHERE id = ?", (etkinlik_id,)
        ).fetchone()
        bildirimler = baglanti.execute(
            "SELECT * FROM etkinlik_geri_bildirimleri WHERE etkinlik_id = ?",
            (etkinlik_id,),
        ).fetchall()
    assert etkinlik["durum"] == durum
    assert etkinlik["inceleyen_id"] == ornek_yonetici
    assert len(bildirimler) == 1
    assert bildirimler[0]["karar"] == karar
    assert bildirimler[0]["mesaj"] == "İnceleme sonucu"
    _oturum_ac(istemci, ornek_sorumlu)
    assert "İnceleme sonucu" in istemci.get("/sorumlu").get_data(as_text=True)


def test_duzeltme_ve_yeniden_gonderim(
    istemci: FlaskClient,
    test_veritabani: Path,
    etkinlik_id: int,
    ornek_sorumlu: int,
    ornek_yonetici: int,
) -> None:
    """Düzeltme istenen etkinlik düzenlenip geçmiş korunarak yeniden gönderilir."""
    token = _oturum_ac(istemci, ornek_sorumlu)
    yol = f"/sorumlu/etkinlikler/{etkinlik_id}"
    assert (
        istemci.post(f"{yol}/onaya-gonder", data={"_csrf_token": token}).status_code
        == 302
    )
    token = _oturum_ac(istemci, ornek_yonetici)
    assert (
        istemci.post(
            f"/yonetici/etkinlikler/{etkinlik_id}/duzeltme-iste",
            data={"_csrf_token": token, "mesaj": "Konumu açıklayın."},
        ).status_code
        == 302
    )
    token = _oturum_ac(istemci, ornek_sorumlu)
    assert istemci.get(f"{yol}/duzenle").status_code == 200
    with veritabani_baglantisi(test_veritabani) as baglanti:
        kategori = baglanti.execute("SELECT kategori_id FROM etkinlikler").fetchone()[0]
    form = {
        "_csrf_token": token,
        "baslik": "Düzeltilen etkinlik",
        "aciklama": "Açıklama",
        "konum": "Salon 2",
        "kategori_id": str(kategori),
        "kulup_id": "",
        "baslangic_zamani": "2027-01-10T14:00",
        "bitis_zamani": "2027-01-10T16:00",
        "kontenjan": "20",
    }
    assert (
        istemci.post(f"{yol}/duzenle", data={**form, "kontenjan": "0"}).status_code
        == 400
    )
    assert istemci.post(f"{yol}/duzenle", data=form).status_code == 302
    assert (
        istemci.post(f"{yol}/onaya-gonder", data={"_csrf_token": token}).status_code
        == 302
    )
    with veritabani_baglantisi(test_veritabani) as baglanti:
        etkinlik = baglanti.execute(
            "SELECT * FROM etkinlikler WHERE id = ?", (etkinlik_id,)
        ).fetchone()
        sayi = baglanti.execute(
            "SELECT COUNT(*) FROM etkinlik_geri_bildirimleri"
        ).fetchone()[0]
    assert etkinlik["baslik"] == "Düzeltilen etkinlik"
    assert etkinlik["durum"] == "onay_bekliyor"
    assert etkinlik["inceleyen_id"] is None
    assert sayi == 1


def test_onay_ve_duzenleme_yetkileri(
    istemci: FlaskClient,
    etkinlik_id: int,
    ornek_ogrenci: int,
    ornek_sorumlu: int,
    ornek_yonetici: int,
) -> None:
    """Yetkisiz, atanmamış ve CSRF içermeyen işlemler engellenir."""
    yol = f"/sorumlu/etkinlikler/{etkinlik_id}"
    token = _oturum_ac(istemci, ornek_ogrenci)
    assert (
        istemci.post(f"{yol}/onaya-gonder", data={"_csrf_token": token}).status_code
        == 403
    )
    token = _oturum_ac(istemci, ornek_sorumlu)
    assert istemci.post(f"{yol}/onaya-gonder").status_code == 400
    assert (
        istemci.post(f"{yol}/onaya-gonder", data={"_csrf_token": token}).status_code
        == 302
    )
    assert istemci.get(f"{yol}/duzenle").status_code == 409
    assert (
        istemci.post(
            f"/yonetici/etkinlikler/{etkinlik_id}/onayla",
            data={"_csrf_token": token, "mesaj": "Onay"},
        ).status_code
        == 403
    )
    token = _oturum_ac(istemci, ornek_yonetici)
    assert (
        istemci.post(
            "/yonetici/etkinlikler/99999/onayla",
            data={"_csrf_token": token, "mesaj": "Onay"},
        ).status_code
        == 404
    )


def test_atanmayan_sorumlu_ve_gecersiz_durum_engellenir(
    istemci: FlaskClient,
    test_veritabani: Path,
    etkinlik_id: int,
    ornek_ogrenci: int,
    ornek_sorumlu: int,
    ornek_yonetici: int,
) -> None:
    """Genel yetki tek başına yeterli olmaz ve beklemeyen kayıt onaylanamaz."""
    with veritabani_baglantisi(test_veritabani) as baglanti:
        baglanti.execute(
            "UPDATE kullanicilar SET sorumlu_yetkisi = 1 WHERE id = ?",
            (ornek_ogrenci,),
        )
    yol = f"/sorumlu/etkinlikler/{etkinlik_id}"
    token = _oturum_ac(istemci, ornek_ogrenci)
    assert istemci.get(f"{yol}/duzenle").status_code == 403
    assert (
        istemci.post(f"{yol}/onaya-gonder", data={"_csrf_token": token}).status_code
        == 403
    )
    token = _oturum_ac(istemci, ornek_sorumlu)
    assert istemci.get("/sorumlu/etkinlikler/99999/duzenle").status_code == 404
    assert (
        istemci.post(f"{yol}/onaya-gonder", data={"_csrf_token": token}).status_code
        == 302
    )
    assert (
        istemci.post(f"{yol}/onaya-gonder", data={"_csrf_token": token}).status_code
        == 409
    )
    token = _oturum_ac(istemci, ornek_yonetici)
    assert (
        istemci.post(
            "/yonetici/etkinlikler/0/onayla",
            data={"_csrf_token": token, "mesaj": "Onay"},
        ).status_code
        == 404
    )
    assert (
        istemci.post(
            f"/yonetici/etkinlikler/{etkinlik_id}/reddet",
            data={"_csrf_token": token, "mesaj": "Gerekçe"},
        ).status_code
        == 302
    )
    token = _oturum_ac(istemci, ornek_sorumlu)
    assert (
        istemci.post(f"{yol}/onaya-gonder", data={"_csrf_token": token}).status_code
        == 302
    )
