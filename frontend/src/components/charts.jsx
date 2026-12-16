import { useState } from "react";

/* Trend vs baseline, like the Issue Explorer design. All colours come from CSS variables. */
export function TrendChart({ data, baseline, unit = "/ 1,000", height = 200, label }) {
  const W = 640, H = height, P = { l: 36, r: 16, t: 20, b: 26 };
  const [hover, setHover] = useState(null);
  const max = Math.max(baseline * 1.2, ...data.map((d) => d.value), 1) * 1.1;
  const x = (i) => P.l + (i * (W - P.l - P.r)) / (data.length - 1 || 1);
  const y = (v) => P.t + (1 - v / max) * (H - P.t - P.b);
  const line = data.map((d, i) => `${i ? "L" : "M"}${x(i)},${y(d.value)}`).join(" ");
  const area = `${line} L${x(data.length - 1)},${H - P.b} L${x(0)},${H - P.b} Z`;
  const onMove = (e) => {
    const r = e.currentTarget.getBoundingClientRect();
    const px = ((e.clientX - r.left) / r.width) * W;
    setHover(Math.max(0, Math.min(data.length - 1, Math.round(((px - P.l) / (W - P.l - P.r)) * (data.length - 1)))));
  };
  const last = data.length - 1;
  return (
    <div className="chart">
      <svg viewBox={`0 0 ${W} ${H}`} role="img" aria-label={label} tabIndex={0} onMouseMove={onMove} onMouseLeave={() => setHover(null)} onFocus={() => setHover(last)} onBlur={() => setHover(null)}
        onKeyDown={(e) => { if (e.key === "ArrowLeft") setHover((h) => Math.max(0, (h ?? last) - 1)); if (e.key === "ArrowRight") setHover((h) => Math.min(last, (h ?? -1) + 1)); }}>
        {[0, 0.5, 1].map((t) => <line key={t} className="c-grid" x1={P.l} x2={W - P.r} y1={y(max * t)} y2={y(max * t)} />)}
        <path d={area} className="c-area" />
        <line className="c-base" x1={P.l} x2={W - P.r} y1={y(baseline)} y2={y(baseline)} strokeDasharray="5 4" />
        <text className="c-txt" x={P.l + 6} y={y(baseline) - 6}>baseline {baseline.toFixed(1)}</text>
        <path d={line} className="c-line" />
        {data.map((d, i) => (i % 3 === 0 || i === last) && <text key={i} className="c-txt" x={x(i)} y={H - 7} textAnchor="middle">{d.label}</text>)}
        <text className="c-val" x={x(last)} y={y(data[last].value) - 8} textAnchor="end">{data[last].value}</text>
        {hover !== null && <g><line className="c-hover" x1={x(hover)} x2={x(hover)} y1={P.t} y2={H - P.b} /><circle className="c-dot" cx={x(hover)} cy={y(data[hover].value)} r="5" /></g>}
      </svg>
      <p className="chart-read" aria-live="polite">{hover !== null ? <><strong>{data[hover].value}</strong> {unit} on {data[hover].label} · {data[hover].n} conversations</> : "Hover or use arrow keys to read a day"}</p>
    </div>
  );
}
export function Spark({ values, width = 84, height = 26, tone = "primary", label }) {
  const max = Math.max(1, ...values);
  const pts = values.map((v, i) => `${(i * (width - 4)) / (values.length - 1 || 1) + 2},${height - 3 - (v / max) * (height - 6)}`).join(" ");
  return <svg width={width} height={height} viewBox={`0 0 ${width} ${height}`} role="img" aria-label={label || "Trend"}><polyline points={pts} className={`spark s-${tone}`} /></svg>;
}
export function HBars({ rows }) {
  const max = Math.max(1, ...rows.map((r) => r.rate));
  return (
    <ul className="hbars">
      {rows.map((r) => (
        <li key={r.name}>
          <span className="hb-name">{r.name}</span>
          <span className="hb-track"><span className={`hb-fill hb-${r.name.toLowerCase()}`} style={{ width: `${(r.rate / max) * 100}%` }} /></span>
          <span className="hb-val"><strong>{r.rate.toFixed(1)}</strong><small>/ 1,000 {r.unit}</small></span>
        </li>
      ))}
    </ul>
  );
}
export function Ring({ value, max, size = 92, label, children }) {
  const R = 38, C = 2 * Math.PI * R, p = max ? Math.min(1, value / max) : 0;
  return (
    <div className="ring" style={{ width: size, height: size }}>
      <svg viewBox="0 0 92 92" width={size} height={size} role="img" aria-label={label}>
        <circle cx="46" cy="46" r={R} className="ring-bg" /><circle cx="46" cy="46" r={R} className="ring-fg" strokeDasharray={`${C * p} ${C}`} transform="rotate(-90 46 46)" />
      </svg>
      <div className="ring-in">{children}</div>
    </div>
  );
}
