import { useMemo, useState } from "react";
import { Link } from "react-router-dom";
import Icon from "../components/Icon.jsx";
import { Btn, Kpi, PageHeader, Panel, Pill, SegStatus, Table } from "../components/ui.jsx";
import { Spark } from "../components/charts.jsx";
import { useStore } from "../store.jsx";
import { api } from "../lib/api.js";
import { hasOps } from "../lib/adapt.js";
import { HUBS, OPS_DEMO, PRODUCTS, SELLERS, USER } from "../data/demo.js";
import { MIN_COMPLAINTS, PRODUCT_COMPLAINTS, SELLER_COMPLAINTS, complaintOf, download, fmt, fmtRate, inWin, needsReply, per1000, segmentRows, signed, toCSV, segKey } from "../lib/analytics.js";
import { TOTALS, DAY } from "../data/demo.js";

const REASON_TIP = {
  "Size / fit": "Better size charts and fit notes usually cut these returns the most.",
  "Product defect": "Check the supplier batch and compare the product photos with what ships.",
  "Changed mind": "Clearer photos, sizes and descriptions help people decide before they buy.",
  "Wrong item sent": "Look at packing and dispatch for the hub or seller involved.",
};
const Chg = ({ r }) => (r.eligible && r.count < MIN_COMPLAINTS && r.growth >= 25 ? <span className="muted">only {r.count} complaint{r.count === 1 ? "" : "s"}</span> : r.eligible ? <b className={`chg ${r.status.key === "critical" ? "critical" : r.status.key === "warning" || r.status.key === "watching" ? "warning" : "good"}`}>{signed(r.growth)}</b> : <span className="muted">not eligible to alert</span>);
const num = (n) => fmt(n);
const NO_DATA = "\u2014";
const demoTag = (real) => (real ? "" : " (demo)");

const OPS_EXAMPLE = {
  hubs: { A: { city: "Kathmandu", pos: [48, 40] }, B: { city: "Pokhara", pos: [30, 38] } },
  hubCourier: [["A", "X", 4200], ["A", "Y", 3100], ["B", "X", 2600]],
  providers: [["eSewa", 5200], ["Khalti", 3900], ["Cash on delivery", 8800]],
  products: [{ sku: "SKU-101", name: "Wireless earbuds", seller: "Shop One", units: 1800, price: 2500 }],
  sellers: [{ name: "Shop One", orders: 2400, sla: 35, target: 30 }],
  totals: { orders: 9900, events: 17900, units: 1800, sessions: 40000 },
  metrics: { avgDeliveryDays: 3.1, deliveryTarget: 3, onTimeRate: 91, paymentFailureRate: 2.4, avgRefundDays: 5, refundTarget: 4, chargebackRate: 0.3, returnRefundDays: { "Size / fit": 4, "Product defect": 6 } },
  volumeFloor: 3000,
};

/** Where the order numbers behind every "per 1,000" rate come from. Real mode only; the demo has its own. */
function OpsNumbers() {
  const { real, can, toast } = useStore();
  const empty = !hasOps();
  const [text, setText] = useState("");
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState("");
  if (!real) return null;
  const save = async () => {
    let body;
    try { body = JSON.parse(text); } catch { return setErr("That is not valid JSON. Check for a missing comma or quote."); }
    setBusy(true); setErr("");
    try { await api.put("/ops", body); toast("Order numbers saved. Reloading the page."); setTimeout(() => window.location.reload(), 600); }
    catch (e) { setErr(e.message || "Could not save."); setBusy(false); }
  };
  return (
    <details className="panel" open={empty} style={{ padding: 16, marginTop: 16 }}>
      <summary><b>{empty ? "No order numbers yet" : "Order numbers"}</b> <span className="muted small">{empty ? "This page needs them to work out rates" : "Replace them when your counts change"}</span></summary>
      <p className="muted small">A complaint rate is complaints divided by orders, so the page needs your order counts per hub, courier, payment provider, product and seller. Your order system can send them to <code>PUT /ops</code>, or a Manager can paste them here as JSON. Saving replaces what was there before.</p>
      {!can.manage ? <p className="muted small">Ask a Manager or Admin to add them.</p> : (
        <>
          <label className="sr" htmlFor="ops-json">Order numbers as JSON</label>
          <textarea id="ops-json" className="code" rows={10} value={text} onChange={(e) => { setText(e.target.value); setErr(""); }} spellCheck={false} placeholder="Paste JSON here, or load the example and change the numbers." />
          {err && <p className="error" role="alert">{err}</p>}
          <div className="row"><Btn onClick={() => { setText(JSON.stringify(OPS_EXAMPLE, null, 2)); setErr(""); }}>Load an example</Btn><Btn kind="primary" onClick={save} disabled={busy || !text.trim()}>{busy ? "Saving..." : "Save order numbers"}</Btn></div>
          <p className="muted small">The example numbers are made up. Do not save them in a real workspace.</p>
        </>
      )}
    </details>
  );
}

function trendOf(messages, now, dim, key, pred) {
  const list = messages.filter((m) => pred(m) && segKey(m, dim) === key);
  return Array.from({ length: 14 }, (_, i) => { const end = now - (13 - i) * DAY; return list.filter((m) => { const t = m.createdAt.getTime(); return t <= end && t > end - DAY; }).length; });
}
function Insight({ title, body, to, cta = "Find the cause" }) {
  return <div className="callout lead-in"><Icon name="zap" size={18} /><p><b>{title}</b> {body}</p>{to && <Link className="btn sm primary" to={to}>{cta}</Link>}</div>;
}
function SegPanel({ title, eyebrow, rows, cols, exportName, exportCols }) {
  return (
    <Panel eyebrow={eyebrow || "SEGMENT COMPARISON"} title={title} right={<Btn sm icon="download" onClick={() => download(exportName, toCSV(rows, exportCols))}>Export CSV</Btn>}>
      <Table rows={rows} cols={cols} />
    </Panel>
  );
}

export function Delivery() {
  const { messages, now, stats, real } = useStore();
  const ops = hasOps();
  const pred = complaintOf(["late-window"]);
  const rows = useMemo(() => segmentRows(messages, now, "hc", pred).sort((a, b) => b.rate - a.rate), [messages, now]);
  const late = stats.find((s) => s.id === "late-window");
  const open = messages.filter((m) => m.category === "Delivery" && needsReply(m));
  const worst = rows.find((r) => r.eligible && r.status.key === "critical");
  return (
    <>
      <PageHeader title="Delivery" meta="Hub, courier and dispatch performance · Last 7 days"><Btn icon="download" onClick={() => download("sajilosupport-delivery.csv", toCSV(rows, [["hub_courier", (r) => r.label], ["delivered_orders", (r) => r.exposure], ["late_complaints", (r) => r.count], ["rate_per_1000", (r) => r.rate.toFixed(1)], ["baseline", (r) => r.baseline.toFixed(1)], ["change_pct", (r) => r.growth], ["status", (r) => r.status.label]]))}>Export CSV</Btn></PageHeader>
      <div className="kpi-row">
        <Kpi label="Avg. delivery time" icon="clock" tone="info" value={ops ? `${OPS_DEMO.avgDeliveryDays} days` : NO_DATA} sub={`vs ${OPS_DEMO.deliveryTarget} target · from order events${demoTag(real)}`} />
        <Kpi label="Late complaints" icon="alert" tone="critical" value={late ? fmtRate(late.rate) : NO_DATA} sub={late ? `orders · ${signed(late.growth)} vs baseline` : "no data yet"} />
        <Kpi label="On-time rate" icon="check" tone="success" value={ops ? `${OPS_DEMO.onTimeRate}%` : NO_DATA} sub={`of ${fmt(TOTALS.orders)} delivered orders${demoTag(real)}`} />
        <Kpi label="Open delivery issues" icon="inbox" tone="warning" value={open.length} sub={`${open.filter((m) => !m.owner).length} unassigned`} />
      </div>
      {worst && <Insight title={`${worst.label} is the place to start.`} body={`It has ${worst.rate.toFixed(1)} late complaints per 1,000 orders, ${signed(worst.growth)} on last week, and ${fmt(worst.count)} conversations.`} to="/app/root-causes?cluster=late-window" />}
      <SegPanel title="Rate by hub and courier, last 7 days, per 1,000 delivered orders" rows={rows.map((r) => ({ ...r, key: r.key }))} exportName="d.csv" exportCols={[["segment", (r) => r.label]]}
        cols={[
          { h: "HUB", c: (r) => `Hub ${r.key.split("|")[0]}${!r.eligible ? " (low volume)" : ""}` }, { h: "COURIER", c: (r) => `Courier ${r.key.split("|")[1]}` },
          { h: "DELIVERED ORDERS", c: (r) => num(r.exposure) }, { h: "LATE RATE", c: (r) => <span className="mono-cell">{r.rate.toFixed(1)} / 1,000</span> },
          { h: "TREND", c: (r) => <Spark values={trendOf(messages, now, "hc", r.key, pred)} tone={r.status.key === "critical" ? "critical" : "primary"} label={`14 day trend for ${r.label}`} /> },
          { h: "VS BASELINE", c: (r) => <Chg r={r} /> }, { h: "STATUS", c: (r) => <SegStatus s={r.status} /> },
          { h: "", c: (r) => <Link className="link" to={`/app/live-inbox?hub=${r.key.split("|")[0]}&courier=${r.key.split("|")[1]}&cluster=late-window`}>View evidence</Link> },
        ]} />
      <OpsNumbers />
    </>
  );
}

export function Payments() {
  const { messages, now, stats, real } = useStore();
  const ops = hasOps();
  const pred = complaintOf(["refund-status"]);
  const rows = useMemo(() => segmentRows(messages, now, "provider", pred).sort((a, b) => b.rate - a.rate), [messages, now]);
  const rs = stats.find((s) => s.id === "refund-status");
  const worst = rows.find((r) => r.status.key === "critical");
  return (
    <>
      <PageHeader title="Payments" meta="Provider health and refund flow · Last 7 days"><Btn icon="download" onClick={() => download("sajilosupport-payments.csv", toCSV(rows, [["provider", (r) => r.label], ["payment_events", (r) => r.exposure], ["refund_questions", (r) => r.count], ["rate_per_1000", (r) => r.rate.toFixed(1)], ["change_pct", (r) => r.growth], ["status", (r) => r.status.label]]))}>Export CSV</Btn></PageHeader>
      <div className="kpi-row">
        <Kpi label="Payment failure rate" icon="card" tone="info" value={ops ? `${OPS_DEMO.paymentFailureRate}%` : NO_DATA} sub={`of ${fmt(TOTALS.events)} payment events${demoTag(real)}`} />
        <Kpi label="Refund-status questions" icon="alert" tone="critical" value={rs ? fmtRate(rs.rate) : NO_DATA} sub={rs ? `events · ${signed(rs.growth)} vs baseline` : "no data yet"} />
        <Kpi label="Avg. refund time" icon="clock" tone="warning" value={ops ? `${OPS_DEMO.avgRefundDays} days` : NO_DATA} sub={`vs ${Number(OPS_DEMO.refundTarget).toFixed(1)} target${demoTag(real)}`} />
        <Kpi label="Chargeback rate" icon="shield" tone="success" value={ops ? `${OPS_DEMO.chargebackRate}%` : NO_DATA} sub={real ? "from your order system" : "stable · -2% vs baseline (demo)"} />
      </div>
      {worst && <Insight title={`${worst.label} refund questions ${worst.growth >= 999 ? "are new this week" : `are up ${worst.growth}%`}.`} body="Customers are asking where their refund is. This often follows a provider change." to="/app/root-causes?cluster=refund-status" />}
      <SegPanel title="Rate by payment provider, last 7 days, per 1,000 payment events" rows={rows} exportName="p.csv" exportCols={[["p", (r) => r.label]]}
        cols={[
          { h: "PROVIDER", c: (r) => r.label }, { h: "PAYMENT EVENTS", c: (r) => num(r.exposure) }, { h: "REFUND QUESTIONS", c: (r) => <span className="mono-cell">{r.rate.toFixed(1)} / 1,000</span> },
          { h: "TREND", c: (r) => <Spark values={trendOf(messages, now, "provider", r.key, pred)} tone={r.status.key === "critical" ? "critical" : "primary"} label={`14 day trend for ${r.label}`} /> },
          { h: "VS BASELINE", c: (r) => <Chg r={r} /> }, { h: "STATUS", c: (r) => <SegStatus s={r.status} /> },
          { h: "", c: (r) => <Link className="link" to={`/app/live-inbox?provider=${encodeURIComponent(r.key)}&cluster=refund-status`}>View evidence</Link> },
        ]} />
      <OpsNumbers />
    </>
  );
}

export function Returns() {
  const { messages, now, real } = useStore();
  const cur = inWin(messages, now, 7, 0).filter((m) => m.category === "Return"), prev = inWin(messages, now, 7, 1).filter((m) => m.category === "Return");
  const reasons = ["Size / fit", "Product defect", "Changed mind", "Wrong item sent"].map((r) => { const c = cur.filter((m) => m.returnReason === r).length, p = prev.filter((m) => m.returnReason === r).length; return { key: r, reason: r, count: c, share: Math.round((c / (cur.length || 1)) * 100), days: OPS_DEMO.returnRefundDays[r] ?? null, growth: p ? Math.round(((c - p) / p) * 100) : 0 }; }).sort((a, b) => b.count - a.count);
  const open = messages.filter((m) => m.category === "Return" && m.status !== "Resolved");
  const rate = per1000(cur.length, TOTALS.orders), base = per1000(prev.length, TOTALS.orders);
  return (
    <>
      <PageHeader title="Returns & Refunds" crumb="Returns & Refunds" meta="Return reasons and refund turnaround · Last 7 days"><Btn icon="download" onClick={() => download("sajilosupport-returns.csv", toCSV(reasons, [["reason", (r) => r.reason], ["returns", (r) => r.count], ["share_pct", (r) => r.share], ["avg_refund_days", (r) => r.days]]))}>Export CSV</Btn></PageHeader>
      <div className="kpi-row">
        <Kpi label="Return rate" icon="undo" tone="info" value={fmtRate(rate)} sub={`orders · ${signed(Math.round(((rate - base) / (base || 1)) * 100))} vs baseline`} />
        <Kpi label="Avg. refund turnaround" icon="clock" tone="warning" value={hasOps() ? `${OPS_DEMO.avgRefundDays} days` : NO_DATA} sub={`from approval to payout${demoTag(real)}`} />
        <Kpi label="Top reason" icon="alert" tone="critical" value={reasons[0].count ? reasons[0].reason : NO_DATA} sub={reasons[0].count ? `${reasons[0].share}% of returns` : "no reasons recorded"} />
        <Kpi label="Open return cases" icon="inbox" tone="success" value={open.length} sub={`${open.filter((m) => m.status === "Pending").length} awaiting pickup`} />
      </div>
      {reasons[0].count > 0 && <Insight title={`${reasons[0].reason} is the biggest reason (${reasons[0].share}%).`} body={REASON_TIP[reasons[0].reason]} to={reasons[0].reason === "Size / fit" ? "/app/issue-explorer?cluster=size-fit-return" : "/app/issue-explorer"} cta="See the evidence" />}
      {real && reasons[0].count === 0 && <div className="callout lead-in"><Icon name="info" size={18} /><p><b>No return reasons yet.</b> The reason comes from your order system, as <code>context.returnReason</code> on each message. Messages from WhatsApp, Messenger and Instagram do not carry it, so this table stays empty until you send it.</p></div>}
      <SegPanel title="Returns by reason, last 7 days" rows={reasons} exportName="r.csv" exportCols={[["r", (r) => r.reason]]}
        cols={[{ h: "REASON", c: (r) => r.reason }, { h: "RETURNS", c: (r) => r.count }, { h: "SHARE", c: (r) => `${r.share}%` }, { h: "AVG. REFUND TIME", c: (r) => (r.days == null ? NO_DATA : `${r.days} days`) }, { h: "TREND", c: (r) => <span className={`chg ${r.growth >= 15 ? "warning" : ""}`}>{r.growth >= 15 ? "\u2191 rising" : r.growth <= -15 ? "\u2193 falling" : "flat"}</span> }]} />
      <OpsNumbers />
    </>
  );
}

export function Products() {
  const { messages, now } = useStore();
  const pred = complaintOf(PRODUCT_COMPLAINTS);
  const rows = useMemo(() => segmentRows(messages, now, "sku", pred).sort((a, b) => b.rate - a.rate), [messages, now]);
  const flag = (r) => (r.status.key === "critical" ? { label: "Candidate for recall review", kind: "critical" } : r.growth >= 15 ? { label: "Watching", kind: "warning" } : { label: "Healthy", kind: "success" });
  const worst = rows[0];
  return (
    <>
      <PageHeader title="Products" meta="Complaint rate by product, against baseline · Last 7 days"><Btn icon="download" onClick={() => download("sajilosupport-products.csv", toCSV(rows, [["sku", (r) => r.key], ["product", (r) => r.label], ["units", (r) => r.exposure], ["complaints", (r) => r.count], ["rate_per_1000", (r) => r.rate.toFixed(1)], ["change_pct", (r) => r.growth]]))}>Export CSV</Btn></PageHeader>
      {worst && worst.status.key === "critical" && <Insight title={`${worst.label} needs a decision.`} body={`${worst.rate.toFixed(1)} complaints per 1,000 units, ${signed(worst.growth)} on last week. Check the supplier batch before more stock ships.`} to="/app/root-causes?cluster=product-defect" />}
      <SegPanel title="Complaint rate by product, last 7 days, per 1,000 delivered units" rows={rows} exportName="pr.csv" exportCols={[["p", (r) => r.label]]}
        cols={[
          { h: "PRODUCT", c: (r) => <>{r.label} <span className="muted small">({r.key})</span></> }, { h: "SELLER", c: (r) => PRODUCTS.find((p) => p.sku === r.key)?.seller || NO_DATA },
          { h: "UNITS DELIVERED", c: (r) => num(r.exposure) }, { h: "COMPLAINT RATE", c: (r) => <span className="mono-cell">{r.rate.toFixed(1)} / 1,000</span> },
          { h: "VS BASELINE", c: (r) => <Chg r={r} /> }, { h: "FLAG", c: (r) => <Pill kind={flag(r).kind}>{flag(r).label}</Pill> },
          { h: "", c: (r) => <Link className="link" to={`/app/live-inbox?sku=${r.key}`}>View evidence</Link> },
        ]} />
      <OpsNumbers />
    </>
  );
}

export function Sellers() {
  const { messages, now } = useStore();
  const rows = useMemo(() => segmentRows(messages, now, "seller", complaintOf(SELLER_COMPLAINTS)).sort((a, b) => b.rate - a.rate), [messages, now]);
  return (
    <>
      <PageHeader title="Sellers" meta="Complaint rate and response SLA by seller · Last 7 days"><Btn icon="download" onClick={() => download("sajilosupport-sellers.csv", toCSV(rows, [["seller", (r) => r.key], ["orders", (r) => r.exposure], ["complaints", (r) => r.count], ["rate_per_1000", (r) => r.rate.toFixed(1)], ["change_pct", (r) => r.growth]]))}>Export CSV</Btn></PageHeader>
      {rows[0]?.status.key === "critical" && (() => { const sl = SELLERS.find((s) => s.name === rows[0].key); return <Insight title={`${rows[0].key} is the seller to talk to first.`} body={`${rows[0].rate.toFixed(1)} complaints per 1,000 orders${sl ? ` and slow replies (${sl.sla} min against a ${sl.target} min promise)` : ""}.`} to={`/app/live-inbox?seller=${encodeURIComponent(rows[0].key)}`} cta="See their conversations" />; })()}
      <SegPanel title="Complaint rate by seller, last 7 days, per 1,000 orders" rows={rows} exportName="s.csv" exportCols={[["s", (r) => r.label]]}
        cols={[
          { h: "SELLER", c: (r) => r.label }, { h: "ORDERS", c: (r) => num(r.exposure) }, { h: "COMPLAINT RATE", c: (r) => <span className="mono-cell">{r.rate.toFixed(1)} / 1,000</span> },
          { h: "VS BASELINE", c: (r) => <Chg r={r} /> },
          { h: "AVG. RESPONSE SLA", c: (r) => { const s = SELLERS.find((x) => x.name === r.key); if (!s) return NO_DATA; return <span className={s.sla > s.target ? "bad" : ""}>{s.sla} min{s.sla > s.target ? ` (SLA ${s.target} min)` : ""}</span>; } },
          { h: "FLAG", c: (r) => <SegStatus s={r.status} /> },
          { h: "", c: (r) => <Link className="link" to={`/app/live-inbox?seller=${encodeURIComponent(r.key)}`}>View evidence</Link> },
        ]} />
      <OpsNumbers />
    </>
  );
}

export function Locations() {
  const { messages, now } = useStore();
  const pred = complaintOf(["late-window"]);
  const rows = useMemo(() => segmentRows(messages, now, "hub", pred).sort((a, b) => b.rate - a.rate), [messages, now]);
  const maxRate = Math.max(...rows.map((r) => r.rate), 1);
  return (
    <>
      <PageHeader title="Locations" meta="Hub-level delivery performance · Last 7 days"><Btn icon="download" onClick={() => download("sajilosupport-locations.csv", toCSV(rows, [["hub", (r) => r.label], ["city", (r) => HUBS[r.key]?.city || ""], ["delivered_orders", (r) => r.exposure], ["complaints", (r) => r.count], ["rate_per_1000", (r) => r.rate.toFixed(1)], ["change_pct", (r) => r.growth]]))}>Export CSV</Btn></PageHeader>
      <div className="row-2 even">
        <Panel eyebrow="HUB MAP" title="Delivery complaint density">
          <div className="map">
            <svg viewBox="0 0 100 80" role="img" aria-label="Hub map sized by complaint rate">
              {[20, 40, 60, 80].map((x) => <line key={x} className="m-grid" x1={x} x2={x} y1="0" y2="80" />)}{[20, 40, 60].map((y) => <line key={y} className="m-grid" x1="0" x2="100" y1={y} y2={y} />)}
              <text className="m-axis" x="2" y="77">West</text><text className="m-axis" x="98" y="77" textAnchor="end">East</text>
              {rows.map((r) => { const [x, y] = HUBS[r.key]?.pos || [50, 50]; const rad = 4 + (r.rate / maxRate) * 9; return (
                <g key={r.key} className={`m-hub m-${r.status.key}`}><circle cx={x} cy={y * 0.8} r={rad} /><circle cx={x} cy={y * 0.8} r="1.2" className="m-core" /><text x={x + rad + 1.5} y={y * 0.8 + 1}>Hub {r.key} · {HUBS[r.key]?.city || ""}</text><text x={x + rad + 1.5} y={y * 0.8 + 5} className="m-sub">{r.eligible ? `${r.rate.toFixed(1)}/1,000` : "low volume"}</text></g>
              ); })}
            </svg>
          </div>
          <p className="note">Bubble size shows complaints per 1,000 delivered orders. Positions are schematic, not exact.</p>
        </Panel>
        <SegPanel title="Rate by hub, last 7 days, per 1,000 delivered orders" rows={rows} exportName="l.csv" exportCols={[["h", (r) => r.label]]}
          cols={[{ h: "HUB", c: (r) => <>Hub {r.key} <span className="muted small">{HUBS[r.key]?.city || ""}</span></> }, { h: "DELIVERED ORDERS", c: (r) => num(r.exposure) }, { h: "COMPLAINT RATE", c: (r) => <span className="mono-cell">{r.rate.toFixed(1)} / 1,000</span> }, { h: "VS BASELINE", c: (r) => <Chg r={r} /> }, { h: "ELIGIBLE TO ALERT", c: (r) => (r.eligible ? "Yes" : "No, below volume floor") }, { h: "", c: (r) => <Link className="link" to={`/app/live-inbox?hub=${r.key}&cluster=late-window`}>View evidence</Link> }]} />
      </div>
      <OpsNumbers />
    </>
  );
}
