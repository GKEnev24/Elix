// Texts for scripts. The base template writes them into #i18n-data as JSON.

function read() {
  const node = document.getElementById("i18n-data");
  if (!node) return {};
  try {
    return JSON.parse(node.textContent);
  } catch {
    return {};
  }
}

window.I18N = window.I18N || read();

export const locale = document.documentElement.lang || "bg";

// t("journal.title") or t("emotions.intensity", { value: 3 })
export function t(key, vars = {}) {
  let node = window.I18N;
  for (const part of key.split(".")) {
    if (node === null || typeof node !== "object" || !(part in node)) return key;
    node = node[part];
  }
  if (typeof node !== "string") return key;
  return node.replace(/\{(\w+)\}/g, (match, name) =>
    name in vars ? String(vars[name]) : match,
  );
}

const DATE_LOCALE = locale === "bg" ? "bg-BG" : "en-GB";

export function formatDate(value, options = { day: "numeric", month: "long", year: "numeric" }) {
  return new Intl.DateTimeFormat(DATE_LOCALE, options).format(new Date(value));
}

export function formatDateTime(value) {
  return formatDate(value, {
    day: "numeric",
    month: "short",
    hour: "2-digit",
    minute: "2-digit",
  });
}

export function formatNumber(value, digits = 1) {
  return new Intl.NumberFormat(DATE_LOCALE, { maximumFractionDigits: digits }).format(value);
}

// data the server already put into the page (templates/base.html), or {} when there is none
let pageCache = null;
export function pageData() {
  if (pageCache) return pageCache;
  const node = document.getElementById("page-data");
  try {
    pageCache = node ? JSON.parse(node.textContent) : {};
  } catch {
    pageCache = {};
  }
  return pageCache;
}
