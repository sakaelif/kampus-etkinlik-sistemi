"""Kampüs Etkinlik Sistemi Flask uygulama fabrikası."""

import sqlite3
from pathlib import Path
from typing import Any

import click
from flask import Flask

from config import yapilandirma_uret, yapilandirmayi_dogrula
from guvenlik import csrf_korumasini_kaydet
from moduller import blueprintleri_kaydet
from veritabani import veritabani_baslat, yonetici_olustur, yonetici_var_mi


def create_app(test_config: dict[str, Any] | None = None) -> Flask:
    """Yapılandırılmış ve testlerden bağımsız bir Flask uygulaması oluşturur."""
    app = Flask(__name__)
    app.config.from_mapping(yapilandirma_uret())
    if test_config is not None:
        app.config.update(test_config)

    yapilandirmayi_dogrula(app.config)
    csrf_korumasini_kaydet(app)
    blueprintleri_kaydet(app)
    cli_komutlarini_kaydet(app)
    return app


def cli_komutlarini_kaydet(app: Flask) -> None:
    """Ortak veritabanı ve yönetici CLI komutlarını uygulamaya kaydeder."""

    @app.cli.command("init-db")
    def init_db_komutu() -> None:
        """Şemayı uygular ve başlangıç kategorilerini ekler."""
        veritabani_baslat(Path(app.config["VERITABANI"]))
        click.echo("Veritabanı hazırlandı.")

    @app.cli.command("yonetici-olustur")
    @click.option("--eposta", prompt="E-posta")
    @click.option("--ad-soyad", prompt="Ad soyad")
    def yonetici_olustur_komutu(eposta: str, ad_soyad: str) -> None:
        """Parolayı gizli girdiden alarak ilk yönetici hesabını oluşturur."""
        veritabani_yolu = Path(app.config["VERITABANI"])
        _yonetici_epostasini_kontrol_et(veritabani_yolu, eposta)

        parola = click.prompt(
            "Parola",
            hide_input=True,
            confirmation_prompt="Parolayı tekrar girin",
        )
        _yonetici_kaydini_olustur(veritabani_yolu, ad_soyad, eposta, parola)
        click.echo("Yönetici hesabı oluşturuldu.")


def _yonetici_epostasini_kontrol_et(veritabani_yolu: Path, eposta: str) -> None:
    """CLI için şema ve e-posta benzersizliği kontrolü yapar."""
    try:
        kayitli = yonetici_var_mi(veritabani_yolu, eposta)
    except ValueError as hata:
        raise click.ClickException(str(hata)) from None
    except sqlite3.OperationalError as hata:
        raise click.ClickException(
            "Veritabanı hazır değil. Önce 'flask --app app init-db' çalıştırın."
        ) from hata
    if kayitli:
        raise click.ClickException("Bu e-posta adresi zaten kayıtlı.")


def _yonetici_kaydini_olustur(
    veritabani_yolu: Path,
    ad_soyad: str,
    eposta: str,
    parola: str,
) -> None:
    """Yönetici doğrulama hatasını kullanıcı dostu CLI hatasına çevirir."""
    try:
        yonetici_olustur(veritabani_yolu, ad_soyad, eposta, parola)
    except ValueError as hata:
        raise click.ClickException(str(hata)) from None
