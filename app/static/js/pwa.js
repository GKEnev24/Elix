// Installable app: registers /sw.js and shows a quiet "install Elix" offer
// once the browser says it can be installed. "Not now" hides it for 30 days.

import { el } from "./dom.js";
import { t } from "./i18n.js";

const LATER_KEY = "elix_install_later";
const THIRTY_DAYS = 30 * 24 * 60 * 60 * 1000;

function dismissedRecently() {
  try {
    return Date.now() - Number(localStorage.getItem(LATER_KEY) || 0) < THIRTY_DAYS;
  } catch {
    return false;
  }
}

export function startPwa() {
  if ("serviceWorker" in navigator && window.isSecureContext) {
    navigator.serviceWorker.register("/sw.js", { scope: "/" }).catch(() => {
      /* the site works the same without it */
    });
  }

  window.addEventListener("beforeinstallprompt", (event) => {
    event.preventDefault();
    if (dismissedRecently() || document.getElementById("install-offer")) return;
    const install = el("button", { type: "button", class: "btn btn-small", text: t("common.install.action") });
    const later = el("button", { type: "button", class: "btn btn-ghost btn-small", text: t("common.install.later") });
    const offer = el("aside", { class: "install-offer card", id: "install-offer", "aria-label": t("common.install.title") }, [
      el("p", { class: "small", text: t("common.install.text") }),
      el("div", { class: "row" }, [install, later]),
    ]);
    install.addEventListener("click", async () => {
      offer.remove();
      event.prompt();
      await event.userChoice.catch(() => null);
    });
    later.addEventListener("click", () => {
      try {
        localStorage.setItem(LATER_KEY, String(Date.now()));
      } catch {
        /* asked again next visit */
      }
      offer.remove();
    });
    document.body.append(offer);
  });
}
