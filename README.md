# SajiloSupport

**Know who to reply to first. Fix what keeps going wrong.**

SajiloSupport is a smart inbox for customer support teams. It reads customer messages written in **romanized Nepali and English** (the way people really type on WhatsApp and Messenger), works out what each message is about and how urgent it is, and puts the most important conversations at the top.

> *"sajilo" means "easy" in Nepali. The goal is to make support work easy.*

---

## Table of contents

1. [The problem](#1-the-problem)
2. [What SajiloSupport does](#2-what-sajilosupport-does)
3. [A message's journey (how it works)](#3-a-messages-journey-how-it-works)
4. [Key features](#4-key-features)
5. [Who is it for, and who can do what](#5-who-is-it-for-and-who-can-do-what)
6. [Try it in 2 minutes (demo mode)](#6-try-it-in-2-minutes-demo-mode)
7. [Run the full version on your computer](#7-run-the-full-version-on-your-computer)
8. [Connecting WhatsApp, Facebook Messenger, Instagram and TikTok](#8-connecting-whatsapp-facebook-messenger-and-instagram)
9. [Teaching the AI (training the model)](#9-teaching-the-ai-training-the-model)
10. [Technology used](#10-technology-used)
11. [Project folder map](#11-project-folder-map)
12. [Security and privacy](#12-security-and-privacy)
13. [Running the tests](#13-running-the-tests)
14. [Honest status: what works and what does not](#14-honest-status-what-works-and-what-does-not)
15. [Troubleshooting](#15-troubleshooting)
16. [Glossary](#16-glossary)

---

## 1. The problem

Imagine you run customer support for an online shop in Nepal. Every day, hundreds of messages arrive:

- *"kahile aauxa mero saree? 7 din bhaisakyo"* (When will my saree arrive? It's been 7 days)
- *"pasword birsiyeko, k garne?"* (I forgot my password, what do I do?)
- *"mero paisa kati bhayo bina meri jankari"* (money taken from my account without my knowledge)

Three things make this hard:

| Challenge | Why it hurts |
|---|---|
| **Mixed languages and spellings.** People write Nepali in English letters, mix in Hindi and English, and spell things many ways. | Most support tools only understand clean English, so they cannot sort these messages. |
| **No sense of priority.** Messages sit in one long list. | A customer reporting fraud waits behind someone asking about pricing. |
| **Repeated problems stay hidden.** | Fifty customers complain about the same late delivery, and nobody notices the pattern until it is a crisis. |

## 2. What SajiloSupport does

SajiloSupport does four jobs:

1. **Understands** each message: its category (payment, refund, delivery...) and how urgent it is.
2. **Sorts** the queue so the most important conversation is always first, and explains *why*.
3. **Routes** each message to the right team (Billing, Delivery, Security...).
4. **Spots patterns** across messages, so your team can fix the root cause instead of answering the same complaint again and again.

Every company gets its **own private workspace**. One company can never see another company's data.

## 3. A message's journey (how it works)

```
 Customer writes            SajiloSupport                       Your team
 ───────────────       ─────────────────────────────       ─────────────────────
 WhatsApp          ┐
 Messenger         ├──▶  1. Receive the message
 Instagram         │     2. Detect the language
 Partner's system  ┘     3. AI picks a category + urgency
                         4. Safety check: scary words?
                            (fraud, hacked, stolen...)
                            → forced to CRITICAL
                         5. Apply your company's rules
                         6. Assign to the right team ──▶  Live Inbox, sorted by
                                                          what needs a person first
                                                          Reply, assign, escalate,
                                                          resolve
                                                                  │
                         7. Corrections you make  ◀───────────────┘
                            are saved to improve the AI
```

**The safety net comes first.** If a message contains a danger word (such as *fraud, hacked, unauthorized, scam, stolen*), it is automatically marked **Critical** and sent to **Security**, no matter what the AI predicted. You can add your own words, including romanized Nepali ones.

### What the AI predicts

**13 categories**, each routed to a team:

| Category | Goes to team |
|---|---|
| Payment failure, Refund request, Subscription issue | Billing |
| Delivery delay, Order cancellation, Where's my order | Delivery |
| Account problem | Account Support |
| Password reset, Technical issue | Tech Support |
| Product complaint, General question | Customer Care |
| Fraud alert | Security |
| Pricing question | Sales |

**4 urgency levels:** Low, Medium, High, Critical.

Teams and categories can be edited in **Settings** for each company.

## 4. Key features

### For the person answering messages
- **Live Inbox** sorted by priority. It looks at urgency, time left on your reply promise, fraud flags and customer value. A **"Why this one?"** button explains each ranking.
- **Focus mode.** One conversation at a time, in batches of 10, with a drafted reply. Press `Ctrl+Enter` to send and jump to the next.
- **Reply once to many ("By issue" view).** If 40 people wrote about the same problem, send one reply to all of them. Critical and fraud-flagged messages are never included, so they always get a personal answer.
- **Fix the AI's mistakes.** If the category is wrong, change it. Mistakes can be undone (except a reply that was already sent).
- **Assign, escalate, resolve, reopen, add private notes**, and work on many messages at once.
- **Quick search** with `Ctrl+K` for pages, issues and conversations.

### For the person running the support team
- **Overview** that opens with "your queue": how many are waiting, with one button to start.
- **Issue Explorer and Root Causes.** See groups of messages about the same problem, and find what is behind them.
- **Operations pages** for Delivery, Payments, Returns, Products, Sellers and Locations. Complaints are divided by *your order numbers* to give a fair **rate per 1,000 orders**, compared with last week.
- **Alerts** with owners, status and notes. A segment needs at least 8 complaints before it can raise a Warning, so one angry customer never triggers a false alarm.
- **Outcomes.** Record whether an action you took actually improved things (before/after).
- **Audit log** of who did what.

### For the company owner or admin
- **Roles and teams.** Invite people by email and set their role.
- **Connect channels:** WhatsApp, Facebook Page, Instagram, or a partner API for larger companies.
- **Settings** for categories, teams, keyword rules, minimum confidence, reply deadlines (SLA), assignment style (manual, round robin, or least open tickets) and data retention.
- **Privacy tools:** export your data, delete conversations, choose how long to keep them (90, 180, 365 or 730 days).

### Honest by design
Every number shows where it came from, for example *"312 complaint conversations · 21,970 delivered orders · baseline 8.7"*. When something has not been measured, SajiloSupport says so instead of inventing a score.

## 5. Who is it for, and who can do what

SajiloSupport is built for online shops, delivery companies, payment and subscription businesses, and anyone handling customer chat in Nepal and South Asia.

The **server** enforces what each role may do. The screens simply hide what you cannot use.

| Role | Can do |
|---|---|
| **Viewer** | Read conversations and dashboards |
| **Agent** | Everything a Viewer can, plus reply, triage, assign, escalate, resolve and correct labels |
| **Manager** | Everything an Agent can, plus own alerts, record outcomes and enter order numbers |
| **Admin** | Everything a Manager can, plus change settings, people and connections |

## 6. Try it in 2 minutes (demo mode)

No accounts, no database, no setup. The demo uses **simulated data** that runs inside your browser.

**You need:** [Node.js](https://nodejs.org) version 18 or newer.

```bash
cd frontend
npm install
npm run dev
```

Open **http://localhost:5173** and click **"explore the demo dashboard"**.

A "DEMO DATA" banner reminds you nothing is real.

## 7. Run the full version on your computer

The full version has two programs that talk to each other. Run each in its own terminal window.

**You need:**
- Python 3.11 or newer
- Node.js 18 or newer
- A free [Supabase](https://supabase.com) project (it provides the database and login)

### Step 1: Set up Supabase

1. Create a project at supabase.com and remember the **database password** you choose.
2. Open **SQL Editor** and run these two files, **in this order, once each**:
   1. `backend/supabase/migrations/20261114000000_init.sql`
   2. `backend/supabase/migrations/20261115000000_workspace.sql`
3. Go to **Authentication → URL Configuration**:
   - Set **Site URL** to `http://localhost:5173`
   - Add `http://localhost:5173/login` to **Redirect URLs**
   - *(Optional, for quick testing)* turn off "Confirm email". Turn it back on before real use.

### Step 2: Start the backend (terminal 1)

```bash
cd backend
python -m venv venv
source venv/bin/activate          # Windows: venv\Scripts\activate
pip install -r requirements-ml.txt
cp .env.example .env              # then open .env and fill in the values below
python -m scripts.check_supabase  # says OK / NOTE / FAIL for each check
uvicorn app.main:app --reload
```

The backend is now running at **http://localhost:8000**. Open **http://localhost:8000/docs** to see and try every route.

In `backend/.env`, fill in at least:

| Setting | Where to find it |
|---|---|
| `DATABASE_URL` | Supabase → Connect → **Session pooler** string, with your password in it |
| `SUPABASE_URL` | Supabase → Project Settings → API → Project URL |
| `CORS_ORIGINS` | `http://localhost:5173` |

### Step 3: Start the frontend (terminal 2)

```bash
cd frontend
npm install
cp .env.example .env.local        # then open .env.local and fill in the values below
npm run dev
```

In `frontend/.env.local`, fill in:

| Setting | Value |
|---|---|
| `VITE_API_URL` | `http://localhost:8000` |
| `VITE_SUPABASE_URL` | The same project URL as the backend |
| `VITE_SUPABASE_PUBLISHABLE_KEY` | The **publishable** (anon) key. **Never** use the secret or service_role key here. |

Open **http://localhost:5173**, sign up, and name your workspace.

### Step 4: Check that both sides are connected

With the backend running, from the `backend` folder:

```bash
python -m scripts.check_link
```

It tells you exactly what to fix if something is wrong.

### Step 5 (optional): Fill your workspace with sample conversations

```bash
python -m scripts.seed_demo --email you@example.com --company "My Shop"
```

### The three settings that must agree

| Where | Setting | Must be |
|---|---|---|
| `frontend/.env.local` | `VITE_API_URL` | The address the backend runs on: `http://localhost:8000` |
| `backend/.env` | `CORS_ORIGINS` | The address in your browser bar: `http://localhost:5173` (`localhost` and `127.0.0.1` are **different**) |
| Both files | Supabase URL | The **same** Supabase project |

> **Tip:** Settings files are only read when a program starts. Restart `npm run dev` or `uvicorn` after editing one.

### No Supabase yet?

For local experiments only, run a stand-in login from the `backend` folder:

```bash
python -m scripts.dev_auth_server
```

Then set `VITE_DEV_AUTH_URL=http://127.0.0.1:54330` in `frontend/.env.local`, and start the backend with `SUPABASE_URL=http://127.0.0.1:54330`. Any password works. It needs a local Postgres database and is **never** for real use.

## 8. Connecting WhatsApp, Facebook Messenger and Instagram

An **Admin** connects messaging channels from **Settings → Sources**. You need the correct account ID and an access token that belongs to that account. The ID and token are different values; do not paste a token into an ID field.

> **Important:** Meta changes its dashboard labels from time to time. The steps below describe the usual Meta setup flow. Your app may need Meta permissions, App Review or business verification before it can receive messages from real customers. The project documentation says live connections still need testing against the real Meta services.

### 8.1 What you need before connecting

- A SajiloSupport account with the **Admin** role.
- Access to the Meta Business Portfolio that owns the business assets.
- A Meta for Developers account: <https://developers.facebook.com/>.
- A Meta app configured for the channel(s) you want to connect.
- For Messenger: a Facebook Page.
- For Instagram: an Instagram **Professional** account (Business or Creator) linked to a Facebook Page.
- For WhatsApp: a WhatsApp Business Account (WABA) and a registered business phone number.

### 8.2 Understand the IDs and tokens

| Value | What it identifies or authorizes |
|---|---|
| **Meta App ID** | The integration app registered in Meta for Developers |
| **Meta App Secret** | Proves the identity of the Meta app; keep it private |
| **Facebook Page ID** | Your Facebook business Page |
| **Page Access Token** | Authorizes API actions for that Facebook Page |
| **Instagram Professional Account ID** | Your linked Instagram Business or Creator account |
| **WhatsApp Business Account ID (WABA ID)** | Your WhatsApp Business Account |
| **WhatsApp Phone Number ID** | The specific phone number connected to the WhatsApp Cloud API |
| **Access Token** | Authorizes API requests for the relevant Meta asset |
| **Webhook Verify Token** | A random text value you create yourself; Meta does not issue it |

A Page Access Token is generally used for the Facebook Page and its linked Instagram messaging connection. WhatsApp uses a WhatsApp-authorized access token together with the WABA ID and Phone Number ID.

### 8.3 Create or open the Meta app

This is normally configured once by the team operating the SajiloSupport integration.

1. Open <https://developers.facebook.com/> and sign in.
2. Open **My Apps** and select the app configured for SajiloSupport. If you are setting up a new integration, create an app and add the relevant products.
3. Configure the products required by your channels:
   - **Messenger** for Facebook Page messages.
   - **Instagram API / Instagram Messaging** for Instagram messages.
   - **WhatsApp** for WhatsApp Cloud API.
4. In **App Settings → Basic**, locate the **App ID** and **App Secret**.
5. Keep the App Secret private. It belongs on the backend only; never put it in frontend code or a public GitHub repository.

The backend environment also needs the following integration settings:

| Backend setting | What to enter |
|---|---|
| `META_APP_ID` | The Meta app's App ID |
| `META_APP_SECRET` | The Meta app's App Secret |
| `META_VERIFY_TOKEN` | A long random string that you create |
| `PUBLIC_BASE_URL` | The public HTTPS base URL of your SajiloSupport API |
| `SECRET_KEY` | A Fernet key used to encrypt saved channel tokens |

Generate `SECRET_KEY` from the backend environment:

```bash
python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
```

Save this key securely and back it up. **Do not generate a new key on every deployment.** Losing or changing it can make previously saved channel tokens unreadable.

Create a random value for `META_VERIFY_TOKEN` using a password manager or secure random generator. Enter the exact same value in the backend environment and the Meta webhook configuration. Restart/redeploy the backend after changing environment variables.

### 8.4 Get the Facebook Page ID and Page Access Token

You need these for Facebook Messenger. You will also use the Page Access Token when connecting an Instagram account linked to that Page.

1. Open <https://business.facebook.com/> and select the correct business portfolio.
2. Confirm that your Facebook account has permission to manage the Page and its messages.
3. Open the Meta Graph API Explorer: <https://developers.facebook.com/tools/explorer/>.
4. Select the Meta app configured for SajiloSupport.
5. Generate a User Access Token and request the Page permissions required by your Meta app. Depending on the integration and Meta's current permission model, these commonly include `pages_show_list`, `pages_read_engagement`, `pages_manage_metadata` and `pages_messaging`.
6. In Graph API Explorer, request:

```http
GET /me/accounts?fields=id,name,access_token,tasks
```

7. Find the correct Facebook Page in the response:
   - `id` is the **Facebook Page ID**.
   - `access_token` is the **Page Access Token**.

The User Access Token used to make the request is not the same as the Page Access Token. For production, configure an appropriately authorized long-lived or System User token through Meta Business Settings. Temporary testing tokens can expire.

### 8.5 Get the Instagram Professional Account ID

Instagram messaging requires an Instagram Professional account linked to a Facebook Page.

1. Switch the Instagram account to **Professional** (Business or Creator), if it is not already.
2. In Meta Business Suite or the Facebook Page settings, connect the Instagram account to the correct Facebook Page.
3. Confirm that your Facebook account has the required Page permissions.
4. In Graph API Explorer, use the Page Access Token and request:

```http
GET /me/accounts?fields=id,name,access_token,instagram_business_account
```

5. Find the correct Page. In its result:
   - The Page-level `id` is the **Facebook Page ID**.
   - `instagram_business_account.id` is the **Instagram Professional Account ID**.
   - The Page-level `access_token` is the **Page Access Token**.

Use the Instagram Professional Account ID as the Instagram account identifier in SajiloSupport and the Page Access Token when the connection asks for the token.

Depending on your Meta app and account setup, Instagram permissions may include `instagram_basic`, `instagram_manage_messages` and `pages_manage_metadata`. Meta may require App Review, Advanced Access or business verification before your app can message or receive messages from people outside its tester/developer roles. Check the permissions and access level displayed in your Meta app dashboard.

### 8.6 Get the WhatsApp Business Account ID and Phone Number ID

WhatsApp uses two separate IDs:

- **WABA ID:** identifies the WhatsApp Business Account.
- **Phone Number ID:** identifies the specific business phone number connected to the Cloud API.

To find them:

1. Open the SajiloSupport Meta app in Meta for Developers.
2. Add or open the **WhatsApp** product and follow its setup flow.
3. Select the correct Meta Business Portfolio, WhatsApp Business Account and business phone number. Complete the verification steps requested by Meta.
4. To find the **WABA ID**, open Meta Business Settings: <https://business.facebook.com/settings/>. Go to **Accounts → WhatsApp Accounts**, select the correct account and copy its ID.
5. To find the **Phone Number ID**, open the WhatsApp product's **API Setup** or **Getting Started** panel. Meta displays it beside the selected phone number.

You can also retrieve the phone numbers attached to a WABA using the Graph API:

```http
GET /{WABA_ID}/phone_numbers
```

Use a token with the required WhatsApp permissions. The response contains the Phone Number ID for each registered number.

For an initial test, Meta's WhatsApp **API Setup / Getting Started** panel may provide a temporary access token. For production, create or select a **System User** in Meta Business Settings, assign the required WhatsApp assets, and generate a token for the SajiloSupport Meta app. Common WhatsApp permissions include `whatsapp_business_management` and `whatsapp_business_messaging`.

Keep the WABA ID, Phone Number ID and access token recorded separately. Do not put the WABA ID into a field asking for the Phone Number ID.

### 8.7 Configure Meta webhooks

Webhooks let Meta send incoming customer messages to your SajiloSupport backend. The backend must be publicly reachable over HTTPS.

Use the callback URL for the channel you are configuring. The route paths in this project are:

| Channel | Callback path |
|---|---|
| WhatsApp | `/channels/whatsapp/webhook` |
| Facebook Messenger | `/channels/messenger/webhook` |
| Instagram | `/channels/instagram/webhook` |

The full callback URL is your `PUBLIC_BASE_URL` followed by the relevant path. For example, if your API base URL is `https://your-api.example.com`, the WhatsApp callback is `https://your-api.example.com/channels/whatsapp/webhook`.

1. In Meta for Developers, open the relevant product's **Webhooks** or **Configuration** section.
2. Enter the full callback URL.
3. Enter the exact `META_VERIFY_TOKEN` configured on your backend.
4. Select **Verify and Save**.
5. Subscribe to the message events required by that product:
   - WhatsApp: `messages`.
   - Messenger: messaging events.
   - Instagram: messaging events.
6. For WhatsApp, ensure the Meta app is subscribed to the relevant WABA so events for its phone numbers are delivered to the webhook.
7. Send a real test message and check the SajiloSupport inbox and backend logs.

Successful webhook verification only confirms the verification handshake. It does not by itself prove that account permissions, message subscriptions or production access are correct.

### 8.8 Connect the channel in SajiloSupport

Once the Meta app, account permissions and webhook are configured:

1. Sign in to SajiloSupport using an Admin account.
2. Open **Settings → Sources**.
3. Choose the channel you want to connect.
4. Enter the account name, the correct account ID and the access token for that asset.
5. For WhatsApp, use the Phone Number ID as the phone-number account identifier and provide the WABA ID wherever the connection form requests it.
6. Save/connect the source.
7. Check that the source status shows **Connected**.
8. Send a test message from a separate customer account and confirm that it appears in the correct SajiloSupport workspace.

Use this mapping as a guide:

| SajiloSupport channel | Account ID | Token |
|---|---|---|
| Facebook Messenger | Facebook Page ID | Page Access Token |
| Instagram | Instagram Professional Account ID | Page Access Token for its linked Page |
| WhatsApp | WhatsApp Phone Number ID; provide WABA ID separately if requested | WhatsApp-authorized access token |

The current Settings form is authoritative for the exact fields it requests. Do not guess a field or substitute one ID type for another.

### 8.9 TikTok connection status

TikTok is **not currently a verified, ready-to-use customer direct-message integration in this project**. The project documentation marks the TikTok webhook as provisional and says it has not been tested against TikTok's real servers.

Creating a TikTok Developer app and obtaining a Client Key, Client Secret or OAuth access token does not automatically provide access to TikTok inbox/direct messages.

If you want to investigate a future TikTok integration:

1. Open <https://developers.tiktok.com/> and register a developer app.
2. Review the products and scopes currently available to that app.
3. Confirm that the specific messaging API/event you need is available to your approved app.
4. Complete any required review and approval.
5. Implement and test the integration with real TikTok events before enabling it in production.

TikTok OAuth tokens and user identifiers are not interchangeable with Meta Page tokens, WhatsApp tokens, Page IDs or Instagram IDs.

Official TikTok references:
- <https://developers.tiktok.com/>
- <https://developers.tiktok.com/doc/webhooks-overview>

### 8.10 Security rules

- Never paste access tokens, App Secrets, database passwords or `SECRET_KEY` into GitHub, screenshots, public documents or support chats.
- Never put Meta App Secrets or access tokens in frontend environment variables beginning with `VITE_`; frontend variables are exposed to the browser.
- Keep secrets in the backend environment (for example, Render Environment settings) or a secure secrets manager.
- Keep `SECRET_KEY` stable and backed up because SajiloSupport uses it to encrypt stored channel tokens.
- Give each integration only the permissions it needs.
- If a token or secret is exposed, revoke or rotate it in the provider dashboard and update the backend configuration.
- Test with a separate test Page, Instagram account or phone number before connecting a real customer's production channel.

For the project's lower-level implementation details, see `backend/docs/CHANNELS.md`.

## 9. Teaching the AI (training the model)

The project includes training code and a model trained on **synthetic (computer-made) example messages**. A model trained on synthetic messages is a good start for testing, but it must be retrained on **real, labeled messages** before you rely on it. Until a model file is loaded, a simple keyword stub labels messages, and the `/health` page says which one is active.

```bash
cd backend

# Train on your own labeled messages
# (CSV columns: raw_text, category, urgency)
python -m ml.train --data data/my_labeled_messages.csv --gold data/gold.csv

# Restart the API. GET /health should now say "trained_model".
uvicorn app.main:app --reload
```

**How training works, in plain words:** the script removes duplicate messages, sets aside a *gold test set* the model never studies, learns word and letter patterns (TF-IDF), trains a classifier (a linear SVM) for category and one for urgency, then prints precision, recall and F1 scores and saves the model and a report to `backend/models/`.

**Learning from your team's corrections.** Every fix an agent makes is stored together with the AI's first guess. Export them as new training data:

```bash
python -m ml.export_corrections --out data/corrections_export.csv
python -m ml.train --data data/my_labeled_messages.csv data/corrections_export.csv --gold data/gold.csv
```

Only companies that left "Use our corrections to improve the model" switched on are exported.

**What good training data looks like:**
- 1,000+ distinct labeled messages for a first real run, 1,500 to 3,000+ before showing a score to a company
- About 200 real messages kept aside as a gold test set
- Real customer messages, not copy-pasted templates

Labeling rules are in `backend/labeling_guidelines.md`.

> The included model reports about 80% category accuracy and 71% urgency accuracy, but on a small, **synthetic** test set of 89 messages. Treat these as proof that the pipeline works, **not** as real-world accuracy.

## 10. Technology used

| Part | Technology |
|---|---|
| Website and dashboard | **React 18**, **Vite**, React Router |
| API server | **Python**, **FastAPI**, Uvicorn |
| Database | **PostgreSQL** on **Supabase**, with SQLAlchemy |
| Login | **Supabase Auth** (checked on the server with JWT tokens) |
| AI | **scikit-learn**: TF-IDF features and a calibrated linear SVM |
| Channels | Meta Graph API (WhatsApp, Messenger, Instagram), partner API with signed requests |
| Tests | **pytest** (387 tests) |

## 11. Project folder map

```
sajilosupport/
├── README.md                  ← you are here
├── backend/                   The brain: API, database, AI
│   ├── app/
│   │   ├── main.py            Starts the API
│   │   ├── taxonomy.py        The 13 categories, 4 urgency levels, category → team map
│   │   ├── core/              Settings, database, login checks, roles
│   │   ├── models/            Database tables
│   │   ├── schemas/           Shapes of requests and responses
│   │   ├── routers/           The API routes (inbox, settings, team, audit, alerts...)
│   │   ├── channels/          WhatsApp / Meta / partner code
│   │   └── services/          The pipeline: classifier, safety rules, assignment, replies...
│   ├── ml/                    Training scripts
│   ├── models/                Saved AI model and its score report
│   ├── data/                  Example training data
│   ├── supabase/migrations/   SQL that creates the database
│   ├── scripts/               Helper tools (checks, demo data, cleanup)
│   ├── docs/                  API.md and CHANNELS.md
│   └── tests/                 387 automatic tests
└── frontend/                  The face: what people see
    └── src/
        ├── site/              Landing page, login, sign-up
        ├── app/               Dashboard screens (Overview, Live Inbox, Alerts, Settings...)
        ├── components/        Buttons, charts, icons
        ├── lib/               API calls, login, calculations
        └── data/              Demo-mode sample data
```

More detail lives in `backend/README.md`, `frontend/README.md`, and the full API reference in `backend/docs/API.md`.

## 12. Security and privacy

- **Companies are walled off from each other.** The company is worked out from the logged-in user, never from what the browser sends. Asking for another company's message looks exactly like asking for one that does not exist. Tests fail if this protection is removed.
- **The database also protects itself.** The browser can only *read* its own company's rows and can write nothing. All writes go through the server.
- **Original messages are never overwritten.** The database refuses to edit a stored message's text.
- **Secrets are encrypted** (channel tokens, partner signing secrets) before being saved.
- **Signed requests** protect the partner API from forgery and replay.
- **You control retention.** Choose how long to keep conversations, export your data, or delete it.

### Please never share these files

`backend/.env` and `frontend/.env.local` hold **real passwords and keys**. They are listed in `.gitignore`, so do not commit or upload them anywhere. If a copy of one has ever been shared (in a zip, chat or screenshot), **rotate** those secrets: reset the Supabase database password, make a new `SECRET_KEY` and `META_APP_SECRET`, and so on.

## 13. Running the tests

```bash
cd backend
pip install -r requirements-dev.txt
python -m pytest
```

The database tests need a throwaway Postgres. **Never point them at Supabase**. The tests refuse if they detect it.

```bash
docker run --rm -d -p 54329:5432 -e POSTGRES_HOST_AUTH_METHOD=trust --name sajilo-test-db postgres:16
export TEST_DATABASE_URL=postgresql://postgres@127.0.0.1:54329/postgres
python -m pytest
```

Without `TEST_DATABASE_URL`, the database tests are skipped and the rest still run.

## 14. Honest status: what works and what does not

**Works** (tested against a local Postgres and a browser):
sign up, workspaces and roles, the inbox with reply / assign / escalate / resolve, fraud review, label corrections and undo, group replies, rates and alerts, outcomes, settings, team invites, audit log, data export and deletion, the partner API with signed requests, and connecting Meta accounts by token.

**Not finished or not verified live:**

- Supabase, Meta, TikTok and Daraz were **not tested against the real services**. TikTok is marked provisional.
- **No email or SMS alerts.** Alerts show inside the app only. Invites are saved without sending an email; the person signs up with that address and joins automatically.
- **No WhatsApp message templates**, so you can only reply within 24 hours of the customer's last message.
- The included AI model learned from **synthetic** data and needs real data before a pilot.
- New messages appear by **polling** (about every 5 seconds), not instant push.
- Rates and alert rules are calculated **in the browser** (last 14 days, up to 2,000 conversations). This is fine for a pilot, but should move to the server for large workspaces.
- Language detection is a **simple guess** based on script and common words.
- Outcomes (did the fix work?) are **typed in by a person**, not measured automatically.
- **No rate limiting** yet. Put the API behind a proxy that limits request size and speed.

## 15. Troubleshooting

| Problem | What to try |
|---|---|
| Browser says "CORS error" or the app cannot reach the backend | `CORS_ORIGINS` must match your browser address **exactly**. Run `python -m scripts.check_link`. |
| `check_supabase` cannot connect and the host starts with `db.` | Your network may not support that connection type. Use the **Session pooler** string instead. |
| Confirmation email leads to a dead page | Set Site URL and Redirect URLs in Supabase (see Step 1). |
| Changed a settings file but nothing changed | Restart `npm run dev` or `uvicorn`. |
| Most messages show "Other" and low confidence | No trained model is loaded. Train one (Section 9) and restart the API. |
| Password has special characters and the database will not connect | URL-encode it in `DATABASE_URL` (`@` becomes `%40`). |

## 16. Glossary

| Word | Meaning |
|---|---|
| **Workspace** | One company's private space inside SajiloSupport |
| **Romanized Nepali** | Nepali written in English letters ("k garne?") |
| **Triage** | Sorting by importance so the urgent things come first |
| **SLA** | The promise of how fast you will reply |
| **Webhook** | A way for WhatsApp, Messenger and others to push new messages to us |
| **API** | A set of doors that programs use to talk to each other |
| **Backend / Frontend** | The behind-the-scenes server / the screens people use |
| **Supabase** | A service that provides the database and login |
| **TF-IDF + SVM** | The simple, fast AI method used to classify messages |
| **Gold set** | Carefully labeled real messages used only to test the AI, never to teach it |
| **Row level security** | Database rules that stop one company from reading another's rows |

---

*Built to make customer support calmer, fairer and faster for everyone who writes the way they speak.*
