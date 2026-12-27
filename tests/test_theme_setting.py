"""The `theme` app setting: default, valid save, invalid value rejected, omitted value kept,
hand-edited bad value ignored. Uses temporary settings files only."""
import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.appsettings import THEMES, SettingsStore
from app.server import create_app


@pytest.fixture()
def client(tmp_path: Path):
    app = create_app(clients_db=tmp_path / "clients.sqlite", settings_path=tmp_path / "settings.json")
    with TestClient(app) as c:
        yield c
    app.state.clients.close()


def test_theme_default_and_options(client):
    r = client.get("/api/settings").json()
    assert r["settings"]["theme"] == "classic"
    assert r["options"]["theme"] == list(THEMES)
    assert set(THEMES) == {"classic", "temple", "cosmic", "royal", "rose", "stars", "sandal"}


def test_theme_valid_save(client, tmp_path):
    s = client.get("/api/settings").json()["settings"]
    for t in THEMES:
        r = client.put("/api/settings", json={**s, "theme": t})
        assert r.status_code == 200, r.text
        assert r.json()["settings"]["theme"] == t
        assert json.loads((tmp_path / "settings.json").read_text())["theme"] == t
    # other keys are preserved alongside the theme
    assert client.get("/api/settings").json()["settings"]["ayanamsa"] == s["ayanamsa"]


def test_theme_invalid_rejected(client):
    s = client.get("/api/settings").json()["settings"]
    client.put("/api/settings", json={**s, "theme": "cosmic"})
    for bad in ("neon", "", "Classic", 3):
        assert client.put("/api/settings", json={**s, "theme": bad}).status_code == 422
    assert client.get("/api/settings").json()["settings"]["theme"] == "cosmic"


def test_theme_omitted_keeps_stored(client):
    s = client.get("/api/settings").json()["settings"]
    client.put("/api/settings", json={**s, "theme": "royal"})
    s2 = {k: v for k, v in s.items() if k != "theme"}
    assert client.put("/api/settings", json=s2).status_code == 200
    assert client.get("/api/settings").json()["settings"]["theme"] == "royal"


def test_theme_bad_stored_value_ignored(tmp_path):
    p = tmp_path / "settings.json"
    p.write_text(json.dumps({"theme": "neon", "report_business": "X"}), encoding="utf-8")
    s = SettingsStore(p).get()
    assert s["theme"] == "classic"
    assert s["report_business"] == "X"
