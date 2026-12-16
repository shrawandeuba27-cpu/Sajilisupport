// Builds the payloads each platform would send, and turns them into one message shape.
// normalizePlatformPayload() shows what your server should do with each platform's payload: turn it into one message shape.
// The shapes follow Meta's documented webhook formats. All ids and names are made up.

export function buildPlatformPayload(channel, kind, text, { accountId, senderId = "9779811111111", senderName = "Sita Rai" } = {}, nowMs = Date.now()) {
  const sec = Math.floor(nowMs / 1000);
  const mid = `${nowMs.toString(36)}${Math.floor(Math.random() * 1e4).toString(36)}`;
  if (channel === "whatsapp") {
    return { object: "whatsapp_business_account", entry: [{ id: "WABA_DEMO", changes: [{ field: "messages", value: {
      messaging_product: "whatsapp", metadata: { display_phone_number: "9779800000000", phone_number_id: accountId },
      contacts: [{ profile: { name: senderName }, wa_id: senderId }],
      messages: [{ from: senderId, id: `wamid.${mid}`, timestamp: String(sec), type: "text", text: { body: text } }] } }] }] };
  }
  if (channel === "facebook") {
    return kind === "comment"
      ? { object: "page", entry: [{ id: accountId, time: sec, changes: [{ field: "feed", value: { item: "comment", verb: "add", comment_id: `c_${mid}`, post_id: "P_DEMO", message: text, from: { id: "U_DEMO", name: senderName } } }] }] }
      : { object: "page", entry: [{ id: accountId, time: nowMs, messaging: [{ sender: { id: "PSID_DEMO" }, recipient: { id: accountId }, timestamp: nowMs, message: { mid: `m_${mid}`, text } }] }] };
  }
  return kind === "comment"
    ? { object: "instagram", entry: [{ id: accountId, time: sec, changes: [{ field: "comments", value: { id: `ic_${mid}`, text, from: { id: "IGSID_DEMO", username: "hari.n" }, media: { id: "MEDIA_DEMO" } } }] }] }
    : { object: "instagram", entry: [{ id: accountId, time: nowMs, messaging: [{ sender: { id: "IGSID_DEMO" }, recipient: { id: accountId }, timestamp: nowMs, message: { mid: `ig_${mid}`, text } }] }] };
}

const iso = (v, ms) => new Date(ms ? Number(v) : Number(v) * 1000).toISOString();

export function normalizePlatformPayload(p) {
  const out = [];
  for (const e of p.entry || []) {
    for (const c of e.changes || []) {
      const v = c.value || {};
      if (p.object === "whatsapp_business_account" && c.field === "messages") {
        for (const m of v.messages || []) { // 'statuses' (delivered, read) are not customer messages
          const name = (v.contacts || []).find((x) => x.wa_id === m.from)?.profile?.name;
          out.push({ external_id: m.id, channel: "whatsapp", kind: "dm", account_id: v.metadata?.phone_number_id, sender: { id: m.from, name, phone: `+${m.from}` }, text: m.text?.body || "", sent_at: iso(m.timestamp) });
        }
      } else if (p.object === "page" && c.field === "feed" && v.item === "comment" && v.verb === "add" && v.from?.id !== e.id) {
        out.push({ external_id: v.comment_id, channel: "facebook", kind: "comment", account_id: e.id, sender: { id: v.from.id, name: v.from.name }, text: v.message || "", sent_at: iso(e.time) });
      } else if (p.object === "instagram" && c.field === "comments" && v.from?.id !== e.id) {
        out.push({ external_id: v.id, channel: "instagram", kind: "comment", account_id: e.id, sender: { id: v.from.id, name: v.from.username }, text: v.text || "", sent_at: iso(e.time) });
      }
    }
    for (const ev of e.messaging || []) {
      if (!ev.message || ev.message.is_echo) continue; // echoes are our own replies coming back
      out.push({ external_id: ev.message.mid, channel: p.object === "instagram" ? "instagram" : "messenger", kind: "dm", account_id: e.id, sender: { id: ev.sender.id }, text: ev.message.text || "", sent_at: iso(ev.timestamp, true) });
    }
  }
  return out;
}
