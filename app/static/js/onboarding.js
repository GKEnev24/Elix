// A short welcome tour shown once, the first time a signed-in user opens the dashboard.

import { el } from "./dom.js";
import { t } from "./i18n.js";

const KEY = "elix_tour_done";

function done() {
  try {
    return localStorage.getItem(KEY) === "1";
  } catch {
    return true; // without storage the tour would show every time, so skip it
  }
}

function markDone() {
  try {
    localStorage.setItem(KEY, "1");
  } catch {
    /* nothing to remember then */
  }
}

export function startTour({ force = false } = {}) {
  if (!force && done()) return;
  const steps = window.I18N.onboarding.steps;
  let index = 0;

  const title = el("h2", { id: "tour-title" });
  const text = el("p", { id: "tour-text" });
  const progress = el("p", { class: "small muted" });
  const dots = el("div", { class: "tour-dots", "aria-hidden": "true" }, steps.map(() => el("i")));
  const back = el("button", { type: "button", class: "btn btn-ghost btn-small", text: t("onboarding.back") });
  const next = el("button", { type: "button", class: "btn btn-small" });
  const skip = el("button", { type: "button", class: "btn btn-ghost btn-small", text: t("onboarding.skip") });

  const dialog = el("dialog", { class: "dialog tour", "aria-labelledby": "tour-title", "aria-describedby": "tour-text" }, [
    el("div", { class: "stack" }, [
      el("span", { class: "tour-logo animate-bob", "aria-hidden": "true" }),
      title,
      text,
      dots,
      progress,
      el("div", { class: "row row-between" }, [skip, el("div", { class: "row" }, [back, next])]),
    ]),
  ]);

  function draw() {
    const step = steps[index];
    title.textContent = step.title;
    text.textContent = step.text;
    progress.textContent = t("onboarding.progress", { n: index + 1, total: steps.length });
    [...dots.children].forEach((dot, i) => dot.classList.toggle("on", i === index));
    back.hidden = index === 0;
    next.textContent = index === steps.length - 1 ? t("onboarding.finish") : t("onboarding.next");
    next.focus();
  }

  let finished = false;
  const close = () => {
    if (finished) return;
    finished = true;
    markDone();
    if (dialog.open) dialog.close();
    dialog.remove();
  };
  next.addEventListener("click", () => {
    if (index === steps.length - 1) close();
    else {
      index += 1;
      draw();
    }
  });
  back.addEventListener("click", () => {
    index = Math.max(0, index - 1);
    draw();
  });
  skip.addEventListener("click", close);
  dialog.addEventListener("close", close);

  document.body.append(dialog);
  dialog.showModal();
  draw();
}
