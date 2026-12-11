"""Yönetici paneli erişimi ve salt okunur öğrenci listesinin testleri."""

import re
import sqlite3
from pathlib import Path
from typing import Any

import pytest
from flask import Flask, template_rendered
from flask.testing import FlaskClient
from jinja2 import Template

from guvenlik import CSRF_OTURUM_ANAHTARI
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
    assert _ogrenci_satirlari(html) == [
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
