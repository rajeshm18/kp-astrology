"""Third-party questions: chart rotation (protocol input-parsing §5, "§3E").

The relative's house becomes their 1st house: rotated house n = natal house (base + n - 1).
Implemented as a renumbering of the houses in the cusp / occupancy / significator data that
kp_rules consumes; longitudes, lords and the dasha (the native's) are unchanged.
"""
from __future__ import annotations

import copy
from typing import Optional

from kp.significators import house_significators, node_agency, planet_significators

from .common import ordinal

# relation id: (house taken as the relative's 1st, label, source)
RELATIONS: dict[str, tuple] = {
    # protocol list (input-parsing §5)
    "spouse": (7, "Spouse", "protocol"),
    "mother": (4, "Mother", "protocol"),
    "father": (9, "Father", "protocol"),
    "child": (5, "Child (first child)", "protocol"),
    "elder_sibling": (11, "Elder sibling", "protocol"),
    "younger_sibling": (3, "Younger sibling", "protocol"),
    "boss": (10, "Boss / authority", "protocol"),
    "opponent": (6, "Open enemy / competitor", "protocol (contextual)"),
    # standard KP counting (gap-fill R2)
    "second_child": (7, "Second child (3rd from the 5th)", "standard KP"),
    "third_child": (9, "Third child (3rd from the 7th)", "standard KP"),
    "business_partner": (7, "Business partner", "standard KP"),
    "friend": (11, "Friend", "standard KP"),
    "father_in_law": (3, "Father-in-law (9th from the 7th)", "standard KP"),
    "mother_in_law": (10, "Mother-in-law (4th from the 7th)", "standard KP"),
    "grandchild": (9, "Grandchild (5th from the 5th)", "standard KP"),
}
RELATION_IDS = list(RELATIONS)


class RotationError(ValueError):
    pass


def resolve_rotation(relation: Optional[str] = None, house: Optional[int] = None) -> Optional[dict]:
    """{relation, house, label, source, text} or None for the native (no rotation).
    The house always comes from the relation table in code (or an explicit custom house)."""
    if relation in (None, "", "self") and not house:
        return None
    if relation and relation not in ("custom", "self"):
        if relation not in RELATIONS:
            raise RotationError(f"unknown relation {relation!r}")
        base, label, src = RELATIONS[relation]
        if house and int(house) != base:
            raise RotationError(f"{label} is judged from the {ordinal(base)} house, not the {ordinal(int(house))}")
    else:
        if not house or not 1 <= int(house) <= 12:
            raise RotationError("custom rotation needs a house 1-12")
        base, label, src = int(house), f"Person judged from the {ordinal(int(house))} house", "user-specified"
        relation = "custom"
    if base == 1:
        return None
    return {"relation": relation, "house": base, "label": label, "source": src,
            "text": f"Rotated chart: {label} → house {base} treated as 1st ({src})"}


def rotate_chart(chart: dict, rotation: Optional[dict]) -> dict:
    """A copy of `chart` with every house number renumbered from rotation['house'] as the 1st."""
    if not rotation:
        return chart
    base = rotation["house"]
    new = copy.deepcopy(chart)
    natal_cusps = chart["cusps"]
    new["cusps"] = []
    for n in range(1, 13):
        c = dict(natal_cusps[(base - 1 + n - 1) % 12])
        c["natal_house"] = c["house"]
        c["house"] = n
        new["cusps"].append(c)
    for p in new["planets"]:
        p["natal_house"] = p["house"]
        p["house"] = (p["house"] - base) % 12 + 1
    pl = {p["planet"]: p for p in new["planets"]}
    new["significators"] = {"houses": house_significators(pl, new["cusps"]),
                            "planets": planet_significators(pl, new["cusps"])}
    new["node_agency"] = node_agency(pl, new["cusps"])
    new["rotation"] = dict(rotation)
    return new


def relations_catalog() -> list[dict]:
    return [{"id": k, "house": v[0], "label": v[1], "source": v[2]} for k, v in RELATIONS.items()]
