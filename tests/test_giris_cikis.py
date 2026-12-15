"""Gerçek formlarla giriş, oturum yenileme, çıkış ve arayüz regresyon testleri."""

import re
from pathlib import Path

import pytest
from flask import Flask
from flask.testing import FlaskClient
from werkzeug.security import generate_password_hash

from guvenlik import CSRF_OTURUM_ANAHTARI
from veritabani import veritabani_baglantisi


def _csrf_al(istemci: FlaskClient) -> str:
    """Gerçek sayfayı açar ve istemcinin CSRF tokenını döndürür."""
    istemci.get("/giris")
    with istemci.session_transaction() as oturum:
        token: str = oturum[CSRF_OTURUM_ANAHTARI]
    return token


@pytest.fixture
def giris_formu(istemci: FlaskClient) -> dict[str, str]:
    """Mevcut örnek öğrenciye uygun, gerçek CSRF tokenlı giriş formu hazırlar."""
    return {
        "eposta": "ogrenci@example.test",
        "parola": "Test-Parolasi-123",
        "giris_turu": "ogrenci",
        "_csrf_token": _csrf_al(istemci),
    }


def test_formlar_ayri_gorunumlerde_etiket_ve_csrf_ile_gosterilir(
    istemci: FlaskClient,
) -> None:
    """Giriş/kayıt görünümlerinin etiket, autocomplete ve CSRF alanlarını doğrular."""
    html = istemci.get("/giris").get_data(as_text=True)
    kayit_html = istemci.get("/giris?gorunum=kayit").get_data(as_text=True)
    kimlikler = re.findall(r'\bid="([^"]+)"', html + kayit_html)
    assert len(kimlikler) == len(set(kimlikler))
    assert '<form method="post" action="/giris">' in html
    assert '<form method="post" action="/kayit">' not in html
    assert '<form method="post" action="/kayit">' in kayit_html
    assert '<form method="post" action="/giris">' not in kayit_html
    assert '<label for="giris-eposta">' in html
    assert '<label for="giris-parola">' in html
    assert 'autocomplete="username"' in html
    assert 'autocomplete="current-password"' in html
    assert 'autocomplete="new-password"' in kayit_html
    assert html.count('name="_csrf_token"') == 1
    assert kayit_html.count('name="_csrf_token"') == 1
    assert "Giriş yap</button>" in html
    assert 'href="/giris"' in html
    assert 'action="/cikis"' not in html


@pytest.mark.parametrize("ek", ["", "?gorunum=", "?gorunum=gecersiz", "?gorunum=KAYIT"])
def test_varsayilan_ve_gecersiz_gorunum_yalniz_giris_gosterir(
    istemci: FlaskClient, ek: str
) -> None:
    """Varsayılan ve tanımsız görünüm değerleri yalnızca giriş formunu açar."""
    yanit = istemci.get("/giris" + ek)
    html = yanit.get_data(as_text=True)
    assert yanit.status_code == 200
    assert '<form method="post" action="/giris">' in html
    assert '<form method="post" action="/kayit">' not in html
    assert "Hesabınız yok mu?" in html
    assert 'href="/giris?gorunum=kayit">Hemen kayıt olun</a>' in html
    nav = re.search(r"<nav[^>]*>(.*?)</nav>", html, re.DOTALL)
    assert nav is not None
    assert re.findall(r'href="([^"]+)"', nav.group(1))[-1] == "/giris"
    assert 'class="giris-baglantisi" href="/giris">Giriş yap</a>' in nav.group(1)


def test_giris_kayit_baglantilari_iki_yonde_calisir(istemci: FlaskClient) -> None:
    """Gerçek bağlantıları izleyerek giriş→kayıt→giriş görünümünü doğrular."""
    html = istemci.get("/giris").get_data(as_text=True)
    baglanti = re.search(r'href="([^"]+)">Hemen kayıt olun</a>', html)
    assert baglanti is not None
    kayit = istemci.get(baglanti.group(1)).get_data(as_text=True)
    assert '<form method="post" action="/kayit">' in kayit
    assert '<form method="post" action="/giris">' not in kayit
    assert "Zaten hesabınız var mı?" in kayit
    geri = re.search(r'Zaten hesabınız var mı\? <a href="([^"]+)">Giriş yap</a>', kayit)
    assert geri is not None
    giris = istemci.get(geri.group(1)).get_data(as_text=True)
    assert '<form method="post" action="/giris">' in giris
    assert '<form method="post" action="/kayit">' not in giris


@pytest.mark.parametrize(
    "sayfa, hedef, mesaj",
    [
        ("/giris", "/giris", "E-posta, parola veya giriş türü geçersiz."),
        ("/giris?gorunum=kayit", "/kayit", "Ad soyad boş olamaz."),
    ],
)
def test_ayri_formlar_gercek_csrf_tokeniyla_korunur(
    istemci: FlaskClient, sayfa: str, hedef: str, mesaj: str
) -> None:
    """İki görünümdeki token geçerlidir; tokensız POST ise formdan önce reddedilir."""
    html = istemci.get(sayfa).get_data(as_text=True)
    token = re.search(r'name="_csrf_token" value="([^"]+)"', html)
    assert token is not None
    eksik = istemci.post(hedef, data={})
    assert eksik.status_code == 400
    assert mesaj not in eksik.get_data(as_text=True)
    yanit = istemci.post(hedef, data={"_csrf_token": token.group(1)})
    assert yanit.status_code == 400
    assert mesaj in yanit.get_data(as_text=True)


@pytest.mark.parametrize(
    "ornek, eposta, gorunum",
    [
        ("ornek_ogrenci", "  OGRENCI@EXAMPLE.TEST  ", "Öğrenci"),
        ("ornek_yonetici", "yonetici@example.test", "Yönetici"),
        ("ornek_sorumlu", "sorumlu@example.test", "Genel etkinlik sorumlusu"),
    ],
)
def test_ogrenci_yonetici_ve_sorumlu_ayni_formdan_giris_yapar(
    istemci: FlaskClient,
    giris_formu: dict[str, str],
    request: pytest.FixtureRequest,
    ornek: str,
    eposta: str,
    gorunum: str,
) -> None:
    """Doğru sekme rolü doğrular; yönetici panel, öğrenciler ana sayfa alır."""
    kimlik: int = request.getfixturevalue(ornek)
    giris_formu["eposta"] = eposta
    giris_formu["giris_turu"] = "yonetici" if ornek == "ornek_yonetici" else "ogrenci"
    yanit = istemci.post("/giris", data=giris_formu)
    assert yanit.status_code == 302
    hedef = "/yonetici" if ornek == "ornek_yonetici" else "/"
    assert yanit.headers["Location"] == hedef
    with istemci.session_transaction() as oturum:
        assert oturum["kullanici_id"] == kimlik
        assert set(oturum) <= {"kullanici_id", "_csrf_token", "_flashes"}
    html = istemci.get(hedef).get_data(as_text=True)
    assert html.count("Başarıyla giriş yaptınız.") == 1
    assert gorunum in html
    assert '<form class="cikis-formu" method="post" action="/cikis">' in html
    assert 'name="_csrf_token"' in html
    assert 'class="giris-baglantisi"' not in html
    assert giris_formu["parola"] not in html
    assert "Başarıyla giriş yaptınız." not in istemci.get(hedef).get_data(as_text=True)


def test_yeni_ogrenci_kayit_parolasiyla_giris_yapar(
    istemci: FlaskClient, giris_formu: dict[str, str]
) -> None:
    """Gerçek kayıt→giriş zincirinde parola boşlukları değiştirilmeden doğrulanır."""
    parola = "  Gercek-Kayit-Parolasi  "
    veri = {
        **giris_formu,
        "ad_soyad": "Yeni Öğrenci",
        "ogrenci_numarasi": "000009",
        "eposta": "yeni@example.test",
        "parola": parola,
    }
    assert istemci.post("/kayit", data=veri).status_code == 302
    assert (
        istemci.post("/giris", data={**veri, "parola": parola.strip()}).status_code
        == 400
    )
    assert istemci.post("/giris", data=veri).status_code == 302
    with istemci.session_transaction() as oturum:
        assert isinstance(oturum["kullanici_id"], int)


@pytest.mark.parametrize(
    "degisiklik",
    [
        {"eposta": None},
        {"eposta": ""},
        {"eposta": "  "},
        {"eposta": "gecersiz"},
        {"eposta": "a@@b.test"},
        {"eposta": "olmayan@example.test"},
        {"parola": None},
        {"parola": ""},
        {"parola": "        "},
        {"parola": "yanlis-parola"},
        {"eposta": "'OR/**/1=1;--@example.test"},
        {"parola": "' OR 1=1; --"},
    ],
    ids=[
        "eposta-eksik",
        "eposta-bos",
        "eposta-bosluk",
        "eposta-bicim",
        "iki-at",
        "olmayan",
        "parola-eksik",
        "parola-bos",
        "parola-bosluk",
        "yanlis-parola",
        "sql-eposta",
        "sql-parola",
    ],
)
def test_basarisiz_giris_genel_hata_verir_anonim_ve_veriler_korunur(
    istemci: FlaskClient,
    test_veritabani: Path,
    ornek_ogrenci: int,
    giris_formu: dict[str, str],
    degisiklik: dict[str, str | None],
) -> None:
    """Geçersiz girişte genel 400 mesajı, anonim oturum ve değişmeyen DB bekler."""
    assert ornek_ogrenci > 0
    with veritabani_baglantisi(test_veritabani) as baglanti:
        once = [tuple(s) for s in baglanti.execute("SELECT * FROM kullanicilar")]
    for alan, deger in degisiklik.items():
        if deger is None:
            giris_formu.pop(alan)
        else:
            giris_formu[alan] = deger
    yanit = istemci.post("/giris", data=giris_formu)
    html = yanit.get_data(as_text=True)
    assert yanit.status_code == 400
    assert html.count("E-posta, parola veya giriş türü geçersiz.") == 1
    assert '<form method="post" action="/giris">' in html
    assert '<form method="post" action="/kayit">' not in html
    assert "Traceback" not in html
    assert "parola_ozeti" not in html
    with istemci.session_transaction() as oturum:
        assert "kullanici_id" not in oturum
        assert "parola" not in oturum
    with veritabani_baglantisi(test_veritabani) as baglanti:
        sonra = [tuple(s) for s in baglanti.execute("SELECT * FROM kullanicilar")]
    assert sonra == once


def test_giris_eski_oturumu_temizler_ve_csrf_yeniler(
    istemci: FlaskClient, ornek_ogrenci: int, giris_formu: dict[str, str]
) -> None:
    """Girişte eski oturum silinir; eski token reddedilir, yenisiyle çıkılır."""
    with istemci.session_transaction() as oturum:
        oturum.update(kullanici_id=999, rol="yonetici", sorumlu_yetkisi=1, eski="veri")
    giris_formu.update(rol="yonetici", kullanici_id="999", sorumlu_yetkisi="1")
    assert istemci.post("/giris", data=giris_formu).status_code == 302
    with istemci.session_transaction() as oturum:
        assert oturum["kullanici_id"] == ornek_ogrenci
        assert set(oturum) == {"kullanici_id", "_csrf_token", "_flashes"}
        yeni_token = oturum[CSRF_OTURUM_ANAHTARI]
    assert yeni_token != giris_formu["_csrf_token"]
    assert istemci.post("/cikis", data=giris_formu).status_code == 400
    assert istemci.post("/cikis", data={"_csrf_token": yeni_token}).status_code == 302


def test_cikis_kimligi_ve_eski_csrf_tokenini_kaldirir(
    istemci: FlaskClient, ornek_ogrenci: int, giris_formu: dict[str, str]
) -> None:
    """Çıkış eski oturumu temizler; anonim token ve çıkış mesajı oluşturulur."""
    assert ornek_ogrenci > 0
    istemci.post("/giris", data=giris_formu)
    token = _csrf_al(istemci)
    yanit = istemci.post("/cikis", data={"_csrf_token": token})
    assert yanit.status_code == 302
    assert yanit.headers["Location"] == "/giris"
    with istemci.session_transaction() as oturum:
        assert set(oturum) == {"_flashes"}
    html = istemci.get("/giris").get_data(as_text=True)
    assert html.count("Başarıyla çıkış yaptınız.") == 1
    assert 'class="giris-baglantisi" href="/giris">Giriş yap</a>' in html
    assert _csrf_al(istemci) != token
    assert istemci.post("/cikis", data={"_csrf_token": token}).status_code == 400


def test_get_cikis_oturumu_degistirmez(
    istemci: FlaskClient, ornek_ogrenci: int, giris_formu: dict[str, str]
) -> None:
    """GET /cikis 405 verir ve oturum açık kalır."""
    istemci.post("/giris", data=giris_formu)
    assert istemci.get("/cikis").status_code == 405
    with istemci.session_transaction() as oturum:
        assert oturum["kullanici_id"] == ornek_ogrenci


def test_anonim_cikis_gecerli_csrf_ile_guvenle_girise_doner(
    istemci: FlaskClient, giris_formu: dict[str, str]
) -> None:
    """Anonim çıkış idempotenttir; CSRF denetimi sonrasında 302 ile girişe döner."""
    assert istemci.post("/cikis", data=giris_formu).status_code == 302
    with istemci.session_transaction() as oturum:
        assert "kullanici_id" not in oturum


@pytest.mark.parametrize("adres", ["/giris", "/cikis"])
@pytest.mark.parametrize("token", [None, "yanlis"], ids=["eksik", "yanlis"])
def test_giris_ve_cikis_csrf_olmadan_oturumu_degistirmez(
    istemci: FlaskClient,
    ornek_ogrenci: int,
    giris_formu: dict[str, str],
    adres: str,
    token: str | None,
) -> None:
    """İki POST'ta eksik/yanlış token mevcut oturum verisine dokunmadan reddedilir."""
    with istemci.session_transaction() as oturum:
        oturum["kullanici_id"] = ornek_ogrenci
        once = dict(oturum)
    giris_formu.pop("_csrf_token")
    if token is not None:
        giris_formu["_csrf_token"] = token
    assert istemci.post(adres, data=giris_formu).status_code == 400
    with istemci.session_transaction() as oturum:
        assert dict(oturum) == once


@pytest.mark.parametrize("adres", ["/giris", "/cikis"])
def test_baska_istemcinin_csrf_tokeni_reddedilir(
    uygulama: Flask, giris_formu: dict[str, str], adres: str
) -> None:
    """Başka oturuma ait token giriş ve çıkışta kabul edilmez."""
    baska = uygulama.test_client()
    _csrf_al(baska)
    assert baska.post(adres, data=giris_formu).status_code == 400


def test_iki_istemcinin_giris_ve_cikisi_bagimsizdir(
    uygulama: Flask,
    istemci: FlaskClient,
    ornek_ogrenci: int,
    ornek_yonetici: int,
    giris_formu: dict[str, str],
) -> None:
    """Bir istemcide çıkış diğer istemcinin kullanıcı kimliğini değiştirmez."""
    istemci.post("/giris", data=giris_formu)
    ikinci = uygulama.test_client()
    ikinci.post(
        "/giris",
        data={
            "eposta": "yonetici@example.test",
            "giris_turu": "yonetici",
            "parola": giris_formu["parola"],
            "_csrf_token": _csrf_al(ikinci),
        },
    )
    istemci.post("/cikis", data={"_csrf_token": _csrf_al(istemci)})
    with ikinci.session_transaction() as oturum:
        assert oturum["kullanici_id"] == ornek_yonetici
        assert oturum["kullanici_id"] != ornek_ogrenci


def test_basarisiz_giris_mevcut_kimligi_degistirmez(
    istemci: FlaskClient, ornek_ogrenci: int, giris_formu: dict[str, str]
) -> None:
    """Hatalı yeniden giriş başka bir kullanıcı kimliği oluşturmaz."""
    istemci.post("/giris", data=giris_formu)
    giris_formu.update(parola="yanlis", _csrf_token=_csrf_al(istemci))
    assert istemci.post("/giris", data=giris_formu).status_code == 400
    with istemci.session_transaction() as oturum:
        assert oturum["kullanici_id"] == ornek_ogrenci


def test_giris_hatasi_html_kacisi_ve_parola_gizliligini_korur(
    istemci: FlaskClient, giris_formu: dict[str, str]
) -> None:
    """Giriş e-postası kaçışlanır; hata doğru formdadır, parola geri yazılmaz."""
    giris_formu.update(eposta='"><script>alert(1)</script>', parola="Gizli-Test-789")
    html = istemci.post("/giris", data=giris_formu).get_data(as_text=True)
    assert '<form method="post" action="/kayit">' not in html
    assert "E-posta, parola veya giriş türü geçersiz." in html
    assert "&lt;script&gt;" in html
    assert "<script>" not in html
    assert giris_formu["parola"] not in html


def test_navigasyonda_kullanici_adi_kacislanir_ozet_sizmaz(
    istemci: FlaskClient, test_veritabani: Path, ornek_ogrenci: int
) -> None:
    """DB'deki ad HTML'e güvenle yazılır; parola özeti ortak şablona sızmaz."""
    with veritabani_baglantisi(test_veritabani) as baglanti:
        baglanti.execute(
            "UPDATE kullanicilar SET ad_soyad = ? WHERE id = ?",
            ("<script>ad</script>", ornek_ogrenci),
        )
        ozet = baglanti.execute("SELECT parola_ozeti FROM kullanicilar").fetchone()[0]
    with istemci.session_transaction() as oturum:
        oturum["kullanici_id"] = ornek_ogrenci
    html = istemci.get("/").get_data(as_text=True)
    assert "&lt;script&gt;ad&lt;/script&gt;" in html
    assert "<script>" not in html
    assert ozet not in html


def test_giris_parolasi_yeni_kayit_kurallariyla_yeniden_kisitlanmaz(
    istemci: FlaskClient,
    test_veritabani: Path,
    ornek_ogrenci: int,
    giris_formu: dict[str, str],
) -> None:
    """Giriş mevcut özeti doğrular; kayıt uzunluk kuralını mevcut hesaba dayatmaz."""
    with veritabani_baglantisi(test_veritabani) as baglanti:
        baglanti.execute(
            "UPDATE kullanicilar SET parola_ozeti = ? WHERE id = ?",
            (generate_password_hash("eski"), ornek_ogrenci),
        )
    giris_formu["parola"] = "eski"
    assert istemci.post("/giris", data=giris_formu).status_code == 302
