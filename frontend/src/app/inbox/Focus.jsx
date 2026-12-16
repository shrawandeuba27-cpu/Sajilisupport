import { useEffect, useMemo, useRef, useState } from "react";
import { Link } from "react-router-dom";
import Icon from "../../components/Icon.jsx";
import { Btn, Empty, Pill, Progress, SlaPill, UrgencyPill } from "../../components/ui.jsx";
import { CLUSTER, USER } from "../../data/demo.js";
import { useStore } from "../../store.jsx";
import { fmtTime, needsReply, priority, queueFor } from "../../lib/analytics.js";
import { Classification, CustomerRecord, FraudPanel } from "./Detail.jsx";
import BulkModal from "./BulkModal.jsx";

const BATCH = 10;
// One conversation at a time. Everything is pre-filled; the only decision is "does this reply look right?".
export default function Focus({ drafts, setDrafts, onExit }) {
  const { messages, now, settings, sendReply, escalate, confirmLabel, can } = useStore();
  const build = (skip) => queueFor(messages, USER.name, now, settings.sla).filter((q) => !skip.has(q.m.id)).slice(0, BATCH).map((q) => q.m.id);
  const [skipped, setSkipped] = useState(() => new Set());
  const [session, setSession] = useState(() => build(new Set()));
  const [done, setDone] = useState([]);
  const [bulk, setBulk] = useState(false);
  const [startedAt] = useState(Date.now());
  const ta = useRef(null);

  const pending = session.filter((id) => !done.includes(id) && !skipped.has(id));
  const cur = messages.find((m) => m.id === pending[0]);
  const total = session.length;
  const idx = total - pending.length + 1;
  const remaining = useMemo(() => messages.filter((m) => needsReply(m) && (!m.owner || m.owner === USER.name) && !session.includes(m.id) && !skipped.has(m.id)).length, [messages, session, skipped]);
  const draft = cur ? drafts[cur.id] ?? cur.reply : "";
  const similar = cur ? messages.filter((m) => m.cluster === cur.cluster && needsReply(m) && m.id !== cur.id && m.urgency !== "Critical" && !m.fraud).length : 0;

  const next = () => { if (cur) setDone((d) => [...d, cur.id]); };
  const send = (resolve) => { if (!cur || !draft.trim() || !can.work) return; sendReply(cur.id, draft, { resolve, silent: true }); next(); };
  const skip = () => { if (cur) setSkipped((s) => new Set(s).add(cur.id)); };

  useEffect(() => {
    const k = (e) => {
      const tag = e.target.tagName;
      if (e.key === "Enter" && (e.ctrlKey || e.metaKey)) { e.preventDefault(); send(false); return; }
      if (tag === "TEXTAREA" || tag === "INPUT" || tag === "SELECT") return;
      if (e.key.toLowerCase() === "s") skip();
      if (e.key.toLowerCase() === "c" && cur) confirmLabel(cur.id);
      if (e.key.toLowerCase() === "r") ta.current?.focus();
    };
    window.addEventListener("keydown", k);
    return () => window.removeEventListener("keydown", k);
  });

  if (!cur) {
    const mins = Math.max(1, Math.round((Date.now() - startedAt) / 60000));
    const more = remaining > 0;
    return (
      <section className="card panel focus-done">
        <Empty icon="check" title={done.length ? `Nice work. ${done.length} cleared in about ${mins} min.` : "Nothing waiting for you"}
          action={<div className="row center">{more && <Btn kind="primary" icon="play" onClick={() => { setSession(build(skipped)); setDone([]); }}>Continue with the next {Math.min(BATCH, remaining)}</Btn>}<Btn onClick={onExit}>Back to inbox</Btn><Link className="btn" to="/app/alerts">Review alerts</Link></div>}>
          {more ? `${remaining} more conversations are waiting. Take a breath, then continue when you are ready.` : "You are all caught up. The best next step is to check the signals and fix a cause."}
        </Empty>
      </section>
    );
  }
  const p = priority(cur, now, settings.sla);
  return (
    <div className="focus">
      <div className="focus-bar">
        <div><strong>Conversation {idx} of {total}</strong><span className="muted"> · {remaining + pending.length - 1} more in your queue</span></div>
        <Progress value={done.length} max={total} label="Batch progress" />
        <Btn sm onClick={onExit}>Exit focus</Btn>
      </div>
      <div className="focus-grid">
        <section className="card panel focus-card">
          <div className="why-box"><Icon name="zap" size={15} /><span><b>Why this is next:</b> {p.reasons.join(" · ")}</span></div>
          <div className="fc-head"><div><p className="eyebrow">{cur.id} · {cur.channel.toUpperCase()}</p><h2>{cur.order.id ? `Order #${cur.order.id}` : cur.customer.name}</h2></div><div className="row"><UrgencyPill u={cur.urgency} /><SlaPill s={p.sla} /></div></div>
          <div className="quote"><p className="eyebrow">CUSTOMER MESSAGE · {cur.lang.toUpperCase()}</p><p lang={cur.lang === "Hindi" ? "hi" : cur.lang.includes("Devanagari") ? "ne" : undefined}>"{cur.text}"</p></div>
          <FraudPanel m={cur} />
          <Classification m={cur} />
          <div className="draft">
            <label htmlFor="draft" className="eyebrow">SUGGESTED REPLY (draft, needs your review)</label>
            <textarea id="draft" ref={ta} rows={4} readOnly={!can.work} value={draft} onChange={(e) => setDrafts({ ...drafts, [cur.id]: e.target.value })} />
            <p className="hint">Nothing is sent until you press a button. Edit freely.</p>
          </div>
          <div className="focus-actions">
            <Btn kind="primary" icon="send" onClick={() => send(false)} disabled={!draft.trim()}>Send & next <kbd>Ctrl Enter</kbd></Btn>
            <Btn icon="check" onClick={() => send(true)} disabled={!draft.trim()}>Send & resolve</Btn>
            <Btn icon="skip" onClick={skip}>Skip <kbd>S</kbd></Btn>
          </div>
        </section>
        <CustomerRecord m={cur} similar={similar} onBulk={() => setBulk(true)} />
      </div>
      <p className="kbd-help"><Icon name="keyboard" size={14} /> <kbd>R</kbd> write reply · <kbd>Ctrl Enter</kbd> send and go next · <kbd>S</kbd> skip · <kbd>C</kbd> confirm label</p>
      {bulk && <BulkModal clusterId={cur.cluster} onClose={() => setBulk(false)} />}
    </div>
  );
}
