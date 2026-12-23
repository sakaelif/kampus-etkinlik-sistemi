"""Giriş sekmeleri, gerçek rol eşleşmesi, navigasyon ve ana sayfa testleri."""

import re

import pytest
from flask.testing import FlaskClient

from guvenlik import CSRF_OTURUM_ANAHTARI


def _giris_formu(istemci: FlaskClient, eposta: str) -> dict[str, str]:
    """Gerçek sayfadan CSRF tokenıyla temel giriş verisi hazırlar."""
    istemci.get("/giris")
    with istemci.session_transaction() as oturum:
        token: str = oturum[CSRF_OTURUM_ANAHTARI]
    return {"eposta": eposta, "parola": "Test-Parolasi-123", "_csrf_token": token}


@pytest.mark.parametrize("tur", ["ogrenci", "yonetici"])
def test_giris_sekmeleri_ve_kayit_baglantisi(istemci: FlaskClient, tur: str) -> None:
    """İki sekme aynı endpoint'i kullanır; yalnız öğrenci sekmesi kayıt sunar."""
    yol = "/giris" if tur == "ogrenci" else "/giris?giris_turu=yonetici"
    yanit = istemci.get(yol)
    html = yanit.get_data(as_text=True)
    assert yanit.status_code == 200
    assert "Devam etmek için hesabınıza giriş yapın." in html
    assert 'class="giris-basligi">Kampüs Etkinlik Sistemi</h1>' in html
    assert "Öğrenci girişi</a>" in html
    assert "Yönetici girişi</a>" in html
    assert f'name="giris_turu" value="{tur}"' in html
    etiket = "Yönetici" if tur == "yonetici" else "Öğrenci"
    assert f'aria-current="page">{etiket} girişi</a>' in html
    assert ('href="/giris?gorunum=kayit"' in html) is (tur == "ogrenci")
    assert '<form method="post" action="/giris">' in html
    assert 'type="password"' in html


def test_gecersiz_get_sekmesi_ogrenciye_doner(istemci: FlaskClient) -> None:
    """GET'te tanımlanmamış seçim güvenli varsayılan öğrenci görünümünü açar."""
    html = istemci.get("/giris?giris_turu=gecersiz").get_data(as_text=True)
    assert 'name="giris_turu" value="ogrenci"' in html
    assert 'href="/giris?gorunum=kayit"' in html


@pytest.mark.parametrize(
    "ornek, eposta, tur",
    [
        ("ornek_ogrenci", "ogrenci@example.test", "yonetici"),
        ("ornek_yonetici", "yonetici@example.test", "ogrenci"),
    ],
)
def test_dogru_parola_yanlis_rol_sekmesinde_oturum_acmaz(
    istemci: FlaskClient,
    request: pytest.FixtureRequest,
    ornek: str,
    eposta: str,
    tur: str,
) -> None:
    """Gerçek DB rolü seçilen sekmeyle uyuşmazsa genel 400 ve anonimlik korunur."""
    assert request.getfixturevalue(ornek) > 0
    veri = _giris_formu(istemci, eposta)
    veri.update(giris_turu=tur, rol=tur, kullanici_id="999", sorumlu_yetkisi="1")
    yanit = istemci.post("/giris", data=veri)
    html = yanit.get_data(as_text=True)
    assert yanit.status_code == 400
    assert "E-posta, parola veya giriş türü geçersiz." in html
    assert "hesabı bulunamadı" not in html
    assert f'name="giris_turu" value="{tur}"' in html
    assert ('href="/giris?gorunum=kayit"' in html) is (tur == "ogrenci")
    with istemci.session_transaction() as oturum:
        assert "kullanici_id" not in oturum
        assert "rol" not in oturum
        assert "sorumlu_yetkisi" not in oturum


@pytest.mark.parametrize(
    "tur", ["", "sorumlu", "admin", "YONETICI", " yonetici ", "<script>"]
)
def test_gecersiz_post_giris_turu_dogru_parolayla_da_reddedilir(
    istemci: FlaskClient, ornek_ogrenci: int, tur: str
) -> None:
    """POST'ta boş, takma ad veya zararlı tür sessizce geçerli role dönüştürülmez."""
    assert ornek_ogrenci > 0
    veri = _giris_formu(istemci, "ogrenci@example.test")
    yanit = istemci.post("/giris", data={**veri, "giris_turu": tur})
    html = yanit.get_data(as_text=True)
    assert yanit.status_code == 400
    assert "E-posta, parola veya giriş türü geçersiz." in html
    assert 'name="giris_turu" value="ogrenci"' in html
    assert "<script>" not in html
    with istemci.session_transaction() as oturum:
        assert "kullanici_id" not in oturum


@pytest.mark.parametrize(
    "ornek, eposta, kod",
    [
        ("ornek_ogrenci", "ogrenci@example.test", 302),
        ("ornek_yonetici", "yonetici@example.test", 400),
    ],
)
def test_eksik_giris_turu_yalniz_ogrenci_varsayilanini_kullanir(
    istemci: FlaskClient,
    request: pytest.FixtureRequest,
    ornek: str,
    eposta: str,
    kod: int,
) -> None:
    """Eksik alan öğrenci varsayılanıdır; yöneticiye otomatik rol seçimi yapmaz."""
    kimlik: int = request.getfixturevalue(ornek)
    veri = _giris_formu(istemci, eposta)
    assert "giris_turu" not in veri
    yanit = istemci.post("/giris", data=veri)
    assert yanit.status_code == kod
    with istemci.session_transaction() as oturum:
        assert oturum.get("kullanici_id") == (kimlik if kod == 302 else None)
    if kod == 302:
        assert yanit.headers["Location"] == "/"


@pytest.mark.parametrize(
    "tur, eposta",
    [("ogrenci", "ogrenci@example.test"), ("yonetici", "yonetici@example.test")],
)
def test_hatali_parolada_gecerli_sekme_korunur(
    istemci: FlaskClient, ornek_ogrenci: int, ornek_yonetici: int, tur: str, eposta: str
) -> None:
    """Her iki sekmede hata seçimi korur; parola ve kimlik yanıta/session'a sızmaz."""
    assert ornek_ogrenci != ornek_yonetici
    veri = _giris_formu(istemci, eposta)
    veri.update(giris_turu=tur, parola="Yanlis-Gizli-Parola")
    yanit = istemci.post("/giris", data=veri)
    html = yanit.get_data(as_text=True)
    assert yanit.status_code == 400
    assert f'name="giris_turu" value="{tur}"' in html
    assert veri["parola"] not in html
    with istemci.session_transaction() as oturum:
        assert "kullanici_id" not in oturum


def test_anonim_ana_sayfa_tanitim_ve_gercek_baglantilar_sunar(
    istemci: FlaskClient,
) -> None:
    """Tanıtım geçici altyapı metni veya çalışmayan modül bağlantısı içermez."""
    html = istemci.get("/").get_data(as_text=True)
    assert "Kampüs etkinliklerini" in html
    assert "Ortak proje altyapısı hazır" not in html
    assert "başlangıç sayfasıdır" not in html
    assert "Öğrenci kaydı</a>" in html
    assert "Merhaba," not in html
    assert 'class="kullanici-adi"' not in html
    assert set(re.findall(r'href="([^"]+)"', html)) == {
        "/",
        "/giris",
        "/giris?gorunum=kayit",
        "/static/css/stil.css",
    }


@pytest.mark.parametrize(
    "ornek, ad, rol",
    [
        ("ornek_ogrenci", "Örnek Öğrenci", "Öğrenci"),
        ("ornek_sorumlu", "Örnek Sorumlu", "Öğrenci / Genel etkinlik sorumlusu"),
        ("ornek_yonetici", "Örnek Yönetici", "Yönetici"),
    ],
)
def test_oturumlu_ana_sayfa_ve_ayri_kullanici_rol_gorunumu(
    istemci: FlaskClient, request: pytest.FixtureRequest, ornek: str, ad: str, rol: str
) -> None:
    """Oturumlu roller kişisel karşılanır ve ilgili panel bağlantısını görür."""
    with istemci.session_transaction() as oturum:
        oturum["kullanici_id"] = request.getfixturevalue(ornek)
    html = istemci.get("/").get_data(as_text=True)
    assert f"<h1>Merhaba, {ad}</h1>" in html
    assert f'<span class="kullanici-adi">{ad}</span>' in html
    rol_alani = re.search(
        r'<small class="kullanici-rolu">(.*?)</small>', html, re.DOTALL
    )
    assert rol_alani is not None
    assert rol_alani.group(1).strip() == rol
    assert 'class="menu-baglantilari"' in html
    assert 'href="/etkinlikler">Etkinlikler</a>' in html
    assert '<form class="cikis-formu" method="post" action="/cikis">' in html
    assert 'name="_csrf_token"' in html
    assert 'class="giris-baglantisi"' not in html
    if ornek == "ornek_sorumlu":
        assert 'href="/sorumlu"' in html
    if ornek == "ornek_yonetici":
        assert 'href="/yonetici/etkinlikler"' in html


def test_hazir_olmayan_alanlar_sade_kartlarda_acikca_belirtilir(
    istemci: FlaskClient, ornek_ogrenci: int
) -> None:
    """Etkinlik ve kulüp kartları gerçek listeleri açar."""
    with istemci.session_transaction() as oturum:
        oturum["kullanici_id"] = ornek_ogrenci
    html = istemci.get("/").get_data(as_text=True)
    kartlar = re.findall(r'<article class="kart">(.*?)</article>', html, re.DOTALL)
    assert len(kartlar) == 4
    assert re.findall(r"<h3>(.*?)</h3>", html) == [
        "Etkinlikler",
        "Öğrenci kulüpleri",
        "Başvurular",
        "Öğrenci önerileri",
    ]
    assert 'href="/etkinlikler">Etkinlikleri görüntüle</a>' in kartlar[0]
    assert 'href="/kulupler">Kulüpleri görüntüle</a>' in kartlar[1]
    for kart in kartlar[2:]:
        assert "Henüz kullanıma açılmadı." in kart
        assert "<a " not in kart
        assert "<button" not in kart


@pytest.mark.parametrize("ornek", ["ornek_ogrenci", "ornek_sorumlu", "ornek_yonetici"])
def test_ortak_navigasyon_gercek_endpointleri_acar(
    istemci: FlaskClient, request: pytest.FixtureRequest, ornek: str
) -> None:
    """Role göre görünen ortak bağlantıların gerçek GET yanıtlarını doğrular."""
    with istemci.session_transaction() as oturum:
        oturum["kullanici_id"] = request.getfixturevalue(ornek)
    html = istemci.get("/").get_data(as_text=True)
    menu = html.split('<div class="menu-baglantilari">', 1)[1].split("</div>", 1)[0]
    yollar = set(re.findall(r'href="([^"]+)"', menu))
    beklenen = {"/etkinlikler", "/etkinlikler/arsiv", "/kulupler"}
    if ornek == "ornek_yonetici":
        beklenen |= {"/yonetici", "/yonetici/etkinlikler"}
    if ornek == "ornek_sorumlu":
        beklenen.add("/sorumlu")
    assert yollar == beklenen
    for yol in yollar:
        assert istemci.get(yol).status_code == 200
