from app.core.config import settings
from app.taxonomy import Category, Urgency


def apply_safety_override(text: str, predicted_category: Category, predicted_urgency: Urgency) -> tuple[Category, Urgency, bool]:
    """If the message contains a danger keyword, force Critical urgency and
    Fraud Alert category, no matter what the model predicted.

    This is a deliberate, simple, auditable backstop: missing a genuine fraud/security
    message is the worst possible failure mode, so we don't let a model's uncertainty
    be the only line of defense. It runs for the keyword stub and the trained model alike.

    The word list is the DANGER_KEYWORDS setting. It matches anywhere in the text,
    ignoring case.

    Returns: (final_category, final_urgency, override_triggered)
    """
    lowered = text.lower()
    triggered = any(keyword in lowered for keyword in settings.danger_keyword_list)

    if triggered:
        return Category.FRAUD_ALERT, Urgency.CRITICAL, True

    return predicted_category, predicted_urgency, False
