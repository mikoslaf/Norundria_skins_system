// Kolory frakcji: nazwane kolory (np. „Granat straży”), żeby różne NPC jednej frakcji miały ten sam odcień.
// Zapisuje je program (data/kolory_frakcji.json), więc przetrwają aktualizację i zmianę przeglądarki.
import { get, postJson } from "./api.js";
import { h, toast } from "./ui.js";

export const MAX_COLOURS = 60;
export const MAX_NAME = 40;

const sameName = (first, second) => first.trim().toLocaleLowerCase("pl") === second.trim().toLocaleLowerCase("pl");

/** Lista z dodanym kolorem: ta sama nazwa (bez względu na wielkość liter) zmienia kolor w miejscu. */
export function withColour(colours, name, hex) {
  const entry = { name: name.trim().slice(0, MAX_NAME), hex: hex.toLowerCase() };
  const at = colours.findIndex((colour) => sameName(colour.name, entry.name));
  return at < 0 ? [...colours, entry] : colours.map((colour, index) => (index === at ? entry : colour));
}

export const withoutColour = (colours, name) => colours.filter((colour) => !sameName(colour.name, name));

/** Kolory frakcji wspólne dla wszystkich miejsc edytora; po każdej zmianie odświeża widoki. */
export class FactionStore {
  constructor(colours = [], failed = false) {
    this.colours = colours;
    this.failed = failed; // nie udało się wczytać: lepiej nic nie zapisywać, żeby nie skasować listy
    this.views = new Set();
  }

  static async load() {
    try {
      return new FactionStore((await get("/api/colours")).colours);
    } catch {
      return new FactionStore([], true);
    }
  }

  async replace(next) {
    this.colours = (await postJson("/api/colours", { colours: next })).colours;
    this.failed = false;
    this.views.forEach((render) => render());
  }
}

/** Kolory frakcji jako przyciski oraz zapisywanie obecnego koloru pod nazwą.
 *  current() — obecny kolor (#rrggbb), pick(hex) — wybór koloru. */
export function factionView(store, { current, pick }) {
  const list = h("div", { class: "factions-list" });
  const nameInput = h("input", { maxLength: MAX_NAME, placeholder: "Nazwa, np. Granat straży", "aria-label": "Nazwa koloru frakcji" });
  const preview = h("span", { class: "dot" });
  const form = h("form", { class: "faction-form", hidden: true, onsubmit: save },
    preview, nameInput, h("button", { type: "submit" }, "Zapisz"),
    h("button", { type: "button", onclick: () => { form.hidden = true; } }, "Anuluj"));
  const addButton = h("button", {
    type: "button", class: "link",
    title: "Zapisz wybrany kolor pod nazwą, żeby użyć go przy innych NPC tej frakcji",
    onclick: () => {
      form.hidden = false;
      preview.style.background = current();
      nameInput.focus();
    },
  }, "+ Zapisz obecny kolor");
  const element = h("div", { class: "factions" }, list, addButton, form);

  function render() {
    list.replaceChildren(...(store.colours.length ? store.colours.map(({ name, hex }) => h("span", { class: "faction" },
      h("button", { type: "button", class: "pick", title: `${name} (${hex})`, onclick: () => pick(hex) },
        h("span", { class: "dot", style: `background:${hex}` }), name),
      h("button", {
        type: "button", class: "remove", title: "Usuń ten kolor frakcji", "aria-label": `Usuń kolor frakcji ${name}`,
        onclick: () => remove(name),
      }, "×"))) : [h("span", { class: "muted" }, store.failed ? "Nie udało się wczytać kolorów frakcji." : "Brak zapisanych kolorów.")]));
  }

  async function change(next, message) {
    try {
      await store.replace(next);
      toast(message);
      return true;
    } catch (error) {
      toast(error.message, true);
      return false;
    }
  }

  async function save(event) {
    event.preventDefault();
    const name = nameInput.value.trim();
    if (!name) return nameInput.focus();
    if (store.failed) return toast("Kolory frakcji się nie wczytały. Odśwież stronę, zanim dodasz nowy.", true);
    const replaced = store.colours.some((colour) => sameName(colour.name, name));
    if (!replaced && store.colours.length >= MAX_COLOURS) {
      return toast(`Można zapisać najwyżej ${MAX_COLOURS} kolorów frakcji. Usuń któryś, żeby dodać nowy.`, true);
    }
    const hex = current();
    if (await change(withColour(store.colours, name, hex),
      replaced ? `Zmieniono kolor frakcji „${name}”.` : `Zapisano kolor frakcji „${name}”.`)) {
      nameInput.value = "";
      form.hidden = true;
    }
  }

  async function remove(name) {
    if (!window.confirm(`Usunąć kolor frakcji „${name}”?`)) return;
    await change(withoutColour(store.colours, name), `Usunięto kolor frakcji „${name}”.`);
  }

  store.views.add(render);
  render();
  return { element, dispose: () => store.views.delete(render) };
}
