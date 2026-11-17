// Settings: profile, password, privacy and AI consent, reminders and browser
// notifications, data download and wipe, account deletion with type-to-confirm.

import { api } from "../api.js";
import { busy, clear, confirmDialog, el, showError, toast } from "../dom.js";
import { formatDate, formatDateTime, pageData, t } from "../i18n.js";
import { askPermission, permissionState, refreshBell } from "../notify.js";

const $ = (id) => document.getElementById(id);

// ---------- profile ----------

function fillProfile(user) {
  $("p-email").value = user.email;
  $("p-name").value = user.display_name;
  $("p-language").value = user.language;
  $("p-timezone").value = user.timezone || "";
  $("p-age").value = user.age_group || "";
  if (user.avatar_color) $("p-color").value = user.avatar_color;
}

$("profile-form").addEventListener("submit", (event) => {
  event.preventDefault();
  const name = $("p-name").value.trim();
  if (!name) {
    $("p-name").setAttribute("aria-invalid", "true");
    $("p-name").focus();
    return;
  }
  $("p-name").removeAttribute("aria-invalid");
  const body = {
    display_name: name,
    language: $("p-language").value,
    timezone: $("p-timezone").value.trim() || undefined,
    age_group: $("p-age").value || undefined,
    avatar_color: $("p-color").value,
  };
  busy($("profile-save"), t("common.state.saving"), async () => {
    try {
      await api.patch("/account/profile", body);
      toast(t("settings.profile.saved"), "success");
      // a new language takes effect through the normal language switch
      if (body.language !== document.documentElement.lang) {
        location.assign(`/lang/${body.language}?next=${encodeURIComponent("/settings")}`);
      }
    } catch (error) {
      toast(error.message, "error");
    }
  });
});

// ---------- password ----------

$("password-form").addEventListener("submit", (event) => {
  event.preventDefault();
  const error = $("password-error");
  const current = $("pw-current").value;
  const next = $("pw-new").value;
  const problem = !current
    ? t("auth.errors.passwordRequired")
    : next.length < 8
      ? t("auth.errors.passwordShort")
      : next !== $("pw-repeat").value
        ? t("auth.errors.passwordMismatch")
        : "";
  error.textContent = problem;
  error.hidden = !problem;
  if (problem) return;

  busy($("password-save"), t("common.state.saving"), async () => {
    try {
      await api.post("/account/change-password", { current_password: current, new_password: next });
      event.target.reset();
      toast(t("settings.password.saved"), "success");
    } catch (problem) {
      error.textContent = problem.code === "invalid_credentials" || problem.code === "wrong_password" ? t("settings.password.wrong") : problem.message;
      error.hidden = false;
    }
  });
});

// ---------- privacy ----------

function fillPrivacy(p) {
  $("pr-ai").checked = p.ai_consent;
  $("pr-private").checked = p.profile_visibility === "private";
  $("pr-analytics").checked = p.analytics_opt_in;
  $("pr-ai-since").textContent = p.ai_consent && p.consent_at ? t("settings.privacy.consentSince", { date: formatDate(p.consent_at) }) : "";
}

async function savePrivacy(body, input) {
  input.disabled = true;
  try {
    fillPrivacy(await api.patch("/privacy", body));
    toast(t("settings.privacy.saved"), "success");
  } catch (error) {
    input.checked = !input.checked;
    toast(error.message, "error");
  } finally {
    input.disabled = false;
  }
}

$("pr-ai").addEventListener("change", (e) => savePrivacy({ ai_consent: e.target.checked }, e.target));
$("pr-private").addEventListener("change", (e) => savePrivacy({ profile_visibility: e.target.checked ? "private" : "public" }, e.target));
$("pr-analytics").addEventListener("change", (e) => savePrivacy({ analytics_opt_in: e.target.checked }, e.target));

// ---------- reminders ----------

const N = {
  "n-enabled": "enabled",
  "n-checkin": "checkin_enabled",
  "n-journal": "journal_enabled",
  "n-weekly": "weekly_summary_enabled",
  "n-goals": "goal_reminders_enabled",
};

function fillNotifications(s) {
  for (const [id, key] of Object.entries(N)) $(id).checked = s[key];
  $("n-checkin-time").value = String(s.checkin_time).slice(0, 5);
  $("n-journal-time").value = String(s.journal_time).slice(0, 5);
  $("n-details").disabled = !s.enabled;
}

async function saveNotifications(body, input) {
  try {
    fillNotifications(await api.patch("/notifications/settings", body));
    toast(t("settings.notifications.saved"), "success");
  } catch (error) {
    if (input && input.type === "checkbox") input.checked = !input.checked;
    toast(error.message, "error");
  }
}

for (const [id, key] of Object.entries(N)) {
  $(id).addEventListener("change", (e) => saveNotifications({ [key]: e.target.checked }, e.target));
}
$("n-checkin-time").addEventListener("change", (e) => e.target.value && saveNotifications({ checkin_time: e.target.value }));
$("n-journal-time").addEventListener("change", (e) => e.target.value && saveNotifications({ journal_time: e.target.value }));

function drawPermission() {
  const state = permissionState();
  $("n-permission").textContent = t(`settings.notifications.${state === "default" ? "browserHint" : state}`);
  $("n-allow").hidden = state !== "default";
}

$("n-allow").addEventListener("click", async () => {
  await askPermission();
  drawPermission();
});

async function loadInbox(given = null) {
  const list = $("n-inbox");
  try {
    const data = given || (await api.get("/notifications"));
    clear(list);
    if (!data.items.length) {
      list.append(el("li", { class: "muted", text: t("settings.notifications.inboxEmpty") }));
      return;
    }
    list.append(
      ...data.items.map((n) => {
        const read = el("button", { type: "button", class: "btn btn-ghost btn-small", text: t("settings.notifications.markRead") });
        read.hidden = Boolean(n.read_at);
        read.addEventListener("click", async () => {
          try {
            await api.post(`/notifications/${encodeURIComponent(n.id)}/read`);
            read.hidden = true;
            item.classList.remove("unread");
            refreshBell();
          } catch (error) {
            toast(error.message, "error");
          }
        });
        const item = el("li", { class: `inbox-item${n.read_at ? "" : " unread"}` }, [
          el("div", { class: "grow" }, [el("p", { text: n.text }), el("p", { class: "small muted", text: formatDateTime(n.created_at) })]),
          read,
        ]);
        return item;
      }),
    );
  } catch {
    clear(list);
  }
}

$("n-read-all").addEventListener("click", async () => {
  const buttons = [...$("n-inbox").querySelectorAll("button:not([hidden])")];
  for (const button of buttons) button.click();
});

// ---------- data and account ----------

$("wipe").addEventListener("click", async () => {
  const password = await confirmDialog({
    title: t("settings.danger.wipeTitle"),
    message: t("settings.data.wipeHint"),
    confirmLabel: t("settings.data.wipe"),
    danger: true,
    typeWord: t("settings.danger.word"),
    password: t("settings.danger.password"),
  });
  if (!password) return;
  try {
    await api.delete("/privacy/data", { password });
    toast(t("settings.data.wiped"), "success");
  } catch (error) {
    toast(error.code === "invalid_credentials" ? t("settings.password.wrong") : error.message, "error");
  }
});

$("delete-account").addEventListener("click", async () => {
  const password = await confirmDialog({
    title: t("settings.danger.dialogTitle"),
    message: t("settings.danger.text"),
    confirmLabel: t("settings.danger.confirm"),
    danger: true,
    typeWord: t("settings.danger.word"),
    password: t("settings.danger.password"),
  });
  if (!password) return;
  try {
    await api.delete("/account", { password });
    location.assign("/");
  } catch (error) {
    toast(error.code === "invalid_credentials" ? t("settings.password.wrong") : error.message, "error");
  }
});

async function load() {
  clear($("settings-state"));
  $("settings").hidden = false;
  try {
    const initial = pageData();
    const [me, privacy, notifications] = await Promise.all([
      initial.user || initial.profile ? { user: initial.user || initial.profile } : api.get("/auth/me"),
      initial.privacy || api.get("/privacy"),
      initial.notification_settings || api.get("/notifications/settings"),
    ]);
    if (me.user) fillProfile(me.user);
    fillPrivacy(privacy);
    fillNotifications(notifications);
  } catch (error) {
    $("settings").hidden = true;
    showError($("settings-state"), error.message || t("settings.loadError"), load);
    return;
  }
  drawPermission();
  loadInbox(pageData().notifications || null);
  if (location.hash) document.querySelector(location.hash)?.scrollIntoView();
}

load();
