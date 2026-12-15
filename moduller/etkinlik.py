"""Etkinlik oluşturma ve görevli panelleri."""

import re
import sqlite3
from datetime import datetime
from typing import TypedDict

from flask import (
    Blueprint,
    current_app,
    flash,
    redirect,
    render_template,
    request,
    url_for,
)
from werkzeug.wrappers import Response

from guvenlik import erisim_kontrolu, guncel_kullanici
from veritabani import veritabani_baglantisi
from zaman import (
    turkiye_saatini_utcye,
    utc_simdi,
    veritabani_metnine,
    zaman_araligi_gecerli,
)

etkinlik = Blueprint("etkinlik", __name__)


class EtkinlikVerisi(TypedDict):
    """Formdan doğrulanarak veritabanına yazılabilecek etkinlik alanları."""

    baslik: str
    aciklama: str
    baslangic_zamani: str
    bitis_zamani: str
    konum: str
    kontenjan: int
    kategori_id: int
    kulup_id: int | None


def _erisim_yanitini_uret(
    sorumlu: bool,
    baglanti: sqlite3.Connection | None = None,
) -> tuple[Response | None, int | None]:
    """Yönetici veya genel sorumlu erişimini güncel kullanıcıdan denetler."""
    kullanici = guncel_kullanici(baglanti)
    yanit = erisim_kontrolu(
        kullanici,
        roller=() if sorumlu else ("yonetici",),
        sorumlu=sorumlu,
    )
    kimlik = None if kullanici is None else int(kullanici["id"])
    return yanit, kimlik


def _form_kaynaklarini_oku() -> tuple[list[sqlite3.Row], list[sqlite3.Row]]:
    """Form seçenekleri için kategorileri ve kulüpleri ada göre sıralar."""
    with veritabani_baglantisi(current_app.config["VERITABANI"]) as baglanti:
        kategoriler = baglanti.execute(
            "SELECT id, ad FROM kategoriler ORDER BY ad"
        ).fetchall()
        kulupler = baglanti.execute(
            "SELECT id, ad FROM kulupler ORDER BY ad"
        ).fetchall()
    return kategoriler, kulupler


def _formu_goster(
    sorumlu: bool,
    form: dict[str, str] | None = None,
    hata: str | None = None,
) -> str | Response:
    """Etkinlik formunu yetki denetimi ve güncel seçeneklerle gösterir."""
    yanit, _ = _erisim_yanitini_uret(sorumlu)
    if yanit is not None:
        return yanit
    kategoriler, kulupler = _form_kaynaklarini_oku()
    bos_form = {
        "baslik": "",
        "aciklama": "",
        "baslangic_zamani": "",
        "bitis_zamani": "",
        "konum": "",
        "kontenjan": "",
        "kategori_id": "",
        "kulup_id": "",
    }
    if form is not None:
        bos_form.update(form)
    return render_template(
        "etkinlik/form.html",
        form=bos_form,
        hata=hata,
        kategoriler=kategoriler,
        kulupler=kulupler,
        sorumlu=sorumlu,
        form_eylemi=(
            url_for("etkinlik.sorumlu_yeni")
            if sorumlu
            else url_for("etkinlik.yonetici_ekle")
        ),
    )


def _pozitif_tamsayi_oku(deger: str, alan: str) -> int:
    """Pozitif ve SQLite kimlik sınırına sığan tam sayıyı ayrıştırır."""
    if len(deger) > 19 or re.fullmatch(r"[0-9]+", deger) is None:
        raise ValueError(f"{alan} pozitif bir tam sayı olmalıdır.")
    sonuc = int(deger)
    if not 0 < sonuc <= 2**63 - 1:
        raise ValueError(f"{alan} pozitif bir tam sayı olmalıdır.")
    return sonuc


def _yerel_saati_oku(deger: str, alan: str) -> datetime:
    """HTML yerel tarih-saat alanını Türkiye saatinden UTC'ye dönüştürür."""
    if re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}", deger) is None:
        raise ValueError(f"{alan} geçerli bir tarih ve saat olmalıdır.")
    try:
        yerel_zaman = datetime.strptime(deger, "%Y-%m-%dT%H:%M")
        return turkiye_saatini_utcye(yerel_zaman)
    except ValueError:
        raise ValueError(f"{alan} geçerli bir tarih ve saat olmalıdır.") from None


def _etkinlik_verisini_dogrula(form: dict[str, str]) -> EtkinlikVerisi:
    """Kullanıcı girdisini doğrular ve UTC veritabanı değerleri üretir."""
    metin_alanlari = ("baslik", "aciklama", "konum")
    for alan in metin_alanlari:
        if not form.get(alan, "").strip():
            raise ValueError("Başlık, açıklama ve konum boş bırakılamaz.")

    kategori_id = _pozitif_tamsayi_oku(form.get("kategori_id", ""), "Kategori")
    kontenjan = _pozitif_tamsayi_oku(form.get("kontenjan", ""), "Kontenjan")
    kulup_metni = form.get("kulup_id", "").strip()
    kulup_id = None if not kulup_metni else _pozitif_tamsayi_oku(kulup_metni, "Kulüp")
    baslangic = _yerel_saati_oku(form.get("baslangic_zamani", ""), "Başlangıç zamanı")
    bitis = _yerel_saati_oku(form.get("bitis_zamani", ""), "Bitiş zamanı")
    if not zaman_araligi_gecerli(baslangic, bitis):
        raise ValueError("Bitiş zamanı başlangıçtan sonra olmalıdır.")

    return {
        "baslik": form["baslik"].strip(),
        "aciklama": form["aciklama"].strip(),
        "baslangic_zamani": veritabani_metnine(baslangic),
        "bitis_zamani": veritabani_metnine(bitis),
        "konum": form["konum"].strip(),
        "kontenjan": kontenjan,
        "kategori_id": kategori_id,
        "kulup_id": kulup_id,
    }


def _iliski_kayitlarini_dogrula(
    baglanti: sqlite3.Connection,
    veri: EtkinlikVerisi,
) -> None:
    """Seçilen kategori ve varsa kulübün hâlâ mevcut olduğunu doğrular."""
    kategori = baglanti.execute(
        "SELECT 1 FROM kategoriler WHERE id = ?",
        (veri["kategori_id"],),
    ).fetchone()
    if kategori is None:
        raise ValueError("Seçilen kategori bulunamadı.")
    if veri["kulup_id"] is not None:
        kulup = baglanti.execute(
            "SELECT 1 FROM kulupler WHERE id = ?",
            (veri["kulup_id"],),
        ).fetchone()
        if kulup is None:
            raise ValueError("Seçilen kulüp bulunamadı.")


def _etkinlik_kaydini_yap(
    veri: EtkinlikVerisi,
    sorumlu: bool,
) -> Response | None:
    """Etkinlik ve gerekiyorsa sorumlu öz atamasını aynı transactionda yazar."""
    with veritabani_baglantisi(current_app.config["VERITABANI"]) as baglanti:
        baglanti.execute("BEGIN IMMEDIATE")
        yanit, kullanici_id = _erisim_yanitini_uret(sorumlu, baglanti)
        if yanit is not None:
            return yanit
        if kullanici_id is None:
            return redirect(url_for("kullanici.giris_kayit"))
        _iliski_kayitlarini_dogrula(baglanti, veri)
        imlec = baglanti.execute(
            """
            INSERT INTO etkinlikler (
                baslik, aciklama, baslangic_zamani, bitis_zamani, konum,
                kontenjan, kategori_id, kulup_id, olusturan_id, durum,
                olusturma_tarihi
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 'taslak', ?)
            """,
            (
                veri["baslik"],
                veri["aciklama"],
                veri["baslangic_zamani"],
                veri["bitis_zamani"],
                veri["konum"],
                veri["kontenjan"],
                veri["kategori_id"],
                veri["kulup_id"],
                kullanici_id,
                veritabani_metnine(utc_simdi()),
            ),
        )
        etkinlik_id = imlec.lastrowid
        if etkinlik_id is None:
            raise RuntimeError("Etkinlik kimliği oluşturulamadı.")
        if sorumlu:
            baglanti.execute(
                """
                INSERT INTO etkinlik_sorumlulari (
                    etkinlik_id, kullanici_id, atayan_id, atanma_tarihi
                ) VALUES (?, ?, ?, ?)
                """,
                (
                    etkinlik_id,
                    kullanici_id,
                    kullanici_id,
                    veritabani_metnine(utc_simdi()),
                ),
            )
    return None


def _form_hatasini_goster(
    sorumlu: bool,
    form: dict[str, str],
    hata: str,
) -> Response | tuple[str, int]:
    """Geçersiz formu yalnızca yetkili kullanıcıya gösterir."""
    sayfa = _formu_goster(sorumlu, form, hata)
    if isinstance(sayfa, Response):
        return sayfa
    return sayfa, 400


def _etkinlik_olustur(sorumlu: bool) -> Response | tuple[str, int]:
    """Yetkili hesabın etkinliğini ve gerekiyorsa öz atamasını birlikte ekler."""
    form = request.form.to_dict()
    try:
        veri = _etkinlik_verisini_dogrula(form)
        yanit = _etkinlik_kaydini_yap(veri, sorumlu)
    except ValueError as hata:
        return _form_hatasini_goster(sorumlu, form, str(hata))
    if yanit is not None:
        return yanit

    flash("Etkinlik taslak olarak oluşturuldu.", "basari")
    hedef = "etkinlik.sorumlu_panel" if sorumlu else "etkinlik.yonetici_liste"
    return redirect(url_for(hedef))


@etkinlik.get("/sorumlu")
def sorumlu_panel() -> str | Response:
    """Genel yetkili öğrencinin kendisine atanmış etkinlikleri görmesini sağlar."""
    yanit, kullanici_id = _erisim_yanitini_uret(sorumlu=True)
    if yanit is not None:
        return yanit
    if kullanici_id is None:
        return redirect(url_for("kullanici.giris_kayit"))
    with veritabani_baglantisi(current_app.config["VERITABANI"]) as baglanti:
        etkinlikler = baglanti.execute(
            """
            SELECT e.id, e.baslik, e.baslangic_zamani, e.bitis_zamani,
                   e.durum, k.ad AS kategori_adi, kul.ad AS kulup_adi
            FROM etkinlik_sorumlulari AS es
            JOIN etkinlikler AS e ON e.id = es.etkinlik_id
            JOIN kategoriler AS k ON k.id = e.kategori_id
            LEFT JOIN kulupler AS kul ON kul.id = e.kulup_id
            WHERE es.kullanici_id = ?
            ORDER BY e.baslangic_zamani DESC, e.id DESC
            """,
            (kullanici_id,),
        ).fetchall()
    return render_template("sorumlu/panel.html", etkinlikler=etkinlikler)


@etkinlik.get("/sorumlu/etkinlikler/yeni")
def sorumlu_yeni() -> str | Response:
    """Genel yetkili öğrenci için etkinlik oluşturma formunu gösterir."""
    return _formu_goster(sorumlu=True)


@etkinlik.post("/sorumlu/etkinlikler/yeni")
def sorumlu_yeni_kaydet() -> Response | tuple[str, int]:
    """Genel yetkili öğrencinin etkinliğini öz atamayla birlikte oluşturur."""
    return _etkinlik_olustur(sorumlu=True)


@etkinlik.get("/yonetici/etkinlikler")
def yonetici_liste() -> str | Response:
    """Yöneticinin etkinlikleri ve kulüp ilişkilerini görüntülemesini sağlar."""
    yanit, _ = _erisim_yanitini_uret(sorumlu=False)
    if yanit is not None:
        return yanit
    with veritabani_baglantisi(current_app.config["VERITABANI"]) as baglanti:
        etkinlikler = baglanti.execute(
            """
            SELECT e.id, e.baslik, e.baslangic_zamani, e.bitis_zamani,
                   e.durum, k.ad AS kategori_adi, kul.ad AS kulup_adi,
                   u.ad_soyad AS olusturan_adi
            FROM etkinlikler AS e
            JOIN kategoriler AS k ON k.id = e.kategori_id
            LEFT JOIN kulupler AS kul ON kul.id = e.kulup_id
            JOIN kullanicilar AS u ON u.id = e.olusturan_id
            ORDER BY e.olusturma_tarihi DESC, e.id DESC
            """
        ).fetchall()
    return render_template("yonetici/etkinlikler.html", etkinlikler=etkinlikler)


@etkinlik.get("/yonetici/etkinlikler/ekle")
def yonetici_ekle() -> str | Response:
    """Yönetici etkinlik oluşturma formunu gösterir."""
    return _formu_goster(sorumlu=False)


@etkinlik.post("/yonetici/etkinlikler/ekle")
def yonetici_ekle_kaydet() -> Response | tuple[str, int]:
    """Yöneticinin etkinliği taslak olarak oluşturmasını sağlar."""
    return _etkinlik_olustur(sorumlu=False)
