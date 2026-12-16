// The Settings screens that talk to the real backend: connected sources, team and privacy, the audit trail.
// (Demo mode keeps the simulated versions in Settings.jsx.)
import { useCallback, useEffect, useMemo, useState } from "react";
import { useSearchParams } from "react-router-dom";
import Icon from "../components/Icon.jsx";
import Pipeline, { MESSAGE_IN, REPLY_OUT } from "../components/Pipeline.jsx";
import { Btn, Panel, Pill, Select } from "../components/ui.jsx";
import { ROLES } from "../data/seed.js";
import { setTeamNames, toAudit, toSource } from "../lib/adapt.js";
import { download, fmtTime } from "../lib/analytics.js";
import { api } from "../lib/api.js";
import { useStore } from "../store.jsx";
import ConnectModal from "./Channels.jsx";

const EMAIL = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;

function ReadOnly({ what }) {
  return <p className="muted small" role="note"><Icon name="lock" size={12} /> {what}</p>;
}

/* ---------------------------------------------------------------- sources */
export function SourcesLive() {
  const { settings, setSettingsLocal, toast, can } = useStore();
  const [, setParams] = useSearchParams();
  const [info, setInfo] = useState(null);
  const [connecting, setConnecting] = useState(null); // null, true, or a source being reconnected
  const [text, setText] = useState("order aayena 6 din vaisakyo");
  const [result, setResult] = useState(null);
  const [busy, setBusy] = useState(false);
  const [copied, setCopied] = useState("");
  const src = settings.sources;
  const active = src.filter((s) => s.status === "Connected").length;

  const load = useCallback(async () => {
    try { const r = await api.get("/sources"); setSettingsLocal((s) => ({ ...s, sources: r.sources.map(toSource) })); setInfo(r); }
    catch (e) { toast(e.message); }
  }, [setSettingsLocal, toast]);
  useEffect(() => { load(); }, [load]);

  const setStatus = async (s, status) => {
    try { await api.patch(`/sources/${s.id}`, { status }); await load(); toast(status === "Paused" ? `${s.name} paused. New messages from it are ignored.` : `${s.name} is on again.`); }
    catch (e) { toast(e.message); }
  };
  const remove = async (s) => {
    if (!window.confirm(`Remove ${s.name}? New messages from it stop arriving. Conversations you already have stay.`)) return;
    try { await api.del(`/sources/${s.id}`); await load(); toast(`${s.name} removed.`); } catch (e) { toast(e.message); }
  };
  const test = async () => {
    setBusy(true);
    try { setResult({ ok: true, ...(await api.post("/inbox/preview", { text })) }); } catch (e) { setResult({ ok: false, error: e.message }); }
    setBusy(false);
  };
  const copy = async (k, v) => { try { await navigator.clipboard.writeText(v); setCopied(k); setTimeout(() => setCopied(""), 2000); } catch { toast("Copy failed. Select the address and copy it."); } };

  return (
    <>
      <div className="row-2 even">
        <Panel eyebrow="CONNECTED APPS" title={`${active} of ${src.length} active`}>
          {src.length === 0 && <p className="muted small">Nothing is connected yet. Connect WhatsApp, a Facebook Page or Instagram, or use the Enterprise API tab if you are a larger company with your own system.</p>}
          <ul className="sources">
            {src.map((s) => (
              <li key={s.id}>
                <span className="src-icon"><Icon name={s.kind} size={16} /></span>
                <span className="src-body"><b>{s.name}</b><small>{s.statusDetail || s.detail}</small></span>
                <span className={`st ${s.status === "Connected" ? "st-good" : s.status === "Paused" ? "st-mute" : "st-warn"}`}><span className="pdot" />{s.status}</span>
                {can.admin && (
                  <span className="src-actions">
                    {s.status === "Connected" ? <Btn sm onClick={() => setStatus(s, "Paused")}>Pause</Btn> : s.status === "Paused" ? <Btn sm kind="primary" onClick={() => setStatus(s, "Connected")}>Resume</Btn> : <Btn sm kind="primary" onClick={() => setConnecting(s)}>Reconnect</Btn>}
                    <button type="button" className="icon-btn" aria-label={`Remove ${s.name}`} title="Remove" onClick={() => remove(s)}><Icon name="trash" size={16} /></button>
                  </span>
                )}
              </li>
            ))}
          </ul>
          {can.admin ? <Btn icon="plus" className="full" onClick={() => setConnecting(true)}>Connect a source</Btn> : <ReadOnly what="Only Admins can connect or change sources." />}
          {connecting && <ConnectModal reconnect={connecting === true ? undefined : connecting} onClose={() => { setConnecting(null); load(); }} onEnterprise={() => { setConnecting(null); setParams({ tab: "enterprise" }); }} />}
        </Panel>

        <Panel eyebrow="TRY THE CLASSIFIER" title="What would we decide?">
          <p className="muted small">Type a customer message. You see the category, urgency and team your settings would give it. Nothing is saved.</p>
          <label className="sr" htmlFor="try-text">Customer message</label>
          <textarea id="try-text" rows={3} value={text} onChange={(e) => setText(e.target.value)} />
          <Btn kind="primary" icon="play" className="full" onClick={test} disabled={busy || !text.trim() || !can.work}>{busy ? "Checking..." : "Check this message"}</Btn>
          {result && (result.ok
            ? <div className="result ok" role="status"><p className="eyebrow">RESULT</p><p><b>{result.category}</b> · urgency <b>{result.urgency}</b> · team {result.team}</p><p className="muted small">Confidence {Number(result.confidence).toFixed(2)}{result.safetyOverride ? ` · safety override${result.keyword ? ` (matched "${result.keyword}")` : ""}: fraud words are always Critical` : ""}{result.cluster ? ` · issue: ${result.cluster}` : ""}</p></div>
            : <div className="result bad" role="alert"><p className="eyebrow">COULD NOT CHECK</p><p>{result.error}</p></div>)}
          <hr />
          <p className="eyebrow">WEBHOOK ADDRESSES FOR THE META DASHBOARD</p>
          {info && !info.metaConfigured && <p className="error" role="alert">This server has no Meta app set up (META_APP_SECRET is empty), so Meta messages cannot arrive yet. See backend/docs/CHANNELS.md.</p>}
          {info && !info.secretsConfigured && <p className="error" role="alert">SECRET_KEY is not set on the server, so connections cannot be saved yet.</p>}
          {info && Object.entries(info.webhooks).filter(([k]) => k !== "tiktok").map(([k, url]) => (
            <div key={k}><label className="field" htmlFor={`wh-${k}`}>{k[0].toUpperCase() + k.slice(1)}</label><div className="copy-row"><input id={`wh-${k}`} readOnly value={url} /><Btn onClick={() => copy(k, url)}>{copied === k ? "Copied" : "Copy"}</Btn></div></div>
          ))}
          {info && <p className="muted small">The verify token is the value of META_VERIFY_TOKEN on your server.</p>}
        </Panel>
      </div>
      <Panel eyebrow="HOW MESSAGES REACH SAJILOSUPPORT" title="WhatsApp, Messenger, Instagram and TikTok">
        <p className="muted small">Your website does not call these apps. They call your server, every time a customer writes. The app you are looking at is the control panel that sets that up and shows what arrives.</p>
        <p className="pipe-sub">A customer writes</p>
        <Pipeline label="Message in" nodes={MESSAGE_IN} />
        <p className="pipe-sub">An agent replies</p>
        <Pipeline label="Reply out" nodes={REPLY_OUT} />
        <div className="pipe-legend"><span><i className="l-plat" /> Runs at Meta or TikTok</span><span><i className="l-us" /> Runs on your server</span><span><i /> Runs in this app or at the customer</span></div>
      </Panel>
    </>
  );
}

/* ----------------------------------------------------------- team + privacy */
export function AccessLive() {
  const { settings, setSettingsLocal, saveSettings, toast, can, addAudit } = useStore();
  const team = settings.team;
  const [inv, setInv] = useState({ email: "", role: "Agent" });
  const [msg, setMsg] = useState("");
  const [busy, setBusy] = useState(false);
  const [confirm, setConfirm] = useState("");
  const [p, setP] = useState(settings.privacy);
  const dirty = JSON.stringify(p) !== JSON.stringify(settings.privacy);
  const admins = team.filter((u) => u.role === "Admin" && u.status === "Active").length;

  const reloadTeam = async () => {
    const t = await api.get("/team");
    const all = [...t.members, ...t.invites];
    setSettingsLocal((s) => ({ ...s, team: all }));
    setTeamNames(all);
  };
  const run = async (fn, ok) => { setBusy(true); setMsg(""); try { await fn(); await reloadTeam(); setMsg(ok); } catch (e) { setMsg(e.message); } setBusy(false); };

  const invite = (e) => {
    e.preventDefault();
    if (!EMAIL.test(inv.email)) return setMsg("Enter a valid email address.");
    run(async () => { await api.post("/team/invites", { email: inv.email, role: inv.role }); setInv({ email: "", role: "Agent" }); },
      "Invite saved. We do not send an email yet: ask them to sign up with this address and they join your workspace automatically.");
  };
  const role = (u, r) => run(() => api.patch(`/team/members/${u.id}`, { role: r }), `${u.name} is now ${r}.`);
  const remove = (u) => {
    if (!window.confirm(u.status === "Invited" ? `Cancel the invite for ${u.email}?` : `Remove ${u.name} from the workspace? Conversations assigned to them become unassigned.`)) return;
    run(() => (u.status === "Invited" ? api.del(`/team/invites/${u.id}`) : api.del(`/team/members/${u.id}`)), u.status === "Invited" ? "Invite cancelled." : `${u.name} removed.`);
  };

  const exportAll = async () => {
    try {
      const r = await api.get("/inbox/messages", { days: 90, limit: 5000 });
      const esc = (v) => `"${String(v ?? "").replace(/"/g, '""')}"`;
      download("sajilosupport-conversations.csv", ["id,received,channel,category,urgency,status,text", ...r.messages.map((m) => [m.id, m.createdAt, m.channel, m.category, m.urgency, m.status, m.text].map(esc).join(","))].join("\n"));
      addAudit("export", "Exported conversations CSV", `${r.messages.length} rows${r.truncated ? " (truncated)" : ""}`);
    } catch (e) { toast(e.message); }
  };
  const wipe = async () => {
    try { await api.del("/workspace/data", { confirm: "DELETE" }); toast("All conversations deleted."); setTimeout(() => window.location.reload(), 900); }
    catch (e) { toast(e.message); }
  };

  return (
    <>
      <Panel eyebrow="ACCESS" title={`${team.length} team members`}>
        <div className="table-wrap"><table className="table"><thead><tr><th>NAME</th><th>EMAIL</th><th>ROLE</th><th>STATUS</th><th /></tr></thead><tbody>
          {team.map((u) => (
            <tr key={u.id}><td>{u.name}</td><td>{u.email}</td>
              <td>{can.admin && u.status === "Active" ? <><label className="sr" htmlFor={`r-${u.id}`}>Role for {u.name}</label><select id={`r-${u.id}`} value={u.role} disabled={busy} onChange={(e) => role(u, e.target.value)}>{ROLES.map((r) => <option key={r}>{r}</option>)}</select></> : u.role}</td>
              <td><Pill kind={u.status === "Active" ? "success" : "warning"}>{u.status}</Pill></td>
              <td className="num">{can.admin && !(u.role === "Admin" && u.status === "Active" && admins <= 1) && <Btn sm disabled={busy} onClick={() => remove(u)}>{u.status === "Invited" ? "Cancel invite" : "Remove"}</Btn>}</td></tr>
          ))}
        </tbody></table></div>
        {can.admin ? (
          <form className="invite" onSubmit={invite} noValidate>
            <div className="field grow"><label htmlFor="inv">Invite by email</label><input id="inv" type="email" value={inv.email} onChange={(e) => setInv({ ...inv, email: e.target.value })} placeholder="name@company.com" /></div>
            <Select label="Role" value={inv.role} onChange={(v) => setInv({ ...inv, role: v })} options={ROLES} />
            <Btn kind="primary" type="submit" disabled={busy}>Save invite</Btn>
          </form>
        ) : <ReadOnly what="Only Admins can invite people or change roles." />}
        {msg && <p className="muted small" role="status">{msg}</p>}
        <dl className="roles"><div><dt>Admin</dt><dd>Everything, including settings and team.</dd></div><div><dt>Manager</dt><dd>Assign work, edit alert rules, see the audit trail.</dd></div><div><dt>Agent</dt><dd>Reply to and label conversations.</dd></div><div><dt>Viewer</dt><dd>Read only.</dd></div></dl>
      </Panel>
      <Panel eyebrow="RETENTION & PRIVACY" title="Data handling">
        <Select label="Keep conversations for" value={p.retentionDays} onChange={(v) => setP({ ...p, retentionDays: v })} options={[["90", "90 days"], ["180", "180 days"], ["365", "1 year"], ["730", "2 years"]]} />
        <label className="toggle-row"><span><b>Hide customer phone numbers</b><span className="muted small"> Shows only a masked number in Live Inbox.</span></span><input type="checkbox" role="switch" checked={p.maskPhone} onChange={(e) => setP({ ...p, maskPhone: e.target.checked })} /></label>
        <label className="toggle-row"><span><b>Use agent corrections to improve labelling</b><span className="muted small"> Corrected labels can be exported as training data.</span></span><input type="checkbox" role="switch" checked={p.useCorrections} onChange={(e) => setP({ ...p, useCorrections: e.target.checked })} /></label>
        <div className="savebar"><span className="muted small" aria-live="polite">{dirty ? "You have unsaved changes." : "All changes saved."}</span><Btn disabled={!dirty} onClick={() => setP(settings.privacy)}>Discard</Btn><Btn kind="primary" disabled={!dirty || !can.admin} onClick={() => saveSettings("privacy", p, "Privacy settings changed")}>Save changes</Btn></div>
        <p className="muted small">Conversations older than the period are deleted by a scheduled job on your server (<code>python -m scripts.purge_expired</code>). It does not run by itself until you schedule it.</p>
        <hr />
        <Btn icon="download" onClick={exportAll}>Export conversations (last 90 days)</Btn>
        {can.admin ? (
          <div className="danger-zone"><p><b>Delete all conversations.</b> This permanently removes every conversation with its replies and notes, and the alert history. Settings, team and connections stay. It cannot be undone.</p>
            <div className="inline-field"><label className="sr" htmlFor="del">Type DELETE to confirm</label><input id="del" placeholder="Type DELETE to confirm" value={confirm} onChange={(e) => setConfirm(e.target.value)} /><Btn kind="danger" disabled={confirm !== "DELETE"} onClick={wipe}>Delete all conversations</Btn></div></div>
        ) : <ReadOnly what="Only Admins can delete data." />}
      </Panel>
    </>
  );
}

/* ------------------------------------------------------------------- audit */
const TYPES = ["message", "alert", "settings", "team", "security", "export"];
const PAGE = 12;
export function AuditLive() {
  const { can, settings } = useStore();
  const [f, setF] = useState({ type: "", actor: "", q: "", range: "" });
  const [page, setPage] = useState(0);
  const [data, setData] = useState({ entries: [], total: 0 });
  const [err, setErr] = useState("");
  const set = (k) => (v) => { setF((x) => ({ ...x, [k]: v })); setPage(0); };
  const actors = useMemo(() => [...new Set([...settings.team.filter((u) => u.status === "Active").map((u) => u.name), "System"])], [settings.team]);
  const query = useMemo(() => ({ type: f.type, actor: f.actor, q: f.q, since_days: f.range }), [f]);

  useEffect(() => {
    if (!can.manage) return undefined;
    let stop = false;
    const t = setTimeout(async () => {
      try { const r = await api.get("/audit", { ...query, limit: PAGE, offset: page * PAGE }); if (!stop) { setData({ entries: r.entries.map(toAudit), total: r.total }); setErr(""); } }
      catch (e) { if (!stop) setErr(e.message); }
    }, f.q ? 300 : 0); // wait while someone is typing in the search box
    return () => { stop = true; clearTimeout(t); };
  }, [query, page, can.manage, f.q]);

  if (!can.manage) return <Panel eyebrow="AUDIT TRAIL" title="Who changed what"><ReadOnly what="Only Managers and Admins can see the audit trail." /></Panel>;
  const pages = Math.max(1, Math.ceil(data.total / PAGE));
  const exp = async () => {
    try {
      const r = await api.get("/audit", { ...query, limit: 500 });
      const esc = (v) => `"${String(v).replace(/"/g, '""')}"`;
      download("sajilosupport-audit-log.csv", ["id,time,actor,type,action,detail", ...r.entries.map((a) => [a.id, a.at, a.actor, a.type, a.action, a.detail].map(esc).join(","))].join("\n"));
    } catch (e) { setErr(e.message); }
  };
  return (
    <Panel eyebrow="AUDIT TRAIL" title="Who changed what" right={<Btn sm icon="download" onClick={exp}>Export ({Math.min(data.total, 500)})</Btn>}>
      <div className="filters">
        <div className="field grow"><label htmlFor="aq">Search</label><input id="aq" value={f.q} onChange={(e) => set("q")(e.target.value)} placeholder="Action, detail or person" /></div>
        <Select label="Type" value={f.type} onChange={set("type")} all="All" options={TYPES} />
        <Select label="Person" value={f.actor} onChange={set("actor")} all="Everyone" options={actors} />
        <Select label="When" value={f.range} onChange={set("range")} all="Any time" options={[["1", "Last 24 hours"], ["7", "Last 7 days"], ["30", "Last 30 days"]]} />
      </div>
      {err && <p className="error" role="alert">{err}</p>}
      <div className="table-wrap"><table className="table"><thead><tr><th>TIME</th><th>PERSON</th><th>TYPE</th><th>ACTION</th><th>DETAIL</th></tr></thead><tbody>
        {data.entries.map((a) => <tr key={a.id}><td className="nowrap mono-cell">{fmtTime(a.at)}</td><td>{a.actor}</td><td><Pill kind={a.type === "security" ? "critical" : a.type === "settings" || a.type === "team" ? "warning" : "neutral"}>{a.type}</Pill></td><td>{a.action}</td><td className="muted">{a.detail}</td></tr>)}
        {data.entries.length === 0 && <tr><td colSpan={5} className="muted center">No entries match these filters.</td></tr>}
      </tbody></table></div>
      <div className="pager"><span className="muted small">{data.total ? `${page * PAGE + 1} to ${Math.min(data.total, page * PAGE + PAGE)} of ${data.total}` : "0 entries"}</span><Btn sm disabled={page === 0} onClick={() => setPage(page - 1)}>Previous</Btn><Btn sm disabled={page >= pages - 1} onClick={() => setPage(page + 1)}>Next</Btn></div>
    </Panel>
  );
}
