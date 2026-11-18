// Privacy page: what is stored on this computer (GET /api/privacy/summary).
// The server usually draws it; this only fills it in when it came without data.

import { api } from "../api.js";
import { clear, el, showError } from "../dom.js";
import { pageData, t } from "../i18n.js";

const $ = (id) => document.getElementById(id);

function label(key) {
  const text = t(`privacy.stored.${key}`);
  return text === `privacy.stored.${key}` ? key : text;
}

function draw(s) {
  clear($("stored")).append(
    ...Object.entries(s.counts || {}).map(([key, value]) => el("div", {}, [el("dt", { text: label(key) }), el("dd", { text: String(value) })])),
  );
  if (s.ai && s.ai.model) $("ai-model").textContent = t("privacy.ai.model", { model: s.ai.model });
  if (s.app_lock) {
    $("lock").hidden = false;
    $("lock-state").textContent = t(s.app_lock.enabled ? "privacy.lock.on" : "privacy.lock.off");
  }
}

if (!pageData().summary) {
  api
    .get("/privacy/summary")
    .then(draw)
    .catch((error) => showError($("stored"), error.message));
}
