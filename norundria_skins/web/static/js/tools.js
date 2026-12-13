// Stan programu i historia wysyłek.
import { get } from "./api.js";
import { h, webUrl } from "./ui.js";

export async function toolsView(root, _param, status) {
  const { rows } = await get("/api/history");
  const link = (value) => (webUrl(value) ? h("a", { href: value, target: "_blank", rel: "noopener noreferrer" }, value) : value);

  root.replaceChildren(
    h("h1", {}, "Narzędzia"),
    h("div", { class: "panel" },
      h("dl", {},
        h("dt", {}, "Repozytorium"), h("dd", {}, status.repo),
        h("dt", {}, "Klucz"), h("dd", {}, status.key),
        h("dt", {}, "Domyślny folder"), h("dd", {}, status.folder),
        h("dt", {}, "Rodzaj linków"), h("dd", {}, status.link_style),
        h("dt", {}, "Wersja"), h("dd", {}, status.version))),
    h("h2", {}, "Historia wysyłek"),
    rows.length
      ? h("table", {},
          h("thead", {}, h("tr", {}, ["Data", "Nazwa", "Folder", "Link", "Źródło", "Uwagi"].map((title) => h("th", {}, title)))),
          h("tbody", {}, rows.map((row) => h("tr", {},
            h("td", {}, row.data), h("td", {}, row.nazwa), h("td", {}, row.folder),
            h("td", {}, link(row.link)), h("td", {}, link(row.zrodlo)), h("td", {}, row.uwagi)))))
      : h("p", { class: "muted" }, "Na tym komputerze nie wysłano jeszcze żadnego skina."));
}
