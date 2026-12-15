// Naprawa klonów w Narzędziach: klony z Mob Clonera, które po postawieniu znikają (NPC wraca tam, gdzie
// go sklonowano). Wybór folderu jak w migracji (lista znalezionych, okno Windows albo wklejona ścieżka),
// sprawdzenie, naprawa po potwierdzeniu i wynik. Naprawia program (web/repair.py i clones.py), zawsze
// z kopią folderu; ostatni wynik pamięta do zamknięcia programu.
import { get, postJson } from "./api.js";
import { h, toast } from "./ui.js";

const GROUPS = [
  ["recent", "Ostatnio sprawdzane"],
  ["game", "Klony NPC na tym komputerze"],
  ["settings", "Z ustawień"],
];

/** Rozwijana lista; dłuższą skraca serwer. */
function details(label, items, count, show) {
  if (!items.length) return "";
  return h("details", {},
    h("summary", {}, label),
    h("ul", { class: "list" }, items.map((item) => h("li", {}, show(item)))),
    count > items.length ? h("p", { class: "muted small" }, `…i ${count - items.length} więcej.`) : "");
}

const problem = (item) => [item.file, h("span", { class: "muted small" }, ` · ${item.reason}`)];

const title = (name) => (name.toLowerCase() === "clones" ? "Klony NPC" : `Folder „${name}”`);

function placeStatus(item) {
  if (!item.files) return h("span", { class: "muted small" }, "brak klonów");
  if (item.broken) return h("span", { class: "warn small" }, `do naprawy: ${item.broken} z ${item.files}`);
  return h("span", { class: "muted small" }, `w porządku (${item.files})`);
}

/** Skąd biorą się nowe zepsute klony i co z tym zrobić. */
function patchesNote(config) {
  const file = config.split(/[\\/]/).slice(-2).join("\\"); // config\randompatches.toml; całość w dymku
  return h("p", { class: "muted small" }, config
    ? ["W tej grze działa mod RandomPatches z opcją fix_mc-2025 (plik ", h("code", { title: config }, file),
      "). To przez nią klony zapamiętują stare miejsce, więc nowe klony też będą miały ten błąd. Po zapisaniu "
      + "nowych klonów sprawdź folder tu jeszcze raz."]
    : "Ten błąd robi mod RandomPatches (opcja fix_mc-2025), więc nowe klony mogą go mieć znowu. Po zapisaniu "
      + "nowych klonów sprawdź folder tu jeszcze raz.");
}

export async function clonesPanel() {
  const panel = h("div", { class: "panel" });
  const section = h("section", { class: "clones" }, h("h2", {}, "Naprawa klonów"), panel);
  let state;
  try {
    state = await get("/api/clones");
  } catch (error) {
    panel.replaceChildren(h("p", { class: "error" }, error.message));
    return section;
  }
  let summary = null; // sprawdzony folder, czeka na potwierdzenie naprawy
  let typed = ""; // ścieżka w polu, także po przerysowaniu panelu

  function render() {
    const nodes = (state.result ? resultView(state.result) : summary ? summaryView(summary) : chooser()).flat(Infinity);
    panel.replaceChildren(...nodes.filter((node) => node !== "" && node !== null && node !== undefined && node !== false));
  }

  async function reload() {
    try {
      state = await get("/api/clones"); // świeże liczby przy folderach
    } catch (error) {
      toast(error.message, true);
    }
    render();
  }

  // ------------------------------------------------------------ wybór folderu

  function chooser() {
    const hint = h("p", { class: "muted small hint" });
    const input = h("input", {
      type: "text", class: "path", value: typed, autocomplete: "off", "aria-label": "Ścieżka folderu z klonami",
      placeholder: "…albo wklej ścieżkę folderu, np. C:\\Serwer\\customnpcs\\clones",
    });
    input.spellcheck = false; // h() pomija wartości false
    input.addEventListener("input", () => (typed = input.value));
    input.addEventListener("keydown", (event) => {
      if (event.key === "Enter") check(input.value, event.currentTarget);
    });
    return [
      h("p", {}, "Naprawia klony z Mob Clonera, które po postawieniu znikają: NPC wraca wtedy tam, gdzie go "
        + "sklonowano. Program usuwa z plików klonów zapamiętane stare miejsce NPC (pole BoundingBox), zawsze "
        + "z kopią folderu. Skin i reszta ustawień NPC zostają bez zmian."),
      h("div", { class: "row pick" },
        h("button", { type: "button", class: "primary", onclick: (event) => choose(event.currentTarget, input, hint) },
          "Wybierz folder…"),
        input,
        h("button", { type: "button", onclick: (event) => check(input.value, event.currentTarget) }, "Sprawdź")),
      hint,
      placesView(state.places),
      h("p", { class: "muted small" }, "Klony z serwera: pobierz z serwera folder customnpcs\\clones (np. z panelu "
        + "hostingu) i wybierz go tutaj. Po naprawie program pokaże listę zmienionych plików: wgraj je z powrotem "
        + "w te same miejsca."),
    ];
  }

  async function choose(button, input, hint) {
    button.disabled = true;
    hint.textContent = "Otwieram okno wyboru folderu. Jeśli go nie widać, sprawdź pasek zadań.";
    try {
      const { folder } = await postJson("/api/clones/choose", { folder: input.value });
      hint.textContent = "";
      if (folder) {
        input.value = typed = folder;
        await check(folder);
      }
    } catch (error) {
      hint.textContent = "";
      toast(error.message, true);
      if (input.isConnected) input.focus();
    } finally {
      if (button.isConnected) button.disabled = false;
    }
  }

  /** Sprawdza folder (niczego nie zmienia) i pokazuje, co jest do naprawy. */
  async function check(folder, button) {
    if (!folder.trim()) {
      toast("Wybierz folder albo wklej jego ścieżkę.", true);
      return;
    }
    if (button) button.disabled = true;
    try {
      summary = await postJson("/api/clones/check", { folder });
      typed = summary.folder;
      render();
    } catch (error) {
      toast(error.message, true);
    } finally {
      if (button?.isConnected) button.disabled = false;
    }
  }

  function placesView(places) {
    if (!places.length) {
      return h("p", { class: "muted" }, "Nie znaleziono tu klonów NPC. Wybierz folder przyciskiem powyżej.");
    }
    return h("div", { class: "places" }, GROUPS.map(([group, heading]) => {
      const items = places.filter((item) => item.group === group);
      return items.length ? [h("h3", {}, heading), h("div", { class: "place-list" }, items.map(placeButton))] : [];
    }));
  }

  function placeButton(item) {
    const where = item.group === "recent" ? item.path : item.where;
    return h("button", {
      type: "button", class: "place", title: item.path, onclick: (event) => check(item.path, event.currentTarget),
    }, h("span", { class: "name" }, title(item.name)),
    h("span", {}, where ? h("span", { class: "muted small" }, `${where} · `) : "", placeStatus(item)));
  }

  // ------------------------------------------------------------ sprawdzenie i naprawa

  const head = (info) => h("p", { class: "target" }, h("strong", {}, title(info.name)), h("span", { class: "muted small" }, info.folder));

  const leave = () => {
    summary = null;
    reload();
  };

  function summaryView(s) {
    const back = () => h("button", { type: "button", onclick: leave }, "Sprawdź inny folder");
    if (!s.files) {
      return [head(s),
        h("p", { class: "warn" }, "W tym folderze nie ma plików klonów (.json). Klony z Mob Clonera są w folderze "
          + "customnpcs\\clones gry albo serwera."),
        h("div", { class: "actions" }, back())];
    }
    const unreadable = s.unreadable_count ? h("li", { class: "warn" },
      `Nie da się bezpiecznie zmienić: ${s.unreadable_count} (zostaną bez zmian)`,
      details("Pokaż", s.unreadable, s.unreadable_count, problem)) : "";
    const fine = s.files - s.broken_count - s.unreadable_count;
    if (!s.broken_count) {
      return [head(s),
        unreadable
          ? [h("p", {}, `Przejrzano plików klonów: ${s.files}. Nie ma czego naprawić automatycznie.`),
            h("ul", { class: "facts" }, fine ? h("li", {}, `W porządku: ${fine}`) : "", unreadable)]
          : [h("p", { class: "ok" }, `√ Wszystkie klony są w porządku (${s.files}): żaden nie ma zapamiętanego starego miejsca.`),
            patchesNote(s.randompatches)],
        h("div", { class: "actions" }, openButton("folder", "Otwórz folder"), back())];
    }
    return [head(s),
      h("p", {}, `Przejrzano plików klonów: ${s.files}.`),
      h("ul", { class: "facts" },
        h("li", {}, h("strong", {}, `Do naprawy: ${s.broken_count}`),
          details("Pokaż klony", s.broken, s.broken_count, (item) => item.file)),
        fine ? h("li", {}, `W porządku: ${fine}`) : "",
        unreadable),
      h("div", { class: "actions" },
        h("button", { type: "button", class: "primary", onclick: (event) => repair(event.currentTarget, s.folder) },
          `Zrób kopię folderu i napraw (${s.broken_count})`),
        h("button", { type: "button", onclick: leave }, "Anuluj")),
      h("p", { class: "muted small" }, "Kopia całego folderu powstanie obok niego, z datą w nazwie. Grę możesz mieć "
        + "włączoną: Mob Cloner czyta plik klonu przy każdym postawieniu."),
    ];
  }

  async function repair(button, folder) {
    button.disabled = true;
    button.textContent = "Naprawiam…";
    try {
      state.result = await postJson("/api/clones/repair", { folder });
      summary = null;
      render();
    } catch (error) {
      toast(error.message, true);
      if (button.isConnected) {
        button.disabled = false;
        button.textContent = `Zrób kopię folderu i napraw (${summary?.broken_count ?? ""})`;
      }
    }
  }

  const openButton = (what, label, small = false) => h("button", {
    type: "button", class: small ? "small-button" : "",
    onclick: () => postJson("/api/clones/open", { what }).catch((error) => toast(error.message, true)),
  }, label);

  function resultView(r) {
    return [head(r),
      r.repaired_count ? h("p", { class: "ok" }, `√ Naprawiono klonów: ${r.repaired_count}.`) : "",
      r.nothing && !r.unreadable_count
        ? h("p", { class: "ok" }, "√ Nie było czego naprawiać: żaden klon nie ma zapamiętanego starego miejsca.") : "",
      r.failed_count ? [h("p", { class: "error" }, `× Nie udało się zapisać plików: ${r.failed_count}. Zostały bez zmian.`),
        details("Pokaż", r.failed, r.failed_count, problem)] : "",
      r.unreadable_count ? [h("p", { class: "warn" }, `Nie da się bezpiecznie zmienić: ${r.unreadable_count}. Zostały bez zmian.`),
        details("Pokaż", r.unreadable, r.unreadable_count, problem)] : "",
      r.backup ? h("dl", { class: "paths" },
        h("dt", {}, "Kopia"), h("dd", {}, h("code", {}, r.backup), " ", openButton("backup", "Otwórz", true))) : "",
      r.repaired_count ? [
        details(`Pokaż naprawione pliki (${r.repaired_count})`, r.repaired, r.repaired_count, (path) => path),
        h("p", {}, "NPC, które już zniknęły, postaw jeszcze raz z naprawionego klonu. Te, które przeskoczyły na stare "
          + "miejsce, możesz tam usunąć."),
        h("p", { class: "muted small" }, "Klony z serwera: wgraj naprawione pliki z powrotem w te same miejsca."),
      ] : "",
      patchesNote(r.randompatches),
      h("div", { class: "actions" },
        openButton("folder", "Otwórz folder"),
        h("button", { type: "button", onclick: dismiss }, "Sprawdź inny folder")),
    ];
  }

  async function dismiss() {
    try {
      await postJson("/api/clones/dismiss");
    } catch (error) {
      toast(error.message, true);
      return;
    }
    state.result = null;
    summary = null;
    typed = "";
    await reload();
  }

  render();
  return section;
}
