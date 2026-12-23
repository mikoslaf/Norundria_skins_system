// Zapis rozmowy obok raportu. Kliknięta linia rozwija przyciski, którymi raport można od niej zacząć albo na niej
// skończyć, a przy dłuższej przerwie sesję można rozdzielić na dwie.
import { beforePause, conversationRows, cutChoices, speechParts } from "./session-text.js";
import { h } from "./ui.js";

const TAGS = { fight: "walka", item: "przedmioty", points: "punkty" };

const speech = (text) => speechParts(text).map((part) => (part.action ? h("em", {}, `*${part.text}*`) : part.text));

function content(line) {
  const who = line.who && h("b", { class: `who ${line.side}` }, line.who);
  if (line.kind === "say") {
    return [who, " ", line.how && h("span", { class: "how" }, `(${line.how}) `),
      line.unclear ? h("em", { class: "muted" }, `*${line.text}*`) : speech(line.text)];
  }
  if (line.kind === "me") return [h("em", {}, "* ", who, " ", line.text)];
  if (line.kind === "do") return [h("em", {}, line.text), who && [" ", h("span", { class: "how" }, "(", who, ")")]];
  if (line.kind === "nar") return [line.how && h("span", { class: "how" }, `(${line.how}) `), line.text];
  return [h("span", { class: "tag" }, TAGS[line.kind]), " ", line.text];
}

/** { element, show(linie, czy można dzielić) }. onStart(at), onEnd(at) i onSplit(at) dostają czas linii. */
export function conversation({ onStart, onEnd, onSplit }) {
  const list = h("div", { class: "lines", tabIndex: 0, role: "region", "aria-label": "Zapis rozmowy", onclick: pick });
  let lines = [];
  let shown = "";
  let editable = false;
  let chosen = null; // { row, tools }

  function release() {
    chosen?.tools.remove();
    chosen?.row.classList.remove("chosen");
    chosen = null;
  }

  function pick(event) {
    if (!editable || event.target.closest("button") || String(window.getSelection())) return; // zaznaczanie tekstu
    const row = event.target.closest("[data-index]");
    const same = !row || row === chosen?.row;
    release();
    if (same) return;
    const index = Number(row.dataset.index);
    const can = cutChoices(lines, index);
    if (!can.start && !can.end) return;
    const tools = h("div", { class: "cut" },
      can.start && h("button", { type: "button", onclick: () => onStart(lines[index].at) }, "Zacznij raport od tej linii"),
      can.end && h("button", { type: "button", onclick: () => onEnd(lines[index].at) }, "Zakończ raport na tej linii"));
    row.classList.add("chosen");
    row.after(tools);
    tools.scrollIntoView({ block: "nearest" }); // pod ostatnią widoczną linią byłyby poza okienkiem
    chosen = { row, tools };
  }

  function rowNode(row) {
    if (row.day) return h("div", { class: "day" }, row.day);
    const { line, index, time } = row;
    if (line.kind === "pause") {
      const at = editable && beforePause(lines, index);
      return h("div", { class: "pause" }, h("span", {}, line.text), at && h("button", { type: "button", onclick: () => onSplit(at) },
        "Rozdziel tutaj na dwie sesje"));
    }
    return h("div", { class: `line ${line.kind}`, "data-index": index },
      h("time", {}, time), h("p", {}, content(line).flat(Infinity).filter(Boolean)));
  }

  return {
    element: list,
    show(fresh, canCut) {
      const now = JSON.stringify(fresh);
      if (now === shown) return; // te same linie: rozwinięta zostaje rozwinięta
      shown = now;
      const place = list.scrollTop;
      lines = fresh;
      editable = canCut;
      chosen = null;
      list.replaceChildren(...conversationRows(lines).map(rowNode));
      list.scrollTop = place; // np. po zmianie imienia rozmowa zostaje w tym samym miejscu
    },
  };
}
