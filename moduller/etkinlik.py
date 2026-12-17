"""Etkinlik oluşturma ve görevli panelleri."""

import re
import sqlite3
from datetime import datetime
from typing import TypedDict

from flask import (
    Blueprint,
    abort,
    current_app,
    flash,
    redirect,
    render_template,
    request,
    url_for,
)
from werkzeug.wrappers import Response

from guvenlik import erisim_kontrolu, guncel_kullanici
from moduller.etkinlik_kurallari import kontenjani_dogrula
from veritabani import veritabani_baglantisi
from zaman import (
    turkiye_saatini_utcye,
    utc_simdi,
    utc_zamanini_turkiyeye,
    veritabani_metninden,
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
    etkinlik_id: int | None = None,
    oneri_id: int | None = None,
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
        duzenleme=etkinlik_id is not None,
        yonetici_duzenleme=etkinlik_id is not None and not sorumlu,
        oneri_id=oneri_id,
        form_eylemi=(
            url_for("etkinlik.sorumlu_oneriden_olustur_kaydet", oneri_id=oneri_id)
            if oneri_id is not None
            else url_for("etkinlik.yonetici_duzenle_kaydet", etkinlik_id=etkinlik_id)
            if etkinlik_id is not None and not sorumlu
            else url_for("etkinlik.sorumlu_duzenle_kaydet", etkinlik_id=etkinlik_id)
            if etkinlik_id is not None
            else url_for("etkinlik.sorumlu_yeni")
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
        etkinlik_kaydini_ekle(baglanti, veri, kullanici_id, sorumlu=sorumlu)
    return None


def etkinlik_kaydini_ekle(
    baglanti: sqlite3.Connection,
    veri: EtkinlikVerisi,
    kullanici_id: int,
    *,
    sorumlu: bool,
    durum: str = "taslak",
) -> int:
    """Etkinliği ve gerekiyorsa öz atamayı çağıranın transaction'ında ekler."""
    _iliski_kayitlarini_dogrula(baglanti, veri)
    imlec = baglanti.execute(
        """
        INSERT INTO etkinlikler (
            baslik, aciklama, baslangic_zamani, bitis_zamani, konum,
            kontenjan, kategori_id, kulup_id, olusturan_id, durum,
            olusturma_tarihi
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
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
            durum,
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
    return etkinlik_id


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
                   e.durum, k.ad AS kategori_adi, kul.ad AS kulup_adi, e.kontenjan,
                   (SELECT COUNT(*) FROM katilim_basvurulari AS b
                    WHERE b.etkinlik_id = e.id AND b.durum = 'onaylandi')
                    AS katilimci_sayisi
            FROM etkinlik_sorumlulari AS es
            JOIN etkinlikler AS e ON e.id = es.etkinlik_id
            JOIN kategoriler AS k ON k.id = e.kategori_id
            LEFT JOIN kulupler AS kul ON kul.id = e.kulup_id
            WHERE es.kullanici_id = ?
            ORDER BY e.baslangic_zamani DESC, e.id DESC
            """,
            (kullanici_id,),
        ).fetchall()
        geri_bildirimler = baglanti.execute(
            """
            SELECT gb.etkinlik_id, gb.mesaj, gb.karar, gb.tarih
            FROM etkinlik_geri_bildirimleri AS gb
            JOIN etkinlik_sorumlulari AS es ON es.etkinlik_id = gb.etkinlik_id
            WHERE es.kullanici_id = ? AND gb.degisim_talebi_id IS NULL
            ORDER BY gb.id DESC
            """,
            (kullanici_id,),
        ).fetchall()
        degisim_talepleri = baglanti.execute(
            """
            SELECT dt.id, dt.etkinlik_id, dt.durum, dt.yeni_baslik,
                   gb.mesaj
            FROM etkinlik_degisim_talepleri AS dt
            JOIN etkinlik_sorumlulari AS es ON es.etkinlik_id = dt.etkinlik_id
            LEFT JOIN etkinlik_geri_bildirimleri AS gb ON gb.id = (
                SELECT MAX(id) FROM etkinlik_geri_bildirimleri
                WHERE degisim_talebi_id = dt.id
            )
            WHERE es.kullanici_id = ?
            ORDER BY dt.id DESC
            """,
            (kullanici_id,),
        ).fetchall()
        oneriler = baglanti.execute(
            """
            SELECT o.id, o.baslik, o.aciklama, k.ad AS kategori_adi
            FROM etkinlik_onerileri AS o
            JOIN kategoriler AS k ON k.id = o.kategori_id
            WHERE o.durum = 'kabul_edildi' AND o.etkinlik_id IS NULL
            ORDER BY o.olusturma_tarihi, o.id
            """
        ).fetchall()
    return render_template(
        "sorumlu/panel.html",
        etkinlikler=etkinlikler,
        geri_bildirimler=geri_bildirimler,
        degisim_talepleri=degisim_talepleri,
        oneriler=oneriler,
    )


@etkinlik.get("/sorumlu/etkinlikler/yeni")
def sorumlu_yeni() -> str | Response:
    """Genel yetkili öğrenci için etkinlik oluşturma formunu gösterir."""
    return _formu_goster(sorumlu=True)


@etkinlik.post("/sorumlu/etkinlikler/yeni")
def sorumlu_yeni_kaydet() -> Response | tuple[str, int]:
    """Genel yetkili öğrencinin etkinliğini öz atamayla birlikte oluşturur."""
    return _etkinlik_olustur(sorumlu=True)


def _donusturulebilir_oneriyi_oku(
    baglanti: sqlite3.Connection, oneri_id: int
) -> tuple[Response | None, sqlite3.Row | None, int | None]:
    """Güncel yetkiyi ve önerinin kabul edilip henüz dönüştürülmediğini denetler."""
    yanit, kullanici_id = _erisim_yanitini_uret(True, baglanti)
    if yanit is not None:
        return yanit, None, None
    if kullanici_id is None:
        abort(403)
    oneri: sqlite3.Row | None = baglanti.execute(
        "SELECT * FROM etkinlik_onerileri WHERE id = ?", (str(oneri_id),)
    ).fetchone()
    if oneri is None:
        abort(404)
    if oneri["durum"] != "kabul_edildi" or oneri["etkinlik_id"] is not None:
        abort(409)
    return None, oneri, kullanici_id


@etkinlik.get("/sorumlu/oneriler/<int:oneri_id>/etkinlik-olustur")
def sorumlu_oneriden_olustur(oneri_id: int) -> str | Response:
    """Kabul edilmiş önerinin bilgileriyle etkinlik formunu açar."""
    with veritabani_baglantisi(current_app.config["VERITABANI"]) as baglanti:
        yanit, oneri, _ = _donusturulebilir_oneriyi_oku(baglanti, oneri_id)
        if yanit is not None:
            return yanit
        if oneri is None:
            abort(404)
        form = {
            "baslik": str(oneri["baslik"]),
            "aciklama": str(oneri["aciklama"]),
            "kategori_id": str(oneri["kategori_id"]),
        }
    return _formu_goster(True, form, oneri_id=oneri_id)


def _oneri_baglantisini_kaydet(
    baglanti: sqlite3.Connection, oneri_id: int, etkinlik_id: int
) -> None:
    """Öneriyi yalnızca henüz dönüştürülmemişse etkinliğe bağlar."""
    baglanan = baglanti.execute(
        """
        UPDATE etkinlik_onerileri SET etkinlik_id = ?
        WHERE id = ? AND durum = 'kabul_edildi' AND etkinlik_id IS NULL
        """,
        (etkinlik_id, oneri_id),
    ).rowcount
    if baglanan != 1:
        abort(409)


@etkinlik.post("/sorumlu/oneriler/<int:oneri_id>/etkinlik-olustur")
def sorumlu_oneriden_olustur_kaydet(oneri_id: int) -> Response | tuple[str, int]:
    """Öneriyi bir kez, etkinlik ve öz atamayla birlikte onaya gönderir."""
    form = request.form.to_dict()
    try:
        with veritabani_baglantisi(current_app.config["VERITABANI"]) as baglanti:
            baglanti.execute("BEGIN IMMEDIATE")
            yanit, _, kullanici_id = _donusturulebilir_oneriyi_oku(baglanti, oneri_id)
            if yanit is not None:
                return yanit
            if kullanici_id is None:
                abort(403)
            veri = _etkinlik_verisini_dogrula(form)
            etkinlik_id = etkinlik_kaydini_ekle(
                baglanti, veri, kullanici_id, sorumlu=True, durum="onay_bekliyor"
            )
            _oneri_baglantisini_kaydet(baglanti, oneri_id, etkinlik_id)
    except ValueError as hata:
        sayfa = _formu_goster(True, form, str(hata), oneri_id=oneri_id)
        if isinstance(sayfa, Response):
            return sayfa
        return sayfa, 400
    flash("Öneri etkinliğe dönüştürüldü ve yönetici onayına gönderildi.", "basari")
    return redirect(url_for("etkinlik.sorumlu_panel"))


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
                   u.ad_soyad AS olusturan_adi, e.kontenjan, e.iptal_gerekcesi,
                   (SELECT COUNT(*) FROM katilim_basvurulari AS b
                    WHERE b.etkinlik_id = e.id AND b.durum = 'onaylandi')
                    AS katilimci_sayisi
            FROM etkinlikler AS e
            JOIN kategoriler AS k ON k.id = e.kategori_id
            LEFT JOIN kulupler AS kul ON kul.id = e.kulup_id
            JOIN kullanicilar AS u ON u.id = e.olusturan_id
            ORDER BY e.olusturma_tarihi DESC, e.id DESC
            """
        ).fetchall()
        sorumlular = baglanti.execute(
            """
            SELECT id, ad_soyad FROM kullanicilar
            WHERE rol = 'ogrenci' AND sorumlu_yetkisi = 1
            ORDER BY ad_soyad, id
            """
        ).fetchall()
        atamalar = baglanti.execute(
            """
            SELECT es.etkinlik_id, es.kullanici_id, u.ad_soyad, u.sorumlu_yetkisi
            FROM etkinlik_sorumlulari AS es
            JOIN kullanicilar AS u ON u.id = es.kullanici_id
            ORDER BY u.ad_soyad, u.id
            """
        ).fetchall()
        degisim_talepleri = baglanti.execute(
            """
            SELECT dt.*, e.baslik AS etkinlik_basligi, u.ad_soyad AS talep_eden_adi,
                   k.ad AS kategori_adi, kul.ad AS kulup_adi
            FROM etkinlik_degisim_talepleri AS dt
            JOIN etkinlikler AS e ON e.id = dt.etkinlik_id
            JOIN kullanicilar AS u ON u.id = dt.talep_eden_id
            JOIN kategoriler AS k ON k.id = dt.yeni_kategori_id
            LEFT JOIN kulupler AS kul ON kul.id = dt.yeni_kulup_id
            ORDER BY dt.id DESC
            """
        ).fetchall()
    etkinlige_gore_atamalar: dict[int, list[sqlite3.Row]] = {}
    for atama in atamalar:
        etkinlige_gore_atamalar.setdefault(atama["etkinlik_id"], []).append(atama)
    return render_template(
        "yonetici/etkinlikler.html",
        etkinlikler=etkinlikler,
        sorumlular=sorumlular,
        atamalar=etkinlige_gore_atamalar,
        degisim_talepleri=degisim_talepleri,
        simdi=veritabani_metnine(utc_simdi()),
    )


@etkinlik.get("/yonetici/etkinlikler/ekle")
def yonetici_ekle() -> str | Response:
    """Yönetici etkinlik oluşturma formunu gösterir."""
    return _formu_goster(sorumlu=False)


@etkinlik.post("/yonetici/etkinlikler/ekle")
def yonetici_ekle_kaydet() -> Response | tuple[str, int]:
    """Yöneticinin etkinliği taslak olarak oluşturmasını sağlar."""
    return _etkinlik_olustur(sorumlu=False)


@etkinlik.post("/yonetici/etkinlikler/<int:etkinlik_id>/sorumlu-ata")
def yonetici_sorumlu_ata(etkinlik_id: int) -> Response:
    """Yöneticinin genel yetkili öğrenciyi etkinliğe atamasını sağlar."""
    return _sorumlu_atamasini_degistir(etkinlik_id, ekle=True)


@etkinlik.post("/yonetici/etkinlikler/<int:etkinlik_id>/sorumlu-kaldir")
def yonetici_sorumlu_kaldir(etkinlik_id: int) -> Response:
    """Yöneticinin etkinliğe ait sorumlu atamasını kaldırmasını sağlar."""
    return _sorumlu_atamasini_degistir(etkinlik_id, ekle=False)


def _sorumlu_atamasini_degistir(etkinlik_id: int, *, ekle: bool) -> Response:
    """Güncel yönetici ve hedef kayıtları yazma kilidi altında doğrular."""
    with veritabani_baglantisi(current_app.config["VERITABANI"]) as baglanti:
        baglanti.execute("BEGIN IMMEDIATE")
        kullanici = guncel_kullanici(baglanti)
        if kullanici is None:
            return redirect(url_for("kullanici.giris_kayit"))
        erisim_kontrolu(kullanici, roller=("yonetici",))
        kullanici_id, hedef = _atama_hedefini_oku(baglanti, etkinlik_id)
        if ekle:
            mesaj = _sorumlu_atamasi_ekle(
                baglanti, etkinlik_id, kullanici_id, kullanici["id"], hedef
            )
        else:
            silinen = baglanti.execute(
                """
                DELETE FROM etkinlik_sorumlulari
                WHERE etkinlik_id = ? AND kullanici_id = ?
                """,
                (etkinlik_id, kullanici_id),
            ).rowcount
            mesaj = (
                "Sorumlu ataması kaldırıldı."
                if silinen
                else "Bu kullanıcı etkinliğe atanmadı."
            )
    flash(mesaj, "basari" if ekle else "bilgi")
    return redirect(url_for("etkinlik.yonetici_liste"))


def _atama_hedefini_oku(
    baglanti: sqlite3.Connection, etkinlik_id: int
) -> tuple[int, sqlite3.Row]:
    """Etkinliğin ve formdaki kullanıcının varlığını doğrular."""
    try:
        kullanici_id = _pozitif_tamsayi_oku(
            request.form.get("kullanici_id", ""), "Kullanıcı"
        )
    except ValueError:
        abort(400)
    if not 0 < etkinlik_id <= 2**63 - 1:
        abort(404)
    etkinlik = baglanti.execute(
        "SELECT id FROM etkinlikler WHERE id = ?", (etkinlik_id,)
    ).fetchone()
    if etkinlik is None:
        abort(404)
    hedef: sqlite3.Row | None = baglanti.execute(
        "SELECT rol, sorumlu_yetkisi FROM kullanicilar WHERE id = ?", (kullanici_id,)
    ).fetchone()
    if hedef is None:
        abort(404)
    return kullanici_id, hedef


def _sorumlu_atamasi_ekle(
    baglanti: sqlite3.Connection,
    etkinlik_id: int,
    kullanici_id: int,
    atayan_id: int,
    hedef: sqlite3.Row,
) -> str:
    """Genel yetkili öğrenciyi yinelenen kayıt oluşturmadan atar."""
    if hedef["rol"] != "ogrenci" or hedef["sorumlu_yetkisi"] != 1:
        abort(400)
    eklenen = baglanti.execute(
        """
        INSERT INTO etkinlik_sorumlulari
            (etkinlik_id, kullanici_id, atayan_id, atanma_tarihi)
        VALUES (?, ?, ?, ?)
        ON CONFLICT(etkinlik_id, kullanici_id) DO NOTHING
        """,
        (etkinlik_id, kullanici_id, atayan_id, veritabani_metnine(utc_simdi())),
    ).rowcount
    return (
        "Sorumlu etkinliğe atandı."
        if eklenen
        else "Bu kullanıcı etkinliğe zaten atanmış."
    )


def _atanan_etkinligi_oku(
    baglanti: sqlite3.Connection, etkinlik_id: int, kullanici_id: int
) -> sqlite3.Row:
    """Etkinliği ve kullanıcının o etkinliğe atanmış olmasını doğrular."""
    if not 0 < etkinlik_id <= 2**63 - 1:
        abort(404)
    etkinlik: sqlite3.Row | None = baglanti.execute(
        "SELECT * FROM etkinlikler WHERE id = ?", (etkinlik_id,)
    ).fetchone()
    if etkinlik is None:
        abort(404)
    atama = baglanti.execute(
        "SELECT 1 FROM etkinlik_sorumlulari WHERE etkinlik_id = ? AND kullanici_id = ?",
        (etkinlik_id, kullanici_id),
    ).fetchone()
    if atama is None:
        abort(403)
    return etkinlik


@etkinlik.post("/sorumlu/etkinlikler/<int:etkinlik_id>/onaya-gonder")
def sorumlu_onaya_gonder(etkinlik_id: int) -> Response:
    """Atanmış sorumlunun taslak veya düzeltilen etkinliğini onaya gönderir."""
    with veritabani_baglantisi(current_app.config["VERITABANI"]) as baglanti:
        baglanti.execute("BEGIN IMMEDIATE")
        yanit, kullanici_id = _erisim_yanitini_uret(True, baglanti)
        if yanit is not None:
            return yanit
        if kullanici_id is None:
            abort(403)
        etkinlik = _atanan_etkinligi_oku(baglanti, etkinlik_id, kullanici_id)
        if etkinlik["durum"] not in ("taslak", "reddedildi", "duzeltme_bekliyor"):
            abort(409)
        baglanti.execute(
            "UPDATE etkinlikler SET durum = 'onay_bekliyor', "
            "inceleyen_id = NULL, inceleme_tarihi = NULL WHERE id = ?",
            (etkinlik_id,),
        )
    flash("Etkinlik yönetici onayına gönderildi.", "basari")
    return redirect(url_for("etkinlik.sorumlu_panel"))


def _bekleyen_etkinligi_dogrula(baglanti: sqlite3.Connection, etkinlik_id: int) -> None:
    """Karar verilecek etkinliğin varlığını ve bekleme durumunu doğrular."""
    if not 0 < etkinlik_id <= 2**63 - 1:
        abort(404)
    etkinlik = baglanti.execute(
        "SELECT durum FROM etkinlikler WHERE id = ?", (etkinlik_id,)
    ).fetchone()
    if etkinlik is None:
        abort(404)
    if etkinlik["durum"] != "onay_bekliyor":
        abort(409)


def _etkinlik_karari_ver(etkinlik_id: int, karar: str, durum: str) -> Response:
    """Bekleyen etkinliğin kararını ve geri bildirimini birlikte kaydeder."""
    with veritabani_baglantisi(current_app.config["VERITABANI"]) as baglanti:
        baglanti.execute("BEGIN IMMEDIATE")
        yanit, yonetici_id = _erisim_yanitini_uret(False, baglanti)
        if yanit is not None:
            return yanit
        if yonetici_id is None:
            abort(403)
        _bekleyen_etkinligi_dogrula(baglanti, etkinlik_id)
        mesaj = request.form.get("mesaj", "").strip()
        if not mesaj:
            abort(400)
        tarih = veritabani_metnine(utc_simdi())
        baglanti.execute(
            "UPDATE etkinlikler SET durum = ?, inceleyen_id = ?, "
            "inceleme_tarihi = ? WHERE id = ?",
            (durum, yonetici_id, tarih, etkinlik_id),
        )
        baglanti.execute(
            "INSERT INTO etkinlik_geri_bildirimleri "
            "(etkinlik_id, yonetici_id, mesaj, karar, tarih) VALUES (?, ?, ?, ?, ?)",
            (etkinlik_id, yonetici_id, mesaj, karar, tarih),
        )
    flash("Etkinlik kararı ve geri bildirim kaydedildi.", "basari")
    return redirect(url_for("etkinlik.yonetici_liste"))


@etkinlik.post("/yonetici/etkinlikler/<int:etkinlik_id>/onayla")
def yonetici_onayla(etkinlik_id: int) -> Response:
    """Onay bekleyen etkinliği yayımlar."""
    return _etkinlik_karari_ver(etkinlik_id, "onay", "onaylandi")


@etkinlik.post("/yonetici/etkinlikler/<int:etkinlik_id>/reddet")
def yonetici_reddet(etkinlik_id: int) -> Response:
    """Onay bekleyen etkinliği gerekçesiyle reddeder."""
    return _etkinlik_karari_ver(etkinlik_id, "ret", "reddedildi")


@etkinlik.post("/yonetici/etkinlikler/<int:etkinlik_id>/duzeltme-iste")
def yonetici_duzeltme_iste(etkinlik_id: int) -> Response:
    """Onay bekleyen etkinlik için düzeltme ve geri bildirim ister."""
    return _etkinlik_karari_ver(etkinlik_id, "duzeltme", "duzeltme_bekliyor")


def _duzenlenebilir_etkinligi_oku(
    baglanti: sqlite3.Connection, etkinlik_id: int
) -> tuple[Response | None, sqlite3.Row | None]:
    """Sorumlunun güncel yetkisini, atamasını ve düzenleme durumunu denetler."""
    yanit, kullanici_id = _erisim_yanitini_uret(True, baglanti)
    if yanit is not None:
        return yanit, None
    if kullanici_id is None:
        abort(403)
    etkinlik = _atanan_etkinligi_oku(baglanti, etkinlik_id, kullanici_id)
    if etkinlik["durum"] not in ("taslak", "reddedildi", "duzeltme_bekliyor"):
        abort(409)
    return None, etkinlik


def _etkinligi_forma_cevir(etkinlik: sqlite3.Row) -> dict[str, str]:
    """Kayıtlı UTC zamanlarını Türkiye saatindeki form alanlarına dönüştürür."""
    form = {
        alan: str(etkinlik[alan])
        for alan in ("baslik", "aciklama", "konum", "kontenjan", "kategori_id")
    }
    form["kulup_id"] = "" if etkinlik["kulup_id"] is None else str(etkinlik["kulup_id"])
    for alan in ("baslangic_zamani", "bitis_zamani"):
        yerel = utc_zamanini_turkiyeye(veritabani_metninden(etkinlik[alan]))
        form[alan] = yerel.strftime("%Y-%m-%dT%H:%M")
    return form


@etkinlik.get("/sorumlu/etkinlikler/<int:etkinlik_id>/duzenle")
def sorumlu_duzenle(etkinlik_id: int) -> str | Response:
    """Atanmış etkinliğin düzenlenebilir formunu gösterir."""
    with veritabani_baglantisi(current_app.config["VERITABANI"]) as baglanti:
        yanit, etkinlik = _duzenlenebilir_etkinligi_oku(baglanti, etkinlik_id)
        if yanit is not None:
            return yanit
        if etkinlik is None:
            abort(404)
        form = _etkinligi_forma_cevir(etkinlik)
    return _formu_goster(True, form, etkinlik_id=etkinlik_id)


@etkinlik.post("/sorumlu/etkinlikler/<int:etkinlik_id>/duzenle")
def sorumlu_duzenle_kaydet(etkinlik_id: int) -> Response | tuple[str, int]:
    """Taslak veya geri dönen etkinliği günceller ve yeniden gönderime hazırlar."""
    form = request.form.to_dict()
    try:
        with veritabani_baglantisi(current_app.config["VERITABANI"]) as baglanti:
            baglanti.execute("BEGIN IMMEDIATE")
            yanit, _ = _duzenlenebilir_etkinligi_oku(baglanti, etkinlik_id)
            if yanit is not None:
                return yanit
            veri = _etkinlik_verisini_dogrula(form)
            _etkinligi_guncelle(baglanti, etkinlik_id, veri)
    except ValueError as hata:
        sayfa = _formu_goster(True, form, str(hata), etkinlik_id)
        if isinstance(sayfa, Response):
            return sayfa
        return sayfa, 400
    flash("Etkinlik bilgileri güncellendi.", "basari")
    return redirect(url_for("etkinlik.sorumlu_panel"))


def _etkinligi_guncelle(
    baglanti: sqlite3.Connection, etkinlik_id: int, veri: EtkinlikVerisi
) -> None:
    """İlişkileri ve kontenjanı doğrulayıp etkinlik alanlarını günceller."""
    _iliski_kayitlarini_dogrula(baglanti, veri)
    kontenjani_dogrula(baglanti, etkinlik_id, veri["kontenjan"])
    baglanti.execute(
        """
        UPDATE etkinlikler SET baslik = ?, aciklama = ?,
            baslangic_zamani = ?, bitis_zamani = ?, konum = ?,
            kontenjan = ?, kategori_id = ?, kulup_id = ?
        WHERE id = ?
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
            etkinlik_id,
        ),
    )


def _yonetici_duzenlenebilir_etkinligi_oku(
    baglanti: sqlite3.Connection, etkinlik_id: int
) -> tuple[Response | None, sqlite3.Row | None]:
    """Yönetici yetkisini ve etkinliğin doğrudan düzenlenebilirliğini denetler."""
    yanit, _ = _erisim_yanitini_uret(False, baglanti)
    if yanit is not None:
        return yanit, None
    if not 0 < etkinlik_id <= 2**63 - 1:
        abort(404)
    etkinlik = baglanti.execute(
        "SELECT * FROM etkinlikler WHERE id = ?", (etkinlik_id,)
    ).fetchone()
    if etkinlik is None:
        abort(404)
    if etkinlik["durum"] not in (
        "taslak",
        "onay_bekliyor",
        "reddedildi",
        "duzeltme_bekliyor",
    ):
        abort(409)
    return None, etkinlik


@etkinlik.get("/yonetici/etkinlikler/<int:etkinlik_id>/duzenle")
def yonetici_duzenle(etkinlik_id: int) -> str | Response:
    """Yayımlanmamış etkinliğin yönetici düzenleme formunu gösterir."""
    with veritabani_baglantisi(current_app.config["VERITABANI"]) as baglanti:
        yanit, etkinlik = _yonetici_duzenlenebilir_etkinligi_oku(baglanti, etkinlik_id)
        if yanit is not None:
            return yanit
        if etkinlik is None:
            abort(404)
        form = _etkinligi_forma_cevir(etkinlik)
    return _formu_goster(False, form, etkinlik_id=etkinlik_id)


@etkinlik.post("/yonetici/etkinlikler/<int:etkinlik_id>/duzenle")
def yonetici_duzenle_kaydet(etkinlik_id: int) -> Response | tuple[str, int]:
    """Yayımlanmamış etkinliği doğrulayıp yönetici adına günceller."""
    form = request.form.to_dict()
    try:
        with veritabani_baglantisi(current_app.config["VERITABANI"]) as baglanti:
            baglanti.execute("BEGIN IMMEDIATE")
            yanit, _ = _yonetici_duzenlenebilir_etkinligi_oku(baglanti, etkinlik_id)
            if yanit is not None:
                return yanit
            veri = _etkinlik_verisini_dogrula(form)
            _etkinligi_guncelle(baglanti, etkinlik_id, veri)
    except ValueError as hata:
        sayfa = _formu_goster(False, form, str(hata), etkinlik_id)
        if isinstance(sayfa, Response):
            return sayfa
        return sayfa, 400
    flash("Etkinlik bilgileri güncellendi.", "basari")
    return redirect(url_for("etkinlik.yonetici_liste"))
