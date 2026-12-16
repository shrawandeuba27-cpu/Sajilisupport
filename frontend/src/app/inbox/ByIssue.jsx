import { useMemo, useState } from "react";
import Icon from "../../components/Icon.jsx";
import { Btn, Pill, UrgencyPill } from "../../components/ui.jsx";
import { CATEGORY, CLUSTERS } from "../../data/demo.js";
import { useStore } from "../../store.jsx";
import { ago, needsReply, signed } from "../../lib/analytics.js";
import BulkModal from "./BulkModal.jsx";

// Messages grouped by the problem they describe. Reply once to the whole group instead of one by one.
export default function ByIssue({ onReview }) {
  const { messages, stats, now } = useStore();
  const [bulk, setBulk] = useState(null);
  const groups = useMemo(() => CLUSTERS.map((cl) => {
    const open = messages.filter((m) => m.cluster === cl.id && needsReply(m));
    const stat = stats.find((s) => s.id === cl.id);
    return { cl, open, crit: open.filter((m) => m.urgency === "Critical").length, oldest: open.length ? open.reduce((a, b) => (a.createdAt < b.createdAt ? a : b)) : null, stat, safe: open.filter((m) => m.urgency !== "Critical" && !m.fraud).length };
  }).filter((g) => g.open.length).sort((a, b) => (CATEGORY[b.cl.cat].urgency === "Critical") - (CATEGORY[a.cl.cat].urgency === "Critical") || b.open.length - a.open.length), [messages, stats]);
  if (!groups.length) return <div className="card panel"><p className="muted">No conversations are waiting. Nice.</p></div>;
  return (
    <>
      <p className="muted by-issue-note">{groups.reduce((a, g) => a + g.open.length, 0)} waiting conversations fall into {groups.length} issues. Reply to a whole issue at once, or review it one by one.</p>
      <div className="issue-grid">
        {groups.map((g) => (
          <article className="card issue-card" key={g.cl.id}>
            <div className="ic-top"><Pill kind="neutral">{g.cl.cat}</Pill>{g.stat?.isSignal && <Pill kind={g.stat.severity === "critical" ? "critical" : "warning"}>{signed(g.stat.growth)} vs baseline</Pill>}</div>
            <h3>{g.cl.name}</h3>
            <p className="ic-n"><strong>{g.open.length}</strong> waiting{g.crit > 0 && <span className="bad"> · {g.crit} critical</span>}</p>
            <p className="muted small">Longest wait {ago(g.oldest.createdAt, now).replace(" ago", "")}</p>
            <p className="ic-sample">"{g.open[0].text}"</p>
            <div className="row"><Btn sm kind="primary" icon="send" disabled={!g.safe} onClick={() => setBulk(g.cl.id)}>Reply to {g.safe}</Btn><Btn sm onClick={() => onReview(g.cl.id)}>Review one by one</Btn></div>
          </article>
        ))}
      </div>
      {bulk && <BulkModal clusterId={bulk} onClose={() => setBulk(null)} />}
    </>
  );
}
