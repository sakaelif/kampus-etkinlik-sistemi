"""Yönetici paneli, öğrenci listesi ve genel sorumlu yetkisi testleri."""

import re
import sqlite3
from pathlib import Path
from typing import Any

import pytest
from flask import Flask, session, template_rendered
from flask.testing import FlaskClient
from jinja2 import Template
from werkzeug.exceptions import Forbidden

from guvenlik import (
    CSRF_OTURUM_ANAHTARI,
    erisim_kontrolu,
    genel_sorumlu_mu,
    guncel_kullanici,
)
from veritabani import veritabani_baglantisi


@pytest.fixture
def yonetici_istemci(istemci: FlaskClient, ornek_yonetici: int) -> FlaskClient:
    """Mevcut yönetici fixture'ıyla oturumlu test istemcisi hazırlar."""
    with istemci.session_transaction() as oturum:
        oturum["kullanici_id"] = ornek_yonetici
    return istemci


def _ogrenci_satirlari(html: str) -> list[list[str]]:
    """Yalnız öğrenci tablosunun gövdesindeki hücreleri satırlar halinde okur."""
    govde = re.search(r"<tbody>(.*?)</tbody>", html, re.DOTALL)
    if govde is None:
        return []
    return [
        [hucre.strip() for hucre in re.findall(r"<td>(.*?)</td>", satir, re.DOTALL)]
        for satir in re.findall(r"<tr>(.*?)</tr>", govde.group(1), re.DOTALL)
    ]


def test_yonetici_panelde_ogrencileri_ve_genel_yetkileri_gorur(
    yonetici_istemci: FlaskClient,
    test_veritabani: Path,
    ornek_ogrenci: int,
    ornek_sorumlu: int,
) -> None:
    """İki öğrenci türünün alanlarını gösterir; yöneticiyi tabloya dahil etmez."""
    assert ornek_sorumlu != ornek_ogrenci
    with veritabani_baglantisi(test_veritabani) as baglanti:
        baglanti.execute(
            "UPDATE kullanicilar SET ogrenci_numarasi = ? WHERE id = ?",
            ("000123", ornek_ogrenci),
        )
    yanit = yonetici_istemci.get("/yonetici")
    html = yanit.get_data(as_text=True)
    assert yanit.status_code == 200
    assert yanit.content_type.startswith("text/html")
    assert '<h1 id="panel-basligi">Yönetici paneli</h1>' in html
    # Beşinci işlem hücresi ayrıca form testlerinde doğrulanır; eski alanlar korunur.
    assert [satir[:4] for satir in _ogrenci_satirlari(html)] == [
        [
            "Örnek Sorumlu",
            "20260002",
            "sorumlu@example.test",
            "Genel etkinlik sorumlusu",
        ],
        ["Örnek Öğrenci", "000123", "ogrenci@example.test", "Normal öğrenci"],
    ]
    assert "yonetici@example.test" not in html
    assert 'href="/static/css/stil.css"' in html
    assert "<footer>" in html
    assert 'scope="col"' in html
    assert 'class="ogrenci-tablosu"' in html


def test_ogrenci_yokken_bos_liste_mesaji_gosterilir(
    yonetici_istemci: FlaskClient,
) -> None:
    """Yalnız yönetici bulunan DB'de tablo yerine anlaşılır boş mesajı sunar."""
    yanit = yonetici_istemci.get("/yonetici")
    html = yanit.get_data(as_text=True)
    assert yanit.status_code == 200
    assert "Henüz kayıtlı öğrenci bulunmuyor." in html
    assert _ogrenci_satirlari(html) == []


@pytest.mark.parametrize(
    "kimlik", [None, True, "1", 999], ids=["anonim", "bool", "metin", "yok"]
)
def test_anonim_ve_gecersiz_kimlik_panelden_girise_yonlendirilir(
    istemci: FlaskClient, ornek_ogrenci: int, kimlik: object
) -> None:
    """Geçersiz kimlikler öğrenci listesini alamaz ve 302 /giris alır."""
    assert ornek_ogrenci > 0
    with istemci.session_transaction() as oturum:
        oturum["kullanici_id"] = kimlik
    yanit = istemci.get("/yonetici")
    assert yanit.status_code == 302
    assert yanit.headers["Location"] == "/giris"
    assert "ogrenci@example.test" not in yanit.get_data(as_text=True)


@pytest.mark.parametrize("ornek", ["ornek_ogrenci", "ornek_sorumlu"])
def test_ogrenci_ve_genel_sorumlu_panelden_403_alir(
    istemci: FlaskClient, request: pytest.FixtureRequest, ornek: str
) -> None:
    """Genel sorumlu dahil öğrenciler öğrenci listesini alamaz; yönlendirme yoktur."""
    kimlik: int = request.getfixturevalue(ornek)
    with istemci.session_transaction() as oturum:
        oturum.update(kullanici_id=kimlik, rol="yonetici")
    yanit = istemci.get("/yonetici")
    assert yanit.status_code == 403
    assert "Location" not in yanit.headers
    assert "@example.test" not in yanit.get_data(as_text=True)
    assert "<tbody>" not in yanit.get_data(as_text=True)


def test_silinmis_yonetici_oturumu_anonim_kabul_edilir(
    yonetici_istemci: FlaskClient, test_veritabani: Path, ornek_yonetici: int
) -> None:
    """Silinen yönetici eski session ile panel açamaz; girişe yönlendirilir."""
    with veritabani_baglantisi(test_veritabani) as baglanti:
        baglanti.execute("DELETE FROM kullanicilar WHERE id = ?", (ornek_yonetici,))
    yanit = yonetici_istemci.get("/yonetici")
    assert yanit.status_code == 302
    assert yanit.headers["Location"] == "/giris"


def test_dbde_yonetici_rolu_degistiginde_eski_oturum_paneli_acamaz(
    yonetici_istemci: FlaskClient, test_veritabani: Path, ornek_yonetici: int
) -> None:
    """Rol değişimi sonraki istekte 403 ve navigasyon bağlantısının kaybına yansır."""
    assert yonetici_istemci.get("/yonetici").status_code == 200
    with veritabani_baglantisi(test_veritabani) as baglanti:
        baglanti.execute(
            "UPDATE kullanicilar SET rol='ogrenci', ogrenci_numarasi=? WHERE id=?",
            ("009999", ornek_yonetici),
        )
    assert yonetici_istemci.get("/yonetici").status_code == 403
    assert 'href="/yonetici"' not in yonetici_istemci.get("/").get_data(as_text=True)


def test_ogrenciler_ad_ve_id_ile_tutarli_siralanir(
    yonetici_istemci: FlaskClient,
    test_veritabani: Path,
    ornek_ogrenci: int,
    ornek_sorumlu: int,
) -> None:
    """Aynı ada sahip öğrencilerde eklenme kimliği deterministik ikinci sıradır."""
    with veritabani_baglantisi(test_veritabani) as baglanti:
        baglanti.execute(
            "UPDATE kullanicilar SET ad_soyad=? WHERE rol=?", ("Ada", "ogrenci")
        )
    ilk = _ogrenci_satirlari(yonetici_istemci.get("/yonetici").get_data(as_text=True))
    assert ornek_ogrenci < ornek_sorumlu
    assert [s[2] for s in ilk] == ["ogrenci@example.test", "sorumlu@example.test"]
    with veritabani_baglantisi(test_veritabani) as baglanti:
        baglanti.execute(
            "UPDATE kullanicilar SET ad_soyad=? WHERE id=?", ("Zeynep", ornek_ogrenci)
        )
    son = _ogrenci_satirlari(yonetici_istemci.get("/yonetici").get_data(as_text=True))
    assert [s[0] for s in son] == ["Ada", "Zeynep"]
    assert [s[2] for s in son] == ["sorumlu@example.test", "ogrenci@example.test"]


def test_genel_sorumlu_durumu_sonraki_istekte_guncellenir(
    yonetici_istemci: FlaskClient, test_veritabani: Path, ornek_ogrenci: int
) -> None:
    """Test DB'sinde yetki 0→1→0 değiştiğinde panel güncel durumu gösterir."""
    for yetki, metin in [
        (0, "Normal öğrenci"),
        (1, "Genel etkinlik sorumlusu"),
        (0, "Normal öğrenci"),
    ]:
        with veritabani_baglantisi(test_veritabani) as baglanti:
            baglanti.execute(
                "UPDATE kullanicilar SET sorumlu_yetkisi=? WHERE id=?",
                (yetki, ornek_ogrenci),
            )
        satirlar = _ogrenci_satirlari(
            yonetici_istemci.get("/yonetici").get_data(as_text=True)
        )
        assert satirlar[0][3] == metin


def test_get_panel_butun_kullanici_alanlarini_ve_yetkileri_korur(
    yonetici_istemci: FlaskClient,
    test_veritabani: Path,
    ornek_ogrenci: int,
    ornek_sorumlu: int,
) -> None:
    """Tekrarlı GET'ler parola, kimlik, rol ve yetki dahil bütün alanları korur."""
    assert ornek_ogrenci != ornek_sorumlu
    with veritabani_baglantisi(test_veritabani) as baglanti:
        once = [
            tuple(s) for s in baglanti.execute("SELECT * FROM kullanicilar ORDER BY id")
        ]
    for _ in range(2):
        assert yonetici_istemci.get("/yonetici").status_code == 200
    with veritabani_baglantisi(test_veritabani) as baglanti:
        sonra = [
            tuple(s) for s in baglanti.execute("SELECT * FROM kullanicilar ORDER BY id")
        ]
    assert once == sonra


@pytest.mark.parametrize("alan", ["ad_soyad", "ogrenci_numarasi", "eposta"])
def test_ogrenci_alanlarindaki_html_guvenle_kacislanir(
    yonetici_istemci: FlaskClient, test_veritabani: Path, ornek_ogrenci: int, alan: str
) -> None:
    """Üç metin alanındaki script içeriği tabloya kod olarak yazılmaz."""
    with veritabani_baglantisi(test_veritabani) as baglanti:
        # Sütun adı yalnızca testin sabit parametre listesinden gelir.
        baglanti.execute(
            f"UPDATE kullanicilar SET {alan}=? WHERE id=?",
            ("<script>alert(1)</script>", ornek_ogrenci),
        )
    html = yonetici_istemci.get("/yonetici").get_data(as_text=True)
    assert "<script>" not in html
    assert "&lt;script&gt;alert(1)&lt;/script&gt;" in html


def test_sablona_yalniz_gerekli_ogrenci_alanlari_tasinir(
    uygulama: Flask,
    yonetici_istemci: FlaskClient,
    test_veritabani: Path,
    ornek_ogrenci: int,
) -> None:
    """Parola özeti sorgu görünümüne, şablon bağlamına veya HTML'e taşınmaz."""
    gorunumler: list[list[sqlite3.Row]] = []

    def kaydet(sender: Flask, template: Template, context: dict[str, Any]) -> None:
        """Gerçek render bağlamındaki öğrenci satırlarını gözlemler."""
        gorunumler.append(context["ogrenciler"])

    with veritabani_baglantisi(test_veritabani) as baglanti:
        ozetler = [
            s[0] for s in baglanti.execute("SELECT parola_ozeti FROM kullanicilar")
        ]
    with template_rendered.connected_to(kaydet, uygulama):
        html = yonetici_istemci.get("/yonetici").get_data(as_text=True)
    assert len(gorunumler) == 1
    assert gorunumler[0][0]["id"] == ornek_ogrenci
    assert set(gorunumler[0][0].keys()) == {
        "id",
        "ad_soyad",
        "ogrenci_numarasi",
        "eposta",
        "sorumlu_yetkisi",
    }
    assert all(ozet not in html for ozet in ozetler)


@pytest.mark.parametrize(
    "ornek", [None, "ornek_ogrenci", "ornek_sorumlu", "ornek_yonetici"]
)
def test_panel_navigasyonu_yalniz_yoneticiye_gosterilir(
    istemci: FlaskClient, request: pytest.FixtureRequest, ornek: str | None
) -> None:
    """Panel bağlantısı dört erişim türünden yalnız güncel yöneticiye sunulur."""
    if ornek is not None:
        with istemci.session_transaction() as oturum:
            oturum["kullanici_id"] = request.getfixturevalue(ornek)
    html = istemci.get("/").get_data(as_text=True)
    assert ('href="/yonetici">Yönetici paneli</a>' in html) is (
        ornek == "ornek_yonetici"
    )
    if ornek == "ornek_yonetici":
        assert istemci.get("/yonetici").status_code == 200


def test_gercek_yonetici_girisi_dogrudan_panele_yonlenir(
    istemci: FlaskClient, ornek_yonetici: int
) -> None:
    """Yönetici girişi panele gider; ana sayfa menüsü ve çıkış CSRF'si korunur."""
    istemci.get("/giris")
    with istemci.session_transaction() as oturum:
        token = oturum[CSRF_OTURUM_ANAHTARI]
    yanit = istemci.post(
        "/giris",
        data={
            "eposta": "yonetici@example.test",
            "giris_turu": "yonetici",
            "parola": "Test-Parolasi-123",
            "_csrf_token": token,
        },
    )
    assert yanit.status_code == 302
    assert yanit.headers["Location"] == "/yonetici"
    html = istemci.get("/").get_data(as_text=True)
    assert 'href="/yonetici">Yönetici paneli</a>' in html
    panel = istemci.get("/yonetici").get_data(as_text=True)
    assert '<form class="cikis-formu" method="post" action="/cikis">' in panel
    with istemci.session_transaction() as oturum:
        assert oturum["kullanici_id"] == ornek_yonetici
        yeni_token = oturum[CSRF_OTURUM_ANAHTARI]
    assert f'name="_csrf_token" value="{yeni_token}"' in panel


@pytest.fixture(params=[("sorumlu-yap", 1), ("sorumlu-yetkisini-kaldir", 0)])
def yetki_islemi(request: pytest.FixtureRequest) -> tuple[str, int]:
    """Aynı güvenlik sözleşmesini iki gerçek POST işlemi için çalıştırır."""
    islem: tuple[str, int] = request.param
    return islem


def _csrf_verisi(istemci: FlaskClient) -> dict[str, str]:
    """Gerçek giriş görünümünden geçerli oturum tokenını alır."""
    istemci.get("/giris")
    with istemci.session_transaction() as oturum:
        return {"_csrf_token": oturum[CSRF_OTURUM_ANAHTARI]}


def _kullanici_kayitlari(veritabani: Path) -> list[dict[str, Any]]:
    """Yan etkileri yalnız yetki sütunuyla sınırlamak için bütün alanları okur."""
    with veritabani_baglantisi(veritabani) as baglanti:
        return [
            dict(satir)
            for satir in baglanti.execute("SELECT * FROM kullanicilar ORDER BY id")
        ]


def test_yonetici_yetki_degistirir_yalniz_hedef_alan_guncellenir(
    yonetici_istemci: FlaskClient,
    test_veritabani: Path,
    ornek_ogrenci: int,
    ornek_sorumlu: int,
    yetki_islemi: tuple[str, int],
) -> None:
    """Verme/kaldırma tek alanı değiştirir; mesaj, yeni durum ve tek form doğrudur."""
    islem, yetki = yetki_islemi
    hedef = ornek_ogrenci if yetki == 1 else ornek_sorumlu
    once = _kullanici_kayitlari(test_veritabani)
    veri = _csrf_verisi(yonetici_istemci)
    # Form alanları hedef veya yetkiyi belirleyemez; route ve sunucu sabitleri belirler.
    veri.update(rol="yonetici", sorumlu_yetkisi=str(1 - yetki), kullanici_id="999")
    yanit = yonetici_istemci.post(f"/yonetici/kullanicilar/{hedef}/{islem}", data=veri)
    assert yanit.status_code == 302
    assert yanit.headers["Location"] == "/yonetici"
    for kayit in once:
        if kayit["id"] == hedef:
            kayit["sorumlu_yetkisi"] = yetki
    assert _kullanici_kayitlari(test_veritabani) == once
    html = yonetici_istemci.get("/yonetici").get_data(as_text=True)
    mesaj = "yetkisi verildi." if yetki else "yetkisi kaldırıldı."
    assert mesaj in html
    assert '<th scope="col">İşlemler</th>' in html
    satirlar = re.findall(r"<tr>(.*?)</tr>", html, re.DOTALL)
    hedef_eposta = "ogrenci@example.test" if yetki else "sorumlu@example.test"
    satir = next(s for s in satirlar if hedef_eposta in s)
    sonraki = "sorumlu-yetkisini-kaldir" if yetki else "sorumlu-yap"
    assert satir.count('<form class="yetki-formu"') == 1
    assert f'action="/yonetici/kullanicilar/{hedef}/{sonraki}"' in satir
    assert 'method="post"' in satir
    assert f'name="_csrf_token" value="{veri["_csrf_token"]}"' in satir
    assert ("Yetkiyi kaldır</button>" if yetki else "Yetki ver</button>") in satir
    assert ("Genel etkinlik sorumlusu" if yetki else "Normal öğrenci") in satir
    with yonetici_istemci.session_transaction() as oturum:
        assert "rol" not in oturum and "sorumlu_yetkisi" not in oturum


@pytest.mark.parametrize("ornek", [None, "ornek_ogrenci", "ornek_sorumlu"])
def test_yetkisiz_yetki_postu_veriyi_degistirmez(
    istemci: FlaskClient,
    test_veritabani: Path,
    request: pytest.FixtureRequest,
    ornek_ogrenci: int,
    ornek_sorumlu: int,
    ornek: str | None,
    yetki_islemi: tuple[str, int],
) -> None:
    """Geçerli CSRF'ye rağmen anonim 302, öğrenci/sorumlu 403 alır; DB aynıdır."""
    islem, yetki = yetki_islemi
    hedef = ornek_ogrenci if yetki else ornek_sorumlu
    if ornek is not None:
        with istemci.session_transaction() as oturum:
            oturum["kullanici_id"] = request.getfixturevalue(ornek)
    once = _kullanici_kayitlari(test_veritabani)
    veri = _csrf_verisi(istemci)
    veri.update(rol="yonetici", sorumlu_yetkisi="1", kullanici_id="999")
    yanit = istemci.post(f"/yonetici/kullanicilar/{hedef}/{islem}", data=veri)
    assert yanit.status_code == (302 if ornek is None else 403)
    if ornek is None:
        assert yanit.headers["Location"] == "/giris"
    assert _kullanici_kayitlari(test_veritabani) == once


def test_eski_yonetici_oturumu_yetki_islemi_yapamaz(
    yonetici_istemci: FlaskClient,
    test_veritabani: Path,
    ornek_yonetici: int,
    ornek_ogrenci: int,
    yetki_islemi: tuple[str, int],
) -> None:
    """Önceki yönetici oturumu güncel DB rolü değişince 403 alır; hedef korunur."""
    veri = _csrf_verisi(yonetici_istemci)
    with veritabani_baglantisi(test_veritabani) as baglanti:
        baglanti.execute(
            "UPDATE kullanicilar SET rol='ogrenci', ogrenci_numarasi=? WHERE id=?",
            ("009999", ornek_yonetici),
        )
    once = _kullanici_kayitlari(test_veritabani)
    islem, _ = yetki_islemi
    yanit = yonetici_istemci.post(
        f"/yonetici/kullanicilar/{ornek_ogrenci}/{islem}", data=veri
    )
    assert yanit.status_code == 403
    assert _kullanici_kayitlari(test_veritabani) == once


@pytest.mark.parametrize(
    "hedef, kod",
    [
        ("yonetici", 400),
        ("999999", 404),
        (str(2**63 - 1), 404),
        ("0", 400),
        (str(2**63), 400),
        (str(10**100), 400),
        ("-1", 404),
        ("abc", 404),
        ("1.5", 404),
        ("1%20OR%201=1", 404),
    ],
)
def test_gecersiz_hedef_kontrollu_hata_ve_yan_etkisizlik(
    yonetici_istemci: FlaskClient,
    test_veritabani: Path,
    ornek_yonetici: int,
    ornek_ogrenci: int,
    hedef: str,
    kod: int,
    yetki_islemi: tuple[str, int],
) -> None:
    """Yönetici hedefi, yok/geçersiz/SQLite sınırı dışı ID 500 veya UPDATE üretmez."""
    assert ornek_ogrenci != ornek_yonetici
    kimlik = str(ornek_yonetici) if hedef == "yonetici" else hedef
    once = _kullanici_kayitlari(test_veritabani)
    islem, _ = yetki_islemi
    yanit = yonetici_istemci.post(
        f"/yonetici/kullanicilar/{kimlik}/{islem}",
        data=_csrf_verisi(yonetici_istemci),
    )
    assert yanit.status_code == kod
    assert _kullanici_kayitlari(test_veritabani) == once


@pytest.mark.parametrize("token", [None, "hatali-token"])
def test_yetki_postu_csrf_olmadan_reddedilir(
    yonetici_istemci: FlaskClient,
    test_veritabani: Path,
    ornek_ogrenci: int,
    ornek_sorumlu: int,
    token: str | None,
    yetki_islemi: tuple[str, int],
) -> None:
    """Eksik/hatalı CSRF, gerçek yöneticinin durum değiştiren isteğini engeller."""
    islem, yetki = yetki_islemi
    hedef = ornek_ogrenci if yetki else ornek_sorumlu
    _csrf_verisi(yonetici_istemci)
    once = _kullanici_kayitlari(test_veritabani)
    veri = {} if token is None else {"_csrf_token": token}
    yanit = yonetici_istemci.post(f"/yonetici/kullanicilar/{hedef}/{islem}", data=veri)
    assert yanit.status_code == 400
    assert _kullanici_kayitlari(test_veritabani) == once


def test_get_yetki_degistirmez(
    yonetici_istemci: FlaskClient,
    test_veritabani: Path,
    ornek_ogrenci: int,
    yetki_islemi: tuple[str, int],
) -> None:
    """Gerçek POST adresinde GET 405 verir; bütün kullanıcı alanları korunur."""
    once = _kullanici_kayitlari(test_veritabani)
    islem, _ = yetki_islemi
    yanit = yonetici_istemci.get(f"/yonetici/kullanicilar/{ornek_ogrenci}/{islem}")
    assert yanit.status_code == 405
    assert _kullanici_kayitlari(test_veritabani) == once


def test_tekrarlanan_islem_veriyi_yeniden_degistirmez(
    yonetici_istemci: FlaskClient,
    test_veritabani: Path,
    ornek_ogrenci: int,
    ornek_sorumlu: int,
    yetki_islemi: tuple[str, int],
) -> None:
    """Zaten istenen yetkideki hedef için iki POST da bilgilendirir; veri aynıdır."""
    islem, yetki = yetki_islemi
    hedef = ornek_sorumlu if yetki else ornek_ogrenci
    once = _kullanici_kayitlari(test_veritabani)
    veri = _csrf_verisi(yonetici_istemci)
    for _ in range(2):
        yanit = yonetici_istemci.post(
            f"/yonetici/kullanicilar/{hedef}/{islem}", data=veri
        )
        assert yanit.status_code == 302
        assert yanit.headers["Location"] == "/yonetici"
        html = yonetici_istemci.get("/yonetici").get_data(as_text=True)
        assert "zaten istenen durumda." in html
        assert _kullanici_kayitlari(test_veritabani) == once


def test_yazma_hatasinda_transaction_rollback_yapar(
    yonetici_istemci: FlaskClient,
    test_veritabani: Path,
    ornek_ogrenci: int,
    ornek_sorumlu: int,
    yetki_islemi: tuple[str, int],
) -> None:
    """Geçici DB'deki AFTER UPDATE hata enjeksiyonu ilk yazmayı da geri aldırır."""
    islem, yetki = yetki_islemi
    hedef = ornek_ogrenci if yetki else ornek_sorumlu
    with veritabani_baglantisi(test_veritabani) as baglanti:
        baglanti.execute(
            """CREATE TRIGGER test_yazma_hatasi AFTER UPDATE ON kullanicilar
            BEGIN SELECT RAISE(FAIL, 'test yazma hatasi'); END"""
        )
    once = _kullanici_kayitlari(test_veritabani)
    with pytest.raises(sqlite3.IntegrityError, match="test yazma hatasi"):
        yonetici_istemci.post(
            f"/yonetici/kullanicilar/{hedef}/{islem}",
            data=_csrf_verisi(yonetici_istemci),
        )
    assert _kullanici_kayitlari(test_veritabani) == once
    with yonetici_istemci.session_transaction() as oturum:
        assert not oturum.get("_flashes")


def test_acik_ogrenci_oturumunda_yetki_guncellenir_atama_korunur(
    uygulama: Flask,
    yonetici_istemci: FlaskClient,
    test_veritabani: Path,
    ornek_ogrenci: int,
    ornek_yonetici: int,
) -> None:
    """Bağımsız açık öğrenci oturumu 0→1→0 durumunu görür; eski atama yetki vermez."""
    with veritabani_baglantisi(test_veritabani) as baglanti:
        imlec = baglanti.execute(
            """INSERT INTO etkinlikler (
                baslik, aciklama, baslangic_zamani, bitis_zamani, konum,
                kontenjan, kategori_id, olusturan_id, durum, olusturma_tarihi
            ) VALUES ('Test', 'Açıklama', '2027-01-10T10:00:00Z',
                '2027-01-10T12:00:00Z', 'Kampüs', 20,
                (SELECT id FROM kategoriler LIMIT 1), ?, 'taslak',
                '2026-12-11T09:00:00Z')""",
            (ornek_yonetici,),
        )
        baglanti.execute(
            """INSERT INTO etkinlik_sorumlulari (
                etkinlik_id, kullanici_id, atayan_id, atanma_tarihi
            ) VALUES (?, ?, ?, '2026-12-11T09:00:00Z')""",
            (imlec.lastrowid, ornek_ogrenci, ornek_yonetici),
        )
        atamalar = [
            tuple(s) for s in baglanti.execute("SELECT * FROM etkinlik_sorumlulari")
        ]
    ogrenci = uygulama.test_client()
    veri = _csrf_verisi(ogrenci)
    veri.update(
        eposta="ogrenci@example.test", parola="Test-Parolasi-123", giris_turu="ogrenci"
    )
    assert ogrenci.post("/giris", data=veri).headers["Location"] == "/"
    yonetici_verisi = _csrf_verisi(yonetici_istemci)
    for islem, yetki in [
        (None, False),
        ("sorumlu-yap", True),
        ("sorumlu-yetkisini-kaldir", False),
    ]:
        if islem is not None:
            yanit = yonetici_istemci.post(
                f"/yonetici/kullanicilar/{ornek_ogrenci}/{islem}", data=yonetici_verisi
            )
            assert yanit.status_code == 302
        html = ogrenci.get("/").get_data(as_text=True)
        assert ("Öğrenci / Genel etkinlik sorumlusu" in html) is yetki
        with ogrenci.session_transaction() as oturum:
            mevcut_oturum = dict(oturum)
            assert oturum["kullanici_id"] == ornek_ogrenci
            assert "rol" not in oturum and "sorumlu_yetkisi" not in oturum
        with uygulama.test_request_context("/"):
            session.update(mevcut_oturum)
            kullanici = guncel_kullanici()
            assert genel_sorumlu_mu(kullanici) is yetki
            if yetki:
                assert erisim_kontrolu(kullanici, sorumlu=True) is None
            else:
                with pytest.raises(Forbidden):
                    erisim_kontrolu(kullanici, sorumlu=True)
        with veritabani_baglantisi(test_veritabani) as baglanti:
            assert [
                tuple(s) for s in baglanti.execute("SELECT * FROM etkinlik_sorumlulari")
            ] == atamalar
