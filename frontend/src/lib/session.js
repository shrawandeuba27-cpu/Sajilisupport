// Login. Supabase Auth in real use; the local stand-in server while you develop without a Supabase project.
import { createClient } from "@supabase/supabase-js";
import { AUTH_KIND, DEV_AUTH_URL, SUPABASE_KEY, SUPABASE_URL } from "./config.js";

const DEV_KEY = "ss-dev-session";
const listeners = new Set();
const emit = () => listeners.forEach((f) => { try { f(); } catch { /* a listener must not break login */ } });
export const onAuthChange = (f) => { listeners.add(f); return () => listeners.delete(f); };

let supa = null;
function client() {
  if (!supa) {
    supa = createClient(SUPABASE_URL, SUPABASE_KEY, { auth: { persistSession: true, autoRefreshToken: true, detectSessionInUrl: true } });
    supa.auth.onAuthStateChange(() => emit());
  }
  return supa;
}

export class AuthError extends Error {}

// Why the server turned the person away ("Your session expired."), for the login page to show. It is kept here and
// not in React state because refusing a login signs the person out, which restarts the app before anything else
// could report the reason.
let loginNotice = "";
export const setLoginNotice = (text) => { loginNotice = text || ""; };
export const getLoginNotice = () => loginNotice;

const readDev = () => { try { return JSON.parse(sessionStorage.getItem(DEV_KEY) || "null"); } catch { return null; } };
const writeDev = (v) => { try { v ? sessionStorage.setItem(DEV_KEY, JSON.stringify(v)) : sessionStorage.removeItem(DEV_KEY); } catch { /* private mode: the login lasts until reload */ memory = v; } };
let memory = null;

/** The current login: {token, email} or null. Refreshes an expiring Supabase token on its own. */
export async function getSession() {
  if (AUTH_KIND === "supabase") {
    const { data } = await client().auth.getSession();
    const s = data?.session;
    return s ? { token: s.access_token, email: s.user?.email || "" } : null;
  }
  if (AUTH_KIND === "dev") {
    const s = readDev() || memory;
    if (!s || s.expiresAt < Date.now() + 5000) return null;
    return s;
  }
  return null;
}

export async function signIn(email, password) {
  if (AUTH_KIND === "supabase") {
    const { error } = await client().auth.signInWithPassword({ email, password });
    if (error) throw new AuthError(/confirm/i.test(error.message) ? "Confirm your email first. We sent you a link." : /invalid/i.test(error.message) ? "That email and password do not match." : error.message);
    return;
  }
  if (AUTH_KIND === "dev") return devLogin(email);
  throw new AuthError("Login is not set up. Set VITE_SUPABASE_URL and VITE_SUPABASE_PUBLISHABLE_KEY.");
}

/** Returns {needsConfirmation: true} when Supabase wants the person to click an email link first. */
export async function signUp(email, password, name) {
  if (AUTH_KIND === "supabase") {
    const { data, error } = await client().auth.signUp({ email, password, options: { data: { full_name: name }, emailRedirectTo: `${window.location.origin}/login` } });
    if (error) throw new AuthError(/registered|exists/i.test(error.message) ? "That email already has an account. Log in instead." : error.message);
    return { needsConfirmation: !data.session };
  }
  if (AUTH_KIND === "dev") { await devLogin(email); return { needsConfirmation: false }; }
  throw new AuthError("Login is not set up. Set VITE_SUPABASE_URL and VITE_SUPABASE_PUBLISHABLE_KEY.");
}

async function devLogin(email) {
  let r;
  try { r = await fetch(`${DEV_AUTH_URL}/dev/login`, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ email }) }); }
  catch { throw new AuthError("Cannot reach the dev login server. Is `python -m scripts.dev_auth_server` running?"); }
  const body = await r.json().catch(() => ({}));
  if (!r.ok) throw new AuthError(body.error || "Login failed.");
  writeDev({ token: body.access_token, email: body.user?.email || email, expiresAt: Date.now() + (body.expires_in || 3600) * 1000 });
  emit();
}

export async function signOut() {
  if (AUTH_KIND === "supabase") { try { await client().auth.signOut(); } catch { /* already gone */ } }
  writeDev(null); memory = null;
  try { sessionStorage.removeItem("ss-company"); } catch { /* ignore */ }
  emit();
}
