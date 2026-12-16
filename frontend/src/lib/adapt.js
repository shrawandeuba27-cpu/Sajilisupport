// Turns what the Python backend sends into the shapes the screens already use.
// The screens read a few shared lists (issues, categories, hubs, products...) from data/demo.js. In real use
// those lists are filled in place from GET /workspace before anything is drawn, so no screen had to change.
import * as D from "../data/demo.js";
import { rebuildExposures } from "./analytics.js";

const toDate = (s) => (s ? new Date(s) : null);
export const initials = (n) => String(n || "?").split(/\s+/).filter(Boolean).slice(0, 2).map((w) => w[0].toUpperCase()).join("") || "?";
const replace = (target, source) => { Object.keys(target).forEach((k) => delete target[k]); Object.assign(target, source); };
const refill = (list, items) => { list.splice(0, list.length, ...items); };

/** One conversation from the API ("UiMessage") to what the screens expect: real Dates and no missing objects. */
export function toMessage(u) {
  return {
    ...u,
    cluster: D.CLUSTER[u.cluster] ? u.cluster : "other",
    createdAt: new Date(u.createdAt),
    updatedAt: toDate(u.updatedAt),
    handledAt: toDate(u.handledAt),
    confidence: Number(u.confidence) || 0,
    customer: { name: "Customer", tier: "Regular customer", orders: 0, phone: null, ...(u.customer || {}) },
    order: { id: null, provider: null, hub: null, courier: null, dispatch: null, amount: null, status: null, ...(u.order || {}) },
    product: { sku: null, name: null, seller: null, price: null, ...(u.product || {}) },
    fraudReasons: u.fraudReasons || [],
    replies: (u.replies || []).map((r) => ({ ...r, at: new Date(r.at) })),
    notes: (u.notes || []).map((r) => ({ ...r, at: new Date(r.at) })),
    activity: (u.activity || []).map((r) => ({ ...r, at: new Date(r.at) })),
  };
}

const ICON_FOR = { whatsapp: "chat", facebook_page: "chat", instagram: "camera", tiktok: "video", api: "globe" };
export function toSource(s) {
  return { ...s, kind: ICON_FOR[s.channel] || "link", removable: true, label: s.kind };
}

/** Settings from the API, with sources shaped for the Sources list. */
export function toSettings(s) {
  return { ...s, sources: (s.sources || []).map(toSource), enterprise: s.enterprise || { connections: [] } };
}

const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
/** The API sends the day an action was taken as 2026-11-16; the Action log shows "16 Nov", like the demo rows. */
export function toOutcome(o) {
  const m = /^(\d{4})-(\d{2})-(\d{2})$/.exec(o.date || "");
  return { ...o, date: m ? `${m[3]} ${MONTHS[Number(m[2]) - 1] || m[2]}` : o.date || "" };
}

export function toAlerts(a) {
  const signals = {};
  Object.entries(a.signals || {}).forEach(([id, v]) => { signals[id] = { ...v, notes: (v.notes || []).map((n) => ({ ...n, at: new Date(n.at) })) }; });
  return {
    rules: a.rules,
    states: Object.fromEntries(Object.entries(a.states || {}).map(([k, v]) => [k, { ...v, until: v.until ?? 0 }])),
    signals,
    investigations: (a.investigations || []).map((i) => ({ ...i, createdAt: new Date(i.createdAt) })),
    outcomes: (a.outcomes || []).map(toOutcome),
  };
}

export function toAudit(e) { return { ...e, at: new Date(e.at) }; }

const toCluster = (c) => ({ cur: 0, prev: 0, w: {}, texts: [], keys: [], ...c });
const NO_METRICS = { avgDeliveryDays: 0, deliveryTarget: 0, onTimeRate: 0, paymentFailureRate: 0, avgRefundDays: 0, refundTarget: 0, chargebackRate: 0, returnRefundDays: {} };
const NO_TOTALS = { orders: 0, events: 0, units: 0, sessions: 0 };

/** Fill the shared lists from GET /workspace. Call once, before the screens draw. */
export function hydrateWorkspace(ws) {
  replace(D.WORKSPACE, { name: ws.company.name, sub: "Live workspace" });
  replace(D.USER, { id: ws.me.id, name: ws.me.name, first: String(ws.me.name).split(" ")[0], role: ws.me.role, roleKey: ws.me.roleKey, email: ws.me.email, initials: initials(ws.me.name) });

  refill(D.TAXONOMY, (ws.settings.taxonomy || []).map((t) => ({ ...t })));
  replace(D.CATEGORY, Object.fromEntries(D.TAXONOMY.map((t) => [t.name, t])));
  refill(D.CLUSTERS, (ws.clusters || []).map(toCluster));
  replace(D.CLUSTER, Object.fromEntries(D.CLUSTERS.map((c) => [c.id, c])));

  const ops = ws.ops || {};
  replace(D.HUBS, Object.fromEntries(Object.entries(ops.hubs || {}).map(([k, v]) => [k, { city: (v && v.city) || k, pos: v && Array.isArray(v.pos) && v.pos.length === 2 ? v.pos : [50, 50] }])));
  refill(D.HUB_COURIER, ops.hubCourier || []);
  refill(D.PROVIDERS, ops.providers || []);
  refill(D.PRODUCTS, ops.products || []);
  refill(D.SELLERS, ops.sellers || []);
  replace(D.TOTALS, { ...NO_TOTALS, ...(ops.totals || {}) });
  replace(D.OPS_DEMO, { ...NO_METRICS, ...(ops.metrics || {}) });
  setTeamNames(ws.settings.team || []);
  rebuildExposures(Number(ops.volumeFloor) > 0 ? Number(ops.volumeFloor) : D.VOLUME_FLOOR);
}

/** The people who can own an alert or a conversation. */
export function setTeamNames(team) {
  refill(D.OWNERS, team.filter((u) => u.status === "Active").map((u) => u.name));
}

export const hasOps = () => D.TOTALS.orders > 0 || D.TOTALS.events > 0 || D.TOTALS.units > 0 || D.TOTALS.sessions > 0;
