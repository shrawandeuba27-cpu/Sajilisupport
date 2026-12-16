import { inWin } from "./analytics.js";
import { slaState, needsReply } from "./analytics.js";

// Queue and system alerts, evaluated from the live data. Pure function: easy to move to your backend.
export function evaluate(messages, rules, now, settings) {
  const out = [];
  const add = (ruleId, severity, key, title, detail, ev, count = ev.length) => out.push({ key, ruleId, severity, title, detail, count, evidence: ev.slice(0, 3) });
  const open = messages.filter(needsReply);
  const last = inWin(messages, now, 1, 0);
  const sla = settings.sla;
  if (rules["critical-waiting"].enabled) {
    const ev = open.filter((m) => m.urgency === "Critical");
    if (ev.length >= rules["critical-waiting"].threshold) add("critical-waiting", "critical", "critical-waiting", `${ev.length} critical conversations are waiting`, "Reply to the oldest critical conversations first.", ev);
  }
  if (rules["fraud-flags"].enabled) {
    const ev = messages.filter((m) => m.fraud === "flagged");
    if (ev.length >= rules["fraud-flags"].threshold) add("fraud-flags", "critical", "fraud-flags", `${ev.length} fraud flags need a person to review`, "A person must decide each one. Nothing is blocked automatically.", ev);
  }
  if (rules["sla-overdue"].enabled) {
    const ev = open.filter((m) => slaState(m, now, sla).state === "overdue");
    if (ev.length >= rules["sla-overdue"].threshold) add("sla-overdue", "warning", "sla-overdue", `${ev.length} conversations are past their first-reply time`, "Sorted so the most overdue come first in the Live Inbox.", ev);
  }
  if (rules.unassigned.enabled) {
    const ev = open.filter((m) => !m.owner && now - m.createdAt.getTime() > rules.unassigned.minutes * 60000);
    if (ev.length >= rules.unassigned.threshold) add("unassigned", "warning", "unassigned", `${ev.length} conversations have had no owner for over ${rules.unassigned.minutes} minutes`, "Assign them or switch on auto-assign in Settings.", ev);
  }
  if (rules.source.enabled) settings.sources.filter((s) => s.status === "Needs attention").forEach((s) => add("source", "warning", `source:${s.id}`, `${s.name} needs attention`, "New conversations from this source may be missing.", [], 0));
  if (rules["low-confidence"].enabled && last.length >= 10) {
    const ev = last.filter((m) => m.confidence < 0.7), share = Math.round((ev.length / last.length) * 100);
    if (share >= rules["low-confidence"].threshold) add("low-confidence", "info", "low-confidence", `${share}% of conversations were labelled with low confidence`, "Review them in Model QA.", ev);
  }
  return out;
}

// Alert is held while acknowledged, snoozed or resolved, and returns if it gets clearly worse.
export function classify(alerts, state, now) {
  const act = [], held = [];
  alerts.forEach((a) => {
    const s = state[a.key];
    if (!s) return act.push({ ...a, status: "Active" });
    const worse = a.count >= Math.ceil(s.count * 1.5) + 1;
    if (s.status === "snoozed" && s.until > now && !worse) return held.push({ ...a, status: "Snoozed", s });
    if ((s.status === "acknowledged" || s.status === "resolved") && !worse) return held.push({ ...a, status: s.status === "resolved" ? "Resolved" : "Acknowledged", s });
    act.push({ ...a, status: worse ? "Worse" : "Active" });
  });
  const rank = { critical: 0, warning: 1, info: 2 };
  act.sort((a, b) => rank[a.severity] - rank[b.severity] || b.count - a.count);
  return { active: act, held };
}
