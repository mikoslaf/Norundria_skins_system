// Dodawanie skina z linku albo pliku, z podglądem 3D przed wysłaniem.
import { get, postForm, postJson, sendWithConfirm } from "./api.js";
import { copyAndTell, h, sizeLabel, webUrl } from "./ui.js";
import { viewerPanel } from "./viewer.js";

const nameFromFile = (fileName) => fileName.replace(/\.[^.]+$/, "");

export async function addView(root, pending, status) {
  const { folders, default: defaultFolder } = await get("/api/folders");
  const viewer = viewerPanel();
  let selected = null; // { url } albo { file }

  const info = h("p", { class: "muted" }, "Wklej link albo wybierz plik, żeby zobaczyć podgląd.");
  const result = h("div");
  const urlInput = h("input", { type: "url", placeholder: "https://…/skin.png" });
  const fileInput = h("input", { type: "file", accept: "image/png,image/webp,image/jpeg,image/gif,image/bmp" });
  const nameInput = h("input", { maxLength: 60, placeholder: "np. Kowal Józek" });
  const folderInput = h("input", { value: defaultFolder, list: "folder-list" });
  const modelSelect = h("select", {},
    h("option", { value: "" }, "Wykryj automatycznie"), h("option", { value: "classic" }, "Klasyczny (Steve)"),
    h("option", { value: "slim" }, "Smukły (Alex)"));
  const sendButton = h("button", { type: "submit", class: "primary", disabled: true }, "Wyślij");

  const fail = (error) => result.replaceChildren(h("p", { class: "error" }, error.message));

  function ready(source, model, description) {
    selected = source;
    info.textContent = description;
    sendButton.disabled = !status.can_write;
    viewer.load(model.data, model.model);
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

  function previewFile(file) {
    if (!file) return;
    result.replaceChildren();
    const reader = new FileReader();
    reader.onload = () => {
      const image = new Image();
      image.onload = () => {
        urlInput.value = "";
        if (!nameInput.value) nameInput.value = nameFromFile(file.name);
        ready({ file }, { data: reader.result, model: "unknown" }, `${file.name} · ${sizeLabel(image.width, image.height)}`);
      };
      image.onerror = () => fail(new Error("To nie jest obrazek, który przeglądarka potrafi otworzyć."));
      image.src = reader.result;
    };
    reader.readAsDataURL(file);
  }

  async function send(event) {
    event.preventDefault();
    if (!selected) return;
    sendButton.disabled = true;
    result.replaceChildren(h("p", { class: "muted" }, "Wysyłam…"));
    const common = { name: nameInput.value.trim(), folder: folderInput.value.trim(), model: modelSelect.value };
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
    status.can_write ? "" : h("p", { class: "error" }, "Brak klucza: można tylko oglądać podgląd. Aby dodawać skiny, wpisz :klucz w czarnym oknie programu."),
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
        sendButton,
        result)));

  if (pending?.url) { urlInput.value = pending.url; previewUrl(); }
  if (pending?.file) previewFile(pending.file);
  return () => viewer.dispose();
}
