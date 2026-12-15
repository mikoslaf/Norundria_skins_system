// Siatka wszystkich skinów z wyszukiwarką i folderami, a nad nią niedokończone szkice z edytora.
import { get } from "./api.js";
import { listDrafts, removeDraft } from "./drafts.js";
import { copyAndTell, formatDate, h, sizeLabel, toast } from "./ui.js";

const filters = { search: "", folder: "", sort: "newest", hidden: false };

async function copySkin(skin, button) {
  try {
    const link = skin.link || (await get(`/api/skins/${skin.id}/link`)).link;
    await copyAndTell(link, button);
  } catch (error) {
    toast(error.message, true);
  }
}

function card(skin) {
  return h("article", { class: skin.hidden ? "card hidden-skin" : "card" },
    h("a", { class: "thumb", href: `#/skin/${skin.id}`, title: "Pokaż w 3D" },
      h("img", { src: `/api/skins/${skin.id}/thumb.png`, alt: skin.name, loading: "lazy" })),
    h("div", { class: "info" },
      h("strong", { title: skin.name }, skin.name),
      h("span", { class: "muted" }, `${skin.folder || "—"} · ${sizeLabel(skin.width, skin.height)}`)),
    h("button", { type: "button", onclick: (event) => copySkin(skin, event.currentTarget) }, "Kopiuj link"));
}

/** Szkice, które przetrwały zamknięcie edytora (np. po awarii), z przyciskiem powrotu do pracy. */
async function draftsPanel(box) {
  const drafts = await listDrafts();
  const discard = async (draft) => {
    if (!window.confirm(`Porzucić szkic „${draft.name || "bez nazwy"}”? Tych zmian nie da się odzyskać.`)) return;
    await removeDraft(draft.id);
    await draftsPanel(box);
  };
  box.replaceChildren(drafts.length ? h("div", { class: "panel drafts" },
    h("strong", {}, "Niedokończone szkice z edytora"),
    h("ul", {}, drafts.map((draft) => h("li", {},
      h("span", {}, draft.name || "bez nazwy"),
      h("span", { class: "muted" }, `${sizeLabel(draft.width, draft.height)} · ${formatDate(draft.at)}`),
      h("a", { class: "button", href: `#/edit/${draft.id}` }, "Dokończ"),
      h("button", { type: "button", onclick: () => discard(draft) }, "Porzuć"))))) : "");
}

export async function galleryView(root) {
  root.replaceChildren(h("p", { class: "muted" }, "Ładuję skiny…"));
  let skins = [];

  const drafts = h("div");
  const grid = h("div", { class: "grid" });
  const chips = h("div", { class: "chips" });
  const count = h("span", { class: "muted" });

  function render() {
    const needle = filters.search.trim().toLowerCase();
    const folders = [...new Set(skins.map((skin) => skin.folder).filter(Boolean))].sort();
    if (!folders.includes(filters.folder)) filters.folder = "";
    chips.replaceChildren(...["", ...folders].map((folder) =>
      h("button", {
        type: "button",
        class: filters.folder === folder ? "active" : "",
        onclick: () => { filters.folder = folder; render(); },
      }, folder || "wszystkie")));

    const visible = skins
      .filter((skin) => !filters.folder || skin.folder === filters.folder)
      .filter((skin) => !needle || `${skin.name} ${skin.folder}`.toLowerCase().includes(needle));
    if (filters.sort === "name") visible.sort((a, b) => a.name.localeCompare(b.name, "pl"));

    count.textContent = `${visible.length} z ${skins.length}`;
    grid.replaceChildren(...visible.map(card));
    if (!visible.length) {
      grid.replaceChildren(h("p", { class: "muted" },
        skins.length ? "Nic nie pasuje do wyszukiwania." : "Nie ma jeszcze żadnych skinów. Kliknij „Dodaj skin” albo wklej link (Ctrl+V)."));
    }
  }

  async function load() {
    const data = await get(`/api/skins?hidden=${filters.hidden ? 1 : 0}`);
    skins = data.skins;
    if (data.warning) toast(data.warning, true);
    render();
  }

  const search = h("input", {
    type: "search", placeholder: "Szukaj po nazwie  ( / )", value: filters.search, id: "search",
    oninput: (event) => { filters.search = event.target.value; render(); },
  });
  const sort = h("select", { onchange: (event) => { filters.sort = event.target.value; load(); } },
    h("option", { value: "newest" }, "Najnowsze"), h("option", { value: "name" }, "Nazwa A–Z"));
  sort.value = filters.sort;
  const hidden = h("input", {
    type: "checkbox", checked: filters.hidden,
    onchange: (event) => { filters.hidden = event.target.checked; load(); },
  });

  await Promise.all([load(), draftsPanel(drafts)]);
  root.replaceChildren(
    drafts,
    h("div", { class: "toolbar" }, search, sort, h("label", {}, hidden, " Pokaż ukryte"), h("span", { class: "spacer" }), count),
    chips, grid);

  const onKey = (event) => {
    if (event.key === "/" && !/^(INPUT|TEXTAREA|SELECT)$/.test(document.activeElement.tagName)) {
      event.preventDefault();
      search.focus();
    }
  };
  document.addEventListener("keydown", onKey);
  return () => document.removeEventListener("keydown", onKey);
}
