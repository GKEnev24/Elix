// Screen lock for a shared device. When the PIN is on, this device remembers
// that (localStorage) and every page asks for the PIN after `relock_minutes`
// without use. The server checks the PIN (POST /api/privacy/unlock); the
// session itself keeps working, so this only covers the screen.

import { api } from "./api.js";
import { el } from "./dom.js";
import { t } from "./i18n.js";

const FLAG = "elix_lock"; // {"minutes": 5} while the lock is on
const SEEN = "elix_lock_seen"; // last time the app was used unlocked

function read(storage, key) {
  try {
    return storage.getItem(key);
  } catch {
    return null;
  }
}

function write(storage, key, value) {
  try {
    if (value === null) storage.removeItem(key);
    else storage.setItem(key, value);
  } catch {
    /* without storage the lock simply isn't shown */
  }
}

// the privacy page calls this with the server's app_lock
export function rememberLock(appLock) {
  if (appLock && appLock.enabled) write(localStorage, FLAG, JSON.stringify({ minutes: appLock.relock_minutes || 5 }));
  else write(localStorage, FLAG, null);
  touch();
}

function touch() {
  write(sessionStorage, SEEN, String(Date.now()));
}

function showLock() {
  const input = el("input", { class: "input pin-input", id: "lock-pin", type: "password", inputmode: "numeric", autocomplete: "off", maxlength: "8", pattern: "[0-9]*" });
  const error = el("p", { class: "field-error", id: "lock-error", role: "alert", hidden: true });
  const submit = el("button", { class: "btn", type: "submit", text: t("privacy.lock.unlock") });
  const form = el("form", { class: "stack lock-form" }, [
    el("h1", { id: "lock-title", text: t("privacy.lock.locked") }),
    el("div", { class: "field" }, [el("label", { for: "lock-pin", text: t("privacy.lock.pin") }), input, error]),
    submit,
  ]);
  const screen = el("div", { class: "lock-screen", role: "dialog", "aria-modal": "true", "aria-labelledby": "lock-title" }, [form]);
  const main = document.getElementById("content");
  if (main) main.setAttribute("inert", "");
  document.body.classList.add("is-locked");

  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    submit.disabled = true;
    try {
      await api.post("/privacy/unlock", { pin: input.value });
      screen.remove();
      if (main) main.removeAttribute("inert");
      document.body.classList.remove("is-locked");
      touch();
    } catch (err) {
      error.textContent = err.code === "wrong_pin" ? t("privacy.lock.wrong") : err.message;
      error.hidden = false;
      input.value = "";
      input.focus();
    } finally {
      submit.disabled = false;
    }
  });

  document.body.append(screen);
  input.focus();
}

export function startAppLock() {
  if (!document.querySelector("[data-logout]")) return; // signed out
  const flag = read(localStorage, FLAG);
  if (!flag) return;
  let minutes = 5;
  try {
    minutes = JSON.parse(flag).minutes || 5;
  } catch {
    /* keep 5 */
  }
  const seen = Number(read(sessionStorage, SEEN) || 0);
  if (Date.now() - seen > minutes * 60 * 1000) showLock();
  else touch();
  for (const type of ["pointerdown", "keydown"]) {
    document.addEventListener(type, () => document.body.classList.contains("is-locked") || touch(), { passive: true });
  }
}
