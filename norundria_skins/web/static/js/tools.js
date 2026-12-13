// Stan programu, kontrola repozytorium, kopia zapasowa i historia wysyłek.
import { get, postJson } from "./api.js";
import { h, webUrl } from "./ui.js";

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
    h("div", { class: "panel" },
      h("dl", {},
        h("dt", {}, "Repozytorium"), h("dd", {}, status.repo),
        h("dt", {}, "Klucz"), h("dd", {}, status.key),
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
