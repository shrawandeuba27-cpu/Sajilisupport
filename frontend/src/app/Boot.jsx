// Gets the app ready before any screen draws. Demo mode: nothing to do. Real mode: check the login, find the
// company, load the workspace and the recent conversations, then hand them to the store.
import { useCallback, useEffect, useRef, useState } from "react";
import { Navigate } from "react-router-dom";
import Logo from "../components/Logo.jsx";
import { api, rememberedCompany, setCompany, ApiError } from "../lib/api.js";
import { hydrateWorkspace } from "../lib/adapt.js";
import { AUTH_KIND, LIVE } from "../lib/config.js";
import { getSession, onAuthChange, setLoginNotice, signOut } from "../lib/session.js";

export const SIGNUP_KEY = "ss-signup";
const readSignup = () => { try { return JSON.parse(localStorage.getItem(SIGNUP_KEY) || "null"); } catch { return null; } };
const clearSignup = () => { try { localStorage.removeItem(SIGNUP_KEY); } catch { /* ignore */ } };

function Screen({ title, children }) {
  return (
    <div className="auth"><aside className="auth-side"><Logo dark /><div /><p className="auth-foot">SajiloSupport</p></aside>
      <main className="auth-main"><div className="auth-card"><h1>{title}</h1>{children}</div></main></div>
  );
}

function CreateWorkspace({ email, onCreated }) {
  const saved = readSignup() || {};
  const [name, setName] = useState(saved.company || "");
  const [you, setYou] = useState(saved.name || (email ? email.split("@")[0] : ""));
  const [err, setErr] = useState("");
  const [busy, setBusy] = useState(false);
  const submit = async (e) => {
    e.preventDefault();
    if (!name.trim() || !you.trim()) return setErr("Fill in both names.");
    setBusy(true); setErr("");
    try { await onCreated(name.trim(), you.trim(), saved); } catch (x) { setErr(x.message || "Could not create the workspace."); setBusy(false); }
  };
  return (
    <Screen title="Name your workspace">
      <p className="sec-sub left">This is your company's space in SajiloSupport. You will be its Admin and can invite your team later.</p>
      <form onSubmit={submit} noValidate>
        <div className="field"><label htmlFor="ws-name">Company name</label><input id="ws-name" value={name} onChange={(e) => setName(e.target.value)} autoFocus /></div>
        <div className="field"><label htmlFor="ws-you">Your name</label><input id="ws-you" value={you} onChange={(e) => setYou(e.target.value)} /></div>
        {err && <p className="error" role="alert">{err}</p>}
        <button className="btn primary lg block" type="submit" disabled={busy}>{busy ? "Creating..." : "Create workspace"}</button>
        <p className="switch"><button type="button" className="link-btn" onClick={() => signOut()}>Use a different account</button></p>
      </form>
    </Screen>
  );
}

export default function Boot({ children }) {
  const [state, setState] = useState({ phase: LIVE ? "loading" : "ready", boot: null, error: "", email: "" });
  const run = useRef(0);
  const phase = useRef(state.phase);
  phase.current = state.phase;

  const start = useCallback(async () => {
    const id = ++run.current;
    const set = (s) => { if (id === run.current) setState((x) => ({ ...x, ...s })); };
    set({ phase: "loading", error: "" });
    try {
      const session = await getSession();
      if (!session) return set({ phase: "login" });
      setLoginNotice(""); // a valid login: forget why an earlier one was refused
      let me = await api.get("/me");
      let list = me.companies;
      if (!list.length) {
        const saved = readSignup();
        if (saved && saved.company) {
          // the person filled in their company while signing up: use it, no second form
          try { await createWorkspace(saved.company, saved.name || session.email.split("@")[0], saved); me = await api.get("/me"); list = me.companies; } catch { /* fall through to the form */ }
        }
        if (!list.length) return set({ phase: "create", email: session.email });
      }
      const wanted = rememberedCompany();
      const company = list.find((c) => c.id === wanted) || list[0];
      setCompany(company.id);
      const [ws, inbox] = await Promise.all([api.get("/workspace"), api.get("/inbox/messages", { days: 14, limit: 2000 })]);
      hydrateWorkspace(ws);
      set({ phase: "ready", boot: { ws, messages: inbox.messages, serverTime: inbox.serverTime } });
    } catch (e) {
      if (e instanceof ApiError && e.status === 401) {
        // The server refused the login (api.js already saved the reason for the login page to show).
        if (e.code === "invalid_token") console.warn("The backend rejected this login token. The frontend and the backend are probably using different Supabase projects: VITE_SUPABASE_URL (frontend) must be the same project as SUPABASE_URL (backend/.env). Run `python -m scripts.check_link` in the backend folder.");
        return set({ phase: "login" });
      }
      set({ phase: "error", error: e.message || "Could not load your workspace." });
    }
  }, []);

  useEffect(() => {
    if (!LIVE) return undefined;
    start();
    // Supabase also reports token refreshes and tab refocus. Only a real change of login state restarts the app.
    return onAuthChange(async () => { const s = await getSession(); if (!s || phase.current !== "ready") start(); });
  }, [start]);

  if (!LIVE) return children(null);
  if (AUTH_KIND === "none") return <Screen title="Login is not set up"><p className="sec-sub left">Set <code>VITE_SUPABASE_URL</code> and <code>VITE_SUPABASE_PUBLISHABLE_KEY</code> in <code>frontend/.env</code>, or <code>VITE_DEV_AUTH_URL</code> for local testing, then restart the dev server.</p></Screen>;
  if (state.phase === "login") return <Navigate to="/login" replace />;
  if (state.phase === "loading") return <Screen title="Loading your workspace"><p className="sec-sub left" role="status">One moment.</p></Screen>;
  if (state.phase === "error") return <Screen title="Could not load"><p className="error" role="alert">{state.error}</p><button className="btn primary lg block" type="button" onClick={start}>Try again</button><p className="switch"><button type="button" className="link-btn" onClick={() => signOut()}>Log out</button></p></Screen>;
  if (state.phase === "create") return <CreateWorkspace email={state.email} onCreated={async (name, you, saved) => { await createWorkspace(name, you, saved); start(); }} />;
  return children(state.boot);
}

// Boot's start() can run more than once at the same moment (React StrictMode in dev, and the login listener
// firing right after sign-in). Each run sees "no companies yet", so without this guard every run creates its own
// workspace and the person ends up with two or three identical ones.
let creating = null;

/** Creates the workspace, then applies what the person said about their company while signing up. */
function createWorkspace(name, yourName, saved = {}) {
  if (creating) return creating; // a run is already creating it: wait for that one instead of making another
  creating = (async () => {
    const before = await api.get("/me");
    if (before.companies.length) { clearSignup(); setCompany(before.companies[0].id); return; } // a run that finished a moment ago
    await api.post("/companies", { name, your_name: yourName });
    clearSignup();
    try {
      const me = await api.get("/me");
      setCompany(me.companies[0].id);
      if (saved.size || saved.operation) {
        const ws = await api.get("/workspace");
        await api.put("/settings/workspace", { value: { ...ws.settings.workspace, name, size: saved.size || ws.settings.workspace.size, operation: saved.operation || ws.settings.workspace.operation }, summary: "Set up during sign-up" });
      }
    } catch { /* the workspace exists; these are only defaults */ }
  })().finally(() => { creating = null; });
  return creating;
}
