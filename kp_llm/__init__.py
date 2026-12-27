"""Local language model (LM Studio, loopback only) for the "Ask" panel.

The model never decides astrology: it only (1) maps a typed question to defined events
(interpret.py) and (2) words an answer from an analysis the rule engine already produced
(compose.py), checked by a deterministic guard. Verdicts, dates, houses and planets always come
from kp_rules.
"""
from .ask import ask_collect, ask_events
from .client import (DEFAULT_BASE_URL, DEFAULT_MODEL, ChatResult, LLMClient, LLMError, LLMResponseError,
                     LLMUnavailable, URLNotAllowed, validate_base_url)
from .compose import GUIDANCE, compose, compose_stream, guard, template_text
from .dates import resolve_time
from .interpret import Intent, Interpretation, interpret

__all__ = ["ask_collect", "ask_events", "DEFAULT_BASE_URL", "DEFAULT_MODEL", "ChatResult", "LLMClient", "LLMError",
           "LLMResponseError", "LLMUnavailable", "URLNotAllowed", "validate_base_url", "GUIDANCE", "compose",
           "compose_stream", "guard", "template_text", "resolve_time", "Intent", "Interpretation", "interpret"]
