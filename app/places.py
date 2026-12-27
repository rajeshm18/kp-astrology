"""Offline place search backed by data/places.sqlite (built from GeoNames cities1000).

Build:  .\\.venv\\Scripts\\python.exe -m app.build_places
The GeoNames files are treated as untrusted text: every field is parsed and validated,
nothing is evaluated. GeoNames data is licensed CC-BY 4.0 (https://www.geonames.org/).
"""
from __future__ import annotations

import sqlite3
import time
from pathlib import Path
from typing import Iterable, Optional

ROOT = Path(__file__).resolve().parent.parent
GEONAMES_DIR = ROOT / "data" / "geonames"
PLACES_DB = ROOT / "data" / "places.sqlite"

# alternate names are indexed only for places at least this populous (keeps the file small
# while still finding historical names such as Madras, Bombay, Calcutta, Bangalore)
ALT_MIN_POPULATION = 15000
_ALT_OK = set("abcdefghijklmnopqrstuvwxyz -'.")


def _key(s: str) -> str:
    return " ".join(s.casefold().split())


def _read_lines(path: Path) -> Iterable[list[str]]:
    with open(path, encoding="utf-8", errors="replace", newline="") as f:
        for line in f:
            if not line or line.startswith("#"):
                continue
            yield line.rstrip("\r\n").split("\t")


def _countries(path: Path) -> dict[str, str]:
    out = {}
    for cols in _read_lines(path):
        if len(cols) > 4 and len(cols[0]) == 2 and cols[0].isalpha():
            out[cols[0].upper()] = cols[4].strip()[:100]
    return out


def _admin1(path: Path) -> dict[str, str]:
    out = {}
    for cols in _read_lines(path):
        if len(cols) >= 2 and "." in cols[0]:
            out[cols[0].strip()[:20]] = cols[1].strip()[:100]
    return out


def build(geonames_dir: Path = GEONAMES_DIR, out_path: Path = PLACES_DB) -> dict:
    """Convert GeoNames text files into a compact SQLite database. Returns stats."""
    t0 = time.perf_counter()
    countries = _countries(geonames_dir / "countryInfo.txt")
    admin1 = _admin1(geonames_dir / "admin1CodesASCII.txt")
    tmp = out_path.with_suffix(".tmp")
    if tmp.exists():
        tmp.unlink()
    con = sqlite3.connect(tmp)
    con.executescript("""
        PRAGMA journal_mode = OFF;
        PRAGMA synchronous = OFF;
        CREATE TABLE places (
            id INTEGER PRIMARY KEY,          -- GeoNames id
            name TEXT NOT NULL, asciiname TEXT NOT NULL,
            admin1 TEXT NOT NULL, country TEXT NOT NULL, cc TEXT NOT NULL,
            lat REAL NOT NULL, lon REAL NOT NULL, tz TEXT NOT NULL,
            population INTEGER NOT NULL,
            skey TEXT NOT NULL               -- "name|asciiname", casefolded, for substring search
        );
        -- search keys: kind 0 = name, 1 = ascii name, 2 = alternate name
        CREATE TABLE keys (key TEXT NOT NULL, place_id INTEGER NOT NULL, kind INTEGER NOT NULL);
        CREATE TABLE meta (k TEXT PRIMARY KEY, v TEXT);
    """)
    n_places = n_keys = skipped = 0
    rows, krows = [], []
    for cols in _read_lines(geonames_dir / "cities1000.txt"):
        try:
            if len(cols) < 18:
                raise ValueError
            gid = int(cols[0])
            name, ascii_ = cols[1].strip()[:200], cols[2].strip()[:200]
            lat, lon = float(cols[4]), float(cols[5])
            cc = cols[8].strip().upper()[:2]
            pop = int(cols[14] or 0)
            tz = cols[17].strip()
            if not name or not (-90 <= lat <= 90) or not (-180 <= lon <= 180) or not tz or len(tz) > 64:
                raise ValueError
        except ValueError:
            skipped += 1
            continue
        ascii_ = ascii_ or name
        state = admin1.get(f"{cc}.{cols[10].strip()}", "")
        country = countries.get(cc, cc)
        nk, ak = _key(name), _key(ascii_)
        rows.append((gid, name, ascii_, state, country, cc, lat, lon, tz, pop, nk if nk == ak else f"{nk}|{ak}"))
        seen = {nk}
        krows.append((nk, gid, 0))
        if ak not in seen:
            seen.add(ak)
            krows.append((ak, gid, 1))
        if pop >= ALT_MIN_POPULATION and cols[3]:
            for alt in cols[3].split(","):
                k = _key(alt)
                if 3 <= len(k) <= 40 and k not in seen and set(k) <= _ALT_OK and not alt.isupper():
                    seen.add(k)
                    krows.append((k, gid, 2))
        n_places += 1
        if len(rows) >= 20000:
            con.executemany("INSERT INTO places VALUES (?,?,?,?,?,?,?,?,?,?,?)", rows)
            con.executemany("INSERT INTO keys VALUES (?,?,?)", krows)
            n_keys += len(krows)
            rows, krows = [], []
    con.executemany("INSERT INTO places VALUES (?,?,?,?,?,?,?,?,?,?,?)", rows)
    con.executemany("INSERT INTO keys VALUES (?,?,?)", krows)
    n_keys += len(krows)
    con.executescript("""
        CREATE INDEX keys_key ON keys(key, kind);
    """)
    con.execute("INSERT INTO meta VALUES ('source', 'GeoNames cities1000 (CC-BY 4.0, https://www.geonames.org/)')")
    con.execute("INSERT INTO meta VALUES ('built', ?)", (time.strftime("%Y-%m-%d %H:%M:%S"),))
    con.commit()
    con.execute("VACUUM")
    con.close()
    if out_path.exists():
        out_path.unlink()
    tmp.rename(out_path)
    return {"places": n_places, "keys": n_keys, "skipped": skipped,
            "seconds": round(time.perf_counter() - t0, 1), "path": str(out_path),
            "bytes": out_path.stat().st_size}


class PlaceIndex:
    """Read-only search over places.sqlite."""

    def __init__(self, path: Path = PLACES_DB):
        self.path = Path(path)
        self._con: Optional[sqlite3.Connection] = None

    @property
    def available(self) -> bool:
        return self.path.exists()

    def _conn(self) -> sqlite3.Connection:
        if self._con is None:
            uri = self.path.resolve().as_uri() + "?mode=ro"
            self._con = sqlite3.connect(uri, uri=True, check_same_thread=False)
            self._con.row_factory = sqlite3.Row
        return self._con

    @staticmethod
    def _row(r: sqlite3.Row) -> dict:
        parts = [r["name"]] + [p for p in (r["admin1"], r["country"]) if p and p != r["name"]]
        d = {"id": r["id"], "name": r["name"], "asciiname": r["asciiname"], "admin1": r["admin1"],
             "country": r["country"], "country_code": r["cc"], "lat": r["lat"], "lon": r["lon"],
             "tz": r["tz"], "population": r["population"], "label": ", ".join(parts)}
        if "matched" in r.keys() and r["matched"] and r["matched"] not in (_key(r["name"]), _key(r["asciiname"])):
            d["matched"] = r["matched"]
        return d

    def search(self, q: str, limit: int = 15) -> list[dict]:
        """Case-insensitive prefix match on name / ascii name / alternate names, then
        substring match on name / ascii name; ranked by population. "chennai, tamil"
        narrows by the text after the comma (state or country)."""
        q = (q or "").strip()[:100]
        head, _, rest = q.partition(",")
        key, extra = _key(head), _key(rest)
        if not key:
            return []
        limit = max(1, min(int(limit), 50))
        con = self._conn()
        hi = key[:-1] + chr(ord(key[-1]) + 1)
        cand = limit * 8 if extra else limit
        # alternate-name hits (Madras -> Chennai) count, but rank well below a real name match,
        # and are ignored for 1-2 letter queries (too many odd transliterations)
        max_kind = 2 if len(key) >= 3 else 1
        rows = con.execute(
            """SELECT p.*, k.key AS matched FROM
                 (SELECT place_id, MIN(kind) AS kind, MIN(key) AS key FROM keys
                  WHERE key >= ? AND key < ? AND kind <= ? GROUP BY place_id) k
               JOIN places p ON p.id = k.place_id
               ORDER BY p.population * (CASE WHEN k.kind < 2 THEN 1.0 ELSE 0.02 END) DESC
               LIMIT ?""", (key, hi, max_kind, cand)).fetchall()
        out = [self._row(r) for r in rows]
        if len(out) < cand and len(key) >= 3:
            seen = {d["id"] for d in out}
            # full scan (no index) is faster than walking the population index here
            more = con.execute(
                """SELECT * FROM places NOT INDEXED WHERE instr(skey, ?) > 0
                   ORDER BY population DESC LIMIT ?""", (key, cand + len(seen))).fetchall()
            out += [self._row(r) for r in more if r["id"] not in seen]
        if extra:
            out = [d for d in out if extra in _key(f"{d['admin1']} {d['country']} {d['country_code']}")]
        return out[:limit]
