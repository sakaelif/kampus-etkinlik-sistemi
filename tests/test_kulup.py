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
    etkinlik = istemci.get("/etkinlikler/1").get_data(as_text=True)
    assert 'href="/kulupler/1">Z Kulübü</a>' in etkinlik
    assert _durum(test_veritabani) == once


@pytest.fixture
def yonetici_istemcisi(istemci: FlaskClient, ornek_yonetici: int) -> FlaskClient:
    """Geçerli yönetici oturumu ve CSRF tokenı sağlar."""
    _oturum(istemci, ornek_yonetici)
    return istemci


def _gonder(istemci: FlaskClient, yol: str, **alanlar: str) -> int:
    return istemci.post(
        yol, data={"_csrf_token": "kulup-test-token", **alanlar}
    ).status_code


def test_kulup_ekle_duzenle(
    yonetici_istemcisi: FlaskClient, test_veritabani: Path, kulup_etkinlikleri: None
) -> None:
    """Ekleme, aynı adı koruma, düzenleme ve etkinlik ilişkilerini doğrular."""
    istemci = yonetici_istemcisi
    assert istemci.get("/yonetici/kulupler").status_code == 200
    assert 'href="/yonetici/kulupler"' in istemci.get("/yonetici").get_data(
        as_text=True
    )
    with veritabani_baglantisi(test_veritabani) as db:
        etkinlikler = db.execute("SELECT * FROM etkinlikler").fetchall()
    assert (
        _gonder(istemci, "/yonetici/kulupler/ekle", ad="  Yeni  ", aciklama="  Metin  ")
        == 302
    )
    assert "Kulüp eklendi." in istemci.get("/yonetici/kulupler").get_data(as_text=True)
    assert (
        _gonder(
            istemci, "/yonetici/kulupler/1/duzenle", ad="Z Kulübü", aciklama="Güncel"
        )
        == 302
    )
    assert (
        _gonder(
            istemci, "/yonetici/kulupler/1/duzenle", ad="Yeni ad", aciklama="<script>"
        )
        == 302
    )
    html = istemci.get("/yonetici/kulupler").get_data(as_text=True)
    assert "Kulüp güncellendi." in html
    assert "&lt;script&gt;" in html
    assert "<script>" not in html
    with veritabani_baglantisi(test_veritabani) as db:
        assert tuple(
            db.execute("SELECT ad, aciklama FROM kulupler WHERE id=3").fetchone()
        ) == ("Yeni", "Metin")
        assert tuple(
            db.execute("SELECT ad, aciklama FROM kulupler WHERE id=1").fetchone()
        ) == ("Yeni ad", "<script>")
        assert db.execute("SELECT * FROM etkinlikler").fetchall() == etkinlikler


@pytest.mark.parametrize("yol", ["ekle", "1/duzenle"])
@pytest.mark.parametrize(
    "alanlar",
    [
        {"ad": "Yeni"},
        {"aciklama": "Metin"},
        {"ad": "  ", "aciklama": "Metin"},
        {"ad": "Yeni", "aciklama": "  "},
        {"ad": "A Kulübü", "aciklama": "Metin"},
    ],
)
def test_kulup_gecersiz_form(
    yonetici_istemcisi: FlaskClient,
    test_veritabani: Path,
    kulupler: None,
    yol: str,
    alanlar: dict[str, str],
) -> None:
    """Geçersiz ve tekrar eden değerler hiçbir kaydı değiştirmez."""
    once = _durum(test_veritabani)
    assert _gonder(yonetici_istemcisi, f"/yonetici/kulupler/{yol}", **alanlar) == 400
    assert _durum(test_veritabani) == once


@pytest.mark.parametrize("kimlik", ["0", "-1", "999", "9223372036854775808", "abc"])
def test_duzenle_gecersiz_id(
    yonetici_istemcisi: FlaskClient, test_veritabani: Path, kulupler: None, kimlik: str
) -> None:
    """Geçersiz hedefler 404 döndürür."""
    once = _durum(test_veritabani)
    assert (
        _gonder(
            yonetici_istemcisi,
            f"/yonetici/kulupler/{kimlik}/duzenle",
            ad="Yeni",
            aciklama="Metin",
        )
        == 404
    )
    assert _durum(test_veritabani) == once


@pytest.mark.parametrize("rol", [None, "ornek_ogrenci", "ornek_sorumlu"])
def test_yonetim_yetkisi(
    istemci: FlaskClient,
    request: pytest.FixtureRequest,
    test_veritabani: Path,
    kulupler: None,
    rol: str | None,
) -> None:
    """Anonim ve yönetici olmayan oturumlar doğrudan POST ile de yazamaz."""
    _oturum(istemci, request.getfixturevalue(rol) if rol else None)
    once = _durum(test_veritabani)
    kod = 403 if rol else 302
    assert istemci.get("/yonetici/kulupler").status_code == kod
    for yol in ("ekle", "1/duzenle"):
        assert (
            _gonder(istemci, f"/yonetici/kulupler/{yol}", ad="Yeni", aciklama="Metin")
            == kod
        )
    assert _durum(test_veritabani) == once


@pytest.mark.parametrize("token", [None, "yanlis"])
@pytest.mark.parametrize("yol", ["ekle", "1/duzenle"])
def test_yonetim_csrf(
    yonetici_istemcisi: FlaskClient,
    test_veritabani: Path,
    kulupler: None,
    token: str | None,
    yol: str,
) -> None:
    """Eksik veya yanlış CSRF tokenı yazmadan önce reddedilir."""
    once = _durum(test_veritabani)
    veri = {"ad": "Yeni", "aciklama": "Metin"}
    if token is not None:
        veri["_csrf_token"] = token
    assert (
        yonetici_istemcisi.post(f"/yonetici/kulupler/{yol}", data=veri).status_code
        == 400
    )
    assert _durum(test_veritabani) == once


def test_kulup_sql_ve_benzersizlik(
    yonetici_istemcisi: FlaskClient, test_veritabani: Path, kulupler: None
) -> None:
    """SQL metni veri olarak saklanır ve SQLite BINARY eşitliği korunur."""
    ad = "'); DROP TABLE kulupler; --"
    for yeni_ad in (ad, "a kulübü", "A KULÜBÜ"):
        assert (
            _gonder(
                yonetici_istemcisi,
                "/yonetici/kulupler/ekle",
                ad=yeni_ad,
                aciklama="Metin",
            )
            == 302
        )
    with veritabani_baglantisi(test_veritabani) as db:
        assert db.execute("SELECT count(*) FROM kulupler").fetchone()[0] == 5
        assert db.execute("SELECT ad FROM kulupler WHERE id=3").fetchone()[0] == ad
    _durum(test_veritabani)


def test_iliski_yokken_sil(
    yonetici_istemcisi: FlaskClient, test_veritabani: Path, kulupler: None
) -> None:
    """Onaylanan ilişkisiz kulüp silinir; diğer kulüp korunur."""
    istemci = yonetici_istemcisi
    assert istemci.get("/yonetici/kulupler/1/sil").status_code == 405
    once = _durum(test_veritabani)
    assert _gonder(istemci, "/yonetici/kulupler/1/sil") == 400
    assert _durum(test_veritabani) == once
    assert _gonder(istemci, "/yonetici/kulupler/1/sil", onay="evet") == 302
    assert "Kulüp silindi." in istemci.get("/yonetici/kulupler").get_data(as_text=True)
    with veritabani_baglantisi(test_veritabani) as db:
        assert [r["id"] for r in db.execute("SELECT id FROM kulupler")] == [2]
    _durum(test_veritabani)


@pytest.mark.parametrize("etkinlik_id", [1, 2, 3, 5, 6, 7, 8, 9])
def test_etkinlik_referansi_silmeyi_engeller(
    yonetici_istemcisi: FlaskClient,
    test_veritabani: Path,
    kulup_etkinlikleri: None,
    etkinlik_id: int,
) -> None:
    """Her yayın durumunda tek bir etkinlik referansı silmeyi engeller."""
    with veritabani_baglantisi(test_veritabani) as db:
        db.execute("UPDATE etkinlikler SET kulup_id=2 WHERE id<>?", (etkinlik_id,))
    once = _durum(test_veritabani)
    assert _gonder(yonetici_istemcisi, "/yonetici/kulupler/1/sil", onay="evet") == 409
    assert _durum(test_veritabani) == once


def test_degisim_talebi_referansi(
    yonetici_istemcisi: FlaskClient,
    test_veritabani: Path,
    kulup_etkinlikleri: None,
    ornek_ogrenci: int,
) -> None:
    """Etkinlik doğrudan bağlı olmasa da değişiklik talebi kulübü korur."""
    with veritabani_baglantisi(test_veritabani) as db:
        db.execute("UPDATE etkinlikler SET kulup_id=2")
        db.execute(
            """INSERT INTO etkinlik_degisim_talepleri (
               etkinlik_id, talep_eden_id, yeni_baslik, yeni_aciklama,
               yeni_baslangic_zamani, yeni_bitis_zamani, yeni_konum,
               yeni_kontenjan, yeni_kategori_id, yeni_kulup_id,
               degisiklik_gerekcesi, durum, olusturma_tarihi
               ) SELECT id, ?, baslik, aciklama, baslangic_zamani, bitis_zamani,
               konum, kontenjan, kategori_id, 1, 'Gerekçe', 'onay_bekliyor',
               olusturma_tarihi FROM etkinlikler WHERE id=1""",
            (ornek_ogrenci,),
        )
    once = _durum(test_veritabani)
    assert _gonder(yonetici_istemcisi, "/yonetici/kulupler/1/sil", onay="evet") == 409
    assert _durum(test_veritabani) == once


@pytest.mark.parametrize("rol", [None, "ornek_ogrenci", "ornek_sorumlu"])
def test_sil_yetki(
    istemci: FlaskClient,
    request: pytest.FixtureRequest,
    test_veritabani: Path,
    kulupler: None,
    rol: str | None,
) -> None:
    """Geçerli CSRF olsa da yetkisiz silme gerçekleşmez."""
    _oturum(istemci, request.getfixturevalue(rol) if rol else None)
    once = _durum(test_veritabani)
    assert _gonder(istemci, "/yonetici/kulupler/1/sil", onay="evet") == (
        403 if rol else 302
    )
    assert _durum(test_veritabani) == once


@pytest.mark.parametrize("token", [None, "yanlis"])
def test_sil_csrf(
    yonetici_istemcisi: FlaskClient,
    test_veritabani: Path,
    kulupler: None,
    token: str | None,
) -> None:
    """Silme de ortak CSRF korumasına tabidir."""
    once = _durum(test_veritabani)
    veri = {"onay": "evet"}
    if token is not None:
        veri["_csrf_token"] = token
    assert (
        yonetici_istemcisi.post("/yonetici/kulupler/1/sil", data=veri).status_code
        == 400
    )
    assert _durum(test_veritabani) == once


@pytest.mark.parametrize("kimlik", ["0", "-1", "999", "9223372036854775808", "abc"])
def test_sil_gecersiz_id(
    yonetici_istemcisi: FlaskClient, test_veritabani: Path, kulupler: None, kimlik: str
) -> None:
    """Geçersiz hedefler 404 döndürür ve veriler korunur."""
    once = _durum(test_veritabani)
    assert (
        _gonder(yonetici_istemcisi, f"/yonetici/kulupler/{kimlik}/sil", onay="evet")
        == 404
    )
    assert _durum(test_veritabani) == once


def test_fk_son_guvence(
    yonetici_istemcisi: FlaskClient,
    test_veritabani: Path,
    kulup_etkinlikleri: None,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Ön kontrol geçse bile FK hatası rollback ve kontrollü 409 üretir."""
    monkeypatch.setattr(
        import_module("moduller.kulup"), "_iliski_var_mi", lambda *_: False
    )
    once = _durum(test_veritabani)
    assert _gonder(yonetici_istemcisi, "/yonetici/kulupler/1/sil", onay="evet") == 409
    assert _durum(test_veritabani) == once


def test_guncel_rol_yazma_yetkisini_belirler(
    yonetici_istemcisi: FlaskClient,
    test_veritabani: Path,
    ornek_yonetici: int,
    kulupler: None,
) -> None:
    """Oturum açıkken rol değişirse tüm kulüp yazmaları engellenir."""
    with veritabani_baglantisi(test_veritabani) as db:
        db.execute(
            "UPDATE kullanicilar SET rol='ogrenci', ogrenci_numarasi='99999' "
            "WHERE id=?",
            (ornek_yonetici,),
        )
    once = _durum(test_veritabani)
    for yol in ("ekle", "1/duzenle", "1/sil"):
        assert (
            _gonder(
                yonetici_istemcisi,
                f"/yonetici/kulupler/{yol}",
                ad="Yeni",
                aciklama="Metin",
                onay="evet",
            )
            == 403
        )
    assert _durum(test_veritabani) == once
