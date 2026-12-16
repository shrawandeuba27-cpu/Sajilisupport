// Every call to the Python backend goes through here, so the token, the company and the errors are handled once.
import { API_URL } from "./config.js";
import { getSession, setLoginNotice, signOut } from "./session.js";

export class ApiError extends Error {
  constructor(status, code, message) { super(message); this.status = status; this.code = code; }
}

let companyId = null;
export const setCompany = (id) => { companyId = id; try { id ? sessionStorage.setItem("ss-company", id) : sessionStorage.removeItem("ss-company"); } catch { /* ignore */ } };
export const rememberedCompany = () => { try { return sessionStorage.getItem("ss-company"); } catch { return null; } };

const qs = (query) => {
  const p = Object.entries(query || {}).filter(([, v]) => v !== undefined && v !== null && v !== "");
  return p.length ? "?" + new URLSearchParams(p.map(([k, v]) => [k, String(v)])).toString() : "";
};

// FastAPI answers {"detail": {"code", "message"}} for our errors and {"detail": [{"msg"}]} for a malformed body.
function readError(status, body) {
  const d = body && body.detail;
  if (d && typeof d === "object" && !Array.isArray(d) && d.code) return new ApiError(status, d.code, d.message || "Something went wrong.");
  if (Array.isArray(d) && d[0]) return new ApiError(status, "invalid", String(d[0].msg || "That was not accepted.").replace(/^Value error, /, ""));
  if (typeof d === "string") return new ApiError(status, "error", d);
  return new ApiError(status, "error", status >= 500 ? "The server had a problem. Try again in a moment." : "That did not work.");
}

async function call(method, path, { body, query, auth = true, signal } = {}) {
  const headers = { Accept: "application/json" };
  if (body !== undefined) headers["Content-Type"] = "application/json";
  if (auth) {
    const s = await getSession();
    if (!s) throw new ApiError(401, "missing_token", "You are logged out. Log in again.");
    headers.Authorization = `Bearer ${s.token}`;
    if (companyId) headers["X-Company-Id"] = companyId;
  }
  let res;
  try { res = await fetch(`${API_URL}${path}${qs(query)}`, { method, headers, body: body === undefined ? undefined : JSON.stringify(body), signal }); }
  catch (e) {
    if (e && e.name === "AbortError") throw e;
    throw new ApiError(0, "network", "Cannot reach the server. Check your connection.");
  }
  if (res.status === 204) return null;
  const data = await res.json().catch(() => null);
  if (!res.ok) {
    const err = readError(res.status, data);
    if (res.status === 401 && ["token_expired", "invalid_token", "missing_token"].includes(err.code)) { setLoginNotice(err.message); await signOut(); }
    throw err;
  }
  return data;
}

export const api = {
  get: (path, query, opts) => call("GET", path, { query, ...opts }),
  post: (path, body = {}, opts) => call("POST", path, { body, ...opts }),
  put: (path, body, opts) => call("PUT", path, { body, ...opts }),
  patch: (path, body, opts) => call("PATCH", path, { body, ...opts }),
  del: (path, body, opts) => call("DELETE", path, { body, ...opts }),
};
