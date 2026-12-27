"""Calculation settings."""
from __future__ import annotations

from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Optional

AYANAMSAS = ("kp_new", "kp_old", "kp_vp291", "lahiri", "custom")
DEFAULT_AYANAMSA = "kp_new"   # <- change this one line to switch the default

DEFAULT_EPHE_PATH = str(Path(__file__).resolve().parent.parent / "data" / "ephe")


@dataclass
class Settings:
    # kp_new  : K. Balachandran's "New KP Ayanamsa" formula (see ephemeris.kp_new_ayanamsa)
    # kp_old  : swe.SIDM_KRISHNAMURTI
    # kp_vp291: swe.SIDM_KRISHNAMURTI_VP291
    # lahiri  : swe.SIDM_LAHIRI
    # custom  : custom_value (fixed degrees) OR custom_t0_jd + custom_ayan_t0 (swe.SIDM_USER)
    ayanamsa: str = DEFAULT_AYANAMSA
    custom_value: Optional[float] = None
    custom_t0_jd: Optional[float] = None
    custom_ayan_t0: Optional[float] = None
    # True: sidereal = true tropical longitude - (mean ayanamsa + nutation in longitude),
    # which is what Swiss Ephemeris FLG_SIDEREAL does. False: subtract the mean ayanamsa only.
    # Default False: verified against six Nakshatra Gold charts (see tests/test_nakshatra_gold.py).
    ayanamsa_nutation: bool = False
    node: str = "mean"            # "mean" or "true" Rahu
    year_days: float = 365.2425   # dasha year length: 365.2425, 365.25 or 360
    ephe_path: str = DEFAULT_EPHE_PATH
    house_system: str = "P"       # fixed: Placidus

    def __post_init__(self):
        if self.ayanamsa not in AYANAMSAS:
            raise ValueError(f"ayanamsa must be one of {AYANAMSAS}")
        if self.node not in ("mean", "true"):
            raise ValueError("node must be 'mean' or 'true'")
        if self.year_days not in (365.2425, 365.25, 360, 360.0):
            raise ValueError("year_days must be 365.2425, 365.25 or 360")
        if self.house_system != "P":
            raise ValueError("only Placidus ('P') is supported")
        if self.ayanamsa == "custom":
            fixed = self.custom_value is not None
            epoch = self.custom_t0_jd is not None and self.custom_ayan_t0 is not None
            if fixed == epoch:
                raise ValueError("custom ayanamsa needs either custom_value or custom_t0_jd+custom_ayan_t0")

    def to_dict(self) -> dict:
        return asdict(self)
