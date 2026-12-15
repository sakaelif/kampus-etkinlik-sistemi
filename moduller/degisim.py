"""Yayımlanmış etkinliklerin değişiklik talepleri ve yönetici kararları."""

import sqlite3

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

from moduller.etkinlik import (
    EtkinlikVerisi,
    _atanan_etkinligi_oku,
    _erisim_yanitini_uret,
    _etkinligi_forma_cevir,
    _etkinlik_verisini_dogrula,
    _form_kaynaklarini_oku,
    _iliski_kayitlarini_dogrula,
)
from veritabani import veritabani_baglantisi
from zaman import utc_simdi, veritabani_metnine

degisim = Blueprint("degisim", __name__)


def _talebi_oku(baglanti: sqlite3.Connection, talep_id: int) -> sqlite3.Row:
    """Değişiklik talebini kimliğiyle bulur."""
    if not 0 < talep_id <= 2**63 - 1:
        abort(404)
    talep: sqlite3.Row | None = baglanti.execute(
        "SELECT * FROM etkinlik_degisim_talepleri WHERE id = ?", (talep_id,)
    ).fetchone()
    if talep is None:
        abort(404)
    return talep


def _yetkili_etkinligi_oku(
    baglanti: sqlite3.Connection, etkinlik_id: int
) -> tuple[Response | None, sqlite3.Row | None, int | None]:
    """Güncel yetkiyi, etkinlik atamasını ve yayın durumunu denetler."""
    yanit, kullanici_id = _erisim_yanitini_uret(True, baglanti)
    if yanit is not None:
        return yanit, None, None
    if kullanici_id is None:
        abort(403)
    etkinlik = _atanan_etkinligi_oku(baglanti, etkinlik_id, kullanici_id)
    if etkinlik["durum"] != "onaylandi":
        abort(409)
    return None, etkinlik, kullanici_id


def _aktif_talep_var_mi(baglanti: sqlite3.Connection, etkinlik_id: int) -> bool:
    """Etkinliğin açık bir değişiklik talebi olup olmadığını döndürür."""
    return (
        baglanti.execute(
            "SELECT 1 FROM etkinlik_degisim_talepleri WHERE etkinlik_id = ? "
            "AND durum IN ('onay_bekliyor', 'duzeltme_bekliyor')",
            (etkinlik_id,),
        ).fetchone()
        is not None
    )


def _talep_formunu_goster(
    etkinlik_id: int,
    form: dict[str, str],
    talep_id: int | None = None,
    hata: str | None = None,
) -> str:
    """Mevcut etkinlik veya düzeltme talebi için formu gösterir."""
    kategoriler, kulupler = _form_kaynaklarini_oku()
    eylem = (
        url_for("degisim.sorumlu_yeniden_gonder", talep_id=talep_id)
        if talep_id is not None
        else url_for("degisim.sorumlu_talep_kaydet", etkinlik_id=etkinlik_id)
    )
    return render_template(
        "etkinlik/form.html",
        form=form,
        hata=hata,
        kategoriler=kategoriler,
        kulupler=kulupler,
        sorumlu=True,
        duzenleme=True,
        degisim_formu=True,
        form_eylemi=eylem,
    )


@degisim.get("/sorumlu/etkinlikler/<int:etkinlik_id>/degisim-talebi")
def sorumlu_talep_formu(etkinlik_id: int) -> str | Response:
    """Yayımlanmış etkinlik için yeni değişiklik formunu açar."""
    with veritabani_baglantisi(current_app.config["VERITABANI"]) as baglanti:
        yanit, etkinlik, _ = _yetkili_etkinligi_oku(baglanti, etkinlik_id)
        if yanit is not None:
            return yanit
        if etkinlik is None:
            abort(404)
        if _aktif_talep_var_mi(baglanti, etkinlik_id):
            abort(409)
        form = _etkinligi_forma_cevir(etkinlik)
    return _talep_formunu_goster(etkinlik_id, form)


def _talep_degerleri(veri: EtkinlikVerisi, gerekce: str) -> tuple[object, ...]:
    """Doğrulanmış alanları SQL parametre sırasına getirir."""
    return (
        veri["baslik"],
        veri["aciklama"],
        veri["baslangic_zamani"],
        veri["bitis_zamani"],
        veri["konum"],
        veri["kontenjan"],
        veri["kategori_id"],
        veri["kulup_id"],
        gerekce,
    )


def _gerekceyi_oku() -> str:
    """Değişiklik gerekçesinin boş olmadığını doğrular."""
    gerekce = request.form.get("degisiklik_gerekcesi", "").strip()
    if not gerekce:
        raise ValueError("Değişiklik gerekçesi gereklidir.")
    return gerekce


def _talep_durumunu_dogrula(
    baglanti: sqlite3.Connection, etkinlik_id: int, talep_id: int | None
) -> None:
    """Yeni talebi veya düzeltme gönderimini geçerli durumla sınırlar."""
    if talep_id is None:
        if _aktif_talep_var_mi(baglanti, etkinlik_id):
            abort(409)
        return
    talep = _talebi_oku(baglanti, talep_id)
    if talep["etkinlik_id"] != etkinlik_id:
        abort(404)
    if talep["durum"] != "duzeltme_bekliyor":
        abort(409)


def _talebi_kaydet(
    etkinlik_id: int, talep_id: int | None = None
) -> Response | tuple[str, int]:
    """Yeni talebi veya düzeltmesi istenen talebi kilit altında kaydeder."""
    form = request.form.to_dict()
    try:
        with veritabani_baglantisi(current_app.config["VERITABANI"]) as baglanti:
            baglanti.execute("BEGIN IMMEDIATE")
            yanit, _, kullanici_id = _yetkili_etkinligi_oku(baglanti, etkinlik_id)
            if yanit is not None:
                return yanit
            _talep_durumunu_dogrula(baglanti, etkinlik_id, talep_id)
            veri = _etkinlik_verisini_dogrula(form)
            _iliski_kayitlarini_dogrula(baglanti, veri)
            degerler = _talep_degerleri(veri, _gerekceyi_oku())
            if talep_id is None:
                _yeni_talebi_yaz(baglanti, etkinlik_id, kullanici_id, degerler)
            else:
                _duzeltmeyi_yaz(baglanti, talep_id, degerler)
    except ValueError as hata:
        return _talep_formunu_goster(etkinlik_id, form, talep_id, str(hata)), 400
    flash("Değişiklik talebi yönetici onayına gönderildi.", "basari")
    return redirect(url_for("etkinlik.sorumlu_panel"))


def _yeni_talebi_yaz(
    baglanti: sqlite3.Connection,
    etkinlik_id: int,
    kullanici_id: int | None,
    degerler: tuple[object, ...],
) -> None:
    """Etkinliğe bağlı yeni bir onay bekleyen talep oluşturur."""
    baglanti.execute(
        """
        INSERT INTO etkinlik_degisim_talepleri (
            etkinlik_id, talep_eden_id, yeni_baslik, yeni_aciklama,
            yeni_baslangic_zamani, yeni_bitis_zamani, yeni_konum,
            yeni_kontenjan, yeni_kategori_id, yeni_kulup_id,
            degisiklik_gerekcesi, durum, olusturma_tarihi
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'onay_bekliyor', ?)
        """,
        (etkinlik_id, kullanici_id, *degerler, veritabani_metnine(utc_simdi())),
    )


def _duzeltmeyi_yaz(
    baglanti: sqlite3.Connection, talep_id: int, degerler: tuple[object, ...]
) -> None:
    """Düzeltilen talebi önceki karar geçmişini koruyarak yeniden gönderir."""
    baglanti.execute(
        """
        UPDATE etkinlik_degisim_talepleri SET yeni_baslik = ?, yeni_aciklama = ?,
            yeni_baslangic_zamani = ?, yeni_bitis_zamani = ?, yeni_konum = ?,
            yeni_kontenjan = ?, yeni_kategori_id = ?, yeni_kulup_id = ?,
            degisiklik_gerekcesi = ?, durum = 'onay_bekliyor',
            inceleyen_id = NULL, inceleme_tarihi = NULL
        WHERE id = ?
        """,
        (*degerler, talep_id),
    )


@degisim.post("/sorumlu/etkinlikler/<int:etkinlik_id>/degisim-talebi")
def sorumlu_talep_kaydet(etkinlik_id: int) -> Response | tuple[str, int]:
    """Yayımlanmış etkinlik için değişiklik talebi oluşturur."""
    return _talebi_kaydet(etkinlik_id)


@degisim.get("/sorumlu/degisim-talepleri/<int:talep_id>/duzenle")
def sorumlu_talep_duzenle(talep_id: int) -> str | Response:
    """Düzeltme istenen talebin kayıtlı alanlarını forma getirir."""
    with veritabani_baglantisi(current_app.config["VERITABANI"]) as baglanti:
        talep = _talebi_oku(baglanti, talep_id)
        yanit, _, _ = _yetkili_etkinligi_oku(baglanti, talep["etkinlik_id"])
        if yanit is not None:
            return yanit
        if talep["durum"] != "duzeltme_bekliyor":
            abort(409)
        satir = baglanti.execute(
            """
            SELECT yeni_baslik AS baslik, yeni_aciklama AS aciklama,
                yeni_baslangic_zamani AS baslangic_zamani,
                yeni_bitis_zamani AS bitis_zamani, yeni_konum AS konum,
                yeni_kontenjan AS kontenjan, yeni_kategori_id AS kategori_id,
                yeni_kulup_id AS kulup_id
            FROM etkinlik_degisim_talepleri WHERE id = ?
            """,
            (talep_id,),
        ).fetchone()
        form = _etkinligi_forma_cevir(satir)
        form["degisiklik_gerekcesi"] = talep["degisiklik_gerekcesi"]
    return _talep_formunu_goster(talep["etkinlik_id"], form, talep_id)


@degisim.post("/sorumlu/degisim-talepleri/<int:talep_id>/yeniden-gonder")
def sorumlu_yeniden_gonder(talep_id: int) -> Response | tuple[str, int]:
    """Düzeltme istenen talebi yeniden onaya gönderir."""
    with veritabani_baglantisi(current_app.config["VERITABANI"]) as baglanti:
        talep = _talebi_oku(baglanti, talep_id)
    return _talebi_kaydet(talep["etkinlik_id"], talep_id)


def _kontenjani_dogrula(baglanti: sqlite3.Connection, talep: sqlite3.Row) -> None:
    """Yeni kontenjanın onaylanmış katılımları karşılamasını sağlar."""
    sayi = baglanti.execute(
        "SELECT COUNT(*) FROM katilim_basvurulari "
        "WHERE etkinlik_id = ? AND durum = 'onaylandi'",
        (talep["etkinlik_id"],),
    ).fetchone()[0]
    if talep["yeni_kontenjan"] < sayi:
        abort(409, description="Kontenjan onaylanmış katılımcı sayısından az olamaz.")


def _degisikligi_uygula(baglanti: sqlite3.Connection, talep: sqlite3.Row) -> None:
    """Onaylanan değişikliği yayımlanmış etkinliğe uygular."""
    _kontenjani_dogrula(baglanti, talep)
    baglanti.execute(
        """
        UPDATE etkinlikler SET baslik = ?, aciklama = ?, baslangic_zamani = ?,
            bitis_zamani = ?, konum = ?, kontenjan = ?, kategori_id = ?, kulup_id = ?
        WHERE id = ?
        """,
        (
            talep["yeni_baslik"],
            talep["yeni_aciklama"],
            talep["yeni_baslangic_zamani"],
            talep["yeni_bitis_zamani"],
            talep["yeni_konum"],
            talep["yeni_kontenjan"],
            talep["yeni_kategori_id"],
            talep["yeni_kulup_id"],
            talep["etkinlik_id"],
        ),
    )


def _bekleyen_talebi_oku(baglanti: sqlite3.Connection, talep_id: int) -> sqlite3.Row:
    """Talebin ve bağlı etkinliğin karar için uygun durumda olduğunu doğrular."""
    talep = _talebi_oku(baglanti, talep_id)
    if talep["durum"] != "onay_bekliyor":
        abort(409)
    etkinlik = baglanti.execute(
        "SELECT durum FROM etkinlikler WHERE id = ?", (talep["etkinlik_id"],)
    ).fetchone()
    if etkinlik is None or etkinlik["durum"] != "onaylandi":
        abort(409)
    return talep


def _talep_kararini_ver(talep_id: int, karar: str, durum: str) -> Response:
    """Kararı, geri bildirimi ve gerekiyorsa etkinliği tek işlemde kaydeder."""
    with veritabani_baglantisi(current_app.config["VERITABANI"]) as baglanti:
        baglanti.execute("BEGIN IMMEDIATE")
        yanit, yonetici_id = _erisim_yanitini_uret(False, baglanti)
        if yanit is not None:
            return yanit
        if yonetici_id is None:
            abort(403)
        talep = _bekleyen_talebi_oku(baglanti, talep_id)
        mesaj = request.form.get("mesaj", "").strip()
        if not mesaj:
            abort(400)
        if karar == "onay":
            _degisikligi_uygula(baglanti, talep)
        tarih = veritabani_metnine(utc_simdi())
        baglanti.execute(
            "UPDATE etkinlik_degisim_talepleri SET durum = ?, inceleyen_id = ?, "
            "inceleme_tarihi = ? WHERE id = ?",
            (durum, yonetici_id, tarih, talep_id),
        )
        baglanti.execute(
            "INSERT INTO etkinlik_geri_bildirimleri "
            "(etkinlik_id, yonetici_id, degisim_talebi_id, mesaj, karar, tarih) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            (talep["etkinlik_id"], yonetici_id, talep_id, mesaj, karar, tarih),
        )
    flash("Değişiklik talebi kararı kaydedildi.", "basari")
    return redirect(url_for("etkinlik.yonetici_liste"))


@degisim.post("/yonetici/degisim-talepleri/<int:talep_id>/onayla")
def yonetici_onayla(talep_id: int) -> Response:
    """Değişiklik talebini onaylayarak etkinliği günceller."""
    return _talep_kararini_ver(talep_id, "onay", "onaylandi")


@degisim.post("/yonetici/degisim-talepleri/<int:talep_id>/reddet")
def yonetici_reddet(talep_id: int) -> Response:
    """Değişiklik talebini gerekçesiyle reddeder."""
    return _talep_kararini_ver(talep_id, "ret", "reddedildi")


@degisim.post("/yonetici/degisim-talepleri/<int:talep_id>/duzeltme-iste")
def yonetici_duzeltme_iste(talep_id: int) -> Response:
    """Değişiklik talebi için düzeltme ister."""
    return _talep_kararini_ver(talep_id, "duzeltme", "duzeltme_bekliyor")
