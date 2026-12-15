"""Yayımlanmış etkinlik değişikliklerinin yetki ve karar testleri."""

from pathlib import Path

import pytest
from flask.testing import FlaskClient

from guvenlik import CSRF_OTURUM_ANAHTARI
from veritabani import veritabani_baglantisi


def _oturum_ac(istemci: FlaskClient, kullanici_id: int) -> str:
    """Test kullanıcısının oturumunu ve CSRF tokenını hazırlar."""
    token = "degisim-test-token"
    with istemci.session_transaction() as oturum:
        oturum["kullanici_id"] = kullanici_id
        oturum[CSRF_OTURUM_ANAHTARI] = token
    return token


@pytest.fixture
def yayin_etkinligi(test_veritabani: Path, ornek_sorumlu: int) -> int:
    """Sorumluya atanmış yayımlanmış bir etkinlik oluşturur."""
    with veritabani_baglantisi(test_veritabani) as baglanti:
        kategori = baglanti.execute("SELECT id FROM kategoriler LIMIT 1").fetchone()[0]
        imlec = baglanti.execute(
            """
            INSERT INTO etkinlikler (
                baslik, aciklama, baslangic_zamani, bitis_zamani, konum,
                kontenjan, kategori_id, olusturan_id, durum, olusturma_tarihi
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'onaylandi', ?)
            """,
            (
                "Eski başlık",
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
        etkinlik_id = imlec.lastrowid
        assert etkinlik_id is not None
        baglanti.execute(
            "INSERT INTO etkinlik_sorumlulari "
            "(etkinlik_id, kullanici_id, atayan_id, atanma_tarihi) VALUES (?, ?, ?, ?)",
            (etkinlik_id, ornek_sorumlu, ornek_sorumlu, "2026-12-15T10:00:00Z"),
        )
    return etkinlik_id


@pytest.fixture
def degisim_formu(test_veritabani: Path) -> dict[str, str]:
    """Geçerli değişiklik talebi alanlarını hazırlar."""
    with veritabani_baglantisi(test_veritabani) as baglanti:
        kategori = baglanti.execute("SELECT id FROM kategoriler LIMIT 1").fetchone()[0]
    return {
        "_csrf_token": "degisim-test-token",
        "baslik": "Yeni başlık",
        "aciklama": "Yeni açıklama",
        "konum": "Yeni salon",
        "kategori_id": str(kategori),
        "kulup_id": "",
        "baslangic_zamani": "2027-01-10T14:00",
        "bitis_zamani": "2027-01-10T16:00",
        "kontenjan": "15",
        "degisiklik_gerekcesi": "Salon değişikliği",
    }


def _talebi_gonder(
    istemci: FlaskClient, etkinlik_id: int, form: dict[str, str], sorumlu: int
) -> None:
    """Sorumlu oturumuyla geçerli bir talep gönderir."""
    _oturum_ac(istemci, sorumlu)
    yanit = istemci.post(
        f"/sorumlu/etkinlikler/{etkinlik_id}/degisim-talebi", data=form
    )
    assert yanit.status_code == 302


def _talep_id_oku(test_veritabani: Path) -> int:
    """Test veritabanındaki son talebin kimliğini döndürür."""
    with veritabani_baglantisi(test_veritabani) as baglanti:
        return int(
            baglanti.execute(
                "SELECT id FROM etkinlik_degisim_talepleri ORDER BY id DESC LIMIT 1"
            ).fetchone()[0]
        )


@pytest.mark.parametrize(
    ("islem", "durum", "karar", "baslik"),
    [
        ("onayla", "onaylandi", "onay", "Yeni başlık"),
        ("reddet", "reddedildi", "ret", "Eski başlık"),
        ("duzeltme-iste", "duzeltme_bekliyor", "duzeltme", "Eski başlık"),
    ],
)
def test_degisim_kararlari(
    istemci: FlaskClient,
    test_veritabani: Path,
    yayin_etkinligi: int,
    degisim_formu: dict[str, str],
    ornek_sorumlu: int,
    ornek_yonetici: int,
    islem: str,
    durum: str,
    karar: str,
    baslik: str,
) -> None:
    """Karar yalnızca onayda etkinliği değiştirir ve geçmişi kaydeder."""
    _talebi_gonder(istemci, yayin_etkinligi, degisim_formu, ornek_sorumlu)
    talep_id = _talep_id_oku(test_veritabani)
    with veritabani_baglantisi(test_veritabani) as baglanti:
        assert baglanti.execute("SELECT baslik FROM etkinlikler").fetchone()[0] == (
            "Eski başlık"
        )
    token = _oturum_ac(istemci, ornek_yonetici)
    yol = f"/yonetici/degisim-talepleri/{talep_id}/{islem}"
    assert istemci.post(yol, data={"_csrf_token": token}).status_code == 400
    assert (
        istemci.post(yol, data={"_csrf_token": token, "mesaj": "İncelendi"}).status_code
        == 302
    )
    assert (
        istemci.post(yol, data={"_csrf_token": token, "mesaj": "Tekrar"}).status_code
        == 409
    )
    assert "Yeni başlık" in istemci.get("/yonetici/etkinlikler").get_data(as_text=True)
    with veritabani_baglantisi(test_veritabani) as baglanti:
        assert (
            baglanti.execute("SELECT baslik FROM etkinlikler").fetchone()[0] == baslik
        )
        assert (
            baglanti.execute("SELECT durum FROM etkinlik_degisim_talepleri").fetchone()[
                0
            ]
            == durum
        )
        bildirim = baglanti.execute(
            "SELECT karar, mesaj FROM etkinlik_geri_bildirimleri"
        ).fetchone()
    assert tuple(bildirim) == (karar, "İncelendi")


def test_duzeltme_ve_yeniden_gonderim(
    istemci: FlaskClient,
    test_veritabani: Path,
    yayin_etkinligi: int,
    degisim_formu: dict[str, str],
    ornek_sorumlu: int,
    ornek_yonetici: int,
) -> None:
    """Düzeltme sonrası aynı talep yeniden onaya gider ve geri bildirim kalır."""
    _talebi_gonder(istemci, yayin_etkinligi, degisim_formu, ornek_sorumlu)
    talep_id = _talep_id_oku(test_veritabani)
    token = _oturum_ac(istemci, ornek_yonetici)
    assert (
        istemci.post(
            f"/yonetici/degisim-talepleri/{talep_id}/duzeltme-iste",
            data={"_csrf_token": token, "mesaj": "Konumu düzeltin"},
        ).status_code
        == 302
    )
    _oturum_ac(istemci, ornek_sorumlu)
    assert "Konumu düzeltin" in istemci.get("/sorumlu").get_data(as_text=True)
    assert (
        istemci.get(f"/sorumlu/degisim-talepleri/{talep_id}/duzenle").status_code == 200
    )
    yol = f"/sorumlu/degisim-talepleri/{talep_id}/yeniden-gonder"
    assert (
        istemci.post(yol, data={**degisim_formu, "konum": "Salon 3"}).status_code == 302
    )
    with veritabani_baglantisi(test_veritabani) as baglanti:
        talep = baglanti.execute("SELECT * FROM etkinlik_degisim_talepleri").fetchone()
        assert talep["durum"] == "onay_bekliyor"
        assert talep["yeni_konum"] == "Salon 3"
        assert talep["inceleyen_id"] is None
        assert (
            baglanti.execute(
                "SELECT COUNT(*) FROM etkinlik_geri_bildirimleri"
            ).fetchone()[0]
            == 1
        )


def test_yetki_dogrulama_ve_tek_aktif_talep(
    istemci: FlaskClient,
    yayin_etkinligi: int,
    degisim_formu: dict[str, str],
    ornek_ogrenci: int,
    ornek_sorumlu: int,
    ornek_yonetici: int,
) -> None:
    """Yetkisiz, CSRF'siz ve yinelenen talepleri engeller."""
    yol = f"/sorumlu/etkinlikler/{yayin_etkinligi}/degisim-talebi"
    _oturum_ac(istemci, ornek_ogrenci)
    assert istemci.get(yol).status_code == 403
    assert istemci.post(yol, data=degisim_formu).status_code == 403
    _oturum_ac(istemci, ornek_sorumlu)
    assert istemci.get(yol).status_code == 200
    assert (
        istemci.post(yol, data={**degisim_formu, "_csrf_token": ""}).status_code == 400
    )
    assert (
        istemci.post(
            yol, data={**degisim_formu, "degisiklik_gerekcesi": " "}
        ).status_code
        == 400
    )
    assert (
        istemci.post(yol, data={**degisim_formu, "kontenjan": "0"}).status_code == 400
    )
    assert istemci.post(yol, data=degisim_formu).status_code == 302
    assert istemci.get(yol).status_code == 409
    assert istemci.post(yol, data=degisim_formu).status_code == 409
    _oturum_ac(istemci, ornek_yonetici)
    assert istemci.get(yol).status_code == 403


def test_kontenjan_onay_aninda_yeniden_dogrulanir(
    istemci: FlaskClient,
    test_veritabani: Path,
    yayin_etkinligi: int,
    degisim_formu: dict[str, str],
    ornek_sorumlu: int,
    ornek_ogrenci: int,
    ornek_yonetici: int,
) -> None:
    """Onaylı katılımcının altına düşen kontenjan uygulanmaz."""
    _talebi_gonder(
        istemci, yayin_etkinligi, {**degisim_formu, "kontenjan": "1"}, ornek_sorumlu
    )
    talep_id = _talep_id_oku(test_veritabani)
    with veritabani_baglantisi(test_veritabani) as baglanti:
        baglanti.execute(
            """
            INSERT INTO katilim_basvurulari (
                kullanici_id, etkinlik_id, durum, basvuru_tarihi,
                katilim_numarasi, qr_token
            ) VALUES (?, ?, 'onaylandi', ?, ?, ?)
            """,
            (
                ornek_ogrenci,
                yayin_etkinligi,
                "2026-12-15T10:00:00Z",
                "KAT-1",
                "test-qr-1",
            ),
        )
        baglanti.execute(
            """
            INSERT INTO katilim_basvurulari (
                kullanici_id, etkinlik_id, durum, basvuru_tarihi,
                katilim_numarasi, qr_token
            ) VALUES (?, ?, 'onaylandi', ?, ?, ?)
            """,
            (
                ornek_sorumlu,
                yayin_etkinligi,
                "2026-12-15T10:00:00Z",
                "KAT-2",
                "test-qr-2",
            ),
        )
    token = _oturum_ac(istemci, ornek_yonetici)
    yanit = istemci.post(
        f"/yonetici/degisim-talepleri/{talep_id}/onayla",
        data={"_csrf_token": token, "mesaj": "Onay"},
    )
    assert yanit.status_code == 409
    with veritabani_baglantisi(test_veritabani) as baglanti:
        assert baglanti.execute("SELECT kontenjan FROM etkinlikler").fetchone()[0] == 20
        assert (
            baglanti.execute("SELECT durum FROM etkinlik_degisim_talepleri").fetchone()[
                0
            ]
            == "onay_bekliyor"
        )
        assert (
            baglanti.execute(
                "SELECT COUNT(*) FROM etkinlik_geri_bildirimleri"
            ).fetchone()[0]
            == 0
        )


def test_atanmamis_genel_sorumlu_talebi_duzenleyemez(
    istemci: FlaskClient,
    test_veritabani: Path,
    yayin_etkinligi: int,
    degisim_formu: dict[str, str],
    ornek_sorumlu: int,
    ornek_ogrenci: int,
) -> None:
    """Genel yetki tek başına başka etkinliğin talebini düzenlemeye yetmez."""
    _talebi_gonder(istemci, yayin_etkinligi, degisim_formu, ornek_sorumlu)
    talep_id = _talep_id_oku(test_veritabani)
    with veritabani_baglantisi(test_veritabani) as baglanti:
        baglanti.execute(
            "UPDATE kullanicilar SET sorumlu_yetkisi = 1 WHERE id = ?",
            (ornek_ogrenci,),
        )
    token = _oturum_ac(istemci, ornek_ogrenci)
    assert (
        istemci.get(f"/sorumlu/degisim-talepleri/{talep_id}/duzenle").status_code == 403
    )
    assert (
        istemci.post(
            f"/sorumlu/degisim-talepleri/{talep_id}/yeniden-gonder",
            data={**degisim_formu, "_csrf_token": token},
        ).status_code
        == 403
    )
