"""The label sets. This file has no database or settings imports, so the training
scripts in ml/ can use it without any configuration."""

import enum


class Category(str, enum.Enum):
    PAYMENT_FAILURE = "payment_failure"
    REFUND_REQUEST = "refund_request"
    DELIVERY_DELAY = "delivery_delay"
    ORDER_CANCELLATION = "order_cancellation"
    ACCOUNT_PROBLEM = "account_problem"
    PASSWORD_RESET = "password_reset"
    TECHNICAL_ISSUE = "technical_issue"
    PRODUCT_COMPLAINT = "product_complaint"
    FRAUD_ALERT = "fraud_alert"
    SUBSCRIPTION_ISSUE = "subscription_issue"
    PRICING_QUESTION = "pricing_question"
    WHERES_MY_ORDER = "wheres_my_order"
    GENERAL_QUESTION = "general_question"


class Urgency(str, enum.Enum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


# category -> which internal team a message gets routed to
CATEGORY_TEAM_MAP: dict[Category, str] = {
    Category.PAYMENT_FAILURE: "Billing",
    Category.REFUND_REQUEST: "Billing",
    Category.DELIVERY_DELAY: "Delivery",
    Category.ORDER_CANCELLATION: "Delivery",
    Category.ACCOUNT_PROBLEM: "Account Support",
    Category.PASSWORD_RESET: "Tech Support",
    Category.TECHNICAL_ISSUE: "Tech Support",
    Category.PRODUCT_COMPLAINT: "Customer Care",
    Category.FRAUD_ALERT: "Security",
    Category.SUBSCRIPTION_ISSUE: "Billing",
    Category.PRICING_QUESTION: "Sales",
    Category.WHERES_MY_ORDER: "Delivery",
    Category.GENERAL_QUESTION: "Customer Care",
}
