"""Uygulama Blueprint'lerini kaydeden ortak modül paketi."""

from flask import Flask

from moduller.ana import ana
from moduller.degisim import degisim
from moduller.etkinlik import etkinlik
from moduller.etkinlik_durum import etkinlik_durum
from moduller.kullanici import kullanici
from moduller.yonetici import yonetici


def blueprintleri_kaydet(app: Flask) -> None:
    """Mevcut Blueprint'leri Flask uygulamasına kaydeder."""
    app.register_blueprint(ana)
    app.register_blueprint(kullanici)
    app.register_blueprint(yonetici)
    app.register_blueprint(etkinlik)
    app.register_blueprint(etkinlik_durum)
    app.register_blueprint(degisim)
