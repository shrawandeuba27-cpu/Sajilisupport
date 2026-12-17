"""What a brand new company starts with. Everything here can be changed in Settings afterwards.

The issue clusters and alert rules are the ones the product screens were designed around.
Hypotheses use {placeholders} such as {hub} or {courier}; the screens fill them in from the data.
Reply templates use {first} for the customer's first name.
"""

import copy

DEFAULT_TAXONOMY = [{'name': 'Fraud-Safety', 'urgency': 'Critical', 'team': 'Trust & Safety', 'locked': True},
 {'name': 'Delivery', 'urgency': 'High', 'team': 'Operations', 'locked': False},
 {'name': 'Payment', 'urgency': 'High', 'team': 'Payments', 'locked': False},
 {'name': 'Account', 'urgency': 'High', 'team': 'Platform Support', 'locked': False},
 {'name': 'Refund', 'urgency': 'Medium', 'team': 'Payments', 'locked': False},
 {'name': 'Cancellation', 'urgency': 'Medium', 'team': 'Customer Care', 'locked': False},
 {'name': 'Return', 'urgency': 'Medium', 'team': 'Operations', 'locked': False},
 {'name': 'Product', 'urgency': 'Medium', 'team': 'Seller Success', 'locked': False},
 {'name': 'Seller', 'urgency': 'Medium', 'team': 'Seller Success', 'locked': False},
 {'name': 'Technical-Platform', 'urgency': 'Medium', 'team': 'Platform Support', 'locked': False},
 {'name': 'Order', 'urgency': 'Low', 'team': 'Operations', 'locked': False},
 {'name': 'Pricing-Promotion', 'urgency': 'Low', 'team': 'Customer Care', 'locked': False},
 {'name': 'Other', 'urgency': 'Low', 'team': 'Customer Care', 'locked': False}]

# Words that raise urgency, in any language (comma separated, same as the Settings screen).
# A new workspace starts with only the safety words and a friendly-words list. Raising urgency for
# everyday words like "refund" is a decision for the company, not a default.
DEFAULT_KEYWORDS = {"Critical": "scam, fraud, hacked, stolen, unauthorized", "High": "", "Medium": "", "Low": "thanks, dhanyabad"}

DEFAULT_SLA = {'firstResponse': {'Critical': 15, 'High': 60, 'Medium': 240, 'Low': 1440},
 'assignMode': 'manual',
 'escalateAfter': 60}

DEFAULT_PRIVACY = {'retentionDays': '365', 'maskPhone': False, 'useCorrections': True}

DEFAULT_ALERT_RULES = {'critical-waiting': {'enabled': True, 'threshold': 3, 'notify': {'app': True, 'email': True, 'sms': False}},
 'fraud-flags': {'enabled': True, 'threshold': 3, 'notify': {'app': True, 'email': True, 'sms': True}},
 'sla-overdue': {'enabled': True, 'threshold': 20, 'notify': {'app': True, 'email': False, 'sms': False}},
 'unassigned': {'enabled': True,
                'threshold': 10,
                'minutes': 30,
                'notify': {'app': True, 'email': False, 'sms': False}},
 'source': {'enabled': True, 'threshold': 0, 'notify': {'app': True, 'email': True, 'sms': False}},
 'low-confidence': {'enabled': True, 'threshold': 15, 'notify': {'app': True, 'email': False, 'sms': False}}}

DEFAULT_CLUSTERS = [{'id': 'late-window',
  'name': 'Late beyond promised window',
  'ui_category': 'Delivery',
  'unit': 'orders',
  'headline': None,
  'hypothesis': 'Dispatch handoff delay at Hub {hub}. Review the {window} handoff process with Courier '
                '{courier}.',
  'reply_template': 'Namaste {first}! Maaf garnuhos delay ko lagi. Your package is out for final delivery '
                    'and should reach you today by 6 PM. We will waive the delivery fee for the delay.',
  'keywords': ['late', 'din', 'aayena', 'delivery', 'pugena', 'deliver', 'pugyo', 'आएन']},
 {'id': 'refund-status',
  'name': 'Refund status after provider change',
  'ui_category': 'Refund',
  'unit': 'events',
  'headline': None,
  'hypothesis': 'Refund status not syncing after the {provider} provider change. Verify the callback and '
                'status mapping.',
  'reply_template': 'Namaste {first}, hami tapai ko refund check gardai chau. Your refund is approved and '
                    'should reach your wallet within 2 working days. We will message you once it is paid '
                    'out.',
  'keywords': ['refund', 'wallet', 'farkena', 'रिफन्ड']},
 {'id': 'product-defect',
  'name': 'Repeated product-defect pattern',
  'ui_category': 'Product',
  'unit': 'units',
  'headline': 'sku',
  'hypothesis': 'Possible defective batch of {product} from {seller}. Review the supplier batch and consider '
                'pausing new stock.',
  'reply_template': 'Namaste {first}, we are sorry the item arrived faulty. We will send a free replacement '
                    'and arrange pickup of the faulty one. Please share one photo of the problem.',
  'keywords': ['crack',
               'broken',
               'phutechha',
               'defect',
               'kam gardaina',
               'not working',
               'kettle',
               'kharab',
               'problem']},
 {'id': 'wrong-item',
  'name': 'Wrong item delivered',
  'ui_category': 'Order',
  'unit': 'orders',
  'headline': None,
  'hypothesis': 'Pick-and-pack mix-up. Review the barcode scan step at Hub {hub}.',
  'reply_template': 'Namaste {first}, maaf garnuhos. We will send the correct item and collect the wrong one '
                    'at no cost. Can you confirm your delivery address?',
  'keywords': ['wrong', 'galat', 'different', 'arko saman']},
 {'id': 'password-reset',
  'name': 'Password reset not received',
  'ui_category': 'Account',
  'unit': 'sessions',
  'headline': None,
  'hypothesis': 'Reset email or SMS deliverability. Check delivery logs with the message provider.',
  'reply_template': 'Namaste {first}, we have sent a new reset link to your email. If it does not arrive in '
                    '5 minutes, check spam or reply here and we will reset it for you.',
  'keywords': ['password', 'reset', 'otp', 'login']},
 {'id': 'promo-rejected',
  'name': 'Promo code rejected at checkout',
  'ui_category': 'Pricing-Promotion',
  'unit': 'sessions',
  'headline': None,
  'hypothesis': 'Coupon rules conflict at checkout. Review stacking and expiry rules.',
  'reply_template': 'Namaste {first}, thank you for letting us know. The code works on orders above Rs. '
                    '1,500. Reply with your cart total and we will apply the discount for you.',
  'keywords': ['promo', 'coupon', 'discount', 'code', 'offer']},
 {'id': 'paid-no-order',
  'name': 'Paid but order not created',
  'ui_category': 'Payment',
  'unit': 'events',
  'headline': None,
  'hypothesis': 'Payment callback timeout. Reconcile {provider} receipts with orders.',
  'reply_template': 'Namaste {first}, hami tapai ko payment check gardai chau. If money was deducted, we '
                    'will confirm your order or refund it within 24 hours.',
  'keywords': ['payment', 'katyo', 'deducted', 'confirm bhayena', 'kat gayo']},
 {'id': 'seller-slow',
  'name': 'Seller not responding',
  'ui_category': 'Seller',
  'unit': 'orders',
  'headline': None,
  'hypothesis': 'Seller response capacity. Review {seller} staffing against the response SLA.',
  'reply_template': 'Namaste {first}, maaf garnuhos. We have asked the seller to reply today and we will '
                    'follow up with you by this evening.',
  'keywords': ['seller', 'reply', 'uthaudaina', 'sodhna']},
 {'id': 'size-fit-return',
  'name': 'Size or fit return request',
  'ui_category': 'Return',
  'unit': 'orders',
  'headline': None,
  'hypothesis': 'Size guidance missing or inaccurate. Review size charts for {product}.',
  'reply_template': 'Namaste {first}, you can exchange it for another size within 7 days. We will arrange a '
                    'free pickup. Which size would you like?',
  'keywords': ['size', 'fit', 'return', 'exchange', 'tight', 'small']},
 {'id': 'cancel-request',
  'name': 'Cancellation not honored',
  'ui_category': 'Cancellation',
  'unit': 'orders',
  'headline': None,
  'hypothesis': 'Cancellation window unclear after dispatch. Review the post-dispatch cancel policy.',
  'reply_template': 'Namaste {first}, your order is cancelled and the refund will reach you within 3 to 5 '
                    'working days.',
  'keywords': ['cancel', 'cancellation']},
 {'id': 'checkout-error',
  'name': 'Checkout errors',
  'ui_category': 'Technical-Platform',
  'unit': 'sessions',
  'headline': None,
  'hypothesis': 'Checkout errors on {channel}. Check recent releases and error logs.',
  'reply_template': 'Namaste {first}, thank you for the report. Please try again in a private window. We are '
                    'checking the checkout and will confirm once it is fixed.',
  'keywords': ['checkout', 'error', 'crash', 'not loading', 'load hudaina']},
 {'id': 'suspicious-withdrawal',
  'name': 'Suspicious account activity',
  'ui_category': 'Fraud-Safety',
  'unit': 'sessions',
  'headline': None,
  'hypothesis': 'Possible account takeover. Require step-up verification and escalate to Trust & Safety.',
  'reply_template': 'Namaste {first}, we have locked your wallet to keep it safe and our safety team will '
                    'call you within 15 minutes. Please do not share any OTP with anyone.',
  'keywords': ['nikalya', 'withdraw', 'withdrawal', 'hack', 'scam', 'unauthorized', 'kasaile', 'bina meri']},
 {'id': 'other',
  'name': 'General questions and feedback',
  'ui_category': 'Other',
  'unit': 'sessions',
  'headline': None,
  'hypothesis': 'No pattern. These are general questions.',
  'reply_template': 'Namaste {first}! Thank you for writing to us. Our store is open 9 AM to 6 PM, Sunday to '
                    'Friday. Is there anything else we can help with?',
  'keywords': []}]

# Nothing is known about orders until your order system sends it (PUT /ops).
EMPTY_OPS = {
    "hubs": {},
    "hubCourier": [],
    "providers": [],
    "products": [],
    "sellers": [],
    "totals": {"orders": 0, "events": 0, "units": 0, "sessions": 0},
    "metrics": {
        "avgDeliveryDays": 0, "deliveryTarget": 0, "onTimeRate": 0, "paymentFailureRate": 0,
        "avgRefundDays": 0, "refundTarget": 0, "chargebackRate": 0, "returnRefundDays": {},
    },
    "volumeFloor": 3000,
}


def default_workspace(name: str) -> dict:
    return {
        "name": name, "size": "small", "operation": "", "timezone": "Asia/Kathmandu",
        "hoursStart": "09:00", "hoursEnd": "18:00", "workDays": ["Sun", "Mon", "Tue", "Wed", "Thu", "Fri"],
        "digest": False, "digestTime": "08:00", "criticalEmail": True,
        "quietOn": False, "quietStart": "21:00", "quietEnd": "07:00",
    }


def fresh(value):
    """A private copy, so one company's settings never share objects with another's."""
    return copy.deepcopy(value)
