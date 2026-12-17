# Channels: how messages get in and how replies go out

Everything that arrives, from any channel, goes through one function (`app/services/ingest.py`), so a
WhatsApp message, a Facebook comment and a partner's API call all end up as the same kind of conversation
in the inbox: classified, checked by the safety rules, mapped to a product category, grouped into an issue,
saved, and (if auto-assign is on) given an owner.

**What is verified and what is not.** Everything below is covered by automated tests that use fake
platform payloads and a fake Meta server (`tests/test_channels*.py`). Nothing has been run against the real
Meta, TikTok or Daraz servers, because that needs accounts and approvals I do not have. Treat the first
real connection as a test and read "Before you go live" at the end.

## The three kinds of connection

| Kind | Who sets it up | How messages arrive | How replies leave |
|---|---|---|---|
| **Meta channels** (WhatsApp, Facebook Page, Instagram) | A workspace admin, in Settings > Sources | Meta calls our webhook | We call Meta's Graph API |
| **Partner API** (a big company like Daraz sends its own chats) | A workspace admin, in Settings > Enterprise API | The partner POSTs to `/v1/classify/{id}` | Optional signed callback to the partner's server |
| **TikTok** | provisional, see below | TikTok calls our webhook | not sent from here |

## Meta (WhatsApp, Messenger, Instagram)

One Meta app that **you** own serves every company. A company does not make its own app; it connects its
number or Page to yours.

### Server setup (once)

1. Create a Meta app (developers.facebook.com) and add WhatsApp and Messenger products.
2. Set these in `.env`: `META_APP_ID`, `META_APP_SECRET`, `META_VERIFY_TOKEN` (any long random string you
   make up), `SECRET_KEY` (see below) and `PUBLIC_BASE_URL` (the public https address of this API).
3. In the Meta dashboard, set each product's callback URL to the address the app shows under
   Settings > Sources:
   - `https://YOUR-API/channels/whatsapp/webhook`
   - `https://YOUR-API/channels/messenger/webhook`
   - `https://YOUR-API/channels/instagram/webhook`
   and the verify token to the same `META_VERIFY_TOKEN`. Meta calls `GET` on that address with
   `hub.challenge`; we answer it only when the token matches.
4. Meta needs app review and business verification before it lets you message strangers. That is a
   process with Meta, not something code can do.

### A company connects a channel

An Admin sends `POST /sources/meta` with `{channel, name, account_id, token}` (or `code` instead of `token`,
the one-time code from Meta's login window). The server:

1. checks the token can see that account (`GET /{account_id}`),
2. for WhatsApp: registers the number with the Cloud API when a `pin` is given, and subscribes the
   business account (`waba_id`) so Meta starts sending events,
3. for a Page or Instagram: subscribes the account to our webhook fields,
4. stores the token **encrypted** with `SECRET_KEY`.

One account can belong to only one workspace (`409 already_connected`). Connecting an account your own workspace already has is a reconnect: the new token replaces the old one and the status goes back to Connected (use it when a token expires).

### What arrives

Every webhook POST is verified with `X-Hub-Signature-256` (HMAC-SHA256 of the raw bytes with your app
secret) **before** anything is read. A wrong signature is `403 invalid_signature` and nothing is stored.
Then each event is matched to a connection by its account id:

- an account nobody connected, or a paused connection: counted as `dropped`, still answered `200`
  (so Meta does not keep retrying)
- reactions, stickers, edits: dropped
- a message with only an attachment is kept as `(image sent without text)`
- a repeat of the same message id is recognised and skipped (`duplicates`), so Meta's retries are safe
- if storing fails, the whole batch is answered `500 storage_failed` so Meta sends it again; what was
  stored already is skipped the second time

The answer is `{"received": n, "accepted": n, "duplicates": n, "dropped": n, "failed": n}`.

Facebook Page comments and Messenger DMs both come through the Page connection. A comment is
`kind = "comment"`: it shows in the inbox, but cannot be replied to from here.

### Replying

`POST /inbox/messages/{ref}/reply` saves the reply in the conversation. If the conversation came from a Meta
channel and the connection has a token, the reply is also sent first:

- **Inside 24 hours** of the customer's last message: sent through the Graph API, then saved as a reply.
- **After 24 hours**: nothing is sent and nothing is saved as a reply (`409 window_closed`). The conversation
  keeps an activity line saying it was not sent, and no "first reply" time is recorded. Meta only allows
  pre-approved template messages after the window, and templates are not built.
- If Meta refuses or is unreachable: `502 reply_failed` with a sentence for the agent, same handling (activity
  line only, the agent can try again). If Meta says the token is bad, the connection goes to **Needs
  attention** and an admin must connect it again.
- A conversation that did not come through a connected channel (the demo data, a comment, a partner event) saves
  the reply internally (`delivery: "internal"`).

Each send attempt is written to `outbound_events` (`kind = reply`) so a failed send can be found later.
Bulk replies work the same way, per conversation.

## Partner API (`POST /v1/classify/{webhook_id}`)

A partner gets an address, an API key and a signing secret when an Admin creates the connection
(`POST /enterprise/connections`). **The key and secret are shown once.** Only a hash of the key and an
encrypted copy of the secret are stored.

### Sign in: two ways

1. **Bearer key** (only if the connection's mode is `bearer`): `Authorization: Bearer <apiKey>`.
2. **Signed request** (works in both modes, required in `signed` mode):

   ```
   X-Sajilo-Timestamp: 1763640000                 (unix seconds)
   X-Sajilo-Signature: v1=<hex>
   hex = HMAC-SHA256(signingSecret, "<timestamp>." + <raw body bytes>)
   ```

   The timestamp must be within 5 minutes of the server clock (`TIMESTAMP_TOLERANCE`). The header may hold
   several signatures (`v1=aaa, v1=bbb`); any one that matches is accepted. That is what makes rotating a
   secret painless: after `rotate-secret` the new secret works at once and the old one keeps working for
   24 hours (`SECRET_OVERLAP_SECONDS`), so the partner can switch without dropping a request.

Sign the **exact bytes** you send. Do not re-serialise the JSON after signing.

### Request

One event:

```json
{"id": "chat-991", "text": "maile order gareko 6 din vayo ajhai aayena",
 "sent_at": "2026-11-20T08:15:00Z", "channel": "daraz_chat",
 "customer": {"id": "cus_81", "name": "Sita Rai", "phone": "+9779800000000"},
 "context": {"order": {"id": "DM-48211", "status": "Shipped", "amount": 3200}, "product": {"sku": "KET-240"}}}
```

or a batch: `{"events": [ ... up to 100 ... ]}`. `id` is the partner's own id for the message. **Sending the
same `id` again is safe**: it returns the first answer with `"duplicate": true` and stores nothing new.

### Response

```json
{"id": "chat-991", "duplicate": false,
 "result": {"ref": "MSG-1042", "category": "Delivery", "supportCategory": "delivery_delay", "urgency": "High",
            "team": "Logistics", "confidence": 0.91, "needsReview": false, "safetyOverride": false, "issue": "late-delivery"}}
```

(A batch answers `{"results": [ ... ]}`.) `needsReview` is true when confidence is below the workspace's
minimum-confidence setting.

### Errors

| Status | `code` | Meaning |
|---|---|---|
| 404 | `unknown_webhook` | no connection has that address |
| 401 | `bad_api_key` | missing or wrong Bearer key |
| 401 | `signature_required` | connection is in signed mode but the request was not signed |
| 401 | `missing_signature` `bad_timestamp` `stale_timestamp` `bad_signature` | what is wrong with the signature |
| 403 | `connection_paused` | an admin paused it |
| 400 | `invalid_json` `invalid_batch` `invalid_event` | the body; `invalid_event` says which field |
| 500 | `storage_failed` | could not save; send again (repeats are safe) |

### Callback (optional)

If the connection has a `callbackUrl`, the finished result is also **POSTed to the partner's server**,
signed the same way (same headers, same scheme, with the signing secret), with body
`{"id", "result", "processed_at"}`. It runs after the partner's request is answered. 5xx answers and network
errors are retried 3 times (1 s, 2 s waits). Every attempt is recorded in `outbound_events` (`kind = callback`,
status `pending`, `delivered` or `failed`).

The callback address must be `https://` and every address its name resolves to must be public, so a partner
(or someone with an Admin login) cannot make our server call our own internal network. The check runs when
the address is saved **and again** just before each delivery.

### Test without a partner

`POST /enterprise/connections/{id}/test` with `{text}` (Admin) pushes a message through the same pipeline and
returns the stored conversation. The Enterprise API screen uses this for its "Send a test" button.

## TikTok: provisional

I could not confirm TikTok's messaging webhook documentation, so `/channels/tiktok/webhook` is a best guess
(a `TikTok-Signature: t=<ts>,s=<hex>` header over `"<ts>.<body>"` with `TIKTOK_CLIENT_SECRET`, and a simple
payload). It is built so the shape is easy to change (`app/channels/security.py`, `app/channels/normalize.py`)
but **do not rely on it** before you have read TikTok's current documentation and tested with a real event.
It is off unless `TIKTOK_CLIENT_SECRET` is set.

## Secrets: `SECRET_KEY`

Channel access tokens and partner signing secrets are encrypted before they go in the database (Fernet).
Make a key once:

```bash
python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
```

Put it in `SECRET_KEY` and **back it up**. If it is lost or changed, stored tokens cannot be decrypted: the
affected connections go to *Needs attention* and every admin has to connect them again. Without
`SECRET_KEY`, the routes that store a token or secret answer `503 secrets_not_configured` instead of
saving it in plain text.

## Before you go live

- [ ] `SECRET_KEY`, `META_*`, `PUBLIC_BASE_URL` set; the API is on https
- [ ] Meta app reviewed, business verified, webhook verified in the dashboard
- [ ] Send a real WhatsApp message to a test number and watch it land in the inbox
- [ ] Reply to it inside 24 hours, then try one after 24 hours to see `window_closed`
- [ ] Give a partner a sandbox connection and have them verify your callback signature
- [ ] Read TikTok's current docs before turning TikTok on
- [ ] Run the API behind a proxy that limits request size and rate (there is no rate limiting in the app)
