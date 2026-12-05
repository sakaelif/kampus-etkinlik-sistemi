"""SQLite bağlantısı, şema başlatma ve yönetici oluşturma altyapısı."""

import re
import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

from werkzeug.security import generate_password_hash

from zaman import utc_simdi, veritabani_metnine

VARSAYILAN_SEMA = Path(__file__).with_name("schema.sql")


def baglan(veritabani_yolu: str | Path) -> sqlite3.Connection:
    """Verilen SQLite dosyasına yabancı anahtar denetimiyle bağlanır."""
    yol = Path(veritabani_yolu)
    yol.parent.mkdir(parents=True, exist_ok=True)
    baglanti = sqlite3.connect(str(yol), timeout=10)
    baglanti.row_factory = sqlite3.Row
    baglanti.execute("PRAGMA foreign_keys = ON")
    return baglanti


@contextmanager
def veritabani_baglantisi(
    veritabani_yolu: str | Path,
) -> Iterator[sqlite3.Connection]:
    """Bağlantıyı commit/rollback yaparak güvenli biçimde kapatır."""
    baglanti = baglan(veritabani_yolu)
    try:
        yield baglanti
        baglanti.commit()
    except Exception:
        baglanti.rollback()
        raise
    finally:
        baglanti.close()


def veritabani_baslat(
    veritabani_yolu: str | Path,
    schema_yolu: str | Path = VARSAYILAN_SEMA,
) -> None:
    """Şemayı mevcut verileri silmeden tek transaction içinde kurar."""
    sema = Path(schema_yolu).read_text(encoding="utf-8")
    komutlar = _sql_komutlarini_ayir(sema)
    baglanti = baglan(veritabani_yolu)
    try:
        baglanti.execute("BEGIN IMMEDIATE")
        for komut in komutlar:
            if not komut.lstrip().upper().startswith("PRAGMA FOREIGN_KEYS"):
                baglanti.execute(komut)
        baglanti.commit()
    except Exception:
        baglanti.rollback()
        raise
    finally:
        baglanti.close()


def _sql_komutlarini_ayir(sema: str) -> list[str]:
    """Şema metnini sqlite3 ayrıştırıcısıyla tamamlanmış komutlara böler."""
    komutlar: list[str] = []
    parcalar: list[str] = []
    for satir in sema.splitlines(keepends=True):
        parcalar.append(satir)
        aday = "".join(parcalar).strip()
        if aday and sqlite3.complete_statement(aday):
            komutlar.append(aday)
            parcalar.clear()
    if "".join(parcalar).strip():
        raise sqlite3.OperationalError("Şema tamamlanmamış bir SQL komutu içeriyor.")
    return komutlar


def yonetici_var_mi(veritabani_yolu: str | Path, eposta: str) -> bool:
    """Verilen e-posta adresinin kayıtlı olup olmadığını döndürür."""
    with veritabani_baglantisi(veritabani_yolu) as baglanti:
        satir = baglanti.execute(
            "SELECT 1 FROM kullanicilar WHERE eposta = ?",
            (_eposta_normalize_et(eposta),),
        ).fetchone()
    return satir is not None


def yonetici_olustur(
    veritabani_yolu: str | Path,
    ad_soyad: str,
    eposta: str,
    parola: str,
) -> int:
    """Parolayı özetleyerek yeni bir yönetici hesabı oluşturur."""
    temiz_ad, temiz_eposta = _yonetici_girdilerini_dogrula(ad_soyad, eposta, parola)
    return _yonetici_satirini_ekle(
        veritabani_yolu,
        temiz_ad,
        temiz_eposta,
        parola,
    )


def _yonetici_girdilerini_dogrula(
    ad_soyad: str,
    eposta: str,
    parola: str,
) -> tuple[str, str]:
    """Yönetici alanlarını doğrular ve güvenli biçimde normalize eder."""
    temiz_ad = ad_soyad.strip()
    if not temiz_ad:
        raise ValueError("Ad soyad boş olamaz.")
    temiz_eposta = _eposta_normalize_et(eposta)
    if len(parola) < 8:
        raise ValueError("Parola en az 8 karakter olmalıdır.")
    if not parola.strip():
        raise ValueError("Parola yalnızca boşluklardan oluşamaz.")
    return temiz_ad, temiz_eposta


def _yonetici_satirini_ekle(
    veritabani_yolu: str | Path,
    temiz_ad: str,
    temiz_eposta: str,
    parola: str,
) -> int:
    """Doğrulanmış yöneticiyi ekler ve benzersizlik hatasını açıklar."""
    try:
        with veritabani_baglantisi(veritabani_yolu) as baglanti:
            imlec = baglanti.execute(
                """
                INSERT INTO kullanicilar (
                    ad_soyad, ogrenci_numarasi, eposta, parola_ozeti,
                    rol, sorumlu_yetkisi, kayit_tarihi
                ) VALUES (?, NULL, ?, ?, 'yonetici', 0, ?)
                """,
                (
                    temiz_ad,
                    temiz_eposta,
                    generate_password_hash(parola),
                    veritabani_metnine(utc_simdi()),
                ),
            )
            yonetici_id = imlec.lastrowid
    except sqlite3.IntegrityError as hata:
        if "kullanicilar.eposta" in str(hata):
            raise ValueError("Bu e-posta adresi zaten kayıtlı.") from None
        raise

    if yonetici_id is None:
        raise RuntimeError("Yönetici kimliği oluşturulamadı.")
    return yonetici_id


def _eposta_normalize_et(eposta: str) -> str:
    """E-posta adresini temizler, küçültür ve temel biçimini doğrular."""
    temiz_eposta = eposta.strip().lower()
    if not temiz_eposta:
        raise ValueError("E-posta boş olamaz.")
    if re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", temiz_eposta) is None:
        raise ValueError("Geçerli bir e-posta adresi girilmelidir.")
    return temiz_eposta
