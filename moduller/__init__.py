"""Uygulama Blueprint'lerini kaydeden ortak modül paketi."""

from flask import Flask

from moduller.ana import ana
from moduller.kullanici import kullanici


def blueprintleri_kaydet(app: Flask) -> None:
    """Mevcut Blueprint'leri Flask uygulamasına kaydeder."""
    app.register_blueprint(ana)
    app.register_blueprint(kullanici)
