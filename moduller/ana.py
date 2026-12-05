"""Başlangıç ana sayfası Blueprint'i."""

from flask import Blueprint, render_template

ana = Blueprint("ana", __name__)


@ana.get("/")
def ana_sayfa() -> str:
    """Başlangıç ana sayfasını gösterir."""
    return render_template("ana_sayfa.html")
