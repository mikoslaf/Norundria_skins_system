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

let pressed = 0; // kiedy wciśnięto przycisk myszy; 0: nikt go nie trzyma
globalThis.addEventListener?.("pointerdown", () => { pressed = Date.now(); }, true);
for (const end of ["pointerup", "pointercancel"]) {
  globalThis.addEventListener?.(end, () => setTimeout(() => { pressed = 0; }), true); // „click” przychodzi tuż po nim
}

/**
 * Czeka, aż skończy się trwające kliknięcie (najwyżej sekundę). Potrzebne, gdy strona zaraz przerysuje się sama, np. po
 * autozapisie albo powrocie do karty: przycisk podmieniony między wciśnięciem a puszczeniem myszy zgubiłby kliknięcie.
 */
export async function afterClick() {
  while (Date.now() - pressed < 1000) await new Promise((resolve) => setTimeout(resolve, 20));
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

/**
 * Numery stron do pokazania: pierwsza, ostatnia i dwie z każdej strony bieżącej; null to przerwa („…”).
 * Przerwa zawsze zastępuje co najmniej dwie strony, bo „…” w miejscu jednej liczby nic nie oszczędza.
 */
export function pageNumbers(current, total) {
  const wanted = new Set([1, total]);
  for (let page = current - 2; page <= current + 2; page++) if (page >= 1 && page <= total) wanted.add(page);
  const result = [];
  for (const page of [...wanted].sort((a, b) => a - b)) {
    const last = result.at(-1);
    if (last !== undefined && page - last === 2) result.push(last + 1);
    else if (last !== undefined && page - last > 2) result.push(null);
    result.push(page);
  }
  return result;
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

/** Liczba z polską odmianą: plural(1, "kolor", "kolory", "kolorów") → „1 kolor”, 3 → „3 kolory”, 12 → „12 kolorów”. */
export function plural(count, one, few, many) {
  const units = count % 10;
  const tens = count % 100;
  const word = count === 1 ? one : units >= 2 && units <= 4 && (tens < 12 || tens > 14) ? few : many;
  return `${count.toLocaleString("pl-PL")} ${word}`;
}
