import { CLUSTERS, CLUSTER, TOTALS, HUB_COURIER, PROVIDERS, PRODUCTS, SELLERS, HUBS, DAY, CATEGORY, VOLUME_FLOOR } from "../data/demo.js";

/* ---------- windows ---------- */
export const inWin = (list, now, days, back = 0) => {
  const end = now - back * days * DAY, start = end - days * DAY;
  return list.filter((m) => { const t = m.createdAt.getTime(); return t <= end && t > start; });
};
export const RANGES = { "24h": { label: "Last 24 hours", days: 1 }, "7d": { label: "Last 7 days", days: 7 } };
export const per1000 = (n, d) => (d ? (n / d) * 1000 : 0);
export const pctChange = (cur, prev) => (prev ? Math.round(((cur - prev) / prev) * 100) : cur ? 999 : 0);
export const fmt = (n) => Number(n).toLocaleString("en-US");
export const fmtRate = (n) => `${n.toFixed(1)} / 1,000`;
export const signed = (n) => (n >= 999 ? "new" : `${n > 0 ? "+" : ""}${n}%`); // 999 means "nothing in the last window, something now"

/* ---------- exposures (denominators) ---------- */
const sum = (a) => a.reduce((x, y) => x + y, 0);
export const EXPO = { hc: {}, hub: {}, courier: {}, provider: {}, sku: {}, seller: {} };
export const FLOOR = { hc: VOLUME_FLOOR, hub: VOLUME_FLOOR, courier: VOLUME_FLOOR, provider: VOLUME_FLOOR, sku: 300, seller: 800 };
/* The denominators come from the ops numbers (demo constants, or what the server sent). Call this after they change. */
export function rebuildExposures(volumeFloor = VOLUME_FLOOR) {
  const couriers = [...new Set(HUB_COURIER.map((x) => x[1]))];
  Object.assign(EXPO, {
    hc: Object.fromEntries(HUB_COURIER.map(([h, c, n]) => [`${h}|${c}`, n])),
    hub: Object.fromEntries(Object.keys(HUBS).map((h) => [h, sum(HUB_COURIER.filter((x) => x[0] === h).map((x) => x[2]))])),
    courier: Object.fromEntries(couriers.map((c) => [c, sum(HUB_COURIER.filter((x) => x[1] === c).map((x) => x[2]))])),
    provider: Object.fromEntries(PROVIDERS),
    sku: Object.fromEntries(PRODUCTS.map((p) => [p.sku, p.units])),
    seller: Object.fromEntries(SELLERS.map((s) => [s.name, s.orders])),
  });
  Object.assign(FLOOR, { hc: volumeFloor, hub: volumeFloor, courier: volumeFloor, provider: volumeFloor, sku: Math.min(300, volumeFloor), seller: Math.min(800, volumeFloor) });
}
rebuildExposures();
export const DIM_LABEL = { hc: "Hub and courier", hub: "Hub", courier: "Courier", provider: "Payment provider", sku: "Product", seller: "Seller" };
export const UNIT_DIMS = { orders: ["hub", "courier", "hc"], events: ["provider"], units: ["sku", "seller"], sessions: [] };
export const UNIT_NOUN = { orders: "delivered orders", events: "payment events", units: "delivered units", sessions: "sessions" };
export const segKey = (m, dim) => ({ hc: `${m.order.hub}|${m.order.courier}`, hub: m.order.hub, courier: m.order.courier, provider: m.order.provider, sku: m.product.sku, seller: m.product.seller, dispatch: m.order.dispatch, channel: m.channel, lang: m.lang }[dim]);
export const segLabel = (dim, key) => ({ hc: () => `Hub ${key.split("|")[0]} · Courier ${key.split("|")[1]}`, hub: () => `Hub ${key}`, courier: () => `Courier ${key}`, provider: () => key, sku: () => PRODUCTS.find((p) => p.sku === key)?.name || key, seller: () => key }[dim]());

/* ---------- segment status ---------- */
export const MIN_COMPLAINTS = 8; // fewer complaints than this in the window is too few to call a segment Warning or Critical
export function segStatus(growth, eligible, count = MIN_COMPLAINTS) {
  if (!eligible) return { key: "low", label: "Low volume" };
  if (count < MIN_COMPLAINTS && growth >= 25) return { key: "watching", label: "Too few to judge" };
  if (growth >= 60) return { key: "critical", label: "Critical" };
  if (growth >= 25) return { key: "warning", label: "Warning" };
  if (growth > 0) return { key: "watching", label: "Watching" };
  return { key: "healthy", label: "Healthy" };
}

/* Rate table for any grouping. complaint() decides which messages count. */
export function segmentRows(messages, now, dim, complaint, keys) {
  const cur = inWin(messages, now, 7, 0).filter(complaint), prev = inWin(messages, now, 7, 1).filter(complaint);
  const all = keys || Object.keys(EXPO[dim]);
  return all.map((key) => {
    const c = cur.filter((m) => segKey(m, dim) === key), p = prev.filter((m) => segKey(m, dim) === key);
    const exposure = EXPO[dim][key];
    const rate = per1000(c.length, exposure), baseline = per1000(p.length, exposure);
    const growth = pctChange(c.length, p.length);
    const eligible = exposure >= FLOOR[dim];
    return { key, label: segLabel(dim, key), count: c.length, prevCount: p.length, exposure, rate, baseline, growth, eligible, status: segStatus(growth, eligible, c.length), msgs: c };
  });
}
export const complaintOf = (ids) => (m) => ids.includes(m.cluster);
export const PRODUCT_COMPLAINTS = ["product-defect", "wrong-item", "size-fit-return"];
export const SELLER_COMPLAINTS = ["product-defect", "wrong-item", "size-fit-return", "seller-slow"];

/* ---------- clusters and signals ---------- */
export function topBy(list, dim) {
  const o = {}; list.forEach((m) => { const k = segKey(m, dim); if (k === null || k === undefined) return; o[k] = (o[k] || 0) + 1; });
  const e = Object.entries(o).sort((a, b) => b[1] - a[1]);
  return e.length ? { key: e[0][0], count: e[0][1] } : null;
}
export function clusterStats(messages, now) {
  const cur = inWin(messages, now, 7, 0), prev = inWin(messages, now, 7, 1);
  return CLUSTERS.map((cl) => {
    const c = cur.filter((m) => m.cluster === cl.id), p = prev.filter((m) => m.cluster === cl.id);
    let count = c.length, pcount = p.length, exposure = TOTALS[cl.unit], seg = null;
    if (cl.headline) {
      const top = topBy(c, cl.headline);
      if (top) { seg = { dim: cl.headline, key: top.key }; count = top.count; pcount = p.filter((m) => segKey(m, cl.headline) === top.key).length; exposure = EXPO[cl.headline][top.key]; }
    }
    const rate = per1000(count, exposure), baseline = per1000(pcount, exposure), growth = pctChange(count, pcount);
    const urgency = CATEGORY[cl.cat].urgency;
    const isSignal = cl.id !== "other" && growth >= 40 && count >= 20;
    const severity = !isSignal ? null : (urgency === "Critical" || urgency === "High") && growth >= 50 ? "critical" : "warning";
    return { cl, id: cl.id, name: cl.name, cat: cl.cat, unit: cl.unit, count, prevCount: pcount, totalCount: c.length, exposure, rate, baseline, growth, seg, msgs: c, prevMsgs: p, isSignal, severity, confidence: Math.round((0.62 + 0.28 * (1 - Math.exp(-count / 60))) * 100) / 100 };
  });
}

/* Association analysis for the Root Cause explorer: which segments are over-represented? */
export function associations(stat, now) {
  const dims = stat.cl.headline ? ["sku", "seller"] : UNIT_DIMS[stat.unit];
  const out = [];
  dims.forEach((dim) => {
    const keys = Object.keys(EXPO[dim]);
    const totalC = stat.msgs.length, totalE = Object.values(EXPO[dim]).reduce((a, b) => a + b, 0);
    keys.forEach((key) => {
      const c = stat.msgs.filter((m) => segKey(m, dim) === key).length, e = EXPO[dim][key];
      if (c < 8 || e < FLOOR[dim]) return;
      const rate = per1000(c, e), rest = per1000(totalC - c, totalE - e);
      const lift = rest ? rate / rest : 9;
      if (lift >= 1.35) out.push({ dim, key, label: segLabel(dim, key), count: c, exposure: e, rate, rest, lift });
    });
  });
  return out.sort((a, b) => b.lift - a.lift);
}
export function topDispatch(msgs) {
  if (!msgs.length) return null;
  const o = {}; msgs.forEach((m) => { if (!m.order.dispatch) return; o[m.order.dispatch] = (o[m.order.dispatch] || 0) + 1; });
  const top = Object.entries(o).sort((a, b) => b[1] - a[1])[0];
  if (!top) return null;
  const [k, n] = top;
  return { key: k, share: Math.round((n / msgs.length) * 100), count: n };
}
export function rootCauseChain(stat, now) {
  const assoc = associations(stat, now);
  const byDim = {}; assoc.forEach((a) => { if (!byDim[a.dim]) byDim[a.dim] = a; });
  const pairDims = stat.cl.headline ? ["sku", "seller"] : stat.unit === "orders" ? ["hub", "courier"] : ["provider"];
  const pair = pairDims.map((d) => byDim[d]).filter(Boolean);
  const nodes = [];
  nodes.push({ kind: "observed", title: `${fmt(stat.totalCount)} conversations`, body: `mention this issue ("${stat.name}") in the last 7 days.` });
  nodes.push({ kind: "observed", title: `${fmt(stat.exposure)} linked ${UNIT_NOUN[stat.unit]}`, body: `${fmtRate(stat.rate)} vs ${stat.baseline.toFixed(1)} baseline (${signed(stat.growth)}).` });
  if (pair.length) nodes.push({ kind: "associated", row: pair.map((a) => ({ title: a.label, body: `${a.rate.toFixed(1)} / 1,000 vs ${a.rest.toFixed(1)} for the rest` })) });
  const focus = pair[0] ? stat.msgs.filter((m) => segKey(m, pair[0].dim) === pair[0].key) : stat.msgs;
  const dsp = stat.unit === "orders" ? topDispatch(focus) : null;
  if (dsp && dsp.share >= 45) nodes.push({ kind: "associated", row: [{ title: `${dsp.key} dispatch window`, body: `${dsp.share}% of these complaints are for ${dsp.key.toLowerCase()}-dispatched orders` }] });
  const ctx = { hub: byDim.hub ? byDim.hub.key : "A", courier: byDim.courier ? byDim.courier.key : "X", window: (dsp ? dsp.key : "evening").toLowerCase(), provider: byDim.provider ? byDim.provider.key : "payment", product: byDim.sku ? byDim.sku.label : (stat.seg ? segLabel("sku", stat.seg.key) : "this product"), seller: byDim.seller ? byDim.seller.key : "the seller", channel: (topBy(stat.msgs, "channel") || {}).key || "the storefront" };
  const hypothesis = stat.cl.hyp.replace(/\{(\w+)\}/g, (_, k) => ctx[k] ?? k);
  nodes.push({ kind: "candidate", title: "Investigation candidate", body: hypothesis });
  return { nodes, ctx, assoc };
}
export function segmentLabelFor(stat) {
  const ch = rootCauseChain(stat, 0);
  const parts = [];
  const hub = ch.assoc.find((a) => a.dim === "hub"), cour = ch.assoc.find((a) => a.dim === "courier"), prov = ch.assoc.find((a) => a.dim === "provider"), sku = ch.assoc.find((a) => a.dim === "sku"), sel = ch.assoc.find((a) => a.dim === "seller");
  if (hub) parts.push(hub.label); if (hub && stat.unit === "orders") parts.push(ch.ctx.window); if (cour) parts.push(cour.label);
  if (prov) parts.push(prov.key);
  if (sel) parts.push(`Seller ${sel.key}`); if (sku) parts.push(`SKU ${sku.key}`);
  return parts.join(" · ") || "No single segment stands out";
}
export function dailyRates(stat, messages, now, days = 14) {
  const list = messages.filter((m) => m.cluster === stat.id && (!stat.seg || segKey(m, stat.seg.dim) === stat.seg.key));
  const perDay = stat.exposure / 7;
  return Array.from({ length: days }, (_, i) => {
    const end = now - (days - 1 - i) * DAY, start = end - DAY;
    const n = list.filter((m) => { const t = m.createdAt.getTime(); return t <= end && t > start; }).length;
    const d = new Date(end);
    return { label: d.toLocaleDateString("en-GB", { day: "2-digit", month: "short" }), value: Math.round(per1000(n, perDay) * 10) / 10, n };
  });
}

/* ---------- SLA and priority ---------- */
export function slaMinutes(urgency, sla) { return sla.firstResponse[urgency] ?? 240; }
export function slaState(m, now, sla) {
  const target = slaMinutes(m.urgency, sla);
  if (m.replies.length || m.status === "Resolved") return { state: "met", target, minsLeft: null, label: "Responded" };
  const due = m.createdAt.getTime() + target * 60000, left = Math.round((due - now) / 60000);
  const state = left < 0 ? "overdue" : left < target * 0.25 ? "risk" : "ok";
  const abs = Math.abs(left);
  const txt = abs >= 1440 ? `${Math.floor(abs / 1440)} d` : abs >= 60 ? `${Math.floor(abs / 60)} h ${abs % 60} min` : `${abs} min`;
  return { state, target, minsLeft: left, label: left < 0 ? `Overdue by ${txt}` : `Due in ${txt}` };
}
const UW = { Critical: 100, High: 70, Medium: 40, Low: 10 };
export function priority(m, now, sla) {
  const s = slaState(m, now, sla), reasons = [];
  let score = UW[m.urgency];
  reasons.push(`${m.urgency} urgency`);
  if (m.fraud === "flagged") { score += 25; reasons.push("fraud flag waiting for review"); }
  if (s.state === "overdue") { score += 40; reasons.push(`SLA ${s.label.toLowerCase()}`); }
  else if (s.state === "risk") { score += 20; reasons.push(`SLA at risk (${s.label.toLowerCase()})`); }
  if (m.customer.tier === "Gold customer") { score += 8; reasons.push("gold customer"); }
  if (m.confidence < 0.7) { score += 5; reasons.push("low model confidence, check the label"); }
  return { score, reasons, sla: s };
}
export const needsReply = (m) => m.status === "New" || m.status === "Open";
export const isMine = (m, user) => m.owner === user;
export function queueFor(messages, user, now, sla) {
  return messages.filter((m) => needsReply(m) && (!m.owner || m.owner === user))
    .map((m) => ({ m, p: priority(m, now, sla) }))
    .sort((a, b) => b.p.score - a.p.score || b.m.createdAt - a.m.createdAt);
}

/* ---------- helpers for pages ---------- */
export const CATEGORY_ROWS = [
  ["Delivery", ["Delivery"], "orders", "orders"], ["Payment", ["Payment", "Refund"], "events", "events"],
  ["Return", ["Return"], "orders", "orders"], ["Product", ["Product"], "units", "units"], ["Account", ["Account"], "sessions", "sessions"],
];
export function distribution(messages, now) {
  const cur = inWin(messages, now, 7, 0);
  return CATEGORY_ROWS.map(([name, cats, unit, noun]) => ({ name, unit: noun, rate: per1000(cur.filter((m) => cats.includes(m.category)).length, TOTALS[unit]) }));
}
export function toCSV(rows, cols) {
  const esc = (v) => `"${String(v ?? "").replace(/"/g, '""')}"`;
  return [cols.map((c) => c[0]).join(","), ...rows.map((r) => cols.map((c) => esc(c[1](r))).join(","))].join("\n");
}
export function download(name, text) {
  const a = document.createElement("a");
  a.href = URL.createObjectURL(new Blob([text], { type: "text/csv" })); a.download = name; a.click(); URL.revokeObjectURL(a.href);
}
export const MSG_COLS = [["id", (m) => m.id], ["time", (m) => m.createdAt.toISOString()], ["customer", (m) => m.customer.name], ["channel", (m) => m.channel], ["language", (m) => m.lang], ["category", (m) => m.category], ["issue", (m) => CLUSTER[m.cluster].name], ["urgency", (m) => m.urgency], ["confidence", (m) => m.confidence], ["status", (m) => m.status], ["owner", (m) => m.owner || ""], ["hub", (m) => m.order.hub], ["courier", (m) => m.order.courier], ["provider", (m) => m.order.provider], ["sku", (m) => m.product.sku], ["seller", (m) => m.product.seller], ["text", (m) => m.text]];
export function ago(date, now) {
  const m = Math.max(0, Math.floor((now - date.getTime()) / 60000));
  if (m < 1) return "just now"; if (m < 60) return `${m} min ago`;
  const h = Math.floor(m / 60); if (h < 24) return `${h} h ago`; return `${Math.floor(h / 24)} d ago`;
}
export const fmtTime = (d) => d.toLocaleString("en-GB", { day: "2-digit", month: "short", hour: "2-digit", minute: "2-digit" });
