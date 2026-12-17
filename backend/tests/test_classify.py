from app.services.classifier import classify_message
from app.services.safety_rules import apply_safety_override
from app.taxonomy import Category, Urgency


def test_fraud_keyword_triggers_override():
    text = "kunai fraud transaction dekheko, mero account bata paisa geyo"
    result = classify_message(text)
    category, urgency, triggered = apply_safety_override(text, result["category"], result["urgency"])

    assert triggered is True
    assert category == Category.FRAUD_ALERT
    assert urgency == Urgency.CRITICAL


def test_override_beats_whatever_the_classifier_said():
    category, urgency, triggered = apply_safety_override("I got scammed? no, a scam text", Category.PRICING_QUESTION, Urgency.LOW)
    assert (category, urgency, triggered) == (Category.FRAUD_ALERT, Urgency.CRITICAL, True)


def test_no_danger_word_leaves_prediction_alone():
    category, urgency, triggered = apply_safety_override("mero order kaha xa", Category.WHERES_MY_ORDER, Urgency.MEDIUM)
    assert (category, urgency, triggered) == (Category.WHERES_MY_ORDER, Urgency.MEDIUM, False)


def test_delivery_delay_hint():
    result = classify_message("maile order gareko 3 din vayo ajhai aayena")
    assert result["category"] == Category.DELIVERY_DELAY
    assert result["routed_team"] == "Delivery"


def test_refund_messages_are_refund_requests():
    # the original stub put "refund" in the payment rule, so this rule could never match
    result = classify_message("refund kaha xa? 10 din vayo paisa aayena")
    assert result["category"] == Category.REFUND_REQUEST


def test_no_match_falls_back_to_general():
    result = classify_message("just saying hello")
    assert result["category"] == Category.GENERAL_QUESTION


def test_clean_text_is_lowercase_and_collapsed_but_input_is_not_changed():
    raw = "  Mero   ORDER\n kaha xa  "
    result = classify_message(raw)
    assert result["clean_text"] == "mero order kaha xa"
    assert raw == "  Mero   ORDER\n kaha xa  "
