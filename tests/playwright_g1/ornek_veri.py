"""G1 tarayıcı testleri için bağımsız örnek veritabanı."""

import os
from datetime import UTC, datetime, timedelta
from pathlib import Path

PAROLA = "B3-Ornek-Parola-123"
HTML = "<script>window.b3ScriptRan=true</script>"
GIZLI = ("taslak", "onay_bekliyor", "reddedildi", "duzeltme_bekliyor", "iptal_edildi")


def kur(yol: Path, mod: str = "normal") -> dict[str, int]:
    """Yalnız boş ve çağıran tarafından ayrılmış test dosyasını doldurur."""
    from werkzeug.security import generate_password_hash

    from veritabani import (
        veritabani_baglantisi,
        veritabani_baslat,
        yonetici_olustur,
    )

    veritabani_baslat(yol)
    with veritabani_baglantisi(yol) as baglanti:
        if baglanti.execute("SELECT COUNT(*) FROM kullanicilar").fetchone()[0]:
            raise ValueError("Örnek veri için boş kullanıcı tablosu gereklidir.")
    yonetici_olustur(yol, "Test Yönetici", "admin@example.test", PAROLA)
    with veritabani_baglantisi(yol) as baglanti:
        ogrenci = baglanti.execute(
            """INSERT INTO kullanicilar
               (ad_soyad, ogrenci_numarasi, eposta, parola_ozeti, rol, kayit_tarihi)
               VALUES ('Test Öğrenci', '000123', 'ogrenci@example.test',
                       ?, 'ogrenci', '2026-01-01T09:00:00Z')""",
            (generate_password_hash(PAROLA),),
        ).lastrowid
        kategoriler = {
            r["ad"]: r["id"] for r in baglanti.execute("SELECT id, ad FROM kategoriler")
        }
        simdi = datetime.now(UTC)
        gecmis = (simdi - timedelta(days=2)).strftime("%Y-%m-%d")
        gelecek = (simdi + timedelta(days=2)).strftime("%Y-%m-%d")
        sonraki = (simdi + timedelta(days=3)).strftime("%Y-%m-%d")
        gizli = [("Gizli " + s, "Teknoloji", s, gelecek, 30) for s in GIZLI]
        normal = [
            ("Geçmiş Yayın", "Teknoloji", "onaylandi", gecmis, 30),
            ("Bilim Buluşması", "Teknoloji", "onaylandi", gelecek, 1),
            ("Spor Günü", "Spor", "onaylandi", sonraki, 30),
        ]
        veriler = {
            "normal": normal + gizli,
            "bos": [],
            "gizli": gizli,
            "html": [(HTML, "Teknoloji", "onaylandi", gelecek, 30)],
        }
        for baslik, kategori, durum, gun, kontenjan in veriler[mod]:
            iptal = durum == "iptal_edildi"
            baglanti.execute(
                """INSERT INTO etkinlikler (baslik, aciklama, konum,
                   baslangic_zamani, bitis_zamani, kategori_id, kontenjan,
                   olusturan_id, durum, olusturma_tarihi, iptal_eden_id,
                   iptal_tarihi, iptal_gerekcesi)
                   VALUES (?, 'Kampüste bir araya geliyoruz.', 'Merkez Salon',
                   ?, ?, ?, ?, ?, ?, '2026-01-01T09:00:00Z', ?, ?, ?)""",
                (
                    baslik,
                    gun + "T11:00:00Z",
                    gun + "T13:00:00Z",
                    kategoriler[kategori],
                    kontenjan,
                    ogrenci,
                    durum,
                    ogrenci if iptal else None,
                    "2026-01-01T09:00:00Z" if iptal else None,
                    "Test iptali" if iptal else None,
                ),
            )
        if mod == "normal":
            baglanti.execute(
                """INSERT INTO katilim_basvurulari
                   (kullanici_id, etkinlik_id, durum, basvuru_tarihi,
                    katilim_numarasi, qr_token)
                   VALUES (?, 2, 'onaylandi', '2026-01-01T09:00:00Z',
                           'B3-1', 'B3-Q1')""",
                (ogrenci,),
            )
    return kategoriler


if __name__ == "__main__":
    # Docker koşucusu yalnız kendi izole volume'ündeki bu kesin yolu kullanır.
    veritabani = Path(os.environ["VERITABANI"])
    if veritabani != Path("/app/data/kampus.db"):
        raise SystemExit("CLI veri hazırlama yalnız izole Docker koşucusuna aittir.")
    print(kur(veritabani))
