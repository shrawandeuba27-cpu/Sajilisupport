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
8. [Connecting WhatsApp, Facebook and Instagram](#8-connecting-whatsapp-facebook-and-instagram)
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

## 8. Connecting WhatsApp, Facebook and Instagram

Admins connect channels from **Settings → Sources**: paste an access token, and messages start flowing in. Replies you type in the inbox are sent back through the same platform.

Larger companies can use the **Enterprise API** (Settings → Enterprise API). It creates a partner connection with an API key and a signing secret (shown once), supports signed requests and signed callbacks, and can send a test message.

Before connecting, set these in `backend/.env`:

| Setting | Purpose |
|---|---|
| `SECRET_KEY` | Encrypts stored tokens. **Back it up!** If you lose it, every connection must be set up again. |
| `PUBLIC_BASE_URL` | The public https address of your API |
| `META_APP_ID`, `META_APP_SECRET` | From your Meta developer app |
| `META_VERIFY_TOKEN` | Any long random text you invent; put the same text in the Meta dashboard |

Generate a `SECRET_KEY` with:

```bash
python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
```

Full details: `backend/docs/CHANNELS.md`.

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
