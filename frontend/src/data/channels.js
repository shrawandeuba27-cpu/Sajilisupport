// The channel catalogue behind "Connect a source". Requirements come from each platform's developer documentation
// (read November 2026). Where a platform's own page could not be confirmed, the entry says so. Details: docs/CHANNELS.md

export const API_BASE = "https://api.sajilosupport.example";
export const DEMO_APP_SECRET = "demo_app_secret_not_real";
export const DEMO_VERIFY_TOKEN = "demo-verify-token";

export const CHANNEL_DEFS = [
  {
    id: "whatsapp", name: "WhatsApp Business", short: "WhatsApp", sourceName: "WhatsApp Business inbox", icon: "phone", tone: "success", kind: "meta",
    gets: "Customer messages sent to your business number.",
    access: { label: "Self-serve", pill: "success" },
    path: "/channels/whatsapp/webhook", fields: ["messages"], simChannel: "whatsapp", kinds: ["dm"],
    scopes: ["whatsapp_business_management", "whatsapp_business_messaging"],
    assetLabel: "Choose the WhatsApp number",
    assets: [{ id: "PN_104522", name: "DemoMart Support", sub: "+977 980-0000000 (demo number)" }, { id: "PN_104599", name: "DemoMart Orders", sub: "+977 981-1111111 (demo number)" }],
    you: ["A Meta Business account", "A phone number that can receive a 6-digit code", "A payment method added in WhatsApp Manager (the last onboarding step)"],
    us: ["Meta Business Verification for SajiloSupport", "Tech Provider status, then Embedded Signup. Meta was retiring version 2 on 15 October 2026, so build on version 4", "App Review for whatsapp_business_management and whatsapp_business_messaging"],
    rule: "You can reply freely for 24 hours after the customer's last message. After that, only an approved message template can be sent.",
    sample: { dm: "order aayena 6 din vaisakyo" },
  },
  {
    id: "facebook", name: "Facebook Page and Messenger", short: "Facebook", sourceName: "Facebook Page and Messenger", icon: "store", tone: "info", kind: "meta",
    gets: "Messenger chats and comments on your Page posts.",
    access: { label: "Self-serve", pill: "success" },
    path: "/channels/messenger/webhook", fields: ["messages", "messaging_postbacks", "feed"], simChannel: "facebook", kinds: ["dm", "comment"],
    scopes: ["pages_messaging", "pages_manage_metadata", "pages_show_list", "pages_read_engagement", "business_management"],
    assetLabel: "Choose the Facebook Page",
    assets: [{ id: "PAGE_DEMO_1", name: "DemoMart Nepal", sub: "Facebook Page. You are an admin." }, { id: "PAGE_DEMO_2", name: "DemoMart Outlet", sub: "Facebook Page. You are an admin." }],
    you: ["Admin access to the Facebook Page (it must be able to do the Messaging and Moderate tasks)", "A Meta login for that admin"],
    us: ["Meta Business Verification, needed once people outside your own app team use it", "App Review for pages_messaging and pages_manage_metadata to get Advanced Access", "business_management, which pages_messaging depends on, named in the review"],
    rule: "You can reply for 24 hours after the customer's message. After a click-to-Messenger ad it can be up to 7 days.",
    sample: { dm: "refund kahile aaucha?", comment: "scam jastai lagyo, paisa katyo" },
  },
  {
    id: "instagram", name: "Instagram", short: "Instagram", sourceName: "Instagram messages and comments", icon: "camera", tone: "ai", kind: "meta",
    gets: "Direct messages and comments on your posts.",
    access: { label: "Self-serve", pill: "success" },
    path: "/channels/instagram/webhook", fields: ["messages", "comments"], simChannel: "instagram", kinds: ["dm", "comment"],
    scopes: ["instagram_basic", "instagram_manage_messages", "pages_manage_metadata", "pages_show_list", "business_management"],
    assetLabel: "Choose the Instagram account",
    assets: [{ id: "IG_DEMO_1", name: "@demomart.np", sub: "Business account, linked to DemoMart Nepal" }],
    you: ["An Instagram Business or Creator account (a personal account will not work)", "A Meta login that manages it"],
    us: ["App Review for instagram_manage_messages. Until the app has Advanced Access, only people with a role on your app can use it", "The Human Agent feature, because Instagram requires a way to reach a person"],
    rule: "You have 24 hours to reply. After that you need a tag, and Instagram expects a human agent to be reachable.",
    sample: { dm: "size 41 cha?", comment: "price kati?" },
  },
  {
    id: "tiktok", name: "TikTok", short: "TikTok", sourceName: "TikTok Business messages", icon: "video", tone: "warning", kind: "tiktok",
    gets: "Direct messages to your TikTok business account.",
    access: { label: "Needs TikTok approval", pill: "warning" },
    assets: [{ id: "TT_REQUEST", name: "Your TikTok business account", sub: "Request access" }],
  },
  {
    id: "daraz", name: "Daraz seller chat", short: "Daraz", sourceName: "Daraz seller chat", icon: "box", tone: "neutral", kind: "daraz",
    gets: "Buyer chats in your Daraz seller account.",
    access: { label: "Ask Daraz first", pill: "neutral" },
  },
];

export const ENTERPRISE_PHASES = [
  { n: 1, title: "Start small", text: "Message id, message text and a customer id. Nothing about orders or sellers. This is enough to classify, route and measure.", tag: "Agree first" },
  { n: 2, title: "Add context later", text: "Order id, seller id and delivery status, sent in the context field. Needs its own data agreement because it carries commercial data.", tag: "Separate talk" },
  { n: 3, title: "Seller trust scoring", text: "Needs order volume history and raises legal questions. Keep it out of the first conversation.", tag: "Much later" },
];

export const ENTERPRISE_ASKS = [
  ["A technical contact and a security contact", "Who gets paged when a signature fails or a callback keeps erroring."],
  ["Expected volume", "Messages per day and the busiest hour. We set the rate limit from this."],
  ["Languages and scripts", "Roman Nepali, Devanagari, Hindi, English, mixed. Sample messages help most."],
  ["Where results go", "Read the answer in the response, or give us an https callback URL, or both."],
  ["Source IP addresses", "So we can allow only their servers. Optional but recommended."],
  ["Data retention and location", "How long we may keep message text, and whether it must stay in a given country."],
  ["Staff sign-in", "Single sign-on (SAML or OIDC) for their agents, with roles. Planned, not built yet."],
];
