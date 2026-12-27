"""Client profiles in SQLite (data/clients.sqlite, separate from the places DB)."""
from __future__ import annotations

import json
import sqlite3
import threading
from datetime import datetime
from pathlib import Path
from typing import Optional

FIELDS = ("name", "gender", "birth_date", "birth_time", "place", "lat", "lon", "tz", "utc_offset", "notes")

SCHEMA = """
CREATE TABLE IF NOT EXISTS clients (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    name        TEXT NOT NULL,
    gender      TEXT,
    birth_date  TEXT NOT NULL,             -- YYYY-MM-DD (local civil date)
    birth_time  TEXT NOT NULL,             -- HH:MM:SS (local civil time)
    place       TEXT NOT NULL DEFAULT '',  -- display label, e.g. "Chennai, Tamil Nadu, India"
    lat         REAL NOT NULL,
    lon         REAL NOT NULL,
    tz          TEXT NOT NULL DEFAULT '',  -- IANA zone name
    utc_offset  TEXT,                      -- optional manual override, e.g. "+05:53:20"; wins over tz
    notes       TEXT NOT NULL DEFAULT '',
    created_at  TEXT NOT NULL,
    updated_at  TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS clients_name ON clients(name COLLATE NOCASE);
CREATE TABLE IF NOT EXISTS horary (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    client_id   INTEGER NOT NULL REFERENCES clients(id) ON DELETE CASCADE,
    number      INTEGER NOT NULL,          -- KP horary number 1..249
    moment      TEXT NOT NULL,             -- local date-time of judgement, YYYY-MM-DDTHH:MM:SS
    tz          TEXT NOT NULL,             -- IANA zone or manual offset of the place
    place       TEXT NOT NULL DEFAULT '',
    lat         REAL NOT NULL,
    lon         REAL NOT NULL,
    question    TEXT NOT NULL DEFAULT '',
    created_at  TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS horary_client ON horary(client_id);
"""
HORARY_FIELDS = ("number", "moment", "tz", "place", "lat", "lon", "question")
# Batch 1: question journal and family links. New tables only (CREATE ... IF NOT EXISTS at start-up);
# existing tables are never altered. Rows are removed with their client in ClientStore.delete().
BATCH1_SCHEMA = """
CREATE TABLE IF NOT EXISTS journal (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    client_id       INTEGER NOT NULL REFERENCES clients(id) ON DELETE CASCADE,
    created_at      TEXT NOT NULL,             -- when the answer was given (local ISO time)
    source          TEXT NOT NULL,             -- ask | predictions | horary | ask-next
    kind            TEXT NOT NULL,             -- event | reading
    question        TEXT NOT NULL DEFAULT '',
    event_id        TEXT,
    event_label     TEXT NOT NULL DEFAULT '',
    category        TEXT NOT NULL DEFAULT '',
    options         TEXT NOT NULL DEFAULT '{}',   -- JSON: rotation, cusp override/option, gender, custom, postdiction date
    anchor_date     TEXT,
    range_years     REAL,
    range_start     TEXT,
    range_end       TEXT,
    verdict_phrase  TEXT NOT NULL DEFAULT '',   -- everyday verdict as shown
    verdict_technical TEXT NOT NULL DEFAULT '',
    verdict_code    TEXT,
    primary_start   TEXT,                       -- primary timing window (YYYY-MM-DD), if any
    primary_end     TEXT,
    secondary       TEXT NOT NULL DEFAULT '[]', -- JSON [[start, end], ...] secondary windows
    meaning         TEXT NOT NULL DEFAULT '',   -- "What this means for you" as shown
    basis           TEXT NOT NULL DEFAULT '',   -- "Astrological basis" as shown
    timing_text     TEXT NOT NULL DEFAULT '',
    answer_source   TEXT NOT NULL DEFAULT 'engine',   -- engine | model (local-AI wording)
    settings        TEXT NOT NULL DEFAULT '{}', -- JSON settings fingerprint (ayanamsa, node, year length...)
    request         TEXT NOT NULL DEFAULT '{}', -- JSON engine request, for "Ask again now"
    analysis        TEXT,                       -- JSON rule-engine output as shown
    outcome         TEXT NOT NULL DEFAULT '',   -- '' | happened | not_happened | too_early
    outcome_date    TEXT,
    outcome_note    TEXT NOT NULL DEFAULT '',
    outcome_at      TEXT
);
CREATE INDEX IF NOT EXISTS journal_client ON journal(client_id, created_at);
CREATE TABLE IF NOT EXISTS family_links (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    client_id   INTEGER NOT NULL REFERENCES clients(id) ON DELETE CASCADE,   -- who listed the relative
    relative_id INTEGER REFERENCES clients(id) ON DELETE CASCADE,            -- NULL = relative without a chart
    relation    TEXT NOT NULL,             -- spouse father mother son daughter brother sister other
    label       TEXT NOT NULL DEFAULT '',  -- free label for "other"
    name        TEXT NOT NULL DEFAULT '',  -- name of a relative without a chart
    gender      TEXT,                      -- gender of a relative without a chart (childbirth questions)
    rotation    TEXT,                      -- kp_rules RELATIONS id used to read them from this client's chart
    notes       TEXT NOT NULL DEFAULT '',
    created_at  TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS family_client ON family_links(client_id);
CREATE INDEX IF NOT EXISTS family_relative ON family_links(relative_id);
"""
JOURNAL_FIELDS = ("created_at", "source", "kind", "question", "event_id", "event_label", "category", "options",
                  "anchor_date", "range_years", "range_start", "range_end", "verdict_phrase", "verdict_technical",
                  "verdict_code", "primary_start", "primary_end", "secondary", "meaning", "basis", "timing_text",
                  "answer_source", "settings", "request", "analysis")
JOURNAL_JSON = ("options", "secondary", "settings", "request", "analysis")
FAMILY_FIELDS = ("relative_id", "relation", "label", "name", "gender", "rotation", "notes")
# "My places": the astrologer's own coordinates for a place (e.g. the benchmark program's atlas values),
# returned first by the place search. Created only when the first place is saved, so a database that
# never uses the feature is left exactly as it was.
MY_PLACES_SCHEMA = """
CREATE TABLE IF NOT EXISTS my_places (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    label       TEXT NOT NULL,             -- the place as typed / picked, e.g. "Bengaluru, Karnataka, India"
    lat         REAL NOT NULL,
    lon         REAL NOT NULL,
    tz          TEXT NOT NULL DEFAULT '',
    updated_at  TEXT NOT NULL
);
CREATE UNIQUE INDEX IF NOT EXISTS my_places_label ON my_places(label COLLATE NOCASE);
"""


def _now() -> str:
    return datetime.now().astimezone().isoformat(timespec="seconds")


class ClientStore:
    def __init__(self, path: Path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.Lock()
        self._con = sqlite3.connect(self.path, check_same_thread=False)
        self._con.row_factory = sqlite3.Row
        self._con.executescript(SCHEMA)
        self._con.executescript(BATCH1_SCHEMA)
        self._con.commit()

    def close(self):
        self._con.close()

    def list(self, q: str = "") -> list[dict]:
        q = (q or "").strip()
        with self._lock:
            if q:
                like = "%" + q.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_") + "%"
                rows = self._con.execute(
                    "SELECT * FROM clients WHERE name LIKE ? ESCAPE '\\' OR place LIKE ? ESCAPE '\\' "
                    "OR notes LIKE ? ESCAPE '\\' ORDER BY name COLLATE NOCASE", (like, like, like)).fetchall()
            else:
                rows = self._con.execute("SELECT * FROM clients ORDER BY name COLLATE NOCASE").fetchall()
        return [dict(r) for r in rows]

    def get(self, cid: int) -> Optional[dict]:
        with self._lock:
            r = self._con.execute("SELECT * FROM clients WHERE id = ?", (cid,)).fetchone()
        return dict(r) if r else None

    def create(self, data: dict) -> dict:
        now = _now()
        vals = [data.get(f) for f in FIELDS]
        with self._lock:
            cur = self._con.execute(
                f"INSERT INTO clients ({', '.join(FIELDS)}, created_at, updated_at) "
                f"VALUES ({', '.join('?' * len(FIELDS))}, ?, ?)", (*vals, now, now))
            self._con.commit()
            cid = cur.lastrowid
        return self.get(cid)

    def update(self, cid: int, data: dict) -> Optional[dict]:
        vals = [data.get(f) for f in FIELDS]
        with self._lock:
            cur = self._con.execute(
                f"UPDATE clients SET {', '.join(f + ' = ?' for f in FIELDS)}, updated_at = ? WHERE id = ?",
                (*vals, _now(), cid))
            self._con.commit()
            if cur.rowcount == 0:
                return None
        return self.get(cid)

    def delete(self, cid: int) -> bool:
        with self._lock:
            self._con.execute("DELETE FROM horary WHERE client_id = ?", (cid,))
            self._con.execute("DELETE FROM journal WHERE client_id = ?", (cid,))
            self._con.execute("DELETE FROM family_links WHERE client_id = ? OR relative_id = ?", (cid, cid))
            cur =self._con.execute("DELETE FROM clients WHERE id = ?", (cid,))
            self._con.commit()
            return cur.rowcount > 0

    # ---------------- saved horary records (per client)
    def horary_list(self, cid: int) -> list[dict]:
        with self._lock:
            rows = self._con.execute("SELECT * FROM horary WHERE client_id = ? ORDER BY moment DESC, id DESC",
                                     (cid,)).fetchall()
        return [dict(r) for r in rows]

    def horary_get(self, cid: int, hid: int) -> Optional[dict]:
        with self._lock:
            r = self._con.execute("SELECT * FROM horary WHERE client_id = ? AND id = ?", (cid, hid)).fetchone()
        return dict(r) if r else None

    def horary_create(self, cid: int, data: dict) -> dict:
        with self._lock:
            cur = self._con.execute(
                f"INSERT INTO horary (client_id, {', '.join(HORARY_FIELDS)}, created_at) "
                f"VALUES (?, {', '.join('?' * len(HORARY_FIELDS))}, ?)",
                (cid, *[data.get(f) for f in HORARY_FIELDS], _now()))
            self._con.commit()
            hid = cur.lastrowid
        return self.horary_get(cid, hid)

    # ---------------- my places (coordinate overrides for the place search)
    def _has_my_places(self) -> bool:
        return self._con.execute("SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'my_places'"
                                 ).fetchone() is not None

    def my_places(self, q: str = "", limit: int = 50) -> list[dict]:
        """Saved places whose label starts with / contains the text before the first comma (case-insensitive)."""
        with self._lock:
            if not self._has_my_places():
                return []
            head = " ".join((q or "").split(",")[0].split()).lower()
            rows = self._con.execute("SELECT * FROM my_places ORDER BY label COLLATE NOCASE").fetchall()
        out = [dict(r) for r in rows]
        if head:
            key = lambda r: " ".join(r["label"].lower().split())
            out = ([r for r in out if key(r).startswith(head)] +
                   [r for r in out if head in key(r) and not key(r).startswith(head)])
        return out[:limit]

    def my_place_save(self, data: dict) -> dict:
        label = " ".join(str(data["label"]).split())
        with self._lock:
            self._con.executescript(MY_PLACES_SCHEMA)
            self._con.execute(
                "INSERT INTO my_places (label, lat, lon, tz, updated_at) VALUES (?, ?, ?, ?, ?) "
                "ON CONFLICT(label) DO UPDATE SET lat = excluded.lat, lon = excluded.lon, tz = excluded.tz, "
                "updated_at = excluded.updated_at", (label, data["lat"], data["lon"], data.get("tz") or "", _now()))
            self._con.commit()
            r = self._con.execute("SELECT * FROM my_places WHERE label = ? COLLATE NOCASE", (label,)).fetchone()
        return dict(r)

    def my_place_delete(self, pid: int) -> bool:
        with self._lock:
            if not self._has_my_places():
                return False
            cur = self._con.execute("DELETE FROM my_places WHERE id = ?", (pid,))
            self._con.commit()
            return cur.rowcount > 0

    def horary_delete(self, cid: int, hid: int) -> bool:
        with self._lock:
            cur = self._con.execute("DELETE FROM horary WHERE client_id = ? AND id = ?", (cid, hid))
            self._con.commit()
            return cur.rowcount > 0

    # ---------------- question journal (per client)
    @staticmethod
    def _journal_row(r, full: bool) -> dict:
        d = dict(r)
        for k in JOURNAL_JSON:
            if k not in d:
                continue
            v = d[k]
            if k == "analysis":
                if not full:
                    d.pop(k)
                    continue
                d[k] = json.loads(v) if v else None
            else:
                d[k] = json.loads(v) if v else ([] if k == "secondary" else {})
        return d

    def journal_create(self, cid: int, entry: dict) -> dict:
        vals = []
        for f in JOURNAL_FIELDS:
            v = entry.get(f)
            if f == "created_at" and not v:
                v = _now()
            if f in JOURNAL_JSON:
                v = None if (f == "analysis" and v is None) else json.dumps(v if v is not None else
                                                                            ([] if f == "secondary" else {}),
                                                                            ensure_ascii=False)
            vals.append(v)
        with self._lock:
            cur = self._con.execute(
                f"INSERT INTO journal (client_id, {', '.join(JOURNAL_FIELDS)}) "
                f"VALUES (?, {', '.join('?' * len(JOURNAL_FIELDS))})", (cid, *vals))
            self._con.commit()
            jid = cur.lastrowid
        return self.journal_get(cid, jid)

    def journal_list(self, cid: int) -> list[dict]:
        cols = ", ".join(["id", "client_id", *[f for f in JOURNAL_FIELDS if f != "analysis"],
                          "outcome", "outcome_date", "outcome_note", "outcome_at"])
        with self._lock:
            rows = self._con.execute(f"SELECT {cols} FROM journal WHERE client_id = ? "
                                     "ORDER BY created_at DESC, id DESC", (cid,)).fetchall()
        return [self._journal_row(r, False) for r in rows]

    def journal_get(self, cid: int, jid: int) -> Optional[dict]:
        with self._lock:
            r = self._con.execute("SELECT * FROM journal WHERE client_id = ? AND id = ?", (cid, jid)).fetchone()
        return self._journal_row(r, True) if r else None

    def journal_delete(self, cid: int, jid: int) -> bool:
        with self._lock:
            cur = self._con.execute("DELETE FROM journal WHERE client_id = ? AND id = ?", (cid, jid))
            self._con.commit()
            return cur.rowcount > 0

    def journal_outcome(self, cid: int, jid: int, outcome: str, when: Optional[str], note: str) -> Optional[dict]:
        with self._lock:
            cur = self._con.execute(
                "UPDATE journal SET outcome = ?, outcome_date = ?, outcome_note = ?, outcome_at = ? "
                "WHERE client_id = ? AND id = ?", (outcome, when, note, _now() if outcome else None, cid, jid))
            self._con.commit()
            if cur.rowcount == 0:
                return None
        return self.journal_get(cid, jid)

    # ---------------- family links
    def family_links(self, cid: int) -> list[dict]:
        """Links this client made and links other clients made to this client."""
        with self._lock:
            rows = self._con.execute("SELECT * FROM family_links WHERE client_id = ? OR relative_id = ? "
                                     "ORDER BY id", (cid, cid)).fetchall()
        return [dict(r) for r in rows]

    def family_get(self, lid: int) -> Optional[dict]:
        with self._lock:
            r = self._con.execute("SELECT * FROM family_links WHERE id = ?", (lid,)).fetchone()
        return dict(r) if r else None

    def family_create(self, cid: int, data: dict) -> dict:
        with self._lock:
            cur = self._con.execute(
                f"INSERT INTO family_links (client_id, {', '.join(FAMILY_FIELDS)}, created_at) "
                f"VALUES (?, {', '.join('?' * len(FAMILY_FIELDS))}, ?)",
                (cid, *[data.get(f) if data.get(f) is not None or f not in ("label", "name", "notes") else ""
                        for f in FAMILY_FIELDS], _now()))
            self._con.commit()
            lid = cur.lastrowid
        return self.family_get(lid)

    def family_update(self, lid: int, data: dict) -> Optional[dict]:
        vals = [data.get(f) if data.get(f) is not None or f not in ("label", "name", "notes") else ""
                for f in FAMILY_FIELDS]
        with self._lock:
            cur = self._con.execute(f"UPDATE family_links SET {', '.join(f + ' = ?' for f in FAMILY_FIELDS)} "
                                    "WHERE id = ?", (*vals, lid))
            self._con.commit()
            if cur.rowcount == 0:
                return None
        return self.family_get(lid)

    def family_delete(self, lid: int) -> bool:
        with self._lock:
            cur = self._con.execute("DELETE FROM family_links WHERE id = ?", (lid,))
            self._con.commit()
            return cur.rowcount > 0

    def family_pair_exists(self, a: int, b: int, exclude: Optional[int] = None) -> bool:
        with self._lock:
            r = self._con.execute("SELECT 1 FROM family_links WHERE ((client_id = ? AND relative_id = ?) OR "
                                  "(client_id = ? AND relative_id = ?)) AND id != ?",
                                  (a, b, b, a, exclude or -1)).fetchone()
        return r is not None
