// Nawigacja, komunikaty o stanie oraz wklejanie i przeciąganie w dowolnym miejscu.
import { get } from "./api.js";
import { addView } from "./add.js";
import { detailsView } from "./details.js";
import { editorView } from "./editor.js";
import { galleryView } from "./gallery.js";
import { toolsView } from "./tools.js";
import { h, webUrl } from "./ui.js";

const view = document.getElementById("view");
let status = { can_write: false, problems: [] };
let pending = null; // link albo plik czekający na ekran „Dodaj”
let cleanup = null;
let renders = 0;
let checked = 0; // kiedy ostatnio pytaliśmy serwer o stan

const routes = [
  [/^#\/skin\/([0-9a-f]{12})$/, "gallery", (root, id) => detailsView(root, id, status)],
  [/^#\/edit\/([0-9a-f]{12})$/, "gallery", (root, id) => editorView(root, id, status)],
  [/^#\/add$/, "add", (root) => { const taken = pending; pending = null; return addView(root, taken, status); }],
  [/^#\/tools$/, "tools", (root) => toolsView(root, status, refreshStatus)],
  [/^/, "gallery", (root) => galleryView(root)],
];

export async function render() {
  const current = ++renders;
  cleanup?.();
  cleanup = null;
  const [pattern, section, open] = routes.find(([candidate]) => candidate.test(location.hash));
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

export async function refreshStatus() {
  checked = Date.now();
  try {
    status = await get("/api/status");
  } catch (error) {
    status = { can_write: false, problems: [error.message] };
  }
  document.getElementById("alerts").replaceChildren(
    ...status.problems.map((problem) => h("div", { class: "alert" }, problem)),
    ...(status.update ? [h("div", { class: "alert info" },
      h("span", {}, `Jest nowa wersja programu: ${status.update.version}.`),
      h("a", { class: "button", href: status.update.url, target: "_blank", rel: "noopener noreferrer" }, "Pobierz"))] : []),
    ...(status.damaged ? [h("div", { class: "alert danger" },
      h("span", {}, `Z repozytorium zniknęły lub zmieniły się skiny (${status.damaged}).`),
      h("a", { class: "button", href: "#/tools" }, "Zobacz w Narzędziach"))] : []));
}

function openAdd(value) {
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

window.addEventListener("hashchange", render);
// Klucz albo nick mogły dojść w czarnym oknie (:klucz, :nick): po powrocie do strony baner się odświeża.
window.addEventListener("focus", () => { if (Date.now() - checked > 5000) refreshStatus(); });
refreshStatus().then(render);
