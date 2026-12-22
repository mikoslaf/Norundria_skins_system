// Siatka wszystkich skinów z wyszukiwarką, osobami, folderami i modelami (gracz albo mob), a nad nią
// niedokończone szkice z edytora. Wybraną osobę widać w adresie (#/?osoba=nick), więc da się do niej podać link.
import { get } from "./api.js";
import { listDrafts, removeDraft } from "./drafts.js";
import { loadMobModels } from "./mob-models.js";
import { copyAndTell, formatDate, h, personLink, sizeLabel, toast } from "./ui.js";

const filters = { search: "", folder: "", person: "", kind: "", sort: "newest", hidden: false };
const PLAYER = "player";
let mobIndex = null; // modele mobów (nazwy); bez nich moby pokazują się pod identyfikatorem z CustomNPC

/** Rodzaj skina do filtra „Model”: gracz, model moba albo sam identyfikator modelu spoza programu. */
const kindOf = (skin) => (!skin.entity ? PLAYER : mobIndex?.modelFor(skin.entity)?.id || skin.entity);
const kindLabel = (kind) => (kind === PLAYER ? "gracze" : mobIndex?.models.find((model) => model.id === kind)?.name || kind);
const mobName = (skin) => (skin.entity ? mobIndex?.entityName(skin.entity) || skin.entity : "");

const personKey = (name) => name.toLocaleLowerCase("pl");

/** Grupy osób [{key, label, count}] w kolejności alfabetycznej. Wielkość liter nie dzieli grupy,
 *  a etykieta ma najczęstszą pisownię. */
function personGroups(skins) {
  const groups = new Map();
  for (const skin of skins) {
    if (!skin.group) continue; // metadane jeszcze się nie wczytały
    const key = personKey(skin.group);
    const entry = groups.get(key) || { key, count: 0, spellings: new Map() };
    entry.count++;
    entry.spellings.set(skin.group, (entry.spellings.get(skin.group) || 0) + 1);
    groups.set(key, entry);
  }
  return [...groups.values()]
    .map(({ key, count, spellings }) => ({ key, count, label: [...spellings].sort((a, b) => b[1] - a[1])[0][0] }))
    .sort((a, b) => a.label.localeCompare(b.label, "pl"));
}

function chip(label, count, active, onclick) {
  return h("button", { type: "button", class: active ? "active" : "", onclick },
    label, count === null ? "" : h("span", { class: "count" }, String(count)));
}

async function copySkin(skin, button) {
  try {
    const link = skin.link || (await get(`/api/skins/${skin.id}/link`)).link;
    await copyAndTell(link, button);
  } catch (error) {
    toast(error.message, true);
  }
}

function card(skin, showPerson) {
  const mob = mobName(skin);
  return h("article", { class: skin.hidden ? "card hidden-skin" : "card" },
    h("a", { class: "thumb", href: `#/skin/${skin.id}`, title: "Pokaż w 3D" },
      // Miniatura moba to gładki rysunek 3D; model spoza programu ma za miniaturę samą teksturę (w pikselach).
      h("img", { src: `/api/skins/${skin.id}/thumb.png`, alt: skin.name, loading: "lazy",
        class: mobIndex?.modelFor(skin.entity) ? "mob" : null })),
    h("div", { class: "info" },
      h("strong", { title: skin.name }, skin.name),
      h("span", { class: "muted" }, `${skin.folder || "—"} · ${sizeLabel(skin.width, skin.height)}`),
      mob ? h("span", { class: "badge", title: `Skin moba. Model w CustomNPC: ${skin.entity}`
        + (skin.guessed ? " (rozpoznany przez program)" : "") }, mob) : "",
      skin.group ? h("button", {
        type: "button", class: "person", title: `Pokaż tylko skiny: ${skin.group}`,
        onclick: () => showPerson(personKey(skin.group)),
      }, skin.group) : ""),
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
  const people = h("div", { class: "chips" });
  const chips = h("div", { class: "chips" });
  const kinds = h("div", { class: "chips" });
  const count = h("span", { class: "muted" });

  const asked = new URLSearchParams(location.hash.split("?")[1] || "").get("osoba");
  if (asked !== null) filters.person = personKey(asked);

  function showPerson(key) {
    filters.person = key;
    render();
    window.scrollTo({ top: 0 });
  }

  function render() {
    const needle = filters.search.trim().toLowerCase();
    const groups = personGroups(skins);
    const chosen = groups.find((group) => group.key === filters.person);
    if (!chosen) filters.person = "";
    const address = chosen ? personLink(chosen.label) : "#/";
    // Bez przeładowania strony. Spóźniona galeria (już zamknięta) nie zmienia adresu nowego widoku.
    if (root.isConnected && location.hash !== address) history.replaceState(null, "", address);
    people.replaceChildren(h("span", { class: "chips-label muted" }, "Osoba"),
      chip("wszyscy", skins.length, !chosen, () => showPerson("")),
      ...groups.map((group) => chip(group.label, group.count, group === chosen, () => showPerson(group.key))));

    const folders = [...new Set(skins.map((skin) => skin.folder).filter(Boolean))].sort();
    if (!folders.includes(filters.folder)) filters.folder = "";
    chips.replaceChildren(h("span", { class: "chips-label muted" }, "Folder"), ...["", ...folders].map((folder) =>
      chip(folder || "wszystkie", null, filters.folder === folder, () => { filters.folder = folder; render(); })));

    // Modele pokazujemy dopiero, gdy w galerii jest choć jeden skin moba.
    const counts = new Map();
    for (const skin of skins) counts.set(kindOf(skin), (counts.get(kindOf(skin)) || 0) + 1);
    if (!counts.has(filters.kind)) filters.kind = "";
    const found = [...counts.keys()].filter((kind) => kind !== PLAYER)
      .sort((a, b) => kindLabel(a).localeCompare(kindLabel(b), "pl"));
    kinds.hidden = !found.length;
    kinds.replaceChildren(h("span", { class: "chips-label muted" }, "Model"),
      chip("wszystkie", null, !filters.kind, () => { filters.kind = ""; render(); }),
      ...[PLAYER, ...found].filter((kind) => counts.has(kind)).map((kind) =>
        chip(kindLabel(kind), counts.get(kind), filters.kind === kind, () => { filters.kind = kind; render(); })));

    const visible = skins
      .filter((skin) => !chosen || personKey(skin.group) === chosen.key)
      .filter((skin) => !filters.folder || skin.folder === filters.folder)
      .filter((skin) => !filters.kind || kindOf(skin) === filters.kind)
      .filter((skin) => !needle || `${skin.name} ${skin.folder} ${skin.group} ${mobName(skin)}`.toLowerCase().includes(needle));
    if (filters.sort === "name") visible.sort((a, b) => a.name.localeCompare(b.name, "pl"));

    count.textContent = `${visible.length} z ${skins.length}`;
    grid.replaceChildren(...visible.map((skin) => card(skin, showPerson)));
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

  mobIndex ??= await loadMobModels().catch(() => null);
  await Promise.all([load(), draftsPanel(drafts)]);
  root.replaceChildren(
    drafts,
    h("div", { class: "toolbar" }, search, sort, h("label", {}, hidden, " Pokaż ukryte"), h("span", { class: "spacer" }), count),
    people, chips, kinds, grid);

  const onKey = (event) => {
    if (event.key === "/" && !/^(INPUT|TEXTAREA|SELECT)$/.test(document.activeElement.tagName)) {
      event.preventDefault();
      search.focus();
    }
  };
  document.addEventListener("keydown", onKey);
  return () => document.removeEventListener("keydown", onKey);
}
