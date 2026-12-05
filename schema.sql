PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS kullanicilar (
    id INTEGER PRIMARY KEY,
    ad_soyad TEXT NOT NULL,
    ogrenci_numarasi TEXT UNIQUE,
    eposta TEXT NOT NULL UNIQUE,
    parola_ozeti TEXT NOT NULL,
    rol TEXT NOT NULL CHECK (rol IN ('ogrenci', 'yonetici')),
    sorumlu_yetkisi INTEGER NOT NULL DEFAULT 0
        CHECK (sorumlu_yetkisi IN (0, 1)),
    kayit_tarihi TEXT NOT NULL,
    CHECK (
        (rol = 'ogrenci' AND ogrenci_numarasi IS NOT NULL
            AND length(
                trim(ogrenci_numarasi, char(9) || char(10) || char(13) || ' ')
            ) > 0)
        OR (rol = 'yonetici' AND ogrenci_numarasi IS NULL)
    ),
    CHECK (sorumlu_yetkisi = 0 OR rol = 'ogrenci'),
    CHECK (length(trim(ad_soyad, char(9) || char(10) || char(13) || ' ')) > 0),
    CHECK (length(trim(eposta, char(9) || char(10) || char(13) || ' ')) > 0),
    CHECK (length(trim(parola_ozeti, char(9) || char(10) || char(13) || ' ')) > 0),
    CHECK (
        length(kayit_tarihi) = 20
        AND kayit_tarihi GLOB
            '[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]T[0-9][0-9]:[0-9][0-9]:[0-9][0-9]Z'
        AND datetime(kayit_tarihi) IS NOT NULL
    )
);

CREATE TABLE IF NOT EXISTS kategoriler (
    id INTEGER PRIMARY KEY,
    ad TEXT NOT NULL UNIQUE
        CHECK (length(trim(ad, char(9) || char(10) || char(13) || ' ')) > 0)
);

CREATE TABLE IF NOT EXISTS kulupler (
    id INTEGER PRIMARY KEY,
    ad TEXT NOT NULL UNIQUE
        CHECK (length(trim(ad, char(9) || char(10) || char(13) || ' ')) > 0),
    aciklama TEXT NOT NULL
        CHECK (length(trim(aciklama, char(9) || char(10) || char(13) || ' ')) > 0)
);

CREATE TABLE IF NOT EXISTS etkinlikler (
    id INTEGER PRIMARY KEY,
    baslik TEXT NOT NULL
        CHECK (
            length(trim(baslik, char(9) || char(10) || char(13) || ' ')) > 0
        ),
    aciklama TEXT NOT NULL,
    baslangic_zamani TEXT NOT NULL,
    bitis_zamani TEXT NOT NULL,
    konum TEXT NOT NULL
        CHECK (length(trim(konum, char(9) || char(10) || char(13) || ' ')) > 0),
    kontenjan INTEGER NOT NULL
        CHECK (typeof(kontenjan) = 'integer' AND kontenjan > 0),
    kategori_id INTEGER NOT NULL REFERENCES kategoriler(id),
    kulup_id INTEGER REFERENCES kulupler(id),
    olusturan_id INTEGER NOT NULL REFERENCES kullanicilar(id),
    durum TEXT NOT NULL CHECK (
        durum IN (
            'taslak', 'onay_bekliyor', 'onaylandi', 'reddedildi',
            'duzeltme_bekliyor', 'iptal_edildi'
        )
    ),
    olusturma_tarihi TEXT NOT NULL,
    inceleyen_id INTEGER REFERENCES kullanicilar(id),
    inceleme_tarihi TEXT,
    iptal_eden_id INTEGER REFERENCES kullanicilar(id),
    iptal_tarihi TEXT,
    iptal_gerekcesi TEXT,
    CHECK (length(trim(aciklama, char(9) || char(10) || char(13) || ' ')) > 0),
    CHECK (
        length(baslangic_zamani) = 20
        AND baslangic_zamani GLOB
            '[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]T[0-9][0-9]:[0-9][0-9]:[0-9][0-9]Z'
        AND datetime(baslangic_zamani) IS NOT NULL
    ),
    CHECK (
        length(bitis_zamani) = 20
        AND bitis_zamani GLOB
            '[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]T[0-9][0-9]:[0-9][0-9]:[0-9][0-9]Z'
        AND datetime(bitis_zamani) IS NOT NULL
    ),
    CHECK (
        length(olusturma_tarihi) = 20
        AND olusturma_tarihi GLOB
            '[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]T[0-9][0-9]:[0-9][0-9]:[0-9][0-9]Z'
        AND datetime(olusturma_tarihi) IS NOT NULL
    ),
    CHECK (
        inceleme_tarihi IS NULL OR (
            length(inceleme_tarihi) = 20
            AND inceleme_tarihi GLOB
                '[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]T[0-9][0-9]:[0-9][0-9]:[0-9][0-9]Z'
            AND datetime(inceleme_tarihi) IS NOT NULL
        )
    ),
    CHECK (
        iptal_tarihi IS NULL OR (
            length(iptal_tarihi) = 20
            AND iptal_tarihi GLOB
                '[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]T[0-9][0-9]:[0-9][0-9]:[0-9][0-9]Z'
            AND datetime(iptal_tarihi) IS NOT NULL
        )
    ),
    CHECK (bitis_zamani > baslangic_zamani),
    CHECK (
        (inceleyen_id IS NULL AND inceleme_tarihi IS NULL)
        OR (inceleyen_id IS NOT NULL AND inceleme_tarihi IS NOT NULL)
    ),
    CHECK (
        (
            durum = 'iptal_edildi'
            AND iptal_eden_id IS NOT NULL
            AND iptal_tarihi IS NOT NULL
            AND iptal_gerekcesi IS NOT NULL
            AND length(
                trim(iptal_gerekcesi, char(9) || char(10) || char(13) || ' ')
            ) > 0
        )
        OR (
            durum <> 'iptal_edildi'
            AND iptal_eden_id IS NULL
            AND iptal_tarihi IS NULL
            AND iptal_gerekcesi IS NULL
        )
    )
);

CREATE TABLE IF NOT EXISTS etkinlik_sorumlulari (
    id INTEGER PRIMARY KEY,
    etkinlik_id INTEGER NOT NULL REFERENCES etkinlikler(id),
    kullanici_id INTEGER NOT NULL REFERENCES kullanicilar(id),
    atayan_id INTEGER NOT NULL REFERENCES kullanicilar(id),
    atanma_tarihi TEXT NOT NULL,
    UNIQUE (etkinlik_id, kullanici_id),
    CHECK (
        length(atanma_tarihi) = 20
        AND atanma_tarihi GLOB
            '[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]T[0-9][0-9]:[0-9][0-9]:[0-9][0-9]Z'
        AND datetime(atanma_tarihi) IS NOT NULL
    )
);

CREATE TABLE IF NOT EXISTS katilim_basvurulari (
    id INTEGER PRIMARY KEY,
    kullanici_id INTEGER NOT NULL REFERENCES kullanicilar(id),
    etkinlik_id INTEGER NOT NULL REFERENCES etkinlikler(id),
    durum TEXT NOT NULL CHECK (
        durum IN ('beklemede', 'onaylandi', 'reddedildi', 'iptal_edildi')
    ),
    basvuru_tarihi TEXT NOT NULL,
    karar_veren_id INTEGER REFERENCES kullanicilar(id),
    karar_tarihi TEXT,
    katilim_numarasi TEXT UNIQUE,
    qr_token TEXT UNIQUE,
    yoklama_tarihi TEXT,
    yoklama_yapan_id INTEGER REFERENCES kullanicilar(id),
    UNIQUE (kullanici_id, etkinlik_id),
    CHECK (
        length(basvuru_tarihi) = 20
        AND basvuru_tarihi GLOB
            '[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]T[0-9][0-9]:[0-9][0-9]:[0-9][0-9]Z'
        AND datetime(basvuru_tarihi) IS NOT NULL
    ),
    CHECK (
        karar_tarihi IS NULL OR (
            length(karar_tarihi) = 20
            AND karar_tarihi GLOB
                '[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]T[0-9][0-9]:[0-9][0-9]:[0-9][0-9]Z'
            AND datetime(karar_tarihi) IS NOT NULL
        )
    ),
    CHECK (
        yoklama_tarihi IS NULL OR (
            length(yoklama_tarihi) = 20
            AND yoklama_tarihi GLOB
                '[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]T[0-9][0-9]:[0-9][0-9]:[0-9][0-9]Z'
            AND datetime(yoklama_tarihi) IS NOT NULL
        )
    ),
    CHECK (
        (karar_veren_id IS NULL AND karar_tarihi IS NULL)
        OR (karar_veren_id IS NOT NULL AND karar_tarihi IS NOT NULL)
    ),
    CHECK (
        (
            durum = 'onaylandi'
            AND katilim_numarasi IS NOT NULL
            AND length(
                trim(katilim_numarasi, char(9) || char(10) || char(13) || ' ')
            ) > 0
            AND qr_token IS NOT NULL
            AND length(trim(qr_token, char(9) || char(10) || char(13) || ' ')) > 0
        )
        OR (
            durum <> 'onaylandi'
            AND katilim_numarasi IS NULL
            AND qr_token IS NULL
        )
    ),
    CHECK (
        (yoklama_tarihi IS NULL AND yoklama_yapan_id IS NULL)
        OR (
            yoklama_tarihi IS NOT NULL
            AND yoklama_yapan_id IS NOT NULL
            AND durum = 'onaylandi'
        )
    )
);

CREATE TABLE IF NOT EXISTS etkinlik_onerileri (
    id INTEGER PRIMARY KEY,
    kullanici_id INTEGER NOT NULL REFERENCES kullanicilar(id),
    baslik TEXT NOT NULL
        CHECK (
            length(trim(baslik, char(9) || char(10) || char(13) || ' ')) > 0
        ),
    aciklama TEXT NOT NULL,
    kategori_id INTEGER NOT NULL REFERENCES kategoriler(id),
    durum TEXT NOT NULL
        CHECK (durum IN ('beklemede', 'kabul_edildi', 'reddedildi')),
    yonetici_yaniti TEXT,
    inceleyen_id INTEGER REFERENCES kullanicilar(id),
    inceleme_tarihi TEXT,
    olusturma_tarihi TEXT NOT NULL,
    etkinlik_id INTEGER UNIQUE REFERENCES etkinlikler(id),
    CHECK (length(trim(aciklama, char(9) || char(10) || char(13) || ' ')) > 0),
    CHECK (
        length(olusturma_tarihi) = 20
        AND olusturma_tarihi GLOB
            '[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]T[0-9][0-9]:[0-9][0-9]:[0-9][0-9]Z'
        AND datetime(olusturma_tarihi) IS NOT NULL
    ),
    CHECK (
        inceleme_tarihi IS NULL OR (
            length(inceleme_tarihi) = 20
            AND inceleme_tarihi GLOB
                '[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]T[0-9][0-9]:[0-9][0-9]:[0-9][0-9]Z'
            AND datetime(inceleme_tarihi) IS NOT NULL
        )
    ),
    CHECK (
        (inceleyen_id IS NULL AND inceleme_tarihi IS NULL)
        OR (inceleyen_id IS NOT NULL AND inceleme_tarihi IS NOT NULL)
    ),
    CHECK (durum = 'kabul_edildi' OR etkinlik_id IS NULL)
);

CREATE TABLE IF NOT EXISTS etkinlik_degisim_talepleri (
    id INTEGER PRIMARY KEY,
    etkinlik_id INTEGER NOT NULL REFERENCES etkinlikler(id),
    talep_eden_id INTEGER NOT NULL REFERENCES kullanicilar(id),
    yeni_baslik TEXT NOT NULL
        CHECK (
            length(
                trim(yeni_baslik, char(9) || char(10) || char(13) || ' ')
            ) > 0
        ),
    yeni_aciklama TEXT NOT NULL,
    yeni_baslangic_zamani TEXT NOT NULL,
    yeni_bitis_zamani TEXT NOT NULL,
    yeni_konum TEXT NOT NULL
        CHECK (
            length(trim(yeni_konum, char(9) || char(10) || char(13) || ' ')) > 0
        ),
    yeni_kontenjan INTEGER NOT NULL
        CHECK (typeof(yeni_kontenjan) = 'integer' AND yeni_kontenjan > 0),
    yeni_kategori_id INTEGER NOT NULL REFERENCES kategoriler(id),
    yeni_kulup_id INTEGER REFERENCES kulupler(id),
    degisiklik_gerekcesi TEXT NOT NULL
        CHECK (
            length(
                trim(
                    degisiklik_gerekcesi,
                    char(9) || char(10) || char(13) || ' '
                )
            ) > 0
        ),
    durum TEXT NOT NULL CHECK (
        durum IN (
            'onay_bekliyor', 'onaylandi', 'reddedildi', 'duzeltme_bekliyor'
        )
    ),
    olusturma_tarihi TEXT NOT NULL,
    inceleyen_id INTEGER REFERENCES kullanicilar(id),
    inceleme_tarihi TEXT,
    UNIQUE (id, etkinlik_id),
    CHECK (
        length(trim(yeni_aciklama, char(9) || char(10) || char(13) || ' ')) > 0
    ),
    CHECK (
        length(yeni_baslangic_zamani) = 20
        AND yeni_baslangic_zamani GLOB
            '[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]T[0-9][0-9]:[0-9][0-9]:[0-9][0-9]Z'
        AND datetime(yeni_baslangic_zamani) IS NOT NULL
    ),
    CHECK (
        length(yeni_bitis_zamani) = 20
        AND yeni_bitis_zamani GLOB
            '[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]T[0-9][0-9]:[0-9][0-9]:[0-9][0-9]Z'
        AND datetime(yeni_bitis_zamani) IS NOT NULL
    ),
    CHECK (
        length(olusturma_tarihi) = 20
        AND olusturma_tarihi GLOB
            '[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]T[0-9][0-9]:[0-9][0-9]:[0-9][0-9]Z'
        AND datetime(olusturma_tarihi) IS NOT NULL
    ),
    CHECK (
        inceleme_tarihi IS NULL OR (
            length(inceleme_tarihi) = 20
            AND inceleme_tarihi GLOB
                '[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]T[0-9][0-9]:[0-9][0-9]:[0-9][0-9]Z'
            AND datetime(inceleme_tarihi) IS NOT NULL
        )
    ),
    CHECK (yeni_bitis_zamani > yeni_baslangic_zamani),
    CHECK (
        (inceleyen_id IS NULL AND inceleme_tarihi IS NULL)
        OR (inceleyen_id IS NOT NULL AND inceleme_tarihi IS NOT NULL)
    )
);

CREATE TABLE IF NOT EXISTS etkinlik_geri_bildirimleri (
    id INTEGER PRIMARY KEY,
    etkinlik_id INTEGER NOT NULL REFERENCES etkinlikler(id),
    yonetici_id INTEGER NOT NULL REFERENCES kullanicilar(id),
    degisim_talebi_id INTEGER,
    mesaj TEXT NOT NULL
        CHECK (length(trim(mesaj, char(9) || char(10) || char(13) || ' ')) > 0),
    karar TEXT NOT NULL CHECK (karar IN ('onay', 'ret', 'duzeltme')),
    tarih TEXT NOT NULL,
    FOREIGN KEY (degisim_talebi_id, etkinlik_id)
        REFERENCES etkinlik_degisim_talepleri(id, etkinlik_id),
    CHECK (
        length(tarih) = 20
        AND tarih GLOB
            '[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]T[0-9][0-9]:[0-9][0-9]:[0-9][0-9]Z'
        AND datetime(tarih) IS NOT NULL
    )
);

CREATE UNIQUE INDEX IF NOT EXISTS uq_aktif_degisim_talebi
    ON etkinlik_degisim_talepleri(etkinlik_id)
    WHERE durum IN ('onay_bekliyor', 'duzeltme_bekliyor');

CREATE INDEX IF NOT EXISTS ix_etkinlikler_kategori
    ON etkinlikler(kategori_id);
CREATE INDEX IF NOT EXISTS ix_etkinlikler_kulup
    ON etkinlikler(kulup_id);
CREATE INDEX IF NOT EXISTS ix_etkinlikler_olusturan
    ON etkinlikler(olusturan_id);
CREATE INDEX IF NOT EXISTS ix_etkinlikler_durum_bitis
    ON etkinlikler(durum, bitis_zamani);
CREATE INDEX IF NOT EXISTS ix_sorumlular_kullanici
    ON etkinlik_sorumlulari(kullanici_id);
CREATE INDEX IF NOT EXISTS ix_basvurular_etkinlik_durum
    ON katilim_basvurulari(etkinlik_id, durum);
CREATE INDEX IF NOT EXISTS ix_oneriler_kullanici
    ON etkinlik_onerileri(kullanici_id);
CREATE INDEX IF NOT EXISTS ix_geri_bildirim_etkinlik
    ON etkinlik_geri_bildirimleri(etkinlik_id);
CREATE INDEX IF NOT EXISTS ix_degisim_talep_eden
    ON etkinlik_degisim_talepleri(talep_eden_id);

INSERT OR IGNORE INTO kategoriler (ad) VALUES
    ('Teknoloji'),
    ('Eğitim'),
    ('Spor'),
    ('Kültür ve Sanat'),
    ('Kariyer'),
    ('Sosyal Sorumluluk'),
    ('Diğer');
