import { useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import Icon from "../components/Icon.jsx";
import { Btn, Panel, PageHeader, Pill, Select } from "../components/ui.jsx";
import { useStore } from "../store.jsx";
import { OWNERS, USER } from "../data/demo.js";
import { fmtTime, rootCauseChain, signed } from "../lib/analytics.js";

const LABEL = { observed: "OBSERVED", associated: "ASSOCIATED", candidate: "INVESTIGATION CANDIDATE" };

export default function RootCauses() {
  const { stats, signals, now, signalState, setSignal, addNote, createInvestigation, logOutcome, investigations, can } = useStore();
  const [params, setParams] = useSearchParams();
  const id = params.get("cluster") || signals[0]?.id || "late-window";
  const stat = stats.find((s) => s.id === id) || stats[0];
  const chain = rootCauseChain(stat, now);
  const st = signalState[stat.id] || { owner: null, status: "Open", notes: [] };
  const [note, setNote] = useState("");
  const [action, setAction] = useState("");
  const [owner, setOwner] = useState("");
  const inv = investigations.filter((i) => i.clusterId === stat.id);
  return (
    <>
      <PageHeader title="Root Cause Explorer" crumb="Root Causes" meta="Fact, association and hypothesis, kept separate" />
      <div className="toolbar"><Select label="Issue" value={stat.id} onChange={(v) => setParams({ cluster: v })} options={stats.filter((s) => s.id !== "other").map((s) => [s.id, `${s.name}${s.isSignal ? ` (${signed(s.growth)})` : ""}`])} /></div>
      <div className="split rc">
        <Panel eyebrow="ROOT CAUSE EXPLORER" title={stat.name} right={<Pill kind={st.status === "Resolved" ? "success" : st.status === "Investigating" ? "warning" : "critical"}>{st.status}</Pill>}>
          <p className="muted small">Fact, association, hypothesis, kept separate.</p>
          <div className="chain">
            {chain.nodes.map((n, i) => (
              <div key={i} className="chain-step">
                {i > 0 && <span className="chain-arrow" aria-hidden="true">{"\u2193"}</span>}
                {n.row ? (
                  <div className="chain-row">{n.row.map((c) => <div key={c.title} className="node associated"><p className="n-kind">ASSOCIATED</p><p><b>{c.title}</b> {c.body}</p></div>)}</div>
                ) : (
                  <div className={`node ${n.kind}`}><p className="n-kind">{n.kind === "candidate" ? LABEL.candidate : LABEL[n.kind]}</p>{n.kind === "candidate" ? <p><b>{n.body.split(". ")[0]}.</b> {n.body.split(". ").slice(1).join(". ")}</p> : <p><b>{n.title}</b> {n.body}</p>}</div>
                )}
              </div>
            ))}
          </div>
          <p className="note">Associations are statistical, not causal. The investigation candidate is a hypothesis to verify against operations data, not a conclusion.</p>
        </Panel>

        <Panel eyebrow="ACTION PANEL" title="Follow up">
          {!can.manage ? <p className="muted small" role="note">Managers and Admins assign owners, add notes and close the loop. You can read the notes.</p> : null}
          {can.manage && <div className="stack">
            <div className="field"><label htmlFor="own">Owner</label>
              <div className="inline-field"><select id="own" value={owner || st.owner || ""} onChange={(e) => setOwner(e.target.value)}><option value="">Unassigned</option>{OWNERS.map((o) => <option key={o}>{o}</option>)}</select>
                <Btn kind="primary" disabled={!owner || owner === st.owner} onClick={() => { setSignal(stat.id, { owner }, ["Assigned owner", `${stat.name} to ${owner}`]); setOwner(""); }}>Assign owner</Btn></div>
              <p className="hint">Now: {st.owner || "Unassigned"}</p></div>
            <Btn onClick={() => createInvestigation(stat, st.owner)} disabled={inv.length > 0}>{inv.length ? `Investigation ${inv[0].id} open` : "Create investigation"}</Btn>
            <div className="field"><label htmlFor="note">Add note</label><textarea id="note" rows={2} value={note} onChange={(e) => setNote(e.target.value)} placeholder="What did you check or learn?" />
              <Btn sm disabled={!note.trim()} onClick={() => { addNote(stat.id, note.trim()); setNote(""); }}>Save note</Btn></div>
            <Link className="btn" to={`/app/live-inbox?cluster=${stat.id}`}>View linked evidence</Link>
          </div>}
          {!can.manage && <Link className="btn" to={`/app/live-inbox?cluster=${stat.id}`}>View linked evidence</Link>}
          {st.notes.length > 0 && <><p className="eyebrow">NOTES</p><ul className="notes">{st.notes.map((n, i) => <li key={i}><span className="small muted">{n.by}, {fmtTime(n.at)}</span>{n.text}</li>)}</ul></>}
          {can.manage && <>
          <hr />
          <p className="eyebrow">CLOSE THE LOOP</p>
          <p className="muted small">Tell us what you changed. We compare the rate 7 days later so you can see if it worked.</p>
          <div className="field"><label htmlFor="act" className="sr">Action taken</label><input id="act" value={action} onChange={(e) => setAction(e.target.value)} placeholder="e.g. Added evening shift at Hub A" /></div>
          <Btn kind="primary" icon="check" disabled={!action.trim() || st.status === "Resolved"} onClick={() => { logOutcome(stat, action.trim()); setAction(""); }}>Mark resolved and measure</Btn>
          </>}
          <hr />
          <p className="eyebrow">GRAPH LABELS</p>
          <p className="legend"><b className="k-obs">Observed</b> directly counted from data.</p>
          <p className="legend"><b className="k-ass">Associated</b> segment rate differs from the rest.</p>
          <p className="legend"><b className="k-can">Candidate</b> hypothesis for human verification.</p>
        </Panel>
      </div>
    </>
  );
}
