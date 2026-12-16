import { useState } from "react";
import { Link } from "react-router-dom";
import Icon from "../../components/Icon.jsx";
import { Btn, Pill, Select, SlaPill, UrgencyPill } from "../../components/ui.jsx";
import { CATEGORY, CLUSTER, MODEL_VERSION, SELLERS, TAXONOMY, TEAMS, URGENCIES } from "../../data/demo.js";
import { useStore } from "../../store.jsx";
import { ago, fmt, fmtTime, priority } from "../../lib/analytics.js";

export const fraudLabel = (f) => (f === "flagged" ? "Flagged" : f === "confirmed" ? "Confirmed" : f === "safe" ? "Safe" : "Low");

export function Classification({ m, compact }) {
  const { correct, setTeam, setFraudRisk: saveFraudRisk, escalate, confirmLabel, settings, can } = useStore();
  const [esc, setEsc] = useState(false);
  const locked = m.category === "Fraud-Safety";
  const setFraudRisk = (v) => saveFraudRisk(m.id, v);
  return (
    <div className="classify">
      <div className="grid-2">
        <Select label="Category" value={m.category} onChange={(v) => correct(m.id, { category: v })} options={TAXONOMY.map((t) => t.name)} />
        <div className="field">
          <label htmlFor="urg">Urgency</label>
          <select id="urg" value={m.urgency} disabled={locked} onChange={(e) => correct(m.id, { urgency: e.target.value })}>{URGENCIES.map((u) => <option key={u}>{u}</option>)}</select>
          {locked && <small className="hint"><Icon name="lock" size={11} /> Locked to Critical</small>}
        </div>
        <Select label="Team" value={m.team} onChange={(v) => setTeam(m.id, v)} options={TEAMS} />
        <Select label="Fraud risk" value={fraudLabel(m.fraud)} onChange={setFraudRisk} options={["Low", "Flagged", "Confirmed", "Safe"]} />
      </div>
      <div className="conf-row">
        <span className="mono">Confidence {m.confidence.toFixed(2)} · model {m.modelVersion || MODEL_VERSION}{m.corrected ? ` · corrected from ${m.originalCategory}` : ""}</span>
        <span className="conf-actions">
          {m.labelConfirmed ? <Pill kind="success">Label confirmed</Pill> : <Btn sm icon="check" onClick={() => confirmLabel(m.id)}>Confirm label</Btn>}
          <span className="pop-wrap"><Btn sm icon="arrowUp" onClick={() => setEsc(!esc)} aria-expanded={esc}>Escalate</Btn>
            {esc && <div className="popover up" role="menu">{TEAMS.filter((t) => t !== m.team).map((t) => <button key={t} type="button" role="menuitem" className="pop-link" onClick={() => { escalate(m.id, t); setEsc(false); }}>{t}</button>)}</div>}</span>
        </span>
      </div>
    </div>
  );
}

export function FraudPanel({ m }) {
  const { setFraud } = useStore();
  if (!m.fraud) return null;
  return (
    <div className={`fraud ${m.fraud}`} role="group" aria-label="Fraud review">
      <h3><Icon name="shield" size={16} /> {m.fraud === "flagged" ? "Flagged as possible fraud" : m.fraud === "confirmed" ? "Confirmed as fraud" : "Marked as safe"}</h3>
      <ul>{m.fraudReasons.map((r) => <li key={r}>{r}</li>)}</ul>
      <p className="muted small">A person decides. Nothing is blocked automatically.</p>
      {m.fraud === "flagged" && <div className="row"><Btn sm onClick={() => setFraud(m.id, "safe")}>Mark safe</Btn><Btn sm kind="danger" onClick={() => setFraud(m.id, "confirmed")}>Confirm fraud</Btn></div>}
    </div>
  );
}

export function Thread({ m, now }) {
  return (
    <>
      {m.replies.map((r, i) => <div className="bubble out" key={i}><span className="small muted">{r.by}, {fmtTime(r.at)}</span>{r.text}</div>)}
      <details className="activity"><summary>Activity ({m.activity.length})</summary>
        <ol className="timeline">{[...m.activity].reverse().map((a, i) => <li key={i}><span className="small muted">{fmtTime(a.at)}</span>{a.text}</li>)}</ol></details>
    </>
  );
}

export function WhyFirst({ m, now }) {
  const { settings } = useStore();
  const p = priority(m, now, settings.sla);
  return <details className="why"><summary><Icon name="info" size={13} /> Why this one?</summary><p>Ranked by: {p.reasons.join(", ")}.</p></details>;
}

export function CustomerRecord({ m, similar, onBulk }) {
  const { settings, real } = useStore();
  const seller = SELLERS.find((s) => s.name === m.product.seller);
  // Real data: the server already masks the number according to Settings > Privacy. Demo: a made-up number.
  const phone = m.customer.phone || (real ? "No phone number" : settings.privacy.maskPhone ? "98******00" : "98XXXXXXXX");
  const money = (n) => (n == null ? "-" : `Rs. ${fmt(n)}`);
  return (
    <aside className="card panel record" aria-label="Customer record">
      <div className="rec"><p className="eyebrow">CUSTOMER RECORD</p><h3>{m.customer.name}</h3><p className="muted small">{m.customer.tier} · {m.customer.orders} orders</p></div>
      <div className="rec"><p className="eyebrow">TARGET PRODUCT</p><h3>{m.product.name || "No product linked"}</h3><p className="muted small">{m.product.sku ? `SKU ${m.product.sku}` : "No SKU"} · {money(m.product.price)}</p></div>
      <div className="rec"><p className="eyebrow">SELLER</p><h3>{m.product.seller || "No seller linked"}</h3><p className="muted small">{seller ? `Avg reply ${seller.sla} min · target ${seller.target} min` : m.product.seller ? "No reply-time data yet" : "-"}</p></div>
      <div className="rec"><p className="eyebrow">ORDER</p>{m.order.id ? <><h3>{m.order.id} · {money(m.order.amount)}{m.order.provider ? ` via ${m.order.provider}` : ""}</h3><p className="muted small">Status: {m.order.status || "unknown"}{m.order.hub ? ` · Hub ${m.order.hub}` : ""}{m.order.courier ? ` · Courier ${m.order.courier}` : ""}{m.order.dispatch ? ` · ${m.order.dispatch.toLowerCase()} dispatch` : ""}</p></> : <><h3>No order linked</h3><p className="muted small">The customer did not mention an order, and none was sent with the message.</p></>}</div>
      <div className="rec"><p className="eyebrow">CONTACT</p><p className="muted small">{phone} · via {m.channel}</p></div>
      {similar > 0 && (
        <div className="similar"><Icon name="layers" size={16} /><div><strong>{similar} other open conversation{similar === 1 ? "" : "s"}</strong><p className="muted small">share this issue: {CLUSTER[m.cluster].name}.</p><Btn sm kind="primary" onClick={onBulk}>Reply to all {similar + 1}</Btn></div></div>
      )}
    </aside>
  );
}
