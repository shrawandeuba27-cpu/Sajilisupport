// DEMO seed data for settings, rules, outcomes and the audit log.
import { TAXONOMY, USER, AGENTS, mulberry32 } from "./demo.js";

export const ROLES = ["Admin", "Manager", "Agent", "Viewer"];

export const RULE_DEFS = [
  { id: "critical-waiting", name: "Critical conversations waiting", desc: "Critical-urgency conversations nobody has replied to yet.", unit: "conversations", severity: "critical" },
  { id: "fraud-flags", name: "Fraud flags waiting for review", desc: "Fraud-Safety flags no person has reviewed. Nothing is blocked automatically.", unit: "flags", severity: "critical" },
  { id: "sla-overdue", name: "First-reply SLA overdue", desc: "Conversations still unanswered after their first-reply time limit.", unit: "conversations", severity: "warning" },
  { id: "unassigned", name: "Unassigned too long", desc: "Unanswered conversations with no owner for longer than the time limit.", unit: "conversations", severity: "warning", extra: { key: "minutes", label: "minutes" } },
  { id: "source", name: "Source needs attention", desc: "A connected source stopped syncing or lost access.", unit: "", severity: "warning" },
  { id: "low-confidence", name: "Low model confidence", desc: "Share of last 24 hour conversations the model labelled with under 70% confidence.", unit: "% of conversations", severity: "info" },
];
export const DEFAULT_RULES = {
  "critical-waiting": { enabled: true, threshold: 3, notify: { app: true, email: true, sms: false } },
  "fraud-flags": { enabled: true, threshold: 3, notify: { app: true, email: true, sms: true } },
  "sla-overdue": { enabled: true, threshold: 20, notify: { app: true, email: false, sms: false } },
  unassigned: { enabled: true, threshold: 10, minutes: 30, notify: { app: true, email: false, sms: false } },
  source: { enabled: true, threshold: 0, notify: { app: true, email: true, sms: false } },
  "low-confidence": { enabled: true, threshold: 15, notify: { app: true, email: false, sms: false } },
};

export const DEFAULT_SETTINGS = {
  workspace: { name: "DemoMart", size: "medium", operation: "Marketplace and own store", timezone: "Asia/Kathmandu", hoursStart: "09:00", hoursEnd: "18:00", workDays: ["Sun", "Mon", "Tue", "Wed", "Thu", "Fri"], digest: true, digestTime: "08:00", criticalEmail: true, quietOn: false, quietStart: "21:00", quietEnd: "07:00" },
  sources: [
    { id: "s1", name: "Storefront Widget SDK", detail: "Synced today: 184", kind: "globe", status: "Connected", channel: "widget" },
    { id: "s2", name: "Marketplace REST Webhook", detail: "Synced today: 98", kind: "link", status: "Connected", channel: "rest" },
    { id: "s3", name: "WhatsApp Business inbox", detail: "Synced today: 61", kind: "chat", status: "Connected", channel: "whatsapp" },
    { id: "s4", name: "WooCommerce / Shopify", detail: "Paused by user", kind: "box", status: "Paused" },
  ],
  taxonomy: TAXONOMY.map((t) => ({ ...t })),
  keywords: { Critical: "scam, fraud, hacked, nikalya, bina meri jankari", High: "refund, payment katyo, din vayo, damaged", Medium: "", Low: "thanks, dhanyabad, store kati baje" },
  minConfidence: 70,
  sla: { firstResponse: { Critical: 15, High: 60, Medium: 240, Low: 1440 }, assignMode: "least-open", escalateAfter: 60 },
  team: [
    { id: "u1", name: USER.name, email: "shrawan@demomart.example", role: "Admin", status: "Active" },
    { id: "u2", name: AGENTS[0], email: "priya@demomart.example", role: "Manager", status: "Active" },
    { id: "u3", name: AGENTS[1], email: "rajan@demomart.example", role: "Agent", status: "Active" },
    { id: "u4", name: AGENTS[2], email: "sunita@demomart.example", role: "Agent", status: "Active" },
    { id: "u5", name: AGENTS[3], email: "bikash@demomart.example", role: "Agent", status: "Active" },
  ],
  privacy: { retentionDays: "365", maskPhone: false, useCorrections: true },
  webhook: { url: "https://api.demomart.example/v1/classify/wh_9f2a7c", apiKey: "sk_demo_4f9a1c7e2b8d" },
  // Demo connections for the Enterprise API tab. The secrets are made up; real ones are created by your backend.
  enterprise: {
    connections: [
      { id: "wh_9f2a7c", name: "DemoMart marketplace webhook", authMode: "bearer", callbackUrl: "", signingSecret: "whsec_demo_0000000000000000000000", previous: null, apiKey: "sk_demo_4f9a1c7e2b8d", created: "2026-09-02", env: "Sandbox" },
      { id: "wh_3b7e51d0", name: "Large marketplace (example)", authMode: "signed", callbackUrl: "https://partner.example/hooks/sajilo", signingSecret: "whsec_demo_6c1f09b27a4d83e5c0be1127a9d4", previous: null, apiKey: "sk_test_demo_7d2e90b41c58", created: "2026-11-10", env: "Sandbox" },
    ],
  },
};

export const SIGNAL_SEED = {
  "late-window": { owner: null, status: "Open", notes: [] },
  "refund-status": { owner: AGENTS[0], status: "Investigating", notes: [] },
  "product-defect": { owner: AGENTS[1], status: "Investigating", notes: [] },
};
export const OUTCOME_SEED = [
  { id: "o1", date: "Sep 10", alert: "Payment timeout spike, Khalti", action: "Provider config rollback", before: "11.4 / 1,000", after: "5.2 / 1,000", result: "Improved" },
  { id: "o2", date: "Sep 4", alert: "Courier Y late-delivery cluster", action: "Added evening shift at Hub B", before: "13.1 / 1,000", after: "12.6 / 1,000", result: "No clear change" },
];

export function seedAudit(now) {
  const rnd = mulberry32(77);
  const actors = [USER.name, ...AGENTS, "System"];
  const T = [
    ["message", "Corrected category", (r) => `MSG-${1001 + Math.floor(r() * 1800)}: Delivery to Order`],
    ["message", "Confirmed fraud", (r) => `MSG-${1001 + Math.floor(r() * 1800)}`],
    ["message", "Marked as safe", (r) => `MSG-${1001 + Math.floor(r() * 1800)}`],
    ["message", "Reply sent", (r) => `MSG-${1001 + Math.floor(r() * 1800)}`],
    ["alert", "Acknowledged alert", () => "Refund status questions after provider change"],
    ["alert", "Assigned owner", () => "Repeated product-defect pattern to Rajan Thapa"],
    ["settings", "Updated SLA targets", () => "Critical first reply 20 to 15 min"],
    ["team", "Invited team member", () => "new.agent@demomart.example as Agent"],
    ["security", "Regenerated API key", () => "Old key stopped working"],
    ["export", "Exported issues CSV", () => "Last 7 days"],
    ["security", "Logged in", () => "Kathmandu, Nepal"],
  ];
  return Array.from({ length: 40 }, (_, i) => {
    const [type, action, d] = T[Math.floor(rnd() * T.length)];
    const actor = ["security", "team", "settings"].includes(type) ? (rnd() < 0.6 ? USER.name : AGENTS[0]) : actors[Math.floor(rnd() * actors.length)];
    return { id: `AUD-${900 + i}`, at: new Date(now - Math.pow(rnd(), 1.5) * 20 * 86400000 - i * 60000), actor, type, action, detail: d(rnd) };
  }).sort((a, b) => b.at - a.at);
}
