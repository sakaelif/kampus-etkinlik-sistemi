"""Yönetici etkinlik düzenleme işlemlerinin davranış testleri."""

from pathlib import Path

import pytest
from flask.testing import FlaskClient

from guvenlik import CSRF_OTURUM_ANAHTARI
from veritabani import veritabani_baglantisi


def _oturum_ac(istemci: FlaskClient, kullanici_id: int) -> str:
    """Test kullanıcısı için oturum ve form tokenı oluşturur."""
    token = "yonetici-duzenleme-csrf"
    with istemci.session_transaction() as oturum:
        oturum["kullanici_id"] = kullanici_id
        oturum[CSRF_OTURUM_ANAHTARI] = token
    return token


@pytest.fixture
def etkinlik_id(test_veritabani: Path, ornek_yonetici: int) -> int:
    """Düzenlenebilen bağımsız bir taslak oluşturur."""
    with veritabani_baglantisi(test_veritabani) as baglanti:
        kategori_id = baglanti.execute("SELECT id FROM kategoriler LIMIT 1").fetchone()[
            0
        ]
        imlec = baglanti.execute(
            """
            INSERT INTO etkinlikler (
                baslik, aciklama, baslangic_zamani, bitis_zamani, konum,
                kontenjan, kategori_id, olusturan_id, durum, olusturma_tarihi
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'taslak', ?)
            """,
            (
                "Eski başlık",
                "Eski açıklama",
                "2027-01-10T11:00:00Z",
                "2027-01-10T13:00:00Z",
                "Salon",
                20,
                kategori_id,
                ornek_yonetici,
                "2026-12-15T10:00:00Z",
            ),
        )
        kimlik = imlec.lastrowid
    assert kimlik is not None
    return kimlik


def _form(test_veritabani: Path, token: str) -> dict[str, str]:
    """Geçerli bir düzenleme formu hazırlar."""
    with veritabani_baglantisi(test_veritabani) as baglanti:
        kategori_id = baglanti.execute("SELECT id FROM kategoriler LIMIT 1").fetchone()[
            0
        ]
    return {
        "_csrf_token": token,
        "baslik": "Yeni başlık",
        "aciklama": "Yeni açıklama",
        "konum": "Konferans salonu",
        "kontenjan": "25",
        "kategori_id": str(kategori_id),
        "kulup_id": "",
        "baslangic_zamani": "2027-01-10T14:00",
        "bitis_zamani": "2027-01-10T16:00",
    }


def test_yonetici_formu_ve_kayit(
    istemci: FlaskClient, test_veritabani: Path, etkinlik_id: int, ornek_yonetici: int
) -> None:
    """Form yerel saati gösterir ve güncelleme UTC olarak kaydedilir."""
    token = _oturum_ac(istemci, ornek_yonetici)
    yol = f"/yonetici/etkinlikler/{etkinlik_id}/duzenle"
    sayfa = istemci.get(yol).get_data(as_text=True)
    assert "Eski başlık" in sayfa
    assert "2027-01-10T14:00" in sayfa
    assert f'action="{yol}"' in sayfa
    assert f'href="{yol}"' in istemci.get("/yonetici/etkinlikler").get_data(
        as_text=True
    )
    yanit = istemci.post(yol, data=_form(test_veritabani, token))
    assert yanit.status_code == 302
    with veritabani_baglantisi(test_veritabani) as baglanti:
        kayit = baglanti.execute(
            "SELECT * FROM etkinlikler WHERE id = ?", (etkinlik_id,)
        ).fetchone()
    assert kayit["baslik"] == "Yeni başlık"
    assert kayit["kontenjan"] == 25
    assert kayit["baslangic_zamani"] == "2027-01-10T11:00:00Z"
    assert kayit["durum"] == "taslak"


def test_yetkisiz_erisim_ve_csrf(
    istemci: FlaskClient,
    test_veritabani: Path,
    etkinlik_id: int,
    ornek_ogrenci: int,
    ornek_yonetici: int,
) -> None:
    """Oturumsuz ve öğrenci erişimi ile tokensız kayıt engellenir."""
    yol = f"/yonetici/etkinlikler/{etkinlik_id}/duzenle"
    assert istemci.get(yol).status_code == 302
    token = _oturum_ac(istemci, ornek_ogrenci)
    assert istemci.get(yol).status_code == 403
    assert istemci.post(yol, data=_form(test_veritabani, token)).status_code == 403
    _oturum_ac(istemci, ornek_yonetici)
    assert istemci.post(yol, data={"baslik": "Değişiklik"}).status_code == 400


@pytest.mark.parametrize("durum", ["onaylandi", "iptal_edildi"])
def test_yayimlanan_ve_iptal_edilen_dogrudan_duzenlenemez(
    istemci: FlaskClient,
    test_veritabani: Path,
    etkinlik_id: int,
    ornek_yonetici: int,
    durum: str,
) -> None:
    """Yayımlanan ve iptal edilen kayıtlar doğrudan değiştirilemez."""
    with veritabani_baglantisi(test_veritabani) as baglanti:
        if durum == "iptal_edildi":
            baglanti.execute(
                """
                UPDATE etkinlikler SET durum = ?, iptal_eden_id = ?,
                    iptal_tarihi = ?, iptal_gerekcesi = ? WHERE id = ?
                """,
                (durum, ornek_yonetici, "2026-12-15T10:00:00Z", "İptal", etkinlik_id),
            )
        else:
            baglanti.execute(
                "UPDATE etkinlikler SET durum = ? WHERE id = ?", (durum, etkinlik_id)
            )
    token = _oturum_ac(istemci, ornek_yonetici)
    yol = f"/yonetici/etkinlikler/{etkinlik_id}/duzenle"
    assert istemci.get(yol).status_code == 409
    assert istemci.post(yol, data=_form(test_veritabani, token)).status_code == 409
    assert f'href="{yol}"' not in istemci.get("/yonetici/etkinlikler").get_data(
        as_text=True
    )


@pytest.mark.parametrize(
    ("alan", "deger"),
    [
        ("baslik", ""),
        ("kontenjan", "0"),
        ("kategori_id", "999999"),
        ("kulup_id", "999999"),
        ("bitis_zamani", "2027-01-10T13:00"),
    ],
)
def test_gecersiz_form_kaydi_degistirmez(
    istemci: FlaskClient,
    test_veritabani: Path,
    etkinlik_id: int,
    ornek_yonetici: int,
    alan: str,
    deger: str,
) -> None:
    """Geçersiz form açıklamayla döner ve eski kayıt korunur."""
    token = _oturum_ac(istemci, ornek_yonetici)
    form = _form(test_veritabani, token)
    form[alan] = deger
    yanit = istemci.post(f"/yonetici/etkinlikler/{etkinlik_id}/duzenle", data=form)
    assert yanit.status_code == 400
    assert 'role="alert"' in yanit.get_data(as_text=True)
    with veritabani_baglantisi(test_veritabani) as baglanti:
        baslik = baglanti.execute(
            "SELECT baslik FROM etkinlikler WHERE id = ?", (etkinlik_id,)
        ).fetchone()[0]
    assert baslik == "Eski başlık"


def test_olmayan_etkinlik_ve_kontenjan_siniri(
    istemci: FlaskClient,
    test_veritabani: Path,
    etkinlik_id: int,
    ornek_yonetici: int,
    ornek_ogrenci: int,
) -> None:
    """Eksik etkinlik ve onaylı katılımcı sayısının altındaki kontenjan reddedilir."""
    token = _oturum_ac(istemci, ornek_yonetici)
    assert istemci.get("/yonetici/etkinlikler/999999/duzenle").status_code == 404
    with veritabani_baglantisi(test_veritabani) as baglanti:
        baglanti.execute(
            """
            INSERT INTO katilim_basvurulari (
                kullanici_id, etkinlik_id, durum, basvuru_tarihi,
                karar_veren_id, karar_tarihi, katilim_numarasi, qr_token
            ) VALUES (?, ?, 'onaylandi', ?, ?, ?, ?, ?)
            """,
            (
                ornek_ogrenci,
                etkinlik_id,
                "2026-12-15T10:00:00Z",
                ornek_yonetici,
                "2026-12-15T10:00:00Z",
                "TEST-001",
                "test-qr-001",
            ),
        )
        ikinci = baglanti.execute(
            """
            INSERT INTO kullanicilar (
                ad_soyad, ogrenci_numarasi, eposta, parola_ozeti,
                rol, sorumlu_yetkisi, kayit_tarihi
            ) SELECT 'İkinci', '20260003', 'ikinci@example.test', parola_ozeti,
                     rol, 0, kayit_tarihi FROM kullanicilar WHERE id = ?
            """,
            (ornek_ogrenci,),
        ).lastrowid
        baglanti.execute(
            """
            INSERT INTO katilim_basvurulari (
                kullanici_id, etkinlik_id, durum, basvuru_tarihi,
                karar_veren_id, karar_tarihi, katilim_numarasi, qr_token
            ) VALUES (?, ?, 'onaylandi', ?, ?, ?, ?, ?)
            """,
            (
                ikinci,
                etkinlik_id,
                "2026-12-15T10:00:00Z",
                ornek_yonetici,
                "2026-12-15T10:00:00Z",
                "TEST-002",
                "test-qr-002",
            ),
        )
    form = _form(test_veritabani, token)
    form["kontenjan"] = "1"
    assert (
        istemci.post(
            f"/yonetici/etkinlikler/{etkinlik_id}/duzenle", data=form
        ).status_code
        == 409
    )
