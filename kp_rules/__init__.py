"""Deterministic KP prediction rules (owner's Master Protocol v4.0) on top of the kp engine.

Pure Python, no web dependency, no LLM. See RULES.md for every interpretation / gap-fill.
"""
from .events import CATEGORIES, EVENTS, EVENTS_BY_ID, ROWS, EventError, catalog, resolve
from .promise import promise
from .reading import analyze_event, general_reading, render_reading_text, render_text
from .postdiction import postdict, render_postdiction
from .rotation import RELATIONS, RotationError, relations_catalog, resolve_rotation, rotate_chart
from .rp import confirm as rp_confirm, ruling_at
from .timing import timing
from .verdict import dba, weigh

__all__ = ["CATEGORIES", "EVENTS", "EVENTS_BY_ID", "ROWS", "EventError", "catalog", "resolve", "promise",
           "analyze_event", "general_reading", "render_text", "render_reading_text", "rp_confirm",
           "ruling_at", "timing", "dba", "weigh", "RELATIONS", "RotationError", "relations_catalog",
           "resolve_rotation", "rotate_chart", "postdict", "render_postdiction"]
