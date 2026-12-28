// Nawigacja, komunikaty o stanie oraz wklejanie i przeciąganie w dowolnym miejscu.
// Bez klucza dostępu albo nicku zamiast galerii jest ekran powitalny (setup.js).
// Przycisk „Zamknij program” w prawym górnym rogu kończy cały program działający w tle.
import { LOCKED_EVENT, get, postJson } from "./api.js";
import { addView } from "./add.js";
import { armourView } from "./armour.js";
import { detailsView } from "./details.js";
import { editorView } from "./editor.js";
import { galleryView } from "./gallery.js";
import { guideView } from "./guide.js";
import { reportView } from "./session-report.js";
import { sessionsView } from "./sessions.js";
import { setupView } from "./setup.js";
import { toolsView } from "./tools.js";
import { h, webUrl } from "./ui.js";
import { writingView } from "./writing.js";

const view = document.getElementById("view");
const nav = document.querySelector(".top nav");
let status = { can_write: false, problems: [], locked: "" };
let pending = null; // link albo plik czekający na ekran „Dodaj”
let cleanup = null;
let renders = 0;
let started = false; // pierwszy widok już jest
let checked = 0; // kiedy ostatnio pytaliśmy serwer o stan
let checking = null; // trwające pytanie o stan: kolejne prośby czekają na nie zamiast pytać drugi raz
let rerenderWanted = false;
let closed = false; // program zamknięty przyciskiem: strona już tylko o tym mówi

const quitButton = h("button", {
  type: "button", class: "quit", hidden: true, onclick: askQuit,
  title: "Zamyka cały program działający w tle: galerię, ikonkę przy zegarze i skrót klawiszowy",
}, "Zamknij program");
document.querySelector(".top").append(quitButton);

const routes = [
  [/^#\/skin\/([0-9a-f]{12})$/, "gallery", (root, id) => detailsView(root, id, status)],
  [/^#\/edit\/([0-9a-f]{12})$/, "gallery", (root, id) => editorView(root, id, status)],
  [/^#\/add$/, "add", (root) => { const taken = pending; pending = null; return addView(root, taken, status); }],
  [/^#\/tools$/, "tools", (root) => toolsView(root, status, refreshStatus)],
  [/^#\/sessions$/, "sessions", (root) => sessionsView(root)],
  [/^#\/sessions\/(\d{8}-\d{6})$/, "sessions", (root, id) => reportView(root, id)],
  [/^#\/write$/, "write", (root) => writingView(root)],
  [/^#\/armour$/, "armour", (root) => armourView(root)],
  [/^#\/help(?:\/([a-z0-9-]+))?$/, "help", (root, topic) => guideView(root, topic, status)],
  [/^/, "gallery", (root) => galleryView(root)],
];
const setupRoute = [/^/, "", (root) => setupView(root, status, refreshStatus)];

export async function render() {
  if (closed) return;
  const current = ++renders;
  started = true;
  cleanup?.();
  cleanup = null;
  nav.style.visibility = status.locked ? "hidden" : ""; // bez menu, ale nagłówek tej samej wysokości
  const [pattern, section, open] = status.locked ? setupRoute : routes.find(([candidate]) => candidate.test(location.hash));
  document.querySelectorAll("[data-nav]").forEach((link) => link.classList.toggle("active", link.dataset.nav === section));
  const root = h("div"); // spóźniony widok pisze do odłączonego elementu i nie psuje nowego
  view.replaceChildren(root);
  try {
    const done = await open(root, ...(location.hash.match(pattern) || []).slice(1));
    if (current === renders) cleanup = done || null;
    else done?.();
  } catch (error) {
    root.replaceChildren(h("p", { class: "error" }, error.message));
  }
}

/**
 * Pyta serwer o stan i odświeża komunikaty. Gdy program się zablokował albo odblokował (klucz wpisany albo
 * usunięty, także w konsoli), od razu zmienia widok; rerender: true przerysowuje widok zawsze.
 */
export function refreshStatus({ rerender = false } = {}) {
  rerenderWanted ||= rerender;
  checking ??= loadStatus().then((changed) => {
    checking = null;
    const again = rerenderWanted;
    rerenderWanted = false;
    return started && (changed || again) ? render() : undefined;
  });
  return checking;
}

async function loadStatus() {
  if (closed) return false;
  checked = Date.now();
  const before = status.locked || "";
  try {
    status = await get("/api/status");
  } catch (error) {
    status = { can_write: false, problems: [error.message], locked: before };
  }
  quitButton.hidden = !status.can_quit;
  document.querySelector('[data-nav="sessions"]').hidden = !status.sessions; // na razie tylko u właściciela
  showAlerts();
  return (status.locked || "") !== before;
}

/** Okienko z potwierdzeniem. Program odmówi w trakcie migracji, naprawy klonów albo aktualizacji. */
function askQuit() {
  const problem = h("p", { class: "error", hidden: true });
  const confirmButton = h("button", { type: "button", class: "danger", onclick: confirmQuit }, "Zamknij program");
  const dialog = h("dialog", { class: "panel quit-dialog", "aria-label": "Zamknięcie programu" },
    h("h2", {}, "Zamknąć program?"),
    h("p", {}, "Galeria, ikonka przy zegarze i skrót klawiszowy przestaną działać. Twoja praca jest zapisana, "
      + "także szkic z edytora. Program uruchomisz znów skrótem „Norundria Skins” na pulpicie."),
    problem,
    h("div", { class: "actions" }, confirmButton,
      h("button", { type: "button", onclick: () => dialog.close() }, "Anuluj")));
  dialog.addEventListener("close", () => dialog.remove());
  document.body.append(dialog);
  dialog.showModal();

  async function confirmQuit() {
    confirmButton.disabled = true;
    try {
      await postJson("/api/quit");
    } catch (error) {
      problem.textContent = error.message;
      problem.hidden = false;
      confirmButton.disabled = false;
      return;
    }
    dialog.close();
    showClosed();
  }
}

function showClosed() {
  closed = true;
  cleanup?.(); // np. edytor zapisuje ostatnie zmiany szkicu, zanim program zniknie
  cleanup = null;
  nav.style.visibility = "hidden";
  quitButton.hidden = true;
  document.getElementById("alerts").replaceChildren();
  view.replaceChildren(h("div", { class: "panel closed" },
    h("h1", {}, "Program zamknięty"),
    h("p", {}, "Galeria, ikonka przy zegarze i skrót klawiszowy już nie działają. Możesz zamknąć tę kartę."),
    h("p", { class: "muted" }, "Żeby znów korzystać z programu, kliknij skrót „Norundria Skins” na pulpicie.")));
}

function showAlerts() {
  document.getElementById("alerts").replaceChildren(
    ...status.problems.map((problem) => h("div", { class: "alert" }, problem)),
    ...(status.update ? [h("div", { class: "alert info" },
      h("span", {}, `Jest nowa wersja programu: ${status.update.version}.`),
      status.locked
        ? h("a", { class: "button", href: status.update.url, target: "_blank", rel: "noopener noreferrer" }, "Pobierz")
        : h("a", { class: "button", href: "#/tools", onclick: showUpdate }, "Zaktualizuj"))] : []),
    ...(status.damaged ? [h("div", { class: "alert danger" },
      h("span", {}, `Z repozytorium zniknęły lub zmieniły się skiny (${status.damaged}).`),
      h("a", { class: "button", href: "#/tools" }, "Zobacz w Narzędziach"))] : []));
}

/** Na stronie Narzędzi przycisk z paska tylko przewija do panelu aktualizacji. */
function showUpdate(event) {
  const panel = document.getElementById("aktualizacja");
  if (location.hash !== "#/tools" || !panel) return;
  event.preventDefault();
  panel.scrollIntoView({ behavior: "smooth", block: "start" });
}

function openAdd(value) {
  if (status.locked || closed) return; // ekran powitalny: wklejony link nie zabiera wpisanego klucza
  pending = value;
  if (location.hash === "#/add") render();
  else location.hash = "#/add";
}

document.addEventListener("paste", (event) => {
  if (/^(INPUT|TEXTAREA)$/.test(document.activeElement.tagName)) return;
  const file = event.clipboardData.files[0];
  const text = event.clipboardData.getData("text").trim();
  if (file) openAdd({ file });
  else if (webUrl(text)) openAdd({ url: text });
});

document.addEventListener("dragover", (event) => event.preventDefault());
document.addEventListener("drop", (event) => {
  event.preventDefault();
  const file = event.dataTransfer.files[0];
  const text = event.dataTransfer.getData("text").trim();
  if (file) openAdd({ file });
  else if (webUrl(text)) openAdd({ url: text });
});

window.addEventListener("hashchange", () => { if (!status.locked) render(); });
// Klucz albo nick mogły się zmienić w konsoli: po powrocie do strony stan się odświeża.
window.addEventListener("focus", () => { if (Date.now() - checked > 5000) refreshStatus(); });
// Serwer odmówił, bo klucz przestał działać albo zniknął: ekran powitalny zamiast błędów.
window.addEventListener(LOCKED_EVENT, () => refreshStatus());
refreshStatus().then(render);
