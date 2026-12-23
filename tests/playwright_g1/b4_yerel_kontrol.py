"""B4 için izole SQLite ile yerel tarayıcı kabul koşucusu."""

import argparse
import os
import secrets
import subprocess
import sys
import tempfile
import threading
from pathlib import Path

from b4_ornek_veri import kulup_verisi_kur
from werkzeug.serving import make_server
from yerel_kontrol import db_dokumu


def kos(yol: Path, cikti: Path, python: str, kanal: str) -> None:
    """Geçici DB, HTTP sunucusu ve tarayıcı kabulünü çalıştırır."""
    from app import create_app

    kulup_verisi_kur(yol)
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
    try:
        sonuc = subprocess.run(
            [
                python,
                str(Path(__file__).with_name("b4_kabul.py")),
                "--base-url",
                f"http://127.0.0.1:{server.server_port}",
                "--output",
                str(cikti),
                "--channel",
                kanal,
            ],
            capture_output=True,
            encoding="utf-8",
            env=dict(os.environ, PYTHONIOENCODING="utf-8"),
        )
        ayni = db_dokumu(yol) == once
        (cikti / "tarayici.log").write_text(
            f"{sonuc.stdout}{sonuc.stderr}\nexit={sonuc.returncode}\n"
            f"DB unchanged={ayni}\n",
            encoding="utf-8",
        )
        assert sonuc.returncode == 0 and ayni, sonuc.stderr
        print(sonuc.stdout, "DB unchanged=True")
    finally:
        server.shutdown()
        server.server_close()
        worker.join()


def main() -> None:
    """Harici çıktı dizini ve yeni geçici veritabanıyla kabulü başlatır."""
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
    with tempfile.TemporaryDirectory(prefix="kampus-b4-") as klasor:
        kos(Path(klasor) / "b4.db", cikti, args.browser_python, args.channel)


if __name__ == "__main__":
    main()
