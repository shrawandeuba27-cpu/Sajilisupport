"""Small, readable rules that sit around the classifier: language, urgency keywords, issue cluster,
reply templates. None of this is machine learning; it is configuration the company controls."""

import re

from app.taxonomy import Urgency
from app.services.ui import URGENCY_ORDER

# --- language ------------------------------------------------------------------------------
# A word list, not a model. It is good enough to fill the language filter and nothing more.
_DEVANAGARI = re.compile(r"[ऀ-ॿ]")
_LATIN = re.compile(r"[A-Za-z]")
_ROMAN_NEPALI = re.compile(
    r"\b(cha|chha|chhaina|chaina|aayena|aaena|aaucha|aauncha|kahile|kati|ko|ma|ho|paisa|katyo|vayo|bhayo|din|"
    r"pani|tara|jastai|lagyo|hajur|dhanyabad|nikalya|jankari|vaisakyo|garna|garnu|milcha|sakdina|hudaina|"
    r"gardaina|uthaudaina|pugyo|pugena|kaha|kasari|mero|tapai|maile|ajhai|samma|saman)\b",
    re.I,
)
_HINDI_MARKERS = re.compile(r"\b(hai|nahi|nahin|mujhe|chahiye|kya|aaya|mera|meri|kripya|sahi|galat|abhi)\b", re.I)
_DEVA_HINDI = re.compile(r"(है|नहीं|मुझे|चाहिए|क्या|मेरा|मेरी)")


def detect_language(text: str) -> str:
    has_deva = bool(_DEVANAGARI.search(text))
    has_latin = bool(_LATIN.search(text))
    if has_deva and has_latin:
        return "Mixed"
    if has_deva:
        return "Hindi" if _DEVA_HINDI.search(text) else "Nepali (Devanagari)"
    nepali = len(_ROMAN_NEPALI.findall(text))
    hindi = len(_HINDI_MARKERS.findall(text))
    if hindi >= 2 and hindi > nepali:
        return "Hindi"
    if nepali >= 1:
        words = len(re.findall(r"[A-Za-z']+", text))
        return "Mixed" if words >= 8 and nepali <= 1 else "Roman Nepali"
    return "English"


# --- urgency keywords --------------------------------------------------------------------------
def _words(value: str | None) -> list[str]:
    return [w.strip().lower() for w in (value or "").split(",") if w.strip()]


def matched_keyword(text: str, csv: str | None) -> str | None:
    lowered = text.lower()
    for word in _words(csv):
        if word in lowered:
            return word
    return None


def apply_urgency_keywords(text: str, urgency: Urgency, keywords: dict) -> tuple[Urgency, str | None]:
    """Company keyword rules (Settings > Urgency keywords). They can raise urgency. The Low list can
    only lower a Medium message: a High or Critical message is never made less urgent by a friendly word.
    Returns the new urgency and the keyword that fired (or None)."""
    for level, target in (("Critical", Urgency.CRITICAL), ("High", Urgency.HIGH), ("Medium", Urgency.MEDIUM)):
        hit = matched_keyword(text, keywords.get(level))
        if hit and URGENCY_ORDER[target.value] > URGENCY_ORDER[urgency.value]:
            return target, hit
    hit = matched_keyword(text, keywords.get("Low"))
    if hit and urgency == Urgency.MEDIUM:
        return Urgency.LOW, hit
    return urgency, None


def final_urgency(model_urgency: Urgency, ui_category: str, taxonomy: list[dict], keywords: dict, text: str) -> tuple[Urgency, str | None]:
    """model -> company keyword rules. A locked category (Fraud-Safety) is always Critical.

    The urgency a company sets per category in Settings > Taxonomy is the DEFAULT for that category.
    It is used when an agent moves a message into a category (workflow.correct), not as a floor under the
    model: otherwise a trained urgency model could never say 'low' for, say, a Delivery message."""
    urgency, hit = apply_urgency_keywords(text, model_urgency, keywords)
    entry = next((t for t in taxonomy if t["name"] == ui_category), None)
    if entry and entry.get("locked"):
        return Urgency.CRITICAL, hit
    return urgency, hit


def team_for(ui_category: str, taxonomy: list[dict], fallback: str = "Customer Care") -> str:
    entry = next((t for t in taxonomy if t["name"] == ui_category), None)
    return entry["team"] if entry else fallback


# --- issue clusters -----------------------------------------------------------------------------
def pick_cluster(clusters: list, ui_category: str, text: str):
    """Among the clusters of this category, the one whose keywords appear most often in the text.
    Ties go to the first in the list. No cluster for the category: the 'other' cluster."""
    lowered = text.lower()
    candidates = [c for c in clusters if c.ui_category == ui_category]
    if candidates:
        scored = [(sum(1 for k in (c.keywords or []) if k.lower() in lowered), -i, c) for i, c in enumerate(candidates)]
        scored.sort(key=lambda t: (t[0], t[1]), reverse=True)
        return scored[0][2]
    return next((c for c in clusters if c.id == "other"), None)


# --- reply templates --------------------------------------------------------------------------
def first_name(name: str | None) -> str:
    parts = (name or "").split()
    return parts[0] if parts else "there"


def render_reply(template: str, name: str | None) -> str:
    return (template or "").replace("{first}", first_name(name))


def mask_phone(phone: str | None) -> str | None:
    if not phone:
        return phone
    digits = [i for i, ch in enumerate(phone) if ch.isdigit()]
    if len(digits) <= 4:
        return phone
    keep_start, keep_end = set(digits[:3]), set(digits[-2:])
    return "".join(ch if (not ch.isdigit() or i in keep_start or i in keep_end) else "•" for i, ch in enumerate(phone))
