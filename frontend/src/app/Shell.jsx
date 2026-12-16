import { useEffect, useMemo, useRef, useState } from "react";
import { NavLink, Link, Outlet, useLocation, useNavigate } from "react-router-dom";
import Icon from "../components/Icon.jsx";
import { Modal, Pill, Toasts, UrgencyPill } from "../components/ui.jsx";
import { useStore } from "../store.jsx";
import { StoreProvider } from "../store.jsx";
import { WORKSPACE, USER, CLUSTERS, CHANNELS } from "../data/demo.js";
import { RANGES, ago } from "../lib/analytics.js";
import { signOut } from "../lib/session.js";
import Boot from "./Boot.jsx";

export const NAV = [
  ["WORKSPACE", [["Overview", "/app/overview"], ["Live Inbox", "/app/live-inbox"], ["Issue Explorer", "/app/issue-explorer"]]],
  ["OPERATIONS", [["Delivery", "/app/delivery"], ["Payments", "/app/payments"], ["Returns & Refunds", "/app/returns"], ["Products", "/app/products"], ["Sellers", "/app/sellers"], ["Locations", "/app/locations"]]],
  ["INTELLIGENCE", [["Root Causes", "/app/root-causes"], ["Alerts", "/app/alerts"], ["Model QA", "/app/model-qa"]]],
  ["ADMINISTRATION", [["Settings & Audit", "/app/settings"]]],
];
const PAGES = NAV.flatMap(([, items]) => items);

function usePop() {
  const [open, setOpen] = useState(false);
  const ref = useRef(null);
  useEffect(() => {
    if (!open) return;
    const click = (e) => { if (ref.current && !ref.current.contains(e.target)) setOpen(false); };
    const key = (e) => { if (e.key === "Escape") setOpen(false); };
    document.addEventListener("mousedown", click); document.addEventListener("keydown", key);
    return () => { document.removeEventListener("mousedown", click); document.removeEventListener("keydown", key); };
  }, [open]);
  return [open, setOpen, ref];
}

function Sidebar({ mobileOpen, setMobileOpen }) {
  const { messages, alertCount, theme, setTheme, real } = useStore();
  const nav = useNavigate();
  const [menu, setMenu, ref] = usePop();
  const crit = messages.filter((m) => (m.status === "New" || m.status === "Open") && m.urgency === "Critical").length;
  return (
    <>
      <aside className={`sidebar ${mobileOpen ? "open" : ""}`} aria-label="Main">
        <Link to="/app/overview" className="brand"><span className="brand-mark" aria-hidden="true">S</span><span className="brand-text"><span className="name">SajiloSupport</span><span className="sub">INTELLIGENCE</span></span></Link>
        <div className="workspace-card"><span className="workspace-icon" aria-hidden="true"><Icon name="store" size={15} /></span><span><span className="workspace-name">{WORKSPACE.name}</span><span className="workspace-sub">{WORKSPACE.sub}</span></span></div>
        <nav aria-label="Pages" className="nav-scroll">
          {NAV.map(([group, items]) => (
            <div className="nav-group" key={group}>
              <p className="nav-group-label">{group}</p>
              {items.map(([label, to]) => (
                <NavLink key={to} to={to} className={({ isActive }) => `nav-item ${isActive ? "active" : ""}`} onClick={() => setMobileOpen(false)}>
                  <span className="dot" aria-hidden="true" />{label}
                  {label === "Alerts" && alertCount > 0 && <span className="nbadge" aria-label={`${alertCount} open alerts`}>{alertCount}</span>}
                  {label === "Live Inbox" && crit > 0 && <span className="nbadge soft" aria-label={`${crit} critical conversations waiting`}>{crit}</span>}
                </NavLink>
              ))}
            </div>
          ))}
        </nav>
        <div className="sidebar-footer" ref={ref}>
          <button type="button" className="user-btn" onClick={() => setMenu(!menu)} aria-haspopup="menu" aria-expanded={menu}>
            <span className="avatar">{USER.initials}</span>
            <span className="who-wrap"><span className="who">{USER.name}</span><span className="role">{USER.role}</span></span>
            <Icon name="chevD" size={14} />
          </button>
          {menu && (
            <div className="popover up" role="menu">
              <Link to="/app/settings" role="menuitem" className="pop-link" onClick={() => setMenu(false)}>Settings & Audit</Link>
              <button type="button" role="menuitem" className="pop-link" onClick={() => { setTheme(theme === "dark" ? "light" : "dark"); setMenu(false); }}>{theme === "dark" ? "Switch to light mode" : "Switch to dark mode"}</button>
              <button type="button" role="menuitem" className="pop-link" onClick={() => { setMenu(false); if (real) signOut(); else nav("/login"); }}>Log out</button>
            </div>
          )}
        </div>
      </aside>
      {mobileOpen && <button className="scrim" aria-label="Close menu" onClick={() => setMobileOpen(false)} />}
    </>
  );
}

function Topbar({ openMenu }) {
  const { range, setRange, filters, setFilters, theme, setTheme, setPaletteOpen, openSignals, ruleAlerts, now, live, setLive, conn } = useStore();
  const [rOpen, setR, rRef] = usePop();
  const [fOpen, setF, fRef] = usePop();
  const [nOpen, setN, nRef] = usePop();
  const nf = (filters.channel ? 1 : 0) + (filters.lang ? 1 : 0);
  const alerts = [...openSignals.map((s) => ({ key: s.id, sev: s.severity, text: s.name })), ...ruleAlerts.active.map((a) => ({ key: a.key, sev: a.severity, text: a.title }))].slice(0, 4);
  return (
    <header className="topbar">
      <button type="button" className="icon-btn menu-btn" onClick={openMenu} aria-label="Open menu"><Icon name="menu" /></button>
      <button type="button" className="search" onClick={() => setPaletteOpen(true)} aria-label="Search conversations, orders, issues or sellers. Shortcut Control K">
        <Icon name="search" size={15} /><span>Search conversations, orders, issues or sellers...</span><kbd>Ctrl K</kbd>
      </button>
      <div className="pop-wrap" ref={rRef}>
        <button type="button" className="topbar-pill" aria-haspopup="listbox" aria-expanded={rOpen} onClick={() => setR(!rOpen)}><Icon name="calendar" size={15} />{RANGES[range].label}<Icon name="chevD" size={13} /></button>
        {rOpen && <div className="popover" role="listbox">{Object.entries(RANGES).map(([k, v]) => <button key={k} type="button" role="option" aria-selected={range === k} className={`pop-link ${range === k ? "sel" : ""}`} onClick={() => { setRange(k); setR(false); }}>{v.label}{range === k && <Icon name="check" size={14} />}</button>)}<p className="pop-note">Rates always use a 7 day window with its own denominator.</p></div>}
      </div>
      <div className="pop-wrap" ref={fRef}>
        <button type="button" className="topbar-pill" aria-haspopup="dialog" aria-expanded={fOpen} onClick={() => setF(!fOpen)}><Icon name="filter" size={15} /><span className="lbl">Filters</span>{nf > 0 && <span className="nbadge soft">{nf}</span>}</button>
        {fOpen && (
          <div className="popover wide-pop" role="dialog" aria-label="Filters">
            <div className="field"><label htmlFor="f-ch">Source channel</label><select id="f-ch" value={filters.channel} onChange={(e) => setFilters({ ...filters, channel: e.target.value })}><option value="">All channels</option>{CHANNELS.map((c) => <option key={c}>{c}</option>)}</select></div>
            <div className="field"><label htmlFor="f-lg">Language</label><select id="f-lg" value={filters.lang} onChange={(e) => setFilters({ ...filters, lang: e.target.value })}><option value="">All languages</option>{["Roman Nepali", "Nepali (Devanagari)", "Hindi", "English", "Mixed"].map((c) => <option key={c}>{c}</option>)}</select></div>
            <p className="pop-note">Filters apply to conversation lists. Rates keep their full denominators so they stay comparable.</p>
            <button type="button" className="btn sm" onClick={() => setFilters({ channel: "", lang: "" })}>Clear filters</button>
          </div>
        )}
      </div>
      <span className="spacer" />
      <button type="button" className={`live ${live ? "on" : ""}`} aria-pressed={live} onClick={() => setLive(!live)} title={live ? "Pause live updates" : "Resume live updates"}><span className="ldot" aria-hidden="true" />{!live ? "Paused" : conn === "error" ? "Reconnecting" : "Live"}</button>
      <button type="button" className="icon-btn" aria-label={theme === "dark" ? "Switch to light mode" : "Switch to dark mode"} onClick={() => setTheme(theme === "dark" ? "light" : "dark")}><Icon name={theme === "dark" ? "sun" : "moon"} size={16} /></button>
      <div className="pop-wrap" ref={nRef}>
        <button type="button" className="icon-btn" aria-label={`Notifications, ${alerts.length} open`} aria-haspopup="dialog" aria-expanded={nOpen} onClick={() => setN(!nOpen)}><Icon name="bell" size={16} />{alerts.length > 0 && <span className="bell-dot" aria-hidden="true" />}</button>
        {nOpen && (
          <div className="popover right wide-pop" role="dialog" aria-label="Notifications">
            <p className="pop-title">Needs your attention</p>
            {alerts.length === 0 && <p className="pop-note">All clear. No open alerts.</p>}
            {alerts.map((a) => <Link key={a.key} to="/app/alerts" className="pop-alert" onClick={() => setN(false)}><Pill kind={a.sev === "critical" ? "critical" : a.sev === "info" ? "info" : "warning"}>{a.sev === "critical" ? "Critical" : a.sev === "info" ? "Info" : "Warning"}</Pill><span>{a.text}</span></Link>)}
            <Link to="/app/alerts" className="pop-link" onClick={() => setN(false)}>Open Alerts <Icon name="arrow" size={14} /></Link>
          </div>
        )}
      </div>
      <span className="avatar-sm" aria-hidden="true">{USER.initials}</span>
    </header>
  );
}

function Palette() {
  const { messages, setPaletteOpen, now } = useStore();
  const nav = useNavigate();
  const [q, setQ] = useState("");
  const [i, setI] = useState(0);
  const items = useMemo(() => {
    const t = q.trim().toLowerCase();
    const pages = PAGES.filter(([l]) => !t || l.toLowerCase().includes(t)).map(([l, to]) => ({ k: `p${to}`, group: "Pages", label: l, to }));
    const issues = t ? CLUSTERS.filter((c) => c.name.toLowerCase().includes(t)).map((c) => ({ k: `c${c.id}`, group: "Issues", label: c.name, to: `/app/issue-explorer?cluster=${c.id}` })) : [];
    const convs = t ? messages.filter((m) => `${m.text} ${m.customer.name} ${m.order.id || ""} ${m.id}`.toLowerCase().includes(t)).slice(0, 6).map((m) => ({ k: m.id, group: "Conversations", label: m.text, sub: `${m.id} · ${m.customer.name} · ${ago(m.createdAt, now)}`, to: `/app/live-inbox?id=${m.id}` })) : [];
    return [...pages, ...issues, ...convs];
  }, [q, messages, now]);
  useEffect(() => setI(0), [q]);
  const go = (it) => { if (!it) return; setPaletteOpen(false); nav(it.to); };
  return (
    <div className="modal-back top" onMouseDown={(e) => e.target === e.currentTarget && setPaletteOpen(false)}>
      <div className="modal palette" role="dialog" aria-modal="true" aria-label="Search">
        <div className="pal-input"><Icon name="search" size={18} />
          <input autoFocus aria-label="Search pages, issues and conversations" placeholder="Search pages, issues, conversations, order IDs" value={q} onChange={(e) => setQ(e.target.value)}
            onKeyDown={(e) => { if (e.key === "Escape") setPaletteOpen(false); if (e.key === "ArrowDown") { e.preventDefault(); setI((x) => Math.min(items.length - 1, x + 1)); } if (e.key === "ArrowUp") { e.preventDefault(); setI((x) => Math.max(0, x - 1)); } if (e.key === "Enter") go(items[i]); }} /></div>
        <ul className="pal-list" role="listbox">
          {items.length === 0 && <li className="pal-empty">No results. Try a customer name, an order ID or a word from the message.</li>}
          {items.map((it, idx) => (
            <li key={it.k} role="option" aria-selected={idx === i}>
              {(idx === 0 || items[idx - 1].group !== it.group) && <p className="pal-group">{it.group}</p>}
              <button type="button" className={`pal-item ${idx === i ? "on" : ""}`} onMouseEnter={() => setI(idx)} onClick={() => go(it)}><span className="pal-label">{it.label}</span>{it.sub && <small>{it.sub}</small>}</button>
            </li>
          ))}
        </ul>
        <p className="pal-foot"><kbd>↑</kbd> <kbd>↓</kbd> to move <kbd>Enter</kbd> to open <kbd>Esc</kbd> to close</p>
      </div>
    </div>
  );
}

function PolicyModal() {
  const { setPolicyOpen } = useStore();
  return (
    <Modal title="Real data policy" onClose={() => setPolicyOpen(false)} footer={<><Link to="/app/settings" className="btn" onClick={() => setPolicyOpen(false)}>Open sources</Link><button type="button" className="btn primary" onClick={() => setPolicyOpen(false)}>Got it</button></>}>
      <p>Everything you see in this workspace is <b>simulated</b>. The customers, conversations, orders, sellers and rates were generated to review the product. No real customer is shown.</p>
      <h3>When you connect real data</h3>
      <ul className="plain-list">
        <li>This banner turns off and every metric is computed from your own conversations and orders.</li>
        <li>Each metric keeps its context: numerator, denominator, time window, segment and freshness.</li>
        <li>Phone numbers can be hidden, and you choose how long conversations are kept (Settings, Access and retention).</li>
        <li>Fraud and refund decisions always need a person. The model only flags and suggests.</li>
        <li>Associations on the Root Causes page are statistical, not proof of cause.</li>
      </ul>
    </Modal>
  );
}

function Shell() {
  const { paletteOpen, setPaletteOpen, policyOpen } = useStore();
  const [mobile, setMobile] = useState(false);
  const loc = useLocation();
  useEffect(() => { window.scrollTo(0, 0); }, [loc.pathname]);
  useEffect(() => {
    const k = (e) => {
      const t = e.target.tagName;
      if ((e.key === "k" && (e.ctrlKey || e.metaKey)) || (e.key === "/" && t !== "INPUT" && t !== "TEXTAREA" && t !== "SELECT")) { e.preventDefault(); setPaletteOpen(true); }
    };
    window.addEventListener("keydown", k);
    return () => window.removeEventListener("keydown", k);
  }, [setPaletteOpen]);
  return (
    <div className="figma-frame">
      <a className="skip" href="#content">Skip to content</a>
      <Sidebar mobileOpen={mobile} setMobileOpen={setMobile} />
      <div className="main">
        <Topbar openMenu={() => setMobile(true)} />
        <main id="content" className="content"><Outlet /></main>
      </div>
      {paletteOpen && <Palette />}
      {policyOpen && <PolicyModal />}
      <Toasts />
    </div>
  );
}
export default function AppShell() { return <Boot>{(boot) => <StoreProvider boot={boot}><Shell /></StoreProvider>}</Boot>; }
