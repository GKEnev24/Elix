// One place for every call to /api: adds the CSRF header, reads JSON errors,
// sends signed-out visitors to the login page.

import { t } from "./i18n.js";
import { ApiError } from "./errors.js";
import { mockRequest } from "./mock.js";

export { ApiError };

// Switch to false once the real endpoints are in place.
export const USE_MOCK = false;

const STATUS_TEXT = {
  403: "common.errors.forbidden",
  404: "common.errors.notFound",
  422: "common.errors.validation",
  429: "common.errors.rateLimited",
};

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

async function request(method, path, { query, body } = {}) {
  if (USE_MOCK) return mockRequest(method, path, { query, body });

  const headers = { Accept: "application/json" };
  if (method !== "GET") headers["X-CSRFToken"] = csrfToken();
  if (body !== undefined) headers["Content-Type"] = "application/json";

  let response;
  try {
    response = await fetch(withQuery(`/api${path}`, query), {
      method,
      headers,
      credentials: "same-origin",
      body: body === undefined ? undefined : JSON.stringify(body),
    });
  } catch {
    throw new ApiError(0, "network", t("common.errors.network"));
  }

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
    /* an empty or non-JSON body is handled below */
  }

  if (!response.ok) {
    const code = (data && data.error) || "unknown";
    const fallback =
      code === "ai_consent_required"
        ? t("common.errors.aiConsentRequired")
        : t(STATUS_TEXT[response.status] || "common.errors.generic");
    throw new ApiError(response.status, code, (data && data.message) || fallback);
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
