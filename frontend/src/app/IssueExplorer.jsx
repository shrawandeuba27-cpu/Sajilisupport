import { useMemo, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import Icon from "../components/Icon.jsx";
import { Btn, Chips, Kpi, PageHeader, Panel, Pill } from "../components/ui.jsx";
import { TrendChart } from "../components/charts.jsx";
import { useStore } from "../store.jsx";
import { CLUSTERS } from "../data/demo.js";
import { MSG_COLS, UNIT_NOUN, dailyRates, download, fmt, fmtRate, needsReply, segmentLabelFor, signed, toCSV } from "../lib/analytics.js";
import BulkModal from "./inbox/BulkModal.jsx";

const TABS = [["all", "Search by meaning"], ["Delivery", "Delivery"], ["Payment", "Payment"], ["Product", "Product"], ["Refund", "Refund"], ["Fraud-Safety", "Fraud / Safety"]];

export default function IssueExplorer() {
  const { messages, stats, now, addAudit } = useStore();
  const [params, setParams] = useSearchParams();
  const [tab, setTab] = useState("all");
  const [q, setQ] = useState("");
  const [bulk, setBulk] = useState(false);

  const tokens = q.toLowerCase().split(/\s+/).filter((t) => t.length >= 3);
  const rows = useMemo(() => stats.filter((s) => s.id !== "other").filter((s) => (tab === "all" || s.cat === tab) && (!tokens.length || tokens.some((t) => `${s.name} ${s.cat} ${s.cl.keys.join(" ")} ${s.cl.texts.map((x) => x[0]).join(" ")}`.toLowerCase().includes(t)))).sort((a, b) => b.growth - a.growth), [stats, tab, q]);
  const selId = params.get("cluster");
  const sel = rows.find((r) => r.id === selId) || rows[0];

  const open = sel ? messages.filter((m) => m.cluster === sel.id && needsReply(m)) : [];
  const samples = useMemo(() => (sel ? [...new Set(sel.msgs.map((m) => m.text))].slice(0, 3) : []), [sel]);
  const trend = sel ? dailyRates(sel, messages, now) : [];
  const exp = () => { download(`sajilosupport-${sel.id}.csv`, toCSV(sel.msgs, MSG_COLS)); addAudit("export", "Exported issue CSV", `${sel.name}, ${sel.msgs.length} rows`); };

  return (
    <>
      <PageHeader title="Issue Explorer" meta="Semantic search across conversations, orders and events">
        <Btn icon="download" onClick={exp} disabled={!sel}>Export CSV</Btn>
      </PageHeader>
      <div className="toolbar">
        <Chips label="Issue type" value={tab} onChange={setTab} options={TABS} />
        <div className="search-in wide"><Icon name="search" size={14} /><label className="sr" htmlFor="ie-q">Describe the problem</label><input id="ie-q" placeholder="Describe a problem, e.g. late delivery or refund not received" value={q} onChange={(e) => setQ(e.target.value)} /></div>
      </div>
      {q && <p className="note-inline">This search matches words in issue names and example messages. Meaning-based search arrives with the model service.</p>}

      <div className="split">
        <Panel title={`${rows.length} cluster${rows.length === 1 ? "" : "s"} found`} pad={false} className="cluster-list">
          <ul>
            {rows.map((r) => (
              <li key={r.id}>
                <button type="button" className={`cl-item ${sel?.id === r.id ? "sel" : ""}`} onClick={() => setParams({ cluster: r.id })}>
                  <span><strong>{r.name}</strong><small>{r.rate.toFixed(1)} / 1,000 {r.unit === "orders" ? "orders" : UNIT_NOUN[r.unit].split(" ")[1] || r.unit}</small></span>
                  <b className={`chg ${r.growth >= 40 ? (r.severity || "warning") : r.growth < 0 ? "good" : ""}`}>{signed(r.growth)}</b>
                </button>
              </li>
            ))}
            {rows.length === 0 && <li className="muted pad">No cluster matches. Try fewer words.</li>}
          </ul>
        </Panel>

        {sel && (
          <Panel eyebrow="CLUSTER DETAIL" title={sel.name} right={<Pill kind={sel.growth >= 40 ? "critical" : sel.growth < 0 ? "success" : "neutral"}>{signed(sel.growth)} vs baseline</Pill>}>
            <div className="kpi-row n3 tight">
              <Kpi label="Conversations" value={fmt(sel.count)} />
              <Kpi label={`Linked ${sel.unit === "orders" ? "orders" : UNIT_NOUN[sel.unit].split(" ")[1] || sel.unit}`} value={fmt(sel.exposure)} />
              <Kpi label="Rate" value={<>{sel.rate.toFixed(1)}<small>/1,000</small></>} />
            </div>
            <p className="eyebrow">TREND · LAST 14 DAYS VS BASELINE</p>
            <TrendChart data={trend} baseline={sel.baseline} label={`${sel.name}, last 14 days against baseline ${sel.baseline.toFixed(1)}`} />
            <p className="eyebrow">SAMPLE MESSAGES</p>
            <div className="samples">{samples.map((t) => <p className="sample" key={t}>"{t}"</p>)}</div>
            <p className="eyebrow">LINKED EVIDENCE</p>
            <p className="evidence">{fmt(sel.count)} conversations · {fmt(sel.exposure)} {UNIT_NOUN[sel.unit]} · {segmentLabelFor(sel) !== "No single segment stands out" ? `concentrated in ${segmentLabelFor(sel)}` : "no single segment stands out"} · confidence {sel.confidence.toFixed(2)}</p>
            <div className="row act-row">
              <Link className="btn primary" to={`/app/live-inbox?cluster=${sel.id}`}>Open {open.length} waiting in Live Inbox</Link>
              {open.length > 0 && <Btn icon="send" onClick={() => setBulk(true)}>Reply to all open</Btn>}
              <Link className="btn" to={`/app/root-causes?cluster=${sel.id}`}>Find the cause</Link>
            </div>
          </Panel>
        )}
      </div>
      {bulk && sel && <BulkModal clusterId={sel.id} onClose={() => setBulk(false)} />}
    </>
  );
}
