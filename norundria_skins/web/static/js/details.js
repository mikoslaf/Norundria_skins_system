// Szczegóły jednego skina z podglądem 3D.
import { get, postJson } from "./api.js";
import { listDrafts } from "./drafts.js";
import { MODEL_NAMES, copyAndTell, formatDate, h, personLink, sizeLabel, toast, webUrl } from "./ui.js";
import { viewerPanel } from "./viewer.js";

const SOURCES = {
  url: "z linku", file: "z pliku", clipboard: "ze schowka", editor: "z edytora",
  migration: "migracja klonów NPC", world: "migracja NPC ze świata",
};

export async function detailsView(root, skinId, status) {
  root.replaceChildren(h("p", { class: "muted" }, "Ładuję…"));
  const [skin, drafts] = await Promise.all([get(`/api/skins/${skinId}`), listDrafts()]);
  const drafted = drafts.some((draft) => draft.id === skinId);
  const viewer = viewerPanel();
  const source = skin.source || {};

  const permanent = async (event) => {
    const button = event.currentTarget;
    try {
      await copyAndTell((await get(`/api/skins/${skin.id}/link?style=commit`)).link, button);
    } catch (error) {
      toast(error.message, true);
    }
  };

  const hide = async () => {
    if (!window.confirm(`Ukryć „${skin.name}” w galerii? Plik i link zostaną. Cofnąć ukrycie może tylko administrator.`)) return;
    try {
      await postJson(`/api/skins/${skin.id}/hide`);
      toast("Skin ukryty w galerii");
      location.hash = "#/";
    } catch (error) {
      toast(error.message, true);
    }
  };

  const rows = [
    ["Folder", skin.folder || "—"],
    ["Wymiary", sizeLabel(skin.width, skin.height)],
    ["Model", MODEL_NAMES[skin.model] || skin.model],
    ["Dodano", formatDate(skin.created_at) || "—"],
    ["Dodane przez", skin.group
      ? h("a", { href: personLink(skin.group), title: "Pokaż w galerii wszystkie skiny z tej grupy" }, skin.group)
      : "—"],
    ["Źródło", webUrl(source.url)
      ? h("a", { href: source.url, target: "_blank", rel: "noopener noreferrer" }, source.url)
      : SOURCES[source.type] || "—"],
    source.parent && ["Sklonowany z", h("a", { href: `#/skin/${source.parent}` }, source.parent)],
  ].filter(Boolean);

  root.replaceChildren(
    h("h1", {}, skin.name),
    h("div", { class: "columns" },
      h("div", { class: "panel" }, viewer.element),
      h("div", {},
        h("div", { class: "row" }, h("input", { readOnly: true, value: skin.link, onfocus: (event) => event.target.select() })),
        h("div", { class: "actions" },
          h("button", { type: "button", class: "primary", onclick: (event) => copyAndTell(skin.link, event.currentTarget) }, "Kopiuj link"),
          // Domyślny link (LINK_STYLE=commit) już jest stały; drugi przycisk tylko przy krótkich linkach z main.
          status.link_style === "raw"
            && h("button", { type: "button", onclick: permanent, title: "Działa nawet, gdyby ktoś usunął plik" }, "Kopiuj link stały"),
          h("a", { class: "button", href: `/api/skins/${skin.id}/texture.png`, download: `${skin.name}.png` }, "Pobierz PNG"),
          h("a", { class: "button", href: `#/edit/${skin.id}`, title: drafted ? "Masz niezapisane zmiany tego skina" : null },
            drafted ? "Dokończ szkic" : "Klonuj i edytuj"),
          h("a", { class: "button", href: skin.page, target: "_blank", rel: "noopener noreferrer" }, "Otwórz na GitHubie"),
          !skin.hidden && status.can_write && h("button", { type: "button", onclick: hide }, "Ukryj w galerii")),
        skin.hidden && h("p", { class: "muted" }, "Ten skin jest ukryty w galerii. Jego link nadal działa."),
        h("dl", {}, rows.map(([label, value]) => [h("dt", {}, label), h("dd", {}, value)])))));

  viewer.load(`/api/skins/${skin.id}/texture.png`, skin.model);
  return () => viewer.dispose();
}
