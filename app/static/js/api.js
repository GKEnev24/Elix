// One place for every call to /api: adds the CSRF header, reads JSON errors,
// sends signed-out visitors to the login page and turns overload, rate limits,
// timeouts and lost connections into friendly messages in the page language.
// Every URL is relative, so the app works the same behind a proxy and HTTPS.

import { ApiError } from "./errors.js";
import { t } from "./i18n.js";

export { ApiError };

// the model can take 5-30 s, a slow phone connection more; give up after this
const TIMEOUT_MS = 120000;

const STATUS_TEXT = {
  403: "common.errors.forbidden",
  404: "common.errors.notFound",
  422: "common.errors.validation",
};

// these get our own wording, whatever the server or a proxy sends back
const BUSY_CODES = new Set(["ai_unavailable", "service_unavailable", "bad_gateway", "gateway_timeout"]);

function csrfToken() {
  const meta = document.querySelector('meta[name="csrf-token"]');
  return meta ? meta.content : "";
}

function withQuery(path, query) {
  if (!query) return path;
  const params = new URLSearchParams();
  for (const [key, value] of Object.entries(query)) {
    if (value !== undefined && value !== null && value !== "") params.set(key, value);
  }
  const text = params.toString();
  return text ? `${path}?${text}` : path;
}

// Retry-After is either seconds or a date
function retryAfterSeconds(response, data) {
  const fromBody = data && Number(data.retry_after);
  if (fromBody > 0) return Math.ceil(fromBody);
  const header = response.headers.get("Retry-After");
  if (!header) return null;
  const seconds = Number(header);
  if (Number.isFinite(seconds)) return Math.max(1, Math.ceil(seconds));
  const when = Date.parse(header);
  return Number.isNaN(when) ? null : Math.max(1, Math.ceil((when - Date.now()) / 1000));
}

function waitText(seconds) {
  if (!seconds) return t("common.errors.rateLimited");
  if (seconds < 90) return t("common.errors.rateLimitedSeconds", { seconds });
  return t("common.errors.rateLimitedMinutes", { minutes: Math.ceil(seconds / 60) });
}

async function request(method, path, { query, body } = {}) {
  const headers = { Accept: "application/json" };
  if (method !== "GET") headers["X-CSRFToken"] = csrfToken();
  if (body !== undefined) headers["Content-Type"] = "application/json";

  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), TIMEOUT_MS);
  let response;
  try {
    response = await fetch(withQuery(`/api${path}`, query), {
      method,
      headers,
      credentials: "same-origin",
      body: body === undefined ? undefined : JSON.stringify(body),
      signal: controller.signal,
    });
  } catch (error) {
    clearTimeout(timer);
    if (error && error.name === "AbortError") throw new ApiError(0, "timeout", t("common.errors.timeout"));
    throw new ApiError(0, "network", navigator.onLine === false ? t("common.errors.offline") : t("common.errors.network"));
  }
  clearTimeout(timer);

  if (response.status === 401 && !path.startsWith("/auth/")) {
    const next = encodeURIComponent(location.pathname + location.search);
    location.assign(`/login?next=${next}`);
    throw new ApiError(401, "unauthorized", "");
  }

  if (response.status === 204) return null;

  let data = null;
  try {
    data = await response.json();
  } catch {
    /* an empty body, or an HTML page from a proxy, is handled below */
  }

  if (!response.ok) {
    const code = (data && data.error) || "unknown";
    let message;
    let retryAfter = null;
    if (response.status === 429 || code === "rate_limited" || code === "too_many_attempts" || code === "account_locked") {
      retryAfter = retryAfterSeconds(response, data);
      message = waitText(retryAfter);
    } else if (BUSY_CODES.has(code) || [502, 503, 504].includes(response.status)) {
      message = t("common.errors.busy");
    } else if (code === "ai_consent_required") {
      message = t("common.errors.aiConsentRequired");
    } else if (code === "csrf_failed") {
      message = t("common.errors.expired");
    } else if (response.status >= 500 || !data) {
      message = t("common.errors.generic");
    } else {
      message = data.message || t(STATUS_TEXT[response.status] || "common.errors.generic");
    }
    const error = new ApiError(response.status, code, message);
    error.retryAfter = retryAfter;
    error.fields = (data && data.fields) || null;
    throw error;
  }
  return data;
}

export const api = {
  get: (path, query) => request("GET", path, { query }),
  post: (path, body) => request("POST", path, { body }),
  put: (path, body) => request("PUT", path, { body }),
  patch: (path, body) => request("PATCH", path, { body }),
  delete: (path, body) => request("DELETE", path, { body }),
};
