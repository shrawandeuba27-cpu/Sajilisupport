import { useState } from "react";
import { Link } from "react-router-dom";
import Icon from "../components/Icon.jsx";
import { Btn, Empty, PageHeader, Panel, Pill, Table, Tabs } from "../components/ui.jsx";
import { useStore } from "../store.jsx";
import { OWNERS, USER } from "../data/demo.js";
import { RULE_DEFS } from "../data/seed.js";
import { ago, download, fmt, fmtRate, fmtTime, segmentLabelFor, signed, toCSV, UNIT_NOUN } from "../lib/analytics.js";

const STATUS_LIST = ["Open", "Acknowledged", "Investigating", "Resolved"];

export default function Alerts() {
  const store = useStore();
  const { openSignals, signals, signalState, setSignal, ruleAlerts, setAlert, addAudit, outcomes, finishOutcome, rules, setRule, now, can, real } = store;
  const edit = can.manage; // the server only lets Manager and above change alerts, so the buttons are hidden for everyone else
  const [tab, setTab] = useState("open");
  const [assigning, setAssigning] = useState(null);
  const [closing, setClosing] = useState(null);
  const [after, setAfter] = useState("");
  const [verdict, setVerdict] = useState("Improved");
  const total = openSignals.length + ruleAlerts.active.length;
  const st = (id) => signalState[id] || { owner: null, status: "Open" };

  const holdRule = (a, status, label, extra = {}) => { setAlert(a.key, { status, count: a.count, at: Date.now(), ...extra }); addAudit("alert", label, a.title); };
  return (
    <>
      <PageHeader title="Alerts" meta={`Signals with an accountable owner and status · ${total} open`}>
        <Btn icon="download" onClick={() => download("sajilosupport-alerts.csv", toCSV(signals, [["issue", (s) => s.name], ["severity", (s) => s.severity], ["rate", (s) => s.rate.toFixed(1)], ["baseline", (s) => s.baseline.toFixed(1)], ["change_pct", (s) => s.growth], ["owner", (s) => st(s.id).owner || "Unassigned"], ["status", (s) => st(s.id).status]]))}>Export CSV</Btn>
      </PageHeader>
      <Tabs label="Alert views" value={tab} onChange={setTab} tabs={[["open", `Open (${total})`], ["log", "Action log"], ["rules", "Rules"]]} />

      {!edit && <p className="muted small" role="note">You can look at alerts here. Managers and Admins assign owners, acknowledge and change rules.</p>}

      {tab === "open" && (
        <>
          {openSignals.length === 0 && ruleAlerts.active.length === 0 && <Empty icon="check" title="No open alerts">Everything is within your limits. Nice.</Empty>}
          <div className="alert-stack">
            {openSignals.map((s) => (
              <article className="card alert" key={s.id}>
                <div className="al-top"><span className="al-title"><Pill kind={s.severity === "critical" ? "critical" : "warning"}>{s.severity === "critical" ? "Critical" : "Warning"}</Pill><h3>{s.name}</h3></span><b className={`chg ${s.severity}`}>{signed(s.growth)}</b></div>
                <p className="al-line">Current: <b>{fmtRate(s.rate)} {UNIT_NOUN[s.unit].split(" ")[1] || s.unit}</b> · Baseline: {s.baseline.toFixed(1)} / 1,000 · Segment: {segmentLabelFor(s)}</p>
                <div className="al-foot">
                  <span className="al-meta">Owner: <b>{st(s.id).owner || "Unassigned"}</b> · Status: <span className={`st st-${st(s.id).status === "Open" ? "open" : "inv"}`}><span className="pdot" />{st(s.id).status}</span></span>
                  <span className="row">
                    {!edit ? null : assigning === s.id ? (
                      <><label className="sr" htmlFor={`as-${s.id}`}>Assign to</label><select id={`as-${s.id}`} autoFocus defaultValue="" onChange={(e) => { if (e.target.value) { setSignal(s.id, { owner: e.target.value }, ["Assigned owner", `${s.name} to ${e.target.value}`]); setAssigning(null); } }}><option value="" disabled>Choose owner</option>{OWNERS.map((o) => <option key={o}>{o}</option>)}</select></>
                    ) : (
                      <>
                        {st(s.id).status === "Open" && <Btn sm onClick={() => setSignal(s.id, { status: "Acknowledged", owner: st(s.id).owner || USER.name }, ["Acknowledged alert", s.name])}>Acknowledge</Btn>}
                        <Btn sm onClick={() => setAssigning(s.id)}>Assign</Btn>
                        <Link className="btn sm" to={`/app/issue-explorer?cluster=${s.id}`}>View evidence</Link>
                        <Link className="btn sm primary" to={`/app/root-causes?cluster=${s.id}`}>Find the cause</Link>
                      </>
                    )}
                  </span>
                </div>
              </article>
            ))}
          </div>

          {ruleAlerts.active.length > 0 && <h2 className="section-h">Queue and system alerts</h2>}
          <div className="alert-stack">
            {ruleAlerts.active.map((a) => (
              <article className="card alert" key={a.key}>
                <div className="al-top"><span className="al-title"><Pill kind={a.severity === "critical" ? "critical" : a.severity === "info" ? "info" : "warning"}>{a.severity === "critical" ? "Critical" : a.severity === "info" ? "Info" : "Warning"}</Pill><h3>{a.title}</h3></span>{a.status === "Worse" && <Pill kind="critical">Getting worse</Pill>}</div>
                <p className="al-line">{a.detail}</p>
                {a.evidence.length > 0 && <ul className="evidence-list">{a.evidence.map((m) => <li key={m.id}><Link to={`/app/live-inbox?id=${m.id}`}><b>{m.customer.name}</b> <span className="muted small">{ago(m.createdAt, now)}</span> {m.text}</Link></li>)}{a.count > a.evidence.length && <li className="muted small">and {a.count - a.evidence.length} more</li>}</ul>}
                <div className="al-foot"><span className="al-meta">{a.count > 0 ? `${a.count} conversations` : ""}</span>
                  <span className="row">{edit && <><Btn sm kind="primary" onClick={() => holdRule(a, "acknowledged", "Acknowledged alert")}>Acknowledge</Btn><Btn sm onClick={() => holdRule(a, "snoozed", "Snoozed alert for 1 hour", { until: Date.now() + 3600000 })}>Snooze 1 hour</Btn><Btn sm onClick={() => holdRule(a, "resolved", "Resolved alert")}>Mark resolved</Btn></>}{a.evidence[0] && <Link className="btn sm" to={`/app/live-inbox?id=${a.evidence[0].id}`}>Open first</Link>}</span></div>
              </article>
            ))}
          </div>
          {ruleAlerts.held.length > 0 && <p className="muted small held-note">{ruleAlerts.held.length} alert{ruleAlerts.held.length === 1 ? "" : "s"} acknowledged or snoozed. They return if they get clearly worse. {edit && <button type="button" className="link-btn" onClick={() => ruleAlerts.held.forEach((a) => { setAlert(a.key, undefined); })}>Reopen all</button>}</p>}
        </>
      )}

      {tab === "log" && (
        <Panel eyebrow="ACTION LOG" title="Before / after outcomes" right={<span className="muted small">Did the fix work? We compare 7 days later.</span>}>
          <Table rows={outcomes} cols={[
            { h: "DATE", c: (o) => <span className="mono-cell">{o.date}</span> }, { h: "ALERT", c: (o) => o.alert }, { h: "ACTION TAKEN", c: (o) => o.action },
            { h: "BEFORE", c: (o) => <span className="mono-cell">{o.before}</span> }, { h: "AFTER (7D LATER)", c: (o) => <span className="mono-cell">{o.after}</span> },
            { h: "RESULT", c: (o) => <span className={`st ${o.result === "Improved" ? "st-good" : o.result === "Measuring" ? "st-inv" : "st-warn"}`}><span className="pdot" />{o.result}</span> },
            ...(edit ? [{ h: "", c: (o) => o.result !== "Measuring" ? null : closing === o.id ? (
              <span className="row">
                <label className="sr" htmlFor={`oa-${o.id}`}>Rate after</label><input id={`oa-${o.id}`} value={after} onChange={(e) => setAfter(e.target.value)} placeholder="e.g. 9.1 / 1,000" size={12} autoFocus />
                <label className="sr" htmlFor={`ov-${o.id}`}>Result</label><select id={`ov-${o.id}`} value={verdict} onChange={(e) => setVerdict(e.target.value)}><option>Improved</option><option>No clear change</option><option>Worse</option></select>
                <Btn sm kind="primary" disabled={!after.trim()} onClick={async () => { if (await finishOutcome(o.id, after.trim(), verdict)) { setClosing(null); setAfter(""); setVerdict("Improved"); } }}>Save</Btn>
                <Btn sm onClick={() => setClosing(null)}>Cancel</Btn>
              </span>
            ) : <Btn sm onClick={() => { setClosing(o.id); setAfter(""); }}>Record result</Btn> }] : []),
          ]} />
          {real && outcomes.length === 0 && <p className="muted small">Nothing here yet. When you mark an issue resolved on the Root Causes page, it is logged here, and about a week later you record whether the rate fell.</p>}
          {real && <p className="muted small">The after-rate is typed in by a person. It is not measured automatically.</p>}
        </Panel>
      )}

      {tab === "rules" && (
        <Panel title="Alert rules" right={<span className="muted small">Changes are saved and logged</span>}>
          <div className="table-wrap"><table className="table rules"><thead><tr><th>On</th><th>Rule</th><th>Trigger when</th><th>Notify</th></tr></thead><tbody>
            {RULE_DEFS.map((d) => { const r = rules[d.id]; return (
              <tr key={d.id}>
                <td><label className="switch"><input type="checkbox" role="switch" disabled={!edit} checked={r.enabled} onChange={(e) => { setRule(d.id, { enabled: e.target.checked }); addAudit("alert", e.target.checked ? "Turned rule on" : "Turned rule off", d.name); }} /><span className="sr">{d.name}</span></label></td>
                <td><b>{d.name}</b> <Pill kind={d.severity === "critical" ? "critical" : d.severity === "info" ? "info" : "warning"}>{d.severity}</Pill><p className="muted small">{d.desc}</p></td>
                <td>{d.unit ? <span className="inline-num">at least <input type="number" min="1" disabled={!edit} aria-label={`${d.name} limit`} value={r.threshold} onChange={(e) => setRule(d.id, { threshold: Math.max(1, Number(e.target.value) || 1) })} onBlur={() => addAudit("alert", "Changed rule limit", `${d.name}: ${r.threshold} ${d.unit}`)} /> {d.unit}{d.extra && <> over <input type="number" min="1" disabled={!edit} aria-label={`${d.name} minutes`} value={r[d.extra.key]} onChange={(e) => setRule(d.id, { [d.extra.key]: Math.max(1, Number(e.target.value) || 1) })} /> {d.extra.label}</>}</span> : <span className="muted">Any source needs attention</span>}</td>
                <td><div className="notify">{[["app", "In app"], ["email", "Email"], ["sms", "SMS"]].map(([k, t]) => <label key={k}><input type="checkbox" disabled={!edit} checked={r.notify[k]} onChange={(e) => setRule(d.id, { notify: { ...r.notify, [k]: e.target.checked } })} /> {t}</label>)}</div></td>
              </tr>); })}
          </tbody></table></div>
          <p className="muted small">{real ? "Email and SMS are saved as settings, but nothing is sent by email or SMS yet. Alerts show in the app only." : "Email and SMS are settings only until your backend sends them."}</p>
        </Panel>
      )}
    </>
  );
}
