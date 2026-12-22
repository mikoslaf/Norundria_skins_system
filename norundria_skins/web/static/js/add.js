// Dodawanie skina z linku albo pliku, z podglądem 3D przed wysłaniem.
import { get, postForm, postJson, sendWithConfirm } from "./api.js";
import { loadMobModels } from "./mob-models.js";
import { copyAndTell, h, sizeLabel, webUrl } from "./ui.js";
import { viewerPanel } from "./viewer.js";

const nameFromFile = (fileName) => fileName.replace(/\.[^.]+$/, "");
const MOB = "mob:"; // wartość listy „Model” dla moba: mob:minecraft:pig

export async function addView(root, pending, status) {
  const [{ folders, default: defaultFolder }, mobs] = await Promise.all([get("/api/folders"),
    loadMobModels().catch(() => null)]);
  const viewer = viewerPanel();
  let selected = null; // { url } albo { file }
  let previewed = null; // { data, model, entity } z serwera: obrazek i to, co program w nim rozpoznał

  const info = h("p", { class: "muted" }, "Wklej link albo wybierz plik, żeby zobaczyć podgląd.");
  const result = h("div");
  const urlInput = h("input", { type: "url", placeholder: "https://…/skin.png" });
  const fileInput = h("input", { type: "file", accept: "image/png,image/webp,image/jpeg,image/gif,image/bmp" });
  const nameInput = h("input", { maxLength: 60, placeholder: "np. Kowal Józek" });
  const folderInput = h("input", { value: defaultFolder, list: "folder-list" });
  const detected = h("p", { class: "muted", hidden: true });
  const modelSelect = h("select", { onchange: () => showPreview() },
    h("option", { value: "" }, "Wykryj automatycznie"),
    h("optgroup", { label: "Gracz" }, h("option", { value: "classic" }, "Klasyczny (Steve)"),
      h("option", { value: "slim" }, "Smukły (Alex)")),
    mobs && h("optgroup", { label: "Mob (model w CustomNPC)" }, mobs.entities().map(({ entity, name }) =>
      h("option", { value: MOB + entity, title: entity }, name))));
  const sendButton = h("button", { type: "submit", class: "primary", disabled: true }, "Wyślij");

  const fail = (error) => result.replaceChildren(h("p", { class: "error" }, error.message));

  /** Podgląd z modelem z listy, a przy „Wykryj automatycznie” z tym, który rozpoznał program. */
  function showPreview() {
    if (!previewed) return;
    const choice = modelSelect.value;
    const entity = choice.startsWith(MOB) ? choice.slice(MOB.length) : choice ? "" : previewed.entity;
    viewer.load(previewed.data, choice && !choice.startsWith(MOB) ? choice : previewed.model, entity);
    detected.hidden = Boolean(choice);
    detected.textContent = previewed.entity
      ? `Program rozpoznał skin moba: ${mobs?.entityName(previewed.entity) || previewed.entity}. Jeśli to pomyłka, wybierz model z listy.`
      : "Program rozpoznał skin gracza.";
  }

  function ready(source, preview, description) {
    selected = source;
    previewed = preview;
    info.textContent = description;
    sendButton.disabled = !status.can_write;
    showPreview();
  }

  async function previewUrl() {
    const url = urlInput.value.trim();
    if (!webUrl(url)) return;
    result.replaceChildren();
    info.textContent = "Pobieram…";
    sendButton.disabled = true;
    try {
      const data = await postJson("/api/preview", { url });
      const fromPage = data.image_url ? " · obrazek znaleziony na stronie" : "";
      ready({ url }, data, `${sizeLabel(data.width, data.height)} · format źródła: ${data.format.toUpperCase()}${fromPage}`);
    } catch (error) {
      info.textContent = "";
      fail(error);
    }
  }

  async function previewFile(file) {
    if (!file) return;
    result.replaceChildren();
    info.textContent = "Wczytuję…";
    sendButton.disabled = true;
    try {
      const form = new FormData();
      form.append("file", file);
      const data = await postForm("/api/preview/file", form); // program sprawdza, czy to skin gracza, czy moba
      urlInput.value = "";
      if (!nameInput.value) nameInput.value = nameFromFile(file.name);
      ready({ file }, data, `${file.name} · ${sizeLabel(data.width, data.height)}`);
    } catch (error) {
      info.textContent = "";
      fail(error);
    }
  }

  async function send(event) {
    event.preventDefault();
    if (!selected) return;
    sendButton.disabled = true;
    result.replaceChildren(h("p", { class: "muted" }, "Wysyłam…"));
    const choice = modelSelect.value;
    // Bez entity (undefined znika z JSON-a i formularza) program sam rozpozna model; „player” to skin gracza.
    const common = { name: nameInput.value.trim(), folder: folderInput.value.trim(),
      model: choice.startsWith(MOB) ? "" : choice,
      entity: choice.startsWith(MOB) ? choice.slice(MOB.length) : choice ? "player" : undefined };
    try {
      const sent = await sendWithConfirm((allowUnusual) => {
        if (selected.url) return postJson("/api/import/url", { ...common, url: selected.url, allow_unusual: allowUnusual });
        const form = new FormData();
        form.append("file", selected.file);
        Object.entries(common).forEach(([key, value]) => value && form.append(key, value));
        form.append("allow_unusual", allowUnusual);
        return postForm("/api/import/file", form);
      });
      result.replaceChildren(h("div", { class: "panel result" },
        h("strong", {}, sent.duplicate ? `Ten skin już jest w repo („${sent.name}”, folder ${sent.folder}).` : `Gotowe w ${String(sent.seconds).replace(".", ",")} s.`),
        sent.warnings.map((warning) => h("p", { class: "muted" }, warning)),
        h("div", { class: "row" },
          h("input", { readOnly: true, value: sent.link, onfocus: (focus) => focus.target.select() }),
          h("button", { type: "button", onclick: (event) => copyAndTell(sent.link, event.currentTarget) }, "Kopiuj link")),
        h("p", {}, h("a", { href: `#/skin/${sent.id}` }, "Zobacz ten skin"))));
      await copyAndTell(sent.link);
    } catch (error) {
      fail(error);
    } finally {
      sendButton.disabled = !status.can_write;
    }
  }

  urlInput.addEventListener("change", previewUrl);
  fileInput.addEventListener("change", () => previewFile(fileInput.files[0]));

  root.replaceChildren(
    h("h1", {}, "Dodaj skin"),
    status.can_write ? "" : h("p", { class: "error" }, "Teraz nie można dodawać skinów (powód na górze strony). Podgląd działa."),
    h("div", { class: "columns" },
      h("div", { class: "panel" }, viewer.element, info),
      h("form", { onsubmit: send },
        h("label", { class: "field" }, h("span", {}, "Link do obrazka"),
          h("div", { class: "row" }, urlInput, h("button", { type: "button", onclick: previewUrl }, "Podgląd"))),
        h("div", { class: "drop" }, h("p", {}, "…albo przeciągnij tu plik PNG, albo wybierz go z dysku:"), fileInput),
        h("label", { class: "field" }, h("span", {}, "Nazwa"), nameInput),
        h("label", { class: "field" }, h("span", {}, "Folder"), folderInput),
        h("datalist", { id: "folder-list" }, folders.map((folder) => h("option", { value: folder }))),
        h("label", { class: "field" }, h("span", {}, "Model"), modelSelect),
        detected,
        sendButton,
        result)));

  if (pending?.url) { urlInput.value = pending.url; previewUrl(); }
  if (pending?.file) previewFile(pending.file);
  return () => viewer.dispose();
}
