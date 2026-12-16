import { useEffect, useMemo, useState } from "react";
import Icon from "../components/Icon.jsx";
import { Btn, Chips, Modal, Pill, Progress } from "../components/ui.jsx";
import { useStore } from "../store.jsx";
import { API_BASE, CHANNEL_DEFS, DEMO_APP_SECRET, DEMO_VERIFY_TOKEN } from "../data/channels.js";
import { buildPlatformPayload, normalizePlatformPayload } from "../lib/channelSim.js";
import { canSign, metaSignature } from "../lib/signing.js";
import { classifyWithSafety } from "../data/demo.js";
import { Link } from "react-router-dom";
import { api } from "../lib/api.js";
import { toSource } from "../lib/adapt.js";

const META_STEPS = ["Before you start", "Log in with Meta", "Choose the account", "Turn on delivery", "Send a test message"];
const TILE = (c) => <span className={`chan-ico tone-${c.tone}`}><Icon name={c.icon} size={20} /></span>;
const pretty = (o) => JSON.stringify(o, null, 2);
const wait = (ms) => new Promise((r) => setTimeout(r, ms));

function Catalog({ connectedIds, onPick, onEnterprise }) {
  return (
    <>
      <p className="muted">Choose where your customers write to you. Each one opens a short guided setup. Nothing is sent to anyone until you finish.</p>
      <div className="chan-cards">
        {CHANNEL_DEFS.map((c) => (
          <button key={c.id} type="button" className="chan-card" onClick={() => onPick(c.id)}>
            {TILE(c)}
            <span className="chan-main"><b>{c.name}</b><small>{c.gets}</small></span>
            <span className="chan-tags"><Pill kind={c.access.pill}>{c.access.label}</Pill>{connectedIds.has(c.id) && <Pill kind="success" dot>Connected</Pill>}</span>
          </button>
        ))}
      </div>
      <div className="callout lead-in"><Icon name="server" size={18} /><p><b>A large company, or your own system?</b> It does not log in with Facebook. It sends signed requests from its own servers.</p><button type="button" className="link-btn" onClick={onEnterprise}>Open Enterprise API <Icon name="arrow" size={14} /></button></div>
    </>
  );
}

function Before({ def }) {
  return (
    <>
      <h3>You need</h3>
      <ul className="ticks small-ticks">{def.you.map((t) => <li key={t}><Icon name="check" size={16} />{t}</li>)}</ul>
      <div className="callout lead-in"><Icon name="clock" size={18} /><p><b>Reply rule.</b> {def.rule}</p></div>
      <details className="behind"><summary><Icon name="chevR" size={14} /> Behind the scenes: what SajiloSupport must get approved by Meta (one time, not you)</summary>
        <ul className="plain-list">{def.us.map((t) => <li key={t}>{t}</li>)}</ul></details>
    </>
  );
}

function Login({ def, state, set }) {
  const go = async () => { set({ logging: true }); await wait(700); set({ logging: false, loggedIn: true }); };
  return (
    <>
      <p>This opens Meta's own login window. SajiloSupport never sees your password. Meta hands our server a one-time code, our server swaps it for an access token, and the token is stored encrypted. The browser never holds a token.</p>
      {state.loggedIn ? (
        <div className="result ok" role="status"><p className="eyebrow">LOGGED IN WITH META (DEMO)</p><p>Permissions granted:</p><p className="scopes">{def.scopes.map((s) => <code key={s}>{s}</code>)}</p></div>
      ) : <Btn kind="primary" icon="key" onClick={go} disabled={state.logging}>{state.logging ? "Waiting for Meta..." : "Continue with Meta"}</Btn>}
      <p className="note-inline">Demo only. In production this button opens Meta's Embedded Signup (WhatsApp) or Facebook Login for Business (Pages and Instagram). See docs/CHANNELS.md.</p>
    </>
  );
}

function Asset({ def, state, set }) {
  return (
    <>
      <p className="muted">{def.assetLabel}. These are demo accounts.</p>
      <div className="recipients picker">{def.assets.map((a) => (
        <label key={a.id}><input type="radio" name="asset" checked={state.asset === a.id} onChange={() => set({ asset: a.id })} /><span className="r-name">{a.name}</span><span className="muted small">{a.sub}</span></label>
      ))}</div>
    </>
  );
}

function Delivery({ def, state, set }) {
  const url = `${API_BASE}${def.path}`;
  const challenge = "1158201444";
  const run = async () => { set({ running: true }); await wait(900); set({ running: false, verified: true }); };
  return (
    <>
      <p>Platforms do not wait for us to ask. They push each new message to a web address. Two things must happen first, and the server does both.</p>
      <ol className="rows-num">
        <li><b>We tell {def.short === "WhatsApp" ? "Meta" : "Meta"} to send these events:</b> {def.fields.map((f) => <code key={f}>{f}</code>)}{state.verified && <Icon name="check" size={14} />}</li>
        <li><b>Meta checks that the address is ours.</b> It sends a GET with a challenge number, and we must answer 200 with the same number.{state.verified && <Icon name="check" size={14} />}</li>
      </ol>
      <pre className="code-block" aria-label="Verification handshake">{`GET ${url}
    ?hub.mode=subscribe
    &hub.verify_token=${DEMO_VERIFY_TOKEN}
    &hub.challenge=${challenge}

${state.verified ? `HTTP 200\n${challenge}` : "(waiting)"}`}</pre>
      {state.verified ? <div className="callout ok"><Icon name="check" size={16} /><p>Meta accepted the callback. New messages will now arrive at <code>{def.path}</code>.</p></div>
        : <Btn kind="primary" icon="play" onClick={run} disabled={state.running}>{state.running ? "Checking..." : "Run setup"}</Btn>}
      <p className="note-inline">If you set this up by hand in the Meta App Dashboard, paste the callback URL and the verify token there instead.</p>
    </>
  );
}

function Test({ def, state, set, onInbox }) {
  const kinds = def.kinds;
  const kind = kinds.includes(state.kind) ? state.kind : kinds[0];
  const text = state.text ?? def.sample[kind];
  const ids = { accountId: state.asset };
  const run = async () => {
    const payload = buildPlatformPayload(def.simChannel, kind, text, ids);
    const raw = JSON.stringify(payload);
    const sig = canSign() ? await metaSignature(DEMO_APP_SECRET, raw) : "(this browser blocks crypto on http; use https or localhost)";
    const [msg] = normalizePlatformPayload(payload);
    set({ sim: { payload, sig, msg, result: classifyWithSafety(msg.text) }, sent: false });
  };
  const { sim } = state;
  return (
    <>
      <p>Pretend a customer writes to you. You will see what the platform sends, what the gateway makes of it, and how it is labelled.</p>
      {kinds.length > 1 && <Chips label="Message type" value={kind} onChange={(k) => set({ kind: k, text: def.sample[k], sim: null })} options={[["dm", "Direct message"], ["comment", "Comment"]]} />}
      <div className="field"><label htmlFor="tm">Customer writes</label><input id="tm" value={text} onChange={(e) => set({ text: e.target.value, sim: null })} /></div>
      <Btn kind="primary" icon="play" onClick={run} disabled={!text.trim()}>Send test message</Btn>
      {sim && (
        <div className="sim">
          <div><p className="eyebrow">1 · WHAT THE PLATFORM SENDS</p><pre className="code-block"><span className="hdr">X-Hub-Signature-256: {sim.sig.slice(0, 31)}{sim.sig.length > 31 ? "..." : ""}</span>{"\n\n"}{pretty(sim.payload)}</pre></div>
          <div><p className="eyebrow">2 · WHAT THE GATEWAY MAKES OF IT</p><pre className="code-block">{pretty(sim.msg)}</pre></div>
          <div className="result ok" role="status"><p className="eyebrow">3 · LABEL</p><p><b>{sim.result.category}</b> · urgency <b>{sim.result.urgency}</b> · team {sim.result.team}</p><p className="muted small">Confidence {sim.result.confidence.toFixed(2)} · {sim.result.override ? "Safety override: fraud words are always Critical, whatever the model says." : "demo keyword classifier. Your real model replaces it."}</p></div>
          <Btn icon="inbox" disabled={state.sent} onClick={() => { const m = onInbox(sim.msg); set({ sent: m.id }); }}>{state.sent ? `Added as ${state.sent}` : "Add to Live Inbox"}</Btn>
          {state.sent && <Link className="link-btn" to={`/app/live-inbox?id=${state.sent}`}>Open it <Icon name="arrow" size={14} /></Link>}
        </div>
      )}
    </>
  );
}

function TikTok() {
  return (
    <>
      <div className="callout warn"><Icon name="alert" size={16} /><p><b>TikTok does not give this to everyone.</b> It has a Business Messaging API for approved business accounts, and what is available depends on country and account type. We could not confirm it is open for Nepal. Apply and find out; do not wait on it.</p></div>
      <h3>How to apply</h3>
      <ol className="rows-num"><li>Create a TikTok for Developers account and register an app.</li><li>Request the Business Messaging scopes and complete app review. Expect to show a working app and demo accounts. TikTok gives no guaranteed review time.</li><li>Each business account must also authorize the app. An approved scope alone gives no access to their messages.</li></ol>
      <h3>While you wait</h3>
      <p>Put a WhatsApp or Messenger link in your TikTok bio and video captions, so the conversation moves to a channel that already works here. Tools that read TikTok messages without the official API break TikTok's rules and can get your account limited, so SajiloSupport does not use them.</p>
    </>
  );
}

function Daraz({ onEnterprise }) {
  return (
    <>
      <p>Daraz runs on the same kind of open platform as Lazada. In that model, a software company registers an app, the seller is added to an approved list, and chat events arrive on a push URL that the app owner sets. Other support tools connect Lazada chat that way.</p>
      <div className="callout warn"><Icon name="alert" size={16} /><p><b>Not confirmed for Daraz Nepal.</b> We could not find a public page showing that Daraz's chat API is open to outside apps. Ask your Daraz account manager before building on it.</p></div>
      <h3>Two ways forward</h3>
      <ul className="plain-list"><li><b>As a seller.</b> Ask Daraz for chat API access for your seller account. If they say yes, it plugs into the same gateway as the others.</li><li><b>As Daraz itself, or a large partner.</b> Their own team sends messages to us with signed requests. No Daraz permission is needed beyond their own sign-off.</li></ul>
      <Btn kind="primary" icon="server" onClick={onEnterprise}>Open Enterprise API</Btn>
    </>
  );
}

function DemoConnect({ onClose, onEnterprise }) {
  const { settings, saveSettings, ingestMessage } = useStore();
  const [view, setView] = useState("catalog");
  const [step, setStep] = useState(0);
  const [st, setSt] = useState({ asset: "" });
  const set = (p) => setSt((s) => ({ ...s, ...p }));
  const def = CHANNEL_DEFS.find((c) => c.id === view);
  const connectedIds = useMemo(() => new Set(settings.sources.map((s) => s.channel).filter(Boolean)), [settings.sources]);
  useEffect(() => { if (def?.assets?.length === 1 && !st.asset) set({ asset: def.assets[0].id }); }, [def]); // eslint-disable-line

  const pick = (id) => { setView(id); setStep(0); setSt({ asset: "" }); };
  const back = () => (step === 0 || def?.kind === "daraz" ? setView("catalog") : setStep(step - 1));
  const finish = () => {
    const asset = def.assets.find((a) => a.id === st.asset);
    const pending = def.kind === "tiktok";
    const src = { id: `s${Date.now()}`, name: def.sourceName, kind: def.icon, channel: def.id, removable: true, status: pending ? "Pending approval" : "Connected",
      detail: pending ? "Waiting for TikTok to review your application" : `${asset.name} · waiting for the first message` };
    saveSettings("sources", [...settings.sources, src], `${pending ? "Requested" : "Connected"} ${def.name}`, pending ? "Request noted. We show it as pending until TikTok approves." : `${def.short} connected.`);
    onClose();
  };

  const last = def?.kind === "meta" ? step === 4 : def?.kind === "tiktok";
  const canNext = def?.kind !== "meta" ? true : [true, st.loggedIn, !!st.asset, st.verified, true][step];
  const total = def?.kind === "meta" ? 5 : 1;
  const footer = view === "catalog" ? <Btn onClick={onClose}>Close</Btn> : (
    <>
      <Btn onClick={back}>Back</Btn>
      {def.kind === "daraz" ? <Btn onClick={onClose}>Close</Btn>
        : last ? <Btn kind="primary" onClick={finish} disabled={def.kind === "meta" && !st.asset}>{def.kind === "tiktok" ? "Note my request" : `Connect ${def.short}`}</Btn>
        : <Btn kind="primary" disabled={!canNext} onClick={() => setStep(step + 1)}>Next</Btn>}
    </>
  );

  return (
    <Modal wide title={view === "catalog" ? "Connect a source" : `Connect ${def.name}`} onClose={onClose} footer={footer}>
      {view === "catalog" && <Catalog connectedIds={connectedIds} onPick={pick} onEnterprise={onEnterprise} />}
      {def && (
        <>
          <div className="wiz-head">{TILE(def)}<div><p className="eyebrow">{def.kind === "meta" ? `STEP ${step + 1} OF ${total}` : "GUIDE"}</p><h3>{def.kind === "meta" ? META_STEPS[step] : def.name}</h3></div></div>
          {def.kind === "meta" && <Progress value={step + 1} max={total} label="Setup progress" />}
          {def.kind === "meta" && step === 0 && <Before def={def} />}
          {def.kind === "meta" && step === 1 && <Login def={def} state={st} set={set} />}
          {def.kind === "meta" && step === 2 && <Asset def={def} state={st} set={set} />}
          {def.kind === "meta" && step === 3 && <Delivery def={def} state={st} set={set} />}
          {def.kind === "meta" && step === 4 && <Test def={def} state={st} set={set} onInbox={ingestMessage} />}
          {def.kind === "tiktok" && <TikTok />}
          {def.kind === "daraz" && <Daraz onEnterprise={() => { onClose(); onEnterprise(); }} />}
        </>
      )}
    </Modal>
  );
}

/* ---------- real mode: connect with an access token from the Meta developer dashboard ---------- */
const API_CHANNEL = { whatsapp: "whatsapp", facebook: "facebook_page", instagram: "instagram" };
const DEF_OF = { whatsapp: "whatsapp", facebook_page: "facebook", instagram: "instagram" };
const ID_LABEL = { whatsapp: "WhatsApp phone number ID", facebook: "Facebook Page ID", instagram: "Instagram business account ID" };
const ID_HELP = {
  whatsapp: "Meta for Developers > your app > WhatsApp > API setup > Phone number ID. It is a long number, not the phone number itself.",
  facebook: "Meta Business Suite > Settings > Page details, or the Page's About section.",
  instagram: "The Instagram business account linked to your Page. In Graph API Explorer: GET /me/accounts?fields=instagram_business_account.",
};

function ConnectLive({ onClose, onEnterprise, reconnect }) {
  const { settings, setSettingsLocal } = useStore();
  const [view, setView] = useState(reconnect ? DEF_OF[reconnect.channel] : "catalog");
  const [step, setStep] = useState(reconnect ? 1 : 0);
  const [f, setF] = useState({ name: reconnect?.name || "", accountId: reconnect?.accountId || "", token: "", waba: "", pin: "" });
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState("");
  const [done, setDone] = useState(null);
  const set = (k) => (e) => setF((x) => ({ ...x, [k]: e.target.value }));
  const def = CHANNEL_DEFS.find((c) => c.id === view);
  const connectedIds = useMemo(() => new Set(settings.sources.map((x) => DEF_OF[x.channel]).filter(Boolean)), [settings.sources]);
  const pick = (id) => { const d = CHANNEL_DEFS.find((c) => c.id === id); setView(id); setStep(0); setErr(""); setF({ name: d.sourceName, accountId: "", token: "", waba: "", pin: "" }); };
  const back = () => (done ? onClose() : step === 0 || def?.kind !== "meta" ? setView("catalog") : setStep(step - 1));

  const submit = async () => {
    if (!f.accountId.trim() || !f.token.trim()) return setErr(`Fill in the ${ID_LABEL[def.id].toLowerCase()} and the access token.`);
    setBusy(true); setErr("");
    try {
      const body = { channel: API_CHANNEL[def.id], name: f.name.trim() || def.sourceName, account_id: f.accountId.trim(), token: f.token.trim() };
      if (def.id === "whatsapp") { if (f.waba.trim()) body.waba_id = f.waba.trim(); if (f.pin.trim()) body.pin = f.pin.trim(); }
      const r = await api.post("/sources/meta", body);
      const list = await api.get("/sources");
      setSettingsLocal((x) => ({ ...x, sources: list.sources.map(toSource) }));
      setDone(r);
    } catch (e) { setErr(e.message); } finally { setBusy(false); }
  };

  const footer = view === "catalog" || done ? <Btn onClick={onClose}>{done ? "Done" : "Close"}</Btn> : (
    <>
      <Btn onClick={back}>Back</Btn>
      {def.kind === "meta" && (step === 0 ? <Btn kind="primary" onClick={() => setStep(1)}>Next</Btn> : <Btn kind="primary" onClick={submit} disabled={busy}>{busy ? "Checking with Meta..." : reconnect ? "Reconnect" : `Connect ${def.short}`}</Btn>)}
      {def.kind !== "meta" && <Btn onClick={onClose}>Close</Btn>}
    </>
  );

  return (
    <Modal wide title={view === "catalog" ? "Connect a source" : reconnect ? `Reconnect ${reconnect.name}` : `Connect ${def.name}`} onClose={onClose} footer={footer}>
      {view === "catalog" && <Catalog connectedIds={connectedIds} onPick={pick} onEnterprise={onEnterprise} />}
      {def && (
        <>
          <div className="wiz-head">{TILE(def)}<div><p className="eyebrow">{def.kind === "meta" ? `STEP ${done ? 2 : step + 1} OF 2` : "GUIDE"}</p><h3>{def.kind === "meta" ? (step === 0 ? "Before you start" : "Connect the account") : def.name}</h3></div></div>
          {def.kind === "meta" && step === 0 && <Before def={def} />}
          {def.kind === "meta" && step === 1 && !done && (
            <>
              <p className="muted small">Paste the details from the Meta developer dashboard. We check the token with Meta first, and store it encrypted. It is never shown again.</p>
              <div className="field"><label htmlFor="cn">Name</label><input id="cn" value={f.name} onChange={set("name")} /></div>
              <div className="field"><label htmlFor="ca">{ID_LABEL[def.id]}</label><input id="ca" value={f.accountId} onChange={set("accountId")} disabled={!!reconnect} autoComplete="off" /><small className="muted">{ID_HELP[def.id]}</small></div>
              <div className="field"><label htmlFor="ct">Access token</label><input id="ct" type="password" value={f.token} onChange={set("token")} autoComplete="off" /><small className="muted">A long-lived or system-user token with: {def.scopes.join(", ")}.</small></div>
              {def.id === "whatsapp" && (
                <>
                  <div className="field"><label htmlFor="cw">WhatsApp Business Account ID (needed to receive messages)</label><input id="cw" value={f.waba} onChange={set("waba")} autoComplete="off" /></div>
                  <div className="field"><label htmlFor="cp">6-digit PIN (only to register the number with the Cloud API)</label><input id="cp" inputMode="numeric" maxLength={6} value={f.pin} onChange={set("pin")} autoComplete="off" /></div>
                </>
              )}
              {err && <p className="error" role="alert">{err}</p>}
            </>
          )}
          {done && (
            <div className="result ok" role="status"><p className="eyebrow">{reconnect ? "RECONNECTED" : "CONNECTED"}</p>
              <p><b>{done.name}</b> is connected.</p>
              <p className="muted small">{done.subscribed ? "Meta will now send new messages to this server. Send a test message to the account and watch Live Inbox." : "Meta will not send messages yet. For WhatsApp, add the Business Account ID and connect again. Also check the callback URL and verify token in the Meta dashboard (backend/docs/CHANNELS.md)."}</p></div>
          )}
          {def.kind === "tiktok" && <TikTok />}
          {def.kind === "daraz" && <Daraz onEnterprise={() => { onClose(); onEnterprise(); }} />}
        </>
      )}
    </Modal>
  );
}

export default function ConnectModal(props) {
  const { real } = useStore();
  return real ? <ConnectLive {...props} /> : <DemoConnect {...props} />;
}
