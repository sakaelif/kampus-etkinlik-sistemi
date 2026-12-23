"""Kulüp görüntüleme ve veri korunumu testleri."""

from datetime import UTC, datetime
from importlib import import_module
from pathlib import Path

import pytest
from flask.testing import FlaskClient

from veritabani import veritabani_baglantisi


@pytest.fixture
def kulupler(test_veritabani: Path) -> None:
    """İki kulübü kararlı kimliklerle ekler."""
    with veritabani_baglantisi(test_veritabani) as db:
        db.executemany(
            "INSERT INTO kulupler (id, ad, aciklama) VALUES (?, ?, ?)",
            [(1, "Z Kulübü", "<script>alert(1)</script>"), (2, "A Kulübü", "Açıklama")],
        )


def _oturum(istemci: FlaskClient, kimlik: int | None) -> None:
    with istemci.session_transaction() as oturum:
        oturum["kullanici_id"] = kimlik
        oturum["_csrf_token"] = "kulup-test-token"


def _durum(yol: Path) -> list[str]:
    with veritabani_baglantisi(yol) as db:
        assert db.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
        assert db.execute("PRAGMA foreign_key_check").fetchall() == []
        return list(db.iterdump())


@pytest.mark.parametrize("rol", ["ornek_ogrenci", "ornek_sorumlu", "ornek_yonetici"])
def test_kulup_rolleri(
    istemci: FlaskClient, request: pytest.FixtureRequest, rol: str, kulupler: None
) -> None:
    """Üç rol liste ve detay bağlantılarına erişebilir."""
    _oturum(istemci, request.getfixturevalue(rol))
    html = istemci.get("/kulupler").get_data(as_text=True)
    assert html.index("A Kulübü") < html.index("Z Kulübü")
    assert 'href="/kulupler/1"' in html
    assert 'href="/kulupler">Kulüpler</a>' in html
    detay = istemci.get("/kulupler/1")
    assert detay.status_code == 200
    assert b"&lt;script&gt;" in detay.data
    assert b"<script>alert(1)</script>" not in detay.data
    assert "etkinlik bulunmuyor" in detay.get_data(as_text=True)


@pytest.mark.parametrize("yol", ["/kulupler", "/kulupler/1"])
def test_kulup_anonim(istemci: FlaskClient, yol: str) -> None:
    """Anonim erişim girişe yönlenir."""
    yanit = istemci.get(yol)
    assert yanit.status_code == 302
    assert yanit.location == "/giris"


@pytest.mark.parametrize("kimlik", ["0", "-1", "999", "9223372036854775808", "abc"])
def test_kulup_gecersiz_id(
    istemci: FlaskClient, ornek_ogrenci: int, kimlik: str
) -> None:
    """Eksik ve SQLite sınırını aşan kimlikler 404 verir."""
    _oturum(istemci, ornek_ogrenci)
    assert istemci.get(f"/kulupler/{kimlik}").status_code == 404


def test_bos_liste(istemci: FlaskClient, ornek_ogrenci: int) -> None:
    """Boş kulüp listesi anlaşılır mesaj verir."""
    _oturum(istemci, ornek_ogrenci)
    assert "Henüz kayıtlı kulüp bulunmuyor." in istemci.get("/kulupler").get_data(
        as_text=True
    )


@pytest.fixture
def kulup_etkinlikleri(
    test_veritabani: Path, ornek_ogrenci: int, kulupler: None
) -> None:
    """Yayın durumları, zaman sınırı ve başka kulüp için örnekler ekler."""
    veriler = [
        ("Aktif yayın", "onaylandi", "2026-12-21T10:00:01Z", 1),
        ("Sınırda yayın", "onaylandi", "2026-12-21T10:00:00Z", 1),
        ("Geçmiş yayın", "onaylandi", "2026-12-21T09:59:59Z", 1),
        ("Başka kulüp", "onaylandi", "2026-12-21T11:00:00Z", 2),
    ]
    veriler += [
        ("Gizli " + durum, durum, "2026-12-21T11:00:00Z", 1)
        for durum in (
            "taslak",
            "onay_bekliyor",
            "reddedildi",
            "duzeltme_bekliyor",
            "iptal_edildi",
        )
    ]
    with veritabani_baglantisi(test_veritabani) as db:
        for ad, durum, bitis, kulup_id in veriler:
            iptal = durum == "iptal_edildi"
            db.execute(
                """INSERT INTO etkinlikler (
                    baslik, aciklama, konum, baslangic_zamani, bitis_zamani,
                    kategori_id, kontenjan, olusturan_id, durum, olusturma_tarihi,
                    kulup_id, iptal_eden_id, iptal_tarihi, iptal_gerekcesi
                ) VALUES (?, 'Açıklama', 'Salon', '2026-12-21T09:00:00Z', ?,
                    (SELECT min(id) FROM kategoriler), 30, ?, ?,
                    '2026-01-01T09:00:00Z', ?, ?, ?, ?)""",
                (
                    ad,
                    bitis,
                    ornek_ogrenci,
                    durum,
                    kulup_id,
                    ornek_ogrenci if iptal else None,
                    "2026-12-20T09:00:00Z" if iptal else None,
                    "İptal" if iptal else None,
                ),
            )


def test_kulup_yayinlari(
    istemci: FlaskClient,
    ornek_ogrenci: int,
    test_veritabani: Path,
    kulup_etkinlikleri: None,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Sınırdaki yayın geçmiştedir, GET verileri değiştirmez."""
    monkeypatch.setattr(
        import_module("moduller.kulup"),
        "utc_simdi",
        lambda: datetime(2026, 12, 21, 10, tzinfo=UTC),
    )
    _oturum(istemci, ornek_ogrenci)
    once = _durum(test_veritabani)
    assert istemci.get("/kulupler").status_code == 200
    html = istemci.get("/kulupler/1").get_data(as_text=True)
    aktif, gecmis = html.split("Geçmiş etkinlikler")
    assert "Aktif yayın" in aktif
    assert "Sınırda yayın" in gecmis
    assert "Geçmiş yayın" in gecmis
    assert "Sınırda yayın" not in aktif
    assert "Gizli " not in html
    assert "Başka kulüp" not in html
    assert "21.12.2026 13:00" in html
    assert "Salon" in html
    assert 'href="/etkinlikler/1"' in html
    assert _durum(test_veritabani) == once
