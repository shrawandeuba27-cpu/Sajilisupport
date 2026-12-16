import { useMemo, useState } from "react";
import { useSearchParams } from "react-router-dom";
import Icon from "../components/Icon.jsx";
import { Btn, PageHeader, Panel, Pill, Select, Tabs, UrgencyPill } from "../components/ui.jsx";
import { useStore } from "../store.jsx";
import { URGENCIES, TEAMS, classifyWithSafety } from "../data/demo.js";
import { ROLES } from "../data/seed.js";
import { download, fmtTime } from "../lib/analytics.js";
import ConnectModal from "./Channels.jsx";
import Pipeline, { MESSAGE_IN, REPLY_OUT } from "../components/Pipeline.jsx";
import EnterpriseApi from "./EnterpriseApi.jsx";
import { AccessLive, AuditLive, SourcesLive } from "./SettingsLive.jsx";

const TABS = [["sources", "Sources"], ["enterprise", "Enterprise API"], ["taxonomy", "Taxonomy & urgency"], ["routing", "Routing & SLA"], ["access", "Access & retention"], ["workspace", "Workspace"], ["audit", "Audit log"]];
const EMAIL = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;
const DAYS = ["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"];

function diff(a, b, path = "") {
  if (a && b && typeof a === "object" && typeof b === "object" && !Array.isArray(a)) return Object.keys(b).flatMap((k) => diff(a[k], b[k], path ? `${path}.${k}` : k));
  return JSON.stringify(a) === JSON.stringify(b) ? [] : [`${path}: ${Array.isArray(b) ? "changed" : `${a} to ${b}`}`];
}
function useDraft(section) {
  const { settings, saveSettings } = useStore();
  const [draft, setDraft] = useState(settings[section]);
  const ch = diff(settings[section], draft);
  return { draft, setDraft, dirty: ch.length > 0, save: () => saveSettings(section, draft, ch.slice(0, 3).join("; ") + (ch.length > 3 ? ` and ${ch.length - 3} more` : "")), reset: () => setDraft(settings[section]) };
}
const SaveBar = ({ d, disabled }) => (
  <div className="savebar"><span className="muted small" aria-live="polite">{d.dirty ? "You have unsaved changes." : "All changes saved."}</span><Btn disabled={!d.dirty} onClick={d.reset}>Discard</Btn><Btn kind="primary" disabled={!d.dirty || disabled} onClick={d.save}>Save changes</Btn></div>
);
const Toggle = ({ label, hint, checked, onChange }) => <label className="toggle-row"><span><b>{label}</b>{hint && <span className="muted small"> {hint}</span>}</span><input type="checkbox" role="switch" checked={checked} onChange={(e) => onChange(e.target.checked)} /></label>;

export default function Settings() {
  const [params, setParams] = useSearchParams();
  const tab = TABS.some(([k]) => k === params.get("tab")) ? params.get("tab") : "sources";
  const { real, can } = useStore();
  const Body = { sources: real ? SourcesLive : Sources, enterprise: EnterpriseApi, taxonomy: Taxonomy, routing: Routing, access: real ? AccessLive : Access, workspace: Workspace, audit: real ? AuditLive : Audit }[tab];
  return (
    <>
      <PageHeader title="Settings & Audit" crumb="Settings & Audit" meta="Sources, taxonomy, access and the audit trail" />
      {real && !can.admin && <p className="muted small" role="note"><Icon name="lock" size={12} /> You can look at these settings, but only Admins can change them.</p>}
      <Tabs label="Settings sections" value={tab} onChange={(k) => setParams({ tab: k })} tabs={TABS} />
      <Body key={tab} />
    </>
  );
}

function Sources() {
  const { settings, saveSettings, addAudit } = useStore();
  const [reveal, setReveal] = useState(false);
  const [note, setNote] = useState("");
  const [payload, setPayload] = useState('{\n  "text": "order aayena 6 din vaisakyo",\n  "customer": { "tier": "Regular (3 orders)" },\n  "order": { "id": "ORD-98921" }\n}');
  const [result, setResult] = useState(null);
  const [connecting, setConnecting] = useState(false);
  const [, setParams] = useSearchParams();
  const src = settings.sources, w = settings.webhook;
  const active = src.filter((s) => s.status === "Connected").length;
  const setStatus = (id, status, detail) => saveSettings("sources", src.map((s) => (s.id === id ? { ...s, status, detail } : s)), `${src.find((s) => s.id === id).name}: ${status}`);
  const send = () => {
    try { const j = JSON.parse(payload); if (!j.text) throw new Error("The payload needs a \"text\" field."); setResult({ ok: true, ...classifyWithSafety(j.text), text: j.text }); addAudit("settings", "Sent test payload", w.url); }
    catch (e) { setResult({ ok: false, error: e.message }); }
  };
  const regen = () => { saveSettings("webhook", { ...w, apiKey: "sk_demo_" + Math.random().toString(16).slice(2, 14) }, "API key regenerated"); setReveal(true); setNote("New key created. Update it everywhere you use it."); };
  const copy = async () => { try { await navigator.clipboard.writeText(w.url); setNote("Webhook URL copied."); } catch { setNote("Copy failed. Select the URL and copy it."); } };
  return (
    <>
    <div className="row-2 even">
      <Panel eyebrow="CONNECTED APPS" title={`${active} of ${src.length} active`}>
        <ul className="sources">
          {src.map((s) => (
            <li key={s.id}>
              <span className="src-icon"><Icon name={s.kind} size={16} /></span>
              <span className="src-body"><b>{s.name}</b><small>{s.detail}</small></span>
              <span className={`st ${s.status === "Connected" ? "st-good" : s.status === "Paused" ? "st-mute" : "st-warn"}`}><span className="pdot" />{s.status}</span>
              <span className="src-actions">
                {s.status === "Pending approval" ? null : s.status === "Connected" ? <Btn sm onClick={() => setStatus(s.id, "Paused", "Paused by user")}>Pause</Btn> : <Btn sm kind="primary" onClick={() => setStatus(s.id, "Connected", "Synced just now")}>{s.status === "Paused" ? "Resume" : "Reconnect"}</Btn>}
                {s.removable && <button type="button" className="icon-btn" aria-label={`Remove ${s.name}`} title="Remove" onClick={() => saveSettings("sources", src.filter((x) => x.id !== s.id), `Removed ${s.name}`, `${s.name} removed.`)}><Icon name="trash" size={16} /></button>}
              </span>
            </li>
          ))}
        </ul>
        <Btn icon="plus" className="full" onClick={() => setConnecting(true)}>Connect a source</Btn>
        {connecting && <ConnectModal onClose={() => setConnecting(false)} onEnterprise={() => { setConnecting(false); setParams({ tab: "enterprise" }); }} />}
      </Panel>
      <Panel eyebrow="WEBHOOK TEST SANDBOX" title={`POST ${new URL(w.url).pathname}`}>
        <label className="sr" htmlFor="payload">Test payload</label>
        <textarea id="payload" className="code" rows={6} value={payload} onChange={(e) => setPayload(e.target.value)} spellCheck={false} />
        <Btn kind="primary" icon="play" className="full" onClick={send}>Send test payload</Btn>
        {result && (result.ok ? (
          <div className="result ok" role="status"><p className="eyebrow">RESPONSE · 200 OK</p><p><b>{result.category}</b> · urgency <b>{result.urgency}</b> · team {result.team}</p><p className="muted small">Issue: {result.clusterName} · confidence {result.confidence.toFixed(2)} · demo classifier (keyword based)</p></div>
        ) : <div className="result bad" role="alert"><p className="eyebrow">RESPONSE · 400</p><p>{result.error}</p></div>)}
        <hr />
        <label className="field" htmlFor="wh">Webhook URL</label>
        <div className="copy-row"><input id="wh" readOnly value={w.url} /><Btn onClick={copy}>Copy</Btn></div>
        <label className="field" htmlFor="ak">API key</label>
        <div className="copy-row"><input id="ak" readOnly value={reveal ? w.apiKey : "\u2022".repeat(18)} /><Btn onClick={() => setReveal(!reveal)}>{reveal ? "Hide" : "Show"}</Btn><Btn onClick={regen}>Regenerate</Btn></div>
        {note && <p className="muted small" role="status">{note}</p>}
      </Panel>
    </div>
    <Panel eyebrow="HOW MESSAGES REACH SAJILOSUPPORT" title="WhatsApp, Messenger, Instagram and TikTok">
      <p className="muted small">Your website does not call these apps. They call your server, every time a customer writes. The app you are looking at is the control panel that sets that up and shows what arrives.</p>
      <p className="pipe-sub">A customer writes</p>
      <Pipeline label="Message in" nodes={MESSAGE_IN} />
      <p className="pipe-sub">An agent replies</p>
      <Pipeline label="Reply out" nodes={REPLY_OUT} />
      <div className="pipe-legend"><span><i className="l-plat" /> Runs at Meta or TikTok</span><span><i className="l-us" /> Runs on your gateway</span><span><i /> Runs in this app or at the customer</span></div>
    </Panel>
    </>
  );
}

function Taxonomy() {
  const d = useDraft("taxonomy");
  const [kw, setKw] = useState(null);
  const { settings, saveSettings } = useStore();
  const k = kw || settings.keywords;
  const [mc, setMc] = useState(settings.minConfidence);
  return (
    <>
      <Panel eyebrow="TAXONOMY & URGENCY REGISTRY" title={`${d.draft.length} active classes`}>
        <div className="table-wrap"><table className="table"><thead><tr><th>CATEGORY</th><th>URGENCY</th><th>DEFAULT TEAM</th><th>NOTE</th></tr></thead><tbody>
          {d.draft.map((t, i) => (
            <tr key={t.name}><td>{t.name}</td>
              <td>{t.locked ? <UrgencyPill u="Critical" /> : <><label className="sr" htmlFor={`u-${i}`}>Urgency for {t.name}</label><select id={`u-${i}`} value={t.urgency} onChange={(e) => d.setDraft(d.draft.map((x, j) => (j === i ? { ...x, urgency: e.target.value } : x)))}>{URGENCIES.map((u) => <option key={u}>{u}</option>)}</select></>}</td>
              <td><label className="sr" htmlFor={`t-${i}`}>Team for {t.name}</label><select id={`t-${i}`} value={t.team} disabled={t.locked} onChange={(e) => d.setDraft(d.draft.map((x, j) => (j === i ? { ...x, team: e.target.value } : x)))}>{TEAMS.map((u) => <option key={u}>{u}</option>)}</select></td>
              <td className="muted">{t.locked ? <><Icon name="lock" size={12} /> Locked. Deterministic override, cannot be downgraded.</> : ""}</td></tr>
          ))}
        </tbody></table></div>
        <SaveBar d={d} />
      </Panel>
      <Panel title="Urgency keywords" eyebrow="RULES THAT RAISE URGENCY">
        <p className="muted small">Messages containing these words, in any language, are raised to that urgency. Separate words with commas.</p>
        {["Critical", "High", "Low"].map((u) => <div className="field" key={u}><label htmlFor={`kw-${u}`}>{u}</label><textarea id={`kw-${u}`} rows={2} value={k[u]} onChange={(e) => setKw({ ...k, [u]: e.target.value })} /></div>)}
        <div className="field"><label htmlFor="mc">Send to review queue when the model is under {mc}% sure</label><input id="mc" type="range" min="50" max="95" step="5" value={mc} onChange={(e) => setMc(Number(e.target.value))} onPointerUp={() => mc !== settings.minConfidence && saveSettings("minConfidence", mc, `Review queue threshold ${mc}%`)} onKeyUp={() => mc !== settings.minConfidence && saveSettings("minConfidence", mc, `Review queue threshold ${mc}%`)} /></div>
        <div className="savebar"><span className="muted small">{kw ? "You have unsaved keyword changes." : "All changes saved."}</span><Btn kind="primary" disabled={!kw} onClick={() => { saveSettings("keywords", kw, "Urgency keywords changed"); setKw(null); }}>Save keywords</Btn></div>
      </Panel>
    </>
  );
}

function Routing() {
  const d = useDraft("sla"); const s = d.draft;
  const bad = URGENCIES.some((u) => !(s.firstResponse[u] > 0)) || !(s.escalateAfter > 0);
  return (
    <div className="row-2 even">
      <Panel eyebrow="REPLY PROMISE" title="First response targets">
        <p className="muted small">Minutes allowed before a conversation counts as late. These drive the SLA labels and the order of your queue.</p>
        <div className="form-grid">{URGENCIES.map((u) => <div className="field" key={u}><label htmlFor={`sla-${u}`}>{u} (minutes)</label><input id={`sla-${u}`} type="number" min="1" value={s.firstResponse[u]} onChange={(e) => d.setDraft({ ...s, firstResponse: { ...s.firstResponse, [u]: Number(e.target.value) } })} /></div>)}</div>
        <div className="field"><label htmlFor="esc">Escalate to a manager after (minutes)</label><input id="esc" type="number" min="1" value={s.escalateAfter} onChange={(e) => d.setDraft({ ...s, escalateAfter: Number(e.target.value) })} /></div>
        {bad && <p className="error" role="alert">Every time must be more than 0.</p>}
        <SaveBar d={d} disabled={bad} />
      </Panel>
      <Panel eyebrow="ASSIGNMENT" title="Who gets new conversations?">
        {[["round-robin", "Round robin", "Share new conversations evenly."], ["least-open", "Least open tickets", "Give each to the person with the fewest open."], ["manual", "Manual", "Leave unassigned until someone picks it up."]].map(([v, t, h]) => (
          <label className="radio-row" key={v}><input type="radio" name="mode" checked={s.assignMode === v} onChange={() => d.setDraft({ ...s, assignMode: v })} /><span><b>{t}</b><span className="muted small"> {h}</span></span></label>
        ))}
      </Panel>
    </div>
  );
}

function Access() {
  const { settings, saveSettings, messages, addAudit } = useStore();
  const team = settings.team;
  const [inv, setInv] = useState({ email: "", role: "Agent" });
  const [msg, setMsg] = useState("");
  const admins = team.filter((u) => u.role === "Admin" && u.status === "Active").length;
  const pd = useDraft("privacy"); const p = pd.draft;
  const [confirm, setConfirm] = useState(""); const [done, setDone] = useState("");
  const invite = (e) => { e.preventDefault(); if (!EMAIL.test(inv.email)) return setMsg("Enter a valid email address."); if (team.some((u) => u.email.toLowerCase() === inv.email.toLowerCase())) return setMsg("That person is already on the team."); saveSettings("team", [...team, { id: `u${Date.now()}`, name: inv.email.split("@")[0], email: inv.email, role: inv.role, status: "Invited" }], `Invited ${inv.email} as ${inv.role}`); setInv({ email: "", role: "Agent" }); setMsg("Invitation added. It is sent when your backend is connected."); };
  const role = (u, r) => { if (u.role === "Admin" && r !== "Admin" && admins <= 1) return setMsg("Keep at least one active Admin."); setMsg(""); saveSettings("team", team.map((x) => (x.id === u.id ? { ...x, role: r } : x)), `${u.email}: ${u.role} to ${r}`); };
  const remove = (u) => { if (u.role === "Admin" && admins <= 1) return setMsg("Keep at least one active Admin."); setMsg(""); saveSettings("team", team.filter((x) => x.id !== u.id), `Removed ${u.email}`); };
  return (
    <>
      <Panel eyebrow="ACCESS" title={`${team.length} team members`}>
        <div className="table-wrap"><table className="table"><thead><tr><th>NAME</th><th>EMAIL</th><th>ROLE</th><th>STATUS</th><th /></tr></thead><tbody>
          {team.map((u) => <tr key={u.id}><td>{u.name}</td><td>{u.email}</td><td><label className="sr" htmlFor={`r-${u.id}`}>Role for {u.name}</label><select id={`r-${u.id}`} value={u.role} onChange={(e) => role(u, e.target.value)}>{ROLES.map((r) => <option key={r}>{r}</option>)}</select></td><td><Pill kind={u.status === "Active" ? "success" : "warning"}>{u.status}</Pill></td><td className="num"><Btn sm onClick={() => remove(u)}>Remove</Btn></td></tr>)}
        </tbody></table></div>
        <form className="invite" onSubmit={invite} noValidate>
          <div className="field grow"><label htmlFor="inv">Invite by email</label><input id="inv" type="email" value={inv.email} onChange={(e) => setInv({ ...inv, email: e.target.value })} placeholder="name@company.com" /></div>
          <Select label="Role" value={inv.role} onChange={(v) => setInv({ ...inv, role: v })} options={ROLES} />
          <Btn kind="primary" type="submit">Send invite</Btn>
        </form>
        {msg && <p className="muted small" role="status">{msg}</p>}
        <dl className="roles"><div><dt>Admin</dt><dd>Everything, including settings and team.</dd></div><div><dt>Manager</dt><dd>Assign work, edit alert rules.</dd></div><div><dt>Agent</dt><dd>Reply to and label conversations.</dd></div><div><dt>Viewer</dt><dd>Read only.</dd></div></dl>
      </Panel>
      <Panel eyebrow="RETENTION & PRIVACY" title="Data handling">
        <Select label="Keep conversations for" value={p.retentionDays} onChange={(v) => pd.setDraft({ ...p, retentionDays: v })} options={[["90", "90 days"], ["180", "180 days"], ["365", "1 year"], ["730", "2 years"]]} />
        <Toggle label="Hide customer phone numbers" hint="Shows only a masked number in Live Inbox." checked={p.maskPhone} onChange={(v) => pd.setDraft({ ...p, maskPhone: v })} />
        <Toggle label="Use agent corrections to improve labelling" hint="Corrected labels are added to the Model QA review set." checked={p.useCorrections} onChange={(v) => pd.setDraft({ ...p, useCorrections: v })} />
        <SaveBar d={pd} />
        <hr />
        <Btn icon="download" onClick={() => { download("sajilosupport-all-conversations.csv", "id,text\n" + messages.map((m) => `${m.id},"${m.text.replace(/"/g, '""')}"`).join("\n")); addAudit("export", "Exported all conversations CSV", `${messages.length} rows`); }}>Export all conversations ({messages.length})</Btn>
        <div className="danger-zone"><p><b>Delete workspace data.</b> This permanently removes all conversations and settings. It cannot be undone.</p>
          <div className="inline-field"><label className="sr" htmlFor="del">Type DELETE to confirm</label><input id="del" placeholder="Type DELETE to confirm" value={confirm} onChange={(e) => setConfirm(e.target.value)} /><Btn kind="danger" disabled={confirm !== "DELETE"} onClick={() => { addAudit("security", "Requested workspace data deletion", "Demo only, nothing was deleted"); setDone("Request logged. In this demo nothing is deleted."); setConfirm(""); }}>Delete all data</Btn></div>
          {done && <p className="muted small" role="status">{done}</p>}</div>
      </Panel>
    </>
  );
}

function Workspace() {
  const d = useDraft("workspace"); const g = d.draft; const set = (k) => (v) => d.setDraft({ ...g, [k]: v });
  const err = !g.name.trim() ? "Enter your workspace name." : g.hoursEnd <= g.hoursStart ? "Closing time must be after opening time." : g.workDays.length === 0 ? "Choose at least one working day." : "";
  return (
    <Panel eyebrow="WORKSPACE" title="Company and notifications">
      <div className="form-grid">
        <div className="field"><label htmlFor="wn">Workspace name</label><input id="wn" value={g.name} onChange={(e) => set("name")(e.target.value)} /></div>
        <Select label="Company size" value={g.size} onChange={set("size")} options={[["small", "Small (1 to 10 people)"], ["medium", "Medium (11 to 50 people)"], ["large", "Large (51+ people)"]]} />
        <Select label="Time zone" value={g.timezone} onChange={set("timezone")} options={["Asia/Kathmandu", "Asia/Kolkata", "Asia/Dubai", "UTC"]} />
        <div className="field"><label htmlFor="ho">Support opens</label><input id="ho" type="time" value={g.hoursStart} onChange={(e) => set("hoursStart")(e.target.value)} /></div>
        <div className="field"><label htmlFor="hc">Support closes</label><input id="hc" type="time" value={g.hoursEnd} onChange={(e) => set("hoursEnd")(e.target.value)} /></div>
      </div>
      <fieldset className="field"><legend>Working days</legend><div className="row">{DAYS.map((x) => <label className="check-row" key={x}><input type="checkbox" checked={g.workDays.includes(x)} onChange={(e) => set("workDays")(e.target.checked ? [...g.workDays, x] : g.workDays.filter((y) => y !== x))} /> {x}</label>)}</div></fieldset>
      <Toggle label="Daily summary email" hint="A short overview of yesterday." checked={g.digest} onChange={set("digest")} />
      <Toggle label="Email me about critical alerts" checked={g.criticalEmail} onChange={set("criticalEmail")} />
      <Toggle label="Quiet hours" hint="No email or SMS, except critical alerts." checked={g.quietOn} onChange={set("quietOn")} />
      <p className="muted small">Email and SMS are not sent yet. These choices are saved for when they are.</p>
      {err && <p className="error" role="alert">{err}</p>}
      <SaveBar d={d} disabled={!!err} />
    </Panel>
  );
}

const TYPES = ["message", "alert", "settings", "team", "security", "export"];
const PAGE = 12;
function Audit() {
  const { audit, now } = useStore();
  const [f, setF] = useState({ type: "", actor: "", q: "", range: "" });
  const [page, setPage] = useState(0);
  const set = (k) => (v) => { setF({ ...f, [k]: v }); setPage(0); };
  const actors = [...new Set(audit.map((a) => a.actor))];
  const rows = useMemo(() => audit.filter((a) => (!f.type || a.type === f.type) && (!f.actor || a.actor === f.actor) && (!f.range || now - a.at.getTime() <= Number(f.range) * 86400000) && (!f.q || `${a.action} ${a.detail} ${a.actor}`.toLowerCase().includes(f.q.toLowerCase()))), [audit, f, now]);
  const pages = Math.max(1, Math.ceil(rows.length / PAGE)), p = Math.min(page, pages - 1);
  const exp = () => { const esc = (v) => `"${String(v).replace(/"/g, '""')}"`; download("sajilosupport-audit-log.csv", ["id,time,actor,type,action,detail", ...rows.map((a) => [a.id, a.at.toISOString(), a.actor, a.type, a.action, a.detail].map(esc).join(","))].join("\n")); };
  return (
    <Panel eyebrow="AUDIT TRAIL" title="Who changed what" right={<Btn sm icon="download" onClick={exp}>Export ({rows.length})</Btn>}>
      <div className="filters">
        <div className="field grow"><label htmlFor="aq">Search</label><input id="aq" value={f.q} onChange={(e) => set("q")(e.target.value)} placeholder="Action, detail or person" /></div>
        <Select label="Type" value={f.type} onChange={set("type")} all="All" options={TYPES} />
        <Select label="Person" value={f.actor} onChange={set("actor")} all="Everyone" options={actors} />
        <Select label="When" value={f.range} onChange={set("range")} all="Any time" options={[["1", "Last 24 hours"], ["7", "Last 7 days"], ["30", "Last 30 days"]]} />
      </div>
      <div className="table-wrap"><table className="table"><thead><tr><th>TIME</th><th>PERSON</th><th>TYPE</th><th>ACTION</th><th>DETAIL</th></tr></thead><tbody>
        {rows.slice(p * PAGE, p * PAGE + PAGE).map((a) => <tr key={a.id}><td className="nowrap mono-cell">{fmtTime(a.at)}</td><td>{a.actor}</td><td><Pill kind={a.type === "security" ? "critical" : a.type === "settings" || a.type === "team" ? "warning" : "neutral"}>{a.type}</Pill></td><td>{a.action}</td><td className="muted">{a.detail}</td></tr>)}
        {rows.length === 0 && <tr><td colSpan={5} className="muted center">No entries match these filters.</td></tr>}
      </tbody></table></div>
      <div className="pager"><span className="muted small">{rows.length ? `${p * PAGE + 1} to ${Math.min(rows.length, p * PAGE + PAGE)} of ${rows.length}` : "0 entries"}</span><Btn sm disabled={p === 0} onClick={() => setPage(p - 1)}>Previous</Btn><Btn sm disabled={p >= pages - 1} onClick={() => setPage(p + 1)}>Next</Btn></div>
    </Panel>
  );
}
