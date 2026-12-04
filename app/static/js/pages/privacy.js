// Privacy page: what is stored on this computer (GET /api/privacy/summary)
// and the optional app lock (a PIN for a shared device).

import { rememberLock } from "../app-lock.js";
import { api } from "../api.js";
import { busy, clear, el, showError, toast } from "../dom.js";
import { pageData, t } from "../i18n.js";

const $ = (id) => document.getElementById(id);
let summary = pageData().summary || null;

function label(key) {
  const text = t(`privacy.stored.${key}`);
  return text === `privacy.stored.${key}` ? key : text;
}

function draw(s) {
  summary = s;
  clear($("stored")).append(
    ...Object.entries(s.counts || {}).filter(([key]) => key !== "journal").map(([key, value]) => el("div", {}, [el("dt", { text: label(key) }), el("dd", { text: String(value) })])),
  );
  if (s.ai && s.ai.model) $("ai-model").textContent = t("privacy.ai.model", { model: s.ai.model });
  if (s.export_url) $("export").href = s.export_url;
  drawLock(s.app_lock || { enabled: false });
}

function drawLock(lock) {
  $("lock").hidden = false;
  $("lock-state").textContent = t(lock.enabled ? "privacy.lock.on" : "privacy.lock.off");
  $("pin-field").hidden = lock.enabled;
  $("lock-save").textContent = t(lock.enabled ? "privacy.lock.remove" : "privacy.lock.turnOn");
  rememberLock(lock);
}

$("lock-form").addEventListener("submit", (event) => {
  event.preventDefault();
  const enabled = summary && summary.app_lock && summary.app_lock.enabled;
  const pin = $("pin").value.trim();
  const password = $("lock-password").value;
  if (!enabled && !/^[0-9]{4,8}$/.test(pin)) {
    toast(t("privacy.lock.pinRule"), "error");
    return;
  }
  busy($("lock-save"), t("common.state.saving"), async () => {
    try {
      if (enabled) await api.delete("/privacy/pin", { password });
      else await api.post("/privacy/pin", { pin, password });
      const lock = { ...(summary.app_lock || {}), enabled: !enabled };
      summary.app_lock = lock;
      $("pin").value = "";
      $("lock-password").value = "";
      drawLock(lock);
      toast(t(lock.enabled ? "privacy.lock.turnedOn" : "privacy.lock.turnedOff"), "success");
    } catch (error) {
      toast(error.code === "wrong_password" ? t("privacy.lock.wrongPassword") : error.message, "error");
    }
  });
});

if (summary) draw(summary);
else {
  api
    .get("/privacy/summary")
    .then(draw)
    .catch((error) => showError($("stored"), error.message));
}
