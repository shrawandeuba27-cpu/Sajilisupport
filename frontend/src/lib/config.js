// Where the app finds its backend. Put these in frontend/.env (see .env.example).
// With no VITE_API_URL the app runs in DEMO MODE: simulated data, nothing leaves the browser.
const env = import.meta.env;
const clean = (v) => String(v || "").trim().replace(/\/+$/, "");

export const API_URL = clean(env.VITE_API_URL);
export const SUPABASE_URL = clean(env.VITE_SUPABASE_URL);
export const SUPABASE_KEY = String(env.VITE_SUPABASE_PUBLISHABLE_KEY || env.VITE_SUPABASE_ANON_KEY || "").trim();
// Local testing only: the stand-in login server from backend/scripts/dev_auth_server.py
export const DEV_AUTH_URL = clean(env.VITE_DEV_AUTH_URL);

export const LIVE = !!API_URL;
export const AUTH_KIND = SUPABASE_URL && SUPABASE_KEY ? "supabase" : DEV_AUTH_URL ? "dev" : "none";
// How often the inbox asks the server for changes, in milliseconds.
export const POLL_MS = 5000;
