// Zakładka „Pancerze”: postać z miejscami na pancerz, lista przedmiotów do wybranego miejsca, a na dole liczby do gry, waga i cena.
// Zestawy są wspólne: zapisują się w repozytorium skinów i widzi je każdy. Zmienia je autor, a inni robią własne kopie.
// Szablony (Armoury.templates) są w programie i nikt ich nie zmienia: otwiera się je i kopiuje tak jak cudze zestawy.
import { get, postJson } from "./api.js";
import {
  Armoury, FORTRESS, NAME_LIMIT, SLOTS, ZONES, coins, copyName, exact, fingerprint, kilos, labelCounts, labelsOf, matches, put, sidesOf,
  strengthened, takeOff, whole,
} from "./armour-set.js";
import { History } from "./chat-text.js";
import { afterClick, copyText, formatDate, h, toast } from "./ui.js";

const DRAFT = "norundria:pancerz"; // otwarty zestaw razem z niezapisanymi zmianami przetrwa odświeżenie strony
const COVERS = { head: "głowa", torso: "tors", arms: "ręce", legs: "nogi" };
const NEW = { id: "", version: 0, name: "", labels: [], author: "", mine: true, created_at: "", slots: {} };

let armoury = null;
let build = null; // treść otwartego zestawu: nazwa, etykiety i części (worn i unknown: Armoury.read)
let file = null; // jego ostatni zapis: numer, autor, data (fileOf)
let steps = null; // cofanie: { build, file } po każdej zmianie. Nie przetrwa odświeżenia strony
let builds = null; // zestawy wszystkich osób; null: jeszcze ich nie znamy
let warning = "";
const filter = { text: "", label: "" }; // które z nich pokazuje lista
let place = SLOTS[0].id; // wybrane miejsce na postaci
let both = true; // „Obie strony naraz”: rzeczy na ręce i nogi zakłada się i zdejmuje po obu stronach
let fortress = 0; // „Chodząca twierdza”: o ile procent powiększyć liczby na dole. Nigdzie się nie zapisuje, a otwarty zestaw zaczyna bez niej
let busy = false; // trwa zapis albo usuwanie
let writes = 0; // ile razy ta strona coś zapisała albo usunęła
let screen = { paint() {}, list() {} }; // widok, który jest teraz na stronie

const slotsOf = ({ unknown, worn }) => ({ ...unknown, ...worn }); // wszystkie części, tak jak w pliku
const looks = (one) => fingerprint(one.name, one.slots ?? slotsOf(one), one.labels); // otwarty zestaw albo zapisany
const contentOf = ({ name, labels, slots }) => ({ name, labels, ...armoury.read(slots) });
/** saved: jak zestaw wyglądał przy tym zapisie. Kroki cofania mają ten sam obiekt, więc po „Zapisz” wszystkie znają nową wersję. */
const fileOf = ({ id, version, author, mine, created_at, ...stored }) => ({ id, version, author, mine, created_at, saved: looks(stored) });
const changed = () => looks(build) !== file.saved;
const mayLeave = () => !changed()
  || window.confirm(build.name.trim() ? `Zmiany w zestawie „${build.name.trim()}” nie są zapisane. Porzucić je?` : "Ten zestaw nie jest zapisany. Porzucić go?");

function restore() {
  try {
    const draft = JSON.parse(localStorage.getItem(DRAFT));
    const stored = { ...NEW, ...draft.build, slots: slotsOf(draft.build) };
    build = contentOf(stored);
    file = { ...fileOf(stored), saved: draft.saved };
    both = draft.both ?? true;
  } catch { // nic nie zapamiętano
    build = contentOf(NEW);
    file = fileOf(NEW);
  }
  steps = new History({ build, file });
}

function update(change) {
  build = { ...build, ...change };
  try {
    localStorage.setItem(DRAFT, JSON.stringify({ build: { ...file, ...build }, saved: file.saved, both }));
  } catch { /* brak miejsca: zestaw zostaje do zamknięcia karty */ }
  screen.paint();
}

/** Zmiana zrobiona przez użytkownika, więc da się ją cofnąć. Zmiany z tym samym group (np. litery nazwy) cofają się razem. */
function edit(change, group = null) {
  const next = { ...build, ...change };
  if (looks(next) !== looks(build)) steps.record({ build: next, file }, group);
  update(change);
}

function move(back) {
  if (!(back ? steps.undo() : steps.redo())) return;
  ({ build, file } = steps.state); // cofnięte „Klonuj” wraca do oryginału
  update({});
}

/** Otwiera zapisany zestaw albo nowy (NEW). Cofanie zaczyna się od nowa. */
function open(stored) {
  build = contentOf(stored);
  file = fileOf(stored);
  steps = new History({ build, file });
  fortress = 0;
  update({});
}

async function loadBuilds() {
  const before = writes;
  const answer = await get("/api/armour");
  await afterClick();
  if (writes !== before) return loadBuilds(); // lista sprzed zapisu, który skończył się w międzyczasie
  ({ builds, warning } = answer);
  const newest = builds.find(({ id }) => id === file.id);
  if (newest?.version > file.version && !changed()) open(newest); // zapisany na innym komputerze
  else if (newest?.version === file.version) Object.assign(file, fileOf(newest)); // ten sam zapis, a „mine” w szkicu z przeglądarki mogło być stare
  screen.list();
  return undefined;
}

/** Zapis albo usunięcie: w tym czasie nie da się przejść do innego zestawu. */
async function send(action) {
  busy = true;
  screen.paint();
  try {
    await action();
  } catch (error) {
    toast(error.message, true);
    if (error.status === 404 || error.status === 409) await loadBuilds().catch(() => {}); // ktoś był szybszy
  } finally {
    busy = false;
    screen.paint();
  }
}

const save = () => send(async () => {
  const sent = { build, file };
  const { name, labels } = build;
  const { id, version } = file;
  const { build: stored } = await postJson("/api/armour/save", { name, labels, slots: slotsOf(build), ...(id ? { id, version } : {}) });
  await afterClick();
  writes++;
  builds = [...(builds ?? []).filter((other) => other.id !== stored.id), stored];
  if (!matches(stored, filter)) Object.assign(filter, { text: "", label: "" }); // zapisany zestaw ma być widoczny na liście
  Object.assign(sent.file, fileOf(stored));
  if (looks(build) === looks(sent.build)) { // jeśli ktoś zmienił coś jeszcze w trakcie zapisu, zostaje to jako niezapisana zmiana
    build = contentOf(stored); // np. nazwa bez podwójnych spacji
    steps.state = { build, file };
  }
  update({});
  screen.list();
  toast(`Zapisano „${stored.name}”. Widzą go wszyscy.`);
});

const remove = (stored) => window.confirm(`Usunąć zestaw „${stored.name}”? Zniknie z listy u wszystkich.`) && send(async () => {
  await postJson("/api/armour/remove", { id: stored.id, version: stored.version });
  await afterClick();
  writes++;
  builds = builds.filter((other) => other.id !== stored.id);
  screen.list();
  if (file.id === stored.id) open(NEW);
  toast("Zestaw usunięty");
});

export async function armourView(root) {
  armoury ??= new Armoury(await get("/static/armour.json"));
  if (!build) restore();

  // ---------------------------------------------------------------- zestawy

  const listed = h("div", { class: "listed" });
  const search = h("input", {
    type: "search", placeholder: "Szukaj zestawu", "aria-label": "Szukaj zestawu",
    oninput: () => { filter.text = search.value; screen.list(); },
  });
  const tags = h("div", { class: "chips" });
  const fresh = h("button", { type: "button", onclick: () => mayLeave() && open(NEW) }, "Nowy zestaw");

  function showList() {
    const known = labelCounts(builds ?? []);
    if (!known.some(({ key }) => key === filter.label)) filter.label = ""; // zniknął ostatni zestaw z tą etykietą
    if (search.value !== filter.text) search.value = filter.text;
    tags.hidden = !known.length;
    tags.replaceChildren(...known.map(({ key, label, count }) => h("button", {
      type: "button", class: key === filter.label ? "active" : "", "aria-pressed": String(key === filter.label),
      onclick: () => { filter.label = key === filter.label ? "" : key; screen.list(); },
    }, label, h("span", { class: "count" }, String(count)))));

    const byName = (one, other) => one.localeCompare(other, "pl");
    const found = (builds ?? []).filter((each) => matches(each, filter)).sort((one, other) => byName(one.name, other.name));
    const people = new Map();
    for (const each of found.filter(({ mine }) => !mine)) {
      const person = each.author || "Bez autora";
      people.set(person, [...(people.get(person) ?? []), each]);
    }
    const groups = [
      ["Twoje", found.filter(({ mine }) => mine)],
      ["Szablony", armoury.templates.filter((each) => matches(each, filter))], // w kolejności z pliku: od najlżejszego
      ...[...people].sort(([one], [other]) => byName(one, other)),
    ].filter(([, group]) => group.length);
    listed.replaceChildren(
      ...(warning ? [h("p", { class: "warn" }, warning)] : []),
      ...(builds ? [] : [h("p", { class: "muted" }, "Wczytuję zestawy…")]),
      ...(builds && !groups.length ? [h("p", { class: "muted" }, "Żaden zestaw nie pasuje.")] : []),
      ...groups.map(([title, group]) => h("section", {}, h("h3", {}, title),
        h("ul", {}, group.map((each) => h("li", { "data-build": each.id },
          h("button", { type: "button", class: "open", title: each.created_at && `Zapisany ${formatDate(each.created_at)}`, onclick: () => mayLeave() && open(each) },
            each.name, each.labels.length > 0 && h("span", { class: "tags" }, each.labels.join(", "))),
          each.mine && h("button", { type: "button", class: "remove", title: "Usuń", "aria-label": `Usuń zestaw ${each.name}`, onclick: () => remove(each) }, "×")))))),
    );
  }

  // ---------------------------------------------------------------- nazwa, etykiety i zapis

  const onEnter = (event) => { if (event.key === "Enter") saveButton.click(); };
  const name = h("input", {
    type: "text", maxLength: NAME_LIMIT, placeholder: "Nazwa zestawu, np. Straż bramy", "aria-label": "Nazwa zestawu",
    oninput: () => edit({ name: name.value }, `name ${file.version}`), onkeydown: onEnter,
  });
  const labels = h("input", {
    type: "text", class: "labels", placeholder: "Etykiety, po przecinku", "aria-label": "Etykiety, po przecinku",
    oninput: () => edit({ labels: labelsOf(labels.value) }, `labels ${file.version}`), onkeydown: onEnter,
    onchange: () => { labels.value = build.labels.join(", "); }, // widać je tak, jak się zapiszą
  });
  const saveButton = h("button", { type: "button", class: "primary", onclick: save }, "Zapisz");
  const cloneButton = h("button", { type: "button", onclick: clone, title: "Osobna kopia, którą możesz zmienić i zapisać" }, "Klonuj");
  const undoButton = h("button", { type: "button", onclick: () => move(true), title: "Cofa ostatnią zmianę (Ctrl+Z). Ctrl+Y ją przywraca" }, "↶ Cofnij");
  const state = h("p", { class: "muted state" });
  const strangeNames = h("span");
  const strange = h("p", { class: "warn" }, "Tych części program nie liczy, bo w cenniku nie ma ich albo ich miejsca: ", strangeNames,
    ". Jeśli zestaw powstał w nowszej wersji programu, zaktualizuj swoją. ",
    h("button", { type: "button", class: "link inline", onclick: () => edit({ unknown: {} }) }, "Usuń je z zestawu"));

  function clone() {
    file = fileOf(NEW);
    edit({ name: copyName(build.name.trim(), (builds ?? []).map((each) => each.name)) });
    name.select();
  }

  function onKey(event) {
    const key = event.key.toLowerCase();
    if (!(event.ctrlKey || event.metaKey) || event.altKey || !["z", "y"].includes(key)) return;
    if (event.target.closest?.("input:not([type=checkbox])")) return; // w polach tekstowych cofa sama przeglądarka
    event.preventDefault();
    move(key === "z" && !event.shiftKey);
  }

  // Starsze wersje: daty zapisów, a kliknięta pokazuje się na postaci jak każda inna zmiana (do zapisania albo cofnięcia).
  let versions = null; // { id, version, list }: wersje zestawu o tym id, wczytane, gdy jego najnowszą była version
  const older = h("button", { type: "button", class: "link inline", onclick: toggleVersions });
  const dates = h("div", { class: "chips versions" });
  const listsVersions = () => versions?.id === file.id && versions.version === file.version;

  async function toggleVersions() {
    if (listsVersions()) {
      versions = null;
      return paint();
    }
    const { id, version } = file;
    older.disabled = true;
    try {
      const { versions: list } = await get(`/api/armour/${id}`);
      versions = { id, version, list };
      dates.replaceChildren(...list.map((each, i) => h("button", {
        type: "button", title: `${each.name}: ${lineOf(contentOf(each).worn)}`,
        onclick: () => edit(contentOf(each)),
      }, `${formatDate(each.created_at) || `wersja ${each.version}`}${i ? "" : " (najnowsza)"}`)));
    } catch (error) {
      toast(error.message, true);
      if (error.status === 404) await loadBuilds().catch(() => {}); // ktoś go właśnie usunął
    } finally {
      older.disabled = false;
    }
    return paint();
  }

  function describe() {
    if (busy) return "Zapisuję…";
    if (!file.mine) {
      const whose = armoury.templates.some(({ id }) => id === file.id) ? "To szablon." : `Zestaw osoby „${file.author}”.`;
      return `${whose} Zmiany zapiszesz we własnej kopii: kliknij „Klonuj”.`;
    }
    if (file.id && !changed()) return `Zapisany ${formatDate(file.created_at)}.`;
    if (listsVersions() && versions.list.some((each) => looks(each) === looks(build))) return "To starsza wersja. Kliknij „Zapisz”, żeby do niej wrócić.";
    if (!Object.keys(slotsOf(build)).length) return "Kliknij miejsce na postaci i wybierz przedmiot z listy.";
    if (!build.name.trim()) return "Podaj nazwę, żeby zapisać zestaw.";
    return file.id ? "Masz niezapisane zmiany." : "Ten zestaw nie jest jeszcze zapisany.";
  }

  // ---------------------------------------------------------------- postać

  const regraded = (step) => ({ worn: armoury.regrade(build.worn, step), unknown: armoury.regrade(build.unknown, step) });
  const better = h("button", { type: "button", title: "Podnosi jakość każdej części o jeden stopień", onclick: () => edit(regraded(1)) }, "▲ Wyższa");
  const worse = h("button", { type: "button", title: "Obniża jakość każdej części o jeden stopień", onclick: () => edit(regraded(-1)) }, "▼ Niższa");
  const tiles = new Map(); // miejsce → jego przycisk i napisy
  const doll = h("div", { class: "doll" }, h("div", { class: "whole" }, h("h3", {}, "Jakość zestawu"), better, worse), SLOTS.map((slot) => {
    const [item, quality, price] = ["worn", "quality", "price"].map((name) => h("span", { class: name }));
    const button = h("button", { type: "button", class: "slot", style: `grid-area: ${slot.id}`, onclick: () => choose(slot.id) },
      h("span", { class: "place" }, slot.name, price), item, quality);
    tiles.set(slot.id, { slot, button, item, quality, price });
    return button;
  }));

  function choose(id) {
    place = id;
    showChoices();
    screen.paint();
    const columns = getComputedStyle(layout).gridTemplateColumns.split(" ").length;
    if (columns !== 1) return;
    // Wąskie okno: lista jest pod postacią. Przyklejony pasek u góry ma tam czasem kilka rzędów, więc go mierzymy.
    choices.style.scrollMarginTop = `${document.querySelector(".top").offsetHeight + 16}px`;
    choices.scrollIntoView({ behavior: "smooth", block: "start" });
  }

  // ---------------------------------------------------------------- przedmioty do wybranego miejsca

  const choices = h("section", { class: "panel choices" });
  const undress = h("button", { type: "button", onclick: () => wear(takeOff(build.worn, place, both)) }, "Zdejmij");
  const bothBox = h("input", { type: "checkbox", onchange: () => { both = bothBox.checked; update({}); } });
  const bothRow = h("label", { class: "check" }, bothBox, "Obie strony naraz");
  let grades = []; // przyciski z jakością na liście

  function wear(worn) { // znika też nieznana część z miejsca, które właśnie się zmieniło
    const touched = sidesOf(place, both);
    const unknown = Object.entries(build.unknown).filter(([id]) => !worn[id] && !touched.includes(id));
    edit({ worn, unknown: Object.fromEntries(unknown) });
  }

  function showChoices() {
    const slot = SLOTS.find(({ id }) => id === place);
    grades = [];
    const rows = armoury.choices(place).map((item) => h("div", { class: "item" },
      h("h3", {}, item.name, item.covers.join() !== slot.zone
        && h("span", { class: "muted" }, `chroni: ${item.covers.map((zone) => COVERS[zone]).join(", ")}`)),
      h("div", { class: "grades" }, armoury.qualities.map((quality) => {
        const piece = { item: item.id, quality: quality.id };
        const values = armoury.values(piece);
        const [points, price] = [exact(values.points), coins(values.price)];
        const button = h("button", {
          type: "button", "data-quality": quality.id, "aria-label": `${item.name}, ${quality.name}: ${points}, ${price}`,
          onclick: () => wear(put(build.worn, place, piece, both)),
        }, points.split("/").flatMap((value, i) => (i ? ["/", h("wbr"), value] : [value])), // w wąskiej kolumnie łamie się po „/”
        h("span", { class: "price" }, price));
        grades.push({ button, ...piece });
        return button;
      }))));
    choices.replaceChildren(
      h("div", { class: "title" }, h("h2", {}, slot.name), undress), h("p", { class: "muted" }, slot.id === "trousers" && "Jedna rzecz na obie nogi. ",
        "Na przyciskach są punkty cięte/kolne/obuchowe, a pod nimi cena w arjonach (₳)."), bothRow,
      h("div", { class: "grades names", "aria-hidden": "true" }, armoury.qualities.map(({ id, name: label }) => h("span", { "data-quality": id }, label))),
      ...rows);
    bothRow.hidden = !slot.side;
    choices.scrollTop = 0;
  }

  // ---------------------------------------------------------------- liczby do gry

  const zones = ZONES.map(([, label]) => h("span", { class: "zone", "data-label": label }));
  const lineOf = (worn, percent = 0) => armoury.totals(worn).map((points) => whole(strengthened(points, percent))).join(" ");
  const levels = FORTRESS.map((percent, level) => h("button", {
    type: "button", "aria-label": `Poziom ${level}: +${percent}%`, onclick: () => { fortress = percent; screen.paint(); },
  }, String(level)));
  const tower = h("div", {
    class: "zone fortress", role: "group", "aria-label": "Chodząca twierdza", "data-label": "Chodząca twierdza",
    title: "Specjalizacja: każdy poziom dodaje 15% do punktów pancerza. Nie zapisuje się w zestawie",
  }, levels);
  const copy = h("button", { type: "button", class: "primary", onclick: async () => {
    const line = lineOf(build.worn, fortress);
    if (await copyText(line)) toast(`Skopiowano: ${line}`);
    else window.prompt("Skopiuj liczby (Ctrl+C):", line);
  } }, "Kopiuj");
  const weight = h("span", { class: "zone", "data-label": "Waga" });
  const cost = h("span", { class: "zone", "data-label": "Cena" });
  const numbers = h("div", { class: "panel numbers" }, h("p", { class: "line" }, zones.flatMap((zone, i) => (i ? [" ", zone] : [zone]))), tower, copy,
    h("p", { class: "sums", title: "Waga i cena wszystkich części zestawu razem" }, weight, cost));

  // ---------------------------------------------------------------- całość

  /** Nieznanej części został tylko identyfikator: „spodnie-pikowane” to „Spodnie pikowane”. */
  const nameOf = ({ item }) => armoury.items.get(item)?.name ?? item.replaceAll("-", " ").replace(/^./, (letter) => letter.toUpperCase());

  function paint() {
    if (name.value !== build.name) name.value = build.name;
    if (labelsOf(labels.value).join() !== build.labels.join()) labels.value = build.labels.join(", ");
    const empty = !Object.keys(slotsOf(build)).length;
    saveButton.disabled = busy || !file.mine || empty || !build.name.trim() || !changed();
    cloneButton.disabled = busy || !file.id;
    undoButton.disabled = !steps.canUndo;
    fresh.disabled = busy;
    state.textContent = describe();
    older.hidden = file.version < 2;
    older.textContent = listsVersions() ? "Ukryj starsze wersje" : "Starsze wersje";
    dates.hidden = !listsVersions();
    if (listsVersions()) versions.list.forEach((each, i) => dates.children[i].classList.toggle("active", looks(each) === looks(build)));
    const unknown = new Set(Object.values(build.unknown).map(nameOf));
    strange.hidden = !unknown.size;
    strangeNames.textContent = [...unknown].join(", ");

    for (const row of listed.querySelectorAll("[data-build]")) {
      row.classList.toggle("current", row.dataset.build === file.id);
      for (const button of row.querySelectorAll("button")) button.disabled = busy;
    }

    const same = (step) => fingerprint("", slotsOf(regraded(step))) === fingerprint("", slotsOf(build));
    better.disabled = same(1); // pusty zestaw albo wszystko ma już najwyższą jakość
    worse.disabled = same(-1);
    const touched = sidesOf(place, both);
    for (const { slot, button, item, quality, price } of tiles.values()) {
      const piece = build.worn[slot.id];
      const lost = build.unknown[slot.id];
      item.textContent = piece || lost ? nameOf(piece ?? lost) : "puste";
      quality.textContent = lost ? "nieznana część" : armoury.qualities.find(({ id }) => id === piece?.quality)?.name ?? "";
      price.textContent = piece ? coins(armoury.values(piece).price) : "";
      button.dataset.quality = piece?.quality ?? "";
      button.classList.toggle("empty", !piece);
      button.classList.toggle("also", slot.id !== place && touched.includes(slot.id));
      button.setAttribute("aria-pressed", slot.id === place);
    }

    undress.hidden = !build.worn[place] && !build.unknown[place];
    bothBox.checked = both;
    for (const { button, item, quality } of grades) {
      button.setAttribute("aria-pressed", build.worn[place]?.item === item && build.worn[place].quality === quality);
    }

    armoury.totals(build.worn).forEach((points, i) => { // pod spodem jest dokładna suma części, bez specjalizacji
      zones[i].textContent = whole(strengthened(points, fortress));
      zones[i].dataset.exact = exact(points) === zones[i].textContent ? "" : exact(points);
    });
    levels.forEach((button, level) => button.setAttribute("aria-pressed", FORTRESS[level] === fortress));
    tower.dataset.exact = fortress ? `+${fortress}%` : "";
    const sums = armoury.sums(build.worn);
    weight.textContent = kilos(sums.weight);
    cost.textContent = coins(sums.price);
  }

  const layout = h("div", { class: "armour" },
    h("section", { class: "panel builds" }, h("div", { class: "find" }, h("div", { class: "title" }, h("h2", {}, "Zestawy"), fresh), search), tags, listed,
      h("p", { class: "muted" }, "Zestawy są wspólne: widzą je wszyscy, tak jak skiny.")),
    h("section", { class: "panel model" },
      h("div", { class: "row head" }, name, labels, h("div", { class: "row" }, saveButton, cloneButton, undoButton)),
      h("div", { class: "row about" }, state, older), dates, strange, doll),
    choices, numbers);
  screen = { paint, list: () => { showList(); paint(); } };
  showChoices();
  screen.list();
  root.replaceChildren(layout);
  loadBuilds().catch((error) => { // bez listy zestawów liczenie i tak działa
    builds ??= [];
    warning = error.message;
    screen.list();
  });
  document.addEventListener("keydown", onKey);
  return () => document.removeEventListener("keydown", onKey);
}
