import { useMemo } from "react";
import { Link, useNavigate } from "react-router-dom";
import Icon from "../components/Icon.jsx";
import { Btn, Delta, Kpi, PageHeader, Panel, Pill, Progress, Table } from "../components/ui.jsx";
import { HBars, Ring } from "../components/charts.jsx";
import { useStore } from "../store.jsx";
import { USER } from "../data/demo.js";
import { hasOps } from "../lib/adapt.js";
import { RANGES, ago, distribution, download, fmt, fmtRate, inWin, needsReply, pctChange, queueFor, segmentLabelFor, signed, slaState, toCSV, UNIT_NOUN } from "../lib/analytics.js";

const ICON = { Delivery: "truck", Refund: "card", Payment: "card", Product: "box" };
const SIGNAL_TITLE = { "late-window": "Delivery-delay complaints increased", "refund-status": "Refund-status questions increased", "product-defect": "Repeated product-defect pattern" };
const greeting = () => { const h = new Date().getHours(); return h < 12 ? "Good morning" : h < 17 ? "Good afternoon" : "Good evening"; };

export default function Overview() {
  const { messages, now, range, signals, signalState, setSignal, clearedToday, settings, loadedAt, can, real } = useStore();
  const nav = useNavigate();
  const days = RANGES[range].days;

  const d = useMemo(() => {
    const cur = inWin(messages, now, days, 0), prev = inWin(messages, now, days, 1);
    const queue = queueFor(messages, USER.name, now, settings.sla);
    const open = messages.filter(needsReply);
    const risk = open.filter((m) => ["overdue", "risk"].includes(slaState(m, now, settings.sla).state)).length;
    const highRisk = messages.filter((m) => m.status !== "Resolved" && (m.urgency === "Critical" || m.urgency === "High"));
    const day = inWin(messages, now, 1, 0).filter((m) => m.firstReplyMins != null);
    const kept = day.filter((m) => m.firstReplyMins <= settings.sla.firstResponse[m.urgency]);
    return {
      cur: cur.length, prev: prev.length, queue, risk, highRisk,
      crit: queue.filter((q) => q.m.urgency === "Critical").length, high: queue.filter((q) => q.m.urgency === "High").length,
      avgReply: day.length ? Math.round(day.reduce((a, m) => a + m.firstReplyMins, 0) / day.length) : 0,
      kept: day.length ? Math.round((kept.length / day.length) * 100) : 0,
      dist: distribution(messages, now),
    };
  }, [messages, now, days, settings.sla]);

  const top = signals[0];
  const owner = (id) => signalState[id]?.owner;
  const status = (id) => signalState[id]?.status || "Open";
  const shown = signals.slice(0, 3);
  const mins = Math.max(0, Math.round((now - loadedAt) / 60000));

  const exportReport = () => download("sajilosupport-overview.csv", toCSV(signals, [["issue", (s) => s.name], ["category", (s) => s.cat], ["rate_per_1000", (s) => s.rate.toFixed(1)], ["baseline_per_1000", (s) => s.baseline.toFixed(1)], ["change_pct", (s) => s.growth], ["conversations", (s) => s.count], ["denominator", (s) => s.exposure], ["owner", (s) => owner(s.id) || "Unassigned"], ["status", (s) => status(s.id)]]));

  return (
    <>
      <PageHeader crumb="Overview" title={`${greeting()}, ${USER.first}`} meta={`Commerce operations overview · ${RANGES[range].label} · ${settings.workspace.name} · Data updated ${mins < 1 ? "just now" : `${mins} min ago`}`}>
        <Btn icon="plus" onClick={() => nav("/app/settings?tab=sources")}>Connect source</Btn>
        <Btn kind="primary" icon="download" onClick={exportReport}>Export report</Btn>
      </PageHeader>

      <section className="card today" aria-label="Your queue">
        <div className="today-main">
          <p className="eyebrow">YOUR QUEUE</p>
          {d.queue.length > 0 ? (
            <>
              <h2>{d.queue.length} conversations are waiting for a reply</h2>
              <p className="today-sub">{d.crit + d.high > 0 ? <>Start with {d.crit > 0 ? <><b>{d.crit} critical</b> and </> : null}<b>{d.high} high-priority</b>. </> : <>What is left is routine. </>}Everything is sorted by urgency, time left on the reply promise and customer value, so you never have to scan the list.</p>
              <div className="today-actions">
                <Btn kind="primary" icon="play" onClick={() => nav("/app/live-inbox?mode=focus")}>Start with the first 10</Btn>
                <Btn icon="layers" onClick={() => nav("/app/live-inbox?mode=issue")}>Reply by issue</Btn>
                <Link to="/app/live-inbox" className="link-btn">Open full inbox <Icon name="arrow" size={14} /></Link>
              </div>
            </>
          ) : (
            <>
              <h2>You are all caught up</h2>
              <p className="today-sub">No conversations are waiting for you. Check the signals below to find what is worth improving.</p>
            </>
          )}
        </div>
        <div className="today-side">
          <Ring value={clearedToday} max={clearedToday + d.queue.length} label={`${clearedToday} cleared today`}><strong>{clearedToday}</strong><small>cleared today</small></Ring>
          <dl className="today-stats">
            <div><dt>Avg first reply (24 h)</dt><dd>{d.avgReply ? `${d.avgReply} min` : "n/a"}</dd></div>
            <div><dt>Reply promise kept</dt><dd>{d.kept ? `${d.kept}%` : "n/a"}</dd></div>
            <div><dt>Past reply time now</dt><dd className={d.risk ? "bad" : ""}>{d.risk}</dd></div>
          </dl>
        </div>
      </section>

      {real && !hasOps() && <div className="callout lead-in"><Icon name="info" size={18} /><p><b>Rates need your order numbers.</b> You can see conversations, categories and reply times already. Issue growth, the signal monitor and the Ops pages compare complaints against orders, so they stay empty until a Manager adds them on the Delivery page.</p><Link className="btn sm" to="/app/delivery">Add order numbers</Link></div>}

      <div className="kpi-row">
        <Kpi label="Conversations" icon="chat" tone="info" value={fmt(d.cur)} sub={<><Delta pct={pctChange(d.cur, d.prev)} goodWhen="down" /> vs previous {days === 1 ? "24h" : "7 days"}</>} />
        <Kpi label="High-risk issues" icon="alert" tone="critical" value={d.highRisk.length} sub={<>{d.highRisk.filter((m) => !m.owner || m.fraud === "flagged").length} need review · <b>threshold: high</b></>} />
        <Kpi label="SLA risk" icon="clock" tone="warning" value={d.risk} sub="conversations · missing reply time" />
        <Kpi label="Issue growth" icon="trend" tone="critical" value={top ? signed(top.growth) : "0%"} sub={top ? `${top.cat} · vs previous 7 days` : "no issue is growing"} />
      </div>

      <div className="row-2">
        <Panel eyebrow="SIGNAL MONITOR" title="What changed today?" right={<Pill kind="critical">{signals.filter((s) => s.severity === "critical").length} critical {signals.filter((s) => s.severity === "critical").length === 1 ? "signal" : "signals"}</Pill>}>
          {shown.length === 0 && <p className="muted">Nothing is rising faster than its baseline.</p>}
          <ul className="signal-list">
            {shown.map((s) => (
              <li key={s.id}>
                <Link to={`/app/root-causes?cluster=${s.id}`} className="signal">
                  <span className={`sig-icon t-${s.severity === "critical" ? "critical" : "warning"}`}><Icon name={ICON[s.cat] || "alert"} size={18} /></span>
                  <span className="sig-body"><strong>{SIGNAL_TITLE[s.id] || `${s.name} increased`}</strong><small>{fmtRate(s.rate)} {s.unit === "orders" ? "delivered orders" : UNIT_NOUN[s.unit] || s.unit} vs {s.baseline.toFixed(1)} baseline · {segmentLabelFor(s)}</small></span>
                  <span className={`sig-delta ${s.severity}`}>{signed(s.growth)}</span>
                </Link>
              </li>
            ))}
          </ul>
        </Panel>
        <Panel eyebrow="LAST 7 DAYS" title="Issue distribution">
          <HBars rows={d.dist} />
          <p className="note">Each row uses its own denominator and a 7-day window. Rates are not comparable across rows without it.</p>
        </Panel>
      </div>

      <Panel eyebrow="EVIDENCE-BACKED INSIGHT CARDS" title="What needs a closer look?" right={<span className="muted small">All rates include numerator, denominator, window and freshness</span>}>
        <div className="insights">
          {shown.map((s) => (
            <article className="card insight" key={s.id}>
              <div className="ins-top"><span className={`sig-icon t-${s.severity === "critical" ? "critical" : "warning"}`}><Icon name={ICON[s.cat] || "alert"} size={18} /></span><span className={`sig-delta ${s.severity}`}>{"\u2197"} {signed(s.growth)}</span></div>
              <p className="ins-cat">{s.cat.toUpperCase()}</p>
              <h3>{s.name}</h3>
              <p className="ins-rate"><strong>{s.rate.toFixed(1)}</strong> / 1,000 {s.unit === "orders" ? "delivered orders" : UNIT_NOUN[s.unit] || s.unit}</p>
              <p className="ins-sub">{fmt(s.count)} complaint conversations · {fmt(s.exposure)} {UNIT_NOUN[s.unit] || s.unit} · baseline {s.baseline.toFixed(1)}</p>
              <p className="ins-seg"><Icon name="pin" size={13} /> {segmentLabelFor(s)}</p>
              <div className="ins-foot"><span className="mono">Confidence {s.confidence.toFixed(2)} · {mins < 1 ? "just now" : `${mins} min ago`}</span><Link to={`/app/issue-explorer?cluster=${s.id}`} className="link">View evidence {"\u2192"}</Link></div>
            </article>
          ))}
        </div>
      </Panel>

      <Panel eyebrow="ACTIVE ANOMALIES" title="Signals with accountable follow-up" right={<Btn sm icon="download" onClick={exportReport}>Export CSV</Btn>}>
        <Table rows={signals.map((s) => ({ ...s, key: s.id }))} empty="No active anomalies."
          cols={[
            { h: "SEVERITY", c: (s) => <Pill kind={s.severity === "critical" ? "critical" : "warning"}>{s.severity === "critical" ? "Critical" : "Warning"}</Pill> },
            { h: "ISSUE", c: (s) => <Link className="row-link" to={`/app/root-causes?cluster=${s.id}`}>{s.name}</Link> },
            { h: "METRIC", c: (s) => <span className="mono-cell">{s.rate.toFixed(1)} / 1,000<small>{fmt(s.exposure)} {(UNIT_NOUN[s.unit] || s.unit).split(" ")[1] || UNIT_NOUN[s.unit] || s.unit}</small></span> },
            { h: "CHANGE", c: (s) => <b className={`chg ${s.severity}`}>{signed(s.growth)}</b> },
            { h: "SEGMENT", c: (s) => segmentLabelFor(s) },
            { h: "OWNER", c: (s) => owner(s.id) ? owner(s.id) : !can.manage ? "Unassigned" : <button type="button" className="btn sm" onClick={() => setSignal(s.id, { owner: USER.name }, ["Assigned owner", `${s.name} to ${USER.name}`])}>Assign to me</button> },
            { h: "STATUS", c: (s) => <span className={`st st-${status(s.id) === "Open" ? "open" : "inv"}`}><span className="pdot" />{status(s.id)}</span> },
          ]} />
      </Panel>
    </>
  );
}
