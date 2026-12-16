import { useMemo, useState } from "react";
import { useSearchParams } from "react-router-dom";
import Icon from "../../components/Icon.jsx";
import { Btn, Chips, Empty, PageHeader, Pill, SlaPill, UrgencyPill } from "../../components/ui.jsx";
import { CLUSTER, USER } from "../../data/demo.js";
import { useStore } from "../../store.jsx";
import { MSG_COLS, ago, download, inWin, isMine, needsReply, priority, segKey, slaState, toCSV, segLabel } from "../../lib/analytics.js";
import { Classification, CustomerRecord, FraudPanel, Thread, WhyFirst } from "./Detail.jsx";
import BulkModal from "./BulkModal.jsx";
import Focus from "./Focus.jsx";
import ByIssue from "./ByIssue.jsx";

const VIEWS = [["need", "Needs reply"], ["critical", "Critical"], ["high", "High"], ["risk", "SLA at risk"], ["mine", "Mine"], ["low", "Low confidence"], ["wait", "Waiting on customer"], ["done", "Resolved"]];

export default function LiveInbox() {
  const store = useStore();
  const { scoped, now, settings, sendReply, assign, resolve, addAudit, filters, can } = store;
  const [params, setParams] = useSearchParams();
  const mode = params.get("mode") || "list";
  const selId = params.get("id");
  const q = params.get("q") || "";
  const [view, setView] = useState("need");
  const [drafts, setDrafts] = useState({});
  const [bulk, setBulk] = useState(null);

  const seg = ["hub", "courier", "provider", "sku", "seller", "cluster"].filter((k) => params.get(k)).map((k) => [k, params.get(k)]);
  const set = (k, v) => { const p = new URLSearchParams(params); v ? p.set(k, v) : p.delete(k); setParams(p, { replace: k === "q" }); };

  const base = useMemo(() => scoped.filter((m) => {
    for (const [k, v] of seg) {
      if (k === "cluster" ? m.cluster !== v : k === "hub" ? m.order.hub !== v : k === "courier" ? m.order.courier !== v : k === "provider" ? m.order.provider !== v : k === "sku" ? m.product.sku !== v : m.product.seller !== v) return false;
    }
    const t = q.trim().toLowerCase();
    return !t || `${m.text} ${m.customer.name} ${m.order.id || ""} ${m.id}`.toLowerCase().includes(t);
  }), [scoped, params.toString()]);

  const counts = useMemo(() => ({
    need: base.filter(needsReply).length, critical: base.filter((m) => needsReply(m) && m.urgency === "Critical").length, high: base.filter((m) => needsReply(m) && m.urgency === "High").length,
    risk: base.filter((m) => needsReply(m) && ["overdue", "risk"].includes(slaState(m, now, settings.sla).state)).length, mine: base.filter((m) => m.status !== "Resolved" && isMine(m, USER.name)).length,
    low: base.filter((m) => m.status !== "Resolved" && m.confidence < 0.7).length, wait: base.filter((m) => m.status === "Pending").length, done: base.filter((m) => m.status === "Resolved" && now - m.createdAt.getTime() < 864e5).length,
  }), [base, now, settings.sla]);

  const list = useMemo(() => {
    const f = { need: needsReply, critical: (m) => needsReply(m) && m.urgency === "Critical", high: (m) => needsReply(m) && m.urgency === "High", risk: (m) => needsReply(m) && ["overdue", "risk"].includes(slaState(m, now, settings.sla).state), mine: (m) => m.status !== "Resolved" && isMine(m, USER.name), low: (m) => m.status !== "Resolved" && m.confidence < 0.7, wait: (m) => m.status === "Pending", done: (m) => m.status === "Resolved" && now - m.createdAt.getTime() < 864e5 }[view];
    const rows = base.filter(f);
    if (view === "done" || view === "wait") return rows.sort((a, b) => b.createdAt - a.createdAt).map((m) => ({ m, p: priority(m, now, settings.sla) }));
    return rows.map((m) => ({ m, p: priority(m, now, settings.sla) })).sort((a, b) => b.p.score - a.p.score || b.m.createdAt - a.m.createdAt);
  }, [base, view, now, settings.sla]);

  const sel = selId ? store.messages.find((m) => m.id === selId) : null;
  const active = sel || null;
  const select = (id) => { const p = new URLSearchParams(params); id ? p.set("id", id) : p.delete("id"); setParams(p); if (id) store.openMessage(id); };
  const similar = active ? store.messages.filter((m) => m.cluster === active.cluster && needsReply(m) && m.id !== active.id && m.urgency !== "Critical" && !m.fraud).length : 0;
  const setMode = (m) => { const p = new URLSearchParams(params); m === "list" ? p.delete("mode") : p.set("mode", m); p.delete("id"); setParams(p); };

  const exportCSV = () => { download("sajilosupport-conversations.csv", toCSV(list.map((x) => x.m), MSG_COLS)); addAudit("export", "Exported conversations CSV", `${list.length} rows`); };

  return (
    <>
      <PageHeader title="Live Inbox" meta={mode === "focus" ? "Focus mode · one conversation at a time" : mode === "issue" ? "Grouped by issue · reply once to everyone with the same problem" : `Human-to-conversation triage queue · ${counts.need} waiting for a reply`}>
        <div className="seg" role="group" aria-label="View mode">
          {[["list", "Inbox", "inbox"], ["issue", "By issue", "layers"], ["focus", "Focus", "play"]].map(([k, l, ic]) => <button key={k} type="button" aria-pressed={mode === k} className={mode === k ? "on" : ""} onClick={() => setMode(k)}><Icon name={ic} size={14} />{l}</button>)}
        </div>
        <Btn icon="download" onClick={exportCSV}>Export CSV</Btn>
      </PageHeader>

      {mode === "focus" && <Focus drafts={drafts} setDrafts={setDrafts} onExit={() => setMode("list")} />}
      {mode === "issue" && <ByIssue onReview={(id) => { const p = new URLSearchParams(); p.set("cluster", id); setParams(p); setView("need"); }} />}

      {mode === "list" && (
        <>
          <div className="toolbar">
            <Chips label="Inbox view" value={view} onChange={setView} options={VIEWS.map(([k, l]) => [k, l, counts[k]])} />
            <div className="search-in"><Icon name="search" size={14} /><label className="sr" htmlFor="inbox-q">Search this list</label><input id="inbox-q" placeholder="Search this list" value={q} onChange={(e) => set("q", e.target.value)} /></div>
          </div>
          {(seg.length > 0 || filters.channel || filters.lang) && (
            <div className="active-filters">
              <span className="muted small">Filtered by</span>
              {seg.map(([k, v]) => <button key={k} type="button" className="fchip" onClick={() => set(k, "")}>{k === "cluster" ? CLUSTER[v]?.name : k === "hub" ? `Hub ${v}` : k === "courier" ? `Courier ${v}` : v}<Icon name="x" size={12} /></button>)}
              {filters.channel && <span className="fchip static">{filters.channel}</span>}{filters.lang && <span className="fchip static">{filters.lang}</span>}
              {seg.length > 1 || seg.some(([k]) => k === "cluster") ? null : null}
              {seg.some(([k]) => k === "cluster") && <Btn sm kind="primary" icon="send" onClick={() => setBulk(seg.find(([k]) => k === "cluster")[1])}>Reply to all open</Btn>}
            </div>
          )}
          <div className={`inbox ${active ? "has-detail" : ""}`}>
            <section className="card panel nopad inbox-list" aria-label="Conversations">
              <div className="list-head"><strong>Conversations · {list.length}</strong><span className="muted small">{view === "need" ? "most urgent first" : "last 24h"}</span></div>
              {list.length === 0 && <Empty icon="check" title="Nothing here">{view === "need" ? "No conversations are waiting for a reply." : "No conversations match this view."}</Empty>}
              <ul>
                {list.slice(0, 80).map(({ m, p }, i) => (
                  <li key={m.id}>
                    <button type="button" className={`conv ${m.id === selId ? "sel" : ""} ${m.status === "New" ? "unread" : ""}`} onClick={() => select(m.id)} aria-current={m.id === selId}>
                      <span className="cv-top"><span className="mono">{m.id}</span>{view === "need" && i === 0 && <Pill kind="ai">Next</Pill>}<UrgencyPill u={m.urgency} /></span>
                      <span className="cv-text">{m.status === "New" && <span className="udot" aria-label="Unread" />}{m.text}</span>
                      <span className="cv-meta"><span>{m.category}</span><span className="sep">·</span><span className={`sla-${p.sla.state}`}>{p.sla.state === "met" ? "Responded" : p.sla.label}</span>{m.fraud === "flagged" && <Pill kind="critical">Fraud flag</Pill>}</span>
                    </button>
                  </li>
                ))}
              </ul>
            </section>

            <section className="card panel inbox-detail" aria-label="Conversation detail">
              {!active ? (
                <Empty icon="inbox" title="Pick a conversation, or start focus mode" action={<Btn kind="primary" icon="play" onClick={() => setMode("focus")}>Start focus mode</Btn>}>
                  The list is already sorted so the first one is the best place to begin.
                </Empty>
              ) : (
                <>
                  <button type="button" className="btn sm back-btn" onClick={() => select(null)}><Icon name="chevL" size={14} /> Back to list</button>
                  <div className="fc-head"><div><p className="eyebrow">CONVERSATION DETAIL · {active.id}</p><h2>{active.order.id ? `Order #${active.order.id}` : active.customer.name}</h2><WhyFirst m={active} now={now} /></div><div className="row"><UrgencyPill u={active.urgency} /><SlaPill s={slaState(active, now, settings.sla)} /></div></div>
                  <div className="quote"><p className="eyebrow">CUSTOMER MESSAGE · {active.lang.toUpperCase()}</p><p lang={active.lang === "Hindi" ? "hi" : active.lang.includes("Devanagari") ? "ne" : undefined}>"{active.text}"</p></div>
                  <FraudPanel m={active} />
                  <Classification m={active} />
                  <Thread m={active} now={now} />
                  {active.status !== "Resolved" && can.work && (
                    <div className="draft">
                      <label htmlFor="draft" className="eyebrow">SUGGESTED REPLY (draft, needs your review)</label>
                      <textarea id="draft" rows={4} value={drafts[active.id] ?? active.reply} onChange={(e) => setDrafts({ ...drafts, [active.id]: e.target.value })} />
                      <div className="row">
                        <Btn kind="primary" icon="send" onClick={() => { sendReply(active.id, drafts[active.id] ?? active.reply); const i = list.findIndex((x) => x.m.id === active.id); const nx = list[i + 1]?.m.id; if (nx) select(nx); }}>Send & next</Btn>
                        <Btn icon="check" onClick={() => { sendReply(active.id, drafts[active.id] ?? active.reply, { resolve: true }); }}>Send & resolve</Btn>
                        {!active.owner || active.owner !== USER.name ? <Btn onClick={() => assign(active.id, USER.name)}>Assign to me</Btn> : null}
                        {active.status === "Pending" && <Btn onClick={() => resolve(active.id)}>Mark resolved</Btn>}
                      </div>
                    </div>
                  )}
                  {active.status === "Resolved" && <p className="callout ok">Resolved{active.owner ? ` by ${active.owner}` : ""}.</p>}
                </>
              )}
            </section>

            {active && <CustomerRecord m={active} similar={similar} onBulk={() => setBulk(active.cluster)} />}
          </div>
        </>
      )}
      {bulk && <BulkModal clusterId={bulk} onClose={() => setBulk(null)} />}
    </>
  );
}
