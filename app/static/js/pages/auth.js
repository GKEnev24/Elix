// Sign in, new account, forgotten password and new password forms.

import { api } from "../api.js";
import { t } from "../i18n.js";

const form = document.querySelector("form[data-auth]");
const done = document.querySelector("[data-auth-done]");
const kind = form.dataset.auth;
const button = form.querySelector('button[type="submit"]');
const formError = form.querySelector("[data-form-error]");

const EMAIL = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;

function value(name) {
  const input = form.elements[name];
  return input ? input.value : "";
}

function setError(name, message) {
  const input = form.elements[name];
  const note = document.getElementById(`${name}-error`);
  if (!input || !note) return;
  note.textContent = message || "";
  note.hidden = !message;
  if (message) input.setAttribute("aria-invalid", "true");
  else input.removeAttribute("aria-invalid");
}

function validate() {
  const problems = {};
  if ("email" in form.elements && !EMAIL.test(value("email").trim())) {
    problems.email = t("auth.errors.emailInvalid");
  }
  if ("display_name" in form.elements && !value("display_name").trim()) {
    problems.display_name = t("auth.errors.nameRequired");
  }
  if ("password" in form.elements) {
    if (kind === "login") {
      if (!value("password")) problems.password = t("auth.errors.passwordRequired");
    } else if (value("password").length < 8) {
      problems.password = t("auth.errors.passwordShort");
    }
  }
  if ("password_repeat" in form.elements && value("password_repeat") !== value("password")) {
    problems.password_repeat = t("auth.errors.passwordMismatch");
  }

  for (const input of form.elements) {
    if (input.name) setError(input.name, problems[input.name]);
  }
  const first = Object.keys(problems)[0];
  if (first) form.elements[first].focus();
  return !first;
}

// only a path on this site is accepted as the place to go after signing in
function nextPath() {
  const next = new URLSearchParams(location.search).get("next") || "";
  return next.startsWith("/") && !next.startsWith("//") && !next.startsWith("/\\") ? next : "/dashboard";
}

const SEND = {
  login: () =>
    api.post("/auth/login", {
      email: value("email").trim(),
      password: value("password"),
      remember: form.elements.remember.checked,
    }),
  register: () =>
    api.post("/auth/register", {
      email: value("email").trim(),
      display_name: value("display_name").trim(),
      password: value("password"),
    }),
  forgot: () => api.post("/auth/forgot-password", { email: value("email").trim() }),
  reset: () =>
    api.post("/auth/reset-password", { token: form.dataset.token, password: value("password") }),
};

function showDone() {
  form.hidden = true;
  done.hidden = false;
  done.setAttribute("tabindex", "-1");
  done.focus();
}

form.addEventListener("submit", async (event) => {
  event.preventDefault();
  formError.hidden = true;
  if (!validate()) return;

  button.disabled = true;
  button.textContent = button.dataset.working;
  try {
    await SEND[kind]();
    if (kind === "login" || kind === "register") location.assign(nextPath());
    else showDone();
  } catch (error) {
    const known = t(`auth.errors.${error.code}`);
    formError.textContent =
      known !== `auth.errors.${error.code}` ? known : error.message || t("common.errors.generic");
    formError.hidden = false;
    // problems the server found in single fields go under those fields
    for (const [name, problem] of Object.entries(error.fields || {})) {
      if (form.elements[name]) setError(name, problem);
    }
    button.textContent = button.dataset.label;
    // after a lockout the button stays off until the wait is over
    if (error.retryAfter) {
      setTimeout(() => {
        button.disabled = false;
        formError.hidden = true;
      }, error.retryAfter * 1000);
    } else {
      button.disabled = false;
    }
  }
});
