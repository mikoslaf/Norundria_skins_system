// Konto (klucz i nick), stan programu, kontrola repozytorium, kopia zapasowa i historia wysyłek.
import { get, postJson } from "./api.js";
import { accountForm } from "./setup.js";
import { h, toast, webUrl } from "./ui.js";

const list = (paths) => h("ul", {}, paths.map((path) => h("li", {}, path)));

export async function toolsView(root, status, refreshStatus) {
  const { rows } = await get("/api/history");
  const link = (value) => (webUrl(value) ? h("a", { href: value, target: "_blank", rel: "noopener noreferrer" }, value) : value);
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
        h("dt", {}, "Rodzaj linków"), h("dd", {}, status.link_style),
        h("dt", {}, "Wersja"), h("dd", {}, status.version)),
      h("div", { class: "actions" },
        h("button", { type: "button", onclick: check }, "Sprawdź repozytorium"),
        h("button", { type: "button", onclick: backup }, "Pobierz kopię zapasową")),
      output),
    h("h2", {}, "Historia wysyłek"),
    rows.length
      ? h("table", {},
          h("thead", {}, h("tr", {}, ["Data", "Nazwa", "Folder", "Link", "Źródło", "Uwagi"].map((title) => h("th", {}, title)))),
          h("tbody", {}, rows.map((row) => h("tr", {},
            h("td", {}, row.data), h("td", {}, row.nazwa), h("td", {}, row.folder),
            h("td", {}, link(row.link)), h("td", {}, link(row.zrodlo)), h("td", {}, row.uwagi)))))
      : h("p", { class: "muted" }, "Na tym komputerze nie wysłano jeszcze żadnego skina."));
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
