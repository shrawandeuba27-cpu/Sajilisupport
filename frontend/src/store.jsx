import { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState } from "react";
import { CLUSTER, TAXONOMY, USER, generateDataset, makeChannelMessage, makeLiveMessage } from "./data/demo.js";
import { DEFAULT_RULES, DEFAULT_SETTINGS, OUTCOME_SEED, SIGNAL_SEED, seedAudit } from "./data/seed.js";
import { classify, evaluate } from "./lib/alerts.js";
import { clusterStats, fmtRate, needsReply } from "./lib/analytics.js";
import { api } from "./lib/api.js";
import { POLL_MS } from "./lib/config.js";
import { setTeamNames, toAlerts, toMessage, toOutcome, toSettings } from "./lib/adapt.js";

const Ctx = createContext(null);
export const useStore = () => useContext(Ctx);

const readTheme = () => { try { return localStorage.getItem("ss-theme") || "light"; } catch { return "light"; } };
const errText = (e) => (e && e.message) || "Something went wrong.";
const isoMinus = (iso, ms) => new Date(Date.parse(iso) - ms).toISOString();

/* What an Undo has to put back. Only workflow fields, never the customer's words or anything already sent. */
const snapshot = (m) => ({
  status: m.status,
  owner_id: m.ownerId || null,
  owner_team: !m.ownerId && m.owner && / team$/.test(m.owner) ? m.owner.replace(/ team$/, "") : null,
  escalated: !!m.escalated,
  fraud: m.fraud || null,
  label_confirmed: !!m.labelConfirmed,
  team: m.team,
  category: m.category,
  urgency: m.urgency,
  corrected: !!m.corrected,
});

/* `boot` is null in demo mode (simulated data, nothing leaves the browser). In real mode it is what the server
   sent at start: {ws, messages, serverTime}. Every action then goes to the Python backend and the screen shows
   what the server answered. */
export function StoreProvider({ children, boot = null }) {
  const real = !!boot;
  const [messages, setMessages] = useState(() => (real ? boot.messages.map(toMessage) : generateDataset(Date.now())));
  const [live, setLive] = useState(true);
  const [conn, setConn] = useState("ok");
  const [now, setNow] = useState(Date.now());
  const [range, setRange] = useState("24h");
  const [filters, setFilters] = useState({ channel: "", lang: "" });
  const [theme, setThemeState] = useState(readTheme);
  const boota = useMemo(() => (real ? toAlerts(boot.ws.alerts) : null), []); // eslint-disable-line react-hooks/exhaustive-deps
  const [rules, setRules] = useState(real ? boota.rules : DEFAULT_RULES);
  const [alertState, setAlertState] = useState(real ? boota.states : {});
  const [signalState, setSignalState] = useState(real ? boota.signals : SIGNAL_SEED);
  const [outcomes, setOutcomes] = useState(real ? boota.outcomes : OUTCOME_SEED);
  const [investigations, setInvestigations] = useState(real ? boota.investigations : []);
  const [audit, setAudit] = useState(() => (real ? [] : seedAudit(Date.now())));
  const [settings, setSettings] = useState(real ? toSettings(boot.ws.settings) : DEFAULT_SETTINGS);
  const [toasts, setToasts] = useState([]);
  const [policyOpen, setPolicyOpen] = useState(false);
  const [paletteOpen, setPaletteOpen] = useState(false);
  const msgRef = useRef(messages);
  msgRef.current = messages;
  const settingsRef = useRef(settings);
  settingsRef.current = settings;
  const nextNum = useRef(1001 + 1862);
  const idRef = useRef(1);
  const loadedAt = useRef(Date.now());
  const since = useRef(real ? boot.serverTime : null);
  const rulesTimer = useRef(null);

  const roleKey = real ? USER.roleKey : "owner";
  const can = useMemo(() => ({ work: roleKey !== "viewer", manage: ["owner", "admin", "manager"].includes(roleKey), admin: ["owner", "admin"].includes(roleKey) }), [roleKey]);

  useEffect(() => { document.documentElement.dataset.theme = theme; }, [theme]);
  const setTheme = (t) => { setThemeState(t); try { localStorage.setItem("ss-theme", t); } catch { /* ignore */ } };

  /* demo: a timer makes up new conversations. Real: ask the server what changed. */
  useEffect(() => {
    if (!live || real) return;
    const t = setInterval(() => setMessages((m) => [makeLiveMessage(nextNum.current++, Date.now()), ...m]), 14000);
    return () => clearInterval(t);
  }, [live, real]);

  const mergeMessages = useCallback((incoming) => {
    if (!incoming.length) return;
    setMessages((list) => {
      const byId = new Map(list.map((m) => [m.id, m]));
      incoming.forEach((u) => { const m = toMessage(u); const old = byId.get(m.id); if (!old || !old.updatedAt || !m.updatedAt || m.updatedAt >= old.updatedAt) byId.set(m.id, m); });
      return [...byId.values()].sort((a, b) => b.createdAt - a.createdAt);
    });
  }, []);

  useEffect(() => {
    if (!real || !live) return;
    let stopped = false, busy = false;
    const tick = async () => {
      if (busy || stopped || document.hidden) return;
      busy = true;
      try {
        // ten seconds of overlap so a change made while the last request was in flight is never missed
        const r = await api.get("/inbox/messages", { updated_after: isoMinus(since.current, 10000) });
        if (stopped) return;
        since.current = r.serverTime;
        mergeMessages(r.messages);
        setConn("ok");
      } catch { if (!stopped) setConn("error"); }
      finally { busy = false; }
    };
    const t = setInterval(tick, POLL_MS);
    const vis = () => { if (!document.hidden) tick(); };
    document.addEventListener("visibilitychange", vis);
    return () => { stopped = true; clearInterval(t); document.removeEventListener("visibilitychange", vis); };
  }, [real, live, mergeMessages]);

  /* team, sources, alert state and settings can change from another person's screen: look again once a minute */
  useEffect(() => {
    if (!real) return;
    const t = setInterval(async () => {
      if (document.hidden) return;
      try {
        const ws = await api.get("/workspace");
        setSettings(toSettings(ws.settings));
        setTeamNames(ws.settings.team || []);
        const a = toAlerts(ws.alerts);
        setAlertState(a.states); setSignalState(a.signals); setInvestigations(a.investigations); setOutcomes(a.outcomes);
      } catch { /* the message poll shows the connection problem */ }
    }, 60000);
    return () => clearInterval(t);
  }, [real]);

  useEffect(() => { const t = setInterval(() => setNow(Date.now()), 30000); return () => clearInterval(t); }, []);

  const addAudit = useCallback((type, action, detail = "") => {
    if (real) {
      // The server writes its own audit lines for everything it does. The browser only reports what it did alone: file exports.
      if (type === "export") api.post("/audit/export", { action, detail }).catch(() => {});
      return;
    }
    const entry = { id: `AUD-${2000 + idRef.current++}`, at: new Date(), actor: USER.name, type, action, detail };
    setAudit((a) => [entry, ...a]);
  }, [real]);
  const toast = useCallback((text, undo) => {
    const id = idRef.current++;
    setToasts((t) => [...t, { id, text, undo }]);
    setTimeout(() => setToasts((t) => t.filter((x) => x.id !== id)), undo ? 7000 : 4000);
  }, []);
  const dismissToast = useCallback((id) => setToasts((t) => t.filter((x) => x.id !== id)), []);

  /* ---------- real mode: one conversation changed on the server ---------- */
  const put = useCallback((ui) => { const m = toMessage(ui); setMessages((l) => l.map((x) => (x.id === m.id ? m : x))); return m; }, []);
  const undoOne = useCallback(async (before) => {
    try { put(await api.post(`/inbox/messages/${before.id}/restore`, snapshot(before))); toast("Undone."); }
    catch (e) { toast(errText(e)); }
  }, [put, toast]);
  /* run one API call for one conversation; show what came back; offer Undo where the server can undo it */
  const act = useCallback(async (id, call, { ok, undoable = true } = {}) => {
    const before = msgRef.current.find((m) => m.id === id);
    try {
      const r = await call();
      const m = put(r && r.message ? r.message : r);
      if (ok) toast(ok, undoable && before ? () => undoOne(before) : undefined);
      return m;
    } catch (e) { toast(errText(e)); return null; }
  }, [put, toast, undoOne]);
  const reload = useCallback(async (id) => { try { put(await api.get(`/inbox/messages/${id}`)); } catch { /* ignore */ } }, [put]);
  const memberId = (name) => (name ? settingsRef.current.team.find((u) => u.name === name && u.status === "Active")?.id || null : null);

  /* ---------- demo mode: change the list in the browser. Every action can be undone while the toast is visible. ---------- */
  const patch = useCallback((ids, fn, { audit: a, toast: msg, undoable = true } = {}) => {
    const set = new Set(ids);
    const before = msgRef.current.filter((m) => set.has(m.id));
    setMessages((list) => list.map((m) => (set.has(m.id) ? { ...m, ...fn(m) } : m)));
    if (a) addAudit(...a);
    if (msg) setTimeout(() => toast(msg, undoable ? () => { setMessages((list) => list.map((m) => before.find((b) => b.id === m.id) || m)); addAudit("message", "Undid last action", `${ids.length} conversation${ids.length === 1 ? "" : "s"}`); } : undefined), 0);
  }, [addAudit, toast]);

  const log = (m, text, extra = {}) => ({ ...extra, activity: [...m.activity, { at: new Date(), text }] });
  const update = useCallback((id, fn, opts) => patch([id], typeof fn === "function" ? fn : () => fn, opts), [patch]);

  /* ---------- conversation actions (same names in both modes) ---------- */
  const openMessage = useCallback((id) => {
    const m = msgRef.current.find((x) => x.id === id);
    if (!m || m.status !== "New") return;
    if (real) { if (can.work) act(id, () => api.post(`/inbox/messages/${id}/open`)); return; }
    patch([id], (x) => log(x, `Opened by ${USER.name}`, { status: "Open", owner: x.owner || USER.name }));
  }, [real, can.work, act, patch]);

  const sendReply = useCallback(async (id, text, { resolve = false, silent = false } = {}) => {
    if (real) {
      try {
        const r = await api.post(`/inbox/messages/${id}/reply`, { text, resolve });
        put(r.message);
        if (!silent) toast(r.delivery?.status === "sent" ? (resolve ? "Reply sent to the customer and conversation resolved." : "Reply sent to the customer.") : resolve ? "Reply saved and conversation resolved. It did not come from a connected channel, so nothing was sent." : "Reply saved. It did not come from a connected channel, so nothing was sent.");
        return true;
      } catch (e) { toast(errText(e)); reload(id); return false; }
    }
    patch([id], (m) => log(m, resolve ? "Reply sent and resolved" : "Reply sent", { replies: [...m.replies, { at: new Date(), text, by: USER.name }], status: resolve ? "Resolved" : "Pending", owner: m.owner || USER.name, handledBy: USER.name, handledAt: new Date(), firstReplyMins: m.firstReplyMins ?? Math.round((Date.now() - m.createdAt.getTime()) / 60000), resolveMins: resolve ? Math.round((Date.now() - m.createdAt.getTime()) / 60000) : m.resolveMins }),
      { audit: ["message", resolve ? "Reply sent and resolved" : "Reply sent", id], toast: silent ? undefined : resolve ? "Reply sent and conversation resolved." : "Reply sent." });
    return true;
  }, [real, patch, put, toast, reload]);

  const bulkReply = useCallback(async (ids, clusterId, { resolve = false } = {}) => {
    if (real) {
      try {
        const r = await api.post("/inbox/messages/bulk-reply", { ids, issue_id: clusterId, resolve });
        mergeMessages(r.messages || []);
        const bad = (r.results || []).filter((x) => !x.ok);
        const sent = (r.results || []).length - bad.length;
        toast(bad.length ? `Sent to ${sent} of ${ids.length}. ${bad[0].error || "The rest could not be sent."}` : `Reply sent to ${sent} conversation${sent === 1 ? "" : "s"}.`);
      } catch (e) { toast(errText(e)); }
      return;
    }
    const cl = CLUSTER[clusterId];
    patch(ids, (m) => { const text = cl.reply.replace("{first}", m.customer.name.split(" ")[0]); return log(m, "Reply sent (group reply)", { replies: [...m.replies, { at: new Date(), text, by: USER.name }], status: resolve ? "Resolved" : "Pending", owner: m.owner || USER.name, handledBy: USER.name, handledAt: new Date(), firstReplyMins: m.firstReplyMins ?? Math.round((Date.now() - m.createdAt.getTime()) / 60000) }); },
      { audit: ["message", "Group reply sent", `${ids.length} conversations, ${cl.name}`], toast: `Reply sent to ${ids.length} conversation${ids.length === 1 ? "" : "s"}.` });
  }, [real, patch, mergeMessages, toast]);

  const assign = useCallback((id, owner) => {
    if (real) return act(id, () => api.post(`/inbox/messages/${id}/assign`, { owner_id: memberId(owner) }), { ok: owner ? `Assigned to ${owner}.` : "Unassigned." });
    return patch([id], (m) => log(m, owner ? `Assigned to ${owner}` : "Unassigned", { owner: owner || null, status: m.status === "New" && owner ? "Open" : m.status }), { audit: ["message", owner ? `Assigned to ${owner}` : "Unassigned", id] });
  }, [real, act, patch]);
  const escalate = useCallback((id, team) => {
    if (real) return act(id, () => api.post(`/inbox/messages/${id}/escalate`, { team }), { ok: `Escalated to ${team}.` });
    return patch([id], (m) => log(m, `Escalated to ${team}`, { team, escalated: true, owner: `${team} team`, status: "Open" }), { audit: ["message", "Escalated", `${id} to ${team}`], toast: `Escalated to ${team}.` });
  }, [real, act, patch]);
  const setTeam = useCallback((id, team) => {
    if (real) return act(id, () => api.post(`/inbox/messages/${id}/team`, { team }), { ok: `Team set to ${team}.` });
    return patch([id], (m) => log(m, `Team set to ${team}`, { team }), { audit: ["message", "Changed team", `${id} to ${team}`] });
  }, [real, act, patch]);
  const confirmLabel = useCallback((id) => {
    if (real) return act(id, () => api.post(`/inbox/messages/${id}/confirm-label`, {}));
    return patch([id], (m) => log(m, "Label confirmed", { labelConfirmed: true }), { audit: ["message", "Confirmed label", id] });
  }, [real, act, patch]);
  const correct = useCallback((id, p) => {
    if (real) return act(id, () => api.post(`/inbox/messages/${id}/correct`, p), { ok: "Correction saved. It is added to the Model QA review set." });
    return patch([id], (m) => {
      const out = { ...p };
      if (p.category && p.category !== m.category) {
        const t = TAXONOMY.find((x) => x.name === p.category);
        Object.assign(out, { corrected: true, originalCategory: m.originalCategory ?? m.category, urgency: p.urgency || settings.taxonomy.find((x) => x.name === p.category)?.urgency || t.urgency, team: p.team || t.team, labelConfirmed: false });
      }
      if (p.urgency && p.urgency !== m.urgency) out.urgencyOriginal = m.urgencyOriginal ?? m.urgency;
      const what = Object.keys(p).map((k) => `${k} to ${p[k]}`).join(", ");
      return log(m, `Corrected: ${what}`, out);
    }, { audit: ["message", "Corrected classification", id], toast: "Correction saved. It is added to the Model QA review set." });
  }, [real, act, patch, settings.taxonomy]);
  const setFraud = useCallback((id, state) => {
    if (real) return act(id, () => api.post(`/inbox/messages/${id}/fraud`, { state }), { ok: state === "safe" ? "Marked safe." : "Fraud confirmed. Escalate to Trust & Safety." });
    return patch([id], (m) => log(m, state === "safe" ? "Fraud flag marked safe" : "Fraud confirmed", { fraud: state }), { audit: ["message", state === "safe" ? "Marked as safe" : "Confirmed fraud", id], toast: state === "safe" ? "Marked safe." : "Fraud confirmed. Escalate to Trust & Safety." });
  }, [real, act, patch]);
  const setFraudRisk = useCallback((id, v) => {
    if (real) return act(id, () => api.post(`/inbox/messages/${id}/fraud-risk`, { risk: v }), { ok: `Fraud risk set to ${v}.` });
    return patch([id], (x) => log(x, `Fraud risk set to ${v}`, { fraud: v === "Low" ? null : v.toLowerCase(), fraudReasons: x.fraudReasons.length ? x.fraudReasons : ["Set by an agent"] }), { audit: ["message", "Changed fraud risk", `${id} to ${v}`] });
  }, [real, act, patch]);
  const resolve = useCallback((id) => {
    if (real) return act(id, () => api.post(`/inbox/messages/${id}/resolve`, {}), { ok: "Marked resolved." });
    return patch([id], (m) => log(m, "Resolved", { status: "Resolved", handledBy: USER.name, handledAt: new Date(), resolveMins: Math.round((Date.now() - m.createdAt.getTime()) / 60000) }), { audit: ["message", "Resolved", id], toast: "Marked resolved." });
  }, [real, act, patch]);

  /* ---------- signals, investigations, outcomes ---------- */
  const setSignal = useCallback(async (id, p, auditText) => {
    if (!real) {
      setSignalState((s) => ({ ...s, [id]: { owner: null, status: "Open", notes: [], ...s[id], ...p } }));
      if (auditText) addAudit("alert", auditText[0], auditText[1]);
      return;
    }
    const body = {};
    if ("owner" in p) body.owner_id = memberId(p.owner);
    if (p.status) body.status = p.status;
    const old = signalState[id];
    setSignalState((s) => ({ ...s, [id]: { owner: null, status: "Open", notes: [], ...s[id], ...p } }));
    try {
      const r = await api.put(`/signals/${id}`, body);
      setSignalState((s) => ({ ...s, [id]: { ...r, notes: (r.notes || []).map((n) => ({ ...n, at: new Date(n.at) })) } }));
    } catch (e) { setSignalState((s) => ({ ...s, [id]: old })); toast(errText(e)); }
  }, [real, addAudit, signalState, toast]);

  const addNote = useCallback(async (id, text) => {
    if (!real) { setSignalState((s) => ({ ...s, [id]: { owner: null, status: "Open", ...s[id], notes: [...(s[id]?.notes || []), { at: new Date(), text, by: USER.name }] } })); return; }
    try {
      const n = await api.post(`/signals/${id}/notes`, { text });
      setSignalState((s) => ({ ...s, [id]: { owner: null, status: "Open", ...s[id], notes: [...(s[id]?.notes || []), { ...n, at: new Date(n.at) }] } }));
    } catch (e) { toast(errText(e)); }
  }, [real, toast]);

  const createInvestigation = useCallback(async (cluster, owner) => {
    if (real) {
      try {
        const inv = await api.post("/investigations", { cluster_id: cluster.id, owner_id: memberId(owner || USER.name), title: cluster.name });
        setInvestigations((l) => [{ ...inv, createdAt: new Date(inv.createdAt) }, ...l]);
        setSignal(cluster.id, { status: "Investigating", owner: signalState[cluster.id]?.owner || owner || USER.name });
        toast(`Investigation ${inv.id} created.`);
      } catch (e) { toast(errText(e)); }
      return;
    }
    const inv = { id: `INV-${100 + idRef.current++}`, clusterId: cluster.id, title: cluster.name, owner: owner || USER.name, createdAt: new Date(), status: "Open" };
    setInvestigations((l) => [inv, ...l]);
    setSignalState((s) => ({ ...s, [cluster.id]: { notes: [], ...s[cluster.id], status: "Investigating", owner: s[cluster.id]?.owner || owner || USER.name } }));
    addAudit("alert", "Created investigation", cluster.name);
    toast(`Investigation ${inv.id} created.`);
  }, [real, addAudit, toast, setSignal, signalState]);

  const logOutcome = useCallback(async (stat, action) => {
    if (real) {
      try {
        const o = await api.post("/outcomes", { alert: stat.name, cluster_id: stat.id, action, before: fmtRate(stat.rate) });
        setOutcomes((l) => [toOutcome(o), ...l]);
        setSignal(stat.id, { status: "Resolved" });
        toast("Logged. Come back in 7 days and record whether the rate changed.");
      } catch (e) { toast(errText(e)); }
      return;
    }
    setOutcomes((o) => [{ id: `o${idRef.current++}`, date: new Date().toLocaleDateString("en-GB", { day: "2-digit", month: "short" }), alert: stat.name, action, before: fmtRate(stat.rate), after: "Measuring (7 days)", result: "Measuring" }, ...o]);
    setSignalState((s) => ({ ...s, [stat.id]: { owner: null, notes: [], ...s[stat.id], status: "Resolved" } }));
    addAudit("alert", "Resolved signal with action", `${stat.name}: ${action}`);
    toast("Logged. We will compare the rate 7 days from now.");
  }, [real, addAudit, toast, setSignal]);

  /** Record what happened after an action (Manager and above). */
  const finishOutcome = useCallback(async (id, after, result) => {
    if (!real) { setOutcomes((l) => l.map((o) => (o.id === id ? { ...o, after, result } : o))); return true; }
    try { const o = await api.patch(`/outcomes/${id}`, { after, result }); setOutcomes((l) => l.map((x) => (x.id === id ? toOutcome(o) : x))); toast("Result recorded."); return true; }
    catch (e) { toast(errText(e)); return false; }
  }, [real, toast]);

  /* ---------- alert rules and who handled what ---------- */
  const setRule = useCallback((id, p) => {
    setRules((r) => {
      const next = { ...r, [id]: { ...r[id], ...p } };
      if (real) {
        clearTimeout(rulesTimer.current);
        // wait for the person to stop typing, then save all six rules in one call
        rulesTimer.current = setTimeout(() => { api.put("/alerts/rules", { value: next }).catch((e) => toast(errText(e))); }, 700);
      }
      return next;
    });
  }, [real, toast]);
  const setAlert = useCallback((key, s) => {
    setAlertState((a) => ({ ...a, [key]: s }));
    if (real) api.put(`/alerts/states/${encodeURIComponent(key)}`, { status: s.status, count: s.count || 0, until_ms: s.until || null }).catch((e) => toast(errText(e)));
  }, [real, toast]);

  /* ---------- settings ---------- */
  const saveSettings = useCallback(async (section, value, summary, message = "Settings saved.") => {
    if (!real) { setSettings((s) => ({ ...s, [section]: value })); addAudit("settings", `Updated ${section}`, summary); if (message) toast(message); return true; }
    try {
      const r = await api.put(`/settings/${section}`, { value, summary });
      setSettings((s) => ({ ...s, [section]: r.value }));
      if (message) toast(message);
      return true;
    } catch (e) { toast(errText(e)); return false; }
  }, [real, addAudit, toast]);

  /* a message that came in through a connected channel; in demo mode the wizard's test message uses this */
  const ingestMessage = useCallback((u) => {
    const m = makeChannelMessage(u, `MSG-${nextNum.current++}`, Date.now());
    setMessages((l) => [m, ...l]);
    addAudit("message", `Received via ${m.channel}`, m.id);
    return m;
  }, [addAudit]);

  /* derived */
  const stats = useMemo(() => clusterStats(messages, now), [messages, now]);
  const signals = useMemo(() => stats.filter((s) => s.isSignal).sort((a, b) => (a.severity === b.severity ? b.growth - a.growth : a.severity === "critical" ? -1 : 1)), [stats]);
  const ruleAlerts = useMemo(() => classify(evaluate(messages, rules, now, settings), alertState, now), [messages, rules, now, settings, alertState]);
  const openSignals = signals.filter((s) => (signalState[s.id]?.status || "Open") !== "Resolved");
  const alertCount = openSignals.length + ruleAlerts.active.length;
  const scoped = useMemo(() => messages.filter((m) => (!filters.channel || m.channel === filters.channel) && (!filters.lang || m.lang === filters.lang)), [messages, filters]);
  const clearedToday = useMemo(() => { const d = new Date(); d.setHours(0, 0, 0, 0); return messages.filter((m) => m.handledBy === USER.name && m.handledAt && m.handledAt >= d).length; }, [messages]);

  const value = {
    real, can, conn, policyOpen, setPolicyOpen, paletteOpen, setPaletteOpen, messages, scoped, live, setLive, now, range, setRange, filters, setFilters, theme, setTheme,
    rules, setRule, alertState, setAlert, signalState, setSignal, addNote, createInvestigation, logOutcome, finishOutcome, investigations, outcomes, audit, addAudit,
    settings, saveSettings, setSettingsLocal: setSettings, ingestMessage, toasts, toast, dismissToast, update, patch,
    openMessage, sendReply, bulkReply, assign, escalate, setTeam, confirmLabel, correct, setFraud, setFraudRisk, resolve,
    stats, signals, openSignals, ruleAlerts, alertCount, clearedToday, loadedAt: loadedAt.current, needsReplyCount: messages.filter(needsReply).length,
  };
  return <Ctx.Provider value={value}>{children}</Ctx.Provider>;
}
