// Drobne pomoce interfejsu. Dane ze skinów wstawiamy tylko jako tekst (nigdy innerHTML).
import { isStandard } from "./skin-layout.js";

export function h(tag, props = {}, ...children) {
  const node = document.createElement(tag);
  for (const [key, value] of Object.entries(props)) {
    if (value === null || value === undefined || value === false) continue;
    if (key.startsWith("on")) node.addEventListener(key.slice(2), value);
    else if (key === "class") node.className = value;
    else if (key !== "list" && key in node) node[key] = value;
    else node.setAttribute(key, value === true ? "" : value);
  }
  node.append(...children.flat(Infinity).filter((child) => child !== null && child !== undefined && child !== false));
  return node;
}

let toastTimer;
export function toast(message, isError = false, seconds = isError ? 6 : 2.5) {
  const box = document.getElementById("toast");
  box.textContent = message;
  box.className = isError ? "show error" : "show";
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => (box.className = ""), seconds * 1000);
}

export async function copyText(text) {
  try {
    await navigator.clipboard.writeText(text);
    return true;
  } catch {
    const area = h("textarea", { value: text });
    document.body.append(area);
    area.select();
    const copied = document.execCommand("copy");
    area.remove();
    return copied;
  }
}

/** Kopiuje link; kliknięty przycisk na chwilę pokazuje „Skopiowano ✓”. */
export async function copyAndTell(text, button) {
  if (!(await copyText(text))) return window.prompt("Skopiuj link (Ctrl+C):", text);
  toast("Link skopiowany do schowka");
  if (!button || button.dataset.label) return;
  button.dataset.label = button.textContent;
  button.textContent = "Skopiowano ✓";
  setTimeout(() => {
    button.textContent = button.dataset.label;
    delete button.dataset.label;
  }, 1500);
}

export const webUrl = (url) => (/^https?:\/\//i.test(url || "") ? url : null);

/** Adres galerii z wybraną osobą, np. „mikoslaf” albo „mikoslaf (ze świata)”. */
export const personLink = (group) => `#/?osoba=${encodeURIComponent(group)}`;

export function formatDate(iso) {
  const date = new Date(iso);
  return Number.isNaN(date.getTime()) ? "" : date.toLocaleString("pl-PL", { dateStyle: "medium", timeStyle: "short" });
}

export function sizeLabel(width, height) {
  return isStandard(width, height) && width > 64 ? `HD ${width}×${height}` : `${width}×${height}`;
}

export const MODEL_NAMES = { classic: "klasyczny", slim: "smukły", unknown: "nieznany" };
