// The bell in the header and browser notifications.
// Unread count comes from GET /api/notifications; reminders that are due come
// from GET /api/notifications/due and are shown with the Notification API when
// the user allowed it, otherwise as toasts.

import { api } from "./api.js";
import { toast } from "./dom.js";
import { t } from "./i18n.js";

const POLL_MS = 5 * 60 * 1000;
const SHOWN_KEY = "elix_shown_notifications";

export function permissionState() {
  if (!("Notification" in window)) return "unsupported";
  return Notification.permission; // "default", "granted" or "denied"
}

export async function askPermission() {
  if (permissionState() !== "default") return permissionState();
  try {
    return await Notification.requestPermission();
  } catch {
    return permissionState();
  }
}

function shownIds() {
  try {
    return new Set(JSON.parse(sessionStorage.getItem(SHOWN_KEY)) || []);
  } catch {
    return new Set();
  }
}

function remember(ids) {
  try {
    sessionStorage.setItem(SHOWN_KEY, JSON.stringify([...ids].slice(-50)));
  } catch {
    /* without storage a reminder may show twice, which is harmless */
  }
}

export async function refreshBell() {
  const badge = document.getElementById("bell-count");
  const bell = document.getElementById("bell");
  if (!badge || !bell) return;
  try {
    const data = await api.get("/notifications");
    badge.hidden = !data.unread;
    badge.textContent = data.unread > 9 ? "9+" : String(data.unread || "");
    const label = data.unread ? `${t("common.notifications.open")}, ${t("common.notifications.unread", { n: data.unread })}` : t("common.notifications.open");
    bell.setAttribute("aria-label", label);
    bell.title = label;
  } catch {
    /* the bell simply shows no count */
  }
}

async function showDue() {
  let data;
  try {
    data = await api.get("/notifications/due");
  } catch {
    return;
  }
  const seen = shownIds();
  for (const item of data.items) {
    if (seen.has(item.id)) continue;
    seen.add(item.id);
    if (permissionState() === "granted" && document.visibilityState !== "visible") {
      try {
        // shown outside the page, even on a locked screen: never the user's own goal text there
        const body = item.type === "goal" ? t("common.notifications.goalsToday") : item.text;
        new Notification(t("common.appName"), { body, icon: "/static/img/icon.svg", tag: String(item.id) });
        continue;
      } catch {
        /* fall back to a toast below */
      }
    }
    toast(item.text, "info", 10000);
  }
  remember(seen);
  if (data.items.length) refreshBell();
}

// started once from app.js on signed-in pages
export function startNotifications() {
  if (!document.getElementById("bell")) return;
  // a server-drawn page already has the unread count
  if (!document.getElementById("page-data")) refreshBell();
  showDue();
  setInterval(() => {
    refreshBell();
    showDue();
  }, POLL_MS);
}
