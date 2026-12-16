// DEMO DATA ONLY. Everything here is simulated for product review.
// Replace generateDataset() with calls to your Node/MongoDB API when you have real data.

export const DAY = 86400000;
export function mulberry32(a) {
  return function () {
    a |= 0; a = (a + 0x6d2b79f5) | 0;
    let t = Math.imul(a ^ (a >>> 15), 1 | a);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}
export const pick = (r, a) => a[Math.floor(r() * a.length)];
export function wpick(r, items, weights) {
  const total = weights.reduce((a, b) => a + b, 0);
  let x = r() * total;
  for (let i = 0; i < items.length; i++) { x -= weights[i]; if (x <= 0) return items[i]; }
  return items[items.length - 1];
}

export const WORKSPACE = { name: "DemoMart", sub: "Demo workspace" };
export const USER = { name: "Shrawan Deuba", first: "Shrawan", role: "Operations lead", initials: "SD" };
export const AGENTS = ["Priya Gurung", "Rajan Thapa", "Sunita Karki", "Bikash Rai"];
export const OWNERS = [USER.name, ...AGENTS];
export const URGENCIES = ["Critical", "High", "Medium", "Low"];
export const STATUSES = ["New", "Open", "Pending", "Resolved"];
export const TEAMS = ["Operations", "Payments", "Seller Success", "Trust & Safety", "Platform Support", "Customer Care"];

// 13 classes from the Master Build Prompt. Fraud-Safety is locked to Critical.
export const TAXONOMY = [
  { name: "Fraud-Safety", urgency: "Critical", team: "Trust & Safety", locked: true },
  { name: "Delivery", urgency: "High", team: "Operations" },
  { name: "Payment", urgency: "High", team: "Payments" },
  { name: "Account", urgency: "High", team: "Platform Support" },
  { name: "Refund", urgency: "Medium", team: "Payments" },
  { name: "Cancellation", urgency: "Medium", team: "Customer Care" },
  { name: "Return", urgency: "Medium", team: "Operations" },
  { name: "Product", urgency: "Medium", team: "Seller Success" },
  { name: "Seller", urgency: "Medium", team: "Seller Success" },
  { name: "Technical-Platform", urgency: "Medium", team: "Platform Support" },
  { name: "Order", urgency: "Low", team: "Operations" },
  { name: "Pricing-Promotion", urgency: "Low", team: "Customer Care" },
  { name: "Other", urgency: "Low", team: "Customer Care" },
];
export const CATEGORY = Object.fromEntries(TAXONOMY.map((t) => [t.name, t]));

export const HUBS = {
  A: { city: "Kathmandu", pos: [52, 48] },
  B: { city: "Pokhara", pos: [34, 40] },
  C: { city: "Biratnagar", pos: [84, 62] },
  D: { city: "Butwal", pos: [18, 64] },
};
// [hub, courier, delivered orders in a 7 day window]
export const HUB_COURIER = [["A", "X", 6210], ["A", "Y", 3120], ["B", "X", 5480], ["C", "Z", 4760], ["D", "Y", 2400]];
export const PROVIDERS = [["eSewa", 6140], ["Khalti", 3920], ["Cash on delivery", 2250]];
export const VOLUME_FLOOR = 3000; // segments below this are "low volume" and never alert

export const PRODUCTS = [
  { sku: "KET-240", name: "Kettle Electric 240", seller: "MeroHome", units: 1913, price: 3200 },
  { sku: "GS-WR-41", name: "Windrunner Shoes Size 41", seller: "Himalayan Kicks Official", units: 2840, price: 2850 },
  { sku: "DELL-9530", name: "Dell XPS 15 9530", seller: "KTM Electronics Hub", units: 412, price: 214000 },
  { sku: "CSH-PSH-01", name: "Cashmere Pashmina Shawl", seller: "Nepal Craft & Handlooms", units: 980, price: 6800 },
  { sku: "KUR-110", name: "Cotton Kurta Set", seller: "Thamel Threads", units: 5700, price: 1900 },
  { sku: "PH-CV-22", name: "Phone Cover Pro", seller: "Pokhara Gadgets", units: 4500, price: 650 },
  { sku: "EAR-310", name: "Wireless Earbuds 310", seller: "Pokhara Gadgets", units: 4100, price: 2400 },
];
export const SELLERS = [
  { name: "MeroHome", orders: 1940, sla: 38, target: 20 },
  { name: "Himalayan Kicks Official", orders: 3210, sla: 17, target: 20 },
  { name: "KTM Electronics Hub", orders: 1120, sla: 24, target: 30 },
  { name: "Nepal Craft & Handlooms", orders: 1010, sla: 29, target: 30 },
  { name: "Thamel Threads", orders: 5900, sla: 22, target: 25 },
  { name: "Pokhara Gadgets", orders: 8790, sla: 19, target: 25 },
];
export const TOTALS = { orders: 21970, events: 12310, units: 21970, sessions: 31000 };
export const CHANNELS = ["Storefront widget", "Marketplace API", "WhatsApp", "Messenger", "Instagram", "Viber", "Facebook", "TikTok"];
export const LANGS = ["Roman Nepali", "Nepali (Devanagari)", "Hindi", "English", "Mixed"];
export const MODEL_VERSION = "classify-v1.0.0";

// Demo-only operations numbers that would come from order events in a real system.
export const OPS_DEMO = { avgDeliveryDays: 3.1, deliveryTarget: 2.6, onTimeRate: 85.8, paymentFailureRate: 3.2, avgRefundDays: 4.6, refundTarget: 3.0, chargebackRate: 0.4, returnRefundDays: { "Size / fit": 3.8, "Product defect": 5.1, "Changed mind": 4.0, "Wrong item sent": 6.2 } };

// cur = conversations in the last 7 days, prev = the 7 days before (baseline). w = story weights.
export const CLUSTERS = [
  { id: "late-window", name: "Late beyond promised window", cat: "Delivery", unit: "orders", cur: 312, prev: 191,
    w: { hc: { cur: [148, 52, 62, 28, 22], prev: [62, 32, 48, 30, 19] }, eveningHubA: 0.74 },
    hyp: "Dispatch handoff delay at Hub {hub}. Review the {window} handoff process with Courier {courier}.",
    reply: "Namaste {first}! Maaf garnuhos delay ko lagi. Your package is out for final delivery and should reach you today by 6 PM. We will waive the delivery fee for the delay.",
    keys: ["late", "din", "aayena", "delivery", "pugena", "deliver", "pugyo", "आएन"],
    texts: [["mero saman aayena 10 din vaisakyo, delivery rider call uthaudaina", "Roman Nepali"], ["Package aayo samana, tara 3 din late bhayo. Expected date bhanda pheri late aayo.", "Roman Nepali"], ["order 5 din bhayo ajhai deliver bhako chaina, kaha samma pugyo?", "Roman Nepali"], ["My order is 4 days past the promised date. Where is it?", "English"], ["मेरो अर्डर अझै आएन, कृपया छिटो पठाउनुहोस्", "Nepali (Devanagari)"]] },
  { id: "refund-status", name: "Refund status after provider change", cat: "Refund", unit: "events", cur: 96, prev: 52,
    w: { prov: { cur: [65, 23, 8], prev: [30, 15, 7] } },
    hyp: "Refund status not syncing after the {provider} provider change. Verify the callback and status mapping.",
    reply: "Namaste {first}, hami tapai ko refund check gardai chau. Your refund is approved and should reach your wallet within 2 working days. We will message you once it is paid out.",
    keys: ["refund", "wallet", "farkena", "रिफन्ड"],
    texts: [["Refund ko status ke bhayo? Wallet ma ajhai aayena", "Roman Nepali"], ["I returned the item 6 days ago and still see no refund", "English"], ["Refund approve bhayeko ho tara eSewa ma paisa aayena", "Roman Nepali"], ["रिफन्डको पैसा कहिले आउँछ?", "Nepali (Devanagari)"]] },
  { id: "product-defect", name: "Repeated product-defect pattern", cat: "Product", unit: "units", cur: 62, prev: 30, headline: "sku",
    w: { sku: { cur: [44, 16, 1, 1, 0, 0, 0], prev: [21, 9, 0, 0, 0, 0, 0] } },
    hyp: "Possible defective batch of {product} from {seller}. Review the supplier batch and consider pausing new stock.",
    reply: "Namaste {first}, we are sorry the item arrived faulty. We will send a free replacement and arrange pickup of the faulty one. Please share one photo of the problem.",
    keys: ["crack", "broken", "phutechha", "defect", "kam gardaina", "not working", "kettle", "kharab", "problem"],
    texts: [["Kettle bhitra crack thiyo, replace garna milcha?", "Roman Nepali"], ["Kettle ek hapta ma kam gardaina, heater chalena", "Roman Nepali"], ["The product stopped working after two days. This is the second defective one.", "English"], ["Yo saman ma problem chha, doosro pani kharab aayo", "Roman Nepali"]] },
  { id: "wrong-item", name: "Wrong item delivered", cat: "Order", unit: "orders", cur: 68, prev: 58,
    w: {}, hyp: "Pick-and-pack mix-up. Review the barcode scan step at Hub {hub}.",
    reply: "Namaste {first}, maaf garnuhos. We will send the correct item and collect the wrong one at no cost. Can you confirm your delivery address?",
    keys: ["wrong", "galat", "different", "arko saman"],
    texts: [["Maile blue order gareko thiyo tara arko saman aayo", "Roman Nepali"], ["Received a different item than what I ordered", "English"], ["Galat saman aaya hai, mujhe sahi item chahiye", "Hindi"]] },
  { id: "password-reset", name: "Password reset not received", cat: "Account", unit: "sessions", cur: 74, prev: 68,
    w: {}, hyp: "Reset email or SMS deliverability. Check delivery logs with the message provider.",
    reply: "Namaste {first}, we have sent a new reset link to your email. If it does not arrive in 5 minutes, check spam or reply here and we will reset it for you.",
    keys: ["password", "reset", "otp", "login"],
    texts: [["Password reset ko email aayena, login garna sakdina", "Roman Nepali"], ["OTP aaudaina, account ma login garna sakdina", "Roman Nepali"], ["Reset link never arrives in my inbox", "English"]] },
  { id: "promo-rejected", name: "Promo code rejected at checkout", cat: "Pricing-Promotion", unit: "sessions", cur: 56, prev: 58,
    w: {}, hyp: "Coupon rules conflict at checkout. Review stacking and expiry rules.",
    reply: "Namaste {first}, thank you for letting us know. The code works on orders above Rs. 1,500. Reply with your cart total and we will apply the discount for you.",
    keys: ["promo", "coupon", "discount", "code", "offer"],
    texts: [["Dashain offer ko promo code checkout ma kaam gardaina", "Roman Nepali"], ["Coupon code says invalid but the offer is still running", "English"], ["Discount code lagauda error aaucha", "Roman Nepali"]] },
  { id: "paid-no-order", name: "Paid but order not created", cat: "Payment", unit: "events", cur: 58, prev: 52,
    w: {}, hyp: "Payment callback timeout. Reconcile {provider} receipts with orders.",
    reply: "Namaste {first}, hami tapai ko payment check gardai chau. If money was deducted, we will confirm your order or refund it within 24 hours.",
    keys: ["payment", "katyo", "deducted", "confirm bhayena", "kat gayo"],
    texts: [["Payment failed tara bank bata paisa katyo", "Roman Nepali"], ["Paisa kat gayo but order confirm bhayena", "Roman Nepali"], ["Money was deducted but no order shows in my account", "English"]] },
  { id: "seller-slow", name: "Seller not responding", cat: "Seller", unit: "orders", cur: 70, prev: 60,
    w: { seller: { cur: [28, 12, 6, 4, 10, 10], prev: [12, 12, 8, 6, 12, 10] } },
    hyp: "Seller response capacity. Review {seller} staffing against the response SLA.",
    reply: "Namaste {first}, maaf garnuhos. We have asked the seller to reply today and we will follow up with you by this evening.",
    keys: ["seller", "reply", "uthaudaina", "sodhna"],
    texts: [["Seller le message ko reply nai gardaina, 2 din vayo", "Roman Nepali"], ["The seller hasn't answered my question about the warranty", "English"], ["Seller phone uthaudaina, order ko barema sodhna parcha", "Roman Nepali"]] },
  { id: "size-fit-return", name: "Size or fit return request", cat: "Return", unit: "orders", cur: 134, prev: 130,
    w: { reason: { cur: [51, 36, 27, 20], prev: [50, 28, 33, 19] } },
    hyp: "Size guidance missing or inaccurate. Review size charts for {product}.",
    reply: "Namaste {first}, you can exchange it for another size within 7 days. We will arrange a free pickup. Which size would you like?",
    keys: ["size", "fit", "return", "exchange", "tight", "small"],
    texts: [["Size tight bhayo, exchange garna milcha?", "Roman Nepali"], ["The shoes run small. I want to return them for a bigger size", "English"], ["Fit ramro chaina, return garna chahanchu", "Roman Nepali"]] },
  { id: "cancel-request", name: "Cancellation not honored", cat: "Cancellation", unit: "orders", cur: 40, prev: 42,
    w: {}, hyp: "Cancellation window unclear after dispatch. Review the post-dispatch cancel policy.",
    reply: "Namaste {first}, your order is cancelled and the refund will reach you within 3 to 5 working days.",
    keys: ["cancel", "cancellation"],
    texts: [["Order cancel garnu paryo, kasari garne?", "Roman Nepali"], ["Please cancel my order, I ordered by mistake", "English"], ["Maile cancel request garesi pani saman pathayo", "Roman Nepali"]] },
  { id: "checkout-error", name: "Checkout errors", cat: "Technical-Platform", unit: "sessions", cur: 30, prev: 26,
    w: {}, hyp: "Checkout errors on {channel}. Check recent releases and error logs.",
    reply: "Namaste {first}, thank you for the report. Please try again in a private window. We are checking the checkout and will confirm once it is fixed.",
    keys: ["checkout", "error", "crash", "not loading", "load hudaina"],
    texts: [["Checkout ma payment page load hudaina", "Roman Nepali"], ["The app crashes when I tap Pay now", "English"], ["Checkout ma error aayo, order place vayena", "Roman Nepali"]] },
  { id: "suspicious-withdrawal", name: "Suspicious account activity", cat: "Fraud-Safety", unit: "sessions", cur: 18, prev: 15,
    w: {}, hyp: "Possible account takeover. Require step-up verification and escalate to Trust & Safety.",
    reply: "Namaste {first}, we have locked your wallet to keep it safe and our safety team will call you within 15 minutes. Please do not share any OTP with anyone.",
    keys: ["nikalya", "withdraw", "withdrawal", "hack", "scam", "unauthorized", "kasaile", "bina meri"],
    texts: [["Mero account bata kasaile paisa nikalya jasto lagyo", "Roman Nepali"], ["I see a wallet withdrawal I did not make", "English"], ["Mero wallet ko paisa bina meri jankari ma gayo", "Roman Nepali"]] },
  { id: "other", name: "General questions and feedback", cat: "Other", unit: "sessions", cur: 30, prev: 32,
    w: {}, hyp: "No pattern. These are general questions.",
    reply: "Namaste {first}! Thank you for writing to us. Our store is open 9 AM to 6 PM, Sunday to Friday. Is there anything else we can help with?",
    keys: [],
    texts: [["Namaste, store kati baje samma khulcha?", "Roman Nepali"], ["Do you have a physical shop in Pokhara?", "English"], ["Thank you, the delivery was great!", "English"]] },
];
export const CLUSTER = Object.fromEntries(CLUSTERS.map((c) => [c.id, c]));

const NAMES = ["Aayush Shrestha", "Prisha Adhikari", "Suman Rai", "Kabita Magar", "Nabin Tamang", "Sunita Basnet", "Rohan Joshi", "Manisha Pandey", "Dipesh Acharya", "Laxmi Bhandari", "Anil Chaudhary", "Pooja Khadka", "Sandeep Oli", "Rekha Subedi", "Niraj Dahal", "Binita Lama", "Kiran Gurung", "Sabina Thapa", "Bishal Karki", "Anjali Neupane"];
const FRAUD_REASONS = ["Asks to move the chat to another app", "Withdrawal from a new device within 10 minutes of login", "Contains a link to an unknown payment page", "Same phone number seen in 4 recent disputes", "Request to change the delivery address after dispatch"];
const STOP = new Set();

export function classifyText(text) {
  const t = text.toLowerCase();
  let best = CLUSTER.other, score = 0;
  CLUSTERS.forEach((c) => { const s = c.keys.filter((k) => t.includes(k)).length; if (s > score) { score = s; best = c; } });
  const cat = CATEGORY[best.cat];
  const confidence = score === 0 ? 0.51 : Math.min(0.95, 0.66 + score * 0.1);
  return { cluster: best.id, clusterName: best.name, category: best.cat, urgency: cat.urgency, team: cat.team, confidence: Math.round(confidence * 100) / 100 };
}

// Exact allocation: weights that sum to `total` produce exactly those counts, shuffled.
function exactAlloc(r, weights, total) {
  const sum = weights.reduce((a, b) => a + b, 0) || 1;
  const counts = weights.map((w) => Math.floor((w / sum) * total));
  let rest = total - counts.reduce((a, b) => a + b, 0), i = 0;
  while (rest > 0) { counts[i % counts.length]++; rest--; i++; }
  const out = [];
  counts.forEach((n, idx) => { for (let k = 0; k < n; k++) out.push(idx); });
  for (let j = out.length - 1; j > 0; j--) { const k = Math.floor(r() * (j + 1)); [out[j], out[k]] = [out[k], out[j]]; }
  return out;
}
function sampleHC(r, cl, period, pre) {
  if (pre.hc !== undefined) return HUB_COURIER[pre.hc];
  return wpick(r, HUB_COURIER, HUB_COURIER.map((x) => x[2]));
}
function sampleProduct(r, cl, period, pre) {
  if (pre.sku !== undefined) return PRODUCTS[pre.sku];
  if (pre.seller !== undefined) return pick(r, PRODUCTS.filter((p) => p.seller === SELLERS[pre.seller].name));
  return wpick(r, PRODUCTS, PRODUCTS.map((p) => (p.sku === "KET-240" ? p.units * 0.25 : p.units)));
}

export function makeMessage(r, cl, period, createdAt, id, pre = {}) {
  const hc = sampleHC(r, cl, period, pre);
  const product = sampleProduct(r, cl, period, pre);
  const provider = pre.prov !== undefined ? PROVIDERS[pre.prov] : wpick(r, PROVIDERS, PROVIDERS.map((p) => p[1]));
  const [text, lang] = pick(r, cl.texts);
  const cat = CATEGORY[cl.cat];
  const first = pick(r, NAMES);
  const tier = wpick(r, ["Gold customer", "Silver customer", "Regular customer"], [18, 27, 55]);
  const eveningBias = cl.id === "late-window" && hc[0] === "A" && hc[1] === "X" ? cl.w.eveningHubA : 0.22;
  const dispatch = r() < eveningBias ? "Evening" : pick(r, ["Morning", "Afternoon"]);
  const reason = pre.reason !== undefined ? ["Size / fit", "Product defect", "Changed mind", "Wrong item sent"][pre.reason] : null;
  const confidence = r() < 0.062 ? Math.round((0.52 + r() * 0.17) * 100) / 100 : Math.round((0.72 + r() * 0.26) * 100) / 100;
  const channel = wpick(r, CHANNELS, [24, 14, 24, 16, 12, 10, 0, 0]);
  return {
    id, cluster: cl.id, category: cl.cat, urgency: cat.urgency, team: cat.team, text, lang, channel, confidence, period,
    customer: { name: first, tier, orders: 2 + Math.floor(r() * 24) },
    order: { id: `ORD-${10000 + Math.floor(r() * 89999)}`, provider: provider[0], hub: hc[0], courier: hc[1], dispatch, amount: product.price + 120, status: cl.cat === "Delivery" ? "In transit" : cl.cat === "Refund" ? "Refund pending" : "Delivered" },
    product: { sku: product.sku, name: product.name, seller: product.seller, price: product.price },
    returnReason: reason,
    createdAt: new Date(createdAt), status: "New", owner: null, handledBy: null, escalated: false,
    fraud: null, fraudReasons: [], corrected: false, originalCategory: null, urgencyOriginal: null, labelConfirmed: false,
    replies: [], resolveMins: null, firstReplyMins: null, notes: [],
    reply: cl.reply.replace("{first}", first.split(" ")[0]),
    activity: [{ at: new Date(createdAt), text: `Received via ${channel}` }, { at: new Date(createdAt), text: `Classified as ${cl.cat} (${Math.round(confidence * 100)}% confidence, ${MODEL_VERSION})` }],
  };
}

export function generateDataset(now = Date.now()) {
  const r = mulberry32(4107);
  const all = [];
  CLUSTERS.forEach((cl) => ["cur", "prev"].forEach((period) => {
    const n = cl[period], al = {};
    if (cl.w.hc) al.hc = exactAlloc(r, cl.w.hc[period], n);
    if (cl.w.prov) al.prov = exactAlloc(r, cl.w.prov[period], n);
    if (cl.w.sku) al.sku = exactAlloc(r, cl.w.sku[period], n);
    if (cl.w.seller) al.seller = exactAlloc(r, cl.w.seller[period], n);
    if (cl.w.reason) al.reason = exactAlloc(r, cl.w.reason[period], n);
    for (let i = 0; i < n; i++) {
      const t = now - (period === "cur" ? 0 : 7 * DAY) - Math.floor(r() * 7 * DAY) - 60000;
      const pre = {}; Object.keys(al).forEach((k) => { pre[k] = al[k][i]; });
      all.push(makeMessage(r, cl, period, t, "", pre));
    }
  }));
  all.sort((a, b) => a.createdAt - b.createdAt);
  all.forEach((m, i) => { m.id = `MSG-${1001 + i}`; });

  all.forEach((m) => {
    const ageH = (now - m.createdAt.getTime()) / 3600000;
    const x = r();
    if (ageH < 2) m.status = x < 0.5 ? "New" : x < 0.7 ? "Open" : x < 0.8 ? "Pending" : "Resolved";
    else if (ageH < 24) m.status = x < 0.2 ? "New" : x < 0.3 ? "Open" : x < 0.45 ? "Pending" : "Resolved";
    else if (ageH < 48) m.status = x < 0.04 ? "Open" : x < 0.1 ? "Pending" : "Resolved";
    else m.status = x < 0.03 ? "Pending" : "Resolved";
    if (m.status !== "New") m.owner = r() < 0.22 ? USER.name : pick(r, AGENTS);
    if (m.status === "Pending" || m.status === "Resolved") {
      m.firstReplyMins = Math.round(5 + r() * 55);
      m.replies.push({ at: new Date(m.createdAt.getTime() + m.firstReplyMins * 60000), text: m.reply, by: m.owner });
      m.activity.push({ at: m.replies[0].at, text: `Reply sent by ${m.owner}` });
    }
    if (m.status === "Resolved") {
      m.resolveMins = Math.round(m.firstReplyMins + 10 + r() * 240);
      m.activity.push({ at: new Date(m.createdAt.getTime() + m.resolveMins * 60000), text: `Resolved by ${m.owner}` });
      if (m.owner === USER.name && ageH < 14) { m.handledBy = USER.name; m.handledAt = new Date(m.createdAt.getTime() + m.resolveMins * 60000); }
      if (r() < 0.086) { m.corrected = true; m.originalCategory = pick(r, TAXONOMY.filter((t) => t.name !== m.category).map((t) => t.name)); }
      else m.labelConfirmed = r() < 0.5;
      if (r() < 0.03) m.urgencyOriginal = pick(r, URGENCIES.filter((u) => u !== m.urgency));
    }
    const fr = m.category === "Fraud-Safety" || (m.cluster === "paid-no-order" && r() < 0.1);
    if (fr) {
      m.fraud = m.status === "Resolved" ? (r() < 0.6 ? "confirmed" : "safe") : "flagged";
      m.fraudReasons = [pick(r, FRAUD_REASONS), pick(r, FRAUD_REASONS)].filter((a, i, arr) => arr.indexOf(a) === i);
    }
  });
  return all;
}

let liveCounter = 100000;
export function makeLiveMessage(nextNum, now = Date.now()) {
  const r = Math.random;
  const cl = wpick(r, CLUSTERS, CLUSTERS.map((c) => c.cur));
  const pre = {}; if (cl.w.hc) pre.hc = wpick(r, [0, 1, 2, 3, 4], cl.w.hc.cur); if (cl.w.prov) pre.prov = wpick(r, [0, 1, 2], cl.w.prov.cur); if (cl.w.sku) pre.sku = wpick(r, [0, 1, 2, 3, 4, 5, 6], cl.w.sku.cur); if (cl.w.seller) pre.seller = wpick(r, [0, 1, 2, 3, 4, 5], cl.w.seller.cur); if (cl.w.reason) pre.reason = wpick(r, [0, 1, 2, 3], cl.w.reason.cur);
  const m = makeMessage(r, cl, "cur", now, `MSG-${nextNum}`, pre);
  if (m.category === "Fraud-Safety") { m.fraud = "flagged"; m.fraudReasons = [pick(r, FRAUD_REASONS)]; }
  liveCounter++;
  return m;
}

// Fraud words always win, whatever the model says. Your backend should apply the same rule and word list.
const FRAUD_WORDS = /scam|fraud|hacked|nikalya|bina meri jankari/i;
export function classifyWithSafety(text) {
  const base = classifyText(text);
  if (!FRAUD_WORDS.test(text)) return base;
  const cl = CLUSTERS.find((c) => c.cat === "Fraud-Safety");
  return { ...base, cluster: cl.id, clusterName: cl.name, category: "Fraud-Safety", urgency: "Critical", team: "Trust & Safety", confidence: 1, override: true };
}

// A message that arrived through a connected channel (see lib/channelSim.js). The customer's own text is kept;
// category, urgency and team come from the demo keyword classifier. Order and product details are demo filler.
const CHANNEL_LABEL = { whatsapp: "WhatsApp", messenger: "Messenger", facebook: "Facebook", instagram: "Instagram", tiktok: "TikTok", api: "Marketplace API" };
const ROMAN_NEPALI = /\b(cha|chha|chhaina|aayena|aaucha|kahile|kati|ko|ma|ho|paisa|katyo|vayo|bhayo|din|pani|tara|jastai|lagyo|hajur|dhanyabad|nikalya|jankari|vaisakyo|aaena)\b/i;
export function makeChannelMessage(u, id, now = Date.now()) {
  const c = classifyWithSafety(u.text);
  const m = makeMessage(Math.random, CLUSTER[c.cluster], "cur", now, id, {});
  const label = CHANNEL_LABEL[u.channel] || u.channel;
  const name = u.sender.name || u.sender.id;
  m.text = u.text;
  m.lang = /[\u0900-\u097F]/.test(u.text) ? "Nepali (Devanagari)" : ROMAN_NEPALI.test(u.text) ? "Roman Nepali" : "English";
  m.channel = label;
  m.customer = { ...m.customer, name };
  m.confidence = c.confidence;
  m.reply = CLUSTER[c.cluster].reply.replace("{first}", String(name).split(" ")[0]);
  m.activity = [
    { at: new Date(now), text: `Received via ${label} (${u.kind === "comment" ? "comment" : "message"} ${u.external_id})` },
    { at: new Date(now), text: `Classified as ${c.category} (${Math.round(c.confidence * 100)}% confidence, ${c.override ? "safety override" : "demo keyword classifier"})` },
  ];
  if (m.category === "Fraud-Safety") { m.fraud = "flagged"; m.fraudReasons = ["Contains words from the Critical keyword list"]; }
  return m;
}
