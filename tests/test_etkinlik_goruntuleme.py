"""C05 yayın listesi, kategori filtresi, erişim ve güvenli HTML testleri."""

import re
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
def yayin_verisi(test_veritabani: Path, ornek_ogrenci: int) -> dict[str, int]:
    """Üç yayın ile diğer beş durumdan kayıtları yalnız geçici DB'ye ekler."""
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
    """Boş seçim tüm yayınları içerir; geçmiş/aktif ayrımı ve katılım sayımı yapmaz."""
    assert yayin_verisi["bilim"] > 0
    yanit = liste_istemcisi.get("/etkinlikler" + parametre)
    html = yanit.get_data(as_text=True)
    assert yanit.status_code == 200
    assert _basliklar(html) == ["Geçmiş Yayın", "Bilim Buluşması", "Spor Günü"]
    assert "Gizli " not in html
    assert "Merkez Salon" in html
    assert "10.01.2027 14:00" in html
    assert "10.01.2027 16:00" in html
    assert 'datetime="2027-01-10T14:00:00+03:00"' in html
    assert 'value="" selected' in html
    assert f'href="/etkinlikler/{yayin_verisi["bilim"]}"' in html
    assert "/basvur" not in html
    assert "Kalan kontenjan" not in html


def test_kategori_filtresi_diger_kategoriyi_ve_gizli_yayinlari_dislar(
    liste_istemcisi: FlaskClient, yayin_verisi: dict[str, int]
) -> None:
    """Doğru kategori seçilir; iki onaylı teknoloji kaydı dışında veri gösterilmez."""
    kategori = yayin_verisi["teknoloji"]
    yanit = liste_istemcisi.get("/etkinlikler", query_string={"kategori": kategori})
    html = yanit.get_data(as_text=True)
    assert yanit.status_code == 200
    assert _basliklar(html) == ["Geçmiş Yayın", "Bilim Buluşması"]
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
