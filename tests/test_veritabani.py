"""SQLite şeması ve veri bütünlüğü testleri."""

import sqlite3
from pathlib import Path

import pytest

from veritabani import (
    baglan,
    veritabani_baglantisi,
    veritabani_baslat,
    yonetici_olustur,
)

TABLOLAR = {
    "kullanicilar",
    "kategoriler",
    "kulupler",
    "etkinlikler",
    "etkinlik_sorumlulari",
    "katilim_basvurulari",
    "etkinlik_geri_bildirimleri",
    "etkinlik_onerileri",
    "etkinlik_degisim_talepleri",
}

KATEGORILER = {
    "Teknoloji",
    "Eğitim",
    "Spor",
    "Kültür ve Sanat",
    "Kariyer",
    "Sosyal Sorumluluk",
    "Diğer",
}


def _etkinlik_ekle(
    baglanti: sqlite3.Connection,
    olusturan_id: int,
    kontenjan: int | float = 20,
    durum: str = "taslak",
    baslangic: str = "2027-01-10T10:00:00Z",
    bitis: str = "2027-01-10T12:00:00Z",
) -> int:
    """Test için temel bir etkinlik ekler."""
    kategori_id = baglanti.execute(
        "SELECT id FROM kategoriler WHERE ad = ?", ("Teknoloji",)
    ).fetchone()[0]
    imlec = baglanti.execute(
        """
        INSERT INTO etkinlikler (
            baslik, aciklama, baslangic_zamani, bitis_zamani, konum,
            kontenjan, kategori_id, olusturan_id, durum, olusturma_tarihi
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            "Test Etkinliği",
            "Açıklama",
            baslangic,
            bitis,
            "Kampüs",
            kontenjan,
            kategori_id,
            olusturan_id,
            durum,
            "2027-01-01T09:00:00Z",
        ),
    )
    assert imlec.lastrowid is not None
    return imlec.lastrowid


def _ikinci_ogrenci_ekle(baglanti: sqlite3.Connection) -> int:
    """Benzersizlik testleri için ikinci öğrenci ekler."""
    imlec = baglanti.execute(
        """
        INSERT INTO kullanicilar (
            ad_soyad, ogrenci_numarasi, eposta, parola_ozeti,
            rol, sorumlu_yetkisi, kayit_tarihi
        ) VALUES (?, ?, ?, ?, 'ogrenci', 0, ?)
        """,
        (
            "İkinci Öğrenci",
            "20269999",
            "ikinci@example.test",
            "parola-ozeti",
            "2027-01-01T09:00:00Z",
        ),
    )
    assert imlec.lastrowid is not None
    return imlec.lastrowid


def test_baglanti_row_factory_ve_yabanci_anahtarlari_ayarlar(
    tmp_path: Path,
) -> None:
    """Bağlantının sqlite3.Row ve foreign_keys ayarlarını doğrular."""
    # Arrange ve Act
    baglanti = baglan(tmp_path / "alt" / "test.db")
    try:
        durum = baglanti.execute("PRAGMA foreign_keys").fetchone()
        satir = baglanti.execute("SELECT 1 AS deger").fetchone()
    finally:
        baglanti.close()

    # Assert
    assert durum[0] == 1
    assert isinstance(satir, sqlite3.Row)
    assert satir["deger"] == 1


def test_dokuz_tablo_ve_baslangic_kategorileri_olusturulur(
    test_veritabani: Path,
) -> None:
    """Şemanın dokuz tabloyu ve yedi başlangıç kategorisini kurduğunu doğrular."""
    with veritabani_baglantisi(test_veritabani) as baglanti:
        tablolar = {
            satir[0]
            for satir in baglanti.execute(
                "SELECT name FROM sqlite_master WHERE type = 'table'"
            ).fetchall()
        }
        kategoriler = {
            satir[0] for satir in baglanti.execute("SELECT ad FROM kategoriler")
        }

    assert tablolar >= TABLOLAR
    assert kategoriler == KATEGORILER


def test_baslatma_tekrar_calistirilabilir_ve_veriyi_korur(
    test_veritabani: Path,
) -> None:
    """İkinci başlatmanın veriyi koruyup kategorileri çoğaltmadığını doğrular."""
    with veritabani_baglantisi(test_veritabani) as baglanti:
        baglanti.execute(
            "INSERT INTO kulupler (ad, aciklama) VALUES (?, ?)",
            ("Test Kulübü", "Korunacak kayıt"),
        )

    veritabani_baslat(test_veritabani)

    with veritabani_baglantisi(test_veritabani) as baglanti:
        kulup_sayisi = baglanti.execute("SELECT COUNT(*) FROM kulupler").fetchone()[0]
        kategori_sayisi = baglanti.execute(
            "SELECT COUNT(*) FROM kategoriler"
        ).fetchone()[0]

    assert kulup_sayisi == 1
    assert kategori_sayisi == len(KATEGORILER)


def test_transaction_hatada_geri_alinir(test_veritabani: Path) -> None:
    """Bağlantı yöneticisinin hata durumunda değişikliği rollback yaptığını doğrular."""
    with (
        pytest.raises(RuntimeError),
        veritabani_baglantisi(test_veritabani) as baglanti,
    ):
        baglanti.execute(
            "INSERT INTO kulupler (ad, aciklama) VALUES (?, ?)",
            ("Geri Alınacak", "Test"),
        )
        raise RuntimeError("İşlem başarısız")

    with veritabani_baglantisi(test_veritabani) as baglanti:
        kayit_sayisi = baglanti.execute("SELECT COUNT(*) FROM kulupler").fetchone()[0]

    assert kayit_sayisi == 0


def test_baglanti_hata_sonrasinda_kapatilir(test_veritabani: Path) -> None:
    """Transaction hatasından sonra bağlantının kullanılamadığını doğrular."""
    baglanti: sqlite3.Connection | None = None
    with (
        pytest.raises(RuntimeError),
        veritabani_baglantisi(test_veritabani) as acik_baglanti,
    ):
        baglanti = acik_baglanti
        raise RuntimeError("Test hatası")

    assert baglanti is not None
    with pytest.raises(sqlite3.ProgrammingError):
        baglanti.execute("SELECT 1")


def test_hatali_sema_atomik_olarak_geri_alinir(tmp_path: Path) -> None:
    """Hatalı şemanın kısmi tablo veya veri bırakmadığını doğrular."""
    veritabani = tmp_path / "atomik.db"
    hatali_sema = tmp_path / "hatali.sql"
    hatali_sema.write_text(
        """
        CREATE TABLE gecici (id INTEGER PRIMARY KEY, ad TEXT NOT NULL);
        INSERT INTO gecici (ad) VALUES ('kalici-olmamali');
        BU GECERSIZ BIR SQL KOMUTUDUR;
        """,
        encoding="utf-8",
    )

    with pytest.raises(sqlite3.OperationalError):
        veritabani_baslat(veritabani, hatali_sema)

    with veritabani_baglantisi(veritabani) as baglanti:
        tablo = baglanti.execute(
            "SELECT name FROM sqlite_master WHERE type = 'table' AND name = 'gecici'"
        ).fetchone()
    assert tablo is None


def test_tamamlanmamis_sema_reddedilir(tmp_path: Path) -> None:
    """Noktalı virgülle tamamlanmamış SQL şemasını reddeder."""
    sema = tmp_path / "tamamlanmamis.sql"
    sema.write_text("CREATE TABLE eksik (id INTEGER PRIMARY KEY)", encoding="utf-8")

    with pytest.raises(sqlite3.OperationalError, match="tamamlanmamış"):
        veritabani_baslat(tmp_path / "eksik.db", sema)


def test_kisa_yonetici_parolasi_reddedilir(test_veritabani: Path) -> None:
    """Yönetici altyapısının sekiz karakterden kısa parolayı reddettiğini doğrular."""
    with pytest.raises(ValueError):
        yonetici_olustur(
            test_veritabani,
            "Kısa Parolalı Yönetici",
            "kisa@example.test",
            "kisa",
        )


def test_gecersiz_yabanci_anahtar_reddedilir(
    test_veritabani: Path,
    ornek_yonetici: int,
) -> None:
    """Var olmayan kategoriyle etkinlik eklenemediğini doğrular."""
    with (
        veritabani_baglantisi(test_veritabani) as baglanti,
        pytest.raises(sqlite3.IntegrityError) as hata,
    ):
        baglanti.execute(
            """
                INSERT INTO etkinlikler (
                    baslik, aciklama, baslangic_zamani, bitis_zamani, konum,
                    kontenjan, kategori_id, olusturan_id, durum, olusturma_tarihi
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
            (
                "Yabancı Anahtar Testi",
                "Geçerli etkinlik açıklaması",
                "2027-01-01T10:00:00Z",
                "2027-01-01T11:00:00Z",
                "Kampüs",
                1,
                999,
                ornek_yonetici,
                "taslak",
                "2027-01-01T09:00:00Z",
            ),
        )

    assert hata.value.sqlite_errorname == "SQLITE_CONSTRAINT_FOREIGNKEY"


def test_zorunlu_kullanici_alani_null_olamaz(test_veritabani: Path) -> None:
    """NOT NULL kısıtlamasının eksik e-postayı reddettiğini doğrular."""
    with (
        veritabani_baglantisi(test_veritabani) as baglanti,
        pytest.raises(sqlite3.IntegrityError),
    ):
        baglanti.execute(
            """
            INSERT INTO kullanicilar (
                ad_soyad, ogrenci_numarasi, eposta, parola_ozeti,
                rol, sorumlu_yetkisi, kayit_tarihi
            ) VALUES ('Eksik Kullanıcı', '20260009', NULL, 'ozet',
                'ogrenci', 0, '2027-01-01T09:00:00Z')
            """
        )


@pytest.mark.parametrize(
    "rol, ogrenci_numarasi, sorumlu_yetkisi",
    [
        ("ziyaretci", None, 0),
        ("ogrenci", None, 0),
        ("ogrenci", "", 0),
        ("yonetici", None, 1),
        ("ogrenci", "20260003", 2),
    ],
    ids=["gecersiz-rol", "numara-yok", "numara-bos", "yonetici-sorumlu", "yetki-iki"],
)
def test_gecersiz_kullanici_kurallari_reddedilir(
    test_veritabani: Path,
    rol: str,
    ogrenci_numarasi: str | None,
    sorumlu_yetkisi: int,
) -> None:
    """Rol, öğrenci numarası ve sorumlu yetkisi CHECK kurallarını doğrular."""
    with (
        veritabani_baglantisi(test_veritabani) as baglanti,
        pytest.raises(sqlite3.IntegrityError),
    ):
        baglanti.execute(
            """
                INSERT INTO kullanicilar (
                    ad_soyad, ogrenci_numarasi, eposta, parola_ozeti,
                    rol, sorumlu_yetkisi, kayit_tarihi
                ) VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
            (
                "Geçersiz Kullanıcı",
                ogrenci_numarasi,
                "gecersiz@example.test",
                "ozet",
                rol,
                sorumlu_yetkisi,
                "2027-01-01T09:00:00Z",
            ),
        )


def test_ogrenci_numarasi_benzersiz_yonetici_numarasi_istege_baglidir(
    test_veritabani: Path,
    ornek_ogrenci: int,
) -> None:
    """Öğrenci numarası benzersizliğini ve yöneticide NULL kabulünü doğrular."""
    with veritabani_baglantisi(test_veritabani) as baglanti:
        baglanti.execute(
            """
            INSERT INTO kullanicilar (
                ad_soyad, ogrenci_numarasi, eposta, parola_ozeti,
                rol, sorumlu_yetkisi, kayit_tarihi
            ) VALUES ('Yönetici', NULL, 'yeni-yonetici@example.test',
                'ozet', 'yonetici', 0, '2027-01-01T09:00:00Z')
            """
        )
        numara = baglanti.execute(
            "SELECT ogrenci_numarasi FROM kullanicilar WHERE eposta = ?",
            ("ogrenci@example.test",),
        ).fetchone()[0]
        with pytest.raises(sqlite3.IntegrityError):
            baglanti.execute(
                """
                INSERT INTO kullanicilar (
                    ad_soyad, ogrenci_numarasi, eposta, parola_ozeti,
                    rol, sorumlu_yetkisi, kayit_tarihi
                ) VALUES ('Tekrar', ?, 'tekrar@example.test', 'ozet',
                    'ogrenci', 0, '2027-01-01T09:00:00Z')
                """,
                (numara,),
            )

    assert ornek_ogrenci > 0


@pytest.mark.parametrize(
    "tablo, alan",
    [
        ("kulupler", "aciklama"),
        ("etkinlikler", "aciklama"),
        ("etkinlik_onerileri", "aciklama"),
        ("etkinlik_degisim_talepleri", "yeni_aciklama"),
    ],
)
def test_zorunlu_aciklamalar_whitespace_olamaz(
    test_veritabani: Path,
    ornek_sorumlu: int,
    tablo: str,
    alan: str,
) -> None:
    """Zorunlu açıklamalarda boşluk, tab ve newline değerlerini reddeder."""
    with veritabani_baglantisi(test_veritabani) as baglanti:
        baglanti.execute(
            "INSERT INTO kulupler (ad, aciklama) VALUES ('Kulüp', 'Geçerli')"
        )
        etkinlik_id = _etkinlik_ekle(baglanti, ornek_sorumlu)
        kategori_id = baglanti.execute("SELECT id FROM kategoriler LIMIT 1").fetchone()[
            0
        ]
        baglanti.execute(
            """
            INSERT INTO etkinlik_onerileri (
                kullanici_id, baslik, aciklama, kategori_id, durum,
                olusturma_tarihi
            ) VALUES (?, 'Öneri', 'Geçerli', ?, 'beklemede', ?)
            """,
            (ornek_sorumlu, kategori_id, "2026-12-04T10:00:00Z"),
        )
        baglanti.execute(
            """
            INSERT INTO etkinlik_degisim_talepleri (
                etkinlik_id, talep_eden_id, yeni_baslik, yeni_aciklama,
                yeni_baslangic_zamani, yeni_bitis_zamani, yeni_konum,
                yeni_kontenjan, yeni_kategori_id, degisiklik_gerekcesi,
                durum, olusturma_tarihi
            ) VALUES (?, ?, 'Yeni', 'Geçerli', ?, ?, 'Konum', 5, ?,
                'Gerekçe', 'onay_bekliyor', ?)
            """,
            (
                etkinlik_id,
                ornek_sorumlu,
                "2027-02-01T10:00:00Z",
                "2027-02-01T11:00:00Z",
                kategori_id,
                "2026-12-04T10:00:00Z",
            ),
        )
        with pytest.raises(sqlite3.IntegrityError):
            baglanti.execute(f"UPDATE {tablo} SET {alan} = ?", (" \t\n",))


@pytest.mark.parametrize(
    "baslangic, bitis",
    [
        ("a", "b"),
        ("2026-12-04 10:00:00Z", "2026-12-04 11:00:00Z"),
        ("2026-12-04T25:00:00Z", "2026-12-04T26:00:00Z"),
    ],
    ids=["metinsel", "yanlis-ayirici", "gecersiz-saat"],
)
def test_gecersiz_veritabani_zaman_bicimi_reddedilir(
    test_veritabani: Path,
    ornek_sorumlu: int,
    baslangic: str,
    bitis: str,
) -> None:
    """Metinsel sıralama doğru olsa bile geçersiz UTC biçimini reddeder."""
    with (
        veritabani_baglantisi(test_veritabani) as baglanti,
        pytest.raises(sqlite3.IntegrityError),
    ):
        _etkinlik_ekle(
            baglanti,
            ornek_sorumlu,
            baslangic=baslangic,
            bitis=bitis,
        )


@pytest.mark.parametrize(
    "kontenjan",
    [-1, 0, 1.5],
    ids=["negatif", "sifir", "ondalikli"],
)
def test_gecersiz_kontenjan_reddedilir(
    test_veritabani: Path,
    ornek_sorumlu: int,
    kontenjan: int | float,
) -> None:
    """Negatif, sıfır ve ondalıklı kontenjanların reddedildiğini doğrular."""
    with (
        veritabani_baglantisi(test_veritabani) as baglanti,
        pytest.raises(sqlite3.IntegrityError),
    ):
        _etkinlik_ekle(baglanti, ornek_sorumlu, kontenjan=kontenjan)


def test_pozitif_tam_sayi_kontenjan_kabul_edilir(
    test_veritabani: Path,
    ornek_sorumlu: int,
) -> None:
    """Pozitif tam sayı kontenjanın kabul edildiğini doğrular."""
    with veritabani_baglantisi(test_veritabani) as baglanti:
        etkinlik_id = _etkinlik_ekle(baglanti, ornek_sorumlu, kontenjan=1)
    assert etkinlik_id > 0


@pytest.mark.parametrize(
    "durum",
    ["yayinda", "gecersiz"],
)
def test_gecersiz_etkinlik_durumu_reddedilir(
    test_veritabani: Path,
    ornek_sorumlu: int,
    durum: str,
) -> None:
    """Tanımsız etkinlik durumlarının reddedildiğini doğrular."""
    with (
        veritabani_baglantisi(test_veritabani) as baglanti,
        pytest.raises(sqlite3.IntegrityError),
    ):
        _etkinlik_ekle(baglanti, ornek_sorumlu, durum=durum)


@pytest.mark.parametrize(
    "bitis",
    ["2027-01-10T10:00:00Z", "2027-01-10T09:59:59Z"],
    ids=["esit", "once"],
)
def test_gecersiz_etkinlik_zaman_araligi_reddedilir(
    test_veritabani: Path,
    ornek_sorumlu: int,
    bitis: str,
) -> None:
    """Bitişin başlangıca eşit veya önce olmasını reddeder."""
    with (
        veritabani_baglantisi(test_veritabani) as baglanti,
        pytest.raises(sqlite3.IntegrityError),
    ):
        _etkinlik_ekle(baglanti, ornek_sorumlu, bitis=bitis)


def test_basvuru_durumu_ve_tekilligi_korunur(
    test_veritabani: Path,
    ornek_ogrenci: int,
    ornek_sorumlu: int,
) -> None:
    """Geçersiz başvuru durumunu ve ikinci öğrenci-etkinlik satırını reddeder."""
    with veritabani_baglantisi(test_veritabani) as baglanti:
        etkinlik_id = _etkinlik_ekle(baglanti, ornek_sorumlu)
        with pytest.raises(sqlite3.IntegrityError):
            baglanti.execute(
                """
                INSERT INTO katilim_basvurulari (
                    kullanici_id, etkinlik_id, durum, basvuru_tarihi
                ) VALUES (?, ?, 'gecersiz', ?)
                """,
                (ornek_ogrenci, etkinlik_id, "2027-01-02T09:00:00Z"),
            )
        baglanti.execute(
            """
            INSERT INTO katilim_basvurulari (
                kullanici_id, etkinlik_id, durum, basvuru_tarihi
            ) VALUES (?, ?, 'beklemede', ?)
            """,
            (ornek_ogrenci, etkinlik_id, "2027-01-02T09:00:00Z"),
        )
        with pytest.raises(sqlite3.IntegrityError):
            baglanti.execute(
                """
                INSERT INTO katilim_basvurulari (
                    kullanici_id, etkinlik_id, durum, basvuru_tarihi
                ) VALUES (?, ?, 'beklemede', ?)
                """,
                (ornek_ogrenci, etkinlik_id, "2027-01-03T09:00:00Z"),
            )


@pytest.mark.parametrize("ilk_durum", ["reddedildi", "iptal_edildi"])
def test_basvuru_satiri_yeniden_beklemeye_alinabilir(
    test_veritabani: Path,
    ornek_ogrenci: int,
    ornek_sorumlu: int,
    ilk_durum: str,
) -> None:
    """Reddedilen veya iptal edilen satırın yeniden kullanılabildiğini doğrular."""
    with veritabani_baglantisi(test_veritabani) as baglanti:
        etkinlik_id = _etkinlik_ekle(baglanti, ornek_sorumlu)
        baglanti.execute(
            """
            INSERT INTO katilim_basvurulari (
                kullanici_id, etkinlik_id, durum, basvuru_tarihi
            ) VALUES (?, ?, ?, ?)
            """,
            (ornek_ogrenci, etkinlik_id, ilk_durum, "2027-01-02T09:00:00Z"),
        )
        baglanti.execute(
            """
            UPDATE katilim_basvurulari
            SET durum = 'beklemede', basvuru_tarihi = ?
            WHERE kullanici_id = ? AND etkinlik_id = ?
            """,
            ("2027-01-03T09:00:00Z", ornek_ogrenci, etkinlik_id),
        )
        durum = baglanti.execute("SELECT durum FROM katilim_basvurulari").fetchone()[0]
    assert durum == "beklemede"


def test_ayni_sorumlu_ikinci_kez_atanamaz(
    test_veritabani: Path,
    ornek_sorumlu: int,
    ornek_yonetici: int,
) -> None:
    """Etkinlik-sorumlu çifti benzersizliğini doğrular."""
    with veritabani_baglantisi(test_veritabani) as baglanti:
        etkinlik_id = _etkinlik_ekle(baglanti, ornek_sorumlu)
        degerler = (
            etkinlik_id,
            ornek_sorumlu,
            ornek_yonetici,
            "2027-01-01T09:00:00Z",
        )
        baglanti.execute(
            """
            INSERT INTO etkinlik_sorumlulari (
                etkinlik_id, kullanici_id, atayan_id, atanma_tarihi
            ) VALUES (?, ?, ?, ?)
            """,
            degerler,
        )
        with pytest.raises(sqlite3.IntegrityError):
            baglanti.execute(
                """
                INSERT INTO etkinlik_sorumlulari (
                    etkinlik_id, kullanici_id, atayan_id, atanma_tarihi
                ) VALUES (?, ?, ?, ?)
                """,
                degerler,
            )


@pytest.mark.parametrize("alan", ["katilim_numarasi", "qr_token"])
def test_katilim_numarasi_ve_qr_token_benzersizdir(
    test_veritabani: Path,
    ornek_ogrenci: int,
    ornek_sorumlu: int,
    alan: str,
) -> None:
    """Kesinleşmiş kayıtlardaki katılım ve QR değerlerinin benzersizliğini doğrular."""
    with veritabani_baglantisi(test_veritabani) as baglanti:
        ikinci_ogrenci = _ikinci_ogrenci_ekle(baglanti)
        etkinlik_id = _etkinlik_ekle(baglanti, ornek_sorumlu)
        baglanti.execute(
            """
            INSERT INTO katilim_basvurulari (
                kullanici_id, etkinlik_id, durum, basvuru_tarihi,
                katilim_numarasi, qr_token
            ) VALUES (?, ?, 'onaylandi', ?, ?, ?)
            """,
            (ornek_ogrenci, etkinlik_id, "2027-01-02T09:00:00Z", "K-1", "Q-1"),
        )
        katilim = "K-1" if alan == "katilim_numarasi" else "K-2"
        qr = "Q-1" if alan == "qr_token" else "Q-2"
        with pytest.raises(sqlite3.IntegrityError):
            baglanti.execute(
                """
                INSERT INTO katilim_basvurulari (
                    kullanici_id, etkinlik_id, durum, basvuru_tarihi,
                    katilim_numarasi, qr_token
                ) VALUES (?, ?, 'onaylandi', ?, ?, ?)
                """,
                (ikinci_ogrenci, etkinlik_id, "2027-01-02T09:00:00Z", katilim, qr),
            )


@pytest.mark.parametrize(
    "durum, katilim, qr, yoklama, yoklama_yapan",
    [
        ("beklemede", "K-1", "Q-1", None, None),
        ("onaylandi", None, None, None, None),
        ("onaylandi", "K-1", "Q-1", "2027-01-10T10:30:00Z", None),
        ("beklemede", None, None, "2027-01-10T10:30:00Z", 1),
    ],
)
def test_katilim_ve_yoklama_butunlugu_korunur(
    test_veritabani: Path,
    ornek_ogrenci: int,
    ornek_sorumlu: int,
    ornek_yonetici: int,
    durum: str,
    katilim: str | None,
    qr: str | None,
    yoklama: str | None,
    yoklama_yapan: int | None,
) -> None:
    """Kesin kayıt, token ve yoklama alanlarının birlikte tutarlı olmasını doğrular."""
    yapan_id = ornek_yonetici if yoklama_yapan is not None else None
    with veritabani_baglantisi(test_veritabani) as baglanti:
        etkinlik_id = _etkinlik_ekle(baglanti, ornek_sorumlu)
        with pytest.raises(sqlite3.IntegrityError):
            baglanti.execute(
                """
                INSERT INTO katilim_basvurulari (
                    kullanici_id, etkinlik_id, durum, basvuru_tarihi,
                    katilim_numarasi, qr_token, yoklama_tarihi, yoklama_yapan_id
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    ornek_ogrenci,
                    etkinlik_id,
                    durum,
                    "2027-01-02T09:00:00Z",
                    katilim,
                    qr,
                    yoklama,
                    yapan_id,
                ),
            )


@pytest.mark.parametrize("katilim, qr", [("", "Q-1"), ("K-1", " \t\n")])
def test_onayli_basvuruda_bos_katilim_degeri_reddedilir(
    test_veritabani: Path,
    ornek_ogrenci: int,
    ornek_sorumlu: int,
    katilim: str,
    qr: str,
) -> None:
    """Onaylı başvuruda boş katılım numarası veya QR tokenı bulunmasını engeller."""
    with veritabani_baglantisi(test_veritabani) as baglanti:
        etkinlik_id = _etkinlik_ekle(baglanti, ornek_sorumlu)
        with pytest.raises(sqlite3.IntegrityError):
            baglanti.execute(
                """
                INSERT INTO katilim_basvurulari (
                    kullanici_id, etkinlik_id, durum, basvuru_tarihi,
                    katilim_numarasi, qr_token
                ) VALUES (?, ?, 'onaylandi', ?, ?, ?)
                """,
                (
                    ornek_ogrenci,
                    etkinlik_id,
                    "2026-12-04T10:00:00Z",
                    katilim,
                    qr,
                ),
            )


def test_ayni_etkinlikte_tek_aktif_degisim_talebi_olabilir(
    test_veritabani: Path,
    ornek_sorumlu: int,
) -> None:
    """İkinci aktif değişiklik talebinin reddedildiğini doğrular."""
    with veritabani_baglantisi(test_veritabani) as baglanti:
        etkinlik_id = _etkinlik_ekle(baglanti, ornek_sorumlu)
        kategori_id = baglanti.execute("SELECT id FROM kategoriler LIMIT 1").fetchone()[
            0
        ]
        degerler = (
            etkinlik_id,
            ornek_sorumlu,
            "Yeni Başlık",
            "Yeni açıklama",
            "2027-02-01T10:00:00Z",
            "2027-02-01T12:00:00Z",
            "Yeni konum",
            30,
            kategori_id,
            "Gerekçe",
            "2027-01-05T09:00:00Z",
        )
        sorgu = """
            INSERT INTO etkinlik_degisim_talepleri (
                etkinlik_id, talep_eden_id, yeni_baslik, yeni_aciklama,
                yeni_baslangic_zamani, yeni_bitis_zamani, yeni_konum,
                yeni_kontenjan, yeni_kategori_id, degisiklik_gerekcesi,
                durum, olusturma_tarihi
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'onay_bekliyor', ?)
        """
        baglanti.execute(sorgu, degerler)
        with pytest.raises(sqlite3.IntegrityError):
            baglanti.execute(sorgu, degerler)


def test_iliskili_gecmis_kaydi_kontrolsuz_silinemez(
    test_veritabani: Path,
    ornek_ogrenci: int,
    ornek_sorumlu: int,
) -> None:
    """Başvurusu olan etkinliğin fiziksel silinmesinin engellendiğini doğrular."""
    with veritabani_baglantisi(test_veritabani) as baglanti:
        etkinlik_id = _etkinlik_ekle(baglanti, ornek_sorumlu)
        baglanti.execute(
            """
            INSERT INTO katilim_basvurulari (
                kullanici_id, etkinlik_id, durum, basvuru_tarihi
            ) VALUES (?, ?, 'beklemede', ?)
            """,
            (ornek_ogrenci, etkinlik_id, "2027-01-02T09:00:00Z"),
        )
        with pytest.raises(sqlite3.IntegrityError):
            baglanti.execute("DELETE FROM etkinlikler WHERE id = ?", (etkinlik_id,))
