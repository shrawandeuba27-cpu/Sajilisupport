# SajiloSupport API contract

This is the contract between the Python backend and the React frontend. JSON everywhere. Names in the
message and settings objects are camelCase because the screens already use them; names in request
bodies that create or change things are snake_case unless noted.

**Auth.** Every route except `/health` and the public webhooks (below) needs
`Authorization: Bearer <Supabase access token>`. A person who belongs to more than one company also sends
`X-Company-Id: <uuid>`. Errors look like `{"detail": {"code": "...", "message": "..."}}`. A message from a
company you do not belong to answers `404 message_not_found`, the same as one that does not exist.

**Roles.** On the wire a role is one of `"Admin" | "Manager" | "Agent" | "Viewer"`. Viewer reads only.
Agent works conversations (reply, resolve, label, escalate, note) and can only take a conversation for
themself. Manager also assigns work to anyone, edits alert rules and ops numbers, reads the audit trail.
Admin also edits settings, the team, sources and the Enterprise API. (`owner` in the database counts as Admin.)

**Message refs.** The screens show `MSG-1001`. That string is the message `id` in every URL and JSON body
(`/inbox/messages/MSG-1001/reply`). The database uuid is also returned as `uuid`.

## Account

| Method | Path | Notes |
|---|---|---|
| GET | `/me` | `{user:{id,email}, companies:[{id,name,slug,role}]}`. Role here is the database key (`owner`, `admin`, `manager`, `agent`, `viewer`). Also turns pending email invites into memberships. Empty `companies` = show the create-workspace step. |
| POST | `/companies` | `{name, your_name?}` creates the workspace with default settings, issue clusters and empty ops numbers. |
| GET | `/workspace` | **Bootstrap.** Everything the screens need to start, in one call (shape below). |
| PATCH | `/me/profile` | `{name}` changes your display name (unique inside the company). |

### `GET /workspace`

```json
{
  "company": {"id": "uuid", "name": "DemoMart", "slug": "demomart"},
  "me": {"id": "uuid", "name": "Anita", "email": "a@b.com", "role": "Admin", "roleKey": "owner"},
  "settings": {
    "workspace": {"name": "...", "size": "small|medium|large", "operation": "", "timezone": "Asia/Kathmandu",
                  "hoursStart": "09:00", "hoursEnd": "18:00", "workDays": ["Sun","Mon"], "digest": false,
                  "digestTime": "08:00", "criticalEmail": true, "quietOn": false, "quietStart": "21:00", "quietEnd": "07:00"},
    "taxonomy": [{"name": "Fraud-Safety", "urgency": "Critical", "team": "Trust & Safety", "locked": true}],
    "keywords": {"Critical": "scam, fraud", "High": "", "Medium": "", "Low": "thanks"},
    "minConfidence": 70,
    "sla": {"firstResponse": {"Critical": 15, "High": 60, "Medium": 240, "Low": 1440}, "assignMode": "least-open", "escalateAfter": 120},
    "privacy": {"retentionDays": "365", "maskPhone": false, "useCorrections": true},
    "categoryMap": {"subscription_issue": "Payment"},
    "team": [{"id": "uuid", "name": "Anita", "email": "a@b.com", "role": "Admin", "status": "Active"},
             {"id": "uuid", "name": "x@y.com", "email": "x@y.com", "role": "Agent", "status": "Invited"}],
    "sources": [ /* see Sources */ ],
    "enterprise": {"connections": [ /* see Enterprise */ ]}
  },
  "clusters": [{"id": "late-window", "name": "...", "cat": "Delivery", "unit": "orders", "headline": null,
                "hyp": "text with {hub} placeholders", "reply": "Namaste {first}! ...", "keys": ["late","din"]}],
  "ops": {"hubs": {"A": {"city": "Kathmandu", "pos": [52, 48]}}, "hubCourier": [["A", "X", 6210]],
          "providers": [["eSewa", 6140]], "products": [{"sku": "...", "name": "...", "seller": "...", "units": 100, "price": 999}],
          "sellers": [{"name": "...", "orders": 100, "sla": 91.2, "target": 95}],
          "totals": {"orders": 0, "events": 0, "units": 0, "sessions": 0},
          "metrics": {"avgDeliveryDays": 0, "deliveryTarget": 0, "onTimeRate": 0, "paymentFailureRate": 0,
                      "avgRefundDays": 0, "refundTarget": 0, "chargebackRate": 0, "returnRefundDays": {}},
          "volumeFloor": 3000},
  "alerts": {
    "rules": {"critical-waiting": {"enabled": true, "threshold": 1, "notify": {"app": true, "email": false, "sms": false}}},
    "states": {"critical-waiting": {"status": "snoozed", "count": 3, "until": 1763000000000}},
    "signals": {"late-window": {"owner": "Anita", "ownerId": "uuid", "status": "Open", "notes": [{"at": "ISO", "text": "", "by": ""}]}},
    "investigations": [{"id": "INV-101", "clusterId": "late-window", "title": "", "owner": "Anita", "createdAt": "ISO", "status": "open"}],
    "outcomes": [{"id": "uuid", "date": "2026-11-16", "alert": "", "action": "", "before": "", "after": "Measuring (7 days)", "result": "Measuring"}]
  },
  "serverTime": "ISO"
}
```

Ops numbers start empty. Your order system fills them (`PUT /ops`). Until it does, rates that need a
denominator show as "not enough data".

## Inbox (conversations)

`GET /inbox/messages?days=14&limit=2000&updated_after=<ISO>` returns
`{"messages": [UiMessage], "serverTime": "ISO", "truncated": false}`. With `updated_after` it returns only
messages changed since then, of any age (the app polls this every few seconds), and `days` is ignored.
Newest first.

### UiMessage

```json
{
  "id": "MSG-1001", "uuid": "uuid", "cluster": "late-window", "category": "Delivery", "supportCategory": "delivery_delay",
  "urgency": "High", "team": "Operations", "text": "customer's words", "lang": "Roman Nepali", "channel": "WhatsApp",
  "kind": "dm", "confidence": 0.82, "modelVersion": "keyword-stub", "safetyOverride": false,
  "customer": {"name": "Sita Rai", "tier": "Regular customer", "orders": 0, "phone": "+977 9801234567"},
  "order": {"id": null, "provider": null, "hub": null, "courier": null, "dispatch": null, "amount": null, "status": null},
  "product": {"sku": null, "name": null, "seller": null, "price": null},
  "returnReason": null, "extra": {},
  "createdAt": "ISO", "updatedAt": "ISO", "status": "New|Open|Pending|Resolved",
  "owner": "Anita | Operations team | null", "ownerId": "uuid|null", "handledBy": "Anita|null", "handledAt": "ISO|null",
  "escalated": false, "fraud": "flagged|confirmed|safe|null", "fraudReasons": [],
  "corrected": false, "originalCategory": null, "urgencyOriginal": null, "labelConfirmed": false,
  "replies": [{"at": "ISO", "text": "", "by": "Anita", "delivery": "internal|sent", "kind": "reply|group_reply"}],
  "resolveMins": null, "firstReplyMins": null,
  "notes": [{"at": "ISO", "text": "", "by": ""}], "reply": "suggested reply text",
  "activity": [{"at": "ISO", "text": "Received via WhatsApp"}]
}
```

Fields that can be `null` inside `order` / `product` mean "not known". The screens must show a dash.

### Actions

Each returns the updated `UiMessage` unless noted. All need a role that can work conversations.

| Method | Path | Body | Notes |
|---|---|---|---|
| GET | `/inbox/messages/{ref}` | | one message |
| POST | `/inbox/messages/{ref}/open` | | New becomes Open and is taken by you if nobody owns it |
| POST | `/inbox/messages/{ref}/reply` | `{text, resolve?: bool}` | returns `{message, delivery: {status, error}}`. For a conversation from a connected platform the reply is sent through it. `409 window_closed` (24 hour rule) and `502 reply_failed` mean **nothing was saved as a reply** |
| POST | `/inbox/messages/bulk-reply` | `{ids: [ref], issue_id, resolve?: bool}` | uses the issue's reply template with each customer's first name. Returns `{results: [{id, ok, delivery, error}], messages: [UiMessage]}` |
| POST | `/inbox/messages/{ref}/assign` | `{owner_id: uuid \| null}` | agents can only assign to themselves |
| POST | `/inbox/messages/{ref}/escalate` | `{team}` | |
| POST | `/inbox/messages/{ref}/team` | `{team}` | route to a team without escalating |
| POST | `/inbox/messages/{ref}/confirm-label` | `{}` | |
| POST | `/inbox/messages/{ref}/correct` | `{category?, urgency?, team?}` | category and urgency in the product names (`"Delivery"`, `"High"`). `422 locked_category` when lowering Fraud-Safety |
| POST | `/inbox/messages/{ref}/fraud` | `{state: "safe" \| "confirmed"}` | `409 not_flagged` if there is no flag |
| POST | `/inbox/messages/{ref}/fraud-risk` | `{risk: "Low" \| "Flagged" \| "Confirmed" \| "Safe"}` | Low clears the flag |
| POST | `/inbox/messages/{ref}/resolve` | `{}` | |
| POST | `/inbox/messages/{ref}/notes` | `{text}` | internal note |
| POST | `/inbox/messages/{ref}/restore` | any of `status, owner_id, owner_team, escalated, fraud, label_confirmed, team, category, urgency, corrected` | the Undo button. Not for replies |
| POST | `/inbox/preview` | `{text}` | what the pipeline would decide, nothing stored: `{category, supportCategory, urgency, team, cluster, confidence, safetyOverride, keyword}` |

The original support-label endpoints still exist and work: `POST /classify`, `GET /messages`,
`GET /messages/{uuid}`, `POST /messages/correct`.

## Settings, issues, ops

| Method | Path | Body | Who |
|---|---|---|---|
| GET | `/settings` | | everyone. Same `settings` object as the bootstrap, with team and sources |
| PUT | `/settings/{section}` | `{value, summary?}` | Admin. `section` is `workspace`, `taxonomy`, `keywords`, `minConfidence`, `sla`, `privacy` or `categoryMap`. `value` has the shape shown above (`minConfidence` is a number). Answers `{section, value}`. `summary` is the audit line |
| PUT | `/alerts/rules` | `{value: {rule-id: rule}}` | Manager+. All six rule ids every time |
| GET | `/clusters` | | everyone |
| PUT | `/clusters` | `{value: [cluster]}` | Admin. Replaces all. An `other` cluster must stay |
| PUT | `/ops` | the `ops` object | Manager+ |
| DELETE | `/workspace/data` | `{confirm: "DELETE"}` | Admin. Deletes every conversation, correction and alert state, keeps settings and team |

## Team

| Method | Path | Body |
|---|---|---|
| GET | `/team` | `{members: [...], invites: [...]}` (same item shape as `settings.team`) |
| POST | `/team/invites` | `{email, role}` Admin |
| PATCH | `/team/members/{user_id}` | `{role?, name?}` Admin. `409 last_admin` if it would leave no Admin |
| DELETE | `/team/members/{user_id}` | Admin. Same guard |
| DELETE | `/team/invites/{invite_id}` | Admin |

## Audit

| Method | Path | Notes |
|---|---|---|
| GET | `/audit?type=&actor=&q=&since_days=&limit=100&offset=0` | Manager+. `{entries: [{id, at, actor, type, action, detail}], total}` |
| POST | `/audit/export` | `{action, detail}` any member. Records that someone exported data (type `export`) |

## Alerts, signals, investigations

| Method | Path | Body |
|---|---|---|
| PUT | `/alerts/states/{key}` | `{status: "acknowledged"\|"snoozed"\|"resolved", count?, until_ms?}` Manager+ |
| DELETE | `/alerts/states/{key}` | Manager+ |
| PUT | `/signals/{cluster_id}` | `{owner_id?: uuid\|null, status?: "Open"\|"Acknowledged"\|"Investigating"\|"Resolved"}` Manager+ |
| POST | `/signals/{cluster_id}/notes` | `{text}` Manager+ |
| POST | `/investigations` | `{cluster_id, owner_id?, title?}` Manager+ → `{id: "INV-101", ...}` |
| POST | `/outcomes` | `{alert, cluster_id?, action, before?}` Manager+ |
| PATCH | `/outcomes/{id}` | `{after, result: "Improved"\|"No clear change"\|"Worse"}` Manager+ |

Alert **rules are evaluated in the browser** from the live messages (the same code as the demo). The server
stores the rules, who acknowledged or snoozed what, signal owners and notes, investigations and outcomes.
Alerts show inside the app only. There is no email or SMS sending.

## Sources (connected channels)

`settings.sources` and `GET /sources` return the same list.

```json
{"id": "wh_ab12cd", "name": "DemoMart WhatsApp", "detail": "WhatsApp number id 1099...", "kind": "WhatsApp",
 "channel": "whatsapp", "status": "Connected|Paused|Needs attention", "statusDetail": null, "accountId": "1099...",
 "lastEventAt": "ISO|null"}
```

| Method | Path | Body | Who |
|---|---|---|---|
| GET | `/sources` | | everyone. `{sources: [...], webhooks: {whatsapp, messenger, instagram, tiktok: "<public url>"}, metaConfigured: bool, verifyTokenSet: bool}` |
| POST | `/sources/meta` | `{channel: "whatsapp"\|"facebook_page"\|"instagram", name, account_id, token \| code, waba_id?, pin?}` | Admin. Send `token` or `code` (Meta login window), not both. Checks it with Meta, subscribes the account, stores the token encrypted. An account this workspace already has is a reconnect (`200`, new token replaces the old, status back to Connected); one that belongs to another workspace is `409 already_connected`. Other errors: `422 meta_rejected` / `token_or_code`, `502 meta_unreachable`, `503 meta_not_configured` / `secrets_not_configured`. Answer is the source plus `subscribed` |
| PATCH | `/sources/{id}` | `{status: "Connected"\|"Paused"}` | Admin |
| DELETE | `/sources/{id}` | | Admin |

## Enterprise API (a large company connects its own system)

```json
{"id": "wh_x1y2z3", "name": "Daraz sandbox", "authMode": "bearer|signed", "callbackUrl": "https://...|null",
 "env": "sandbox|live", "created": "ISO", "apiKeyHint": "…a1b2", "hasSigningSecret": true,
 "endpoint": "https://<api>/v1/classify/wh_x1y2z3", "status": "Connected|Paused|Needs attention"}
```

| Method | Path | Body | Who |
|---|---|---|---|
| GET | `/enterprise/connections` | | Admin |
| POST | `/enterprise/connections` | `{name, auth_mode, callback_url?, env}` | Admin. Answer adds `apiKey` and `signingSecret` (both modes), **shown once**. `422 invalid_callback_url`, `409 too_many` (max per workspace), `503 secrets_not_configured` |
| PATCH | `/enterprise/connections/{id}` | `{name?, callback_url?, auth_mode?, status?}` | Admin |
| POST | `/enterprise/connections/{id}/regenerate-key` | | Admin. `{apiKey}` shown once, old key stops working |
| POST | `/enterprise/connections/{id}/rotate-secret` | | Admin. `{signingSecret, oldSecretValidSeconds}` |
| DELETE | `/enterprise/connections/{id}` | | Admin |
| POST | `/enterprise/connections/{id}/test` | `{text}` | Admin. Runs a message through the same pipeline without a real partner; returns the stored `UiMessage` |

Public (no login, secured by the platform's signature or the partner's key):
`POST /v1/classify/{webhook_id}`, `GET|POST /channels/whatsapp/webhook`, `GET|POST /channels/messenger/webhook`,
`GET|POST /channels/instagram/webhook`, `POST /channels/tiktok/webhook` (provisional).
Request and response shapes, signing, error codes, callbacks and the 24-hour reply window are in
[CHANNELS.md](CHANNELS.md).

Replying (`POST /inbox/messages/{ref}/reply`, and `/inbox/messages/bulk-reply` per conversation) also sends the reply
through the channel it came from when it can. `409 window_closed` means the 24-hour window is over; `502 reply_failed`
means the platform refused or could not be reached. In both cases the reply is **not** saved as a reply, the
conversation is not marked as answered, and only an activity line ("not sent") is kept, so the agent can try again.

## Local development without Supabase

`python -m scripts.dev_auth_server` serves a Supabase-shaped key set and a login that mints tokens for any email.
Point the backend at it (`SUPABASE_URL=http://127.0.0.1:54330`) and the frontend at it
(`VITE_DEV_AUTH_URL=http://127.0.0.1:54330`). It exists for local testing only and refuses to start when
`ENVIRONMENT=production`.
