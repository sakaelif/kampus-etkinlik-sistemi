"""FG-42 gerçek sayımlar, rol erişimi ve veri bütünlüğü testleri."""

import re
import sqlite3
from datetime import UTC, datetime
from importlib import import_module
from pathlib import Path

import pytest
from flask.testing import FlaskClient

from moduller.istatistik import istatistikleri_oku
from veritabani import veritabani_baglantisi


def _sayimlar(html: str) -> dict[str, int]:
    return {
        ad: int(sayi) for ad, sayi in re.findall(r'<dd id="([^"]+)">(\d+)</dd>', html)
    }


def _oturum(istemci: FlaskClient, kimlik: int) -> None:
    with istemci.session_transaction() as oturum:
        oturum["kullanici_id"] = kimlik
        oturum["_csrf_token"] = "istatistik-test"


def test_bos_ve_baslangic_verisi(test_veritabani: Path) -> None:
    """Boş tablolar sıfır, varsayılan kategoriler yedi kayıt döndürür."""
    with veritabani_baglantisi(test_veritabani) as db:
        sonuc = istatistikleri_oku(db)
        kategoriler = sonuc["kategoriler"]
        assert isinstance(kategoriler, list)
        assert len(kategoriler) == 7
        assert all(k["sayi"] == 0 for k in kategoriler)
        assert sonuc["kulupler"] == []
        db.execute("DELETE FROM kategoriler")
        bos = istatistikleri_oku(db)
        assert bos["kategoriler"] == []
    for alan in ("kullanicilar", "etkinlikler", "basvurular", "oneriler"):
        satir = bos[alan]
        assert isinstance(satir, sqlite3.Row)
        assert all(deger == 0 for deger in satir)


def test_tek_yonetici_paneli(istemci: FlaskClient, ornek_yonetici: int) -> None:
    """Tek yöneticiyle gerçek panelde sıfır sayımlar ve kategori kökeni görünür."""
    _oturum(istemci, ornek_yonetici)
    yanit = istemci.get("/yonetici")
    assert yanit.status_code == 200
    sayilar = _sayimlar(yanit.get_data(as_text=True))
    assert sayilar["kullanicilar-toplam"] == sayilar["kullanicilar-yonetici"] == 1
    assert sayilar["kullanicilar-ogrenci"] == sayilar["kullanicilar-sorumlu"] == 0
    assert sayilar["kategoriler-toplam"] == 7
    assert sayilar["kulupler-toplam"] == sayilar["etkinlikler-toplam"] == 0
    assert sayilar["basvurular-toplam"] == sayilar["oneriler-toplam"] == 0
    assert sayilar["katilim-onayli"] == sayilar["katilim-yoklama"] == 0


@pytest.fixture
def dolu_veri(
    test_veritabani: Path, ornek_ogrenci: int, ornek_sorumlu: int, ornek_yonetici: int
) -> None:
    """Tüm etkinlik durumları ile gerçek ilişki ve katılım örnekleri oluşturur."""
    with veritabani_baglantisi(test_veritabani) as db:
        db.executemany(
            "INSERT INTO kulupler(id,ad,aciklama) VALUES (?,?,?)",
            [(1, "Bilim", "Bilim kulübü"), (2, "<script>Boş</script>", "Boş")],
        )
        durumlar = (
            "onaylandi",
            "onaylandi",
            "onaylandi",
            "taslak",
            "onay_bekliyor",
            "reddedildi",
            "duzeltme_bekliyor",
            "iptal_edildi",
        )
        for i, durum in enumerate(durumlar, 1):
            iptal = durum == "iptal_edildi"
            bitis = (
                "2026-12-23T10:00:01Z",
                "2026-12-23T10:00:00Z",
                "2026-12-23T09:59:59Z",
            )[min(i - 1, 2)]
            db.execute(
                """INSERT INTO etkinlikler(
                    id,baslik,aciklama,baslangic_zamani,bitis_zamani,konum,
                    kontenjan,kategori_id,kulup_id,olusturan_id,durum,
                    olusturma_tarihi,iptal_eden_id,iptal_tarihi,iptal_gerekcesi)
                   VALUES (?,?,'Açıklama','2026-12-23T09:00:00Z',?,'Salon',
                           10,1,?, ?,?,'2026-01-01T09:00:00Z',?,?,?)""",
                (
                    i,
                    f"Etkinlik {i}",
                    bitis,
                    1 if i <= 3 else None,
                    ornek_ogrenci,
                    durum,
                    ornek_yonetici if iptal else None,
                    "2026-12-23T08:00:00Z" if iptal else None,
                    "İptal" if iptal else None,
                ),
            )
        db.executemany(
            """INSERT INTO katilim_basvurulari(
                kullanici_id,etkinlik_id,durum,basvuru_tarihi,katilim_numarasi,
                qr_token,yoklama_tarihi,yoklama_yapan_id)
                VALUES (?,?,?,'2026-01-01T09:00:00Z',?,?,?,?)""",
            [
                (
                    ornek_ogrenci,
                    1,
                    "onaylandi",
                    "K1",
                    "Q1",
                    "2026-12-23T09:10:00Z",
                    ornek_yonetici,
                ),
                (ornek_ogrenci, 2, "onaylandi", "K2", "Q2", None, None),
                (ornek_sorumlu, 1, "onaylandi", "K3", "Q3", None, None),
                (ornek_ogrenci, 3, "beklemede", None, None, None, None),
                (ornek_sorumlu, 2, "reddedildi", None, None, None, None),
                (ornek_sorumlu, 3, "iptal_edildi", None, None, None, None),
            ],
        )
        db.executemany(
            """INSERT INTO etkinlik_onerileri(
                kullanici_id,baslik,aciklama,kategori_id,durum,olusturma_tarihi)
                VALUES (?,?,'Öneri',1,?,'2026-01-01T09:00:00Z')""",
            [
                (ornek_ogrenci, d, d)
                for d in ("beklemede", "kabul_edildi", "reddedildi")
            ],
        )


def test_dolu_panel_sayimlari(
    istemci: FlaskClient,
    test_veritabani: Path,
    ornek_yonetici: int,
    dolu_veri: None,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Tüm metrikleri, UTC sınırını, sıfır dağılımı ve gerçek yoklamayı doğrular."""
    monkeypatch.setattr(
        import_module("moduller.istatistik"),
        "utc_simdi",
        lambda: datetime(2026, 12, 23, 10, tzinfo=UTC),
    )
    _oturum(istemci, ornek_yonetici)
    with veritabani_baglantisi(test_veritabani) as db:
        once = list(db.iterdump())
    yanit = istemci.get("/yonetici")
    assert yanit.status_code == 200
    html = yanit.get_data(as_text=True)
    sayilar = _sayimlar(html)
    assert sayilar == {
        "kullanicilar-toplam": 3,
        "kullanicilar-ogrenci": 2,
        "kullanicilar-yonetici": 1,
        "kullanicilar-sorumlu": 1,
        "etkinlikler-toplam": 8,
        "etkinlikler-taslak": 1,
        "etkinlikler-onay_bekliyor": 1,
        "etkinlikler-onaylandi": 3,
        "etkinlikler-reddedildi": 1,
        "etkinlikler-duzeltme_bekliyor": 1,
        "etkinlikler-iptal_edildi": 1,
        "etkinlikler-aktif": 1,
        "etkinlikler-gecmis": 2,
        "basvurular-toplam": 6,
        "basvurular-beklemede": 1,
        "basvurular-onaylandi": 3,
        "basvurular-reddedildi": 1,
        "basvurular-iptal_edildi": 1,
        "katilim-onayli": 3,
        "katilim-yoklama": 1,
        "oneriler-toplam": 3,
        "oneriler-beklemede": 1,
        "oneriler-kabul_edildi": 1,
        "oneriler-reddedildi": 1,
        "kategoriler-toplam": 7,
        "kategoriler-1": 8,
        **{f"kategoriler-{i}": 0 for i in range(2, 8)},
        "kulupler-toplam": 2,
        "kulupler-1": 3,
        "kulupler-2": 0,
        "etkinlikler-kulupsuz": 5,
    }
    assert "&lt;script&gt;Boş&lt;/script&gt;" in html
    assert "<script>Boş</script>" not in html
    with veritabani_baglantisi(test_veritabani) as db:
        assert list(db.iterdump()) == once
        assert db.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
        assert db.execute("PRAGMA foreign_key_check").fetchall() == []


@pytest.mark.parametrize(
    "rol,kod", [(None, 302), ("ornek_ogrenci", 403), ("ornek_sorumlu", 403)]
)
def test_istatistik_yetki(
    istemci: FlaskClient, request: pytest.FixtureRequest, rol: str | None, kod: int
) -> None:
    """Anonim ve yönetici olmayan hesaplar istatistikleri göremez."""
    if rol:
        _oturum(istemci, request.getfixturevalue(rol))
    yanit = istemci.get("/yonetici")
    assert yanit.status_code == kod
    assert "istatistik-basligi" not in yanit.get_data(as_text=True)


def test_yetki_ve_kayit_sayima_yansir(
    istemci: FlaskClient,
    test_veritabani: Path,
    ornek_ogrenci: int,
    ornek_yonetici: int,
) -> None:
    """Gerçek yetki POST'u ve yeni öğrenci kaydı paneli günceller."""
    _oturum(istemci, ornek_yonetici)
    for islem, beklenen in (("sorumlu-yap", 1), ("sorumlu-yetkisini-kaldir", 0)):
        yanit = istemci.post(
            f"/yonetici/kullanicilar/{ornek_ogrenci}/{islem}",
            data={"_csrf_token": "istatistik-test"},
        )
        assert yanit.status_code == 302
        assert (
            _sayimlar(istemci.get("/yonetici").get_data(as_text=True))[
                "kullanicilar-sorumlu"
            ]
            == beklenen
        )
    with veritabani_baglantisi(test_veritabani) as db:
        db.execute(
            """INSERT INTO kullanicilar(ad_soyad,ogrenci_numarasi,eposta,
                parola_ozeti,rol,kayit_tarihi)
                VALUES ('Yeni','20260003','yeni@example.test','test','ogrenci',
                        '2026-01-01T09:00:00Z')"""
        )
    sayilar = _sayimlar(istemci.get("/yonetici").get_data(as_text=True))
    assert sayilar["kullanicilar-toplam"] == 3
    assert sayilar["kullanicilar-ogrenci"] == 2
