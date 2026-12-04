// Runs on every page: theme switch, menus, server messages as toasts.

import { t } from "./i18n.js";
import { api } from "./api.js";
import { toast } from "./dom.js";
import { startNotifications } from "./notify.js";
import { startAppLock } from "./app-lock.js";
import { startPwa } from "./pwa.js";
import { startQuickCheckin } from "./quick-checkin.js";
import { startTranslation } from "./translate.js";

const root = document.documentElement;

function currentTheme() {
  const set = root.getAttribute("data-theme");
  if (set === "light" || set === "dark") return set;
  return window.matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light";
}

function labelThemeButton(button) {
  const label = t(currentTheme() === "dark" ? "common.theme.toLight" : "common.theme.toDark");
  button.setAttribute("aria-label", label);
  button.title = label;
}

for (const button of document.querySelectorAll("[data-theme-toggle]")) {
  labelThemeButton(button);
  button.addEventListener("click", () => {
    const next = currentTheme() === "dark" ? "light" : "dark";
    root.setAttribute("data-theme", next);
    try {
      localStorage.setItem("elix_theme", next);
    } catch {
      /* the choice then lasts for this page only */
    }
    labelThemeButton(button);
    document.dispatchEvent(new CustomEvent("elix:theme", { detail: next }));
  });
}

// menus close on a click elsewhere and on Escape
const menus = [...document.querySelectorAll("details.menu")];

document.addEventListener("click", (event) => {
  for (const menu of menus) {
    if (menu.open && !menu.contains(event.target)) menu.open = false;
  }
});

document.addEventListener("keydown", (event) => {
  if (event.key !== "Escape") return;
  for (const menu of menus) {
    if (!menu.open) continue;
    menu.open = false;
    menu.querySelector("summary").focus();
  }
});

// messages the server left for this page
for (const node of document.querySelectorAll("#flash-data [data-message]")) {
  toast(node.dataset.message, node.dataset.kind || "info");
}

for (const button of document.querySelectorAll("[data-logout]")) {
  button.addEventListener("click", async () => {
    try {
      await api.post("/auth/logout");
      location.assign("/");
    } catch (error) {
      toast(error.message || t("common.errors.generic"), "error");
    }
  });
}

startNotifications();

startAppLock();
startPwa();
startQuickCheckin();
startTranslation();
