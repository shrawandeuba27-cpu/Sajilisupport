"""The product's 13 categories, and how they relate to the support labels the model predicts.

Two label sets exist on purpose:

  * support category (app/taxonomy.py): what `python -m ml.train` learns. 13 values.
  * product category (this file): the 13 names on the screens, such as "Delivery" or "Fraud-Safety".

Every message carries both. By default the product category comes from the support category
through DEFAULT_ALIAS. A company can change that in Settings (company_settings.ui_category_map).
A trained model can also predict the product category directly: add a `ui_category_model` to the
bundle in ml/train.py and the classifier will use it instead of the alias.
"""

from app.taxonomy import Category, Urgency

UI_CATEGORIES: list[str] = [
    "Fraud-Safety", "Delivery", "Payment", "Account", "Refund", "Cancellation", "Return",
    "Product", "Seller", "Technical-Platform", "Order", "Pricing-Promotion", "Other",
]

UI_TEAMS: list[str] = ["Operations", "Payments", "Seller Success", "Trust & Safety", "Platform Support", "Customer Care"]

# support label -> product category (default). Every support label has an entry.
DEFAULT_ALIAS: dict[Category, str] = {
    Category.PAYMENT_FAILURE: "Payment",
    Category.REFUND_REQUEST: "Refund",
    Category.DELIVERY_DELAY: "Delivery",
    Category.ORDER_CANCELLATION: "Cancellation",
    Category.ACCOUNT_PROBLEM: "Account",
    Category.PASSWORD_RESET: "Account",
    Category.TECHNICAL_ISSUE: "Technical-Platform",
    Category.PRODUCT_COMPLAINT: "Product",
    Category.FRAUD_ALERT: "Fraud-Safety",
    Category.SUBSCRIPTION_ISSUE: "Payment",
    Category.PRICING_QUESTION: "Pricing-Promotion",
    Category.WHERES_MY_ORDER: "Order",
    Category.GENERAL_QUESTION: "Other",
}

# product category -> the one support label it corresponds to, where that is unambiguous.
# "Return" and "Seller" have no support label, so correcting a message to them leaves the support label alone.
REVERSE_ALIAS: dict[str, Category] = {
    "Fraud-Safety": Category.FRAUD_ALERT,
    "Delivery": Category.DELIVERY_DELAY,
    "Payment": Category.PAYMENT_FAILURE,
    "Account": Category.ACCOUNT_PROBLEM,
    "Refund": Category.REFUND_REQUEST,
    "Cancellation": Category.ORDER_CANCELLATION,
    "Product": Category.PRODUCT_COMPLAINT,
    "Technical-Platform": Category.TECHNICAL_ISSUE,
    "Order": Category.WHERES_MY_ORDER,
    "Pricing-Promotion": Category.PRICING_QUESTION,
    "Other": Category.GENERAL_QUESTION,
}

_URGENCY_TITLE = {"low": "Low", "medium": "Medium", "high": "High", "critical": "Critical"}
URGENCY_ORDER = {"low": 0, "medium": 1, "high": 2, "critical": 3}


def urgency_title(value: Urgency | str | None) -> str | None:
    if value is None:
        return None
    return _URGENCY_TITLE[value.value if isinstance(value, Urgency) else str(value).lower()]


def urgency_from_title(value: str) -> Urgency:
    return Urgency(value.lower())


def ui_category_for(category: Category | str | None, overrides: dict | None = None) -> str:
    """Product category for a support label, honouring a company's own mapping."""
    if category is None:
        return "Other"
    key = category.value if isinstance(category, Category) else str(category)
    chosen = (overrides or {}).get(key)
    if chosen in UI_CATEGORIES:
        return chosen
    return DEFAULT_ALIAS.get(Category(key), "Other")


def higher(a: Urgency, b: Urgency) -> Urgency:
    return a if URGENCY_ORDER[a.value] >= URGENCY_ORDER[b.value] else b
