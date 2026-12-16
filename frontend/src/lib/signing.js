// Request signing, done with the browser's own crypto so the Enterprise API tester produces real signatures.
// Your Python server must do the same maths (hmac + hashlib, sha256). Both sign the raw body text.
const enc = new TextEncoder();
const hex = (buf) => [...new Uint8Array(buf)].map((b) => b.toString(16).padStart(2, "0")).join("");

export const canSign = () => typeof crypto !== "undefined" && !!crypto.subtle;

export async function hmacHex(secret, data) {
  const key = await crypto.subtle.importKey("raw", enc.encode(secret), { name: "HMAC", hash: "SHA-256" }, false, ["sign"]);
  return hex(await crypto.subtle.sign("HMAC", key, enc.encode(data)));
}

// What Meta sends in X-Hub-Signature-256
export const metaSignature = async (appSecret, raw) => `sha256=${await hmacHex(appSecret, raw)}`;
// What a partner sends in X-Sajilo-Signature
export const enterpriseSignature = async (secret, timestamp, raw) => `v1=${await hmacHex(secret, `${timestamp}.${raw}`)}`;

// Mirror of the server check. Returns null when the request is good, otherwise a short error code.
export async function verifyEnterprise({ secrets, timestamp, signature, raw, now = Date.now() / 1000, tolerance = 300 }) {
  if (!timestamp || !signature) return "missing_signature";
  const ts = Number(timestamp);
  if (!Number.isInteger(ts)) return "bad_timestamp";
  if (Math.abs(now - ts) > tolerance) return "stale_timestamp";
  const given = signature.split(",").map((s) => s.trim()).filter((s) => s.startsWith("v1="));
  for (const secret of secrets) if (given.includes(await enterpriseSignature(secret, timestamp, raw))) return null;
  return "bad_signature";
}

export function randomHex(bytes = 24) {
  const a = new Uint8Array(bytes);
  if (typeof crypto !== "undefined" && crypto.getRandomValues) crypto.getRandomValues(a); else a.forEach((_, i) => { a[i] = Math.floor(Math.random() * 256); });
  return hex(a);
}
