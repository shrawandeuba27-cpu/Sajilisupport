# SajiloSupport — Labeling Guidelines

**Audience:** anyone tagging the 1,500–3,000 training examples.
**Goal:** every labeler should assign the same label to the same message, regardless of who's tagging or when. Consistency matters more than "getting it perfect" on any single tricky message.

---

## 1. Before you start

- Read this whole document once. Don't skim.
- You'll label messages in a spreadsheet/tool with columns: `message_id`, `raw_text`, `category`, `urgency`, `notes`.
- **Never edit `raw_text`.** If the message is confusing, that confusion is real data — leave it exactly as written, typos and all.
- If you genuinely can't tell what a message means even after reading it twice, mark it `unclear` in the `notes` column and move on. Don't guess and don't spend more than ~30 seconds per message — speed and consistency beat perfection.

---

## 2. The golden rule: ONE category per message

Even if a message mentions two problems (e.g., "my subscription renewed AND I want a refund"), pick the **single most urgent / most actionable** issue as the category. Note the secondary issue in the `notes` column for later, but do not assign two categories.

**Why:** the model is being trained on single-label classification for now. Multi-label support is a "later" feature (see project doc, Section 3).

**Tie-breaker when two issues seem equally important:** pick whichever one, if left unresolved, would cause the customer more financial or account harm.

---

## 3. The 13 categories

| # | Category | What it covers | What it does NOT cover |
|---|---|---|---|
| 1 | `payment_failure` | Money was charged/deducted but the transaction didn't go through, or a payment attempt failed | If the customer is asking for money back after a *successful* order → `refund_request` |
| 2 | `refund_request` | Customer is explicitly asking for money back (already paid, wants it returned) | A failed payment with no ask for refund yet → `payment_failure` |
| 3 | `delivery_delay` | Order hasn't arrived on time, or delivery is late/stuck | Customer just asking "where is my order" with no complaint tone → `wheres_my_order` (see #12) |
| 4 | `order_cancellation` | Customer wants to cancel an order or asks how to cancel | Customer already cancelled and is now asking for a refund → `refund_request` |
| 5 | `account_problem` | Account blocked, suspended, locked, or otherwise inaccessible (not a password issue) | Forgot password / can't log in due to password → `password_reset` |
| 6 | `password_reset` | Can't log in, password reset isn't working, OTP not arriving for login | Account is blocked/suspended (not a password issue) → `account_problem` |
| 7 | `technical_issue` | App crashing, freezing, buggy behavior, features not working | Login problems specifically → `password_reset` |
| 8 | `product_complaint` | Complaint about product quality, wrong item received, damaged goods | Delivery timing issues → `delivery_delay` |
| 9 | `fraud_alert` | Suspected unauthorized transaction, hacked account, scam, identity theft | Customer is just confused about a legitimate charge → `payment_failure` |
| 10 | `subscription_issue` | Problems with recurring billing, auto-renewal, plan changes | If purely a refund ask post-renewal, and refund is the main point → `refund_request` |
| 11 | `pricing_question` | Asking about cost, plans, discounts — a genuine question, not a complaint | Complaining that a price was charged incorrectly → `payment_failure` |
| 12 | `wheres_my_order` | Calm, neutral status check on an order — no frustration expressed | Same question but with clear frustration/anger or long delay mentioned → `delivery_delay` |
| 13 | `general_question` | Anything that doesn't fit the above — general inquiries, small talk, unclear requests | Use as a last resort only, not a default when unsure — try the others first |

### Category edge-case examples

| Message (paraphrased) | Correct label | Why |
|---|---|---|
| "Payment gayo but order confirm bhayena" | `payment_failure` | Money moved, transaction didn't complete |
| "1 week vayo, refund aayena" | `refund_request` | Explicit refund ask |
| "Order 3 din vayo aayena" | `delivery_delay` | Late delivery, implied frustration ("still hasn't come") |
| "Mero order kaha xa?" (calm, no complaint) | `wheres_my_order` | Neutral status check |
| "Account block vayo, reason pani bataenan" | `account_problem` | Blocked account, not password-related |
| "Password reset link aairaheko xaina" | `password_reset` | Login/password mechanism issue |
| "Fraud transaction dekheko, paisa geyo" | `fraud_alert` | Unauthorized transaction language |
| "Subscription auto-renew vayo, refund garnus" | `refund_request` | Refund is the actionable ask, even though subscription triggered it — pick the more urgent/actionable one per golden rule |

---

## 4. Urgency levels

| Level | Definition | Signal words / situations |
|---|---|---|
| `low` | General question, no money or access at stake | Pricing questions, calm order-status checks, "how do I..." questions |
| `medium` | Annoying, inconvenient, but not financially or access-critical yet | Delivery delays, minor technical bugs, subscription confusion |
| `high` | Money lost, account access blocked, or a clear complaint threatening churn | Refund requests, blocked accounts, "I'll delete the app if..." |
| `critical` | Security, fraud, or safety issue | Any mention of fraud, hacking, unauthorized transactions, stolen funds |

**Automatic rule — do not override this:** if the message contains fraud/hacking/unauthorized-transaction language, urgency is **always** `critical`, regardless of tone. This matches the automated safety-keyword override built into the system — your labels are what the model learns from, so they must agree with this rule, not contradict it.

**Judgment calls:**
- A calmly-worded message can still be `high` urgency (e.g., a polite blocked-account report is still `high` — urgency is about the *situation*, not the *tone*).
- An angry-sounding message about something minor (e.g., annoyed about a UI glitch) stays `medium` — don't let tone alone push urgency up.
- Look for implicit signals: "already tried twice," "it's been a week," "if this keeps happening I'll leave" — these usually bump urgency up one level even without angry language.

---

## 5. What NOT to do

- ❌ Don't "clean up" or correct the customer's spelling/grammar in `raw_text`.
- ❌ Don't invent context that isn't in the message (e.g., don't assume a "block" complaint is fraud unless fraud is actually mentioned).
- ❌ Don't use real personal information in any example you write or paraphrase — use fake names, fake order numbers, fake amounts only.
- ❌ Don't skip the `notes` field when a message is ambiguous, mixes two issues, or you're genuinely unsure — this feedback improves the guidelines over time.
- ❌ Don't default to `general_question` just because a message is hard to read — try harder first, and only use it as an actual last resort.

---

## 6. Quality control process

- **Double-labeling:** roughly 10% of messages should be labeled independently by two different people, without seeing each other's answers.
- **Agreement check:** compare double-labeled messages weekly. If agreement is below ~85%, stop and revisit this guideline — it likely means a category boundary is unclear and needs a sharper definition, not that labelers are careless.
- **Disagreement log:** keep a running list of messages where labelers disagreed, along with the final resolved label and reasoning. This becomes a reference sheet for tricky future cases.
- **Ask, don't guess:** if you keep hitting the same confusing pattern, flag it to the AI/data lead rather than silently making your own rule — undocumented personal rules are exactly what breaks consistency across labelers.

---

## 7. Quick reference card (keep this open while labeling)

1. Read the message once for meaning, not word-for-word translation.
2. Pick the single most actionable/urgent issue if multiple are present.
3. Match it to one of the 13 categories using the table in Section 3.
4. Assign urgency using Section 4 — remember the fraud → critical rule is automatic.
5. Note anything ambiguous in the `notes` column.
6. Never alter `raw_text`.
7. If truly stuck after 30 seconds, mark `unclear` and move on.
