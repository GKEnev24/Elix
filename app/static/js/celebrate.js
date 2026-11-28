// A short burst of colour and a big message after a check-in: an instant reward for
// doing the small thing. With reduced motion only the message shows.

import { el } from "./dom.js";

const COLORS = ["#f6c445", "#7cc6a4", "#8e86f2", "#f2775c", "#6aa8e8", "#e58fb1"];

export function celebrate(message) {
  const still = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  const layer = el("div", { class: "celebrate", "aria-hidden": "true" });
  if (!still) {
    for (let i = 0; i < 28; i += 1) {
      const angle = (Math.PI * 2 * i) / 28;
      const distance = 90 + Math.random() * 110;
      const bit = el("span", { class: "celebrate-bit" });
      bit.style.setProperty("--x", `${Math.cos(angle) * distance}px`);
      bit.style.setProperty("--y", `${Math.sin(angle) * distance}px`);
      bit.style.setProperty("--c", COLORS[i % COLORS.length]);
      bit.style.setProperty("--r", `${Math.random() * 360}deg`);
      layer.append(bit);
    }
  }
  const pill = el("div", { class: "celebrate-pill", role: "status", text: message });
  document.body.append(layer, pill);
  setTimeout(() => {
    layer.remove();
    pill.remove();
  }, 2200);
}
