import { useEffect, useRef } from "react";
import Icon from "./Icon.jsx";
import { useStore } from "../store.jsx";

export const Pill = ({ kind = "neutral", children, dot }) => <span className={`pill p-${kind}`}>{dot && <span className="pdot" aria-hidden="true" />}{children}</span>;
export const urgKind = (u) => ({ Critical: "critical", High: "warning", Medium: "info", Low: "neutral" }[u]);
export const UrgencyPill = ({ u }) => <Pill kind={urgKind(u)}>{u}</Pill>;
export const statusKind = (k) => ({ critical: "critical", warning: "warning", watching: "warning", healthy: "success", low: "neutral" }[k]);
export const SegStatus = ({ s }) => <Pill kind={statusKind(s.key)}>{s.label}</Pill>;
export const SlaPill = ({ s }) => (s.state === "met" ? <Pill kind="success">Responded</Pill> : <Pill kind={s.state === "overdue" ? "critical" : s.state === "risk" ? "warning" : "neutral"}>{s.label}</Pill>);

export function DemoBanner() {
  const { setPolicyOpen, real, can, conn } = useStore();
  if (real) {
    // Real data: no demo banner. Say it when this person cannot change anything or the server cannot be reached.
    if (conn === "error") return <div className="demo-banner" role="alert"><span className="dot" aria-hidden="true" /><p><b>Cannot reach the server.</b> What you see may be out of date. We keep trying.</p></div>;
    if (!can.work) return <div className="demo-banner" role="note"><span className="dot" aria-hidden="true" /><p><b>Read only.</b> Your role is Viewer. Ask an Admin if you need to reply or change things.</p></div>;
    return null;
  }
  return (
    <div className="demo-banner" role="note">
      <span className="dot" aria-hidden="true" />
      <p><b>DEMO DATA</b> {"\u2014"} these conversations, events and metrics are simulated for product review.</p>
      <button type="button" className="btn sm" onClick={() => setPolicyOpen(true)}>View real data policy</button>
    </div>
  );
}
export function PageHeader({ crumb, title, meta, children, noBanner }) {
  return (
    <>
      <header className="page-head">
        <div>
          <p className="breadcrumb">OPERATIONS INTELLIGENCE / <b>{(crumb || title).toUpperCase()}</b></p>
          <h1>{title}</h1>
          {meta && <p className="meta">{meta}</p>}
        </div>
        <div className="head-actions">{children}</div>
      </header>
      {!noBanner && <DemoBanner />}
    </>
  );
}
export const Btn = ({ kind = "", sm, icon, children, className = "", ...p }) => <button type="button" className={`btn ${kind} ${sm ? "sm" : ""} ${className}`.replace(/\s+/g, " ").trim()} {...p}>{icon && <Icon name={icon} size={sm ? 14 : 16} />}{children}</button>;

export function Panel({ eyebrow, title, right, children, className = "", pad = true }) {
  return (
    <section className={`card panel ${pad ? "" : "nopad"} ${className}`}>
      {(eyebrow || title || right) && (
        <div className="panel-head">
          <div>{eyebrow && <p className="eyebrow">{eyebrow}</p>}{title && <h2>{title}</h2>}</div>
          {right && <div className="panel-right">{right}</div>}
        </div>
      )}
      {children}
    </section>
  );
}
export function Kpi({ label, value, sub, icon, tone = "info", children }) {
  return (
    <div className="card kpi">
      <div className="kpi-top"><span className="kpi-label">{label}</span>{icon && <span className={`kpi-icon t-${tone}`}><Icon name={icon} size={15} /></span>}</div>
      <p className="kpi-value">{value}</p>
      {sub && <p className="kpi-sub">{sub}</p>}
      {children}
    </div>
  );
}
export function Delta({ pct, goodWhen = "down", suffix = "" }) {
  const dir = pct > 0 ? "up" : pct < 0 ? "down" : "flat";
  const good = dir === "flat" ? "flat" : dir === goodWhen ? "good" : "bad";
  return <span className={`delta d-${good}`}>{dir === "up" ? "\u2191" : dir === "down" ? "\u2193" : "\u2192"} {pct > 0 ? "+" : ""}{pct}%{suffix}</span>;
}
export function Chips({ value, onChange, options, label }) {
  return (
    <div className="chips" role="group" aria-label={label}>
      {options.map(([v, text, count]) => (
        <button key={v} type="button" aria-pressed={value === v} className={`chip ${value === v ? "on" : ""}`} onClick={() => onChange(v)}>{text}{count !== undefined && <span className="chip-n">{count}</span>}</button>
      ))}
    </div>
  );
}
export function Tabs({ value, onChange, tabs, label }) {
  return (
    <div className="tabs" role="tablist" aria-label={label}>
      {tabs.map(([k, text]) => <button key={k} role="tab" type="button" aria-selected={value === k} className={value === k ? "on" : ""} onClick={() => onChange(k)}>{text}</button>)}
    </div>
  );
}
export function Select({ label, value, onChange, options, all, id, hideLabel }) {
  const uid = id || `sel-${label.replace(/\W+/g, "")}`;
  return (
    <div className="field">
      <label htmlFor={uid} className={hideLabel ? "sr" : ""}>{label}</label>
      <select id={uid} value={value ?? ""} onChange={(e) => onChange(e.target.value)}>
        {all !== undefined && <option value="">{all}</option>}
        {options.map((o) => (Array.isArray(o) ? <option key={o[0]} value={o[0]}>{o[1]}</option> : <option key={o}>{o}</option>))}
      </select>
    </div>
  );
}
export function Empty({ icon = "check", title, children, action }) {
  return (
    <div className="empty">
      <span className="empty-icon"><Icon name={icon} size={26} /></span>
      <h3>{title}</h3>
      {children && <p>{children}</p>}
      {action}
    </div>
  );
}
export function Progress({ value, max, label }) {
  const p = max ? Math.min(100, Math.round((value / max) * 100)) : 0;
  return <div className="progress" role="progressbar" aria-valuemin={0} aria-valuemax={max} aria-valuenow={value} aria-label={label}><span style={{ width: `${p}%` }} /></div>;
}
export function Modal({ title, onClose, children, wide, footer }) {
  const ref = useRef(null);
  useEffect(() => {
    const prev = document.activeElement;
    ref.current?.focus();
    const onKey = (e) => { if (e.key === "Escape") onClose(); };
    document.addEventListener("keydown", onKey);
    return () => { document.removeEventListener("keydown", onKey); prev?.focus?.(); };
  }, [onClose]);
  return (
    <div className="modal-back" onMouseDown={(e) => e.target === e.currentTarget && onClose()}>
      <div className={`modal ${wide ? "wide" : ""}`} role="dialog" aria-modal="true" aria-label={title} tabIndex={-1} ref={ref}>
        <header className="modal-head"><h2>{title}</h2><button type="button" className="icon-btn" aria-label="Close" onClick={onClose}><Icon name="x" /></button></header>
        <div className="modal-body">{children}</div>
        {footer && <footer className="modal-foot">{footer}</footer>}
      </div>
    </div>
  );
}
export function Toasts() {
  const { toasts, dismissToast } = useStore();
  return (
    <div className="toasts" role="status" aria-live="polite">
      {toasts.slice(-3).map((t) => (
        <div className="toast" key={t.id}>
          <Icon name="check" size={16} /><span>{t.text}</span>
          {t.undo && <button type="button" className="toast-undo" onClick={() => { t.undo(); dismissToast(t.id); }}>Undo</button>}
          <button type="button" className="toast-x" aria-label="Dismiss" onClick={() => dismissToast(t.id)}><Icon name="x" size={14} /></button>
        </div>
      ))}
    </div>
  );
}
export const Avatar = ({ name, size = 28 }) => <span className="avatar-s" style={{ width: size, height: size, fontSize: size * 0.4 }} aria-hidden="true">{name.split(" ").map((p) => p[0]).join("").slice(0, 2)}</span>;
export function Table({ cols, rows, onRow, empty }) {
  return (
    <div className="table-wrap">
      <table className="table">
        <thead><tr>{cols.map((c) => <th key={c.h} className={c.num ? "num" : ""}>{c.h}</th>)}</tr></thead>
        <tbody>
          {rows.length === 0 && <tr><td colSpan={cols.length} className="muted center">{empty || "Nothing to show."}</td></tr>}
          {rows.map((r, i) => <tr key={r.key ?? i} className={onRow ? "click" : ""} onClick={onRow ? () => onRow(r) : undefined}>{cols.map((c) => <td key={c.h} className={c.num ? "num" : ""}>{c.c(r)}</td>)}</tr>)}
        </tbody>
      </table>
    </div>
  );
}
