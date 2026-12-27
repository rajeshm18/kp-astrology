"""FastAPI application: JSON API + the static single-page frontend."""
from __future__ import annotations

import json
import math
import re
from datetime import date, datetime, timezone
from fractions import Fraction
from pathlib import Path
from typing import Any, Optional
from urllib.parse import urlsplit
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.responses import HTMLResponse, JSONResponse, Response, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, field_validator, model_validator

from kp import PlacidusError, compute_chart, expand_dasha, horary_chart, period_at, ruling_planets
from kp.extras import chart_extras, node_represents
from kp.transit import positions as transit_positions
from kp.settings import AYANAMSAS
from kp.subdivision import DASHA_SEQUENCE
from kp.timeutil import jd_from_datetime, parse_tz
import kp_rules as rules
from kp_rules import common as rules_common
from kp_rules.followups import age_on, ask_next_for
from kp_rules import daily as rules_daily, muhurat as rules_muhurat, yearly as rules_yearly
from kp_rules import guided as rules_guided
from kp_rules import batch3_text as B3T, matching as rules_matching, rectify as rules_rectify

import kp_llm
from kp_llm.yearly import polish as llm_polish_yearly
from kp_llm import LLMClient, LLMError, validate_base_url
from kp_llm.interpret import GENERAL as ASK_GENERAL, InterpretError

from .appsettings import (DEFAULTS, JOURNAL_KEYS, LLM_KEYS, LLM_LANGUAGES, REPORT_KEYS, THEMES, UI_LANGUAGES, UI_KEYS,
                          SettingsStore, engine_settings)
from kp_rules.i18n import answer_lang
from . import family as fam
from . import journal as jr
from . import pdfreport
from . import public as pub
from .clients import ClientStore
from .jobs import Jobs
from .timeline import timeline_data
from .coords import CoordError, format_dms, parse_coord
from .places import PLACES_DB, PlaceIndex

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
STATIC = Path(__file__).resolve().parent / "static"
ALLOWED_HOSTS = {"127.0.0.1", "localhost", "testserver"}

CSP = ("default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; "
       "font-src 'self'; connect-src 'self'; object-src 'none'; base-uri 'none'; frame-ancestors 'none'; "
       "form-action 'self'")

_OFFSET_RE = re.compile(r"^[+-]?\d{1,2}(\.\d+)?$|^[+-]?\d{1,2}:\d{1,2}(:\d{1,2}(\.\d+)?)?$")


# ------------------------------------------------------------------ helpers
def clean(o: Any) -> Any:
    """Make engine output strictly JSON-serialisable (Fractions -> float)."""
    if isinstance(o, dict):
        return {k: clean(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [clean(v) for v in o]
    if isinstance(o, Fraction):
        return float(o)
    return o


def normalize_offset(s: Optional[str]) -> Optional[str]:
    """'5.5', '+5:30', '5:53:20' -> '+05:30:00' style; None/'' -> None."""
    if s is None or not str(s).strip():
        return None
    s = str(s).strip().replace(" ", "")
    if s.upper().startswith("UTC"):
        s = s[3:]
    if not _OFFSET_RE.match(s):
        raise ValueError("UTC offset must look like +5:30, -3:00, +5:53:20 or 5.5")
    secs = int(round(parse_tz(s).utcoffset(None).total_seconds()))
    sign = "-" if secs < 0 else "+"
    secs = abs(secs)
    return f"{sign}{secs // 3600:02d}:{secs % 3600 // 60:02d}:{secs % 60:02d}"


def check_tz(name: str) -> str:
    name = (name or "").strip()
    if not name:
        return ""
    try:
        ZoneInfo(name)
    except (ZoneInfoNotFoundError, ValueError):
        raise ValueError(f"unknown time zone: {name}")
    return name


def norm_time(t: str) -> str:
    parts = str(t).strip().split(":")
    if len(parts) not in (2, 3) or not all(p.strip().isdigit() for p in parts):
        raise ValueError("time must be HH:MM or HH:MM:SS (24-hour)")
    h, m = int(parts[0]), int(parts[1])
    s = int(parts[2]) if len(parts) == 3 else 0
    if not (0 <= h <= 23 and 0 <= m <= 59 and 0 <= s <= 59):
        raise ValueError("time out of range")
    return f"{h:02d}:{m:02d}:{s:02d}"


def tz_spec(tz: str, utc_offset: Optional[str]):
    """What the engine gets: the manual offset (hours, float) if set, else the IANA name."""
    if utc_offset:
        return parse_tz(utc_offset).utcoffset(None).total_seconds() / 3600
    return tz


def _coord(v, kind: str):
    """Latitude / longitude as decimal degrees or degrees-minutes(-seconds) text with N/S, E/W."""
    if isinstance(v, str):
        try:
            return parse_coord(v, kind)
        except CoordError as e:
            raise ValueError(str(e))
    return v


# ------------------------------------------------------------------ models
class BirthData(BaseModel):
    name: str = Field("", max_length=200)
    birth_date: str
    birth_time: str
    place: str = Field("", max_length=300)
    lat: float = Field(ge=-90, le=90)
    lon: float = Field(ge=-180, le=180)
    tz: str = Field("", max_length=64)
    utc_offset: Optional[str] = Field(None, max_length=20)

    @field_validator("birth_date")
    @classmethod
    def _d(cls, v: str) -> str:
        try:
            d = date.fromisoformat(v.strip())
        except ValueError:
            raise ValueError("date must be YYYY-MM-DD")
        if not 1 <= d.year <= 3000:
            raise ValueError("year out of range")
        return d.isoformat()

    @field_validator("birth_time")
    @classmethod
    def _t(cls, v: str) -> str:
        return norm_time(v)

    @field_validator("tz")
    @classmethod
    def _tz(cls, v: str) -> str:
        return check_tz(v)

    @field_validator("lat", mode="before")
    @classmethod
    def _lat(cls, v):
        return _coord(v, "lat")

    @field_validator("lon", mode="before")
    @classmethod
    def _lon(cls, v):
        return _coord(v, "lon")

    @field_validator("utc_offset")
    @classmethod
    def _off(cls, v):
        return normalize_offset(v)

    @model_validator(mode="after")
    def _need_zone(self):
        if not self.tz and not self.utc_offset:
            raise ValueError("a time zone or a manual UTC offset is required")
        return self


class ClientIn(BirthData):
    name: str = Field(min_length=1, max_length=200)
    gender: Optional[str] = Field(None, max_length=20)
    notes: str = Field("", max_length=10000)

    @field_validator("name")
    @classmethod
    def _n(cls, v: str) -> str:
        v = v.strip()
        if not v:
            raise ValueError("name is required")
        return v

    @field_validator("gender")
    @classmethod
    def _g(cls, v):
        v = (v or "").strip()
        return v or None


class ChartSettings(BaseModel):
    ayanamsa: Optional[str] = None
    custom_value: Optional[float] = None
    node: Optional[str] = None
    ayanamsa_nutation: Optional[bool] = None
    year_days: Optional[float] = None


class ChartRequest(BirthData):
    settings: Optional[ChartSettings] = None


class Place(BaseModel):
    label: str = Field(max_length=300)
    lat: float = Field(ge=-90, le=90)
    lon: float = Field(ge=-180, le=180)
    tz: str = Field(max_length=64)

    @field_validator("tz")
    @classmethod
    def _tz(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("time zone required")
        return check_tz(v)


class MyPlace(BaseModel):
    """The astrologer's own coordinates for a place (returned first by the place search)."""
    label: str = Field(min_length=1, max_length=300)
    lat: float = Field(ge=-90, le=90)
    lon: float = Field(ge=-180, le=180)
    tz: str = Field("", max_length=64)

    @field_validator("lat", mode="before")
    @classmethod
    def _lat(cls, v):
        return _coord(v, "lat")

    @field_validator("lon", mode="before")
    @classmethod
    def _lon(cls, v):
        return _coord(v, "lon")

    @field_validator("tz")
    @classmethod
    def _tz(cls, v: str) -> str:
        return check_tz(v)

    @field_validator("label")
    @classmethod
    def _label(cls, v: str) -> str:
        v = " ".join(v.split())
        if not v:
            raise ValueError("place name is required")
        return v


class AppSettings(BaseModel):
    ayanamsa: str
    custom_value: Optional[float] = None
    node: str
    ayanamsa_nutation: bool
    year_days: float
    chart_style: str
    rp_place: Place
    show_sensitive_events: bool = False
    # Local AI - optional so older clients of PUT /api/settings keep the stored values
    llm_enabled: Optional[bool] = None
    llm_base_url: Optional[str] = Field(None, max_length=200)
    llm_model: Optional[str] = Field(None, max_length=200)
    llm_language: Optional[str] = None
    # PDF report header - optional so older clients keep the stored values
    report_astrologer: Optional[str] = Field(None, max_length=200)
    report_business: Optional[str] = Field(None, max_length=200)
    report_contact: Optional[str] = Field(None, max_length=300)
    # Visual theme - optional so older clients keep the stored value
    theme: Optional[str] = None
    # Question journal - optional so older clients keep the stored value
    journal_autosave: Optional[bool] = None
    # Languages (batch 3b) - optional so older clients keep the stored values
    ui_language: Optional[str] = None
    llm_indic_wording: Optional[bool] = None

    @field_validator("ui_language")
    @classmethod
    def _ui_lang(cls, v):
        if v is not None and v not in UI_LANGUAGES:
            raise ValueError(f"ui_language must be one of {', '.join(UI_LANGUAGES)}")
        return v

    @field_validator("theme")
    @classmethod
    def _theme(cls, v):
        if v is not None and v not in THEMES:
            raise ValueError(f"theme must be one of {', '.join(THEMES)}")
        return v

    @field_validator("llm_base_url")
    @classmethod
    def _url(cls, v):
        return None if v is None else validate_base_url(v)

    @field_validator("llm_language")
    @classmethod
    def _lang(cls, v):
        if v is not None and v not in LLM_LANGUAGES:
            raise ValueError(f"llm_language must be one of {', '.join(LLM_LANGUAGES)}")
        return v

    @field_validator("chart_style")
    @classmethod
    def _cs(cls, v: str) -> str:
        if v not in ("north", "south"):
            raise ValueError("chart_style must be 'north' or 'south'")
        return v


def _iso_date(v: Optional[str]) -> Optional[str]:
    if v is None or not str(v).strip():
        return None
    try:
        d = date.fromisoformat(str(v).strip())
    except ValueError:
        raise ValueError("date must be YYYY-MM-DD")
    if not 1 <= d.year <= 3000:
        raise ValueError("year out of range")
    return d.isoformat()


class CustomEvent(BaseModel):
    label: str = Field("Custom event", max_length=120)
    cusp: int = Field(ge=1, le=12)
    favorable: list[int] = Field(min_length=1, max_length=12)
    unfavorable: list[int] = Field(default_factory=list, max_length=12)


class RPRequest(BaseModel):
    """Ruling-planet moment/place for §9.7 confirmation; empty = now at the Settings place."""
    datetime: Optional[str] = Field(None, max_length=40)     # local "YYYY-MM-DDTHH:MM[:SS]" at the place
    lat: Optional[float] = Field(None, ge=-90, le=90)
    lon: Optional[float] = Field(None, ge=-180, le=180)
    tz: Optional[str] = Field(None, max_length=64)
    label: Optional[str] = Field(None, max_length=300)


def _local_dt(v) -> Optional[str]:
    """'YYYY-MM-DDTHH:MM[:SS]' local wall-clock time (any offset is dropped); empty -> None."""
    if v is None or not str(v).strip():
        return None
    try:
        d = datetime.fromisoformat(str(v).strip())
    except ValueError:
        raise ValueError("moment must be YYYY-MM-DDTHH:MM[:SS] (local time at the place)")
    if d.tzinfo is not None:
        d = d.replace(tzinfo=None)
    if not 1 <= d.year <= 3000:
        raise ValueError("year out of range")
    return d.replace(microsecond=0).isoformat()


class HoraryIn(BaseModel):
    """A KP horary (prashna) chart: number 1-249, moment of judgement (local time at the place;
    empty = now) and place (empty = the Settings place)."""
    number: int = Field(ge=1, le=249)
    datetime: Optional[str] = Field(None, max_length=40)
    lat: Optional[float] = Field(None, ge=-90, le=90)
    lon: Optional[float] = Field(None, ge=-180, le=180)
    tz: Optional[str] = Field(None, max_length=64)
    label: Optional[str] = Field(None, max_length=300)
    question: str = Field("", max_length=1000)

    @field_validator("datetime")
    @classmethod
    def _dt(cls, v):
        return _local_dt(v)


class TransitRequest(BaseModel):
    datetime: Optional[str] = Field(None, max_length=40)      # local time at the place; empty = now
    lat: Optional[float] = Field(None, ge=-90, le=90)
    lon: Optional[float] = Field(None, ge=-180, le=180)
    tz: Optional[str] = Field(None, max_length=64)
    label: Optional[str] = Field(None, max_length=300)
    client_id: Optional[int] = None

    @field_validator("datetime")
    @classmethod
    def _dt(cls, v):
        return _local_dt(v)


class ReportItem(BaseModel):
    """An analysis from the browser session (rule-engine output, plus the worded answer if any)."""
    title: str = Field("", max_length=600)
    kind: str = Field("event", max_length=20)
    analysis: dict
    text: str = Field("", max_length=400_000)
    answer: Optional[dict] = None


class ReportParts(BaseModel):
    technical: bool = False          # include the technical working (verdict box, CSL chain, D-B-A table)
    # older clients' part flags (ignored: the client-friendly block is always included)
    verdict: bool = True
    chain: bool = True
    timing: bool = True
    answer: bool = True
    disclaimer: bool = True


class ReportRequest(BaseModel):
    style: str = Field("north", max_length=10)
    analyses: list[ReportItem] = Field(default_factory=list, max_length=20)
    parts: ReportParts = Field(default_factory=ReportParts)
    mode: str = Field("pdf", max_length=10)          # "pdf" | "print" (browser print dialog only)

    @field_validator("style")
    @classmethod
    def _st(cls, v):
        if v not in ("north", "south"):
            raise ValueError("style must be 'north' or 'south'")
        return v


class RotationIn(BaseModel):
    """Third-party question: relation from the fixed list (house from code) or a custom house."""
    relation: Optional[str] = Field(None, max_length=40)
    house: Optional[int] = Field(None, ge=1, le=12)


class PredictRequest(BaseModel):
    horary: Optional[HoraryIn] = None
    rotation: Optional[RotationIn] = None
    event_id: Optional[str] = Field(None, max_length=64)
    custom: Optional[CustomEvent] = None
    cusp_override: Optional[int] = Field(None, ge=1, le=12)
    cusp_option: Optional[int] = Field(None, ge=1, le=12)
    gender: Optional[str] = Field(None, max_length=20)
    anchor_date: Optional[str] = None
    range_years: float = Field(5.0, gt=0, le=30)
    ruling_planets: Optional[RPRequest] = None
    event_date: Optional[str] = None          # postdiction: the event is known to have happened on this date
    # question journal: where the request came from and the question as worded on screen (optional)
    source: Optional[str] = Field(None, max_length=20)
    question: Optional[str] = Field(None, max_length=1000)

    @field_validator("anchor_date", "event_date")
    @classmethod
    def _d(cls, v):
        return _iso_date(v)

    @field_validator("event_date")
    @classmethod
    def _past(cls, v):
        if v and date.fromisoformat(v) > date.today():
            raise ValueError("a postdiction date must not be in the future")
        return v

    @model_validator(mode="after")
    def _one(self):
        if bool(self.event_id) == bool(self.custom):
            raise ValueError("give exactly one of event_id or custom")
        return self


class ReadingRequest(BaseModel):
    horary: Optional[HoraryIn] = None
    rotation: Optional[RotationIn] = None
    anchor_date: Optional[str] = None
    source: Optional[str] = Field(None, max_length=20)
    question: Optional[str] = Field(None, max_length=1000)

    @field_validator("anchor_date")
    @classmethod
    def _d(cls, v):
        return _iso_date(v)


class AskTopic(BaseModel):
    """A topic chosen by the user (correction / topic picker) or a previous turn's topic (follow-ups)."""
    topic: str = Field(max_length=64)
    cusp_override: Optional[int] = Field(None, ge=1, le=12)
    cusp_option: Optional[int] = Field(None, ge=1, le=12)
    gender: Optional[str] = Field(None, max_length=20)
    anchor_date: Optional[str] = None
    range_years: float = Field(5.0, gt=0, le=30)
    relation: Optional[str] = Field(None, max_length=40)
    rotation_house: Optional[int] = Field(None, ge=1, le=12)
    event_date: Optional[str] = None
    event_date_precision: Optional[str] = Field(None, max_length=10)

    @field_validator("anchor_date", "event_date")
    @classmethod
    def _d(cls, v):
        return _iso_date(v)


class AskRequest(BaseModel):
    horary: Optional[HoraryIn] = None
    question: str = Field(min_length=1, max_length=1000)
    previous: list[AskTopic] = Field(default_factory=list, max_length=8)
    override: Optional[list[AskTopic]] = Field(None, min_length=1, max_length=4)
    stream: bool = False
    origin: Optional[str] = Field(None, max_length=20)      # "ask-next" when a follow-up chip was clicked


class OutcomeIn(BaseModel):
    outcome: str = Field(max_length=20)            # "" | happened | not_happened | too_early
    date: Optional[str] = None                     # when it happened (required for "happened")
    note: str = Field("", max_length=2000)

    @field_validator("outcome")
    @classmethod
    def _o(cls, v):
        if v not in jr.OUTCOMES:
            raise ValueError("outcome must be happened, not_happened, too_early or empty")
        return v

    @field_validator("date")
    @classmethod
    def _d(cls, v):
        return _iso_date(v)

    @model_validator(mode="after")
    def _need_date(self):
        if self.outcome == "happened" and not self.date:
            raise ValueError("give the date it happened")
        if self.outcome == "happened" and date.fromisoformat(self.date) > date.today():
            raise ValueError("the date it happened cannot be in the future")
        if self.outcome != "happened":
            self.date = None
        return self


class DraftIn(BaseModel):
    draft: str = Field(min_length=8, max_length=64)


class FamilyLinkIn(BaseModel):
    relation: str = Field(max_length=20)
    relative_id: Optional[int] = None              # another saved client (has a chart)
    name: str = Field("", max_length=200)          # a relative without their own chart
    label: str = Field("", max_length=60)          # for "other"
    gender: Optional[str] = Field(None, max_length=20)
    rotation: Optional[str] = Field(None, max_length=40)   # None = the relation's default; "" = no rotation
    notes: str = Field("", max_length=1000)

    @field_validator("name", "label", "notes")
    @classmethod
    def _s(cls, v):
        return " ".join(v.split()) if v else ""

    @model_validator(mode="after")
    def _who(self):
        if self.relative_id is None and not self.name:
            raise ValueError("choose a saved client or type the relative's name")
        if self.relation == "other" and not self.label:
            raise ValueError("give a label for 'other' (for example 'cousin')")
        return self


class DashaPeriod(BaseModel):
    lords: list[str] = Field(min_length=1, max_length=4)
    start_jd: float
    end_jd: float
    tz: str = Field("UTC", max_length=64)

    @field_validator("lords")
    @classmethod
    def _l(cls, v):
        if any(x not in DASHA_SEQUENCE for x in v):
            raise ValueError("unknown dasha lord")
        return v

    @model_validator(mode="after")
    def _range(self):
        if not (math.isfinite(self.start_jd) and math.isfinite(self.end_jd)
                and 0 < self.start_jd < self.end_jd < 1e7):
            raise ValueError("bad period range")
        return self


# ---------------- batch 2: Today, Muhurat, Yearly forecast
class PlaceOpt(BaseModel):
    """Optional place (empty = the ruling-planet place from Settings)."""
    lat: Optional[float] = Field(None, ge=-90, le=90)
    lon: Optional[float] = Field(None, ge=-180, le=180)
    tz: Optional[str] = Field(None, max_length=64)
    label: Optional[str] = Field(None, max_length=300)


class TodayRequest(PlaceOpt):
    date: Optional[str] = None                   # YYYY-MM-DD local at the place; empty = today
    time: Optional[str] = Field(None, max_length=8)   # HH:MM; empty = now (today) or 12:00 (another date)
    days: int = Field(7, ge=1, le=14)            # length of the "week ahead" strip

    @field_validator("date")
    @classmethod
    def _d(cls, v):
        return _iso_date(v)

    @field_validator("time")
    @classmethod
    def _t(cls, v):
        return norm_time(v) if v and str(v).strip() else None


class MuhuratRequest(PlaceOpt):
    type: str = Field(max_length=30)
    date_from: str
    date_to: str
    exclude_night: bool = True
    weekdays: list[int] = Field(default_factory=lambda: list(range(7)), max_length=7)
    proceed: bool = False                         # search although the natal promise is NO (caution shown)
    limit: int = Field(10, ge=1, le=20)
    wait: bool = False                            # run in the request (tests); default: background job

    @field_validator("date_from", "date_to")
    @classmethod
    def _d(cls, v):
        out = _iso_date(v)
        if not out:
            raise ValueError("date required (YYYY-MM-DD)")
        return out


class MuhuratSave(BaseModel):
    search: dict
    window: dict


class YearlyRequest(BaseModel):
    start_month: Optional[str] = Field(None, max_length=7)     # YYYY-MM; empty = next month
    events: Optional[list[str]] = Field(None, max_length=12)
    polish: bool = False                          # local-AI wording of the monthly paragraphs (guarded)
    mode: str = Field("pdf", max_length=10)       # pdf | print
    wait: bool = False

    @field_validator("start_month")
    @classmethod
    def _m(cls, v):
        if v is None or not str(v).strip():
            return None
        if not re.fullmatch(r"\d{4}-\d{2}", v.strip()) or not 1 <= int(v[5:7]) <= 12:
            raise ValueError("start month must be YYYY-MM")
        return v.strip()


# ---------------- batch 3: marriage matching, birth-time helper
class MatchingRequest(BaseModel):
    partner_id: int
    anchor_date: Optional[str] = None             # empty = today
    range_years: float = Field(5.0, gt=0, le=15)

    @field_validator("anchor_date")
    @classmethod
    def _d(cls, v):
        return _iso_date(v)


class BirthTimeEvent(BaseModel):
    event_id: str = Field(max_length=40)
    date: str

    @field_validator("date")
    @classmethod
    def _d(cls, v):
        out = _iso_date(v)
        if not out:
            raise ValueError("date required (YYYY-MM-DD)")
        return out


class BirthTimeRequest(BaseModel):
    span_minutes: int = Field(rules_rectify.SPAN_DEFAULT, ge=rules_rectify.SPAN_MIN, le=rules_rectify.SPAN_MAX)
    events: list[BirthTimeEvent] = Field(default_factory=list, max_length=rules_rectify.MAX_EVENTS)
    judgement: Optional[RPRequest] = None         # moment of judgement for the ruling planets; empty = now
    wait: bool = False


class BirthTimeCompare(BaseModel):
    time: str = Field(max_length=8)

    @field_validator("time")
    @classmethod
    def _t(cls, v):
        return norm_time(v)


# ------------------------------------------------------------------ app
class TeaserIn(BaseModel):
    items: list = Field(default_factory=list, max_length=8)
    area: str = "family"
    seed: int = 0


def create_app(clients_db: Path = DATA / "clients.sqlite", settings_path: Path = DATA / "settings.json",
               places_db: Path = PLACES_DB, llm_factory=None, pdf_renderer=None,
               public: Optional[pub.Config] = None) -> FastAPI:
    """llm_factory(settings_dict) -> client with chat/stream_chat/health/warmup (tests inject a fake).
    pdf_renderer(url) -> PDF bytes (default: headless Edge; tests inject a fake).
    public: serve strangers over the internet, each with their own temporary data (app/public.py)."""
    guests = pub.Guests(public) if public else None
    if public and pdf_renderer is None:
        def pdf_renderer(url):          # no server-side browser: the visitor's own Print dialog makes the PDF
            raise pdfreport.PDFError("use your browser's Print dialog to save as PDF")
    pdf_renderer = pdf_renderer or pdfreport.render_pdf
    app = FastAPI(title="KP Astrology", docs_url=None, redoc_url=None, openapi_url="/api/openapi.json")
    store = pub.Proxy(0) if public else ClientStore(clients_db)
    settings_store = pub.Proxy(1) if public else SettingsStore(settings_path)
    allowed_hosts = ALLOWED_HOSTS | ({public.host} if public else set())
    places = PlaceIndex(places_db)
    app.state.clients, app.state.settings, app.state.places = store, settings_store, places
    drafts = jr.DraftCache()                   # unsaved journal entries (autosave switched off)
    jobs = Jobs()                              # batch 2: Muhurat scans and yearly booklets (in memory)
    app.state.jobs = jobs
    def _default_llm(s):
        c = LLMClient(s["llm_base_url"], s["llm_model"])
        c.ensure_model()                    # saved model deleted from LM Studio -> use the best one that is there
        return c
    if public:
        llm_factory = llm_factory or (lambda _s: pub.CloudLLM(public, guests.limits))
    llm_factory = llm_factory or _default_llm

    @app.middleware("http")
    async def guard(request: Request, call_next):
        host = (request.headers.get("host") or "").rsplit(":", 1)[0].strip("[]")
        if host not in allowed_hosts:          # DNS-rebinding protection
            return JSONResponse({"detail": "forbidden host"}, status_code=403)
        origin = request.headers.get("origin")
        if origin and origin != "null" and urlsplit(origin).hostname not in allowed_hosts:
            return JSONResponse({"detail": "cross-origin request refused"}, status_code=403)
        if request.method in ("POST", "PUT", "PATCH") and request.url.path.startswith("/api/"):
            if not (request.headers.get("content-type") or "").startswith("application/json"):
                return JSONResponse({"detail": "Content-Type must be application/json"}, status_code=415)
        sid = pub.session_id(request) if public else ""
        if public and request.url.path.startswith("/api/"):
            size = request.headers.get("content-length", "")
            if request.method in ("POST", "PUT", "PATCH") and not (size.isdigit() and int(size) <= pub.MAX_BODY):
                return JSONResponse({"detail": "request too large"}, status_code=413)
            try:
                ip = pub.client_ip(request)
                # report jobs are fetched by their own secret token and need no guest data
                if not request.url.path.startswith("/api/report/jobs/"):
                    pub.current.set(guests.stores(sid, ip))
                guests.check(ip, request.method, request.url.path)
            except pub.Refused as e:
                return JSONResponse({"detail": e.detail}, status_code=e.status)
        resp = await call_next(request)
        if public:          # sent every time, so it expires only after the same idle time as the data
            # lax, not strict: arriving from a link elsewhere must not replace the visitor's cookie
            resp.set_cookie(pub.COOKIE, sid, max_age=int(public.hours * 3600), httponly=True, samesite="lax",
                            secure=public.host not in ALLOWED_HOSTS)
        resp.headers["Content-Security-Policy"] = CSP
        resp.headers["X-Content-Type-Options"] = "nosniff"
        resp.headers["Referrer-Policy"] = "no-referrer"
        resp.headers["Cache-Control"] = "no-store" if request.url.path.startswith("/api/") else "no-cache"
        return resp

    @app.exception_handler(PlacidusError)
    async def _placidus(_req, exc):
        return JSONResponse({"detail": str(exc), "kind": "placidus"}, status_code=422)

    def current_settings(overrides: Optional[dict] = None):
        s = settings_store.get()
        for k, v in (overrides or {}).items():
            if v is not None:
                s[k] = v
        try:
            return s, engine_settings(s)
        except (ValueError, TypeError) as e:
            raise HTTPException(422, f"invalid settings: {e}")

    def chart_payload(b: dict, overrides: Optional[dict] = None) -> dict:
        _, es = current_settings(overrides)
        spec = tz_spec(b["tz"], b.get("utc_offset"))
        try:
            chart = clean(compute_chart(b.get("name") or "", b["birth_date"], b["birth_time"],
                                        b["lat"], b["lon"], spec, es))
        except PlacidusError:
            raise
        except ValueError as e:
            raise HTTPException(422, str(e))
        tzinfo = parse_tz(spec)
        now_jd = jd_from_datetime(datetime.now(timezone.utc))
        return {
            "chart": chart,
            "extras": clean(chart_extras(chart)),
            "input": {**{k: b.get(k) for k in ("name", "birth_date", "birth_time", "place", "lat", "lon",
                                               "tz", "utc_offset")},
                      "tz_spec": spec if isinstance(spec, str) else b["utc_offset"]},
            "now_jd": now_jd,
            "dasha_now": clean(period_at(chart["dasha"], now_jd, 5, tzinfo)),
        }

    # ---------------- places
    def my_place_row(r: dict) -> dict:
        return {"id": f"my-{r['id']}", "my_place_id": r["id"], "name": r["label"].split(",")[0], "label": r["label"],
                "lat": r["lat"], "lon": r["lon"], "tz": r["tz"], "saved": True,
                "lat_dms": format_dms(r["lat"], "lat"), "lon_dms": format_dms(r["lon"], "lon")}

    @app.get("/api/places")
    def search_places(q: str = Query("", max_length=100), limit: int = Query(15, ge=1, le=50)):
        """Saved "My places" first (marked saved), then the GeoNames matches."""
        mine = [my_place_row(r) for r in store.my_places(q, limit)] if (q or "").strip() else []
        if not places.available:
            if mine:
                return {"results": mine}
            raise HTTPException(503, "places database not built: run  python -m app.build_places")
        return {"results": (mine + places.search(q, limit))[:limit]}

    @app.get("/api/places/mine")
    def list_my_places():
        return {"places": [my_place_row(r) for r in store.my_places("", 500)]}

    @app.post("/api/places/mine", status_code=201)
    def save_my_place(p: MyPlace):
        return my_place_row(store.my_place_save(p.model_dump()))

    @app.delete("/api/places/mine/{pid}")
    def delete_my_place(pid: int):
        if not store.my_place_delete(pid):
            raise HTTPException(404, "saved place not found")
        return {"deleted": pid}

    # ---------------- clients
    @app.get("/api/clients")
    def list_clients(q: str = Query("", max_length=200)):
        return {"clients": store.list(q)}

    @app.post("/api/clients", status_code=201)
    def create_client(c: ClientIn):
        return store.create(c.model_dump())

    @app.get("/api/clients/{cid}")
    def get_client(cid: int):
        c = store.get(cid)
        if not c:
            raise HTTPException(404, "client not found")
        return c

    @app.put("/api/clients/{cid}")
    def update_client(cid: int, c: ClientIn):
        out = store.update(cid, c.model_dump())
        if not out:
            raise HTTPException(404, "client not found")
        return out

    @app.delete("/api/clients/{cid}")
    def delete_client(cid: int):
        if not store.delete(cid):
            raise HTTPException(404, "client not found")
        return {"deleted": cid}

    # ---------------- charts
    @app.get("/api/clients/{cid}/chart")
    def client_chart(cid: int, ayanamsa: Optional[str] = None, node: Optional[str] = None,
                     nutation: Optional[bool] = None, year_days: Optional[float] = None,
                     custom_value: Optional[float] = None):
        c = store.get(cid)
        if not c:
            raise HTTPException(404, "client not found")
        out = chart_payload(c, {"ayanamsa": ayanamsa, "node": node, "ayanamsa_nutation": nutation,
                                "year_days": year_days, "custom_value": custom_value})
        out["client"] = c
        return out

    @app.post("/api/chart")
    def raw_chart(req: ChartRequest):
        ov = req.settings.model_dump() if req.settings else None
        return chart_payload(req.model_dump(exclude={"settings"}), ov)

    @app.post("/api/dasha/expand")
    def dasha_expand(p: DashaPeriod):
        try:
            tzinfo = parse_tz(normalize_offset(p.tz) if _OFFSET_RE.match(p.tz.strip()) else check_tz(p.tz))
        except ValueError as e:
            raise HTTPException(422, str(e))
        period = {"level": len(p.lords), "lords": p.lords, "start_jd": p.start_jd, "end_jd": p.end_jd}
        return {"periods": clean(expand_dasha(period, tzinfo))}

    @app.get("/api/ruling-planets")
    def rp_now(lat: Optional[float] = Query(None, ge=-90, le=90), lon: Optional[float] = Query(None, ge=-180, le=180),
               tz: Optional[str] = Query(None, max_length=64), label: Optional[str] = Query(None, max_length=300)):
        s, es = current_settings()
        place = dict(s["rp_place"])
        if lat is not None and lon is not None and tz:
            place = {"label": label or f"{lat:.4f}, {lon:.4f}", "lat": lat, "lon": lon, "tz": tz}
        try:
            tzinfo = parse_tz(normalize_offset(place["tz"]) if _OFFSET_RE.match(place["tz"]) else check_tz(place["tz"]))
        except ValueError as e:
            raise HTTPException(422, str(e))
        now = datetime.now(tzinfo).replace(microsecond=0)
        nc = compute_chart("RP", now.date().isoformat(), now.time().isoformat(), place["lat"], place["lon"],
                           tzinfo, es)
        return {"place": place, "now": now.isoformat(),
                "rp": clean(ruling_planets(now, place["lat"], place["lon"], es)),
                "nodes": {n: {k: v for k, v in r.items() if k in ("sign_lord", "star_lord", "short")}
                          for n, r in node_represents(nc).items()}}

    # ---------------- predictions (kp_rules, Master Protocol v4.0)
    def _tzinfo(spec: str):
        return parse_tz(normalize_offset(spec) if _OFFSET_RE.match(spec.strip()) else check_tz(spec))

    def client_or_404(cid: int) -> dict:
        c = store.get(cid)
        if not c:
            raise HTTPException(404, "client not found")
        return c

    @app.get("/api/events")
    def list_events():
        s = settings_store.get()
        sens = bool(s.get("show_sensitive_events"))
        return {"categories": rules.catalog(include_sensitive=sens), "sensitive_enabled": sens,
                "custom_allowed": True, "relations": rules.relations_catalog()}

    # ---------------- horary (prashna)
    def horary_place(h: HoraryIn) -> dict:
        s = settings_store.get()
        if h.lat is not None and h.lon is not None and h.tz:
            return {"label": h.label or f"{h.lat:.4f}, {h.lon:.4f}", "lat": h.lat, "lon": h.lon, "tz": h.tz}
        return dict(s["rp_place"])

    def horary_payload(h: HoraryIn) -> dict:
        _, es = current_settings()
        place = horary_place(h)
        try:
            tzinfo = _tzinfo(place["tz"])
        except ValueError as e:
            raise HTTPException(422, f"horary place: {e}")
        when = (datetime.fromisoformat(h.datetime).replace(tzinfo=tzinfo) if h.datetime
                else datetime.now(tzinfo).replace(microsecond=0))
        try:
            chart = clean(horary_chart(h.number, when, place["lat"], place["lon"], es, name=f"Horary #{h.number}"))
        except PlacidusError:
            raise
        except ValueError as e:
            raise HTTPException(422, str(e))
        now_jd = jd_from_datetime(datetime.now(timezone.utc))
        return {"chart": chart, "extras": clean(chart_extras(chart)), "now_jd": now_jd,
                "dasha_now": clean(period_at(chart["dasha"], now_jd, 5, tzinfo)),
                "input": {"name": f"Horary #{h.number}", "place": place["label"], "lat": place["lat"],
                          "lon": place["lon"], "tz": place["tz"], "tz_spec": place["tz"],
                          "birth_date": when.date().isoformat(), "birth_time": when.time().isoformat()},
                "horary": {"number": h.number, "datetime": when.replace(tzinfo=None).isoformat(),
                           "lat": place["lat"], "lon": place["lon"], "tz": place["tz"], "label": place["label"],
                           "question": h.question}}

    # ---------------- PDF client report (headless Edge, offline)
    @app.post("/api/clients/{cid}/report")
    def client_report(cid: int, req: ReportRequest, request: Request):
        c = client_or_404(cid)
        s = settings_store.get()
        data = chart_payload(c)
        payload = {**data, "client": c, "style": req.style, "parts": req.parts.model_dump(),
                   "lang": answer_lang(settings_store.get().get("llm_language")),
                   "analyses": [a.model_dump() for a in req.analyses],
                   "header": {k: s.get(k, "") for k in REPORT_KEYS},
                   "generated": datetime.now().astimezone().replace(microsecond=0).isoformat()}
        token = pdfreport.put_job(payload)
        base = str(request.base_url).rstrip("/")
        page = f"/report.html?job={token}"
        if req.mode == "print":
            return {"status": "print", "url": page}
        try:
            pdf = pdf_renderer(f"{base}{page}")
        except pdfreport.PDFError as e:
            return JSONResponse({"status": "fallback", "url": page + "&print=1", "reason": str(e)})
        safe = re.sub(r"[^A-Za-z0-9._-]+", "_", c["name"]).strip("_")[:60] or "client"
        return Response(pdf, media_type="application/pdf",
                        headers={"Content-Disposition": f'attachment; filename="KP_report_{safe}.pdf"'})

    @app.get("/api/report/jobs/{token}")
    def report_job(token: str):
        script = token.endswith(".js")
        j = pdfreport.get_job(token[:-3] if script else token)
        if j is None:
            if script:
                return Response("window.__KP_REPORT = null;", media_type="text/javascript")
            raise HTTPException(404, "report job expired or unknown — generate the report again")
        if script:          # the job as a classic script, loaded by report.html before report.js runs
            return Response("window.__KP_REPORT = " + json.dumps(j, ensure_ascii=True) + ";",
                            media_type="text/javascript")
        return j

    @app.get("/report.html")
    def report_page(job: str = Query("", max_length=100)):
        """report.html with the job's data script inserted, so the report is complete at the load event."""
        html = (STATIC / "report.html").read_text(encoding="utf-8")
        if re.fullmatch(r"[A-Za-z0-9_-]{8,100}", job or ""):
            html = html.replace('<script type="module" src="js/report.js"></script>',
                                f'<script src="/api/report/jobs/{job}.js"></script>\n  '
                                '<script type="module" src="js/report.js"></script>')
        return HTMLResponse(html)

    @app.post("/api/transits")
    def transits(req: TransitRequest):
        """Sidereal positions of the nine planets at a moment (default now at the Settings place), with
        sign/star/sub lords and, for a client, the natal (Placidus) house each falls in."""
        s, es = current_settings()
        place = dict(s["rp_place"])
        if req.lat is not None and req.lon is not None and req.tz:
            place = {"label": req.label or f"{req.lat:.4f}, {req.lon:.4f}", "lat": req.lat, "lon": req.lon, "tz": req.tz}
        c = client_or_404(req.client_id) if req.client_id is not None else None
        try:
            tzinfo = _tzinfo(place["tz"])
            when = (datetime.fromisoformat(req.datetime).replace(tzinfo=tzinfo) if req.datetime
                    else datetime.now(tzinfo).replace(microsecond=0))
        except ValueError as e:
            raise HTTPException(422, str(e))
        cusps = [x["longitude"] for x in chart_payload(c)["chart"]["cusps"]] if c else None
        jd = jd_from_datetime(when)
        rows = clean(transit_positions(jd, es, cusps))
        return {"moment": when.isoformat(), "place": place, "positions": rows,
                "client": {"id": c["id"], "name": c["name"]} if c else None,
                "ayanamsa": es.ayanamsa, "node": es.node}

    @app.post("/api/horary/chart")
    def horary_chart_api(h: HoraryIn):
        return horary_payload(h)

    @app.get("/api/clients/{cid}/horary")
    def horary_list(cid: int):
        client_or_404(cid)
        return {"records": store.horary_list(cid)}

    @app.post("/api/clients/{cid}/horary", status_code=201)
    def horary_save(cid: int, h: HoraryIn):
        client_or_404(cid)
        p = horary_payload(h)["horary"]           # resolves now / default place exactly as cast
        return store.horary_create(cid, {"number": p["number"], "moment": p["datetime"], "tz": p["tz"],
                                         "place": p["label"], "lat": p["lat"], "lon": p["lon"],
                                         "question": h.question})

    @app.delete("/api/clients/{cid}/horary/{hid}")
    def horary_delete(cid: int, hid: int):
        if not store.horary_delete(cid, hid):
            raise HTTPException(404, "horary record not found")
        return {"deleted": hid}

    def subject_chart(c: Optional[dict], horary: Optional[HoraryIn]) -> tuple[dict, str]:
        """The chart a question is judged on: the client's natal chart or a horary chart."""
        if horary is not None:
            ch = horary_payload(horary)["chart"]
            who = (f"{c['name']} — " if c else "") + f"Horary #{horary.number}"
            return ch, who
        if c is None:
            raise HTTPException(422, "a horary chart (horary: {...}) is required here")
        return chart_payload(c)["chart"], c["name"]

    def rotation_of(r: Optional[RotationIn], relation: Optional[str] = None, house: Optional[int] = None):
        try:
            if r is not None:
                return rules.resolve_rotation(r.relation, r.house)
            return rules.resolve_rotation(relation, house)
        except rules.RotationError as e:
            raise HTTPException(422, str(e))

    def client_age(c: Optional[dict], anchor, chart: dict) -> Optional[float]:
        """The client's age at the anchor date (today when none) - only to choose follow-up questions (B2-A2)."""
        if not c:
            return None
        d = anchor if isinstance(anchor, date) else (date.fromisoformat(anchor) if anchor else
                                                     rules_common.today_in(rules_common.chart_tz(chart)))
        return age_on(c.get("birth_date"), d)

    def who_with(who: str, rot: Optional[dict]) -> str:
        return (f"{who} — {rot['label']} (rotated: {rules_common.ordinal(rot['house'])} house as 1st)"
                if rot else who)

    def first_name(c: Optional[dict]) -> Optional[str]:
        n = str((c or {}).get("name") or "").strip().split()
        return n[0] if n else None

    def guided_for(c: Optional[dict], a: dict):
        """The guided reading (five parts) in en / hinglish / hi / kn; never allowed to break the answer."""
        try:
            return clean(rules_guided.build_all(a, first_name(c), rules_guided.seed_for((c or {}).get("id"), a)))
        except Exception as e:                       # pragma: no cover
            return {"error": f"{type(e).__name__}: {e}"}

    @app.post("/api/clients/{cid}/predict")
    def predict(cid: int, req: PredictRequest):
        return do_predict(client_or_404(cid), req)

    @app.post("/api/horary/predict")
    def horary_predict(req: PredictRequest):
        return do_predict(None, req)

    # ---------------- question journal (batch 1)
    def journal_record(c: Optional[dict], entry: dict) -> Optional[dict]:
        """Save the entry (autosave on) or keep it as a draft for the 'Save to journal' button."""
        if c is None:
            return None
        if settings_store.get().get("journal_autosave", True):
            e = store.journal_create(c["id"], entry)
            return {"saved": True, "id": e["id"]}
        return {"saved": False, "draft": drafts.put(c["id"], entry)}

    def journal_request(req, chart: dict) -> dict:
        """The engine request as it can be re-run later: a horary 'now' / default place is pinned to the
        moment and place actually cast."""
        rq = req.model_dump(exclude={"source", "question"}, exclude_none=True)
        h = getattr(req, "horary", None)
        if h is not None:
            place = horary_place(h)
            rq["horary"] = {"number": h.number, "datetime": chart["moment"]["local"][:19], "lat": place["lat"],
                            "lon": place["lon"], "tz": place["tz"], "label": place["label"], "question": h.question}
        return rq

    def journal_source(req_source: Optional[str], horary) -> str:
        if horary is not None:
            return "horary"
        return req_source if req_source in jr.SOURCES else "predictions"

    def predict_question(a: dict, req: PredictRequest) -> str:
        if req.question:
            return req.question
        q = a["event"]["label"]
        rd = a["input_lock"].get("rotation_detail")
        if rd:
            q += f" — {rd['label']}"
        if req.event_date:
            q += f" — did it happen on {req.event_date}?"
        return q

    def do_predict(c: Optional[dict], req: PredictRequest, rerun_of: Optional[int] = None):
        s, es = current_settings()
        chart, who = subject_chart(c, req.horary)
        rot = rotation_of(req.rotation)
        rp = None
        if req.ruling_planets is not None:
            r = req.ruling_planets
            place = dict(s["rp_place"])
            if r.lat is not None and r.lon is not None and r.tz:
                place = {"label": r.label or f"{r.lat:.4f}, {r.lon:.4f}", "lat": r.lat, "lon": r.lon, "tz": r.tz}
            try:
                tzinfo = _tzinfo(place["tz"])
                when = (datetime.fromisoformat(r.datetime).replace(tzinfo=tzinfo) if r.datetime
                        else datetime.now(tzinfo).replace(microsecond=0))
                rp = clean(rules.ruling_at(when, place["lat"], place["lon"], tzinfo, es, place["label"]))
            except ValueError as e:
                raise HTTPException(422, f"ruling planets: {e}")
        try:
            analysis = rules.analyze_event(
                chart, req.event_id, custom=req.custom.model_dump() if req.custom else None,
                cusp_override=req.cusp_override, cusp_option=req.cusp_option,
                # rotated: the client's stored gender is not the relative's -> only an explicit gender counts
                gender=req.gender or (None if rot else (c or {}).get("gender")),
                anchor=date.fromisoformat(req.anchor_date) if req.anchor_date else None,
                range_years=req.range_years, rp=rp,
                allow_sensitive=bool(s.get("show_sensitive_events")), subject=who_with(who, rot), rotation=rot,
                event_date=date.fromisoformat(req.event_date) if req.event_date else None,
                age=client_age(c, req.anchor_date, chart))
        except rules.EventError as e:
            raise HTTPException(422, str(e))
        analysis = clean(analysis)
        analysis["guided"] = guided_for(c, analysis)
        journal = None
        if c is not None:
            request = journal_request(req, chart)
            entry = jr.event_entry(analysis, source=journal_source(req.source, req.horary),
                                   question=predict_question(analysis, req), request=request,
                                   settings=jr.fingerprint(s, None if req.horary else c),
                                   lang=answer_lang(s.get("llm_language")))
            if rerun_of:
                entry["options"]["rerun_of"] = rerun_of
            journal = journal_record(c, entry)
        return {"analysis": analysis, "text": rules.render_text(analysis),
                "ask_next": ask_next_for(analysis, allow_sensitive=bool(s.get("show_sensitive_events")),
                                         gender_known=bool(c and c.get("gender") and not rot)),
                "client": {"id": c["id"], "name": c["name"], "gender": c.get("gender")} if c else None,
                "journal": journal}

    @app.post("/api/clients/{cid}/reading")
    def reading(cid: int, req: ReadingRequest):
        return do_reading(client_or_404(cid), req)

    @app.post("/api/horary/reading")
    def horary_reading(req: ReadingRequest):
        return do_reading(None, req)

    def do_reading(c: Optional[dict], req: ReadingRequest, rerun_of: Optional[int] = None):
        chart, who = subject_chart(c, req.horary)
        rot = rotation_of(req.rotation)
        r = clean(rules.general_reading(chart, date.fromisoformat(req.anchor_date) if req.anchor_date else None,
                                        subject=who_with(who, rot), rotation=rot,
                                        age=client_age(c, req.anchor_date, chart)))
        s = settings_store.get()
        journal = None
        if c is not None:
            entry = jr.reading_entry(r, source=journal_source(req.source, req.horary),
                                     question=req.question or ("General life reading" + (
                                         f" — {rot['label']}" if rot else "")),
                                     request=journal_request(req, chart),
                                     settings=jr.fingerprint(s, None if req.horary else c),
                                     lang=answer_lang(s.get("llm_language")))
            if rerun_of:
                entry["options"]["rerun_of"] = rerun_of
            journal = journal_record(c, entry)
        return {"reading": r, "text": rules.render_text(r),
                "ask_next": ask_next_for(r, allow_sensitive=bool(s.get("show_sensitive_events")),
                                         gender_known=bool(c and c.get("gender") and not rot)),
                "client": {"id": c["id"], "name": c["name"]} if c else None, "journal": journal}

    # ---------------- journal endpoints
    def journal_view(e: dict) -> dict:
        return {**e, "window_check": jr.window_check(e)}

    @app.get("/api/clients/{cid}/journal")
    def journal_list(cid: int):
        client_or_404(cid)
        entries = store.journal_list(cid)
        return {"entries": [journal_view(e) for e in entries], "summary": jr.track_record(entries),
                "autosave": bool(settings_store.get().get("journal_autosave", True))}

    @app.get("/api/clients/{cid}/journal/{jid}")
    def journal_get(cid: int, jid: int):
        e = store.journal_get(cid, jid)
        if not e:
            raise HTTPException(404, "journal entry not found")
        return journal_view(e)

    @app.post("/api/clients/{cid}/journal", status_code=201)
    def journal_save_draft(cid: int, d: DraftIn):
        client_or_404(cid)
        entry = drafts.pop(cid, d.draft)
        if entry is None:
            raise HTTPException(404, "this answer is no longer held for saving — ask the question again")
        e = store.journal_create(cid, entry)
        return {"saved": True, "id": e["id"]}

    @app.delete("/api/clients/{cid}/journal/{jid}")
    def journal_delete(cid: int, jid: int):
        if not store.journal_delete(cid, jid):
            raise HTTPException(404, "journal entry not found")
        return {"deleted": jid}

    @app.put("/api/clients/{cid}/journal/{jid}/outcome")
    def journal_outcome(cid: int, jid: int, o: OutcomeIn):
        e = store.journal_outcome(cid, jid, o.outcome, o.date, o.note)
        if not e:
            raise HTTPException(404, "journal entry not found")
        e.pop("analysis", None)
        return journal_view(e)

    @app.post("/api/clients/{cid}/journal/{jid}/again")
    def journal_again(cid: int, jid: int):
        """Re-run the saved engine request with today as the start date (the result is journaled too)."""
        c = client_or_404(cid)
        e = store.journal_get(cid, jid)
        if not e:
            raise HTTPException(404, "journal entry not found")
        if e["kind"] == "muhurat":
            raise HTTPException(422, "a saved muhurat window is not re-run — search again in the Muhurat tab")
        if e["kind"] == "matching":
            raise HTTPException(422, "a saved matching is not re-run — match again in the Matching tab")
        rq = dict(e["request"] or {})
        rq.pop("anchor_date", None)
        src = e["source"] if e["source"] == "horary" else "predictions"
        try:
            if e["kind"] == "reading":
                out = do_reading(c, ReadingRequest(**rq, source=src, question=e["question"]), rerun_of=jid)
                return {"kind": "reading", **out}
            out = do_predict(c, PredictRequest(**rq, source=src, question=e["question"]), rerun_of=jid)
        except ValueError as ex:          # pydantic ValidationError is a ValueError
            raise HTTPException(422, f"this entry cannot be re-run: {ex}")
        return {"kind": "event", **out}

    # ---------------- life timeline (batch 1)
    @app.get("/api/clients/{cid}/timeline")
    def timeline(cid: int):
        c = client_or_404(cid)
        data = chart_payload(c)
        flags = [{"id": e["id"], "label": e["event_label"] or e["question"], "question": e["question"],
                  "phrase": e["verdict_phrase"], "start": e["primary_start"], "end": e["primary_end"]}
                 for e in store.journal_list(cid) if e.get("primary_start") and e.get("primary_end")]
        out = timeline_data(data["chart"], data["now_jd"], flags)
        out["current"] = [{"lord": p["lords"][-1], "lords": p["lords"], "start": p["start"], "end": p["end"],
                           "level": p["level"]} for p in (data["dasha_now"] or [])[:3]]
        return out

    # ---------------- family view (batch 1)
    def chart_facts(c: dict) -> dict:
        try:
            d = chart_payload(c)
        except Exception as e:             # an impossible chart (e.g. Placidus at the pole) - show the card anyway
            return {"error": str(getattr(e, "detail", e))}
        ch = d["chart"]
        mo = next((p for p in ch["planets"] if p["planet"] == "Moon"), None)
        chain = d["dasha_now"] or []
        return {"lagna": ch["cusps"][0]["sign"], "moon_star": mo["nakshatra"] if mo else None,
                "dasha": [{"lord": p["lords"][-1], "end": p["end"]} for p in chain[:3]]}

    def family_view(cid: int) -> list[dict]:
        out = []
        for l in store.family_links(cid):
            if l["client_id"] == cid:
                rel = store.get(l["relative_id"]) if l["relative_id"] else None
                relation, rot = l["relation"], l["rotation"]
                label = (fam.RELATION_LABELS[relation] if relation != "other"
                         else f"Other — {l['label']}" if l["label"] else "Other")
                who, direction = rel, "own"
                name = rel["name"] if rel else l["name"]
                gender = rel.get("gender") if rel else l.get("gender")
            else:
                lister = store.get(l["client_id"])
                if not lister:
                    continue
                relation, label, rot = fam.reverse(l, lister)
                who, direction, name, gender = lister, "reverse", lister["name"], lister.get("gender")
            out.append({"link_id": l["id"], "direction": direction, "relation": relation, "relation_label": label,
                        "label": l["label"], "name": name, "gender": gender, "notes": l["notes"],
                        "relative_id": who["id"] if who else None, "has_chart": who is not None,
                        "rotation": fam.rotation_info(rot), "stored_rotation": l["rotation"],
                        "facts": chart_facts(who) if who else None})
        order = {r: i for i, r in enumerate(("spouse", "father", "mother", "parent", "son", "daughter", "child",
                                             "brother", "sister", "sibling", "other"))}
        out.sort(key=lambda x: (order.get(x["relation"], 99), x["name"].lower()))
        return out

    @app.get("/api/clients/{cid}/family")
    def family_list(cid: int):
        client_or_404(cid)
        return {"relatives": family_view(cid), "relations": fam.catalog()}

    def family_check(cid: int, f: FamilyLinkIn, lid: Optional[int] = None) -> dict:
        err = fam.validate(f.relation, f.rotation or None)
        if err:
            raise HTTPException(422, err)
        data = f.model_dump()
        if f.relative_id is not None:
            if f.relative_id == cid:
                raise HTTPException(422, "a client cannot be linked to themselves")
            if not store.get(f.relative_id):
                raise HTTPException(404, "relative not found among saved clients")
            if store.family_pair_exists(cid, f.relative_id, exclude=lid):
                raise HTTPException(409, "these two clients are already linked")
            data["name"], data["gender"] = "", None       # name and gender come from the relative's own record
        data["rotation"] = fam.DEFAULT_ROTATION[f.relation] if f.rotation is None else (f.rotation or None)
        if f.relation != "other":
            data["label"] = ""
        return data

    @app.post("/api/clients/{cid}/family", status_code=201)
    def family_create(cid: int, f: FamilyLinkIn):
        client_or_404(cid)
        return store.family_create(cid, family_check(cid, f))

    @app.put("/api/clients/{cid}/family/{lid}")
    def family_update(cid: int, lid: int, f: FamilyLinkIn):
        l = store.family_get(lid)
        if not l or cid not in (l["client_id"], l["relative_id"]):
            raise HTTPException(404, "family link not found")
        if l["client_id"] != cid:
            raise HTTPException(409, "this link was made from the other client's Family tab — edit it there")
        return store.family_update(lid, family_check(cid, f, lid))

    @app.delete("/api/clients/{cid}/family/{lid}")
    def family_delete(cid: int, lid: int):
        l = store.family_get(lid)
        if not l or cid not in (l["client_id"], l["relative_id"]):
            raise HTTPException(404, "family link not found")
        store.family_delete(lid)
        return {"deleted": lid}

    # ---------------- batch 2: Today for you, Muhurat finder, Yearly forecast booklet
    def place_of(p: PlaceOpt) -> dict:
        s = settings_store.get()
        if p.lat is not None and p.lon is not None and p.tz:
            return {"label": p.label or f"{p.lat:.4f}, {p.lon:.4f}", "lat": p.lat, "lon": p.lon, "tz": p.tz}
        return dict(s["rp_place"])

    def place_tz(place: dict):
        try:
            return _tzinfo(place["tz"])
        except (ValueError, KeyError) as e:
            raise HTTPException(422, f"place: {e}")

    @app.post("/api/clients/{cid}/today")
    def today(cid: int, req: TodayRequest):
        c = client_or_404(cid)
        _, es = current_settings()
        place = place_of(req)
        tzinfo = place_tz(place)
        when = rules_daily.default_moment(date.fromisoformat(req.date) if req.date else None,
                                          datetime.strptime(req.time, "%H:%M:%S").time() if req.time else None,
                                          tzinfo)
        chart = chart_payload(c)["chart"]
        r = rules_daily.today_reading(chart, when, place["lat"], place["lon"], es, place["label"],
                                      age=age_on(c.get("birth_date"), when.date()))
        r["place"]["tz"] = place["tz"]
        return clean({"reading": r, "week": rules_daily.week(chart, when, es, req.days),
                      "client": {"id": c["id"], "name": c["name"]}})

    @app.get("/api/muhurat/types")
    def muhurat_types():
        return {"types": rules_muhurat.types_catalog(), "max_days": rules_muhurat.MAX_DAYS,
                "max_score": rules_muhurat.MAX_SCORE}

    @app.post("/api/clients/{cid}/muhurat")
    def muhurat(cid: int, req: MuhuratRequest):
        c = client_or_404(cid)
        s, es = current_settings()
        place = place_of(req)
        tzinfo = place_tz(place)
        d0, d1 = date.fromisoformat(req.date_from), date.fromisoformat(req.date_to)
        if req.type not in rules_muhurat.TYPES:
            raise HTTPException(422, f"unknown muhurat type: {req.type}")
        if d1 < d0 or (d1 - d0).days + 1 > rules_muhurat.MAX_DAYS:
            raise HTTPException(422, f"choose a range of 1 to {rules_muhurat.MAX_DAYS} days (end not before start)")
        chart = chart_payload(c)["chart"]

        def run(progress):
            r = rules_muhurat.find(chart, req.type, d0, d1, place["lat"], place["lon"], tzinfo, es,
                                   exclude_night=req.exclude_night, weekdays=req.weekdays, proceed=req.proceed,
                                   limit=req.limit, place_label=place["label"], progress=progress)
            r["place"]["tz"] = place["tz"]
            r["client"] = {"id": c["id"], "name": c["name"]}
            return clean(r)
        jid = jobs.start("muhurat", run, wait=req.wait)
        return jobs.view(jid) if req.wait else {"job": jid, "status": "running"}

    @app.get("/api/jobs/{jid}")
    def job_status(jid: str):
        v = jobs.view(jid)
        if v is None:
            raise HTTPException(404, "job expired or unknown — start it again")
        return v

    @app.get("/api/jobs/{jid}/pdf")
    def job_pdf(jid: str):
        j = jobs.get(jid)
        if j is None or not j.get("blob"):
            raise HTTPException(404, "no PDF for this job (expired, failed or not finished)")
        name = (j["result"] or {}).get("filename") or "KP_yearly_forecast.pdf"
        return Response(j["blob"], media_type="application/pdf",
                        headers={"Content-Disposition": f'attachment; filename="{name}"'})

    @app.post("/api/clients/{cid}/muhurat/journal", status_code=201)
    def muhurat_journal(cid: int, m: MuhuratSave):
        client_or_404(cid)
        try:
            entry = jr.muhurat_entry(m.search, m.window, settings=jr.fingerprint(settings_store.get(), client_or_404(cid)))
        except (KeyError, TypeError, ValueError) as e:
            raise HTTPException(422, f"not a muhurat window: {e}")
        e = store.journal_create(cid, entry)
        return {"saved": True, "id": e["id"]}

    @app.post("/api/clients/{cid}/yearly")
    def yearly_booklet(cid: int, req: YearlyRequest, request: Request):
        c = client_or_404(cid)
        s = settings_store.get()
        if req.mode not in ("pdf", "print"):
            raise HTTPException(422, "mode must be pdf or print")
        if req.start_month:
            start = date(int(req.start_month[:4]), int(req.start_month[5:7]), 1)
        else:
            t = rules_common.today_in(_tzinfo(s["rp_place"]["tz"]))
            start = date(t.year + (t.month == 12), t.month % 12 + 1, 1)
        unknown = [e for e in (req.events or []) if e not in rules_yearly.CORE_IDS]
        if unknown:
            raise HTTPException(422, f"not a booklet topic: {', '.join(unknown)}")
        allow_sens = bool(s.get("show_sensitive_events"))
        base = str(request.base_url).rstrip("/")
        ylang = answer_lang(s.get("llm_language"))
        polish = req.polish and not public and llm_status(s)["state"] in ("idle", "ready") and ylang == "en"   # AI polish: English only

        def run(progress):
            data = chart_payload(c)
            y = clean(rules_yearly.yearly(data["chart"], start, req.events, allow_sens,
                                          progress=lambda f, t: progress(0.6 * f, t),
                                          age=age_on(c.get("birth_date"), start)))
            note = ""
            if polish:
                try:
                    llm_polish_yearly(llm_factory(s), y, progress=lambda f, t: progress(0.6 + 0.2 * f, t))
                    n = sum(1 for m in y["months"] if m["paragraph_source"] == "model")
                    note = f"Local AI wording used for {n} of 12 months (the others keep the app's own text)."
                except Exception as e:             # never fail the booklet over the optional wording
                    note = f"Local AI wording unavailable ({e}); the app's own text is used."
            y["wording_note"] = note
            payload = {"kind": "yearly", "client": c, "yearly": y, "lang": ylang,
                       "chart": {"name": data["chart"]["name"], "lagna": data["chart"]["cusps"][0]["sign"]},
                       "header": {k: s.get(k, "") for k in REPORT_KEYS},
                       "generated": datetime.now().astimezone().replace(microsecond=0).isoformat()}
            token = pdfreport.put_job(payload)
            page = f"/yearly.html?job={token}"
            if req.mode == "print":
                return {"status": "print", "url": page}
            progress(0.82, "Printing the booklet with Microsoft Edge (offline)")
            try:
                pdf = pdf_renderer(f"{base}{page}")
            except pdfreport.PDFError as e:
                return {"status": "fallback", "url": page + "&print=1", "reason": str(e)}
            safe = re.sub(r"[^A-Za-z0-9._-]+", "_", c["name"]).strip("_")[:60] or "client"
            progress.job["blob"] = pdf
            return {"status": "pdf", "filename": f"KP_yearly_{safe}_{start.isoformat()[:7]}.pdf", "size": len(pdf),
                    "note": note}
        jid = jobs.start("yearly", run, wait=req.wait)
        return jobs.view(jid) if req.wait else {"job": jid, "status": "running"}

    @app.get("/yearly.html")
    def yearly_page(job: str = Query("", max_length=100)):
        html = (STATIC / "yearly.html").read_text(encoding="utf-8")
        if re.fullmatch(r"[A-Za-z0-9_-]{8,100}", job or ""):
            html = html.replace('<script type="module" src="js/yearly.js"></script>',
                                f'<script src="/api/report/jobs/{job}.js"></script>\n  '
                                '<script type="module" src="js/yearly.js"></script>')
        return HTMLResponse(html)

    # ---------------- batch 3: marriage matching (Guidance → Matching), birth-time helper (Chart → Birth time)
    def birth_of(c: dict) -> dict:
        return {"birth_date": c["birth_date"], "birth_time": c["birth_time"], "lat": c["lat"], "lon": c["lon"],
                "tz_spec": tz_spec(c["tz"], c.get("utc_offset"))}

    @app.get("/api/clients/{cid}/matching/partners")
    def matching_partners(cid: int):
        """Saved clients that can be matched with this one (spouse links first); relatives without a chart are
        listed separately because they cannot be matched."""
        client_or_404(cid)
        fam_rows = family_view(cid)
        spouses = {r["relative_id"] for r in fam_rows if r["relation"] == "spouse" and r["has_chart"]}
        others = [x for x in store.list("") if x["id"] != cid]
        partners = [{"id": x["id"], "name": x["name"], "birth_date": x["birth_date"], "gender": x.get("gender"),
                     "spouse_linked": x["id"] in spouses} for x in others]
        partners.sort(key=lambda x: (not x["spouse_linked"], x["name"].lower()))
        no_chart = [{"name": r["name"], "relation": r["relation_label"]} for r in fam_rows if not r["has_chart"]]
        return {"partners": partners, "no_chart": no_chart}

    def do_matching(cid: int, req: MatchingRequest) -> tuple:
        c = client_or_404(cid)
        if req.partner_id == cid:
            raise HTTPException(422, B3T.SELF_REFUSED)
        p = store.get(req.partner_id)
        if not p:
            raise HTTPException(404, "partner not found among saved clients")
        ca, cb = chart_payload(c)["chart"], chart_payload(p)["chart"]
        anchor = (date.fromisoformat(req.anchor_date) if req.anchor_date
                  else rules_common.today_in(rules_common.chart_tz(ca)))
        try:
            m = rules_matching.match(ca, cb, name_a=c["name"], name_b=p["name"], gender_a=c.get("gender"),
                                     gender_b=p.get("gender"), anchor=anchor, range_years=req.range_years)
        except rules_matching.MatchingError as e:
            raise HTTPException(422, str(e))
        m["client_ids"] = [c["id"], p["id"]]
        return c, p, clean(m)

    @app.post("/api/clients/{cid}/matching")
    def matching(cid: int, req: MatchingRequest):
        c, p, m = do_matching(cid, req)
        return {"matching": m, "client": {"id": c["id"], "name": c["name"]}, "partner": {"id": p["id"], "name": p["name"]}}

    @app.post("/api/clients/{cid}/matching/journal", status_code=201)
    def matching_journal(cid: int, req: MatchingRequest):
        """Re-runs the (deterministic) matching and saves it in BOTH clients' journals, marked as matching."""
        c, p, m = do_matching(cid, req)
        s = settings_store.get()
        rq = req.model_dump(exclude_none=True)
        ids = []
        for who, other in ((c, p), (p, c)):
            e = store.journal_create(who["id"], jr.matching_entry(m, partner=other["name"], partner_id=other["id"],
                                                                  request=rq, settings=jr.fingerprint(s, who)))
            ids.append({"client_id": who["id"], "id": e["id"]})
        return {"saved": True, "entries": ids}

    def judgement_rp(r: Optional[RPRequest], es) -> dict:
        s = settings_store.get()
        place = dict(s["rp_place"])
        r = r or RPRequest()
        if r.lat is not None and r.lon is not None and r.tz:
            place = {"label": r.label or f"{r.lat:.4f}, {r.lon:.4f}", "lat": r.lat, "lon": r.lon, "tz": r.tz}
        try:
            tzinfo = _tzinfo(place["tz"])
            when = (datetime.fromisoformat(r.datetime).replace(tzinfo=tzinfo) if r.datetime
                    else datetime.now(tzinfo).replace(microsecond=0))
            return clean(rules.ruling_at(when.replace(tzinfo=None), place["lat"], place["lon"], tzinfo, es,
                                         place["label"]))
        except ValueError as e:
            raise HTTPException(422, f"ruling planets: {e}")

    @app.post("/api/clients/{cid}/birthtime")
    def birth_time(cid: int, req: BirthTimeRequest):
        """Birth-time helper: candidate segments around the recorded time (suggests only; nothing is saved)."""
        c = client_or_404(cid)
        s, es = current_settings()
        allow_sens = bool(s.get("show_sensitive_events"))
        events = [e.model_dump() for e in req.events]
        try:
            rules_rectify.resolve_events(events, c.get("gender"), allow_sens, c["birth_date"])   # 422 before the job
        except rules_rectify.RectifyError as e:
            raise HTTPException(422, str(e))
        rp = judgement_rp(req.judgement, es)
        birth = birth_of(c)

        def run(progress):
            r = rules_rectify.rectify(birth, es, rp, span_minutes=req.span_minutes, events=events,
                                      gender=c.get("gender"), allow_sensitive=allow_sens, progress=progress)
            r["client"] = {"id": c["id"], "name": c["name"]}
            r["rp"]["place"]["tz"] = (s["rp_place"]["tz"] if not (req.judgement and req.judgement.tz)
                                      else req.judgement.tz)
            return clean(r)
        jid = jobs.start("birthtime", run, wait=req.wait)
        return jobs.view(jid) if req.wait else {"job": jid, "status": "running"}

    @app.post("/api/clients/{cid}/birthtime/compare")
    def birth_time_compare(cid: int, req: BirthTimeCompare):
        """What-if chart at another birth time and its key differences from the recorded chart. Never saved."""
        c = client_or_404(cid)
        _, es = current_settings()
        try:
            out = rules_rectify.compare(birth_of(c), es, req.time)
        except ValueError as e:
            raise HTTPException(422, str(e))
        out["extras"] = clean(chart_extras(out["chart"]))
        out["input"] = {"name": c["name"], "birth_date": c["birth_date"], "birth_time": req.time, "place": c.get("place")}
        return clean(out)

    # ---------------- local AI (kp_llm; wording and question understanding only)
    START_HINT = ("Start LM Studio's local server: run start.bat again, or in a terminal "
                  "`lms server start` (LM Studio → Developer → Start Server also works).")

    def llm_or_none(s: dict):
        try:
            return llm_factory(s)
        except (LLMError, ValueError):
            return None

    def llm_status(s: dict) -> dict:
        out = {"enabled": bool(s["llm_enabled"]), "base_url": s["llm_base_url"], "model": s["llm_model"],
               "language": s["llm_language"], "languages": list(LLM_LANGUAGES), "reachable": False,
               "models": [], "model_available": False, "model_loaded": False, "state": "disabled", "hint": ""}
        if public and s["llm_enabled"]:      # no health calls to the cloud: they would cost quota and time
            ok = bool(public.llm_key)
            out.update(base_url="", model=public.llm_model, reachable=ok, model_available=ok, model_loaded=ok,
                       state="ready" if ok else "not_running",
                       hint="Cloud AI ready." if ok else "The site's AI key is not set up yet.")
            return out
        if not s["llm_enabled"]:
            out["hint"] = "Local AI is switched off in Settings. The Predictions tab works without it."
            return out
        llm = llm_or_none(s)
        if llm is None:
            out.update(state="not_running", hint="The LM Studio URL in Settings is not a local address.")
            return out
        hl = llm.health()
        out.update(reachable=hl["reachable"], models=hl["models"], model_available=hl["model_available"],
                   model_loaded=hl["model_loaded"], model=hl.get("model") or s["llm_model"],
                   saved_model=s["llm_model"], fallback_from=hl.get("fallback_from"))
        switched = (f"The saved model '{hl['fallback_from']}' is no longer in LM Studio, so '{hl['model']}' is used "
                    f"instead. " if hl.get("fallback_from") else "")
        if not hl["reachable"]:
            out.update(state="not_running", hint=START_HINT)
        elif not hl["model_available"]:
            out.update(state="model_missing",
                       hint=f"Model '{s['llm_model']}' is not downloaded in LM Studio; choose another in Settings.")
        elif not hl["model_loaded"]:
            out.update(state="idle", hint=switched + "Server running; the model loads on the first question (about 15–30 s).")
        else:
            out.update(state="ready", hint=switched + "Local AI ready.")
        return out

    @app.get("/api/llm/status")
    def get_llm_status():
        return llm_status(settings_store.get())

    @app.post("/api/llm/warmup")
    def llm_warmup():
        s = settings_store.get()
        st = llm_status(s)
        if st["state"] not in ("idle", "ready"):
            return st
        try:
            llm_factory(s).warmup()
        except LLMError as e:
            return {**st, "state": "not_running", "hint": f"{e}. {START_HINT}"}
        return llm_status(s)

    def unavailable(st: dict) -> dict:
        return {"status": "unavailable", "state": st["state"],
                "message": "Local AI is not available — " + (st["hint"] or "unknown reason") +
                           " You can still use the Predictions tab's topic picker.", "llm": st}

    @app.post("/api/clients/{cid}/ask")
    def ask(cid: int, req: AskRequest):
        return do_ask(client_or_404(cid), req)

    @app.post("/api/horary/ask")
    def horary_ask(req: AskRequest):
        if req.horary is None:
            raise HTTPException(422, "a horary chart (horary: {...}) is required here")
        return do_ask(None, req)

    def do_ask(c: Optional[dict], req: AskRequest):
        s = settings_store.get()
        st = llm_status(s)
        if st["state"] not in ("idle", "ready"):
            return unavailable(st)
        llm = llm_factory(s)
        chart, who = subject_chart(c, req.horary)
        tz = rules_common.chart_tz(chart)
        today = rules_common.today_in(tz)
        if chart.get("kind") == "horary":            # horary: default time range runs from the judgement date
            today = date.fromisoformat(chart["moment"]["local"][:10])
        allow_sens = bool(s.get("show_sensitive_events"))
        gender = (c or {}).get("gender")

        def analyze(it):
            # relation -> house is decided here in code (the model never picks a house number)
            try:
                rot = rules.resolve_rotation(it.relation, it.rotation_house)
            except rules.RotationError as e:
                raise rules.EventError(str(e))
            if it.topic == ASK_GENERAL:
                r = clean(rules.general_reading(chart, it.time.anchor if it.time else None,
                                                subject=who_with(who, rot), rotation=rot,
                                                age=client_age(c, it.time.anchor if it.time else None, chart)))
                return r, rules.render_text(r)
            a = clean(rules.analyze_event(
                chart, it.topic, cusp_override=it.cusp_override, cusp_option=it.cusp_option,
                gender=it.gender if rot else (gender or it.gender), anchor=it.time.anchor,
                range_years=it.time.range_years, allow_sensitive=allow_sens, subject=who_with(who, rot),
                rotation=rot, event_date=it.event_date, event_date_precision=it.event_date_precision or "day",
                age=client_age(c, it.time.anchor, chart)))
            a["guided"] = guided_for(c, a)
            return a, rules.render_text(a)

        kw = dict(today=today, analyze=analyze, previous=[p.model_dump() for p in req.previous],
                  override=[o.model_dump() for o in req.override] if req.override else None,
                  language=s["llm_language"], allow_sensitive=allow_sens, gender_known=bool(gender),
                  indic_wording=bool(s.get("llm_indic_wording")))

        # question journal: each analysed (non-follow-up) item is saved once its wording is final
        jsrc = "horary" if req.horary is not None else ("ask-next" if req.origin == "ask-next" else "ask")
        jhor = None
        if req.horary is not None:
            hp = horary_place(req.horary)
            jhor = {"number": req.horary.number, "datetime": chart["moment"]["local"][:19], "lat": hp["lat"],
                    "lon": hp["lon"], "tz": hp["tz"], "label": hp["label"], "question": req.horary.question}

        def journal_item(it: dict, ans: Optional[dict]) -> Optional[dict]:
            if c is None or not it.get("analysis") or it.get("followup"):
                return None
            kind, rq = jr.ask_request(it["intent"], jhor)
            build = jr.reading_entry if kind == "reading" else jr.event_entry
            entry = build(it["analysis"], source=jsrc, question=req.question, request=rq,
                          settings=jr.fingerprint(s, None if req.horary else c), paragraphs=(ans or {}).get("paragraphs"),
                          answer_source="model" if (ans or {}).get("source") == "model" else "engine",
                          lang=(ans or {}).get("lang") or answer_lang(s.get("llm_language"), req.question))
            return journal_record(c, entry)

        if not req.stream:
            try:
                out = kp_llm.ask_collect(llm, req.question, **kw)
            except InterpretError as e:
                raise HTTPException(422, str(e))
            except LLMError as e:
                return unavailable({**st, "state": "not_running", "hint": f"{e}."})
            for it in out.get("items") or []:
                it["journal"] = journal_item(it, it.get("answer"))
            return {**out, "client": {"id": c["id"], "name": c["name"]} if c else None}

        def sse():
            items = {}
            try:
                for ev in kp_llm.ask_events(llm, req.question, **kw):
                    yield f"event: {ev['type']}\ndata: {json.dumps(ev, ensure_ascii=False)}\n\n"
                    if ev["type"] == "understood":
                        items = {it["index"]: it for it in ev["items"]}
                    elif ev["type"] == "answer" and ev["index"] in items:
                        try:
                            j = journal_item(items[ev["index"]], ev)
                        except Exception as e:      # never break the answer stream over the journal
                            j = {"saved": False, "error": f"could not save to the journal: {e}"}
                        if j:
                            yield ("event: journal\ndata: " +
                                   json.dumps({"type": "journal", "index": ev["index"], **j}) + "\n\n")
            except InterpretError as e:
                yield f"event: error\ndata: {json.dumps({'type': 'error', 'message': str(e)})}\n\n"
            except LLMError as e:
                msg = unavailable({**st, "state": "not_running", "hint": f"{e}."})["message"]
                yield f"event: error\ndata: {json.dumps({'type': 'error', 'message': msg})}\n\n"
        return StreamingResponse(sse(), media_type="text/event-stream", headers={"X-Accel-Buffering": "no"})

    # ---------------- guided reading: teasers for "Ask next", "Your reading so far", Ask opener
    @app.post("/api/clients/{cid}/teasers")
    def teasers(cid: int, req: TeaserIn):
        c = client_or_404(cid)
        s, _ = current_settings()
        chart = chart_payload(c)["chart"]
        age = client_age(c, None, chart)

        def analyze(topic, relation):
            rot = rotation_of(None, relation) if relation else None
            if topic in rules.EVENTS_BY_ID and rules.EVENTS_BY_ID[topic].sensitive:
                raise ValueError("sensitive events are never teased")
            return rules.analyze_event(chart, topic, gender=None if rot else c.get("gender"), rotation=rot,
                                       allow_sensitive=False, age=age)
        area = req.area if req.area in rules_guided.AREAS else "family"
        return clean(rules_guided.teasers(chart, req.items, analyze, area, req.seed))

    @app.get("/api/clients/{cid}/explore")
    def explore(cid: int):
        c = client_or_404(cid)
        chart = chart_payload(c)["chart"]
        return clean(rules_guided.explore(store.journal_list(cid), client_age(c, None, chart), first_name(c)))

    # ---------------- settings / about
    @app.get("/api/settings")
    def get_settings():
        return {"settings": settings_store.get(), "options": {
            "ayanamsa": list(AYANAMSAS), "node": ["mean", "true"], "year_days": [365.2425, 365.25, 360.0],
            "chart_style": ["north", "south"], "llm_language": list(LLM_LANGUAGES), "theme": list(THEMES),
            "ui_language": list(UI_LANGUAGES)}}

    @app.put("/api/settings")
    def put_settings(s: AppSettings):
        d = s.model_dump()
        stored = settings_store.get()
        for k in LLM_KEYS + REPORT_KEYS + UI_KEYS + JOURNAL_KEYS:   # omitted optional fields keep their stored values
            if d.get(k) is None:
                d[k] = stored[k]
        try:
            engine_settings(d)
        except (ValueError, TypeError) as e:
            raise HTTPException(422, f"invalid settings: {e}")
        return {"settings": settings_store.save(d)}

    @app.get("/api/about")
    def about():
        return {"places_db": places.available, "defaults": DEFAULTS,
                "public": {"hours": public.hours, "ai_per_day": public.ai_per_ip} if public else None,
                "attribution": "Place data: GeoNames (www.geonames.org), licensed CC BY 4.0. "
                               "Ephemeris: Swiss Ephemeris (pysweph)."}

    @app.api_route("/api/{rest:path}", methods=["GET", "POST", "PUT", "DELETE", "PATCH"])
    def api_404(rest: str):
        raise HTTPException(404, "no such API endpoint")

    app.mount("/", StaticFiles(directory=STATIC, html=True), name="static")
    return app
