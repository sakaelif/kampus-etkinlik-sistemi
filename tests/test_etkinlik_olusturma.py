"""Etkinlik oluşturma ve kulüp ilişkilendirme route testleri."""

from pathlib import Path

import pytest
from flask.testing import FlaskClient

from guvenlik import CSRF_OTURUM_ANAHTARI
from veritabani import veritabani_baglantisi


def _oturum_ac(istemci: FlaskClient, kullanici_id: int) -> str:
    """Test istemcisine güvenli POST sınaması için kullanıcı ve CSRF oturumu kurar."""
    token = "test-etkinlik-csrf-token"
    with istemci.session_transaction() as oturum:
        oturum["kullanici_id"] = kullanici_id
        oturum[CSRF_OTURUM_ANAHTARI] = token
    return token


def _kulup_ekle(test_veritabani: Path) -> int:
    """Etkinlik-kulüp ilişki testleri için bir kulüp ekler."""
    with veritabani_baglantisi(test_veritabani) as baglanti:
        imlec = baglanti.execute(
            "INSERT INTO kulupler (ad, aciklama) VALUES (?, ?)",
            ("Bilim Kulübü", "Bilim etkinlikleri düzenleyen öğrenci kulübü."),
        )
    assert imlec.lastrowid is not None
    return imlec.lastrowid


def _etkinlik_formu(kategori_id: int, kulup_id: int | None = None) -> dict[str, str]:
    """Geçerli etkinlik formu girdilerini döndürür."""
    return {
        "baslik": "Kampüste Bilim Buluşması",
        "aciklama": "Öğrenciler için bilim ve teknoloji buluşması.",
        "konum": "Merkez Konferans Salonu",
        "kategori_id": str(kategori_id),
        "kulup_id": "" if kulup_id is None else str(kulup_id),
        "baslangic_zamani": "2027-01-10T14:00",
        "bitis_zamani": "2027-01-10T16:00",
        "kontenjan": "40",
    }


def _kategori_id(test_veritabani: Path) -> int:
    """Başlangıç kategorilerinden Teknoloji satırını seçer."""
    with veritabani_baglantisi(test_veritabani) as baglanti:
        satir = baglanti.execute(
            "SELECT id FROM kategoriler WHERE ad = ?",
            ("Teknoloji",),
        ).fetchone()
    assert satir is not None
    return int(satir["id"])


def test_genel_sorumlu_etkinlik_ve_oz_atama_olusturur(
    istemci: FlaskClient,
    test_veritabani: Path,
    ornek_sorumlu: int,
) -> None:
    """Yetkili öğrencinin etkinliği ve kendi sorumlu atamasını birlikte oluşturur."""
    token = _oturum_ac(istemci, ornek_sorumlu)
    kulup_id = _kulup_ekle(test_veritabani)
    kategori_id = _kategori_id(test_veritabani)

    yanit = istemci.post(
        "/sorumlu/etkinlikler/yeni",
        data={**_etkinlik_formu(kategori_id, kulup_id), "_csrf_token": token},
    )

    assert yanit.status_code == 302
    assert yanit.headers["Location"].endswith("/sorumlu")
    with veritabani_baglantisi(test_veritabani) as baglanti:
        etkinlik = baglanti.execute(
            "SELECT * FROM etkinlikler WHERE baslik = ?",
            ("Kampüste Bilim Buluşması",),
        ).fetchone()
        atama = baglanti.execute(
            "SELECT * FROM etkinlik_sorumlulari WHERE etkinlik_id = ?",
            (etkinlik["id"],),
        ).fetchone()
    assert etkinlik is not None
    assert etkinlik["durum"] == "taslak"
    assert etkinlik["olusturan_id"] == ornek_sorumlu
    assert etkinlik["kulup_id"] == kulup_id
    assert etkinlik["baslangic_zamani"] == "2027-01-10T11:00:00Z"
    assert etkinlik["bitis_zamani"] == "2027-01-10T13:00:00Z"
    assert atama is not None
    assert atama["kullanici_id"] == ornek_sorumlu
    assert atama["atayan_id"] == ornek_sorumlu
    panel = istemci.get("/sorumlu")
    assert panel.status_code == 200
    assert "Kampüste Bilim Buluşması" in panel.get_data(as_text=True)


def test_yonetici_etkinlik_olusturur_ve_kulup_baglantisi_olmadan_kaydedebilir(
    istemci: FlaskClient,
    test_veritabani: Path,
    ornek_yonetici: int,
) -> None:
    """Yöneticinin etkinliği kulüp seçmeden taslak olarak kaydedebildiğini doğrular."""
    token = _oturum_ac(istemci, ornek_yonetici)
    kategori_id = _kategori_id(test_veritabani)

    yanit = istemci.post(
        "/yonetici/etkinlikler/ekle",
        data={**_etkinlik_formu(kategori_id), "_csrf_token": token},
    )

    assert yanit.status_code == 302
    assert yanit.headers["Location"].endswith("/yonetici/etkinlikler")
    with veritabani_baglantisi(test_veritabani) as baglanti:
        etkinlik = baglanti.execute(
            "SELECT * FROM etkinlikler WHERE baslik = ?",
            ("Kampüste Bilim Buluşması",),
        ).fetchone()
        atama_sayisi = baglanti.execute(
            "SELECT COUNT(*) FROM etkinlik_sorumlulari WHERE etkinlik_id = ?",
            (etkinlik["id"],),
        ).fetchone()[0]
    assert etkinlik is not None
    assert etkinlik["durum"] == "taslak"
    assert etkinlik["olusturan_id"] == ornek_yonetici
    assert etkinlik["kulup_id"] is None
    assert atama_sayisi == 0
    liste = istemci.get("/yonetici/etkinlikler")
    assert liste.status_code == 200
    assert "Kampüste Bilim Buluşması" in liste.get_data(as_text=True)


def test_normal_ogrenci_etkinlik_olusturamaz(
    istemci: FlaskClient,
    ornek_ogrenci: int,
) -> None:
    """Yetkisiz öğrencinin oluşturma ekranına erişemediğini sınar."""
    _oturum_ac(istemci, ornek_ogrenci)

    yanit = istemci.get("/sorumlu/etkinlikler/yeni")

    assert yanit.status_code == 403


def test_kategori_ve_kulup_bulunmuyorsa_etkinlik_eklenmez(
    istemci: FlaskClient,
    test_veritabani: Path,
    ornek_sorumlu: int,
) -> None:
    """Geçersiz yabancı anahtarların kullanıcıya anlaşılır hata verdiğini doğrular."""
    token = _oturum_ac(istemci, ornek_sorumlu)
    veri = _etkinlik_formu(999, 999)

    yanit = istemci.post(
        "/sorumlu/etkinlikler/yeni",
        data={**veri, "_csrf_token": token},
    )

    assert yanit.status_code == 400
    assert "Seçilen kategori bulunamadı." in yanit.get_data(as_text=True)
    with veritabani_baglantisi(test_veritabani) as baglanti:
        sayi = baglanti.execute("SELECT COUNT(*) FROM etkinlikler").fetchone()[0]
    assert sayi == 0


def test_gecersiz_zaman_araligi_etkinlik_eklemez(
    istemci: FlaskClient,
    test_veritabani: Path,
    ornek_sorumlu: int,
) -> None:
    """Bitişi başlangıçtan önce olan formun reddedilip veri yazılmadığını sınar."""
    token = _oturum_ac(istemci, ornek_sorumlu)
    kategori_id = _kategori_id(test_veritabani)
    veri = _etkinlik_formu(kategori_id)
    veri["bitis_zamani"] = "2027-01-10T14:00"

    yanit = istemci.post(
        "/sorumlu/etkinlikler/yeni",
        data={**veri, "_csrf_token": token},
    )

    assert yanit.status_code == 400
    assert "Bitiş zamanı başlangıçtan sonra olmalıdır." in yanit.get_data(as_text=True)
    with veritabani_baglantisi(test_veritabani) as baglanti:
        sayi = baglanti.execute("SELECT COUNT(*) FROM etkinlikler").fetchone()[0]
    assert sayi == 0


def test_etkinlik_formu_anonim_kullaniciya_giris_yonlendirmesi_verir(
    istemci: FlaskClient,
) -> None:
    """Anonim kullanıcının sorumlu formundan giriş sayfasına yönlendirildiğini sınar."""
    yanit = istemci.get("/sorumlu/etkinlikler/yeni")

    assert yanit.status_code == 302
    assert yanit.headers["Location"].endswith("/giris")


def test_etkinlik_olusturma_csrf_olmadan_reddedilir(
    istemci: FlaskClient,
    ornek_sorumlu: int,
) -> None:
    """Etkinlik POST isteğinin ortak CSRF doğrulamasını kullandığını sınar."""
    _oturum_ac(istemci, ornek_sorumlu)

    yanit = istemci.post("/sorumlu/etkinlikler/yeni", data=_etkinlik_formu(1))

    assert yanit.status_code == 400


@pytest.mark.parametrize(
    "alan, deger, mesaj",
    [
        ("baslik", "   ", "Başlık, açıklama ve konum boş bırakılamaz."),
        ("kategori_id", "metin", "Kategori pozitif bir tam sayı olmalıdır."),
        ("kontenjan", "1.5", "Kontenjan pozitif bir tam sayı olmalıdır."),
        ("baslangic_zamani", "2027-02-30T10:00", "Başlangıç zamanı geçerli"),
    ],
)
def test_gecersiz_etkinlik_formu_kayit_olusturmaz(
    istemci: FlaskClient,
    test_veritabani: Path,
    ornek_sorumlu: int,
    alan: str,
    deger: str,
    mesaj: str,
) -> None:
    """Boş ve hatalı etkinlik alanlarının veritabanına yazılmadığını doğrular."""
    token = _oturum_ac(istemci, ornek_sorumlu)
    veri = _etkinlik_formu(_kategori_id(test_veritabani))
    veri[alan] = deger

    yanit = istemci.post(
        "/sorumlu/etkinlikler/yeni",
        data={**veri, "_csrf_token": token},
    )

    assert yanit.status_code == 400
    assert mesaj in yanit.get_data(as_text=True)
    with veritabani_baglantisi(test_veritabani) as baglanti:
        sayi = baglanti.execute("SELECT COUNT(*) FROM etkinlikler").fetchone()[0]
    assert sayi == 0


def test_var_olmayan_kulup_etkinlik_olusturmaz(
    istemci: FlaskClient,
    test_veritabani: Path,
    ornek_sorumlu: int,
) -> None:
    """Kulüp seçeneğinin yabancı anahtar ilişkisinin sunucuda doğrulandığını sınar."""
    token = _oturum_ac(istemci, ornek_sorumlu)
    veri = _etkinlik_formu(_kategori_id(test_veritabani), 999)

    yanit = istemci.post(
        "/sorumlu/etkinlikler/yeni",
        data={**veri, "_csrf_token": token},
    )

    assert yanit.status_code == 400
    assert "Seçilen kulüp bulunamadı." in yanit.get_data(as_text=True)
    with veritabani_baglantisi(test_veritabani) as baglanti:
        sayi = baglanti.execute("SELECT COUNT(*) FROM etkinlikler").fetchone()[0]
    assert sayi == 0


def test_genel_sorumlu_etkinlik_formunu_kategorilerle_gorur(
    istemci: FlaskClient,
    test_veritabani: Path,
    ornek_sorumlu: int,
) -> None:
    """Yetkili öğrencinin formunda başlangıç kategorilerinin sunulduğunu doğrular."""
    _oturum_ac(istemci, ornek_sorumlu)

    yanit = istemci.get("/sorumlu/etkinlikler/yeni")

    assert yanit.status_code == 200
    html = yanit.get_data(as_text=True)
    assert "Etkinlik oluştur" in html
    assert 'name="_csrf_token"' in html
    with veritabani_baglantisi(test_veritabani) as baglanti:
        kategori = baglanti.execute(
            "SELECT id FROM kategoriler WHERE ad = ?",
            ("Teknoloji",),
        ).fetchone()
    assert kategori is not None
    assert f'value="{kategori["id"]}"' in html
