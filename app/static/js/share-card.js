// "Emotional weather" image for the mood map: drawn on a canvas from the
// counts of each feeling and the average mood only. No diary text, no notes,
// no names. A preview opens first; then it is shared (Web Share API) or saved.

import { el, toast } from "./dom.js";
import { emotionColor, emotionName } from "./emotions.js";
import { formatDate, formatNumber, t } from "./i18n.js";

const W = 1080;
const H = 1350;

function cssVar(name, fallback) {
  return getComputedStyle(document.documentElement).getPropertyValue(name).trim() || fallback;
}

function drawLogo(ctx, x, y, r) {
  const g = ctx.createLinearGradient(x - r, y - r, x + r, y + r);
  g.addColorStop(0, "#8e86f2");
  g.addColorStop(1, "#7fd8c0");
  ctx.fillStyle = g;
  ctx.beginPath();
  ctx.arc(x, y, r, 0, Math.PI * 2);
  ctx.fill();
  ctx.fillStyle = "#25234a";
  for (const dx of [-0.29, 0.29]) {
    ctx.beginPath();
    ctx.arc(x + dx * r, y - 0.17 * r, 0.13 * r, 0, Math.PI * 2);
    ctx.fill();
  }
  ctx.strokeStyle = "#25234a";
  ctx.lineWidth = 0.14 * r;
  ctx.lineCap = "round";
  ctx.beginPath();
  ctx.moveTo(x - 0.38 * r, y + 0.17 * r);
  ctx.quadraticCurveTo(x, y + 0.55 * r, x + 0.38 * r, y + 0.17 * r);
  ctx.stroke();
}

// data: the /api/moodmap answer (wheel: [{key, count}], trend: [{start, avg_mood}])
export function drawShareCard(canvas, data, period) {
  canvas.width = W;
  canvas.height = H;
  const ctx = canvas.getContext("2d");
  const bg = cssVar("--bg", "#f6f5ff");
  const text = cssVar("--ink", "#25234a");
  const muted = cssVar("--muted", "#6b6a8a");
  const font = getComputedStyle(document.body).fontFamily || "system-ui, sans-serif";

  ctx.fillStyle = bg;
  ctx.fillRect(0, 0, W, H);

  const slices = [...(data.wheel || [])].sort((a, b) => b.count - a.count).slice(0, 6);
  const total = slices.reduce((sum, s) => sum + s.count, 0) || 1;

  // soft colour clouds, one per feeling, sized by how often it came up
  slices.forEach((s, i) => {
    const angle = (i / Math.max(1, slices.length)) * Math.PI * 2 - Math.PI / 2;
    const cx = W / 2 + Math.cos(angle) * 230;
    const cy = 560 + Math.sin(angle) * 200;
    const r = 110 + (s.count / total) * 260;
    const g = ctx.createRadialGradient(cx, cy, 0, cx, cy, r);
    g.addColorStop(0, `${emotionColor(s.key)}cc`);
    g.addColorStop(1, `${emotionColor(s.key)}00`);
    ctx.fillStyle = g;
    ctx.fillRect(cx - r, cy - r, r * 2, r * 2);
  });

  ctx.fillStyle = text;
  ctx.textAlign = "left";
  ctx.font = `700 64px ${font}`;
  ctx.fillText(t("moodmap.share.cardTitle"), 80, 150);
  ctx.fillStyle = muted;
  ctx.font = `400 38px ${font}`;
  ctx.fillText(t(`moodmap.period.${period}`), 80, 210);

  const moods = (data.trend || []).map((p) => p.avg_mood).filter((v) => v != null);
  if (moods.length) {
    const five = moods.reduce((a, b) => a + b, 0) / moods.length + 3;
    ctx.fillStyle = text;
    ctx.font = `600 44px ${font}`;
    ctx.textAlign = "center";
    ctx.fillText(t("moodmap.share.average", { value: formatNumber(five) }), W / 2, 900);
  }

  // the feelings as a list of colour dots
  ctx.textAlign = "left";
  ctx.font = `500 40px ${font}`;
  slices.forEach((s, i) => {
    const col = i % 2;
    const row = Math.floor(i / 2);
    const x = 110 + col * 460;
    const y = 1000 + row * 80;
    ctx.fillStyle = emotionColor(s.key);
    ctx.beginPath();
    ctx.arc(x, y - 13, 18, 0, Math.PI * 2);
    ctx.fill();
    ctx.fillStyle = text;
    ctx.fillText(`${emotionName(s.key)} · ${Math.round((s.count / total) * 100)}%`, x + 36, y);
  });

  drawLogo(ctx, 110, H - 90, 38);
  ctx.fillStyle = text;
  ctx.font = `700 40px ${font}`;
  ctx.fillText(t("common.appName"), 165, H - 76);
  ctx.fillStyle = muted;
  ctx.font = `400 32px ${font}`;
  ctx.textAlign = "right";
  ctx.fillText(formatDate(new Date()), W - 80, H - 76);
}

function toBlob(canvas) {
  return new Promise((resolve) => canvas.toBlob(resolve, "image/png"));
}

export function openShareCard(data, period) {
  const canvas = el("canvas", { class: "share-canvas", role: "img", "aria-label": t("moodmap.share.alt") });
  drawShareCard(canvas, data, period);

  const share = el("button", { type: "button", class: "btn", text: t("moodmap.share.share") });
  const download = el("button", { type: "button", class: "btn btn-secondary", text: t("moodmap.share.download") });
  const cancel = el("button", { type: "button", class: "btn btn-ghost", text: t("common.dialog.cancel") });
  const dialog = el("dialog", { class: "dialog share-dialog", "aria-labelledby": "share-title" }, [
    el("div", { class: "stack" }, [
      el("h2", { id: "share-title", text: t("moodmap.share.title") }),
      el("p", { class: "small muted", text: t("moodmap.share.privacy") }),
      canvas,
      el("div", { class: "row" }, [share, download, cancel]),
    ]),
  ]);
  const close = () => {
    dialog.close();
    dialog.remove();
  };
  const fileName = `elix-${period}.png`;

  cancel.addEventListener("click", close);
  dialog.addEventListener("close", () => dialog.remove());

  download.addEventListener("click", async () => {
    const blob = await toBlob(canvas);
    const url = URL.createObjectURL(blob);
    const link = el("a", { href: url, download: fileName });
    document.body.append(link);
    link.click();
    link.remove();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  });

  const canShare = Boolean(navigator.canShare);
  share.hidden = !canShare;
  share.addEventListener("click", async () => {
    const blob = await toBlob(canvas);
    const file = new File([blob], fileName, { type: "image/png" });
    if (!navigator.canShare({ files: [file] })) {
      toast(t("moodmap.share.noShare"), "info");
      return;
    }
    try {
      await navigator.share({ files: [file], title: t("moodmap.share.cardTitle") });
    } catch {
      /* closed without sharing */
    }
  });

  document.body.append(dialog);
  dialog.showModal();
}
