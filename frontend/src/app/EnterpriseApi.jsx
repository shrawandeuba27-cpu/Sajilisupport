import { useCallback, useEffect, useRef, useState } from "react";
import Icon from "../components/Icon.jsx";
import Pipeline, { ENTERPRISE_FLOW } from "../components/Pipeline.jsx";
import { Btn, Panel, Pill, Tabs } from "../components/ui.jsx";
import { useStore } from "../store.jsx";
import { API_BASE, ENTERPRISE_ASKS, ENTERPRISE_PHASES } from "../data/channels.js";
import { canSign, enterpriseSignature, randomHex, verifyEnterprise } from "../lib/signing.js";
import { classifyWithSafety } from "../data/demo.js";
import { api } from "../lib/api.js";

const DEFAULT_BODY = '{"id":"msg_88123","text":"order aayena 6 din vaisakyo","channel":"daraz_chat","customer":{"id":"cust_552"}}';
const ERRORS = {
  missing_signature: "The signature or timestamp header is missing.",
  bad_timestamp: "The timestamp is not a number of seconds.",
  stale_timestamp: "The timestamp is more than 5 minutes off. This is what stops someone replaying a request they captured.",
  bad_signature: "The signature does not match. Either the body changed after signing, or the secret is wrong.",
  signature_required: "This connection only accepts signed requests. An API key alone is refused.",
  bad_api_key: "The API key is wrong.",
};
const mask = (s) => `${s.slice(0, 6)}${"•".repeat(16)}`;
const HOURS_24 = 86400000;

function samples(url) {
  return {
    curl: `BODY='{"id":"msg_88123","text":"order aayena 6 din vaisakyo"}'
TS=$(date +%s)
SIG=$(printf '%s.%s' "$TS" "$BODY" | openssl dgst -sha256 -hmac "$SAJILO_SECRET" -hex | sed 's/^.* //')

curl -X POST ${url} \\
  -H "Content-Type: application/json" \\
  -H "X-Sajilo-Timestamp: $TS" \\
  -H "X-Sajilo-Signature: v1=$SIG" \\
  -d "$BODY"`,
    node: `import { createHmac } from "node:crypto";

const body = JSON.stringify({ id: "msg_88123", text: "order aayena 6 din vaisakyo" });
const ts = String(Math.floor(Date.now() / 1000));
const sig = createHmac("sha256", process.env.SAJILO_SECRET).update(\`\${ts}.\${body}\`).digest("hex");

const res = await fetch("${url}", {
  method: "POST",
  headers: { "Content-Type": "application/json", "X-Sajilo-Timestamp": ts, "X-Sajilo-Signature": \`v1=\${sig}\` },
  body,   // send the same string you signed
});
console.log(res.status, await res.json());`,
    python: `import hashlib, hmac, json, os, time
import requests

body = json.dumps({"id": "msg_88123", "text": "order aayena 6 din vaisakyo"}, separators=(",", ":"))
ts = str(int(time.time()))
sig = hmac.new(os.environ["SAJILO_SECRET"].encode(), f"{ts}.{body}".encode(), hashlib.sha256).hexdigest()

r = requests.post("${url}", data=body, headers={
    "Content-Type": "application/json", "X-Sajilo-Timestamp": ts, "X-Sajilo-Signature": f"v1={sig}"})
print(r.status_code, r.json())`,
    verify: `# On THEIR server, when we call their callback URL. Same scheme, same header names.
import hashlib, hmac, time

def is_from_sajilo(raw_body: bytes, ts: str, header: str, secret: str) -> bool:
    if abs(time.time() - int(ts)) > 300:      # reject old requests
        return False
    expected = "v1=" + hmac.new(secret.encode(), ts.encode() + b"." + raw_body, hashlib.sha256).hexdigest()
    return any(hmac.compare_digest(expected, s.strip()) for s in header.split(","))`,
  };
}

function DemoEnterprise() {
  const { settings, saveSettings, addAudit } = useStore();
  const ent = settings.enterprise;
  const [selId, setSelId] = useState(ent.connections[ent.connections.length - 1]?.id);
  const conn = ent.connections.find((c) => c.id === selId) || ent.connections[0];
  const [reveal, setReveal] = useState({});
  const [note, setNote] = useState("");
  const [form, setForm] = useState({ open: false, name: "", mode: "signed", cb: "", err: "" });
  const [cb, setCb] = useState(null);
  const [body, setBody] = useState(DEFAULT_BODY);
  const [flags, setFlags] = useState({ tamper: false, stale: false, wrong: false });
  const [out, setOut] = useState(null);
  const [lang, setLang] = useState("curl");
  const seen = useRef(new Map());

  const patch = (id, p, summary, msg) => saveSettings("enterprise", { ...ent, connections: ent.connections.map((c) => (c.id === id ? { ...c, ...p } : c)) }, summary, msg);
  const copy = async (text, what) => { try { await navigator.clipboard.writeText(text); setNote(`${what} copied.`); } catch { setNote("Copy failed. Select the text and copy it."); } };

  const create = (e) => {
    e.preventDefault();
    if (!form.name.trim()) return setForm({ ...form, err: "Give the connection a name." });
    if (form.cb && !/^https:\/\/[^\s]+$/.test(form.cb)) return setForm({ ...form, err: "The callback URL must start with https://" });
    const c = { id: `wh_${randomHex(4)}`, name: form.name.trim(), authMode: form.mode, callbackUrl: form.cb, signingSecret: `whsec_${randomHex(24)}`, previous: null, apiKey: `sk_test_${randomHex(12)}`, created: new Date().toISOString().slice(0, 10), env: "Sandbox" };
    saveSettings("enterprise", { ...ent, connections: [...ent.connections, c] }, `Created enterprise connection ${c.id}`, "Connection created. Copy the secret now; keep it on a server.");
    setSelId(c.id); setForm({ open: false, name: "", mode: "signed", cb: "", err: "" }); setReveal({ [c.id + "s"]: true });
  };
  const rotate = () => {
    patch(conn.id, { previous: { secret: conn.signingSecret, until: Date.now() + HOURS_24 }, signingSecret: `whsec_${randomHex(24)}` }, `Rotated signing secret for ${conn.id}`, "New secret created. The old one works for 24 more hours.");
    setReveal({ ...reveal, [conn.id + "s"]: true });
  };
  const saveCb = () => {
    const v = (cb ?? conn.callbackUrl).trim();
    if (v && !/^https:\/\/[^\s]+$/.test(v)) return setNote("The callback URL must start with https://");
    patch(conn.id, { callbackUrl: v }, `Callback URL for ${conn.id}`, v ? "Callback URL saved." : "Callback removed. Results come back in the response only.");
    setCb(null);
  };

  // The checks a real server must make (signature, 5 minute window, repeat id, batch size), run here in the browser for the demo.
  const send = async () => {
    if (!canSign()) return setOut({ status: 0, error: "This browser blocks the crypto API on plain http. Open the app on https or localhost." });
    const signed = conn.authMode === "signed";
    const ts = String(Math.floor(Date.now() / 1000) - (flags.stale ? 3600 : 0));
    const sendBody = flags.tamper ? `${body} ` : body;
    const headers = { "Content-Type": "application/json" };
    if (signed) {
      headers["X-Sajilo-Timestamp"] = ts;
      headers["X-Sajilo-Signature"] = await enterpriseSignature(flags.wrong ? "whsec_not_the_secret" : conn.signingSecret, ts, body);
    } else headers.Authorization = `Bearer ${flags.wrong ? "sk_test_wrong" : conn.apiKey}`;
    const secrets = [conn.signingSecret, ...(conn.previous && conn.previous.until > Date.now() ? [conn.previous.secret] : [])];
    let res;
    const err = signed ? await verifyEnterprise({ secrets, timestamp: headers["X-Sajilo-Timestamp"], signature: headers["X-Sajilo-Signature"], raw: sendBody })
      : headers.Authorization === `Bearer ${conn.apiKey}` ? null : "bad_api_key";
    if (err) res = { status: 401, json: { detail: err }, why: ERRORS[err] };
    else {
      try {
        const j = JSON.parse(sendBody);
        if (typeof j.id !== "string" || !j.id) throw new Error("id: Field required");
        if (typeof j.text !== "string" || !j.text) throw new Error("text: Field required");
        const dup = seen.current.has(j.id);
        const r = dup ? seen.current.get(j.id) : (({ category, urgency, team, confidence, override }) => ({ category, urgency, team, confidence, model: override ? "safety-override" : "demo-keyword" }))(classifyWithSafety(j.text));
        seen.current.set(j.id, r);
        if (!dup) addAudit("settings", "Enterprise test request accepted", conn.id);
        res = { status: 200, json: { id: j.id, duplicate: dup, result: r }, why: dup ? "Same message id as before. We return the stored answer and do nothing else, so a retry never creates a second ticket." : conn.callbackUrl ? `The same result is also POSTed, signed, to ${conn.callbackUrl}` : "" };
      } catch (e) { res = { status: 400, json: { detail: e.message } }; }
    }
    setOut({ ...res, headers, url: `POST /v1/classify/${conn.id}` });
  };

  const code = samples(`${API_BASE}/v1/classify/${conn.id}`);
  const tabs = [["curl", "curl"], ["node", "Node.js"], ["python", "Python"], ["verify", "Verify our callback"]];
  const signed = conn.authMode === "signed";
  return (
    <>
      <div className="callout lead-in big"><Icon name="server" size={20} /><p><b>A company like Daraz does not click "Connect with Facebook".</b> It already runs its own chat and support systems. So the connection goes server to server: their system sends each message to your address in a signed request, you send the label back. The channels you saw (WhatsApp, Messenger, Instagram) stay theirs.</p></div>
      <Panel eyebrow="HOW IT WORKS" title="From their system to a label and back"><Pipeline label="Enterprise message flow" nodes={ENTERPRISE_FLOW} /></Panel>

      <div className="row-2 even">
        <Panel eyebrow="CONNECTIONS" title={`${ent.connections.length} ${ent.connections.length === 1 ? "company" : "companies"}`} right={<Btn sm icon="plus" onClick={() => setForm({ ...form, open: !form.open })}>New connection</Btn>}>
          {form.open && (
            <form className="invite" onSubmit={create}>
              <div className="field grow"><label htmlFor="en">Company or system name</label><input id="en" value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value, err: "" })} placeholder="e.g. Marketplace customer care" /></div>
              <div className="field"><label htmlFor="em">How they sign in</label><select id="em" value={form.mode} onChange={(e) => setForm({ ...form, mode: e.target.value })}><option value="signed">Signed requests (recommended)</option><option value="bearer">API key only</option></select></div>
              <div className="field grow"><label htmlFor="ec">Callback URL (optional)</label><input id="ec" value={form.cb} onChange={(e) => setForm({ ...form, cb: e.target.value, err: "" })} placeholder="https://their-system.example/hooks/sajilo" /></div>
              <Btn kind="primary" type="submit">Create</Btn>
              {form.err && <p className="error" role="alert">{form.err}</p>}
            </form>
          )}
          <div className="conn-pick" role="group" aria-label="Choose a connection">
            {ent.connections.map((c) => (
              <button key={c.id} type="button" aria-pressed={c.id === conn.id} className={`conn-btn ${c.id === conn.id ? "on" : ""}`} onClick={() => { setSelId(c.id); setOut(null); setCb(null); }}>
                <b>{c.name}</b><small>{c.id} · {c.authMode === "signed" ? "signed requests" : "API key"}</small>
              </button>
            ))}
          </div>
          <dl className="kv">
            <dt>Endpoint</dt><dd className="copy-row"><input readOnly aria-label="Endpoint" value={`${API_BASE}/v1/classify/${conn.id}`} /><Btn onClick={() => copy(`${API_BASE}/v1/classify/${conn.id}`, "Endpoint")}>Copy</Btn></dd>
            {signed && <><dt>Signing secret</dt><dd className="copy-row"><input readOnly aria-label="Signing secret" value={reveal[conn.id + "s"] ? conn.signingSecret : mask(conn.signingSecret)} /><Btn onClick={() => setReveal({ ...reveal, [conn.id + "s"]: !reveal[conn.id + "s"] })}>{reveal[conn.id + "s"] ? "Hide" : "Show"}</Btn><Btn onClick={rotate}>Rotate</Btn></dd></>}
            {signed && conn.previous && conn.previous.until > Date.now() && <><dt /><dd className="muted small">The old secret still works until {new Date(conn.previous.until).toLocaleString()}, so they can switch without downtime.</dd></>}
            <dt>API key</dt><dd className="copy-row"><input readOnly aria-label="API key" value={reveal[conn.id + "k"] ? conn.apiKey : mask(conn.apiKey)} /><Btn onClick={() => setReveal({ ...reveal, [conn.id + "k"]: !reveal[conn.id + "k"] })}>{reveal[conn.id + "k"] ? "Hide" : "Show"}</Btn></dd>
            <dt>Callback URL</dt><dd className="copy-row"><input aria-label="Callback URL" value={cb ?? conn.callbackUrl} onChange={(e) => setCb(e.target.value)} placeholder="Optional. We POST each result here, signed." /><Btn onClick={saveCb} disabled={cb === null}>Save</Btn></dd>
          </dl>
          <p className="muted small"><Pill kind="warning">{conn.env}</Pill> Sandbox keys only. Production keys are issued after the company's security review. {note}</p>
        </Panel>

        <Panel eyebrow="SIGNED REQUEST TESTER" title={signed ? "Sign a request and send it" : "Send a request with the API key"}>
          <label className="sr" htmlFor="ebody">Request body</label>
          <textarea id="ebody" className="code" rows={5} value={body} onChange={(e) => { setBody(e.target.value); setOut(null); }} spellCheck={false} />
          <fieldset className="tamper"><legend>Break it on purpose</legend>
            {signed && <label><input type="checkbox" checked={flags.tamper} onChange={(e) => setFlags({ ...flags, tamper: e.target.checked })} /> Change the body after signing</label>}
            {signed && <label><input type="checkbox" checked={flags.stale} onChange={(e) => setFlags({ ...flags, stale: e.target.checked })} /> Use a timestamp from an hour ago</label>}
            <label><input type="checkbox" checked={flags.wrong} onChange={(e) => setFlags({ ...flags, wrong: e.target.checked })} /> Use the wrong {signed ? "secret" : "key"}</label>
          </fieldset>
          <Btn kind="primary" icon="play" className="full" onClick={send}>Send {signed ? "signed " : ""}request</Btn>
          {out && (
            <div className={`result ${out.status === 200 ? "ok" : "bad"}`} role={out.status === 200 ? "status" : "alert"}>
              <p className="eyebrow">{out.status === 0 ? "NOT SENT" : `RESPONSE · ${out.status}${out.status === 200 ? " OK" : ""}`}</p>
              {out.headers && <pre className="code-block tight">{`${out.url}\n${Object.entries(out.headers).map(([k, v]) => `${k}: ${String(v).length > 44 ? String(v).slice(0, 44) + "..." : v}`).join("\n")}`}</pre>}
              <pre className="code-block tight">{JSON.stringify(out.json || { error: out.error }, null, 2)}</pre>
              {(out.why || out.error) && <p className="small">{out.why || out.error}</p>}
            </div>
          )}
          <p className="muted small">The signature here is computed by your browser with real HMAC-SHA256, and checked by the rules your server will use. Only the classifier is a demo.</p>
        </Panel>
      </div>

      <Panel eyebrow="CODE FOR THEIR ENGINEERS" title="What they run on their side" right={<Btn sm icon="copy" onClick={() => copy(code[lang], "Code")}>Copy</Btn>}>
        <Tabs label="Language" value={lang} onChange={setLang} tabs={tabs} />
        <pre className="code-block">{code[lang]}</pre>
        <p className="muted small">The secret lives in an environment variable on their server. It never goes in a browser or a mobile app. Sign the exact string you send; do not rebuild the JSON after signing.</p>
      </Panel>

      <div className="row-2 even">
        <Panel eyebrow="WHAT THEY SEND AND GET BACK" title="Event format">
          <p className="muted small">One message, or up to 100 in <code>{`{"events": [...]}`}</code>.</p>
          <pre className="code-block">{`// request
{
  "id": "msg_88123",
  "text": "order aayena 6 din vaisakyo",
  "sent_at": "2026-11-13T09:12:00+05:45",
  "channel": "daraz_chat",
  "customer": { "id": "cust_552" },
  "context": {}
}

// response 200
{
  "id": "msg_88123",
  "duplicate": false,
  "result": {
    "category": "Delivery",
    "urgency": "High",
    "team": "Operations",
    "confidence": 0.91,
    "model": "classify-v1.0.0"
  }
}`}</pre>
          <ul className="plain-list"><li><b>id</b> is their own message id. Sending the same id twice is safe: we answer with the stored result and create nothing new.</li><li><b>sent_at, channel, customer.name</b> are optional.</li><li><b>context</b> stays empty in phase 1. Order and seller details go here later, by agreement.</li></ul>
          <p className="muted small">Errors: <code>400</code> bad or missing field, <code>401</code> signature or key refused, <code>404</code> unknown connection id.</p>
        </Panel>
        <Panel eyebrow="THE CONVERSATION WITH THE COMPANY" title="Ask for little first">
          <ol className="phases">{ENTERPRISE_PHASES.map((p) => <li key={p.n}><span className="phase-n">{p.n}</span><span><b>{p.title}</b> <Pill kind={p.n === 1 ? "success" : p.n === 2 ? "warning" : "neutral"}>{p.tag}</Pill><br /><small>{p.text}</small></span></li>)}</ol>
          <h3 className="mini-h">What to ask them for</h3>
          <ul className="ask-list">{ENTERPRISE_ASKS.map(([a, b]) => <li key={a}><b>{a}</b><small>{b}</small></li>)}</ul>
        </Panel>
      </div>
    </>
  );
}

/* ---------------------------------------------------------------- real mode */
const secs = (n) => (n >= 3600 ? `${Math.round(n / 3600)} hours` : `${Math.max(1, Math.round(n / 60))} minutes`);
const NEW_FORM = { open: false, name: "", mode: "signed", cb: "", env: "sandbox", err: "", busy: false };

function EnterpriseLive() {
  const { settings, setSettingsLocal, toast, can } = useStore();
  const list = (settings.enterprise && settings.enterprise.connections) || [];
  const [selId, setSelId] = useState(null);
  const conn = list.find((c) => c.id === selId) || list[list.length - 1] || null;
  const [fresh, setFresh] = useState(null);   // keys and secrets, shown once, straight after the server makes them
  const [form, setForm] = useState(NEW_FORM);
  const [cb, setCb] = useState(null);
  const [text, setText] = useState("order aayena 6 din vaisakyo");
  const [out, setOut] = useState(null);
  const [lang, setLang] = useState("curl");
  const [busy, setBusy] = useState("");
  const isAdmin = can.admin;

  const load = useCallback(async () => {
    if (!isAdmin) return;
    try { const r = await api.get("/enterprise/connections"); setSettingsLocal((s) => ({ ...s, enterprise: { connections: r.connections } })); }
    catch (e) { toast(e.message); }
  }, [isAdmin, setSettingsLocal, toast]);
  useEffect(() => { load(); }, [load]);

  const copy = async (what, value) => { try { await navigator.clipboard.writeText(value); toast(`${what} copied.`); } catch { toast("Copy failed. Select the text and copy it."); } };
  const run = async (key, fn) => { setBusy(key); try { await fn(); } catch (e) { toast(e.message); } setBusy(""); };

  const create = (e) => {
    e.preventDefault();
    if (!form.name.trim()) return setForm({ ...form, err: "Give the connection a name." });
    if (form.cb && !/^https:\/\/[^\s]+$/.test(form.cb)) return setForm({ ...form, err: "The callback URL must start with https://" });
    return run("create", async () => {
      const r = await api.post("/enterprise/connections", { name: form.name.trim(), auth_mode: form.mode, callback_url: form.cb.trim() || null, env: form.env });
      setForm(NEW_FORM); setSelId(r.id); setOut(null); setCb(null);
      setFresh({ id: r.id, apiKey: r.apiKey, signingSecret: r.signingSecret });
      await load();
    });
  };
  const rotate = () => run("rotate", async () => {
    if (!window.confirm("Make a new signing secret? The old one keeps working for a day so they can switch without downtime.")) return;
    const r = await api.post(`/enterprise/connections/${conn.id}/rotate-secret`);
    setFresh({ id: conn.id, signingSecret: r.signingSecret, overlap: r.oldSecretValidSeconds });
  });
  const regenerate = () => run("key", async () => {
    if (!window.confirm("Make a new API key? The old key stops working straight away.")) return;
    const r = await api.post(`/enterprise/connections/${conn.id}/regenerate-key`);
    setFresh({ id: conn.id, apiKey: r.apiKey });
    await load();
  });
  const saveCb = () => run("cb", async () => {
    const v = (cb ?? conn.callbackUrl ?? "").trim();
    if (v && !/^https:\/\/[^\s]+$/.test(v)) return toast("The callback URL must start with https://");
    await api.patch(`/enterprise/connections/${conn.id}`, { callback_url: v || null });
    setCb(null); await load();
    toast(v ? "Callback URL saved." : "Callback removed. Results come back in the response only.");
  });
  const setStatus = (status) => run("status", async () => {
    await api.patch(`/enterprise/connections/${conn.id}`, { status });
    await load();
    toast(status === "Paused" ? "Paused. Requests on this connection are refused until you turn it on." : "On again.");
  });
  const remove = () => run("remove", async () => {
    if (!window.confirm(`Delete ${conn.name}? Their system stops being able to send messages. Conversations already received stay.`)) return;
    await api.del(`/enterprise/connections/${conn.id}`);
    setSelId(null); setFresh(null); setOut(null); await load();
    toast("Connection deleted.");
  });
  const sendTest = () => run("test", async () => {
    if (!text.trim()) return toast("Type a message to test with.");
    const m = await api.post(`/enterprise/connections/${conn.id}/test`, { text: text.trim() });
    setOut(m);
  });

  if (!isAdmin) return <div className="callout lead-in"><Icon name="lock" size={18} /><p>Only Admins can see or change partner connections, because they hold keys and secrets. Ask an Admin if you need one.</p></div>;

  const url = conn ? conn.endpoint : "https://YOUR-API-ADDRESS/v1/classify/CONNECTION_ID";
  const code = samples(url);
  const tabs = [["curl", "curl"], ["node", "Node.js"], ["python", "Python"], ["verify", "Verify our callback"]];
  const signed = !conn || conn.authMode === "signed";
  const mine = fresh && conn && fresh.id === conn.id ? fresh : null;

  return (
    <>
      <div className="callout lead-in big"><Icon name="server" size={20} /><p><b>A company like Daraz does not click "Connect with Facebook".</b> It already runs its own chat and support systems. So the connection goes server to server: their system sends each message to your address, and you send the label back. The channels you saw (WhatsApp, Messenger, Instagram) stay theirs.</p></div>
      <Panel eyebrow="HOW IT WORKS" title="From their system to a label and back"><Pipeline label="Enterprise message flow" nodes={ENTERPRISE_FLOW} /></Panel>

      <div className="row-2 even">
        <Panel eyebrow="CONNECTIONS" title={`${list.length} ${list.length === 1 ? "company" : "companies"}`} right={<Btn sm icon="plus" onClick={() => setForm({ ...form, open: !form.open })}>New connection</Btn>}>
          {form.open && (
            <form className="invite" onSubmit={create}>
              <div className="field grow"><label htmlFor="en">Company or system name</label><input id="en" value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value, err: "" })} placeholder="e.g. Marketplace customer care" /></div>
              <div className="field"><label htmlFor="em">How they sign in</label><select id="em" value={form.mode} onChange={(e) => setForm({ ...form, mode: e.target.value })}><option value="signed">Signed requests (recommended)</option><option value="bearer">API key only</option></select></div>
              <div className="field"><label htmlFor="ee">Keys for</label><select id="ee" value={form.env} onChange={(e) => setForm({ ...form, env: e.target.value })}><option value="sandbox">Testing (sandbox)</option><option value="live">Real traffic (live)</option></select></div>
              <div className="field grow"><label htmlFor="ec">Callback URL (optional)</label><input id="ec" value={form.cb} onChange={(e) => setForm({ ...form, cb: e.target.value, err: "" })} placeholder="https://their-system.example/hooks/sajilo" /></div>
              <Btn kind="primary" type="submit" disabled={busy === "create"}>{busy === "create" ? "Creating..." : "Create"}</Btn>
              {form.err && <p className="error" role="alert">{form.err}</p>}
            </form>
          )}

          {list.length === 0 && !form.open && <p className="muted small">No partner connections yet. Make one when a company wants to send you messages from its own system.</p>}
          {list.length > 0 && (
            <div className="conn-pick" role="group" aria-label="Choose a connection">
              {list.map((c) => (
                <button key={c.id} type="button" aria-pressed={conn && c.id === conn.id} className={`conn-btn ${conn && c.id === conn.id ? "on" : ""}`} onClick={() => { setSelId(c.id); setOut(null); setCb(null); }}>
                  <b>{c.name}</b><small>{c.id} · {c.authMode === "signed" ? "signed requests" : "API key"} · {c.status}</small>
                </button>
              ))}
            </div>
          )}

          {conn && (
            <>
              {mine && (mine.apiKey || mine.signingSecret) && (
                <div className="callout warn" role="status">
                  <Icon name="lock" size={18} />
                  <div style={{ flex: 1 }}>
                    <p><b>Copy {mine.apiKey && mine.signingSecret ? "these" : "this"} now.</b> We keep only a scrambled copy of the key, so we cannot show {mine.apiKey && mine.signingSecret ? "them" : "it"} again. Store {mine.apiKey && mine.signingSecret ? "them" : "it"} on a server, never in a browser or phone app.</p>
                    {mine.apiKey && <p className="copy-row"><input readOnly aria-label="New API key" value={mine.apiKey} /><Btn onClick={() => copy("API key", mine.apiKey)}>Copy key</Btn></p>}
                    {mine.signingSecret && <p className="copy-row"><input readOnly aria-label="New signing secret" value={mine.signingSecret} /><Btn onClick={() => copy("Signing secret", mine.signingSecret)}>Copy secret</Btn></p>}
                    {mine.overlap ? <p className="muted small">The old secret still works for {secs(mine.overlap)}.</p> : null}
                    <Btn sm onClick={() => setFresh(null)}>I have saved it</Btn>
                  </div>
                </div>
              )}
              <dl className="kv">
                <dt>Endpoint</dt><dd className="copy-row"><input readOnly aria-label="Endpoint" value={conn.endpoint} /><Btn onClick={() => copy("Endpoint", conn.endpoint)}>Copy</Btn></dd>
                <dt>API key</dt><dd className="copy-row"><input readOnly aria-label="API key" value={`${conn.apiKeyHint || "sk_"}${"•".repeat(14)}`} /><Btn onClick={regenerate} disabled={busy === "key"}>New key</Btn></dd>
                {signed && <><dt>Signing secret</dt><dd className="copy-row"><input readOnly aria-label="Signing secret" value={conn.hasSigningSecret ? `whsec_${"•".repeat(16)}` : "Not set"} /><Btn onClick={rotate} disabled={busy === "rotate"}>Rotate</Btn></dd></>}
                <dt>Callback URL</dt><dd className="copy-row"><input aria-label="Callback URL" value={cb ?? conn.callbackUrl ?? ""} onChange={(e) => setCb(e.target.value)} placeholder="Optional. We POST each result here, signed." /><Btn onClick={saveCb} disabled={cb === null || busy === "cb"}>Save</Btn></dd>
                <dt>Status</dt><dd className="copy-row"><span>{conn.status}{conn.statusDetail ? ` · ${conn.statusDetail}` : ""}</span>{conn.status === "Paused" ? <Btn onClick={() => setStatus("Connected")} disabled={busy === "status"}>Turn on</Btn> : <Btn onClick={() => setStatus("Paused")} disabled={busy === "status"}>Pause</Btn>}<Btn onClick={remove} disabled={busy === "remove"}>Delete</Btn></dd>
              </dl>
              <p className="muted small"><Pill kind={conn.env === "live" ? "success" : "warning"}>{conn.env === "live" ? "Live" : "Sandbox"}</Pill> Made {conn.created}. {signed ? "Requests need a valid signature made with the secret." : "Requests need the API key in an Authorization header."}</p>
            </>
          )}
        </Panel>

        <Panel eyebrow="TRY IT" title="Send a test message through this connection">
          {!conn ? <p className="muted small">Make a connection first, then you can send a test message through it.</p> : (
            <>
              <label className="sr" htmlFor="ebody">Message text</label>
              <textarea id="ebody" className="code" rows={4} value={text} onChange={(e) => { setText(e.target.value); setOut(null); }} spellCheck={false} />
              <Btn kind="primary" icon="play" className="full" onClick={sendTest} disabled={busy === "test"}>{busy === "test" ? "Sending..." : "Send test message"}</Btn>
              {out && (
                <div className="result ok" role="status">
                  <p className="eyebrow">ARRIVED · {out.id}</p>
                  <pre className="code-block tight">{JSON.stringify({ id: out.id, category: out.category, urgency: out.urgency, team: out.team, confidence: out.confidence, channel: out.channel }, null, 2)}</pre>
                  <p className="small">It went through the same steps as a real request and is now in the Inbox. {conn.callbackUrl ? "A test does not call their callback address." : ""}</p>
                </div>
              )}
              <p className="muted small">This test skips the signature check, because the secret is not kept in readable form here. The real check happens on the server, so test signing with the code below from your own machine.</p>
            </>
          )}
        </Panel>
      </div>

      <Panel eyebrow="CODE FOR THEIR ENGINEERS" title="What they run on their side" right={<Btn sm icon="copy" onClick={() => copy("Code", code[lang])}>Copy</Btn>}>
        <Tabs label="Language" value={lang} onChange={setLang} tabs={tabs} />
        <pre className="code-block">{code[lang]}</pre>
        <p className="muted small">The secret lives in an environment variable on their server. Sign the exact string you send; do not rebuild the JSON after signing. Requests older than 5 minutes are refused.</p>
      </Panel>

      <div className="row-2 even">
        <Panel eyebrow="WHAT THEY SEND AND GET BACK" title="Event format">
          <p className="muted small">One message, or up to 100 in <code>{`{"events": [...]}`}</code>.</p>
          <pre className="code-block">{`// request
{
  "id": "msg_88123",
  "text": "order aayena 6 din vaisakyo",
  "sent_at": "2026-11-13T09:12:00+05:45",
  "channel": "daraz_chat",
  "customer": { "id": "cust_552" },
  "context": {}
}

// response 200
{
  "id": "msg_88123",
  "duplicate": false,
  "result": {
    "ref": "MSG-1042",
    "category": "Delivery",
    "supportCategory": "delivery_delay",
    "urgency": "High",
    "team": "Operations",
    "confidence": 0.91,
    "needsReview": false,
    "safetyOverride": false,
    "issue": "late-window"
  }
}`}</pre>
          <ul className="plain-list"><li><b>id</b> is their own message id. Sending the same id twice is safe: we answer with the stored result and create nothing new.</li><li><b>sent_at, channel, customer.name</b> are optional.</li><li><b>needsReview</b> is true when confidence is under your workspace's minimum. <b>safetyOverride</b> is true when a danger word forced Critical.</li><li><b>context</b> can carry order, product and seller details when they have them. Anything they leave out stays empty.</li></ul>
          <p className="muted small">Errors: <code>400</code> bad or missing field, <code>401</code> signature or key refused, <code>404</code> unknown connection id.</p>
        </Panel>
        <Panel eyebrow="THE CONVERSATION WITH THE COMPANY" title="Ask for little first">
          <ol className="phases">{ENTERPRISE_PHASES.map((p) => <li key={p.n}><span className="phase-n">{p.n}</span><span><b>{p.title}</b> <Pill kind={p.n === 1 ? "success" : p.n === 2 ? "warning" : "neutral"}>{p.tag}</Pill><br /><small>{p.text}</small></span></li>)}</ol>
          <h3 className="mini-h">What to ask them for</h3>
          <ul className="ask-list">{ENTERPRISE_ASKS.map(([a, b]) => <li key={a}><b>{a}</b><small>{b}</small></li>)}</ul>
        </Panel>
      </div>
    </>
  );
}

export default function EnterpriseApi() {
  const { real } = useStore();
  return real ? <EnterpriseLive /> : <DemoEnterprise />;
}
