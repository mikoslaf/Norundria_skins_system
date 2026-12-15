// Konto (klucz i nick), stan programu, kontrola repozytorium, kopia zapasowa, aktualizacja programu,
// naprawa klonów, migracja NPC i historia wysyłek.
import { get, postJson } from "./api.js";
import { clonesPanel } from "./clones.js";
import { migrationPanel } from "./migrate.js";
import { accountForm } from "./setup.js";
import { h, pageNumbers, toast, webUrl } from "./ui.js";
import { updatePanel } from "./update.js";

const list = (paths) => h("ul", {}, paths.map((path) => h("li", {}, path)));
const link = (value) => (webUrl(value) ? h("a", { href: value, target: "_blank", rel: "noopener noreferrer" }, value) : value);
let historyPage = 1; // zostaje, gdy Narzędzia się przerysują (np. po zmianie nicku)

export async function toolsView(root, status, refreshStatus) {
  const [update, clones, migration, history] = await Promise.all([
    updatePanel(refreshStatus), clonesPanel(), migrationPanel(), historyPanel()]);
  migration.addEventListener("migrated", () => history.refresh()); // nowe wpisy „migracja” w historii
  const output = h("div", { class: "output" });

  /** Uruchamia działanie, blokując przycisk i pokazując wynik albo błąd pod spodem. */
  async function run(button, waiting, action) {
    button.disabled = true;
    output.replaceChildren(h("p", { class: "muted" }, waiting));
    try {
      output.replaceChildren(...[await action()].flat());
    } catch (error) {
      output.replaceChildren(h("p", { class: "error" }, error.message));
    } finally {
      button.disabled = false;
    }
  }

  const restore = (event) => run(event.currentTarget, "Wgrywam z powrotem…", async () => {
    const { restored, failed } = await postJson("/api/tools/restore");
    await refreshStatus();
    return [
      h("p", {}, `Przywrócono skinów: ${restored.length}.`),
      failed.length ? h("p", { class: "error" }, `Nie udało się: ${failed.length}. Powiadom administratora.`) : "",
    ];
  });

  const check = (event) => run(event.currentTarget, "Sprawdzam…", async () => {
    const report = await postJson("/api/tools/check");
    await refreshStatus();
    const fine = !report.missing.length && !report.changed.length;
    return [
      report.protected ? "" : h("p", { class: "error" }, "Ochrona repozytorium jest wyłączona! Powiadom administratora."),
      fine ? h("p", {}, `Skinów w repo: ${report.total}. Nic nie zniknęło${report.protected ? ", ochrona włączona" : ""}.`) : "",
      report.changed.length
        ? [h("p", { class: "error" }, "Zmienione pliki (program ich nie nadpisze, przywróci je strażnik albo administrator):"),
          list(report.changed)]
        : "",
      report.missing.length
        ? [h("p", { class: "error" }, "Brakujące skiny:"), list(report.missing),
          status.can_write ? h("button", { type: "button", class: "primary", onclick: restore }, "Wgraj je z powrotem") : ""]
        : "",
    ].flat();
  });

  const backup = (event) => run(event.currentTarget, "Pobieram kopię repozytorium…", async () => {
    const { file, skins } = await postJson("/api/tools/backup");
    return h("p", {}, `Zapisano kopię (skinów: ${skins}): `, h("code", {}, file));
  });

  root.replaceChildren(
    h("h1", {}, "Narzędzia"),
    accountPanel(status, refreshStatus),
    h("h2", {}, "Program"),
    h("div", { class: "panel" },
      h("dl", {},
        h("dt", {}, "Repozytorium"), h("dd", {}, status.repo),
        h("dt", {}, "Domyślny folder"), h("dd", {}, status.folder),
        h("dt", {}, "Rodzaj linków"), h("dd", {}, status.link_style)),
      h("div", { class: "actions" },
        h("button", { type: "button", onclick: check }, "Sprawdź repozytorium"),
        h("button", { type: "button", onclick: backup }, "Pobierz kopię zapasową")),
      output),
    update,
    clones,
    migration,
    history);
}

/** Historia wysyłek po PER_PAGE wpisów (serwer podaje jedną stronę), z przyciskami stron nad i pod tabelą. */
async function historyPanel() {
  const place = h("section", { class: "history" });
  let asked = 0; // odpowiedź na wcześniejsze kliknięcie nie nadpisze nowszej strony

  async function show(page, clicked) {
    const current = ++asked;
    place.querySelectorAll(".pager button").forEach((button) => (button.disabled = true));
    let data;
    try {
      data = await get(`/api/history?page=${page}`);
    } catch (error) {
      if (current !== asked) return;
      if (!clicked) throw error; // pierwsze wczytanie: błąd pokaże cały widok
      toast(error.message, true);
      place.querySelectorAll(".pager button").forEach((button) => (button.disabled = button.dataset.off === "1"));
      return;
    }
    if (current !== asked) return;
    historyPage = data.page;
    place.replaceChildren(h("h2", {}, "Historia wysyłek"), ...historyContent(data, show));
    if (clicked) { // ta sama pozycja przycisku po zmianie strony, żeby dało się dalej klikać albo używać klawiatury
      place.scrollIntoView({ block: "start" });
      const buttons = place.querySelectorAll(`.pager[data-place="${clicked.place}"] button`);
      const same = [...buttons].find((button) => button.dataset.go === clicked.go && !button.disabled);
      (same || place.querySelector(`.pager[data-place="${clicked.place}"] [aria-current]`))?.focus();
    }
  }

  await show(historyPage);
  place.refresh = () => show(historyPage).catch((error) => toast(error.message, true));
  return place;
}

function historyContent(data, show) {
  if (!data.total) return [h("p", { class: "muted" }, "Na tym komputerze nie wysłano jeszcze żadnego skina.")];
  const first = (data.page - 1) * data.per_page + 1;
  const last = first + data.rows.length - 1;
  const summary = data.pages > 1 ? `Wpisy ${first}–${last} z ${data.total}, najnowsze na początku.`
    : `Wpisów: ${data.total}, najnowsze na początku.`;
  return [
    h("p", { class: "muted small" }, summary),
    pager(data, show, "top"),
    h("table", {},
      h("thead", {}, h("tr", {}, ["Data", "Nazwa", "Folder", "Link", "Źródło", "Uwagi"].map((title) => h("th", {}, title)))),
      h("tbody", {}, data.rows.map((row) => h("tr", {},
        h("td", {}, row.data), h("td", {}, row.nazwa), h("td", {}, row.folder),
        h("td", {}, link(row.link)), h("td", {}, link(row.zrodlo)), h("td", {}, row.uwagi))))),
    pager(data, show, "bottom"),
  ];
}

function pager(data, show, where) {
  if (data.pages <= 1) return "";
  const button = (label, page, go, props = {}) => {
    const off = page < 1 || page > data.pages;
    return h("button", {
      type: "button", disabled: off, "data-go": go, "data-off": off ? "1" : "0",
      onclick: () => show(page, { place: where, go }), ...props,
    }, label);
  };
  return h("nav", { class: "pager", "data-place": where, "aria-label": "Strony historii" },
    button("‹ Nowsze", data.page - 1, "prev", { title: "Poprzednia strona (nowsze wpisy)" }),
    pageNumbers(data.page, data.pages).map((page) => (page === null
      ? h("span", { class: "gap" }, "…")
      : button(String(page), page, String(page), page === data.page
        ? { class: "current", "aria-current": "page", "aria-label": `Strona ${page}, bieżąca` }
        : { "aria-label": `Strona ${page}` }))),
    button("Starsze ›", data.page + 1, "next", { title: "Następna strona (starsze wpisy)" }));
}

/** Nick, klucz i skróty na pulpicie. Zmiana otwiera formularz pod przyciskami. */
function accountPanel(status, refreshStatus) {
  const place = h("div");
  const reload = () => refreshStatus({ rerender: true });

  function open(options) {
    const changesKey = options.token !== false; // formularz konta domyślnie pyta o klucz
    const form = accountForm({
      currentNick: status.nick, ...options,
      onSaved: async (result) => {
        toast(changesKey ? "Nowy klucz zapisany" : `Twój nick: ${result.nick}`);
        await reload();
      },
    });
    place.replaceChildren(form,
      h("button", { type: "button", class: "link", onclick: () => place.replaceChildren() }, "Anuluj"));
    form.focusFirst();
  }

  async function forget() {
    if (!window.confirm("Usunąć klucz i nick z tego komputera? Galeria zamknie się do czasu, aż ktoś wpisze klucz ponownie.")) return;
    try {
      await postJson("/api/account/forget");
    } catch (error) {
      toast(error.message, true);
      return;
    }
    toast("Klucz i nick usunięte z tego komputera");
    await refreshStatus(); // program jest teraz zablokowany: pojawi się ekran powitalny
  }

  async function shortcuts(event) {
    const button = event.currentTarget;
    button.disabled = true;
    try {
      await postJson("/api/tools/shortcuts");
      toast("Skróty są na pulpicie");
      await reload();
    } catch (error) {
      toast(error.message, true);
      button.disabled = false;
    }
  }

  return h("section", { class: "panel account-panel" },
    h("h2", {}, "Konto na tym komputerze"),
    h("dl", {},
      h("dt", {}, "Nick"), h("dd", {}, status.nick),
      h("dt", {}, "Klucz"), h("dd", {}, status.key)),
    h("div", { class: "actions" },
      h("button", { type: "button", onclick: () => open({ token: false, submit: "Zapisz nick" }) }, "Zmień nick"),
      h("button", { type: "button", onclick: () => open({ nick: false, submit: "Sprawdź i zapisz klucz" }) }, "Zmień klucz"),
      status.offer_shortcuts && h("button", { type: "button", onclick: shortcuts }, "Utwórz skróty na pulpicie"),
      h("button", { type: "button", class: "danger", onclick: forget }, "Usuń klucz z tego komputera")),
    place,
    h("p", { class: "muted small" }, status.storage || ""));
}
