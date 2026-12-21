"""C05 yayın listesi, kategori filtresi, erişim ve güvenli HTML testleri."""

import re
from datetime import UTC, datetime
from importlib import import_module
from pathlib import Path

import pytest
from flask.testing import FlaskClient

from guvenlik import CSRF_OTURUM_ANAHTARI
from veritabani import veritabani_baglantisi


@pytest.fixture
def liste_istemcisi(istemci: FlaskClient, ornek_ogrenci: int) -> FlaskClient:
    """Mevcut öğrenci fixture'ıyla yalnızca kimlik içeren oturum açar."""
    with istemci.session_transaction() as oturum:
        oturum["kullanici_id"] = ornek_ogrenci
    return istemci


@pytest.fixture
def yayin_verisi(
    test_veritabani: Path, ornek_ogrenci: int, monkeypatch: pytest.MonkeyPatch
) -> dict[str, int]:
    """Üç yayın ile diğer beş durumdan kayıtları yalnız geçici DB'ye ekler."""
    for modul in ["moduller.etkinlik_goruntuleme", "moduller.etkinlik_durum"]:
        monkeypatch.setattr(
            import_module(modul),
            "utc_simdi",
            lambda: datetime(2026, 12, 21, tzinfo=UTC),
        )
    with veritabani_baglantisi(test_veritabani) as baglanti:
        kategoriler = {
            s["ad"]: s["id"] for s in baglanti.execute("SELECT id, ad FROM kategoriler")
        }
        veriler = [
            ("Bilim Buluşması", "Teknoloji", "onaylandi", "2027-01-10"),
            ("Spor Günü", "Spor", "onaylandi", "2027-01-11"),
            ("Geçmiş Yayın", "Teknoloji", "onaylandi", "2026-01-10"),
        ]
        veriler += [
            ("Gizli " + durum, "Teknoloji", durum, "2027-01-12")
            for durum in [
                "taslak",
                "onay_bekliyor",
                "reddedildi",
                "duzeltme_bekliyor",
                "iptal_edildi",
            ]
        ]
        kimlikler = {}
        for baslik, kategori, durum, gun in veriler:
            iptal = durum == "iptal_edildi"
            imlec = baglanti.execute(
                """INSERT INTO etkinlikler (
                    baslik, aciklama, konum, baslangic_zamani, bitis_zamani,
                    kategori_id, kontenjan, olusturan_id, durum, olusturma_tarihi,
                    iptal_eden_id, iptal_tarihi, iptal_gerekcesi
                ) VALUES (?, 'Açıklama', 'Merkez Salon', ?, ?, ?, 30, ?, ?,
                    '2026-01-01T09:00:00Z', ?, ?, ?)""",
                (
                    baslik,
                    gun + "T11:00:00Z",
                    gun + "T13:00:00Z",
                    kategoriler[kategori],
                    ornek_ogrenci,
                    durum,
                    ornek_ogrenci if iptal else None,
                    "2026-12-16T09:00:00Z" if iptal else None,
                    "Test iptali" if iptal else None,
                ),
            )
            assert imlec.lastrowid is not None
            kimlikler[baslik] = imlec.lastrowid
    return {
        "teknoloji": kategoriler["Teknoloji"],
        "spor": kategoriler["Spor"],
        "bos": kategoriler["Eğitim"],
        "bilim": kimlikler["Bilim Buluşması"],
    }


def _basliklar(html: str) -> list[str]:
    """Yalnızca yayın kartlarının başlıklarını okur."""
    return re.findall(r'<h2 class="yayin-basligi">(.*?)</h2>', html)


@pytest.mark.parametrize("ornek", ["ornek_ogrenci", "ornek_sorumlu", "ornek_yonetici"])
def test_oturumlu_roller_listeye_ve_gercek_baglantilara_erisebilir(
    istemci: FlaskClient, request: pytest.FixtureRequest, ornek: str
) -> None:
    """Üç mevcut rol 200 alır; kendi panel menüleri yanında liste linki çalışır."""
    with istemci.session_transaction() as oturum:
        oturum["kullanici_id"] = request.getfixturevalue(ornek)
    html = istemci.get("/").get_data(as_text=True)
    assert 'href="/etkinlikler">Etkinlikler</a>' in html
    assert istemci.get("/etkinlikler").status_code == 200
    if ornek != "ornek_yonetici":
        assert 'href="/etkinlikler">Etkinlikleri görüntüle</a>' in html


@pytest.mark.parametrize("kimlik", [None, 999999])
def test_anonim_ve_silinmis_kimlik_girise_yonlenir(
    istemci: FlaskClient, kimlik: int | None
) -> None:
    """Oturumsuz veya artık DB'de bulunmayan kimlik listeye erişemez."""
    with istemci.session_transaction() as oturum:
        oturum["kullanici_id"] = kimlik
    yanit = istemci.get("/etkinlikler?kategori=gecersiz")
    assert yanit.status_code == 302
    assert yanit.headers["Location"] == "/giris"


@pytest.mark.parametrize("parametre", ["", "?kategori=", "?kategori=%20%20"])
def test_tumu_yalniz_yayinlari_sirali_ve_turkiye_saatiyle_gosterir(
    liste_istemcisi: FlaskClient, yayin_verisi: dict[str, int], parametre: str
) -> None:
    """Boş seçim tüm aktif yayınları içerir; geçmiş yayın arşive ayrılır."""
    assert yayin_verisi["bilim"] > 0
    yanit = liste_istemcisi.get("/etkinlikler" + parametre)
    html = yanit.get_data(as_text=True)
    assert yanit.status_code == 200
    assert _basliklar(html) == ["Bilim Buluşması", "Spor Günü"]
    assert "Gizli " not in html
    assert "Merkez Salon" in html
    assert "10.01.2027 14:00" in html
    assert "10.01.2027 16:00" in html
    assert 'datetime="2027-01-10T14:00:00+03:00"' in html
    assert 'value="" selected' in html
    assert f'href="/etkinlikler/{yayin_verisi["bilim"]}"' in html
    assert "/basvur" not in html
    assert "Kalan kontenjan" in html
    assert "Geçmiş Yayın" not in html


def test_kategori_filtresi_diger_kategoriyi_ve_gizli_yayinlari_dislar(
    liste_istemcisi: FlaskClient, yayin_verisi: dict[str, int]
) -> None:
    """Doğru kategori seçilir; yalnız aktif onaylı teknoloji kaydı gösterilir."""
    kategori = yayin_verisi["teknoloji"]
    yanit = liste_istemcisi.get("/etkinlikler", query_string={"kategori": kategori})
    html = yanit.get_data(as_text=True)
    assert yanit.status_code == 200
    assert _basliklar(html) == ["Bilim Buluşması"]
    assert f'value="{kategori}" selected' in html
    assert "Spor Günü" not in html and "Gizli " not in html


@pytest.mark.parametrize(
    "kategori",
    ["abc", "0", "-1", "999999", str(2**63), "9" * 5000, "1 OR 1=1", "<script>", "01"],
)
def test_gecersiz_kategori_400_ve_guvenli_bos_sonuc_verir(
    liste_istemcisi: FlaskClient, yayin_verisi: dict[str, int], kategori: str
) -> None:
    """DB seçenekleriyle birebir eşleşmeyen değer sorguya veya HTML'e sızmaz."""
    assert yayin_verisi["teknoloji"] > 0
    yanit = liste_istemcisi.get("/etkinlikler", query_string={"kategori": kategori})
    html = yanit.get_data(as_text=True)
    assert yanit.status_code == 400
    assert "Geçerli bir kategori seçin." in html
    assert _basliklar(html) == []
    assert '<form class="kategori-filtresi" method="get" action="/etkinlikler">' in html
    assert "<script>" not in html


def test_etkinligi_olmayan_kategori_anlasilir_bos_sonuc_verir(
    liste_istemcisi: FlaskClient, yayin_verisi: dict[str, int]
) -> None:
    """Var olan ama etkinliksiz kategori 200 ve kategoriye özel boş mesajı verir."""
    yanit = liste_istemcisi.get(
        "/etkinlikler", query_string={"kategori": yayin_verisi["bos"]}
    )
    assert yanit.status_code == 200
    assert _basliklar(yanit.get_data(as_text=True)) == []
    assert "Bu kategoride yayınlanmış etkinlik bulunmuyor." in yanit.get_data(
        as_text=True
    )


@pytest.mark.parametrize("gizli_kayit", [False, True])
def test_yayin_yoksa_bos_liste_mesaji(
    liste_istemcisi: FlaskClient,
    test_veritabani: Path,
    yayin_verisi: dict[str, int],
    gizli_kayit: bool,
) -> None:
    """DB boşken veya yalnız gizli kayıtlar varken normal listede veri sızmaz."""
    assert yayin_verisi["bilim"] > 0
    with veritabani_baglantisi(test_veritabani) as baglanti:
        if gizli_kayit:
            baglanti.execute("DELETE FROM etkinlikler WHERE durum = ?", ("onaylandi",))
        else:
            baglanti.execute("DELETE FROM etkinlikler")
    yanit = liste_istemcisi.get("/etkinlikler")
    assert yanit.status_code == 200
    assert "Henüz yayınlanmış etkinlik bulunmuyor." in yanit.get_data(as_text=True)
    assert _basliklar(yanit.get_data(as_text=True)) == []


def test_yedi_kategori_ve_sonradan_eklenen_kategori_dbden_okunur(
    liste_istemcisi: FlaskClient, test_veritabani: Path
) -> None:
    """Seçenekler DB'den gelir; yeni kategori kod değişikliği olmadan filtrelenir."""
    with veritabani_baglantisi(test_veritabani) as baglanti:
        assert baglanti.execute("SELECT COUNT(*) FROM kategoriler").fetchone()[0] == 7
        kimlik = baglanti.execute(
            "INSERT INTO kategoriler (ad) VALUES (?)", ("Yeni Kategori",)
        ).lastrowid
        beklenen = [
            (str(s["id"]), s["ad"])
            for s in baglanti.execute("SELECT id, ad FROM kategoriler ORDER BY ad, id")
        ]
    html = liste_istemcisi.get("/etkinlikler").get_data(as_text=True)
    assert re.findall(r'<option value="(\d+)"[^>]*>(.*?)</option>', html) == beklenen
    assert (
        liste_istemcisi.get(
            "/etkinlikler", query_string={"kategori": kimlik}
        ).status_code
        == 200
    )


@pytest.mark.parametrize("alan", ["baslik", "aciklama", "konum", "kategori"])
def test_kart_ve_kategori_icerigi_html_kacisiyla_gosterilir(
    liste_istemcisi: FlaskClient,
    test_veritabani: Path,
    yayin_verisi: dict[str, int],
    alan: str,
) -> None:
    """Kullanıcı içeriği dört gösterim alanında script olarak çalıştırılamaz."""
    zararli = '<script>alert("x")</script>'
    with veritabani_baglantisi(test_veritabani) as baglanti:
        if alan == "kategori":
            baglanti.execute(
                "UPDATE kategoriler SET ad=? WHERE id=?",
                (zararli, yayin_verisi["teknoloji"]),
            )
        else:
            # Sütun adı yalnız bu testin sabit parametre listesinden gelir.
            baglanti.execute(
                f"UPDATE etkinlikler SET {alan}=? WHERE id=?",
                (zararli, yayin_verisi["bilim"]),
            )
    html = liste_istemcisi.get("/etkinlikler").get_data(as_text=True)
    assert "<script>" not in html
    assert "&lt;script&gt;alert(&#34;x&#34;)&lt;/script&gt;" in html


def test_get_istekleri_tum_db_icerigini_korur_ve_post_yoktur(
    liste_istemcisi: FlaskClient, test_veritabani: Path, yayin_verisi: dict[str, int]
) -> None:
    """Başarılı, boş ve hatalı filtre GET'leri tüm tabloları korur; POST 405'tir."""
    with veritabani_baglantisi(test_veritabani) as baglanti:
        once = list(baglanti.iterdump())
    for kategori in [
        "",
        str(yayin_verisi["teknoloji"]),
        str(yayin_verisi["bos"]),
        "sql",
    ]:
        yanit = liste_istemcisi.get("/etkinlikler", query_string={"kategori": kategori})
        assert yanit.status_code == (400 if kategori == "sql" else 200)
    with liste_istemcisi.session_transaction() as oturum:
        token = oturum[CSRF_OTURUM_ANAHTARI]
    assert (
        liste_istemcisi.post("/etkinlikler", data={"_csrf_token": token}).status_code
        == 405
    )
    with veritabani_baglantisi(test_veritabani) as baglanti:
        assert list(baglanti.iterdump()) == once


@pytest.mark.parametrize("ornek", ["ornek_ogrenci", "ornek_sorumlu", "ornek_yonetici"])
def test_detay_roller_ve_bilgiler(
    istemci: FlaskClient,
    request: pytest.FixtureRequest,
    ornek: str,
    yayin_verisi: dict[str, int],
) -> None:
    """Her oturumlu rol yayın detayındaki alanlara ve dönüş bağlantısına erişir."""
    with istemci.session_transaction() as oturum:
        oturum["kullanici_id"] = request.getfixturevalue(ornek)
    yanit = istemci.get(f"/etkinlikler/{yayin_verisi['bilim']}")
    assert yanit.status_code == 200
    html = yanit.get_data(as_text=True)
    for metin in [
        "Bilim Buluşması",
        "Teknoloji",
        "Açıklama",
        "Merkez Salon",
        "10.01.2027 14:00",
        "10.01.2027 16:00",
        "Toplam kontenjan",
        "<dd>30</dd>",
        "Bu etkinlik bir kulübe bağlı değil.",
        'href="/etkinlikler">Etkinlik listesine dön',
    ]:
        assert metin in html


def test_detay_kulup_ve_html_kacisi(
    liste_istemcisi: FlaskClient, test_veritabani: Path, yayin_verisi: dict[str, int]
) -> None:
    """İlişkili kulüp görünür; başlık ve açıklama kod olarak çalışmaz."""
    with veritabani_baglantisi(test_veritabani) as baglanti:
        kulup = baglanti.execute(
            "INSERT INTO kulupler (ad, aciklama) VALUES (?, ?)",
            ("Bilim & Sanat", "Test"),
        ).lastrowid
        baglanti.execute(
            "UPDATE etkinlikler SET kulup_id=?, baslik=?, aciklama=? WHERE id=?",
            (kulup, "<script>uyari</script>", "<b>Metin</b>", yayin_verisi["bilim"]),
        )
    html = liste_istemcisi.get(f"/etkinlikler/{yayin_verisi['bilim']}").get_data(
        as_text=True
    )
    assert "Bilim &amp; Sanat" in html
    assert "&lt;script&gt;uyari&lt;/script&gt;" in html
    assert "&lt;b&gt;Metin&lt;/b&gt;" in html
    assert "<script>" not in html and "<b>Metin</b>" not in html


def test_anonim_detay_girise_yonlenir(
    istemci: FlaskClient, yayin_verisi: dict[str, int]
) -> None:
    """Oturumsuz kullanıcı yayın detayını okuyamaz."""
    yanit = istemci.get(f"/etkinlikler/{yayin_verisi['bilim']}")
    assert yanit.status_code == 302
    assert yanit.headers["Location"] == "/giris"


@pytest.mark.parametrize(
    "kimlik", ["999999", "0", "-1", "abc", str(2**63), "1%20OR%201=1"]
)
def test_detay_gecersiz_kimlik(
    liste_istemcisi: FlaskClient, yayin_verisi: dict[str, int], kimlik: str
) -> None:
    """Bulunmayan, taşan ve SQL benzeri kimlikler 404 alır."""
    assert yayin_verisi["bilim"] > 0
    assert liste_istemcisi.get("/etkinlikler/" + kimlik).status_code == 404


@pytest.mark.parametrize("ornek", ["ornek_ogrenci", "ornek_sorumlu", "ornek_yonetici"])
def test_detay_gizli_durumlar_her_rol_icin_404(
    istemci: FlaskClient,
    request: pytest.FixtureRequest,
    ornek: str,
    test_veritabani: Path,
    yayin_verisi: dict[str, int],
) -> None:
    """Yönetim yetkileri herkese açık görüntüleme sorgusunu genişletmez."""
    with istemci.session_transaction() as oturum:
        oturum["kullanici_id"] = request.getfixturevalue(ornek)
    with veritabani_baglantisi(test_veritabani) as baglanti:
        gizli = baglanti.execute(
            "SELECT id FROM etkinlikler WHERE durum <> ?", ("onaylandi",)
        ).fetchall()
    assert len(gizli) == 5 and yayin_verisi["bilim"] > 0
    for satir in gizli:
        assert istemci.get(f"/etkinlikler/{satir['id']}").status_code == 404


def test_aktif_arsiv_bitis_siniri(
    liste_istemcisi: FlaskClient, test_veritabani: Path, yayin_verisi: dict[str, int]
) -> None:
    """Devam eden ve yaklaşan yayın aktiftir; tam bitiş arşivde yer alır."""
    with veritabani_baglantisi(test_veritabani) as baglanti:
        baglanti.execute(
            "UPDATE etkinlikler SET baslangic_zamani=?, bitis_zamani=? WHERE id=?",
            ("2026-12-20T23:00:00Z", "2026-12-21T00:00:01Z", yayin_verisi["bilim"]),
        )
        baglanti.execute(
            "UPDATE etkinlikler SET baslangic_zamani=?, bitis_zamani=? WHERE baslik=?",
            ("2026-12-20T23:00:00Z", "2026-12-21T00:00:00Z", "Geçmiş Yayın"),
        )
        baglanti.execute(
            "UPDATE etkinlikler SET baslangic_zamani=?, bitis_zamani=? WHERE durum<>?",
            ("2026-12-19T11:00:00Z", "2026-12-19T13:00:00Z", "onaylandi"),
        )
        gecmis = baglanti.execute(
            "SELECT id FROM etkinlikler WHERE baslik=?", ("Geçmiş Yayın",)
        ).fetchone()[0]
    aktif = liste_istemcisi.get("/etkinlikler").get_data(as_text=True)
    arsiv = liste_istemcisi.get("/etkinlikler/arsiv").get_data(as_text=True)
    assert _basliklar(aktif) == ["Bilim Buluşması", "Spor Günü"]
    assert _basliklar(arsiv) == ["Geçmiş Yayın"]
    assert "21.12.2026 03:00" in arsiv
    assert "Gizli " not in arsiv and "Gizli " not in aktif
    detay = liste_istemcisi.get(f"/etkinlikler/{gecmis}").get_data(as_text=True)
    assert "Geçmiş etkinlik" in detay
    assert 'href="/etkinlikler/arsiv">Arşive dön' in detay


@pytest.mark.parametrize(
    "filtre,kod,basliklar",
    [
        ("", 200, ["Geçmiş Yayın"]),
        ("1", 200, ["Geçmiş Yayın"]),
        ("2", 200, []),
        ("abc", 400, []),
        ("999999", 400, []),
        ("1 OR 1=1", 400, []),
    ],
)
def test_arsiv_kategori_filtresi(
    liste_istemcisi: FlaskClient,
    yayin_verisi: dict[str, int],
    filtre: str,
    kod: int,
    basliklar: list[str],
) -> None:
    """G2 arşiv sonucu C05 filtre sözleşmesiyle sunulur."""
    assert yayin_verisi["teknoloji"] == 1 and yayin_verisi["bos"] == 2
    yanit = liste_istemcisi.get("/etkinlikler/arsiv", query_string={"kategori": filtre})
    assert yanit.status_code == kod
    html = yanit.get_data(as_text=True)
    assert _basliklar(html) == basliklar
    if kod == 400:
        assert "Geçerli bir kategori seçin." in html
    if filtre == "2":
        assert "Bu kategoride arşivlenmiş etkinlik bulunmuyor." in html
    if filtre == "1":
        assert 'href="/etkinlikler?kategori=1"' in html
        assert 'value="1" selected' in html


@pytest.mark.parametrize(
    "onayli,metin,kalan",
    [
        (0, "Yer var", 2),
        (1, "Yer var", 1),
        (2, "Dolu", 0),
        (3, "Kontenjan aşıldı.", 0),
    ],
)
def test_katilim_bilgisi_ve_db_korunumu(
    liste_istemcisi: FlaskClient,
    test_veritabani: Path,
    yayin_verisi: dict[str, int],
    onayli: int,
    metin: str,
    kalan: int,
) -> None:
    """Sadece ilgili onaylı kayıtlar sayılır; aşım görünür ve GET veri değiştirmez."""
    kimlik = yayin_verisi["bilim"]
    with veritabani_baglantisi(test_veritabani) as baglanti:
        baglanti.execute("UPDATE etkinlikler SET kontenjan=? WHERE id=?", (2, kimlik))
        diger = baglanti.execute(
            "SELECT id FROM etkinlikler WHERE baslik=?", ("Spor Günü",)
        ).fetchone()[0]
        durumlar = ["onaylandi"] * onayli + ["beklemede", "reddedildi", "iptal_edildi"]
        for i, durum in enumerate(durumlar):
            kisi = baglanti.execute(
                """INSERT INTO kullanicilar (ad_soyad, ogrenci_numarasi, eposta,
                    parola_ozeti, rol, kayit_tarihi)
                    VALUES (?, ?, ?, 'test-ozet', 'ogrenci', '2026-01-01T09:00:00Z')""",
                (f"Test {i}", f"TEST{i}", f"test{i}@example.test"),
            ).lastrowid
            baglanti.execute(
                """INSERT INTO katilim_basvurulari (kullanici_id, etkinlik_id, durum,
                    basvuru_tarihi, katilim_numarasi, qr_token)
                    VALUES (?, ?, ?, '2026-01-01T09:00:00Z', ?, ?)""",
                (
                    kisi,
                    kimlik,
                    durum,
                    f"K{i}" if durum == "onaylandi" else None,
                    f"Q{i}" if durum == "onaylandi" else None,
                ),
            )
        baglanti.execute(
            """INSERT INTO katilim_basvurulari (kullanici_id, etkinlik_id, durum,
                basvuru_tarihi, katilim_numarasi, qr_token)
                SELECT id, ?, 'onaylandi', '2026-01-01T09:00:00Z', 'D1', 'DQR'
                FROM kullanicilar WHERE ogrenci_numarasi='TEST0'""",
            (diger,),
        )
        once = list(baglanti.iterdump())
    for yol in ["/etkinlikler?kategori=1", f"/etkinlikler/{kimlik}"]:
        yanit = liste_istemcisi.get(yol)
        assert yanit.status_code == 200
        html = yanit.get_data(as_text=True)
        assert f"<dt>Onaylı katılımcı</dt>\n<dd>{onayli}</dd>" in html
        assert f"<dt>Kalan kontenjan</dt>\n<dd>{kalan}</dd>" in html
        assert metin in html and "/basvur" not in html
    with veritabani_baglantisi(test_veritabani) as baglanti:
        assert list(baglanti.iterdump()) == once
        assert baglanti.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
        assert baglanti.execute("PRAGMA foreign_key_check").fetchall() == []
        baglanti.execute(
            "UPDATE etkinlikler SET baslangic_zamani=?, bitis_zamani=? WHERE id=?",
            ("2026-12-19T11:00:00Z", "2026-12-20T13:00:00Z", kimlik),
        )
        arsiv_once = list(baglanti.iterdump())
    for yol in ["/etkinlikler/arsiv?kategori=1", f"/etkinlikler/{kimlik}"]:
        yanit = liste_istemcisi.get(yol)
        assert yanit.status_code == 200
        html = yanit.get_data(as_text=True)
        assert f"<dt>Onaylı katılımcı</dt>\n<dd>{onayli}</dd>" in html
        assert f"<dt>Kalan kontenjan</dt>\n<dd>{kalan}</dd>" in html
        assert "<dt>Toplam kontenjan</dt>\n<dd>2</dd>" in html
        assert "Etkinlik sona erdi." in html
        assert "Yer var" not in html and "<dd>Dolu</dd>" not in html
        assert ("Kontenjan aşıldı." in html) is (onayli > 2)
    with veritabani_baglantisi(test_veritabani) as baglanti:
        assert list(baglanti.iterdump()) == arsiv_once
