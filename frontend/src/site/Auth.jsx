import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import Icon from "../components/Icon.jsx";
import Logo from "../components/Logo.jsx";
import { AUTH_KIND, LIVE } from "../lib/config.js";
import { getLoginNotice, signIn, signUp } from "../lib/session.js";
import { SIGNUP_KEY } from "../app/Boot.jsx";

const SIZES = [
  { id: "small", icon: "store", title: "Small", team: "1 to 10 people", text: "You sell through social media and answer messages yourself." },
  { id: "medium", icon: "users", title: "Medium", team: "11 to 50 people", text: "A growing team with an online store or marketplace shop." },
  { id: "large", icon: "layers", title: "Large", team: "51+ people", text: "Several teams, many orders and your own systems." },
];
const OPERATIONS = ["Online only", "Online and a physical shop", "Marketplace seller", "Delivers with own riders", "Uses courier partners"];
const CHANNELS = {
  small: ["Messenger", "Instagram", "WhatsApp", "Viber", "TikTok"],
  medium: ["Storefront widget", "Marketplace webhook", "WooCommerce / Shopify", "WhatsApp Business"],
  large: ["REST webhook", "Storefront widget SDK", "Shopify", "WooCommerce", "Daraz"],
};
const EMAIL = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;

function Field({ id, label, error, hint, children }) {
  return <div className="field"><label htmlFor={id}>{label}</label>{children}{hint && !error && <p className="hint">{hint}</p>}{error && <p className="error" role="alert">{error}</p>}</div>;
}

function Login() {
  const nav = useNavigate();
  const notice = getLoginNotice(); // why the app sent the person back here, e.g. "Your session expired."
  const [v, setV] = useState({ email: "", password: "" });
  const [err, setErr] = useState({});
  const [show, setShow] = useState(false);
  const [busy, setBusy] = useState(false);
  const [serverErr, setServerErr] = useState("");
  const submit = async (e) => {
    e.preventDefault();
    const x = {};
    if (!EMAIL.test(v.email)) x.email = "Enter a valid work email.";
    if (!v.password) x.password = "Enter your password.";
    setErr(x); setServerErr("");
    if (Object.keys(x).length) return;
    if (!LIVE) return nav("/app/overview"); // demo mode: no server, no real login
    setBusy(true);
    try { await signIn(v.email.trim(), v.password); nav("/app/overview"); } catch (z) { setServerErr(z.message); setBusy(false); }
  };
  return (
    <form onSubmit={submit} noValidate>
      <h1>Welcome back</h1>
      <p className="sec-sub left">Log in to see what needs you today.</p>
      <Field id="email" label="Work email" error={err.email}><input id="email" type="email" autoComplete="email" value={v.email} onChange={(e) => setV({ ...v, email: e.target.value })} aria-invalid={!!err.email} /></Field>
      <Field id="password" label="Password" error={err.password}>
        <div className="pw"><input id="password" type={show ? "text" : "password"} autoComplete="current-password" value={v.password} onChange={(e) => setV({ ...v, password: e.target.value })} aria-invalid={!!err.password} />
          <button type="button" className="pw-toggle" onClick={() => setShow(!show)} aria-label={show ? "Hide password" : "Show password"}><Icon name="eye" size={18} /></button></div>
      </Field>
      {AUTH_KIND === "dev" && <p className="hint">Local test login: any password works.</p>}
      {notice && !serverErr && <p className="hint" role="status">{notice}</p>}
      {serverErr && <p className="error" role="alert">{serverErr}</p>}
      <button className="btn primary lg block" type="submit" disabled={busy}>{busy ? "Logging in..." : "Log in"}</button>
      <p className="switch">New to SajiloSupport? <Link to="/signup">Create an account</Link></p>
      {!LIVE && <p className="switch"><Link to="/app/overview">Or explore the demo dashboard</Link></p>}
    </form>
  );
}

function Signup() {
  const nav = useNavigate();
  const [step, setStep] = useState(1);
  const [v, setV] = useState({ name: "", email: "", password: "", company: "", size: "", operation: "", channels: [] });
  const [err, setErr] = useState({});
  const [show, setShow] = useState(false);
  const [busy, setBusy] = useState(false);
  const [serverErr, setServerErr] = useState("");
  const [sent, setSent] = useState(false);
  const set = (k) => (e) => setV({ ...v, [k]: e.target.value });
  const validate = () => {
    const e = {};
    if (step === 1) { if (!v.name.trim()) e.name = "Enter your full name."; if (!EMAIL.test(v.email)) e.email = "Enter a valid work email."; if (v.password.length < 8) e.password = "Use at least 8 characters."; }
    if (step === 2) { if (!v.company.trim()) e.company = "Enter your company name."; if (!v.size) e.size = "Choose the size that fits your company."; if (!v.operation) e.operation = "Choose how you operate."; }
    if (step === 3 && v.channels.length === 0) e.channels = "Pick at least one to start. You can add more later.";
    setErr(e); return Object.keys(e).length === 0;
  };
  const toggle = (c) => setV({ ...v, channels: v.channels.includes(c) ? v.channels.filter((x) => x !== c) : [...v.channels, c] });
  const submit = async (e) => {
    e.preventDefault();
    if (!validate()) return;
    if (!LIVE) return nav("/app/overview");
    setBusy(true); setServerErr("");
    try {
      // The company details wait in this browser until the first login, then the workspace is created from them.
      try { localStorage.setItem(SIGNUP_KEY, JSON.stringify({ company: v.company.trim(), name: v.name.trim(), size: v.size, operation: v.operation, channels: v.channels })); } catch { /* the app asks again */ }
      const r = await signUp(v.email.trim(), v.password, v.name.trim());
      if (r.needsConfirmation) { setSent(true); setBusy(false); } else nav("/app/overview");
    } catch (z) { setServerErr(z.message); setBusy(false); }
  };
  if (sent) return (<div><h1>Check your email</h1><p className="sec-sub left">We sent a link to <b>{v.email}</b>. Open it, then log in. Your workspace is created the first time you log in.</p><Link className="btn primary lg block" to="/login">Go to log in</Link></div>);
  const titles = ["Create your account", "About your company", "Connect your first source"];
  return (
    <form onSubmit={submit} noValidate>
      <p className="step-label">Step {step} of 3</p>
      <div className="bar" role="progressbar" aria-valuemin={1} aria-valuemax={3} aria-valuenow={step}><span style={{ width: `${(step / 3) * 100}%` }} /></div>
      <h1>{titles[step - 1]}</h1>
      <p className="sec-sub left">{step === 1 ? "First, tell us who you are." : step === 2 ? "This sets up the right tools for you." : "Messages will arrive on their own. You can add more later."}</p>
      {step === 1 && (<>
        <Field id="name" label="Full name" error={err.name}><input id="name" autoComplete="name" value={v.name} onChange={set("name")} aria-invalid={!!err.name} /></Field>
        <Field id="email" label="Work email" error={err.email}><input id="email" type="email" autoComplete="email" value={v.email} onChange={set("email")} aria-invalid={!!err.email} /></Field>
        <Field id="password" label="Password" error={err.password} hint="At least 8 characters.">
          <div className="pw"><input id="password" type={show ? "text" : "password"} autoComplete="new-password" value={v.password} onChange={set("password")} aria-invalid={!!err.password} />
            <button type="button" className="pw-toggle" onClick={() => setShow(!show)} aria-label={show ? "Hide password" : "Show password"}><Icon name="eye" size={18} /></button></div>
        </Field>
      </>)}
      {step === 2 && (<>
        <Field id="company" label="Company name" error={err.company}><input id="company" autoComplete="organization" value={v.company} onChange={set("company")} aria-invalid={!!err.company} /></Field>
        <fieldset className="field"><legend>Company size</legend>
          <div className="size-grid">{SIZES.map((s) => (
            <label key={s.id} className={`size-card ${v.size === s.id ? "on" : ""}`}><input type="radio" name="size" value={s.id} checked={v.size === s.id} onChange={() => setV({ ...v, size: s.id, channels: [] })} /><span className="feat-icon"><Icon name={s.icon} size={18} /></span><strong>{s.title}</strong><span className="team">{s.team}</span><span>{s.text}</span></label>
          ))}</div>
          {err.size && <p className="error" role="alert">{err.size}</p>}
        </fieldset>
        <Field id="operation" label="How do you operate?" error={err.operation}><select id="operation" value={v.operation} onChange={set("operation")} aria-invalid={!!err.operation}><option value="">Choose one</option>{OPERATIONS.map((o) => <option key={o}>{o}</option>)}</select></Field>
      </>)}
      {step === 3 && (
        <fieldset className="field"><legend className="sr">Sources to connect</legend>
          <div className="chan-grid">{CHANNELS[v.size].map((c) => <label key={c} className={`chan ${v.channels.includes(c) ? "on" : ""}`}><input type="checkbox" checked={v.channels.includes(c)} onChange={() => toggle(c)} /><span>{c}</span>{v.channels.includes(c) && <Icon name="check" size={16} />}</label>)}</div>
          {err.channels && <p className="error" role="alert">{err.channels}</p>}
          <p className="hint">You will sign in to each one securely after your account is created.</p>
        </fieldset>
      )}
      <div className="row-btns">
        {step > 1 && <button type="button" className="btn lg" onClick={() => setStep(step - 1)}>Back</button>}
        {step < 3 ? <button type="button" className="btn primary lg grow" onClick={() => validate() && setStep(step + 1)}>Continue</button> : <button type="submit" className="btn primary lg grow" disabled={busy}>{busy ? "Creating..." : "Create account"}</button>}
      </div>
      {serverErr && <p className="error" role="alert">{serverErr}</p>}
      <p className="switch">Already have an account? <Link to="/login">Log in</Link></p>
    </form>
  );
}

export default function Auth({ mode }) {
  return (
    <div className="auth">
      <aside className="auth-side">
        <Logo dark />
        <div className="auth-pitch">
          <h2>Your queue, already prioritized.</h2>
          <ul>
            <li><Icon name="check" size={16} /> Know who to reply to first, without scanning a list</li>
            <li><Icon name="check" size={16} /> Reply once to everyone with the same problem</li>
            <li><Icon name="check" size={16} /> See which hub, courier or product is behind a spike</li>
          </ul>
          <div className="auth-card-preview"><span className="pill p-critical">Critical</span><p>Mero account bata kasaile paisa nikalya jasto lagyo...</p><small>Suggested reply ready. Needs your review.</small></div>
        </div>
        <p className="auth-foot">{LIVE ? "Your conversations stay in your own workspace." : "Demo data is simulated and always labelled."}</p>
      </aside>
      <main className="auth-main"><div className="auth-card">{mode === "login" ? <Login /> : <Signup />}</div></main>
    </div>
  );
}
