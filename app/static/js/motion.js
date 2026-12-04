// Small motion helpers for numbers: a value counts up to itself when it first shows.
// With reduced motion the final value is simply there.

const still = () => window.matchMedia("(prefers-reduced-motion: reduce)").matches;

// "2,7 от 5" or "42 дни": the first number in the text counts up from 0, the rest stays
export function countUp(node, duration = 300) {
  const text = node.textContent;
  const match = text.match(/\d+(?:[.,]\d+)?/);
  if (!match || still()) return;
  const raw = match[0];
  const separator = raw.includes(",") ? "," : ".";
  const decimals = raw.includes(separator) ? raw.split(separator)[1].length : 0;
  const target = Number(raw.replace(",", "."));
  const start = performance.now();
  const frame = (now) => {
    const p = Math.min(1, (now - start) / duration);
    const eased = 1 - (1 - p) ** 3; // ease-out
    const value = (target * eased).toFixed(decimals).replace(".", separator);
    node.textContent = text.replace(raw, value);
    if (p < 1) requestAnimationFrame(frame);
  };
  node.textContent = text.replace(raw, (0).toFixed(decimals).replace(".", separator));
  requestAnimationFrame(frame);
}
