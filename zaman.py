"""UTC ve Türkiye yerel saati için ortak, strict tarih-saat yardımcıları."""

from datetime import UTC, datetime
from zoneinfo import ZoneInfo

VERITABANI_ZAMAN_BICIMI = "%Y-%m-%dT%H:%M:%SZ"
TURKIYE_ZAMAN_DILIMI = ZoneInfo("Europe/Istanbul")


def utc_simdi() -> datetime:
    """Güncel zamanı timezone-aware UTC datetime olarak döndürür."""
    return datetime.now(UTC)


def veritabani_metnine(zaman: datetime) -> str:
    """Timezone-aware bir zamanı standart UTC veritabanı metnine dönüştürür."""
    _timezone_aware_dogrula(zaman)
    return zaman.astimezone(UTC).strftime(VERITABANI_ZAMAN_BICIMI)


def veritabani_metninden(metin: str) -> datetime:
    """Standart UTC veritabanı metnini güvenli biçimde ayrıştırır."""
    if not isinstance(metin, str) or len(metin) != 20:
        raise ValueError("Tarih-saat YYYY-MM-DDTHH:MM:SSZ biçiminde olmalıdır.")
    try:
        zaman = datetime.strptime(metin, VERITABANI_ZAMAN_BICIMI).replace(tzinfo=UTC)
    except ValueError as hata:
        raise ValueError("Geçersiz UTC tarih-saat değeri.") from hata
    if veritabani_metnine(zaman) != metin:
        raise ValueError("Standart olmayan UTC tarih-saat değeri.")
    return zaman


def turkiye_saatini_utcye(yerel_zaman: datetime) -> datetime:
    """Naive Türkiye yerel saatini timezone-aware UTC zamana dönüştürür."""
    if yerel_zaman.tzinfo is not None:
        raise ValueError("Türkiye yerel zamanı timezone bilgisi içermemelidir.")
    return yerel_zaman.replace(tzinfo=TURKIYE_ZAMAN_DILIMI).astimezone(UTC)


def utc_zamanini_turkiyeye(utc_zaman: datetime) -> datetime:
    """Timezone-aware UTC zamanı Türkiye yerel saatine dönüştürür."""
    _timezone_aware_dogrula(utc_zaman)
    if utc_zaman.utcoffset() != UTC.utcoffset(utc_zaman):
        raise ValueError("Girdi UTC zaman diliminde olmalıdır.")
    return utc_zaman.astimezone(TURKIYE_ZAMAN_DILIMI)


def zaman_araligi_gecerli(baslangic: datetime, bitis: datetime) -> bool:
    """Bitiş zamanı başlangıçtan kesin olarak sonraysa True döndürür."""
    _timezone_aware_dogrula(baslangic)
    _timezone_aware_dogrula(bitis)
    return bitis > baslangic


def etkinlik_devam_ediyor(
    simdi: datetime,
    baslangic: datetime,
    bitis: datetime,
) -> bool:
    """Başlangıç dahil, bitiş hariç etkinlik zaman aralığını denetler."""
    _timezone_aware_dogrula(simdi)
    if not zaman_araligi_gecerli(baslangic, bitis):
        raise ValueError("Etkinlik bitişi başlangıçtan sonra olmalıdır.")
    return baslangic <= simdi < bitis


def _timezone_aware_dogrula(zaman: datetime) -> None:
    """Naive datetime kullanımını reddeder."""
    if zaman.tzinfo is None or zaman.utcoffset() is None:
        raise ValueError("Timezone-aware datetime gereklidir.")
