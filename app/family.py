"""Family links (batch 1): relation names, their reverse, and which existing chart rotation reads them.

Only rotations that already exist in kp_rules.rotation.RELATIONS are used; no new rotation rule is made
here. A relation with no rotation (for example a brother whose order of birth is not given) can only be
asked about from the relative's own chart. See RULES.md, "Family view".
"""
from __future__ import annotations

from typing import Optional

from kp_rules.rotation import RELATIONS

RELATION_LABELS = {"spouse": "Spouse", "father": "Father", "mother": "Mother", "son": "Son", "daughter": "Daughter",
                   "brother": "Brother", "sister": "Sister", "other": "Other"}
FAMILY_RELATIONS = tuple(RELATION_LABELS)

# relation -> rotations (kp_rules RELATIONS ids) the astrologer may choose; the first is the default
# (None = no default: the astrologer must pick, otherwise only the relative's own chart can be used)
ALLOWED_ROTATIONS: dict[str, tuple] = {
    "spouse": ("spouse",),
    "father": ("father",),
    "mother": ("mother",),
    "son": ("child", "second_child", "third_child"),
    "daughter": ("child", "second_child", "third_child"),
    "brother": ("elder_sibling", "younger_sibling"),
    "sister": ("elder_sibling", "younger_sibling"),
    "other": ("friend", "business_partner", "boss", "father_in_law", "mother_in_law", "grandchild"),
}
DEFAULT_ROTATION = {"spouse": "spouse", "father": "father", "mother": "mother", "son": "child", "daughter": "child",
                    "brother": None, "sister": None, "other": None}


def gender_of(g: Optional[str]) -> Optional[str]:
    g = (g or "").strip().lower()
    return "male" if g in ("male", "m") else "female" if g in ("female", "f") else None


def rotation_info(rot: Optional[str]) -> Optional[dict]:
    if not rot or rot not in RELATIONS:
        return None
    house, label, src = RELATIONS[rot]
    return {"id": rot, "house": house, "label": label, "source": src}


def reverse(link: dict, lister: dict) -> tuple[str, str, Optional[str]]:
    """How the RELATIVE sees the client who made the link: (relation, label, rotation).
    lister = the client who made the link (their gender decides father/mother, son/daughter...)."""
    g = gender_of(lister.get("gender"))
    r = link["relation"]
    if r == "spouse":
        return "spouse", "Spouse", "spouse"
    if r in ("son", "daughter"):                 # the lister is the relative's parent
        if g == "male":
            return "father", "Father", "father"
        if g == "female":
            return "mother", "Mother", "mother"
        return "parent", "Parent", None
    if r in ("father", "mother"):                # the lister is the relative's child (order of birth unknown)
        rel = "son" if g == "male" else "daughter" if g == "female" else "child"
        return rel, RELATION_LABELS.get(rel, "Child"), None
    if r in ("brother", "sister"):
        rel = "brother" if g == "male" else "sister" if g == "female" else "sibling"
        swap = {"elder_sibling": "younger_sibling", "younger_sibling": "elder_sibling"}.get(link.get("rotation") or "")
        return rel, RELATION_LABELS.get(rel, "Sibling"), swap
    label = (link.get("label") or "").strip()
    return "other", (f"Other (listed by them as “{label}”)" if label else "Other"), None


def validate(relation: str, rotation: Optional[str]) -> Optional[str]:
    """Error message, or None when the relation / rotation pair is allowed."""
    if relation not in FAMILY_RELATIONS:
        return f"relation must be one of {', '.join(FAMILY_RELATIONS)}"
    if rotation and rotation not in ALLOWED_ROTATIONS[relation]:
        return f"a {relation} cannot be read with the '{rotation}' rotation"
    return None


def catalog() -> list[dict]:
    return [{"id": r, "label": RELATION_LABELS[r], "default_rotation": DEFAULT_ROTATION[r],
             "rotations": [rotation_info(x) for x in ALLOWED_ROTATIONS[r]]} for r in FAMILY_RELATIONS]
