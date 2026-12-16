import { Link } from "react-router-dom";
import Icon from "../components/Icon.jsx";
import Logo from "../components/Logo.jsx";

const PROBLEMS = [
  { icon: "zap", title: "Stop scanning, start replying", text: "Every conversation is ranked by urgency, time left on your reply promise and customer value. Open the app and the first one is already the right one." },
  { icon: "layers", title: "Answer once, help many", text: "Forty customers asking where their order is? Review one draft and reply to all of them in a click. You can undo for a few seconds." },
  { icon: "target", title: "Fix the cause, not the symptom", text: "See which hub, courier, payment provider or product is behind a spike, with the numbers shown, and whether your fix really worked a week later." },
];
const STEPS = [
  ["Connect", "Add your storefront widget, marketplace webhook or WhatsApp inbox. Messages flow in on their own."],
  ["Understand", "Each message is read in Nepali, Hindi or English, labelled, scored for urgency and grouped with the same problem."],
  ["Act", "Work your queue one conversation at a time, or reply to a whole group. Drafts are ready, you approve."],
  ["Prove", "Log what you changed. SajiloSupport compares the rate a week later so you can show what worked."],
];
const FEATURES = [
  ["chat", "Mixed-language reading", "Customers write Romanized Nepali, Devanagari, Hindi and English, often in one sentence. All of it is understood."],
  ["edit", "Suggested replies you control", "A draft is ready for every conversation. Nothing is sent until you press send."],
  ["shield", "Fraud and safety flags", "Suspicious messages are flagged and locked to Critical. A person always decides."],
  ["clock", "Reply-time promises", "See who is about to miss a promise before it happens, not after."],
  ["trend", "What changed today?", "Rates per 1,000 orders against last week's baseline, so growth is real and not just volume."],
  ["users", "Owners and follow-up", "Every signal has an owner and a status, so nothing is noticed and then forgotten."],
  ["history", "Full audit trail", "Who corrected a label, changed a rule or exported data, with time and detail."],
  ["link", "Works with your tools", "Storefront widget, REST webhook, WooCommerce, Shopify and social inboxes."],
];
const FAQ = [
  ["Does SajiloSupport send replies by itself?", "No. It prepares a draft and your team reviews it. Fraud and refund decisions always need a person."],
  ["Which languages does it understand?", "Romanized Nepali, Nepali in Devanagari, Hindi, English, and messages that mix them."],
  ["Is the data on this website real?", "No. Everything in the demo is simulated, and every page says so. When you connect real sources, the banner turns off and all numbers come from your own conversations and orders."],
  ["Can I change the categories and urgency?", "Yes. The 13 starting categories and their urgency are editable in Settings. Fraud-Safety stays locked to Critical."],
  ["How do I connect my store?", "Use the storefront widget SDK, send events to the REST webhook, or connect WooCommerce, Shopify or your WhatsApp inbox. A built-in sandbox lets you test a payload first."],
  ["How do I know a number is trustworthy?", "Each metric shows its numerator, denominator, time window, segment and freshness. Anything that has not been evaluated says so instead of showing a made-up score."],
];

function Preview() {
  return (
    <div className="hero-preview" aria-label="Preview of the SajiloSupport work queue">
      <div className="card pv-queue">
        <div className="pv-head"><div><p className="eyebrow">YOUR QUEUE</p><h3>63 waiting for a reply</h3></div><span className="pv-start">Start with the first 10 <Icon name="arrow" size={14} /></span></div>
        <ul>
          <li className="conv sel"><span className="cv-top"><span className="mono">MSG-2291</span><span className="pill p-ai">Next</span><span className="pill p-critical">Critical</span></span><span className="cv-text">Mero account bata kasaile paisa nikalya jasto lagyo...</span><span className="cv-meta">Fraud-Safety · <span className="sla-overdue">Overdue by 6 min</span></span></li>
          <li className="conv"><span className="cv-top"><span className="mono">MSG-2290</span><span className="pill p-warning">High</span></span><span className="cv-text">Package aayo samana, tara 3 din late bhayo.</span><span className="cv-meta">Delivery · <span className="sla-risk">Due in 14 min</span></span></li>
          <li className="conv"><span className="cv-top"><span className="mono">MSG-2287</span><span className="pill p-warning">High</span></span><span className="cv-text">Payment failed tara bank bata paisa katyo</span><span className="cv-meta">Payment · <span className="sla-ok">Due in 41 min</span></span></li>
        </ul>
      </div>
      <div className="card pv-signal">
        <span className="sig-icon t-critical"><Icon name="truck" size={18} /></span>
        <div><strong>Late beyond promised window</strong><small>14.2 / 1,000 delivered orders vs 8.7 baseline</small><small>Hub A · evening · Courier X</small></div>
        <b className="sig-delta critical">+63%</b>
      </div>
      <div className="card pv-bulk"><Icon name="layers" size={18} /><div><strong>11 more ask the same thing</strong><small>One reviewed reply, sent to all</small></div><span className="btn sm primary">Reply to all 12</span></div>
    </div>
  );
}

export default function Landing() {
  return (
    <div className="site">
      <a className="skip" href="#main">Skip to content</a>
      <header className="site-nav">
        <div className="wrap nav-row">
          <Logo />
          <nav aria-label="Primary" className="site-links"><a href="#why">Why it works</a><a href="#how">How it works</a><a href="#features">Features</a><a href="#faq">FAQ</a></nav>
          <div className="nav-cta"><Link to="/app/overview" className="btn quiet">View demo</Link><Link to="/login" className="btn">Log in</Link><Link to="/signup" className="btn primary">Get started</Link></div>
        </div>
      </header>

      <main id="main">
        <section className="hero">
          <div className="wrap hero-grid">
            <div>
              <p className="pill p-info hero-pill"><span className="pdot" />Built for online stores in Nepal</p>
              <h1>Know who to reply to first. Fix what keeps going wrong.</h1>
              <p className="lead">SajiloSupport reads every customer message in Nepali, Hindi and English, groups the same problem together and puts the most urgent conversation at the top, so your team never has to scan a list again.</p>
              <div className="hero-cta"><Link to="/signup" className="btn primary lg">Create your account <Icon name="arrow" size={16} /></Link><Link to="/app/overview" className="btn lg"><Icon name="play" size={14} /> Explore the demo dashboard</Link></div>
              <p className="fine">The demo uses simulated data. No setup needed.</p>
            </div>
            <Preview />
          </div>
        </section>

        <section id="why" className="section">
          <div className="wrap">
            <p className="eyebrow center-t">WHY IT WORKS</p>
            <h2 className="center-t">A calmer day for the person running support</h2>
            <p className="sec-sub center-t">You should not have to read hundreds of messages to find the three that matter. SajiloSupport does the sorting, so you can do the helping.</p>
            <div className="grid-3">{PROBLEMS.map((p) => <article className="card feat-card" key={p.title}><span className="feat-icon"><Icon name={p.icon} size={20} /></span><h3>{p.title}</h3><p>{p.text}</p></article>)}</div>
          </div>
        </section>

        <section id="how" className="section alt">
          <div className="wrap">
            <p className="eyebrow center-t">HOW IT WORKS</p>
            <h2 className="center-t">From first message to proven fix</h2>
            <ol className="steps">{STEPS.map(([t, d], i) => <li key={t}><span className="step-n">{i + 1}</span><h3>{t}</h3><p>{d}</p></li>)}</ol>
          </div>
        </section>

        <section id="features" className="section">
          <div className="wrap">
            <p className="eyebrow center-t">EVERYTHING IN ONE PLACE</p>
            <h2 className="center-t">Built for people who solve problems all day</h2>
            <div className="grid-4">{FEATURES.map(([ic, t, d]) => <article className="card feat-card sm" key={t}><span className="feat-icon"><Icon name={ic} size={18} /></span><h3>{t}</h3><p>{d}</p></article>)}</div>
          </div>
        </section>

        <section className="section alt">
          <div className="wrap honest">
            <div>
              <p className="eyebrow">HONEST BY DESIGN</p>
              <h2>Every number shows where it came from</h2>
              <p className="sec-sub left">No unexplained scores. No made-up accuracy. When something has not been measured, SajiloSupport says so.</p>
              <ul className="ticks"><li><Icon name="check" size={16} />Numerator, denominator, window and freshness on every metric</li><li><Icon name="check" size={16} />Demo data is always labelled</li><li><Icon name="check" size={16} />A person decides on fraud and refunds</li><li><Icon name="check" size={16} />Associations are never presented as proof of cause</li></ul>
            </div>
            <article className="card insight demo-insight">
              <div className="ins-top"><span className="sig-icon t-critical"><Icon name="truck" size={18} /></span><span className="sig-delta critical">{"\u2197"} +63%</span></div>
              <p className="ins-cat">DELIVERY</p><h3>Late beyond promised window</h3>
              <p className="ins-rate"><strong>14.2</strong> / 1,000 delivered orders</p>
              <p className="ins-sub">312 complaint conversations · 21,970 delivered orders · baseline 8.7</p>
              <p className="ins-seg"><Icon name="pin" size={13} /> Hub A · evening orders · Courier X</p>
              <div className="ins-foot"><span className="mono">Confidence 0.87 · last 7 days</span><span className="link">View evidence {"\u2192"}</span></div>
            </article>
          </div>
        </section>

        <section id="faq" className="section">
          <div className="wrap narrow">
            <p className="eyebrow center-t">QUESTIONS</p>
            <h2 className="center-t">Things people ask first</h2>
            <div className="faq">{FAQ.map(([q, a]) => <details key={q}><summary>{q}<Icon name="chevD" size={16} /></summary><p>{a}</p></details>)}</div>
          </div>
        </section>

        <section className="cta-band">
          <div className="wrap cta-row"><div><h2>Start your first calm morning</h2><p>Open the demo, or create an account and connect your first source.</p></div><div className="row"><Link to="/signup" className="btn primary lg">Create your account</Link><Link to="/app/overview" className="btn lg ghost-light">Explore the demo</Link></div></div>
        </section>
      </main>

      <footer className="site-footer">
        <div className="wrap foot-row"><Logo dark /><nav aria-label="Footer"><Link to="/login">Log in</Link><Link to="/signup">Create account</Link><Link to="/app/overview">Demo dashboard</Link></nav><p>© 2026 SajiloSupport. Demo data is simulated.</p></div>
      </footer>
    </div>
  );
}
