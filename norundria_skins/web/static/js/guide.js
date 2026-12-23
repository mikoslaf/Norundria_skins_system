// Zakładka „Poradnik”: najważniejsze na górze, a pod spodem działy i tematy, które się rozwijają.
// Adres #/help/<temat> od razu otwiera i pokazuje ten temat. Treść jest w guide-text.js.
// Dział z polem only widać tylko wtedy, gdy ta część programu jest włączona (np. „Sesje”).
import { ESSENTIALS, inlineParts, visibleGroups } from "./guide-text.js";
import { h } from "./ui.js";

const TAGS = { strong: "strong", key: "kbd", code: "code" };

function inline(text) {
  return inlineParts(text).map((part) => {
    if (part.type === "text") return part.text;
    if (part.type === "link") return h("a", { href: part.href }, part.text);
    return h(TAGS[part.type], {}, part.text);
  });
}

function block(item) {
  if (typeof item === "string") return h("p", {}, inline(item));
  if (item.steps) return h("ol", {}, item.steps.map((step) => h("li", {}, inline(step))));
  if (item.list) return h("ul", {}, item.list.map((entry) => h("li", {}, inline(entry))));
  if (item.pairs) return h("dl", { class: "pairs" }, item.pairs.flatMap(([term, text]) => [h("dt", {}, inline(term)), h("dd", {}, inline(text))]));
  return h("p", { class: "note" }, inline(item.note));
}

const body = (items) => h("div", { class: "body" }, items.map(block));

export function guideView(root, wanted = "", status = {}) {
  const groups = visibleGroups(status).map((group) => h("details", { class: "panel group", id: group.id },
    h("summary", {}, h("span", { class: "title" }, group.title), h("span", { class: "hint" }, group.hint)),
    group.topics
      ? h("div", { class: "topics" }, group.topics.map((topic) => h("details", { class: "topic", id: topic.id },
        h("summary", {}, topic.title), body(topic.body))))
      : body(group.body)));
  const all = () => [...root.querySelectorAll("details")];
  const expand = h("button", { type: "button", class: "link", onclick: () => all().forEach((item) => { item.open = true; }) }, "Rozwiń wszystko");
  const collapse = h("button", { type: "button", class: "link", onclick: () => all().forEach((item) => { item.open = false; }) }, "Zwiń wszystko");

  root.replaceChildren(h("div", { class: "guide" },
    h("h1", {}, "Poradnik"),
    h("p", { class: "muted lead" }, inline("Krótko o tym, jak korzystać z programu. Kliknij dział, żeby go rozwinąć. "
      + "Szukasz konkretnego słowa? Naciśnij [[Ctrl+F]]: przeglądarka sama rozwinie temat, w którym je znajdzie.")),
    h("section", { class: "panel essentials" }, h("h2", {}, "Najważniejsze"), h("ul", {}, ESSENTIALS.map((line) => h("li", {}, inline(line))))),
    h("div", { class: "row controls" }, expand, h("span", { class: "muted" }, "·"), collapse),
    ...groups));

  const target = wanted && root.querySelector(`details#${CSS.escape(wanted)}`);
  if (target) {
    for (let item = target; item; item = item.parentElement?.closest("details")) item.open = true;
    requestAnimationFrame(() => target.scrollIntoView({ block: "start" }));
  }
}
