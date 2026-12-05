"""Güvenli başlangıç yöneticisi CLI mekanizması testleri."""

from pathlib import Path

import pytest
from flask import Flask
from werkzeug.security import check_password_hash

from app import create_app
from veritabani import veritabani_baglantisi, yonetici_olustur


def test_yonetici_guvenli_parola_ozetiyle_olusturulur(
    uygulama: Flask,
    test_veritabani: Path,
) -> None:
    """CLI komutunun parolayı açık metin yerine özet olarak sakladığını doğrular."""
    # Arrange
    runner = uygulama.test_cli_runner()
    parola = "Guvenli-Test-Parolasi-123"

    # Act
    sonuc = runner.invoke(
        args=[
            "yonetici-olustur",
            "--eposta",
            "ilk.yonetici@example.test",
            "--ad-soyad",
            "İlk Yönetici",
        ],
        input=f"{parola}\n{parola}\n",
    )

    # Assert
    assert sonuc.exit_code == 0
    with veritabani_baglantisi(test_veritabani) as baglanti:
        yonetici = baglanti.execute(
            "SELECT * FROM kullanicilar WHERE eposta = ?",
            ("ilk.yonetici@example.test",),
        ).fetchone()
    assert yonetici is not None
    assert yonetici["rol"] == "yonetici"
    assert yonetici["ogrenci_numarasi"] is None
    assert yonetici["parola_ozeti"] != parola
    assert check_password_hash(yonetici["parola_ozeti"], parola)


def test_ayni_epostayla_ikinci_yonetici_ve_parola_degisimini_reddeder(
    uygulama: Flask,
    test_veritabani: Path,
) -> None:
    """Tekrarlanan komutun mevcut yönetici parolasını değiştirmediğini doğrular."""
    # Arrange
    runner = uygulama.test_cli_runner()
    ortak_argumanlar = [
        "yonetici-olustur",
        "--eposta",
        "yonetici@example.test",
        "--ad-soyad",
        "Yönetici",
    ]
    ilk_parola = "Ilk-Guvenli-Parola-123"
    ikinci_parola = "Ikinci-Parola-456"
    ilk_sonuc = runner.invoke(
        args=ortak_argumanlar,
        input=f"{ilk_parola}\n{ilk_parola}\n",
    )

    # Act
    ikinci_sonuc = runner.invoke(
        args=ortak_argumanlar,
        input=f"{ikinci_parola}\n{ikinci_parola}\n",
    )

    # Assert
    assert ilk_sonuc.exit_code == 0
    assert ikinci_sonuc.exit_code != 0
    assert "zaten kayıtlı" in ikinci_sonuc.output
    with veritabani_baglantisi(test_veritabani) as baglanti:
        parola_ozeti = baglanti.execute(
            "SELECT parola_ozeti FROM kullanicilar WHERE eposta = ?",
            ("yonetici@example.test",),
        ).fetchone()[0]
        yonetici_sayisi = baglanti.execute(
            "SELECT COUNT(*) FROM kullanicilar WHERE eposta = ?",
            ("yonetici@example.test",),
        ).fetchone()[0]
    assert yonetici_sayisi == 1
    assert check_password_hash(parola_ozeti, ilk_parola)
    assert not check_password_hash(parola_ozeti, ikinci_parola)


def test_init_db_komutu_tekrar_calistirilabilir(uygulama: Flask) -> None:
    """Flask CLI veritabanı başlatma komutunun başarılı olduğunu doğrular."""
    runner = uygulama.test_cli_runner()

    ilk_sonuc = runner.invoke(args=["init-db"])
    ikinci_sonuc = runner.invoke(args=["init-db"])

    assert ilk_sonuc.exit_code == 0
    assert ikinci_sonuc.exit_code == 0
    assert "Veritabanı hazırlandı." in ikinci_sonuc.output


@pytest.mark.parametrize(
    "ad_soyad, eposta, parola, mesaj",
    [
        ("", "admin@example.test", "Guvenli123", "Ad soyad"),
        ("   ", "admin@example.test", "Guvenli123", "Ad soyad"),
        ("Yönetici", "", "Guvenli123", "E-posta"),
        ("Yönetici", "gecersiz", "Guvenli123", "Geçerli bir e-posta"),
        ("Yönetici", "a@b", "Guvenli123", "Geçerli bir e-posta"),
        ("Yönetici", "admin@example.test", "kisa", "en az 8"),
        ("Yönetici", "admin@example.test", "        ", "yalnızca boşluk"),
    ],
)
def test_gecersiz_yonetici_girdileri_reddedilir(
    test_veritabani: Path,
    ad_soyad: str,
    eposta: str,
    parola: str,
    mesaj: str,
) -> None:
    """Ad, e-posta ve parola sınırlarının programatik katmanda doğrulandığını sınar."""
    with pytest.raises(ValueError, match=mesaj):
        yonetici_olustur(test_veritabani, ad_soyad, eposta, parola)


def test_yonetici_epostasi_normalize_edilir_parolasi_kirpilmaz(
    test_veritabani: Path,
) -> None:
    """E-postanın temizlendiğini, parolanın değiştirilmeden özetlendiğini doğrular."""
    parola = "  Guvenli-Parola-123  "

    yonetici_olustur(
        test_veritabani,
        "  İlk Yönetici  ",
        "  ADMIN@EXAMPLE.TEST  ",
        parola,
    )

    with veritabani_baglantisi(test_veritabani) as baglanti:
        kayit = baglanti.execute(
            "SELECT ad_soyad, eposta, parola_ozeti FROM kullanicilar"
        ).fetchone()
    assert kayit["ad_soyad"] == "İlk Yönetici"
    assert kayit["eposta"] == "admin@example.test"
    assert check_password_hash(kayit["parola_ozeti"], parola)
    assert not check_password_hash(kayit["parola_ozeti"], parola.strip())


def test_programatik_es_zamanli_benzersizlik_ihlali_anlasilir_hata_verir(
    test_veritabani: Path,
) -> None:
    """Ön sorgudan bağımsız UNIQUE ihlalinin güvenli ValueError olduğunu doğrular."""
    yonetici_olustur(
        test_veritabani,
        "İlk Yönetici",
        "ayni@example.test",
        "Guvenli-Parola-123",
    )

    with pytest.raises(ValueError, match="zaten kayıtlı"):
        yonetici_olustur(
            test_veritabani,
            "İkinci Yönetici",
            "AYNI@example.test",
            "Baska-Guvenli-Parola-456",
        )


def test_ogrenci_epostasiyla_yonetici_olusturulamaz(
    test_veritabani: Path,
    ornek_ogrenci: int,
) -> None:
    """Mevcut öğrenci e-postasının yönetici için tekrar kullanılamadığını doğrular."""
    assert ornek_ogrenci > 0
    with pytest.raises(ValueError, match="zaten kayıtlı"):
        yonetici_olustur(
            test_veritabani,
            "Yönetici",
            "ogrenci@example.test",
            "Guvenli-Parola-123",
        )


def test_cli_veritabani_baslatilmadan_anlasilir_hata_verir(tmp_path: Path) -> None:
    """Hazır olmayan veritabanında CLI'ın açıklama döndürdüğünü sınar."""
    uygulama = create_app(
        {
            "ORTAM": "testing",
            "TESTING": True,
            "DEBUG": False,
            "SECRET_KEY": "cli-test-anahtari",
            "VERITABANI": str(tmp_path / "hazir-degil.db"),
        }
    )
    runner = uygulama.test_cli_runner()

    sonuc = runner.invoke(
        args=[
            "yonetici-olustur",
            "--eposta",
            "admin@example.test",
            "--ad-soyad",
            "Yönetici",
        ]
    )

    assert sonuc.exit_code != 0
    assert "Önce 'flask --app app init-db'" in sonuc.output
    assert "Traceback" not in sonuc.output


def test_cli_gecersiz_yonetici_girdisini_anlasilir_hata_olarak_gosterir(
    uygulama: Flask,
) -> None:
    """Programatik doğrulama hatasının CLI traceback'ine dönüşmediğini doğrular."""
    runner = uygulama.test_cli_runner()

    sonuc = runner.invoke(
        args=[
            "yonetici-olustur",
            "--eposta",
            "yeni@example.test",
            "--ad-soyad",
            "   ",
        ],
        input="Guvenli-Parola-123\nGuvenli-Parola-123\n",
    )

    assert sonuc.exit_code != 0
    assert "Ad soyad boş olamaz" in sonuc.output
    assert "Traceback" not in sonuc.output


@pytest.mark.parametrize(
    "eposta, mesaj",
    [("", "E-posta boş olamaz"), ("gecersiz", "Geçerli bir e-posta")],
    ids=["bos", "gecersiz-bicim"],
)
def test_cli_gecersiz_epostayi_traceback_olmadan_reddeder(
    uygulama: Flask,
    eposta: str,
    mesaj: str,
) -> None:
    """CLI e-posta ön kontrolündeki ValueError'ı güvenli hataya dönüştürür."""
    runner = uygulama.test_cli_runner()

    sonuc = runner.invoke(
        args=[
            "yonetici-olustur",
            "--eposta",
            eposta,
            "--ad-soyad",
            "Yönetici",
        ]
    )

    assert sonuc.exit_code != 0
    assert mesaj in sonuc.output
    assert "Traceback" not in sonuc.output
