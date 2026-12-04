// The personal safety plan: five short steps filled by tapping ideas or typing.
// Every change saves by itself (no save button to forget), only for this user.

import { api } from "../api.js";
import { el } from "../dom.js";
import { pageData, t } from "../i18n.js";

const S = window.I18N.safety;
// reaching out comes last: it sits right above nothing but the help lines it leads to
const STEPS = ["warning_signs", "coping", "distractions", "reasons", "contacts"];
const ICONS = { warning_signs: "⚠️", coping: "🧘", distractions: "🌳", contacts: "📞", reasons: "💛" };
const plan = { ...{ warning_signs: [], coping: [], distractions: [], contacts: [], reasons: [] }, ...(pageData().safety_plan || {}) };
const $ = (id) => document.getElementById(id);

// ---------- saving: a short pause after the last change, then one request ----------

let timer = null;
function save(part) {
  $("sp-saved").textContent = t("safety.saving");
  clearTimeout(timer);
  timer = setTimeout(async () => {
    try {
      await api.put("/safety-plan", { [part]: plan[part] });
      $("sp-saved").textContent = t("safety.saved");
    } catch (error) {
      $("sp-saved").textContent = error.message;
    }
  }, 500);
  drawProgress();
}

function drawProgress() {
  const done = STEPS.filter((s) => plan[s].length).length;
  $("sp-progress").textContent = t("safety.progress", { done });
  $("sp-progress").classList.toggle("is-done", done === STEPS.length);
}

// ---------- one step ----------

const label = (item) => (typeof item === "string" ? item : item.name);

function step(part, index) {
  const texts = S.steps[part];
  const li = el("li", { class: "card sp-step" });

  function draw() {
    const items = plan[part];
    const chosen = el(
      "ul",
      { class: "plain-list sp-chosen" },
      items.map((item, i) => {
        const x = el("button", { type: "button", class: "chip-x", "aria-label": t("safety.remove", { item: label(item) }), text: "×" });
        x.addEventListener("click", () => {
          plan[part].splice(i, 1);
          save(part);
          draw();
        });
        if (part !== "contacts") return el("li", { class: "chip sp-chip" }, [el("span", { text: item }), x]);
        // contacts: a name, a phone field and a call button
        const phone = el("input", { class: "input sp-phone", type: "tel", inputmode: "tel", maxlength: "30", value: item.phone || "", placeholder: t("safety.phone"), "aria-label": `${t("safety.phone")}: ${item.name}` });
        phone.addEventListener("input", () => {
          item.phone = phone.value.replace(/[^0-9+()\- ]/g, "");
          save(part);
        });
        const call = item.phone ? el("a", { class: "btn btn-small", href: `tel:${item.phone.replace(/[^0-9+]/g, "")}`, text: t("safety.call") }) : null;
        return el("li", { class: "sp-contact" }, [el("span", { class: "strong", text: item.name }), phone, call, x]);
      }),
    );

    const taken = new Set(items.map(label));
    const ideas = texts.ideas.filter((idea) => !taken.has(idea));
    const ideaRow = ideas.length
      ? el("div", { class: "sp-ideas" }, [
          el("span", { class: "small muted", text: t("safety.suggested") }),
          ...ideas.map((idea) => {
            const b = el("button", { type: "button", class: "chip sp-idea", text: `+ ${idea}` });
            b.addEventListener("click", () => add(idea));
            return b;
          }),
        ])
      : null;

    const input = el("input", { class: "input grow", maxlength: "120", placeholder: t("safety.addOwn"), "aria-label": `${texts.title}: ${t("safety.addOwn")}` });
    const button = el("button", { type: "button", class: "btn btn-secondary btn-small", text: t("safety.add") });
    const submit = () => {
      const value = input.value.trim();
      if (value) add(value);
    };
    button.addEventListener("click", submit);
    input.addEventListener("keydown", (event) => {
      if (event.key === "Enter") {
        event.preventDefault();
        submit();
      }
    });

    li.classList.toggle("is-filled", items.length > 0);
    li.replaceChildren(
      el("div", { class: "sp-head" }, [
        el("span", { class: "sp-num", "aria-hidden": "true", text: items.length ? "✓" : String(index + 1) }),
        el("span", { class: "sp-icon", "aria-hidden": "true", text: ICONS[part] }),
        el("div", {}, [el("h2", { text: texts.title }), el("p", { class: "small muted", text: texts.hint })]),
      ]),
      items.length ? chosen : null,
      ideaRow,
      plan[part].length < (part === "contacts" ? 8 : 10) ? el("div", { class: "row sp-add" }, [input, button]) : null,
    );
  }

  function add(value) {
    if (plan[part].some((item) => label(item) === value)) return;
    plan[part].push(part === "contacts" ? { name: value, phone: "" } : value);
    save(part);
    draw();
    const phone = li.querySelector(".sp-contact:last-child .sp-phone");
    if (phone) phone.focus();
  }

  draw();
  return li;
}

$("sp-steps").replaceChildren(...STEPS.map(step));
drawProgress();
