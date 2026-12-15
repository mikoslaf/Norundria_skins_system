// Migracja NPC w Narzędziach: wybór folderu (okno Windows, lista znalezionych albo wklejona ścieżka),
// sprawdzenie w tle z postępem, podsumowanie, zamiana linków po potwierdzeniu i wynik. Pracuje program
// (web/migration.py), więc po powrocie do Narzędzi widać postęp albo wynik, nawet po zamknięciu karty.
// Po skończonej migracji panel wysyła zdarzenie „migrated” (Narzędzia odświeżają wtedy historię wysyłek).
import { get, postJson } from "./api.js";
import { formatDate, h, toast, webUrl } from "./ui.js";

const POLL_MS = 600;
const GROUPS = [
  ["recent", "Ostatnio sprawdzane"],
  ["worlds", "Światy na tym komputerze"],
  ["clones", "Klony NPC z Mob Clonera"],
  ["settings", "Z ustawień"],
];
const STAGES = {
  scanning: (job) => (job.total ? `Przeglądam pliki świata: ${job.done} z ${job.total}` : "Przeglądam pliki…"),
  checking: (job) => `Sprawdzam stare linki (pobieram obrazki): ${job.done} z ${job.total}`,
  backup: () => "Robię kopię plików, które się zmienią…",
  upload: (job) => {
    if (!job.total) return "Wysyłam skiny na GitHuba…";
    const minutes = job.total > 20 ? Math.ceil((job.total - job.done) / 60) : 0; // GitHub: około 60 na minutę
    return `Wysyłam skiny na GitHuba: ${job.done} z ${job.total}${minutes ? ` (zostało około ${minutes} min)` : ""}`;
  },
  rewrite: () => "Zamieniam linki w plikach…",
};

const choiceLabel = (choice) => (choice.kind === "world" ? `Świat „${choice.name}”` : `Klony NPC (${choice.name})`);
const link = (url) => (webUrl(url) ? h("a", { href: url, target: "_blank", rel: "noopener noreferrer" }, url) : url);

/** Rozwijana lista; dłuższą skraca serwer (pełna jest w raporcie). */
function details(label, items, count, show) {
  if (!items.length) return "";
  return h("details", {},
    h("summary", {}, label),
    h("ul", { class: "list" }, items.map((item) => h("li", {}, show(item)))),
    count > items.length ? h("p", { class: "muted small" }, `…i ${count - items.length} więcej. Wszystkie są w raporcie.`) : "");
}

const skinItem = (item) => [
  h("span", {}, item.name),
  h("span", { class: "muted small" }, ` · ${item.size}${item.places > 1 ? ` · miejsc: ${item.places}` : ""}`),
  h("div", { class: "muted small" }, link(item.url)),
];

const brokenItem = (item) => [
  link(item.url),
  h("span", { class: "muted small" }, ` · ${item.reason}`),
  item.where.length ? h("div", { class: "muted small" }, item.where.join(" · ") + (item.places > item.where.length ? " …" : "")) : "",
];

export async function migrationPanel() {
  const panel = h("div", { class: "panel" });
  const section = h("section", { class: "migration" }, h("h2", {}, "Migracja NPC"), panel);
  let state;
  try {
    state = await get("/api/migrate");
  } catch (error) {
    panel.replaceChildren(h("p", { class: "error" }, error.message));
    return section;
  }
  let chosen = null; // folder z kilkoma rzeczami w środku: czeka na wybór, co sprawdzić
  let typed = ""; // ścieżka w polu, także po przerysowaniu panelu
  let shown = ""; // pokazana migracja i jej etap; sam postęp zmienia tylko pasek
  let progress = null;
  let timer = null;
  let attached = false; // panel już był na stronie (wcześniej Narzędzia mogą się jeszcze wczytywać)
  let waits = 0;
  let includeUnusual = false;
  let last = null; // poprzednio pokazany etap

  const shownKey = (job) => (job ? `${job.id}:${job.stage}:${job.cancellable}` : "");

  function render() {
    const job = state.job;
    if (job?.stage === "done" && last?.id === job.id && last.stage !== "done") {
      section.dispatchEvent(new CustomEvent("migrated", { bubbles: true }));
    }
    last = job && { id: job.id, stage: job.stage };
    shown = shownKey(job);
    progress = null;
    const nodes = (job ? jobView(job) : chooser()).flat(Infinity); // widoki zwracają też listy w listach
    panel.replaceChildren(...nodes.filter((node) => node !== "" && node !== null && node !== undefined && node !== false));
    schedule();
  }

  function schedule() {
    clearTimeout(timer);
    if (state.job?.running) timer = setTimeout(poll, POLL_MS);
  }

  async function poll() {
    if (!panel.isConnected) { // inna zakładka albo przerysowane Narzędzia: nowy panel zapyta sam
      if (!attached && waits++ < 100) timer = setTimeout(poll, POLL_MS); // jeszcze go nie wstawiono
      return;
    }
    attached = true;
    try {
      state.job = (await get("/api/migrate/job")).job;
    } catch {
      if (panel.isConnected) timer = setTimeout(poll, POLL_MS * 3); // program chwilowo nie odpowiada
      return;
    }
    if (!panel.isConnected) return;
    if (state.job?.running && shownKey(state.job) === shown) {
      updateProgress(state.job);
      schedule();
    } else {
      render();
    }
  }

  async function refresh() {
    try {
      state.job = (await get("/api/migrate/job")).job;
    } catch (error) {
      toast(error.message, true);
    }
    render();
  }

  // ------------------------------------------------------------ wybór folderu

  function chooser() {
    const hint = h("p", { class: "muted small hint" });
    const input = h("input", {
      type: "text", class: "path", value: typed, autocomplete: "off", "aria-label": "Ścieżka folderu",
      placeholder: "…albo wklej ścieżkę folderu, np. C:\\Serwer\\world",
    });
    input.spellcheck = false; // h() pomija wartości false
    input.addEventListener("input", () => (typed = input.value));
    input.addEventListener("keydown", (event) => {
      if (event.key === "Enter") check(input.value, event.currentTarget);
    });
    return [
      h("p", {}, "Zamienia stare linki do skinów (np. z imgbb albo imgur) na trwałe linki z GitHuba: u NPC postawionych "
        + "w świecie i w plikach klonów z Mob Clonera. Najpierw tylko sprawdza, a pliki zmienia dopiero po Twoim "
        + "potwierdzeniu, zawsze z kopią."),
      h("div", { class: "row pick" },
        h("button", { type: "button", class: "primary", onclick: (event) => choose(event.currentTarget, input, hint) },
          "Wybierz folder…"),
        input,
        h("button", { type: "button", onclick: (event) => check(input.value, event.currentTarget) }, "Sprawdź")),
      hint,
      chosen ? choicesView(chosen) : placesView(state.places),
      h("p", { class: "muted small" }, "Świat z serwera: pobierz na komputer folder świata (np. z panelu hostingu) "
        + "i wybierz go tutaj. Po zamianie program pokaże listę zmienionych plików: wgraj je z powrotem w te same "
        + "miejsca, gdy serwer jest wyłączony."),
    ];
  }

  async function choose(button, input, hint) {
    button.disabled = true;
    hint.textContent = "Otwieram okno wyboru folderu. Jeśli go nie widać, sprawdź pasek zadań.";
    try {
      const { folder } = await postJson("/api/migrate/choose", { folder: input.value });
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

  /** Świat albo zwykły folder: od razu sprawdzanie (niczego nie zmienia). Folder z kilkoma: wybór. */
  async function check(folder, button) {
    if (!folder.trim()) {
      toast("Wybierz folder albo wklej jego ścieżkę.", true);
      return;
    }
    if (button) button.disabled = true;
    try {
      const found = await postJson("/api/migrate/inspect", { folder });
      if (found.kind === "folder" && found.choices.length) {
        chosen = found;
        typed = found.folder;
        render();
      } else {
        await start(found.folder);
      }
    } catch (error) {
      toast(error.message, true);
    } finally {
      if (button?.isConnected) button.disabled = false;
    }
  }

  async function start(folder) {
    try {
      const { job } = await postJson("/api/migrate/scan", { folder });
      chosen = null;
      includeUnusual = false;
      state.job = job;
      render();
    } catch (error) {
      toast(error.message, true);
    }
  }

  function placesView(places) {
    if (!places.length) {
      return h("p", { class: "muted" }, "Nie znaleziono tu światów Minecrafta ani klonów NPC. Wybierz folder przyciskiem powyżej.");
    }
    return h("div", { class: "places" }, GROUPS.map(([group, title]) => {
      const items = places.filter((item) => item.group === group);
      return items.length ? [h("h3", {}, title), h("div", { class: "place-list" }, items.map(placeButton))] : [];
    }));
  }

  function placeButton(item) {
    const label = item.kind === "world" ? `Świat „${item.name}”` : item.kind === "clones" ? "Klony NPC" : `Folder „${item.name}”`;
    const detail = item.group === "recent" ? item.path
      : [item.where, item.kind === "world" && item.modified ? `zapisany ${formatDate(item.modified)}` : ""].filter(Boolean).join(" · ");
    return h("button", {
      type: "button", class: "place", title: item.path,
      onclick: (event) => (item.group === "recent" ? check(item.path, event.currentTarget) : start(item.path)),
    }, h("span", { class: "name" }, label), detail ? h("span", { class: "muted small" }, detail) : "");
  }

  function choicesView(found) {
    return h("div", { class: "choices" },
      h("p", {}, found.server ? `To folder serwera „${found.name}”. Co sprawdzić?` : `W folderze „${found.name}” są:`),
      h("div", { class: "actions" }, found.choices.map((choice) =>
        h("button", { type: "button", onclick: () => start(choice.path) }, choiceLabel(choice)))),
      h("p", { class: "muted small" }, "Światy i klony sprawdza się po kolei. Na końcu program podpowie, co jeszcze zostało."),
      h("div", { class: "actions" },
        h("button", { type: "button", class: "link", onclick: () => start(found.folder) },
          "Sprawdź jednak cały ten folder (tylko pliki tekstowe NPC, kopia całego folderu)"),
        h("button", { type: "button", class: "link", onclick: () => { chosen = null; typed = ""; render(); } }, "Wybierz inny folder")));
  }

  // ------------------------------------------------------------ migracja

  function jobView(job) {
    const what = job.world ? `Świat „${job.name}”` : job.name.toLowerCase() === "clones" ? "Klony NPC" : `Folder „${job.name}”`;
    const head = h("p", { class: "target" }, h("strong", {}, what), h("span", { class: "muted small" }, job.folder));
    if (job.running) return [head, ...runningView(job)];
    if (job.stage === "ready") return [head, ...summaryView(job)];
    if (job.stage === "done") return [head, ...resultView(job)];
    if (job.stage === "cancelled") return [head, ...stoppedView(job, "Przerwano. Pliki NPC są bez zmian.", false)];
    return [head, ...stoppedView(job, job.error, true)];
  }

  function runningView(job) {
    const bar = h("progress", { class: "bar", "aria-label": "Postęp migracji" });
    const text = h("p", { class: "stage" });
    progress = { bar, text };
    updateProgress(job);
    const changing = ["backup", "upload", "rewrite"].includes(job.stage);
    return [
      bar, text,
      job.cancellable ? h("div", { class: "actions" }, h("button", { type: "button", class: "cancel", onclick: cancel }, "Przerwij")) : "",
      h("p", { class: "muted small" }, changing
        ? "Nie zamykaj programu, dopóki nie skończy. Kartę przeglądarki możesz zamknąć: postęp zobaczysz po powrocie do Narzędzi."
        : "Na razie nic się nie zmienia. Możesz przejść do galerii: postęp zobaczysz po powrocie do Narzędzi."),
    ];
  }

  function updateProgress(job) {
    if (!progress) return;
    if (job.total) {
      progress.bar.max = job.total;
      progress.bar.value = job.done;
    } else {
      progress.bar.removeAttribute("value"); // bez liczby: pasek „w ruchu”
    }
    progress.text.textContent = job.cancelling ? "Przerywam…" : STAGES[job.stage]?.(job) || "";
    const button = panel.querySelector("button.cancel");
    if (button) button.disabled = job.cancelling;
  }

  async function cancel(event) {
    event.currentTarget.disabled = true;
    try {
      state.job = (await postJson("/api/migrate/cancel")).job;
      if (shownKey(state.job) === shown) updateProgress(state.job);
      else render();
    } catch (error) {
      toast(error.message, true);
    }
  }

  function summaryView(job) {
    const s = job.summary;
    const what = s.world ? "te NPC" : "te pliki";
    const unusual = h("input", { type: "checkbox", checked: includeUnusual });
    const confirm = h("button", { type: "button", class: "primary", onclick: confirmApply, disabled: !s.move_count && !includeUnusual },
      s.world ? "Zrób kopię i zamień linki" : "Zrób kopię folderu i zamień linki");
    unusual.addEventListener("change", () => {
      includeUnusual = unusual.checked;
      confirm.disabled = !s.move_count && !includeUnusual; // same nietypowe: zamiana dopiero po zaznaczeniu
    });
    return [
      h("p", {}, s.world
        ? `Przejrzano plików świata: ${s.files}. NPC z linkiem do skina: ${s.places}. Różnych linków: ${s.links}.`
        : `Przejrzano plików: ${s.files}. Różnych linków do skinów: ${s.links}.`),
      h("ul", { class: "facts" },
        h("li", {}, h("strong", {}, `Do przeniesienia: ${s.move_count}`), details("Pokaż skiny", s.move, s.move_count, skinItem)),
        s.own ? h("li", {}, `Już z GitHuba: ${s.own} (pomijam)`) : "",
        s.dead_count ? h("li", { class: "warn" }, `Nie działa: ${s.dead_count} (${what} zostaną bez zmian)`,
          details("Pokaż linki", s.dead, s.dead_count, brokenItem)) : "",
        s.busy_count ? h("li", { class: "warn" }, `Serwer z obrazkiem nie odpowiadał: ${s.busy_count} (${what} też zostaną `
          + "bez zmian; sprawdź ten folder później jeszcze raz, przeniesie resztę)",
          details("Pokaż linki", s.busy, s.busy_count, brokenItem)) : "",
        s.invalid ? h("li", {}, `Pominięte, bo to nie są linki: ${s.invalid}`) : "",
        s.unreadable_count ? h("li", { class: "warn" }, `Nie udało się odczytać fragmentów świata: ${s.unreadable_count}. `
          + "Jeśli są tam NPC, zostaną bez zmian.",
          details("Pokaż", s.unreadable, s.unreadable_count, (item) => `${item.where}: ${item.reason}`)) : ""),
      s.unusual_count ? h("div", { class: "unusual" },
        h("label", { class: "check" }, unusual,
          ` Przenieś też obrazki o nietypowych wymiarach: ${s.unusual_count} (np. ${s.unusual_sample})`),
        details("Pokaż je", s.unusual, s.unusual_count, skinItem)) : "",
      s.worlds_inside.length ? h("div", { class: "alert info" },
        h("span", {}, "W tym folderze są też zapisy świata. Żeby zmienić NPC postawione w świecie, sprawdź świat osobno:"),
        s.worlds_inside.map((choice) => h("button", { type: "button", onclick: () => start(choice.path) }, choiceLabel(choice)))) : "",
      s.world ? h("p", { class: "warn" }, "Przed zamianą wyjdź z tego świata w grze albo zatrzymaj serwer. "
        + "Program to sprawdzi i przy otwartym świecie niczego nie zmieni.") : "",
      h("div", { class: "actions" }, confirm, h("button", { type: "button", onclick: dismiss }, "Anuluj")),
      h("p", { class: "muted small" }, s.world
        ? "Kopia zmienianych plików świata powstanie obok folderu świata, z datą w nazwie."
        : "Kopia całego folderu powstanie obok niego, z datą w nazwie."),
    ];
  }

  async function confirmApply(event) {
    event.currentTarget.disabled = true;
    try {
      state.job = (await postJson("/api/migrate/apply", { id: state.job.id, include_unusual: includeUnusual })).job;
      render();
    } catch (error) {
      toast(error.message, true);
      await refresh();
    }
  }

  const openButton = (what, label, small = true) => h("button", {
    type: "button", class: small ? "small-button" : "",
    onclick: () => postJson("/api/migrate/open", { what }).catch((error) => toast(error.message, true)),
  }, label);

  function resultView(job) {
    const r = job.result;
    const left = [r.dead ? `z niedziałającym linkiem: ${r.dead}` : "",
      r.busy ? `z linkiem, którego serwer nie odpowiadał: ${r.busy} (sprawdź później jeszcze raz)` : ""].filter(Boolean);
    return [
      r.nothing
        ? h("p", {}, "Nie ma czego przenosić: wszystkie działające linki są już z GitHuba.")
        : h("p", { class: "ok" }, `√ Zamieniono linków: ${r.moved}${r.world ? `, NPC ze zmienionym skinem: ${r.entries}` : ""}, `
          + `zmienionych plików: ${r.changed_count}.`),
      r.failed_count ? [h("p", { class: "error" }, `× Nie udało się zmienić plików: ${r.failed_count}. Zostały bez zmian, `
        + "powód jest w raporcie."), details("Pokaż", r.failed, r.failed_count, (item) => `${item.file}: ${item.reason}`)] : "",
      left.length ? h("p", { class: "warn" }, `Bez zmian zostały ${r.world ? "NPC" : "pliki"} ${left.join(", ")}.`) : "",
      r.backup || r.report ? h("dl", { class: "paths" },
        r.backup ? [h("dt", {}, "Kopia"), h("dd", {}, h("code", {}, r.backup), " ", openButton("backup", "Otwórz"))] : "",
        r.report ? [h("dt", {}, "Raport"), h("dd", {}, h("code", {}, r.report), " ", openButton("report", "Otwórz"))] : "") : "",
      r.changed_count ? [
        details(`Pokaż zmienione pliki (${r.changed_count})`, r.changed, r.changed_count, (path) => path),
        h("p", { class: "muted small" }, "Świat albo klony z serwera: wgraj te pliki z powrotem w te same miejsca, gdy serwer jest wyłączony."),
      ] : "",
      job.related.length ? h("div", { class: "related" },
        h("p", {}, "Warto sprawdzić też:"),
        h("div", { class: "actions" }, job.related.map((choice) =>
          h("button", { type: "button", onclick: () => start(choice.path) }, choiceLabel(choice))))) : "",
      h("div", { class: "actions" },
        openButton("folder", "Otwórz folder", false),
        h("button", { type: "button", onclick: dismiss }, "Sprawdź inny folder")),
    ];
  }

  function stoppedView(job, message, failed) {
    return [
      h("p", { class: failed ? "error" : "" }, message),
      job.backup ? h("p", { class: "muted small" }, "Kopia zrobiona przed przerwaniem (możesz ją usunąć): ", h("code", {}, job.backup)) : "",
      h("div", { class: "actions" },
        h("button", { type: "button", class: "primary", onclick: () => start(job.folder) }, "Sprawdź jeszcze raz"),
        h("button", { type: "button", onclick: dismiss }, "Wybierz inny folder")),
    ];
  }

  async function dismiss() {
    try {
      await postJson("/api/migrate/dismiss");
      state = await get("/api/migrate"); // świeża lista, z tym folderem wśród ostatnio sprawdzanych
    } catch (error) {
      toast(error.message, true);
      return;
    }
    chosen = null;
    typed = "";
    render();
  }

  render();
  return section;
}
