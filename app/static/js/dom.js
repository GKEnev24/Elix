// Small helpers for building the page safely. User text only ever goes in
// through textContent or setAttribute, never through innerHTML.

import { t } from "./i18n.js";

// el("li", { class: "chip", text: entry.title }, [child, child])
export function el(tag, props = {}, children = []) {
  const node = document.createElement(tag);
  for (const [name, value] of Object.entries(props)) {
    if (value === null || value === undefined || value === false) continue;
    if (name === "text") node.textContent = value;
    else if (name === "class") node.className = value;
    else if (name === "dataset") Object.assign(node.dataset, value);
    else if (name === "style") Object.assign(node.style, value);
    else if (name.startsWith("on")) node.addEventListener(name.slice(2), value);
    else node.setAttribute(name, value === true ? "" : value);
  }
  for (const child of [].concat(children)) {
    if (child === null || child === undefined || child === false) continue;
    node.append(child);
  }
  return node;
}

export function clear(node) {
  node.replaceChildren();
  return node;
}

export function toast(message, kind = "info", timeout = 5000) {
  const area = document.getElementById("toasts");
  if (!area) return;
  const close = el("button", { type: "button", "aria-label": t("common.actions.close"), text: "×" });
  const item = el("div", { class: `toast toast-${kind}` }, [el("span", { text: message }), close]);
  const remove = () => item.remove();
  close.addEventListener("click", remove);
  area.append(item);
  if (timeout) setTimeout(remove, timeout);
}

export function showLoading(target, message = t("common.state.loading")) {
  clear(target).append(
    el("div", { class: "state", role: "status" }, [
      el("div", { class: "spinner", "aria-hidden": "true" }),
      el("p", { text: message }),
    ]),
  );
}

export function showSkeleton(target, count = 3) {
  clear(target).setAttribute("aria-busy", "true");
  target.append(el("span", { class: "sr-only", role: "status", text: t("common.state.loading") }));
  for (let i = 0; i < count; i += 1) {
    target.append(el("div", { class: "skeleton skeleton-card", "aria-hidden": "true" }));
  }
}

export function showEmpty(target, { title, text, action } = {}) {
  target.removeAttribute("aria-busy");
  clear(target).append(
    el("div", { class: "state" }, [
      title && el("h3", { text: title }),
      el("p", { text: text || t("common.state.empty") }),
      action && el("a", { class: "btn", href: action.href, text: action.label }),
    ]),
  );
}

export function showError(target, message, onRetry) {
  target.removeAttribute("aria-busy");
  clear(target).append(
    el("div", { class: "state state-error", role: "alert" }, [
      el("p", { text: message || t("common.errors.generic") }),
      onRetry &&
        el("button", {
          type: "button",
          class: "btn btn-secondary btn-small",
          text: t("common.actions.retry"),
          onclick: onRetry,
        }),
    ]),
  );
}

// the support card that replaces tips whenever an answer is marked as a crisis
export function crisisCard() {
  const line = (number, label) =>
    el("li", {}, [
      el("a", { href: `tel:${number.replace(/\s/g, "")}` }, [
        el("strong", { text: number }),
        el("span", { text: label }),
      ]),
    ]);
  return el("section", { class: "card crisis stack", role: "note" }, [
    el("h3", { text: t("common.crisis.title") }),
    el("p", { text: t("common.crisis.text") }),
    el("p", { text: t("common.crisis.adult") }),
    el("ul", { class: "crisis-lines" }, [
      line("116 111", t("common.crisis.helpline")),
      line("112", t("common.crisis.emergency")),
    ]),
    el("div", {}, [el("a", { class: "btn btn-secondary btn-small", href: "/safety-plan", text: t("safety.open") })]),
  ]);
}

// A modal question built on <dialog>. Resolves to true when confirmed.
// With `typeWord`, the confirm button stays off until that word is typed;
// with `password`, the promise resolves to the typed password instead of true.
export function confirmDialog({ title, message, confirmLabel, danger = false, typeWord, password } = {}) {
  return new Promise((resolve) => {
    const confirm = el("button", {
      type: "submit",
      class: danger ? "btn btn-danger" : "btn",
      text: confirmLabel || t("common.dialog.confirm"),
    });
    const cancel = el("button", { type: "button", class: "btn btn-secondary", text: t("common.dialog.cancel") });
    const fields = [];
    let wordInput = null;
    let passwordInput = null;

    if (typeWord) {
      wordInput = el("input", { class: "input", id: "dialog-word", autocomplete: "off", spellcheck: "false" });
      fields.push(
        el("div", { class: "field" }, [
          el("label", { for: "dialog-word", text: t("settings.danger.typeToConfirm", { word: typeWord }) }),
          wordInput,
        ]),
      );
    }
    if (password) {
      passwordInput = el("input", { class: "input", id: "dialog-password", type: "password", autocomplete: "current-password" });
      fields.push(
        el("div", { class: "field" }, [el("label", { for: "dialog-password", text: password }), passwordInput]),
      );
    }

    const update = () => {
      const wordOk = !wordInput || wordInput.value.trim() === typeWord;
      const passOk = !passwordInput || passwordInput.value.length > 0;
      confirm.disabled = !(wordOk && passOk);
    };
    for (const input of [wordInput, passwordInput]) if (input) input.addEventListener("input", update);
    update();

    const form = el("form", { method: "dialog", class: "stack" }, [
      el("h2", { id: "dialog-title", text: title || t("common.dialog.confirm") }),
      message && el("p", { text: message }),
      ...fields,
      el("div", { class: "row row-end" }, [cancel, confirm]),
    ]);
    const dialog = el("dialog", { class: "dialog", "aria-labelledby": "dialog-title" }, [form]);

    // settle once, straight from the button, so the answer never waits on the
    // "close" event (which a background tab may deliver late)
    let settled = false;
    const finish = (value) => {
      if (settled) return;
      settled = true;
      if (dialog.open) dialog.close();
      dialog.remove();
      resolve(value);
    };
    form.addEventListener("submit", (event) => {
      event.preventDefault();
      if (confirm.disabled) return;
      finish(passwordInput ? passwordInput.value : true);
    });
    cancel.addEventListener("click", () => finish(false));
    // Escape closes the dialog without an answer
    dialog.addEventListener("close", () => finish(false));

    document.body.append(dialog);
    dialog.showModal();
    (wordInput || passwordInput || cancel).focus();
  });
}

// sets a button's text while it works and puts it back afterwards
export async function busy(button, label, work) {
  const before = button.textContent;
  button.disabled = true;
  button.setAttribute("aria-busy", "true");
  if (label) button.textContent = label;
  try {
    return await work();
  } finally {
    button.disabled = false;
    button.removeAttribute("aria-busy");
    button.textContent = before;
  }
}

// a <time> element with a readable local date
export function timeEl(value, text) {
  return el("time", { datetime: value, text });
}
