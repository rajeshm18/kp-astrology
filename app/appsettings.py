"""App-wide defaults persisted as a small JSON file (data/settings.json)."""
from __future__ import annotations

import json
import os
import threading
from pathlib import Path

from kp import Settings

DEFAULTS = {
    "ayanamsa": Settings().ayanamsa,
    "custom_value": None,            # degrees, only used when ayanamsa == "custom"
    "node": "mean",
    "ayanamsa_nutation": False,
    "year_days": 365.2425,
    "chart_style": "north",          # "north" | "south"
    "rp_place": {"label": "Chennai, Tamil Nadu, India", "lat": 13.08784, "lon": 80.27847,
                 "tz": "Asia/Kolkata"},
    "show_sensitive_events": False,  # offer sensitive events (Longevity Threat) in Predictions
    # Local AI (Phase 4, LM Studio): wording / question understanding only - never verdicts
    "llm_enabled": True,
    "llm_base_url": "http://127.0.0.1:1234/v1",   # loopback only (validated)
    "llm_model": "openai/gpt-oss-20b",
    "llm_language": "english",       # "english" | "hinglish" | "hindi" | "kannada" | "auto" (follow the question)
    "llm_indic_wording": False,      # batch 3b: let the local AI word Hindi / Kannada answers (default: templates)
    # PDF report header (Phase 5)
    "report_astrologer": "",
    "report_business": "",
    "report_contact": "",
    # Visual theme of the app (screen only - print and the PDF report are never themed)
    "theme": "classic",
    # Question journal (batch 1): save every answered question automatically
    "journal_autosave": True,
    # Language of the menus (batch 3b): "en" | "hi" | "kn"
    "ui_language": "en",
}
LLM_KEYS = ("llm_enabled", "llm_base_url", "llm_model", "llm_language", "llm_indic_wording")
REPORT_KEYS = ("report_astrologer", "report_business", "report_contact")
UI_KEYS = ("theme", "ui_language")
JOURNAL_KEYS = ("journal_autosave",)
LLM_LANGUAGES = ("english", "hinglish", "hindi", "kannada", "auto")
UI_LANGUAGES = ("en", "hi", "kn")
THEMES = ("classic", "temple", "cosmic", "royal", "rose", "stars", "sandal")


class SettingsStore:
    def __init__(self, path: Path):
        self.path = Path(path)
        self._lock = threading.Lock()

    def get(self) -> dict:
        data = json.loads(json.dumps(DEFAULTS))
        try:
            with open(self.path, encoding="utf-8") as f:
                saved = json.load(f)
            if isinstance(saved, dict):
                data.update({k: v for k, v in saved.items() if k in DEFAULTS})
        except (OSError, ValueError):
            pass
        if data.get("theme") not in THEMES:      # hand-edited / unknown value -> default look
            data["theme"] = DEFAULTS["theme"]
        if data.get("ui_language") not in UI_LANGUAGES:
            data["ui_language"] = DEFAULTS["ui_language"]
        if data.get("llm_language") not in LLM_LANGUAGES:
            data["llm_language"] = DEFAULTS["llm_language"]
        return data

    def save(self, data: dict) -> dict:
        clean = {k: data[k] for k in DEFAULTS if k in data}
        with self._lock:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            tmp = self.path.with_suffix(".tmp")
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump(clean, f, indent=2)
            os.replace(tmp, self.path)
        return self.get()


def engine_settings(s: dict) -> Settings:
    """App settings dict -> kp.Settings (raises ValueError on bad combinations)."""
    kw = {"ayanamsa": s["ayanamsa"], "node": s["node"], "ayanamsa_nutation": bool(s["ayanamsa_nutation"]),
          "year_days": float(s["year_days"])}
    if s["ayanamsa"] == "custom":
        kw["custom_value"] = None if s.get("custom_value") is None else float(s["custom_value"])
    return Settings(**kw)
