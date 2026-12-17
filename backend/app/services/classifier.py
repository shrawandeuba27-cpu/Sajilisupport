"""
Model-calling logic lives here. routers/classify.py only calls `classify_message()`.

Two modes, chosen automatically:

  * A trained model exists at MODEL_PATH (default models/sajilo_baseline.joblib, made by
    `python -m ml.train`): it predicts the category and urgency, and the confidence is the
    model's probability for the chosen category.
  * No trained model yet: a small keyword stub answers, so the rest of the API (routing,
    storage, corrections) works end to end. The stub is NOT a real classifier.

If a model file exists but cannot be loaded, that is an error, not a silent fall back to
the stub: you would otherwise be running the weak classifier without knowing it.

The safety override (services/safety_rules.py) runs after either mode.
"""

import logging
import re
from functools import lru_cache
from pathlib import Path

from app.core.config import settings
from app.services.text import normalize_text
from app.services.ui import UI_CATEGORIES
from app.taxonomy import CATEGORY_TEAM_MAP, Category, Urgency

log = logging.getLogger("sajilo.classifier")

BACKEND_ROOT = Path(__file__).resolve().parents[2]

# Keyword stub. Rough placeholder, not the real model.
# Order matters: the first pattern that matches wins.
_KEYWORD_HINTS: list[tuple[re.Pattern, Category, Urgency]] = [
    (re.compile(r"paisa.*(deduct|tir|firta)|payment.*fail", re.I), Category.PAYMENT_FAILURE, Urgency.HIGH),
    (re.compile(r"refund", re.I), Category.REFUND_REQUEST, Urgency.HIGH),
    (re.compile(r"deliver|order.*(din|days).*(vayo|aayena)|vayo ajhai aayena", re.I), Category.DELIVERY_DELAY, Urgency.MEDIUM),
    (re.compile(r"cancel", re.I), Category.ORDER_CANCELLATION, Urgency.LOW),
    (re.compile(r"block.*account|account.*block", re.I), Category.ACCOUNT_PROBLEM, Urgency.HIGH),
    (re.compile(r"password|reset", re.I), Category.PASSWORD_RESET, Urgency.MEDIUM),
    (re.compile(r"\bhang(s|ing)?\b|crash|login.*(nai|not).*(hudaina|working)|app.*stuck", re.I), Category.TECHNICAL_ISSUE, Urgency.MEDIUM),
    (re.compile(r"fraud|unauthorized|hacked|scam", re.I), Category.FRAUD_ALERT, Urgency.CRITICAL),
    (re.compile(r"subscription|auto.?renew", re.I), Category.SUBSCRIPTION_ISSUE, Urgency.MEDIUM),
    (re.compile(r"price|pricing|cost kati", re.I), Category.PRICING_QUESTION, Urgency.LOW),
    (re.compile(r"where.*(order|my order)|kaha xa", re.I), Category.WHERES_MY_ORDER, Urgency.MEDIUM),
]


# The stub also guesses the two product categories that have no support label. Placeholder, like the rest of the stub.
_UI_HINTS: list[tuple[re.Pattern, str]] = [
    (re.compile(r"\b(return|exchange|size|fit|wapas)\b", re.I), "Return"),
    (re.compile(r"\bseller\b", re.I), "Seller"),
]


def _keyword_classify(clean_text: str) -> dict:
    for pattern, category, urgency in _KEYWORD_HINTS:
        if pattern.search(clean_text):
            return {
                "category": category,
                "urgency": urgency,
                "confidence_score": 0.55,  # placeholder: keyword hits are not real confidence
            }
    return {"category": Category.GENERAL_QUESTION, "urgency": Urgency.LOW, "confidence_score": 0.3}


def _stub_ui_hint(clean_text: str) -> str | None:
    for pattern, label in _UI_HINTS:
        if pattern.search(clean_text):
            return label
    return None


def model_path() -> Path:
    path = Path(settings.model_path)
    return path if path.is_absolute() else BACKEND_ROOT / path


@lru_cache(maxsize=1)
def load_model():
    """Return the trained model bundle, or None if no model file exists yet."""
    path = model_path()
    if not path.exists():
        log.warning("No trained model at %s: using the keyword stub.", path)
        return None

    import joblib  # only needed once a model exists (pip install -r requirements-ml.txt)

    bundle = joblib.load(path)  # a pickle: only load model files you trained yourself
    for key in ("category_model", "urgency_model"):
        if key not in bundle:
            raise RuntimeError(f"{path} is not a SajiloSupport model file (missing '{key}').")
    unknown = ({str(c) for c in bundle["category_model"].classes_} - {c.value for c in Category}) | (
        {str(u) for u in bundle["urgency_model"].classes_} - {u.value for u in Urgency}
    )
    if unknown:
        raise RuntimeError(
            f"{path} predicts labels that are not in app/taxonomy.py: {sorted(unknown)}. "
            "Retrain the model or restore the old taxonomy."
        )
    if "ui_category_model" in bundle:
        unknown_ui = {str(c) for c in bundle["ui_category_model"].classes_} - set(UI_CATEGORIES)
        if unknown_ui:
            raise RuntimeError(f"{path} predicts product categories that do not exist: {sorted(unknown_ui)}.")
    log.info("Loaded trained model %s (trained %s).", path.name, bundle.get("trained_at", "unknown time"))
    return bundle


def classifier_kind() -> str:
    return "trained_model" if load_model() is not None else "keyword_stub"


def model_version() -> str:
    bundle = load_model()
    if bundle is None:
        return "keyword-stub"
    return "model-" + str(bundle.get("trained_at", "unknown"))[:10]


def classify_message(raw_text: str) -> dict:
    """Returns clean_text, category, urgency, confidence_score, routed_team and ui_category.

    ui_category is None unless the classifier has its own opinion about the product category
    (a trained `ui_category_model`, or one of the stub's two hints). The caller then falls back
    to the support-label mapping in app/services/ui.py."""
    clean_text = normalize_text(raw_text)
    bundle = load_model()

    if bundle is None:
        result = _keyword_classify(clean_text)
        result["ui_category"] = _stub_ui_hint(clean_text)
    else:
        category_model = bundle["category_model"]
        probabilities = category_model.predict_proba([clean_text])[0]
        best = int(probabilities.argmax())
        result = {
            "category": Category(str(category_model.classes_[best])),
            "urgency": Urgency(str(bundle["urgency_model"].predict([clean_text])[0])),
            "confidence_score": float(probabilities[best]),
            "ui_category": str(bundle["ui_category_model"].predict([clean_text])[0]) if "ui_category_model" in bundle else None,
        }

    return {"clean_text": clean_text, **result, "routed_team": CATEGORY_TEAM_MAP[result["category"]]}
