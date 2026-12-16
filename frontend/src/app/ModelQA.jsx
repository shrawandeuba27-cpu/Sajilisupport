import { useMemo } from "react";
import { Link } from "react-router-dom";
import Icon from "../components/Icon.jsx";
import { Btn, Kpi, PageHeader, Panel, Pill, Table, UrgencyPill } from "../components/ui.jsx";
import { useStore } from "../store.jsx";
import { TAXONOMY } from "../data/demo.js";
import { ago, download, inWin, signed, toCSV, UNIT_NOUN, fmtRate, segmentLabelFor } from "../lib/analytics.js";

const CONTRACT = ["Numerator and denominator", "Population and time window", "Segment and freshness", "Confidence and model version"];
const SIGNAL_ICON = { Delivery: "truck", Refund: "card", Product: "box" };

export default function ModelQA() {
  const { messages, now, signals, settings, addAudit } = useStore();
  const d = useMemo(() => {
    const cur = inWin(messages, now, 7, 0), resolved = cur.filter((m) => m.status === "Resolved");
    const wrong = resolved.filter((m) => m.corrected);
    const per = TAXONOMY.map((t) => { const c = cur.filter((m) => m.category === t.name), r = resolved.filter((m) => m.category === t.name); return { key: t.name, name: t.name, support: c.length, corr: r.filter((m) => m.corrected).length, reviewed: r.length }; });
    const o = {}; wrong.forEach((m) => { const k = `${m.originalCategory} \u2192 ${m.category}`; o[k] = (o[k] || 0) + 1; });
    return {
      cur, wrong, per, corrRate: resolved.length ? (wrong.length / resolved.length) * 100 : 0, lowRate: cur.length ? (cur.filter((m) => m.confidence < 0.7).length / cur.length) * 100 : 0,
      pairs: Object.entries(o).sort((a, b) => b[1] - a[1]).slice(0, 5), queue: messages.filter((m) => m.status !== "Resolved" && m.confidence < settings.minConfidence / 100).sort((a, b) => a.confidence - b.confidence).slice(0, 5), resolved: resolved.length,
    };
  }, [messages, now, settings.minConfidence]);
  const exportCorrections = () => { download("sajilosupport-corrections.csv", toCSV(d.wrong, [["id", (m) => m.id], ["text", (m) => m.text], ["language", (m) => m.lang], ["model_label", (m) => m.originalCategory], ["correct_label", (m) => m.category], ["confidence", (m) => m.confidence]])); addAudit("export", "Exported corrections CSV", `${d.wrong.length} rows`); };
  return (
    <>
      <PageHeader title="Model QA" meta="Evaluation and governance · operators can inspect every number"><Btn icon="download" onClick={exportCorrections} disabled={!d.wrong.length}>Export corrections ({d.wrong.length})</Btn></PageHeader>

      <section className="card empty-eval">
        <span className="empty-icon"><Icon name="gauge" size={26} /></span>
        <h2>No evaluation run yet</h2>
        <p>Macro-F1, per-class F1 and calibration will appear here once a real evaluation completes against a held-out gold set. Demo placeholders are intentionally omitted so this page is never mistaken for a real result.</p>
        <Btn disabled>Upload a gold set (coming soon)</Btn>
      </section>

      <div className="kpi-row n3">
        <Kpi label="Macro-F1" icon="gauge" tone="neutral" value={"\u2014"} sub="Not evaluated" />
        <Kpi label="Correction rate" icon="undo" tone="info" value={`${d.corrRate.toFixed(1)}%`} sub={`Last 7 days · ${d.wrong.length} human corrections / ${d.resolved} resolved`} />
        <Kpi label="Low-confidence rate" icon="alert" tone="warning" value={`${d.lowRate.toFixed(1)}%`} sub="Routed to the human review queue" />
      </div>

      <div className="row-2 even">
        <Panel eyebrow="PER-CLASS" title="By category: pending first run">
          <div className="table-wrap"><table className="table"><thead><tr><th>CATEGORY</th><th className="num">PRECISION</th><th className="num">RECALL</th><th className="num">F1</th><th className="num">SUPPORT</th><th className="num">CORRECTED</th></tr></thead><tbody>
            {d.per.map((r) => (
              <tr key={r.key}>
                <td>{r.name}</td>
                {r.name === "Fraud-Safety" ? <td colSpan={3} className="muted">Not evaluated. Deterministic override, tracked separately.</td> : <><td className="num muted">{"\u2014"}</td><td className="num muted">{"\u2014"}</td><td className="num muted">{"\u2014"}</td></>}
                <td className="num">{r.support}</td><td className="num">{r.reviewed ? `${r.corr} / ${r.reviewed}` : "\u2014"}</td>
              </tr>
            ))}
          </tbody></table></div>
          <p className="note">Support and corrections come from this week's conversations. They are agent feedback, not an evaluation.</p>
        </Panel>
        <div className="stack gap">
          <Panel eyebrow="CURRENT WATCHLIST" title="Signals that deserve human attention">
            <ul className="signal-list">
              {signals.map((s) => <li key={s.id}><Link className="signal" to={`/app/root-causes?cluster=${s.id}`}><span className={`sig-icon t-${s.severity === "critical" ? "critical" : "warning"}`}><Icon name={SIGNAL_ICON[s.cat] || "alert"} size={18} /></span><span className="sig-body"><strong>{s.name}</strong><small>{segmentLabelFor(s)}</small></span><span className={`sig-delta ${s.severity}`}>{signed(s.growth)}</span></Link></li>)}
            </ul>
          </Panel>
          <Panel eyebrow="AGENT FEEDBACK" title="Most corrected labels">
            {d.pairs.length === 0 ? <p className="muted">No corrections this week.</p> : <ul className="pairs">{d.pairs.map(([k, n]) => <li key={k}><span>{k}</span><b>{n}</b></li>)}</ul>}
          </Panel>
          <Panel eyebrow="REVIEW QUEUE" title={`Low confidence, under ${settings.minConfidence}%`}>
            {d.queue.length === 0 ? <p className="muted">Nothing waiting.</p> : <ul className="signal-list">{d.queue.map((m) => <li key={m.id}><Link className="signal" to={`/app/live-inbox?id=${m.id}`}><span className="sig-body"><strong>{m.text}</strong><small>{m.category} · {Math.round(m.confidence * 100)}% sure · {ago(m.createdAt, now)}</small></span></Link></li>)}</ul>}
          </Panel>
        </div>
      </div>

      <Panel eyebrow="DATA CONTRACT" title="Every metric on this page keeps its context">
        <ol className="contract">{CONTRACT.map((c, i) => <li key={c}><span className="num-badge">{i + 1}</span>{c}</li>)}</ol>
      </Panel>
    </>
  );
}
