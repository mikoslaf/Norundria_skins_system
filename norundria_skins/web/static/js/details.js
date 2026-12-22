// Szczegóły jednego skina z podglądem 3D.
import { get, postJson } from "./api.js";
import { listDrafts } from "./drafts.js";
import { loadMobModels } from "./mob-models.js";
import { MODEL_NAMES, copyAndTell, formatDate, h, personLink, sizeLabel, toast, webUrl } from "./ui.js";
import { viewerPanel } from "./viewer.js";

const SOURCES = {
  url: "z linku", file: "z pliku", clipboard: "ze schowka", editor: "z edytora",
  migration: "migracja klonów NPC", world: "migracja NPC ze świata",
};

export async function detailsView(root, skinId, status) {
  root.replaceChildren(h("p", { class: "muted" }, "Ładuję…"));
  const [skin, drafts, mobs] = await Promise.all([get(`/api/skins/${skinId}`), listDrafts(),
    loadMobModels().catch(() => null)]);
  const drafted = drafts.some((draft) => draft.id === skinId);
  const viewer = viewerPanel();
  const source = skin.source || {};
  const texture = `/api/skins/${skin.id}/texture.png`;

  // Podgląd na innym modelu, np. gdy program źle rozpoznał moba. Niczego nie zapisuje.
  const showAs = h("select", {
    onchange: () => {
      const [model, entity] = showAs.value ? showAs.value.split("|") : [skin.model, skin.entity];
      viewer.load(texture, model, entity);
    },
  }, h("option", { value: "" }, skin.guessed ? "tak, jak rozpoznał program" : "tak, jak zapisano"),
  h("option", { value: "classic|" }, "gracz (klasyczny)"), h("option", { value: "slim|" }, "gracz (smukły)"),
  mobs && h("optgroup", { label: "Moby" }, mobs.entities().map(({ entity, name }) =>
    h("option", { value: `unknown|${entity}` }, name))));
  const mobModel = skin.entity
    ? [h("span", {}, `mob: ${mobs?.entityName(skin.entity) || skin.entity}`),
      h("span", { class: "muted" }, " · w CustomNPC model ", h("code", {}, skin.entity),
        // Skin sprzed skinów mobów: model zgadł program po pikselach, w pliku go nie ma.
        skin.guessed ? " · rozpoznany przez program (sprawdź „Pokaż na modelu” pod podglądem)" : "")]
    : MODEL_NAMES[skin.model] || skin.model;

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
    ["Model", mobModel],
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
      h("div", { class: "panel" }, viewer.element,
        h("label", { class: "show-as muted" }, "Pokaż na modelu: ", showAs)),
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

  viewer.load(texture, skin.model, skin.entity);
  return () => viewer.dispose();
}
