"""Command-line front end: python -m kp.cli --name X --date 1985-06-15 --time 14:30 --lat .. --lon .. --tz Asia/Kolkata"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime
from fractions import Fraction

from .chart import compute_chart, horary_chart
from .ephemeris import PlacidusError
from .settings import AYANAMSAS, Settings
from .subdivision import ABBR
from .timeutil import local_to_aware, tz_from_latlon


def _a(names) -> str:
    return " ".join(ABBR[n] for n in names) or "-"


def _header(c: dict) -> list[str]:
    m, loc, s = c["moment"], c["location"], c["settings"]
    lines = [f"{c['kind'].upper()} CHART  {c['name']}",
             f"Local   : {m['local']}  ({m['timezone']})",
             f"UTC     : {m['utc']}   JD(UT) {m['jd_ut']:.6f}",
             f"Place   : lat {loc['latitude']:+.4f}  lon {loc['longitude']:+.4f}",
             f"Ayanamsa: {c['ayanamsa']['name']} = {c['ayanamsa']['dms']} ({c['ayanamsa']['value']:.6f})"
             f"  nutation={'yes' if s['ayanamsa_nutation'] else 'no'}  node={s['node']}  "
             f"houses=Placidus  ephemeris={c['ephemeris']}"]
    if "horary" in c:
        h = c["horary"]
        lines.append(f"Horary  : number {h['number']}  ascendant {h['ascendant_dms']}  ARMC {h['armc']:.4f}")
    return lines


def _planet_table(c: dict) -> list[str]:
    out = ["", "PLANETS",
           f"{'Planet':<8}{'Longitude':>11}  {'Sign':<12}{'Deg':>9} {'R':1}  {'Nakshatra':<17}{'Pd':>2} {'Hs':>3}"
           f"  {'SgL':<4}{'StL':<4}{'SbL':<4}{'SSL':<4}{'SSSL':<4}"]
    for p in c["planets"]:
        out.append(f"{p['planet']:<8}{p['longitude_dms']:>11}  {p['sign']:<12}{p['degree_in_sign_dms']:>9} "
                   f"{'R' if p['retrograde'] else ' '}  {p['nakshatra']:<17}{p['pada']:>2} {p['house']:>3}"
                   f"  {ABBR[p['sign_lord']]:<4}{ABBR[p['star_lord']]:<4}{ABBR[p['sub_lord']]:<4}"
                   f"{ABBR[p['sub_sub_lord']]:<4}{ABBR[p['sub_sub_sub_lord']]:<4}")
    return out


def _cusp_table(c: dict) -> list[str]:
    out = ["", "CUSPS (Placidus)",
           f"{'Cusp':<6}{'Longitude':>11}  {'Sign':<12}{'Deg':>9}    {'Nakshatra':<17}{'Pd':>2}"
           f"      {'SgL':<4}{'StL':<4}{'SbL':<4}{'SSL':<4}{'SSSL':<4}"]
    for h in c["cusps"]:
        out.append(f"{h['house']:<6}{h['longitude_dms']:>11}  {h['sign']:<12}{h['degree_in_sign_dms']:>9}    "
                   f"{h['nakshatra']:<17}{h['pada']:>2}      {ABBR[h['sign_lord']]:<4}{ABBR[h['star_lord']]:<4}"
                   f"{ABBR[h['sub_lord']]:<4}{ABBR[h['sub_sub_lord']]:<4}{ABBR[h['sub_sub_sub_lord']]:<4}")
    return out


def _sig_tables(c: dict) -> list[str]:
    out = ["", "HOUSE SIGNIFICATORS  (A: in star of occupants | B: occupants | C: in star of owner | D: owner)"]
    for h in c["significators"]["houses"]:
        out.append(f"H{h['house']:<3} A: {_a(h['A_in_star_of_occupants']):<20} B: {_a(h['B_occupants']):<12}"
                   f" C: {_a(h['C_in_star_of_owner']):<20} D: {_a(h['D_owner'])}")
    out += ["", "PLANET SIGNIFICATORS  (1: star lord occupies | 2: occupies | 3: star lord owns | 4: owns)"]
    j = lambda xs: ",".join(map(str, xs)) or "-"
    for p in c["significators"]["planets"]:
        out.append(f"{p['planet']:<8} star {ABBR[p['star_lord']]}  1:[{j(p['L1_star_lord_occupies'])}]"
                   f" 2:[{j(p['L2_occupies'])}] 3:[{j(p['L3_star_lord_owns'])}] 4:[{j(p['L4_owns'])}]"
                   f"   => {j(p['all_houses'])}")
    out += ["", "RAHU / KETU AGENCY (separate from the table above)"]
    for n, a in c["node_agency"].items():
        conj = ", ".join(f"{x['planet']}({x['separation_deg']:.1f}d)" for x in a["conjunct_same_sign"]) or "-"
        out.append(f"{n:<5} sign lord {ABBR[a['sign_lord']]}  star lord {ABBR[a['star_lord']]}  "
                   f"conjunct {conj}  aspected by {_a(a['aspected_by'])}")
    return out


def _rp(c: dict) -> list[str]:
    r = c["ruling_planets"]
    return ["", "RULING PLANETS (at chart moment)",
            f"Day lord {ABBR[r['day_lord']]} ({r['day']['weekday']}{', before sunrise' if r['day']['before_sunrise'] else ''})"
            f" | Moon: sign {ABBR[r['moon_sign_lord']]} star {ABBR[r['moon_star_lord']]} sub {ABBR[r['moon_sub_lord']]}"
            f" | Lagna: sign {ABBR[r['lagna_sign_lord']]} star {ABBR[r['lagna_star_lord']]} sub {ABBR[r['lagna_sub_lord']]}"]


def _dasha(c: dict) -> list[str]:
    d = c["dasha"]
    b = d["balance"]
    out = ["", f"VIMSHOTTARI DASHA  (year = {d['year_days']} days)",
           f"Balance at birth: {b['lord']} {b['years']}y {b['months']}m {b['days']:.1f}d"]
    for md in d["mahadashas"]:
        out.append(f"  {md['lords'][0]:<8} {md['start'][:10]}  ->  {md['end'][:10]}")
    out.append("")
    for md in d["mahadashas"]:
        out.append(f"{md['lords'][0]} Mahadasha bhuktis:")
        for ad in md["antardashas"]:
            out.append(f"    {ABBR[ad['lords'][0]]}-{ABBR[ad['lords'][1]]}  {ad['start'][:10]} -> {ad['end'][:10]}")
    cur = " / ".join(f"{p['level_name']} {p['lords'][-1]} ({p['start'][:10]}..{p['end'][:10]})" for p in d["current"])
    out.append(f"Running at birth: {cur}")
    return out


def _json_default(o):
    if isinstance(o, Fraction):
        return float(o)
    raise TypeError(type(o).__name__)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="python -m kp.cli", description="KP chart calculator")
    ap.add_argument("--name", default="Native")
    ap.add_argument("--date", required=True, help="YYYY-MM-DD (local civil date)")
    ap.add_argument("--time", required=True, help="HH:MM[:SS] (local civil time)")
    ap.add_argument("--lat", type=float, required=True, help="degrees, north positive")
    ap.add_argument("--lon", type=float, required=True, help="degrees, east positive")
    ap.add_argument("--tz", help="IANA zone, e.g. Asia/Kolkata (default: looked up from lat/lon)")
    ap.add_argument("--offset", type=float, help="manual UTC offset in hours; overrides --tz")
    ap.add_argument("--ayanamsa", choices=AYANAMSAS, default=None)
    ap.add_argument("--custom-ayanamsa", type=float, help="fixed value in degrees (with --ayanamsa custom)")
    ap.add_argument("--node", choices=("mean", "true"), default="mean")
    ap.add_argument("--year-days", type=float, default=365.2425, choices=(365.2425, 365.25, 360.0))
    ap.add_argument("--nutation", action="store_true",
                    help="add nutation to the ayanamsa (Swiss Ephemeris style); default is mean ayanamsa only")
    ap.add_argument("--horary", type=int, metavar="1-249", help="cast a KP horary chart for this number")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)

    tz = a.offset if a.offset is not None else (a.tz or tz_from_latlon(a.lat, a.lon))
    if tz is None:
        ap.error("could not determine a time zone; pass --tz or --offset")
    kw = dict(node=a.node, year_days=a.year_days, ayanamsa_nutation=a.nutation)
    if a.ayanamsa:
        kw["ayanamsa"] = a.ayanamsa
    if a.custom_ayanamsa is not None:
        kw["custom_value"] = a.custom_ayanamsa
    settings = Settings(**kw)

    try:
        if a.horary is not None:
            c = horary_chart(a.horary, local_to_aware(a.date, a.time, tz), a.lat, a.lon, settings, name=a.name)
        else:
            c = compute_chart(a.name, a.date, a.time, a.lat, a.lon, tz, settings)
    except PlacidusError as e:
        print(f"error: {e}", file=sys.stderr)
        return 2

    if a.json:
        json.dump(c, sys.stdout, indent=2, default=_json_default)
        print()
        return 0
    lines = _header(c) + _planet_table(c) + _cusp_table(c) + _sig_tables(c) + _rp(c)
    if "dasha" in c:
        lines += _dasha(c)
    print("\n".join(lines))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
