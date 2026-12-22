// Pole „Folder” przy dodawaniu skina (strona „Dodaj skin” i zapis z edytora): pod polem istniejące foldery
// do kliknięcia, zawężane tym, co wpisano, i uwaga, gdy wpisanego folderu jeszcze nie ma. Zwykła lista
// podpowiedzi przeglądarki (<datalist>) pokazuje tylko foldery pasujące do tekstu, który już stoi w polu,
// a tam od razu jest folder domyślny, więc innych nie było widać.
import { h } from "./ui.js";

/** Folder tak, jak zapisze go program (naming.normalize_folder): małe litery, „/” zamiast „\”, bez „skins/”. */
export function cleanFolder(text) {
  const parts = text.trim().replaceAll("\\", "/").replace(/^\/+|\/+$/g, "").toLowerCase().split("/");
  if (parts.length > 1 && parts[0] === "skins") parts.shift();
  return parts.join("/");
}

/** Foldery do podpowiedzi: wszystkie, gdy pole jest puste albo ma już istniejący folder, inaczej pasujące. */
export function suggestedFolders(folders, text) {
  const typed = cleanFolder(text);
  if (!typed || folders.includes(typed)) return folders;
  return folders.filter((folder) => folder.includes(typed));
}

/** { element, input, remember(folder) }; onChange po każdej zmianie folderu (wpisanie albo klik). */
export function folderField(folders, value, onChange = () => {}) {
  const known = [...folders];
  const input = h("input", {
    value, autocomplete: "off", spellcheck: false, "aria-label": "Folder",
    oninput: () => { update(); onChange(); },
  });
  const note = h("p", { class: "muted folder-note", hidden: true });
  const chips = h("div", { class: "chips folder-chips" });

  function update() {
    const typed = cleanFolder(input.value);
    const shown = suggestedFolders(known, input.value);
    chips.replaceChildren(h("span", { class: "chips-label muted" }, "Istniejące"), ...shown.map((folder) =>
      h("button", {
        type: "button", class: folder === typed ? "active" : "", title: `Folder ${folder}`,
        onclick: () => { input.value = folder; update(); onChange(); },
      }, folder)));
    chips.hidden = !shown.length;
    note.hidden = !typed || known.includes(typed);
    note.textContent = `Folderu „${typed}” jeszcze nie ma: powstanie przy wysłaniu.`;
  }

  update();
  return {
    input,
    element: h("div", { class: "field" }, h("span", {}, "Folder"), input, note, chips),
    /** Folder, który właśnie powstał (po wysłaniu), dochodzi do podpowiedzi. */
    remember(folder) {
      if (!folder || known.includes(folder)) return;
      known.push(folder);
      known.sort();
      update();
    },
  };
}
