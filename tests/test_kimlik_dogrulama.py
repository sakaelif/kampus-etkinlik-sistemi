"""Güncel kullanıcı görünümü ve genel erişim sözleşmesinin testleri."""

from pathlib import Path

import pytest
from flask import Flask, session
from flask.testing import FlaskClient
from werkzeug.wrappers import Response

from guvenlik import (
    CSRF_OTURUM_ANAHTARI,
    erisim_kontrolu,
    genel_sorumlu_mu,
    guncel_kullanici,
    ogrenci_mi,
    yonetici_mi,
)
from veritabani import veritabani_baglantisi


@pytest.fixture
def korunan_istemci(uygulama: Flask, istemci: FlaskClient) -> FlaskClient:
    """Yalnızca test uygulamasına gerçek yardımcıları kullanan route ekler."""

    @uygulama.route("/test-korunan/<alan>", methods=["GET", "POST"])
    def korunan(alan: str) -> Response | str:
        """Test için oturum, rol ve genel sorumlu erişimini uygular."""
        kurallar: dict[str, tuple[tuple[str, ...], bool]] = {
            "oturum": ((), False),
            "ogrenci": (("ogrenci",), False),
            "yonetici": (("yonetici",), False),
            "sorumlu": ((), True),
            "yonetici-veya-sorumlu": (("yonetici",), True),
        }
        roller, sorumlu = kurallar[alan]
        kullanici = guncel_kullanici()
        yanit = erisim_kontrolu(kullanici, roller=roller, sorumlu=sorumlu)
        if yanit is not None:
            return yanit
        assert kullanici is not None
        return str(kullanici["id"])

    return istemci


@pytest.mark.parametrize(
    "kimlik",
    [None, "", "1", "   ", 0, -1, True, False, 1.0, [], {}, 2**63, 10**100],
    ids=[
        "yok",
        "bos",
        "metin",
        "bosluk",
        "sifir",
        "negatif",
        "true",
        "false",
        "float",
        "liste",
        "sozluk",
        "sqlite-tasma",
        "buyuk-tamsayi",
    ],
)
def test_gecersiz_oturum_kimligi_anonimdir(
    uygulama: Flask, ornek_ogrenci: int, kimlik: object
) -> None:
    """Tür ve SQLite aralık hataları, bool dahil, var olan öğrenciye dönüşmez."""
    assert ornek_ogrenci == 1
    with uygulama.test_request_context("/"):
        session["kullanici_id"] = kimlik
        assert guncel_kullanici() is None


def test_anonim_kullanici_ve_rol_kontrolleri(uygulama: Flask) -> None:
    """Anonim görünüm None, bütün rol ve genel sorumlu kontrolleri False'dur."""
    with uygulama.test_request_context("/"):
        assert guncel_kullanici() is None
        assert not ogrenci_mi(None)
        assert not yonetici_mi(None)
        assert not genel_sorumlu_mu(None)


@pytest.mark.parametrize(
    "ornek, ogrenci, yonetici, sorumlu",
    [
        ("ornek_ogrenci", True, False, False),
        ("ornek_yonetici", False, True, False),
        ("ornek_sorumlu", True, False, True),
    ],
)
def test_guncel_gorunum_dogru_rolu_ve_guvenli_alanlari_dondurur(
    uygulama: Flask,
    request: pytest.FixtureRequest,
    ornek: str,
    ogrenci: bool,
    yonetici: bool,
    sorumlu: bool,
) -> None:
    """Öğrenci/yönetici/sorumlu ayrımını ve parola özetsiz sütun listesini doğrular."""
    kimlik: int = request.getfixturevalue(ornek)
    with uygulama.test_request_context("/"):
        session["kullanici_id"] = kimlik
        session["rol"] = "yonetici"
        session["sorumlu_yetkisi"] = 1
        kullanici = guncel_kullanici()
        assert kullanici is not None
        assert kullanici["id"] == kimlik
        assert set(kullanici.keys()) == {
            "id",
            "ad_soyad",
            "ogrenci_numarasi",
            "eposta",
            "rol",
            "sorumlu_yetkisi",
        }
        assert ogrenci_mi(kullanici) is ogrenci
        assert yonetici_mi(kullanici) is yonetici
        assert genel_sorumlu_mu(kullanici) is sorumlu


@pytest.mark.parametrize("sil", [False, True], ids=["bulunmayan", "silinmis"])
def test_bulunmayan_ve_silinmis_kullanici_anonime_doner(
    korunan_istemci: FlaskClient, test_veritabani: Path, ornek_ogrenci: int, sil: bool
) -> None:
    """Eski veya olmayan kimlik korunan endpoint'te giriş yönlendirmesi alır."""
    if sil:
        with veritabani_baglantisi(test_veritabani) as baglanti:
            baglanti.execute("DELETE FROM kullanicilar WHERE id = ?", (ornek_ogrenci,))
    with korunan_istemci.session_transaction() as oturum:
        oturum["kullanici_id"] = ornek_ogrenci if sil else 999
    yanit = korunan_istemci.get("/test-korunan/oturum")
    assert yanit.status_code == 302
    assert yanit.headers["Location"] == "/giris"
    assert (
        'class="giris-baglantisi" href="/giris">Giriş yap</a>'
        in korunan_istemci.get("/").get_data(as_text=True)
    )


@pytest.mark.parametrize("alan", ["oturum", "ogrenci", "yonetici", "sorumlu"])
def test_anonim_korunan_get_ve_post_girise_yonlendirilir(
    korunan_istemci: FlaskClient, alan: str
) -> None:
    """Geçerli CSRF ile anonim GET/POST erişimi 403 yerine /giris'e 302 alır."""
    korunan_istemci.get("/giris")
    with korunan_istemci.session_transaction() as oturum:
        token = oturum[CSRF_OTURUM_ANAHTARI]
    for metot in ["GET", "POST"]:
        yanit = korunan_istemci.open(
            f"/test-korunan/{alan}", method=metot, data={"_csrf_token": token}
        )
        assert yanit.status_code == 302
        assert yanit.headers["Location"] == "/giris"


@pytest.mark.parametrize(
    "ornek, izinler",
    [
        ("ornek_ogrenci", {"oturum", "ogrenci"}),
        ("ornek_yonetici", {"oturum", "yonetici", "yonetici-veya-sorumlu"}),
        ("ornek_sorumlu", {"oturum", "ogrenci", "sorumlu", "yonetici-veya-sorumlu"}),
    ],
)
def test_oturumlu_erisimin_rol_ve_genel_yetki_matrisi(
    korunan_istemci: FlaskClient,
    request: pytest.FixtureRequest,
    ornek: str,
    izinler: set[str],
) -> None:
    """Gerçek erişim yardımcıları GET/POST'ta izin veya yönlendirmesiz 403 verir."""
    kimlik: int = request.getfixturevalue(ornek)
    with korunan_istemci.session_transaction() as oturum:
        oturum["kullanici_id"] = kimlik
    korunan_istemci.get("/giris")
    with korunan_istemci.session_transaction() as oturum:
        token = oturum[CSRF_OTURUM_ANAHTARI]
    for alan in ["oturum", "ogrenci", "yonetici", "sorumlu", "yonetici-veya-sorumlu"]:
        for metot in ["GET", "POST"]:
            yanit = korunan_istemci.open(
                f"/test-korunan/{alan}", method=metot, data={"_csrf_token": token}
            )
            assert yanit.status_code == (200 if alan in izinler else 403)
            assert "Location" not in yanit.headers


def test_genel_yetki_verilmesi_ve_kaldirilmasi_eski_oturumda_yansir(
    korunan_istemci: FlaskClient, test_veritabani: Path, ornek_ogrenci: int
) -> None:
    """DB'deki yetki 0→1→0 değişimi aynı istemcinin sonraki isteğine yansır."""
    with korunan_istemci.session_transaction() as oturum:
        oturum["kullanici_id"] = ornek_ogrenci
        oturum["sorumlu_yetkisi"] = 1
    assert korunan_istemci.get("/test-korunan/sorumlu").status_code == 403
    with veritabani_baglantisi(test_veritabani) as baglanti:
        baglanti.execute(
            "UPDATE kullanicilar SET sorumlu_yetkisi=1 WHERE id=?", (ornek_ogrenci,)
        )
    assert korunan_istemci.get("/test-korunan/sorumlu").status_code == 200
    assert "Genel etkinlik sorumlusu" in korunan_istemci.get("/").get_data(as_text=True)
    with veritabani_baglantisi(test_veritabani) as baglanti:
        baglanti.execute(
            "UPDATE kullanicilar SET sorumlu_yetkisi=0 WHERE id=?", (ornek_ogrenci,)
        )
    assert korunan_istemci.get("/test-korunan/sorumlu").status_code == 403
    assert "Genel etkinlik sorumlusu" not in korunan_istemci.get("/").get_data(
        as_text=True
    )


def test_rol_degisikligi_sonraki_istekte_okunur(
    korunan_istemci: FlaskClient, test_veritabani: Path, ornek_yonetici: int
) -> None:
    """Yönetici DB'de öğrenci yapıldığında eski oturumu yönetici erişimini kaybeder."""
    with korunan_istemci.session_transaction() as oturum:
        oturum["kullanici_id"] = ornek_yonetici
    assert korunan_istemci.get("/test-korunan/yonetici").status_code == 200
    with veritabani_baglantisi(test_veritabani) as baglanti:
        baglanti.execute(
            "UPDATE kullanicilar SET rol='ogrenci', ogrenci_numarasi=? WHERE id=?",
            ("0999", ornek_yonetici),
        )
    assert korunan_istemci.get("/test-korunan/yonetici").status_code == 403
    assert korunan_istemci.get("/test-korunan/ogrenci").status_code == 200


def test_ayni_transaction_baglantisindan_guncel_yetki_okunur(
    uygulama: Flask, test_veritabani: Path, ornek_ogrenci: int
) -> None:
    """Verilen bağlantı commit edilmemiş güncellemeyi de görür; önbellek kullanılmaz."""
    with (
        uygulama.test_request_context("/"),
        veritabani_baglantisi(test_veritabani) as baglanti,
    ):
        session["kullanici_id"] = ornek_ogrenci
        assert not genel_sorumlu_mu(guncel_kullanici(baglanti))
        baglanti.execute(
            "UPDATE kullanicilar SET sorumlu_yetkisi=1 WHERE id=?", (ornek_ogrenci,)
        )
        assert genel_sorumlu_mu(guncel_kullanici(baglanti))


def test_cikis_sonrasinda_korunan_route_anonim_davranir(
    korunan_istemci: FlaskClient, ornek_ogrenci: int
) -> None:
    """Çıkıştan sonra korunan route'a erişim giriş yönlendirmesine döner."""
    with korunan_istemci.session_transaction() as oturum:
        oturum["kullanici_id"] = ornek_ogrenci
    assert korunan_istemci.get("/test-korunan/oturum").status_code == 200
    korunan_istemci.get("/giris")
    with korunan_istemci.session_transaction() as oturum:
        token = oturum[CSRF_OTURUM_ANAHTARI]
    korunan_istemci.post("/cikis", data={"_csrf_token": token})
    assert korunan_istemci.get("/test-korunan/oturum").status_code == 302


def test_korunan_post_csrf_kontrolunu_atlayamaz(korunan_istemci: FlaskClient) -> None:
    """Global CSRF eksik tokenı erişim yönlendirmesinden önce 400 ile reddeder."""
    assert korunan_istemci.post("/test-korunan/oturum").status_code == 400
