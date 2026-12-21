"""İzole Flask sunucusu ve ayrı Playwright Python ortamı ile kabul koşucusu."""

import argparse
import os
import secrets
import subprocess
import sys
import tempfile
import threading
from pathlib import Path

from ornek_veri import kur
from werkzeug.serving import make_server


def db_dokumu(yol: Path) -> list[str]:
    """Geçici SQLite içeriği ve bütünlüğünü doğrulamak için döküm alır."""
    from veritabani import veritabani_baglantisi

    with veritabani_baglantisi(yol) as baglanti:
        assert baglanti.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
        assert baglanti.execute("PRAGMA foreign_key_check").fetchall() == []
        return list(baglanti.iterdump())


def kos(yol: Path, cikti: Path, mod: str, python: str, kanal: str) -> None:
    """Örnek DB, sunucu, tarayıcı ve DB karşılaştırmasını çalıştırır."""
    from app import create_app

    kur(yol, mod)
    once = db_dokumu(yol)
    app = create_app(
        {
            "SECRET_KEY": secrets.token_urlsafe(48),
            "VERITABANI": str(yol),
            "ORTAM": "testing",
            "TESTING": True,
            "DEBUG": False,
        }
    )
    server = make_server("127.0.0.1", 0, app)
    worker = threading.Thread(target=server.serve_forever, daemon=True)
    worker.start()
    base = f"http://127.0.0.1:{server.server_port}"
    try:
        cmd = [
            python,
            str(Path(__file__).with_name("b3_kabul.py")),
            "--base-url",
            base,
            "--output",
            str(cikti / mod),
            "--mode",
            mod,
            "--channel",
            kanal,
        ]
        r = subprocess.run(
            cmd,
            capture_output=True,
            encoding="utf-8",
            env=dict(os.environ, PYTHONIOENCODING="utf-8"),
        )
        ayni = db_dokumu(yol) == once
        (cikti / f"{mod}.log").write_text(
            f"{subprocess.list2cmdline(cmd)}\n{r.stdout}{r.stderr}\n"
            f"exit={r.returncode}\nDB unchanged={ayni}\n",
            encoding="utf-8",
        )
        assert r.returncode == 0 and ayni, (mod, r.stderr)
        print(mod, "PASS", base, flush=True)
    finally:
        server.shutdown()
        server.server_close()
        worker.join()


def main() -> None:
    """Her çalıştırma için yeni geçici DB'ler ve harici çıktı dizini kullanır."""
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--browser-python", default=sys.executable)
    parser.add_argument("--channel", default="")
    args = parser.parse_args()
    repo = Path(__file__).resolve().parents[2]
    cikti = args.output.resolve()
    if cikti.is_relative_to(repo):
        raise SystemExit("Çıktı dizini repo dışında olmalıdır.")
    cikti.mkdir(parents=True, exist_ok=False)
    sys.path.insert(0, str(repo))
    with tempfile.TemporaryDirectory(prefix="kampus-b3-") as klasor:
        for mod in ("normal", "bos", "gizli", "html"):
            kos(
                Path(klasor) / f"{mod}.db",
                cikti,
                mod,
                args.browser_python,
                args.channel,
            )


if __name__ == "__main__":
    main()
