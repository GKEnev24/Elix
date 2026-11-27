// Assistant chat: conversation list, messages, typing indicator, starter chips,
// crisis card when a message is marked as a crisis.

import { consentCard } from "../analysis-view.js";
import { api } from "../api.js";
import { logCard } from "../log-card.js";
import { clear, confirmDialog, crisisCard, el, showError, toast } from "../dom.js";
import { suggestionName } from "../emotions.js";
import { formatDate, formatDateTime, pageData, t } from "../i18n.js";

const $ = (id) => document.getElementById(id);
let conversationId = null;
let sending = false;

function bubble(message) {
  const mine = message.role === "user";
  return el("li", { class: `msg ${mine ? "msg-user" : "msg-bot"} animate-rise` }, [
    el("span", { class: "sr-only", text: `${mine ? t("assistant.you") : t("assistant.bot")}: ` }),
    el("p", { class: "msg-text", "data-translate": true, text: message.content }),
    message.created_at && el("time", { class: "msg-time", datetime: message.created_at, text: formatDateTime(message.created_at) }),
  ]);
}

function scrollDown() {
  const list = $("messages");
  list.scrollTop = list.scrollHeight;
}

function showWelcome() {
  clear($("messages")).append(bubble({ role: "assistant", content: t("assistant.welcome") }));
  drawStarters(window.I18N.assistant.starters);
}

function drawStarters(items) {
  clear($("starters")).append(
    ...items.map((text) => {
      const chip = el("button", { type: "button", class: "chip", text });
      chip.addEventListener("click", () => send(text));
      return chip;
    }),
  );
}

async function send(text) {
  const message = text.trim();
  if (!message || sending) return;
  sending = true;
  $("send").disabled = true;
  clear($("starters"));
  $("messages").append(bubble({ role: "user", content: message, created_at: new Date().toISOString() }));
  $("message").value = "";
  $("typing").hidden = false;
  scrollDown();

  try {
    const data = await api.post("/ai/chat", { conversation_id: conversationId || undefined, message });
    const isNew = !conversationId;
    conversationId = data.conversation_id;
    $("messages").append(bubble(data.reply));
    if (data.crisis || data.reply.crisis) {
      $("messages").append(el("li", { class: "msg-card" }, [crisisCard()]));
    } else {
      // what the reply noted from the story, if anything
      const card = logCard(data.log || data.reply.log);
      if (card) $("messages").append(card);
    }
    if (!(data.crisis || data.reply.crisis) && data.suggestions && data.suggestions.length) {
      drawStarters(data.suggestions.map((s) => `${suggestionName(s.type)}: ${s.text}`.slice(0, 120)));
    }
    if (isNew) loadConversations();
  } catch (error) {
    if (error.code === "ai_consent_required") askConsent();
    else toast(error.message || t("assistant.error"), "error");
    $("message").value = message;
  } finally {
    $("typing").hidden = true;
    sending = false;
    $("send").disabled = false;
    scrollDown();
    $("message").focus();
  }
}

$("chat-form").addEventListener("submit", (event) => {
  event.preventDefault();
  send($("message").value);
});

// Enter sends, Shift+Enter makes a new line
$("message").addEventListener("keydown", (event) => {
  if (event.key === "Enter" && !event.shiftKey && !event.isComposing) {
    event.preventDefault();
    send($("message").value);
  }
});

$("new-chat").addEventListener("click", () => {
  conversationId = null;
  markActive();
  showWelcome();
  $("message").focus();
});

function markActive() {
  for (const link of $("conversations").querySelectorAll("[data-id]")) {
    if (link.dataset.id === conversationId) link.setAttribute("aria-current", "true");
    else link.removeAttribute("aria-current");
  }
}

async function openConversation(id) {
  conversationId = id;
  markActive();
  try {
    const data = await api.get(`/ai/conversations/${encodeURIComponent(id)}`);
    clear($("starters"));
    const list = clear($("messages"));
    for (const message of data.messages) {
      list.append(bubble(message));
      if (message.role !== "assistant") continue;
      if (message.crisis) {
        list.append(el("li", { class: "msg-card" }, [crisisCard()]));
      } else {
        // what that reply noted, kept with the conversation
        const card = logCard(message.log);
        if (card) list.append(card);
      }
    }
    scrollDown();
  } catch (error) {
    showError($("messages"), error.message || t("assistant.loadError"));
  }
}

async function loadConversations(given = null) {
  const list = $("conversations");
  let data = given;
  try {
    if (!data) data = await api.get("/ai/conversations");
  } catch {
    return;
  }
  clear(list);
  if (!data.items.length) {
    list.append(el("li", { class: "muted small", text: t("assistant.noConversations") }));
    return;
  }
  for (const item of data.items) {
    const open = el("button", { type: "button", class: "convo", "data-id": item.id }, [
      el("span", { class: "strong clamp", text: item.title || t("assistant.untitled", { date: formatDate(item.created_at) }) }),
      el("span", { class: "small muted", text: formatDateTime(item.updated_at) }),
    ]);
    open.addEventListener("click", () => openConversation(item.id));
    const remove = el("button", { type: "button", class: "chip-x", "aria-label": t("assistant.deleteConversation"), text: "×" });
    remove.addEventListener("click", async () => {
      if (!(await confirmDialog({ message: t("assistant.confirmDelete"), confirmLabel: t("common.actions.delete"), danger: true }))) return;
      try {
        await api.delete(`/ai/conversations/${encodeURIComponent(item.id)}`);
        toast(t("assistant.deleted"), "success");
        if (conversationId === item.id) {
          conversationId = null;
          showWelcome();
        }
        loadConversations();
      } catch (error) {
        toast(error.message, "error");
      }
    });
    list.append(el("li", { class: "convo-row" }, [open, remove]));
  }
  markActive();
}

function askConsent() {
  $("send").disabled = true;
  clear($("consent-slot")).append(
    consentCard(() => {
      $("send").disabled = false;
    }),
  );
}

async function init() {
  showWelcome();
  const initial = pageData();
  try {
    const privacy = initial.privacy || (await api.get("/privacy"));
    if (!privacy.ai_consent) askConsent();
  } catch {
    /* the server will say if consent is missing */
  }
  loadConversations(initial.conversations || null);
}

init();
