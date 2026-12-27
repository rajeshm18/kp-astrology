"""Birth-time correction helper (batch 3) - suggests, never changes the saved birth time. Deterministic, no LLM.

The owner's skill has no rectification procedure (it treats the birth data as given and lists "data error -
birth time" only as a possible cause of a postdiction MISMATCH). The method below is standard KP practice,
chosen conservatively and logged in RULES.md ("Batch 3", B3-R1 .. B3-R10):

* the search span (recorded time +/- 2 to 120 minutes, half-open [start, end)) is cut into SEGMENTS of whole
  seconds in which the lagna (1st cusp) keeps the same sign, star, sub and sub-sub lords and - when past
  events are given - each event's primary cusp keeps the same sub lord. Boundaries are the exact longitudes
  of the KP subdivision tables, found in time by bisection on the engine's own cusp formula
  (``kp.ephemeris.placidus_tropical`` minus ``ayanamsa``, exactly as ``compute_chart``); every boundary is the
  first whole second that carries the new lord;
* RULING-PLANET method: the ruling planets of the moment of judgement (now, at the Settings place; LSRD with
  the node substitution of ``rp.confirm``; retrograde ruling planets are not used to fix a time) are compared
  with the lagna's sign, star and sub lords of each segment;
* EVENT method: for each past event the existing postdiction (``postdiction.postdict``, unchanged) is run on
  the chart cast at the segment's middle second -> MATCH / PARTIAL MATCH / MISMATCH;
* the Moon link (lagna sub lord = the Moon's sign or star lord) is shown as information only;
* RANKING: event points (MATCH 2, PARTIAL 1, MISMATCH 0), then the number of lagna lords that are ruling
  planets, then a sub-sub lord that is a ruling planet, then nearness to the recorded time, then earlier start.
"""
from __future__ import annotations

import math
import time as _time
from datetime import date, datetime, time, timedelta
from fractions import Fraction
from typing import Callable, Optional

from kp import Settings, compute_chart
from kp.dasha import period_at
from kp.ephemeris import ayanamsa, ephe_flag, placidus_tropical
from kp.subdivision import (DASHA_SEQUENCE, DASHA_YEARS, NAK_SPAN, SIGN_LORDS, SIGNS, SUB_TABLE_249, TOTAL_YEARS,
                            lord_chain, norm360)
from kp.timeutil import jd_from_datetime, parse_tz

from . import batch3_text as T
from . import events as ev
from .common import NODES, chart_tz, houses_for
from .postdiction import postdict
from .promise import promise
from .rotation import resolve_rotation, rotate_chart
from .rp import confirm as rp_confirm

SPAN_MIN, SPAN_MAX, SPAN_DEFAULT = 2, 120, 15        # minutes either side of the recorded time
MIN_EVENTS, MAX_EVENTS = 2, 6                        # 0 events is allowed (ruling planets only)
POINTS = {"MATCH": 2, "PARTIAL MATCH": 1, "MISMATCH": 0}
SAMPLE_S = 60                                        # coarse sampling step (s); every boundary is bisected inside it
TOP_CHECK = 15                                       # candidates listed first (also judged at their first/last second)
PARENT_EVENTS = {"father_passing": ("longevity_threat", "father"), "mother_passing": ("longevity_threat", "mother")}


class RectifyError(ValueError):
    pass


# ------------------------------------------------------------------ boundary tables (exact, degrees as float)
def _lagna_boundaries() -> list:
    """Every longitude at which the lagna's sign, star, sub or sub-sub lord changes (sorted, in [0, 360))."""
    out = {Fraction(30 * i) for i in range(12)}
    for nak in range(27):
        start = Fraction(nak * NAK_SPAN)
        idx = nak % 9
        for k in range(9):
            j = (idx + k) % 9
            sub_len = Fraction(NAK_SPAN * DASHA_YEARS[DASHA_SEQUENCE[j]], TOTAL_YEARS)
            ss = start
            for m in range(9):
                jj = (j + m) % 9
                out.add(ss / 3600)
                ss += sub_len * DASHA_YEARS[DASHA_SEQUENCE[jj]] / TOTAL_YEARS
            start += sub_len
    return sorted(float(x) % 360 for x in out)


def _sub_boundaries() -> list:
    """Every longitude at which a cusp's SUB lord changes (the 249 table without its sign splits)."""
    out, prev = [], None
    for r in SUB_TABLE_249:
        key = (r["star_lord"], r["sub_lord"])
        if key != prev:
            out.append(float(r["start_arcsec"] / 3600) % 360)
        prev = key
    return sorted(out)


LAGNA_B = _lagna_boundaries()
SUB_B = _sub_boundaries()


def lagna_key(lon: float) -> tuple:
    ch = lord_chain(lon, 3)
    return (SIGNS[int(norm360(lon) // 30) % 12], ch[0], ch[1], ch[2])     # sign (not only its lord) + 3 lords


def cusp_sub(lon: float) -> str:
    return lord_chain(lon, 2)[1]


def _crossed(boundaries: list, a: float, b: float) -> list:
    """Boundaries B with a < B <= b moving forward (a, b in degrees, b ahead of a by less than 180)."""
    span = (b - a) % 360
    return [B for B in boundaries if 0 < (B - a) % 360 <= span]


# ------------------------------------------------------------------ the moment frame (same formula as compute_chart)
class Frame:
    def __init__(self, birth_date: str, birth_time: str, lat: float, lon: float, tz_spec, settings: Settings):
        self.base = datetime.combine(date.fromisoformat(birth_date), _parse_hms(birth_time))
        self.tz = parse_tz(tz_spec)
        self.tz_spec = tz_spec
        self.lat, self.lon, self.settings = lat, lon, settings
        self.flag = ephe_flag(settings)
        self._cache = {}

    def wall(self, k: float) -> datetime:
        return self.base + timedelta(seconds=k)

    def jd(self, k: float) -> float:
        return jd_from_datetime(self.wall(k).replace(tzinfo=self.tz))

    def cusps(self, k: float) -> list:
        if k in self._cache:
            return self._cache[k]
        jd = self.jd(k)
        trop, _ = placidus_tropical(jd, self.lat, self.lon, self.flag)
        ay = ayanamsa(jd, self.settings, self.flag)
        out = [norm360(c - ay) for c in trop]
        if float(k).is_integer():
            self._cache[k] = out
        return out

    def key(self, k: int, cusps_tracked: tuple) -> tuple:
        cs = self.cusps(k)
        return lagna_key(cs[0]) + tuple(cusp_sub(cs[n - 1]) for n in cusps_tracked)

    def chart(self, k: int) -> dict:
        w = self.wall(k)
        return compute_chart("candidate", w.date().isoformat(), w.time().replace(microsecond=0).isoformat(),
                             self.lat, self.lon, self.tz_spec, self.settings)


def _parse_hms(t: str) -> time:
    p = [int(x) for x in str(t).split(":")]
    return time(p[0], p[1], p[2] if len(p) > 2 else 0)


def _solve(fr: Frame, idx: int, B: float, ka: float, kb: float) -> float:
    """Time (s, float) in [ka, kb] at which cusp `idx`'s longitude reaches B (bisection, monotone forward)."""
    lo, hi = ka, kb
    for _ in range(32):
        mid = (lo + hi) / 2
        if ((fr.cusps(mid)[idx] - B + 180) % 360) - 180 < 0:
            lo = mid
        else:
            hi = mid
    return hi


def segments(fr: Frame, k0: int, k1: int, cusps_tracked: tuple = ()) -> list:
    """Whole-second segments [start, end) tiling [k0, k1) in which the lagna sign / star / sub / sub-sub lords and
    the sub lords of `cusps_tracked` are constant. Boundaries = first whole second carrying the new lord."""
    tracked = [(0, LAGNA_B)] + [(n - 1, SUB_B) for n in cusps_tracked if n != 1]
    cuts = set()
    ks = list(range(k0, k1, SAMPLE_S)) + [k1]
    prev = fr.cusps(ks[0])
    for ka, kb in zip(ks, ks[1:]):
        cur = fr.cusps(kb)
        for idx, table in tracked:
            for B in _crossed(table, prev[idx], cur[idx]):
                s = math.ceil(_solve(fr, idx, B, ka, kb) - 1e-9)
                if k0 < s < k1:
                    cuts.add(s)
        prev = cur
    bounds = [k0] + sorted(cuts) + [k1]
    out = []
    for a, b in zip(bounds, bounds[1:]):
        if b > a:
            out.append([a, b])
    # exact check of every segment with whole seconds: start and last second must carry the same lords and a
    # cut must change something; anything missed is located by integer bisection and cut there
    fixed, i = [], 0
    while i < len(out):
        a, b = out[i]
        ka_, kb_ = fr.key(a, cusps_tracked), fr.key(b - 1, cusps_tracked)
        if ka_ != kb_:
            lo, hi = a, b - 1                           # first second whose key differs from key(a)
            while hi - lo > 1:
                m = (lo + hi) // 2
                if fr.key(m, cusps_tracked) == ka_:
                    lo = m
                else:
                    hi = m
            out[i:i + 1] = [[a, hi], [hi, b]]
            continue
        if fixed and fr.key(fixed[-1][1] - 1, cusps_tracked) == ka_:
            fixed[-1][1] = b                            # a cut that changed nothing (float noise): merge
        else:
            fixed.append([a, b])
        i += 1
    return [tuple(x) for x in fixed]


# ------------------------------------------------------------------ events (postdiction, unchanged)
def resolve_events(events: list, gender: Optional[str], allow_sensitive: bool, birth_date: str,
                   today: Optional[date] = None) -> list:
    if events and not (MIN_EVENTS <= len(events) <= MAX_EVENTS):
        raise RectifyError(T.RECT["too_few_events"] if len(events) < MIN_EVENTS else T.RECT["too_many_events"])
    today = today or date.today()
    out = []
    for e in events:
        eid = str(e.get("event_id") or "")
        try:
            d = date.fromisoformat(str(e.get("date") or "")[:10])
        except ValueError:
            raise RectifyError(T.RECT["unknown_event"].format(event=eid or "?"))
        if d > today:
            raise RectifyError(T.RECT["future_date"])
        if d < date.fromisoformat(birth_date):
            raise RectifyError(T.RECT["before_birth"])
        rotation = None
        label = None
        if eid in PARENT_EVENTS:
            if not allow_sensitive:
                raise RectifyError(T.RECT["sensitive_off"])
            eid, rel = PARENT_EVENTS[eid]
            rotation = resolve_rotation(rel)
            label = T.RECT_EVENT_LABELS[e["event_id"]]
        try:
            res = ev.resolve(eid, gender=gender, allow_sensitive=allow_sensitive or rotation is not None)
        except ev.EventError as x:
            raise RectifyError(T.RECT["needs_gender"] if eid == "childbirth" else str(x))
        base = rotation["house"] if rotation else 1
        natal_cusp = (base - 1 + res["cusp"] - 1) % 12 + 1
        out.append({"id": e["event_id"], "event_id": eid, "date": d, "rotation": rotation, "resolved": res,
                    "label": label or res["label"], "natal_cusp": natal_cusp})
    return out


class EventJudge:
    """Postdiction of every event on a candidate chart, cached by everything the result depends on."""

    def __init__(self, events: list):
        self.events = events
        self._cache = {}
        self.calls = 0

    def judge(self, chart: dict) -> list:
        out = []
        tz = chart_tz(chart)
        for i, e in enumerate(self.events):
            c = rotate_chart(chart, e["rotation"]) if e["rotation"] else chart
            pr = promise(c, e["resolved"])
            jd = jd_from_datetime(datetime.combine(e["date"], time(12, 0)).replace(tzinfo=tz))
            mds = c["dasha"]["mahadashas"]
            s_lord = None
            if mds[0]["start_jd"] <= jd < mds[-1]["end_jd"]:
                lords = tuple(p["lords"][-1] for p in period_at(c["dasha"], jd, 4, tz))
                s_lord = lords[3]
                fav = set(e["resolved"]["favorable"])
                # everything postdict's result depends on: the verdict, the D-B-A lords with their houses (9.4B)
                # and whether the Sookshma lord signifies a favourable house
                key = (i, pr["verdict"]["code"], pr["chain"]["csl"], lords[:3],
                       tuple(tuple(houses_for(c, p)[0]) for p in lords[:3]),
                       bool(fav & set(houses_for(c, s_lord)[0])))
            else:
                key = (i, "outside")
            hit = self._cache.get(key)
            if hit is None:
                self.calls += 1
                pd = postdict(c, {"event": e["resolved"], "verdict": pr["verdict"], "chain": pr["chain"]}, e["date"])
                hit = {"result": pd["result"], "promise": pd["promise"],
                       "dba": "–".join(pd["dba"]["lords"]) + f" ({pd['dba']['code']})" if pd.get("dba") else None}
                self._cache[key] = hit
            out.append({**hit, "sookshma": s_lord})
        return out


# ------------------------------------------------------------------ the helper
def _hms(dt: datetime) -> str:
    return dt.strftime("%H:%M:%S")


def _mins(s: int) -> str:
    m, sec = divmod(abs(int(s)), 60)
    return f"{m} min {sec:02d} s" if m else f"{sec} s"


def rp_summary(rp: dict) -> dict:
    conf = rp_confirm(rp, [], None)
    timing = [p for p in conf["rp_set"] if p not in conf["retrograde_rp"]]
    return {"moment": rp["moment"], "place": rp["place"], "rp": conf["rp"], "rp_set": conf["rp_set"],
            "retrograde": conf["retrograde_rp"], "timing_set": timing, "substitutions": conf["substitutions"]}


def rank_key(seg: dict) -> tuple:
    return (-seg["event_points"], -len(seg["rp_match"]), -int(seg["subsub_rp"]), seg["distance_s"], seg["start_s"])


def rectify(birth: dict, settings: Settings, rp: dict, *, span_minutes: int = SPAN_DEFAULT, events: list = (),
            gender: Optional[str] = None, allow_sensitive: bool = False, today: Optional[date] = None,
            progress: Optional[Callable[[float, str], None]] = None) -> dict:
    """birth = {birth_date, birth_time, lat, lon, tz_spec}; rp = rp.ruling_at(...) of the moment of judgement."""
    t_start = _time.perf_counter()
    prog = progress or (lambda f, t="": None)
    if not (SPAN_MIN <= int(span_minutes) <= SPAN_MAX):
        raise RectifyError(T.RECT["span_range"])
    evs = resolve_events(list(events or []), gender, allow_sensitive, birth["birth_date"], today)
    fr = Frame(birth["birth_date"], birth["birth_time"], birth["lat"], birth["lon"], birth["tz_spec"], settings)
    S = int(span_minutes) * 60
    tracked = tuple(sorted({e["natal_cusp"] for e in evs} - {1}))
    prog(0.02, "Finding the lagna sub and sub-sub boundaries")
    segs = segments(fr, -S, S, tracked)
    prog(0.15, f"{len(segs)} segments found")
    rps = rp_summary(rp)
    timing_set = set(rps["timing_set"])
    judge = EventJudge(evs)
    out = []
    for n, (a, b) in enumerate(segs):
        mid = (a + b - 1) // 2
        ch = fr.chart(mid)
        asc = ch["cusps"][0]
        lords = {"sign": asc["sign_lord"], "star": asc["star_lord"], "sub": asc["sub_lord"],
                 "subsub": asc["sub_sub_lord"]}
        mo = next(p for p in ch["planets"] if p["planet"] == "Moon")
        which = [w for w, p in (("sign", mo["sign_lord"]), ("star", mo["star_lord"])) if p == lords["sub"]]
        seg = {"start_s": a, "end_s": b, "mid_s": mid, "seconds": b - a,
               "start": _hms(fr.wall(a)), "end": _hms(fr.wall(b)), "last": _hms(fr.wall(b - 1)),
               "start_date": fr.wall(a).date().isoformat(), "suggest": _hms(fr.wall(mid)),
               "suggest_date": fr.wall(mid).date().isoformat(),
               "lagna_sign": asc["sign"], "lords": lords,
               "cusp_subs": {str(c): ch["cusps"][c - 1]["sub_lord"] for c in tracked},
               "rp_match": [lvl for lvl in ("sign", "star", "sub") if lords[lvl] in timing_set],
               "subsub_rp": lords["subsub"] in timing_set,
               "moon": {"sign_lord": mo["sign_lord"], "star_lord": mo["star_lord"], "link": which},
               "recorded": a <= 0 < b, "distance_s": 0 if a <= 0 < b else min(abs(a), abs(b - 1))}
        if evs:
            res = judge.judge(ch)
            seg["events"] = [{"id": e["id"], "label": e["label"], "date": e["date"].isoformat(), **r, "varies": None}
                             for e, r in zip(evs, res)]
            seg["event_points"] = sum(POINTS[x["result"]] for x in seg["events"])
            seg["counts"] = {k: sum(1 for x in seg["events"] if x["result"] == k) for k in POINTS}
        else:
            seg["events"], seg["event_points"], seg["counts"] = [], 0, {k: 0 for k in POINTS}
        out.append(seg)
        if n % 10 == 0:
            prog(0.15 + 0.83 * (n + 1) / len(segs), f"Checked {n + 1} of {len(segs)} segments")
    order = sorted(out, key=rank_key)
    tiers, last = 0, None
    for i, s in enumerate(order, 1):
        k = rank_key(s)[:3]
        if k != last:
            tiers, last = tiers + 1, k
        s["rank"], s["tier"] = i, tiers
    # for the listed candidates (top TOP_CHECK and the recorded segment) the events are also judged at the first
    # and the last second: the dasha moves a few days per minute of birth time, so a result can change inside
    if evs:
        for s in order[:TOP_CHECK] + [x for x in order[TOP_CHECK:] if x["recorded"]]:
            if s["seconds"] > 2:
                ends = [judge.judge(fr.chart(s["start_s"])), judge.judge(fr.chart(s["end_s"] - 1))]
                for i, x in enumerate(s["events"]):
                    x["varies"] = any(y[i]["result"] != x["result"] for y in ends)
            else:
                for x in s["events"]:
                    x["varies"] = False
    best = order[0]
    ties = sum(1 for s in order if rank_key(s)[:3] == rank_key(best)[:3])
    where = (T.RECT["plain_recorded_in"] if best["recorded"]
             else T.RECT["plain_recorded_out"].format(mins=_mins(best["distance_s"])))
    plain = [T.RECT["plain_top"].format(events=T.RECT["plain_events"] if evs else "", start=best["start"],
                                        end=best["last"], where=where)]
    if ties > 1:
        plain.append(T.RECT["plain_tie"].format(n=ties))
    rec = next(s for s in out if s["recorded"])
    prog(1.0, "Done")
    return {"kind": "birth_time", "recorded": {"date": birth["birth_date"], "time": birth["birth_time"]},
            "span_minutes": int(span_minutes), "range": {"start": _hms(fr.wall(-S)), "end": _hms(fr.wall(S)),
                                                          "start_date": fr.wall(-S).date().isoformat(),
                                                          "end_date": fr.wall(S).date().isoformat()},
            "tracked_cusps": list(tracked), "rp": rps,
            "events": [{"id": e["id"], "event_id": e["event_id"], "label": e["label"], "date": e["date"].isoformat(),
                        "cusp": e["natal_cusp"], "rotation": e["rotation"]["label"] if e["rotation"] else None}
                       for e in evs],
            "segments": out, "ranked": [s["rank"] for s in out], "recorded_rank": rec["rank"],
            "best": {"start": best["start"], "end": best["last"], "rank": 1, "ties": ties},
            "plain": plain, "intro": T.RECT["intro"],
            "postdiction_runs": judge.calls, "seconds": round(_time.perf_counter() - t_start, 2)}


def compare(birth: dict, settings: Settings, new_time: str) -> dict:
    """Key differences between the recorded chart and the chart at `new_time` (nothing is saved)."""
    a = compute_chart("recorded", birth["birth_date"], birth["birth_time"], birth["lat"], birth["lon"],
                      birth["tz_spec"], settings)
    b = compute_chart("candidate", birth["birth_date"], new_time, birth["lat"], birth["lon"], birth["tz_spec"], settings)
    rows = []
    for x, y in zip(a["cusps"], b["cusps"]):
        rows.append({"cusp": x["house"], "recorded": [x["sign"], x["star_lord"], x["sub_lord"], x["sub_sub_lord"]],
                     "candidate": [y["sign"], y["star_lord"], y["sub_lord"], y["sub_sub_lord"]],
                     "sub_changed": x["sub_lord"] != y["sub_lord"], "changed": (x["sign"], x["star_lord"], x["sub_lord"],
                                                                               x["sub_sub_lord"]) != (y["sign"], y["star_lord"], y["sub_lord"], y["sub_sub_lord"])})
    pa = {p["planet"]: p for p in a["planets"]}
    pb = {p["planet"]: p for p in b["planets"]}
    planets = [{"planet": n, "recorded_house": pa[n]["house"], "candidate_house": pb[n]["house"]}
               for n in pa if pa[n]["house"] != pb[n]["house"]]
    moon = {"recorded": [pa["Moon"]["star_lord"], pa["Moon"]["sub_lord"]],
            "candidate": [pb["Moon"]["star_lord"], pb["Moon"]["sub_lord"]]}
    bal = lambda c: {k: c["dasha"]["balance"][k] for k in ("lord", "years", "months", "days")}
    return {"recorded_time": birth["birth_time"], "candidate_time": new_time, "cusps": rows,
            "planets_moved": planets, "moon": moon, "balance": {"recorded": bal(a), "candidate": bal(b)},
            "chart": b, "saved": False}
