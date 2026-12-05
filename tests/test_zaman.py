"""Ortak UTC ve Türkiye tarih-saat yardımcılarının testleri."""

from datetime import UTC, datetime, timedelta, timezone

import pytest

from zaman import (
    etkinlik_devam_ediyor,
    turkiye_saatini_utcye,
    utc_simdi,
    utc_zamanini_turkiyeye,
    veritabani_metninden,
    veritabani_metnine,
    zaman_araligi_gecerli,
)


def test_gecerli_utc_tarihi_cift_yonlu_donusturulur() -> None:
    """UTC datetime ve standart veritabanı metni dönüşümünü doğrular."""
    zaman = datetime(2026, 12, 4, 10, 30, tzinfo=UTC)

    metin = veritabani_metnine(zaman)
    geri = veritabani_metninden(metin)

    assert metin == "2026-12-04T10:30:00Z"
    assert geri == zaman


def test_utc_simdi_timezone_aware_utc_dondurur() -> None:
    """Güncel zaman yardımcısının sistem yerel saatine dayanmadığını doğrular."""
    simdi = utc_simdi()
    assert simdi.tzinfo is UTC
    assert simdi.utcoffset() == timedelta(0)


def test_turkiye_ve_utc_donusumu_dogrudur() -> None:
    """Türkiye saatinin sabit UTC+3 dönüşümünü doğrular."""
    yerel = datetime(2026, 12, 4, 13, 30)

    utc_zaman = turkiye_saatini_utcye(yerel)
    geri = utc_zamanini_turkiyeye(utc_zaman)

    assert utc_zaman == datetime(2026, 12, 4, 10, 30, tzinfo=UTC)
    assert geri.replace(tzinfo=None) == yerel
    assert geri.utcoffset() == timedelta(hours=3)


def test_turkiye_utc_donusumu_gun_degisimini_korur() -> None:
    """Gece yarısındaki dönüşümün önceki UTC gününe geçtiğini doğrular."""
    yerel = datetime(2026, 12, 5, 1, 30)
    assert turkiye_saatini_utcye(yerel) == datetime(2026, 12, 4, 22, 30, tzinfo=UTC)


@pytest.mark.parametrize(
    "metin",
    [
        "2026-02-29T10:00:00Z",
        "2026-13-01T10:00:00Z",
        "2026-12-04T24:00:00Z",
        "2026-12-04T10:60:00Z",
        "2026-12-04T10:00:60Z",
        "2026-12-04 10:00:00Z",
        "2026-12-04T10:00:00+00:00",
        "gecersiz",
    ],
    ids=[
        "artik-olmayan-yil",
        "ay",
        "saat",
        "dakika",
        "saniye",
        "ayirici",
        "offset",
        "metin",
    ],
)
def test_gecersiz_tarih_saat_degerleri_reddedilir(metin: str) -> None:
    """Takvim, saat ve biçim hatalarının reddedildiğini doğrular."""
    with pytest.raises(ValueError):
        veritabani_metninden(metin)


def test_artik_yil_29_subat_kabul_edilir() -> None:
    """Geçerli artık yıl sınırının kabul edildiğini doğrular."""
    zaman = veritabani_metninden("2024-02-29T23:59:59Z")
    assert zaman.day == 29


def test_naive_datetime_veritabani_donusumunde_reddedilir() -> None:
    """Belirsiz naive datetime değerinin UTC gibi yorumlanmadığını doğrular."""
    with pytest.raises(ValueError, match="Timezone-aware"):
        veritabani_metnine(datetime(2026, 12, 4, 10, 30))


def test_utc_donusumu_utc_olmayan_aware_degeri_reddeder() -> None:
    """UTC yardımcısının farklı offset içeren girdiyi reddettiğini doğrular."""
    farkli_dilim = timezone(timedelta(hours=2))
    with pytest.raises(ValueError, match="UTC"):
        utc_zamanini_turkiyeye(datetime(2026, 12, 4, 10, 30, tzinfo=farkli_dilim))


def test_turkiye_donusumu_aware_yerel_degeri_reddeder() -> None:
    """Türkiye yerel girdisine ikinci kez timezone eklenmesini engeller."""
    with pytest.raises(ValueError, match="timezone bilgisi içermemelidir"):
        turkiye_saatini_utcye(datetime(2026, 12, 4, 10, 30, tzinfo=UTC))


@pytest.mark.parametrize(
    "bitis, beklenen",
    [
        (datetime(2026, 12, 4, 10, 0, tzinfo=UTC), False),
        (datetime(2026, 12, 4, 9, 59, 59, tzinfo=UTC), False),
        (datetime(2026, 12, 4, 10, 0, 1, tzinfo=UTC), True),
    ],
    ids=["esit", "once", "sonra"],
)
def test_zaman_araligi_sinirlari(bitis: datetime, beklenen: bool) -> None:
    """Başlangıç-bitiş eşitlik ve sıralama sınırlarını doğrular."""
    baslangic = datetime(2026, 12, 4, 10, 0, tzinfo=UTC)
    assert zaman_araligi_gecerli(baslangic, bitis) is beklenen


@pytest.mark.parametrize(
    "simdi, beklenen",
    [
        (datetime(2026, 12, 4, 9, 59, 59, tzinfo=UTC), False),
        (datetime(2026, 12, 4, 10, 0, 0, tzinfo=UTC), True),
        (datetime(2026, 12, 4, 10, 30, 0, tzinfo=UTC), True),
        (datetime(2026, 12, 4, 11, 0, 0, tzinfo=UTC), False),
        (datetime(2026, 12, 4, 11, 0, 1, tzinfo=UTC), False),
    ],
    ids=["hemen-once", "baslangic", "devam", "bitis", "sonra"],
)
def test_etkinlik_devam_araligi(simdi: datetime, beklenen: bool) -> None:
    """Başlangıç dahil ve bitiş hariç etkinlik aralığını doğrular."""
    baslangic = datetime(2026, 12, 4, 10, 0, tzinfo=UTC)
    bitis = datetime(2026, 12, 4, 11, 0, tzinfo=UTC)
    assert etkinlik_devam_ediyor(simdi, baslangic, bitis) is beklenen


def test_gecersiz_etkinlik_araligi_reddedilir() -> None:
    """Etkinlik bitişi başlangıçtan sonra değilse aralık kontrolünü reddeder."""
    zaman = datetime(2026, 12, 4, 10, 0, tzinfo=UTC)
    with pytest.raises(ValueError):
        etkinlik_devam_ediyor(zaman, zaman, zaman)
