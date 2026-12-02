"""Kampüs Etkinlik Sistemi Flask uygulaması."""

from flask import Flask, render_template

app = Flask(__name__)
app.config["VERITABANI"] = "kampus.db"


@app.get("/")
def ana_sayfa() -> str:
    """Başlangıç ana sayfasını gösterir."""
    return render_template("ana_sayfa.html")
