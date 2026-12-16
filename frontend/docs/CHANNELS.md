# Channels and the partner API

The server side of this lives in the backend folder, and that file is the one to keep up to date:

**[`../../backend/docs/CHANNELS.md`](../../backend/docs/CHANNELS.md)**

It covers connecting WhatsApp, Facebook Messenger and Instagram through Meta, how webhooks and replies work (including
the 24 hour reply window), the partner API for large companies (signing requests, errors, callbacks), TikTok (marked
provisional) and a go-live checklist.

In the app, the screens for this are **Settings > Sources** (connect a Meta account by pasting a token) and
**Settings > Enterprise API** (make a partner connection, copy the key and signing secret once, send a test message).
