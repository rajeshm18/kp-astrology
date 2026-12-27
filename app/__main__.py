"""python -m app [--port 8765] [--data-dir DIR]  -- serves the app on http://127.0.0.1:<port> (local only).

--data-dir (or the KP_DATA_DIR environment variable) points the app at another folder holding
clients.sqlite and settings.json - for testing on a copy without touching data/. The offline places
database is always read from data/places.sqlite."""
import argparse
import os
from pathlib import Path

import uvicorn

from .public import Config
from .server import create_app


def main():
    ap = argparse.ArgumentParser(prog="python -m app")
    ap.add_argument("--port", type=int, default=8765)
    ap.add_argument("--data-dir", default=os.environ.get("KP_DATA_DIR") or None,
                    help="folder with clients.sqlite and settings.json (default: data/)")
    a = ap.parse_args()
    public = Config()
    if public.host:          # public guest version: listen for the host's proxy; data/clients.sqlite is not used
        port = int(os.environ.get("PORT") or a.port)
        print(f"KP Astrology (public guest version) for {public.host} on port {port}")
        uvicorn.run(create_app(public=public), host="0.0.0.0", port=port, log_level="warning")
        return
    kw = {}
    if a.data_dir:
        d = Path(a.data_dir).resolve()
        kw = {"clients_db": d / "clients.sqlite", "settings_path": d / "settings.json"}
        print(f"Data folder: {d}")
    print(f"KP Astrology running at http://127.0.0.1:{a.port}  (Ctrl+C to stop)")
    uvicorn.run(create_app(**kw), host="127.0.0.1", port=a.port, log_level="warning")


if __name__ == "__main__":
    main()
