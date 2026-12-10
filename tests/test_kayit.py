"""Öğrenci kaydı, form güvenliği ve veri bütünlüğü testleri."""

import re
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from threading import Barrier

import pytest
from flask import Flask
from flask.testing import FlaskClient
from werkzeug.security import check_password_hash

from guvenlik import CSRF_OTURUM_ANAHTARI
from veritabani import veritabani_baglantisi
from zaman import utc_simdi, veritabani_metninden


@pytest.fixture
def kayit_formu(istemci: FlaskClient) -> dict[str, str]:
    """Gerçek kayıt sayfasından üretilen CSRF tokenıyla geçerli form hazırlar."""
    html = istemci.get("/giris?gorunum=kayit").get_data(as_text=True)
    eslesme = re.search(r'name="_csrf_token" value="([^"]+)"', html)
    assert eslesme is not None
    return {
        "ad_soyad": "Yeni Öğrenci",
        "ogrenci_numarasi": "001234",
        "eposta": "yeni@example.test",
        "parola": "Kayit-Parolasi-123",
        "_csrf_token": eslesme.group(1),
    }


def _kayitlari_oku(veritabani: Path) -> list[tuple[object, ...]]:
    """Başarısız istek öncesi ve sonrasını karşılaştırmak için tüm alanları okur."""
    with veritabani_baglantisi(veritabani) as baglanti:
        return [
            tuple(satir)
            for satir in baglanti.execute("SELECT * FROM kullanicilar ORDER BY id")
        ]


def test_giris_sayfasi_kayit_formunu_gosterir(
    istemci: FlaskClient, test_veritabani: Path
) -> None:
    """GET'in ortak şablonu, doğru formu ve alan etiketlerini sunduğunu doğrular."""
    yanit = istemci.get("/giris?gorunum=kayit")
    html = yanit.get_data(as_text=True)

    assert yanit.status_code == 200
    assert yanit.content_type.startswith("text/html")
    assert '<form method="post" action="/kayit">' in html
    for alan, kimlik in [
        ("ad_soyad", "ad-soyad"),
        ("ogrenci_numarasi", "ogrenci-numarasi"),
        ("eposta", "eposta"),
        ("parola", "parola"),
    ]:
        assert f'name="{alan}"' in html
        assert f'id="{kimlik}"' in html
        assert f'<label for="{kimlik}">' in html
    assert 'type="password"' in html
    assert 'name="_csrf_token"' in html
    assert "Kayıt ol</button>" in html
    assert 'href="/static/css/stil.css"' in html
    assert 'name="viewport"' in html
    assert "<footer>" in html
    assert "Giriş özelliği henüz kullanıma açılmadı." not in html
    assert '<form method="post" action="/giris">' not in html
    assert 'href="/giris"' in html
    assert _kayitlari_oku(test_veritabani) == []
    with istemci.session_transaction() as oturum:
        assert oturum[CSRF_OTURUM_ANAHTARI] in html


def test_ana_sayfadan_kayit_ekranina_ulasilir(istemci: FlaskClient) -> None:
    """Ana menünün mevcut kayıt endpoint'ine bağlantı verdiğini doğrular."""
    assert 'href="/giris"' in istemci.get("/").get_data(as_text=True)


def test_basarili_kayit_dogru_bilgileri_ozet_ve_utc_ile_saklar(
    istemci: FlaskClient, test_veritabani: Path, kayit_formu: dict[str, str]
) -> None:
    """Öğrenciyi doğru varsayılanlarla ekler, 302 döner ve otomatik giriş yapmaz."""
    kayit_formu.update(
        ad_soyad="  Yeni Öğrenci  ",
        ogrenci_numarasi="  001234  ",
        eposta="  YENI@EXAMPLE.TEST  ",
    )
    once = utc_simdi().replace(microsecond=0)

    yanit = istemci.post("/kayit", data=kayit_formu)

    assert yanit.status_code == 302
    assert yanit.headers["Location"] == "/giris"
    with veritabani_baglantisi(test_veritabani) as baglanti:
        kayit = baglanti.execute("SELECT * FROM kullanicilar").fetchone()
    assert len(_kayitlari_oku(test_veritabani)) == 1
    assert kayit["ad_soyad"] == "Yeni Öğrenci"
    assert kayit["ogrenci_numarasi"] == "001234"
    assert kayit["eposta"] == "yeni@example.test"
    assert kayit["rol"] == "ogrenci"
    assert kayit["sorumlu_yetkisi"] == 0
    assert kayit["parola_ozeti"] != kayit_formu["parola"]
    assert check_password_hash(kayit["parola_ozeti"], kayit_formu["parola"])
    assert once <= veritabani_metninden(kayit["kayit_tarihi"]) <= utc_simdi()
    with istemci.session_transaction() as oturum:
        assert "kullanici_id" not in oturum
        assert "rol" not in oturum
        assert "sorumlu_yetkisi" not in oturum


def test_yonlendirmede_basari_mesaji_gorunur_yenileme_kaydi_tekrarlamaz(
    istemci: FlaskClient, test_veritabani: Path, kayit_formu: dict[str, str]
) -> None:
    """POST/Redirect/GET akışında başarı mesajı gösterilir ve yenileme veri eklemez."""
    yanit = istemci.post("/kayit", data=kayit_formu, follow_redirects=True)
    assert yanit.status_code == 200
    assert yanit.history[0].status_code == 302
    assert "Öğrenci kaydınız başarıyla oluşturuldu." in yanit.get_data(as_text=True)
    assert '<form method="post" action="/giris">' in yanit.get_data(as_text=True)
    assert '<form method="post" action="/kayit">' not in yanit.get_data(as_text=True)
    assert "başarıyla oluşturuldu" not in istemci.get("/giris").get_data(as_text=True)
    assert len(_kayitlari_oku(test_veritabani)) == 1


@pytest.mark.parametrize("alan", ["ad_soyad", "ogrenci_numarasi", "eposta", "parola"])
@pytest.mark.parametrize("deger", [None, "", " \t\n "], ids=["eksik", "bos", "bosluk"])
def test_zorunlu_alanlar_reddedilir_mevcut_kayit_korunur(
    istemci: FlaskClient,
    test_veritabani: Path,
    kayit_formu: dict[str, str],
    ornek_ogrenci: int,
    alan: str,
    deger: str | None,
) -> None:
    """Her eksik, boş veya whitespace alanı 400 ile reddeder ve DB'yi korur."""
    assert ornek_ogrenci > 0
    once = _kayitlari_oku(test_veritabani)
    if deger is None:
        kayit_formu.pop(alan)
    else:
        kayit_formu[alan] = deger

    yanit = istemci.post("/kayit", data=kayit_formu)

    assert yanit.status_code == 400
    assert 'role="alert"' in yanit.get_data(as_text=True)
    assert '<form method="post" action="/kayit">' in yanit.get_data(as_text=True)
    assert '<form method="post" action="/giris">' not in yanit.get_data(as_text=True)
    assert _kayitlari_oku(test_veritabani) == once


@pytest.mark.parametrize(
    "eposta", ["gecersiz", "a@b", "@example.test", "a@@b.test", "a b@c.test", "a@b."]
)
def test_gecersiz_eposta_bicimleri_reddedilir(
    istemci: FlaskClient,
    test_veritabani: Path,
    kayit_formu: dict[str, str],
    eposta: str,
) -> None:
    """CLI ile aynı temel e-posta biçimi dışındaki adreslerin eklenmesini önler."""
    kayit_formu["eposta"] = eposta
    yanit = istemci.post("/kayit", data=kayit_formu)
    assert yanit.status_code == 400
    assert "Geçerli bir e-posta" in yanit.get_data(as_text=True)
    assert _kayitlari_oku(test_veritabani) == []


@pytest.mark.parametrize("parola", ["1234567", "        ", "\t" * 8])
def test_gecersiz_parola_ve_yedi_karakter_siniri_reddedilir(
    istemci: FlaskClient,
    test_veritabani: Path,
    kayit_formu: dict[str, str],
    parola: str,
) -> None:
    """Yedi karakteri ve sekiz whitespace karakterini kayıt oluşturmadan reddeder."""
    kayit_formu["parola"] = parola
    assert istemci.post("/kayit", data=kayit_formu).status_code == 400
    assert _kayitlari_oku(test_veritabani) == []


@pytest.mark.parametrize("parola", ["12345678", "  abcdef  ", "şğüçöıİa"])
def test_gecerli_parola_siniri_ve_icerigi_korunur(
    istemci: FlaskClient,
    test_veritabani: Path,
    kayit_formu: dict[str, str],
    parola: str,
) -> None:
    """Sekiz karakteri, Unicode'u ve anlamlı parolanın dış boşluklarını korur."""
    kayit_formu["parola"] = parola
    assert istemci.post("/kayit", data=kayit_formu).status_code == 302
    with veritabani_baglantisi(test_veritabani) as baglanti:
        ozet = baglanti.execute("SELECT parola_ozeti FROM kullanicilar").fetchone()[0]
    assert ozet != parola
    assert check_password_hash(ozet, parola)
    assert not check_password_hash(ozet, parola + "x")
    if parola != parola.strip():
        assert not check_password_hash(ozet, parola.strip())


@pytest.mark.parametrize("numara", ["0", "000001", "A-42", "X" * 100])
def test_ogrenci_numarasi_ek_bicim_kurali_olmadan_metin_saklanir(
    istemci: FlaskClient,
    test_veritabani: Path,
    kayit_formu: dict[str, str],
    numara: str,
) -> None:
    """Baştaki sıfırları korur ve tanımlanmamış uzunluk/rakam sınırı uygulamaz."""
    kayit_formu["ogrenci_numarasi"] = numara
    assert istemci.post("/kayit", data=kayit_formu).status_code == 302
    with veritabani_baglantisi(test_veritabani) as baglanti:
        kayit = baglanti.execute(
            "SELECT ogrenci_numarasi, typeof(ogrenci_numarasi) FROM kullanicilar"
        ).fetchone()
    assert tuple(kayit) == (numara, "text")


@pytest.mark.parametrize(
    "alan, deger",
    [
        ("eposta", "ogrenci@example.test"),
        ("eposta", "  OGRENCI@EXAMPLE.TEST  "),
        ("ogrenci_numarasi", "20260001"),
        ("ogrenci_numarasi", " 20260001 "),
    ],
    ids=["eposta", "eposta-harf-farki", "numara", "numara-bosluk"],
)
def test_tekrarlanan_kayitlar_unique_ile_reddedilir_veriler_degismez(
    istemci: FlaskClient,
    test_veritabani: Path,
    kayit_formu: dict[str, str],
    ornek_ogrenci: int,
    alan: str,
    deger: str,
) -> None:
    """Gerçek UNIQUE hatalarını güvenle işler; tekrarlı denemeler veriyi bozmaz."""
    assert ornek_ogrenci > 0
    kayit_formu[alan] = deger
    once = _kayitlari_oku(test_veritabani)
    for _ in range(2):
        yanit = istemci.post("/kayit", data=kayit_formu)
        html = yanit.get_data(as_text=True)
        assert yanit.status_code == 400
        assert "Kayıt tamamlanamadı." in html
        assert "UNIQUE constraint" not in html
        assert "Traceback" not in html
        assert "kullanicilar." not in html
        assert _kayitlari_oku(test_veritabani) == once


def test_yonetici_epostasi_ogrenci_kaydinda_tekrar_kullanilamaz(
    istemci: FlaskClient,
    test_veritabani: Path,
    kayit_formu: dict[str, str],
    ornek_yonetici: int,
) -> None:
    """Yönetici e-postasının harf farkıyla tekrar kaydolmasını ve değişmesini önler."""
    assert ornek_yonetici > 0
    once = _kayitlari_oku(test_veritabani)
    kayit_formu["eposta"] = "YONETICI@example.test"
    assert istemci.post("/kayit", data=kayit_formu).status_code == 400
    assert _kayitlari_oku(test_veritabani) == once


def test_formdan_gelen_rol_yetki_kimlik_ve_tarih_yok_sayilir(
    istemci: FlaskClient, test_veritabani: Path, kayit_formu: dict[str, str]
) -> None:
    """İstemcinin yönetici, sorumlu veya belirli kimlikte hesap yaratmasını önler."""
    kayit_formu.update(
        rol="yonetici",
        sorumlu_yetkisi="1",
        kullanici_id="999",
        id="999",
        kayit_tarihi="2000-01-01T00:00:00Z",
        parola_ozeti="istemcinin-ozeti",
    )
    assert istemci.post("/kayit", data=kayit_formu).status_code == 302
    with veritabani_baglantisi(test_veritabani) as baglanti:
        kayit = baglanti.execute("SELECT * FROM kullanicilar").fetchone()
    assert kayit["rol"] == "ogrenci"
    assert kayit["sorumlu_yetkisi"] == 0
    assert kayit["id"] != 999
    assert kayit["kayit_tarihi"] != kayit_formu["kayit_tarihi"]
    assert check_password_hash(kayit["parola_ozeti"], kayit_formu["parola"])


@pytest.mark.parametrize("token", [None, "yanlis-token"], ids=["eksik", "gecersiz"])
def test_kayit_csrf_olmadan_yapilamaz(
    istemci: FlaskClient,
    test_veritabani: Path,
    kayit_formu: dict[str, str],
    token: str | None,
) -> None:
    """Eksik veya yanlış CSRF tokenını global korumayla kayıt öncesinde reddeder."""
    kayit_formu.pop("_csrf_token")
    if token is not None:
        kayit_formu["_csrf_token"] = token
    assert istemci.post("/kayit", data=kayit_formu).status_code == 400
    assert _kayitlari_oku(test_veritabani) == []


def test_baska_oturumun_csrf_tokeni_kayitta_reddedilir(
    uygulama: Flask, test_veritabani: Path, kayit_formu: dict[str, str]
) -> None:
    """Gerçek sayfadan alınmış tokenın farklı istemcide kullanılamadığını doğrular."""
    baska_istemci = uygulama.test_client()
    baska_istemci.get("/giris")
    assert baska_istemci.post("/kayit", data=kayit_formu).status_code == 400
    assert _kayitlari_oku(test_veritabani) == []


@pytest.mark.parametrize("alan", ["ad_soyad", "ogrenci_numarasi", "eposta"])
def test_sql_enjeksiyon_girdisi_komut_olarak_calistirilmaz(
    istemci: FlaskClient,
    test_veritabani: Path,
    kayit_formu: dict[str, str],
    alan: str,
) -> None:
    """Kurallara uygun SQL benzeri girdiyi metin kaydeder ve tabloyu korur."""
    girdi = "x');DROP/**/TABLE/**/kullanicilar;--"
    if alan == "eposta":
        girdi += "@example.test"
    kayit_formu[alan] = girdi

    assert istemci.post("/kayit", data=kayit_formu).status_code == 302

    with veritabani_baglantisi(test_veritabani) as baglanti:
        kayit = baglanti.execute("SELECT * FROM kullanicilar").fetchone()
    beklenen = girdi.lower() if alan == "eposta" else girdi
    assert kayit[alan] == beklenen
    assert len(_kayitlari_oku(test_veritabani)) == 1


@pytest.mark.parametrize("alan", ["ad_soyad", "ogrenci_numarasi", "eposta"])
def test_hatali_formda_html_kacisi_ve_parola_gizliligi_korunur(
    istemci: FlaskClient,
    test_veritabani: Path,
    kayit_formu: dict[str, str],
    alan: str,
) -> None:
    """Form geri gösterilirken HTML/öznitelik kaçışını ve parola gizliliğini sınar."""
    kayit_formu[alan] = '"><script>alert(1)</script>'
    hatali_alan = "ad_soyad" if alan == "ogrenci_numarasi" else "ogrenci_numarasi"
    kayit_formu[hatali_alan] = ""
    yanit = istemci.post("/kayit", data=kayit_formu)
    html = yanit.get_data(as_text=True)
    assert yanit.status_code == 400
    assert "<script>" not in html
    assert "&lt;script&gt;" in html
    assert "&#34;&gt;" in html
    assert kayit_formu["parola"] not in html
    assert _kayitlari_oku(test_veritabani) == []


@pytest.mark.parametrize("ortak_alan", ["eposta", "ogrenci_numarasi"])
def test_es_zamanli_kayitta_yalnizca_bir_kullanici_olusur(
    uygulama: Flask, test_veritabani: Path, ortak_alan: str
) -> None:
    """İki bağımsız istemcinin aynı benzersiz alanla yarışında tek kayıt kalır."""
    bekleme = Barrier(2)

    def kayit_dene(sira: int) -> int:
        """Ayrı oturum ve bağlantıyla eş zamanlı kayıt isteği gönderir."""
        istemci = uygulama.test_client()
        form = {
            "ad_soyad": f"Öğrenci {sira}",
            "ogrenci_numarasi": f"00{sira}",
            "eposta": f"ogrenci{sira}@example.test",
            "parola": "Guvenli123",
        }
        form[ortak_alan] = "ortak@example.test" if ortak_alan == "eposta" else "000"
        istemci.get("/giris")
        with istemci.session_transaction() as oturum:
            form["_csrf_token"] = oturum[CSRF_OTURUM_ANAHTARI]
        bekleme.wait(timeout=10)
        return istemci.post("/kayit", data=form).status_code

    with ThreadPoolExecutor(max_workers=2) as havuz:
        kodlar = list(havuz.map(kayit_dene, [1, 2]))

    assert sorted(kodlar) == [302, 400]
    assert len(_kayitlari_oku(test_veritabani)) == 1
