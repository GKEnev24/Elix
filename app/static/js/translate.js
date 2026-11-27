// Shows the user's own text in the page language. Text marked with data-translate that
// is in the other language (a Bulgarian entry in the English interface, or the other
// way round) is translated by the local model through POST /api/ai/translate.
// Without AI consent or with the model off the original simply stays; the original is
// always one hover away (title) and the text is marked as translated.

import { api } from "./api.js";
import { t } from "./i18n.js";

const target = document.documentElement.lang === "en" ? "en" : "bg";
const OFF_KEY = "elix_translate_off";
const BATCH = 30;
const memory = new Map(); // original text -> translation, for this page
const waiting = new Set();
let timer = null;

// "bg" or "en" by the letters used; null when there are too few letters to tell
function languageOf(text) {
  const cyrillic = (text.match(/[Ѐ-ӿ]/g) || []).length;
  const latin = (text.match(/[A-Za-z]/g) || []).length;
  if (cyrillic + latin < 3) return null;
  return cyrillic >= latin ? "bg" : "en";
}

// after a failure, stop asking for a while (consent off: longer, model down: shorter)
function isOff() {
  try {
    return Number(sessionStorage.getItem(OFF_KEY) || 0) > Date.now();
  } catch {
    return false;
  }
}

function pause(minutes) {
  try {
    sessionStorage.setItem(OFF_KEY, String(Date.now() + minutes * 60000));
  } catch {
    /* without storage we simply try again on the next page */
  }
}

function apply(node, translation) {
  const original = node.textContent.trim();
  node.dataset.original = original;
  node.dataset.translated = translation;
  node.textContent = translation;
  node.lang = target;
  node.classList.add("is-translated");
  node.title = t("common.translated", { text: original });
}

function consider(node) {
  // the page itself replaced a translated text: start again with the new one
  if (node.dataset.translated !== undefined && node.textContent.trim() !== node.dataset.translated) {
    delete node.dataset.translated;
    delete node.dataset.original;
    node.classList.remove("is-translated");
    node.removeAttribute("title");
  }
  if (node.dataset.translated !== undefined) return;
  const text = node.textContent.trim();
  const language = languageOf(text);
  if (!language || language === target) return;
  if (memory.has(text)) {
    apply(node, memory.get(text));
    return;
  }
  waiting.add(node);
  clearTimeout(timer);
  timer = setTimeout(flush, 120);
}

async function flush() {
  const nodes = [...waiting].filter((node) => node.isConnected);
  waiting.clear();
  if (!nodes.length || isOff()) return;
  const texts = [...new Set(nodes.map((node) => node.textContent.trim()))].slice(0, BATCH);
  const later = nodes.filter((node) => !texts.includes(node.textContent.trim()));
  try {
    const { items } = await api.post("/ai/translate", { items: texts, target });
    texts.forEach((text, i) => memory.set(text, items[i]));
  } catch (error) {
    pause(error.status === 403 ? 30 : 5);
    return;
  }
  for (const node of nodes) {
    const text = node.textContent.trim();
    const translation = memory.get(text);
    if (translation && translation !== text) apply(node, translation);
  }
  later.forEach(consider);
}

function scan(root) {
  if (root.nodeType !== Node.ELEMENT_NODE) return;
  if (root.matches("[data-translate]")) consider(root);
  root.querySelectorAll("[data-translate]").forEach(consider);
}

export function startTranslation() {
  if (!document.getElementById("bell")) return; // signed-in pages only
  scan(document.body);
  new MutationObserver((changes) => {
    for (const change of changes) {
      if (change.target.nodeType === Node.ELEMENT_NODE && change.target.matches("[data-translate]")) consider(change.target);
      change.addedNodes.forEach(scan);
    }
  }).observe(document.body, { childList: true, subtree: true });
}
