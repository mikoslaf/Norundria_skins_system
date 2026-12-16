// Narzędzie „Przebarwianie” w edytorze: panel, klikanie kolorów, pędzel i podgląd. Liczenie kolorów: recolor.js.
// Do chwili „Zastosuj” wszystko jest tylko podglądem; zastosowanie to jeden krok cofania (Ctrl+Z).
import { factionView } from "./factions.js";
import { Stroke, alphaOf, brush, fromHex, line, rgba, toHex } from "./paint.js";
import {
  MaskStroke, NEUTRAL, affectedFlags, anchorOf, applyRecolour, chosenColours, collapsedShare, colourGroups, isNeutral,
  recolourMap, sample, scopeFlags, stripColours,
} from "./recolor.js";
import { h, plural, toast } from "./ui.js";

const GROUPS_SHOWN = 8;
const STRIP = 12; // próbek w wierszu grupy
const CHOSEN_SHOWN = 30;
const COLLAPSE_WARNING = 0.1; // od tej części pikseli zlanych w czerń albo biel panel ostrzega
const DARK = rgba(8, 9, 12, 180); // przyciemnienie tego, co się nie zmieni
const BRUSHED = rgba(99, 196, 111, 120); // miejsca pomalowane pędzlem przebarwiania
const ORDER = ["groups", "chosen", "mapping", "preview"];
const SLIDERS = [
  ["hue", "Odcień", -180, 180, (value) => `${value > 0 ? "+" : ""}${value}°`],
  ["saturation", "Nasycenie", -100, 100, (value) => `${value > 0 ? "+" : ""}${value}%`],
  ["lightness", "Jasność", -50, 50, (value) => `${value > 0 ? "+" : ""}${value}`],
  ["contrast", "Kontrast", 50, 200, (value) => `${value}%`],
];
const HINTS = {
  pick: "Klik: zaznacz kolor razem z jego odcieniami · klik w zaznaczony: ten odcień dostanie dokładnie nowy kolor · "
    + "Shift+klik: odznacz jeden kolor · przytrzymany Ctrl: pipeta (nowy kolor ze skina).",
  brush: "Maluj tam, gdzie kolor ma się zmienić; poza pomalowanym miejscem nic się nie zmieni · "
    + "Shift: zmazywanie · przytrzymany Ctrl: pipeta · Lustro i grubość pędzla ([ i ]) działają.",
};

function paintFlags(canvas, flags, width, height, colour, inverted) {
  canvas.width = width;
  canvas.height = height;
  const image = new ImageData(width, height);
  const pixels = new Uint32Array(image.data.buffer);
  for (let index = 0; index < flags.length; index++) if (Boolean(flags[index]) !== inverted) pixels[index] = colour;
  canvas.getContext("2d").putImageData(image, 0, 0);
}

/**
 * editor: buffer(), layout(), selection (wybór „Maluj tylko”), colour(), setColour(hex), brushSize(), mirrored(),
 * redraw(), refresh() (podgląd 3D), commit(change, area) (zapis do historii), factions (FactionStore).
 */
export function recolorTool(editor) {
  let active = false;
  let mode = "pick";
  let range = 50;
  let seeds = []; // kliknięte kolory; pierwszy (zaznaczony) dostaje nowy kolor
  const excluded = new Set();
  let mask = null; // pomalowane pędzlem miejsca albo null (cały wybrany obszar)
  let adjust = { ...NEUTRAL };
  let targetChosen = false; // nowy kolor wybrano już w tym narzędziu (wtedy pierwszy klik go nie zmienia)
  let quiet = false;
  let showAll = false;
  let hovered = -1;
  let painting = null;

  let scope = null; // piksele w wyborze „Maluj tylko”: z nich liczą się grupy
  let target = null; // tu zmienią się kolory: scope, a z pędzlem tylko pomalowane miejsce
  let info = null;
  let chosen = new Set();
  let anchor;
  let mapping = new Map();
  let collapsed = { dark: 0, light: 0 };
  let changes = 0;
  let previewing = false;
  let shaded = false;
  const need = { groups: true, chosen: true, mapping: true, preview: true };
  let frame = null;
  let timer = null;

  const preview = h("canvas"); // skin po przebarwieniu: płótno i podgląd 3D
  const shade = h("canvas");
  const brushed = h("canvas");
  const highlight = h("canvas"); // grupa pod myszą na liście

  // ---------------------------------------------------------------- panel

  const modeButtons = [["pick", "Wybieraj kolory"], ["brush", "Pędzel"]].map(([id, label]) => h("button", {
    type: "button", "data-mode": id, onclick: () => setMode(id),
  }, label));
  const hint = h("p", { class: "muted hint" });
  const rangeOutput = h("output", {}, String(range));
  const rangeInput = h("input", {
    type: "range", min: 0, max: 100, value: range, title: "Ile podobnych odcieni łączyć w jedną grupę",
    oninput: () => {
      range = Number(rangeInput.value);
      rangeOutput.textContent = String(range);
      invalidate("groups", 120); // w dużym HD liczenie grup chwilę trwa
    },
  });
  const chosenLabel = h("span", { class: "muted" });
  const chosenBox = h("div", { class: "swatches chosen" });
  const clearButton = h("button", { type: "button", class: "link", onclick: clearColours }, "Wyczyść");
  const groupsBox = h("div", { class: "groups" });
  const moreButton = h("button", { type: "button", class: "link", onclick: () => { showAll = !showAll; renderGroups(); } });
  const targetInput = h("input", { type: "color", title: "Nowy kolor", oninput: () => editor.setColour(targetInput.value) });
  const targetLabel = h("span", { class: "muted" });
  const factions = factionView(editor.factions, { current: () => editor.colour(), pick: (hex) => editor.setColour(hex) });
  const sliders = SLIDERS.map(([key, label, min, max, format]) => {
    const output = h("output");
    const input = h("input", {
      type: "range", min, max, value: NEUTRAL[key], "aria-label": label,
      oninput: () => {
        adjust[key] = Number(input.value);
        output.textContent = format(adjust[key]);
        invalidate("mapping");
      },
    });
    return { key, input, output, format, element: h("label", { class: "slider" }, h("span", {}, label), input, output) };
  });
  const colorizeBox = h("input", {
    type: "checkbox", onchange: () => { adjust.colorize = colorizeBox.checked; invalidate("mapping"); },
  });
  const resetButton = h("button", { type: "button", class: "link", onclick: () => { adjust = { ...NEUTRAL }; syncSliders(); invalidate("mapping"); } }, "Wyzeruj");
  const dimBox = h("input", { type: "checkbox", checked: true, onchange: () => editor.redraw() });
  const clearBrushButton = h("button", { type: "button", class: "link", onclick: clearMask }, "Wyczyść pędzel");
  const status = h("p", { class: "status" });
  const warning = h("p", { class: "warning", hidden: true });
  const applyButton = h("button", { type: "button", class: "primary", title: "Enter", onclick: apply }, "Zastosuj");
  const cancelButton = h("button", { type: "button", title: "Esc", onclick: cancel }, "Anuluj");

  const element = h("div", { class: "panel recolor", hidden: true },
    h("div", { class: "row between" }, h("strong", {}, "Przebarwianie"), h("div", { class: "segmented" }, modeButtons)),
    hint,
    h("label", { class: "slider" }, h("span", {}, "Zakres"), rangeInput, rangeOutput),
    h("div", { class: "row between" }, chosenLabel, clearButton),
    chosenBox,
    h("p", { class: "muted label" }, "Grupy kolorów skina"),
    groupsBox, moreButton,
    h("div", { class: "row center target" }, h("span", {}, "Nowy kolor"), targetInput, targetLabel),
    h("p", { class: "muted label" }, "Kolory frakcji"), factions.element,
    h("details", { class: "tune" }, h("summary", {}, "Dopracuj: odcień, nasycenie, jasność, kontrast"),
      sliders.map((slider) => slider.element),
      h("label", { class: "check" }, colorizeBox, " Koloryzuj (jeden odcień dla wszystkich zaznaczonych)"),
      resetButton),
    h("div", { class: "row between" }, h("label", { class: "check" }, dimBox, " Przyciemnij resztę"), clearBrushButton),
    status, warning,
    h("div", { class: "actions" }, applyButton, cancelButton));

  function syncSliders() {
    for (const { key, input, output, format } of sliders) {
      input.value = String(adjust[key]);
      output.textContent = format(adjust[key]);
    }
    colorizeBox.checked = adjust.colorize;
  }

  function setMode(next) {
    mode = next;
    render();
    editor.redraw();
  }

  // ---------------------------------------------------------------- liczenie (leniwie, raz na klatkę)

  function invalidate(level, delay = 0) {
    for (const key of ORDER.slice(ORDER.indexOf(level))) need[key] = true;
    if (!active) return;
    clearTimeout(timer);
    if (delay) timer = setTimeout(schedule, delay);
    else schedule();
  }

  function schedule() {
    frame ??= requestAnimationFrame(() => {
      frame = null;
      update();
    });
  }

  /** Od razu, bez czekania na klatkę (przed kliknięciem i zastosowaniem). */
  function flush() {
    if (frame !== null) cancelAnimationFrame(frame);
    frame = null;
    clearTimeout(timer);
    update();
  }

  function update() {
    const buffer = editor.buffer();
    const layout = editor.layout();
    if (mask && mask.length !== buffer.pixels.length) { // inna rozdzielczość: pędzel nie pasuje
      mask = null;
      need.preview = true;
    }
    if (need.groups) {
      scope = scopeFlags(layout, editor.selection);
      info = colourGroups(buffer, layout, scope, range);
      need.groups = false;
    }
    if (need.chosen) {
      chosen = chosenColours(info, seeds, excluded);
      anchor = anchorOf(info, seeds, chosen);
      need.chosen = false;
    }
    if (need.mapping) {
      mapping = recolourMap(chosen, anchor, fromHex(editor.colour()), adjust, (value) => info.lch.get(value));
      collapsed = collapsedShare(chosen, mapping, info.counts);
      need.mapping = false;
    }
    if (need.preview) {
      target = mask ? scopeFlags(layout, editor.selection, mask) : scope;
      renderPreview(buffer);
      need.preview = false;
    }
    render();
    editor.redraw();
    editor.refresh();
  }

  function renderPreview(buffer) {
    const { width, height } = buffer;
    changes = 0;
    previewing = false;
    if (mapping.size) {
      const result = buffer.clone();
      changes = applyRecolour(result, target, mapping);
      if (changes) {
        preview.width = width;
        preview.height = height;
        preview.getContext("2d").putImageData(new ImageData(result.bytes, width, height), 0, 0);
        previewing = true;
      }
    }
    shaded = chosen.size > 0;
    if (shaded) paintFlags(shade, affectedFlags(buffer, target, chosen), width, height, DARK, true);
    if (mask) paintFlags(brushed, mask, width, height, BRUSHED, false);
  }

  // ---------------------------------------------------------------- widok panelu

  function render() {
    modeButtons.forEach((button) => button.classList.toggle("active", button.dataset.mode === mode));
    hint.textContent = HINTS[mode];
    chosenLabel.textContent = chosen.size ? `Zaznaczone: ${plural(chosen.size, "kolor", "kolory", "kolorów")}` : "Nic nie zaznaczono";
    clearButton.hidden = !seeds.length;
    renderChosen();
    renderGroups();
    targetInput.value = editor.colour();
    targetLabel.textContent = editor.colour();
    clearBrushButton.hidden = !mask;
    applyButton.disabled = !changes;
    cancelButton.disabled = !seeds.length && !mask && isNeutral(adjust);
    status.className = "status muted";
    if (!seeds.length) status.textContent = mode === "brush" && !mask
      ? "Pomaluj miejsca do zmiany, a potem wybierz kolory (Wybieraj kolory albo grupa z listy)."
      : "Kliknij kolor na skinie albo grupę z listy.";
    else if (!chosen.size) status.textContent = "Wszystkie kolory odznaczone.";
    else if (!changes && mask && !target.some(Boolean)) status.textContent = "Pomaluj pędzlem miejsca, w których kolor ma się zmienić.";
    else if (!changes) status.textContent = "Wybierz nowy kolor: zaznaczony odcień dostanie go dokładnie, a reszta przesunie się o tyle samo.";
    else {
      status.textContent = `Zmieni się ${plural(changes, "piksel", "piksele", "pikseli")}${mask ? " (tylko w pomalowanym miejscu)" : ""}.`;
      status.className = "status";
    }
    const dark = collapsed.dark >= COLLAPSE_WARNING;
    warning.hidden = !changes || (!dark && collapsed.light < COLLAPSE_WARNING);
    warning.textContent = dark
      ? "Ciemniejsze odcienie zleją się w czerń i zniknie cieniowanie. Wybierz trochę jaśniejszy kolor albo kliknij "
        + "najciemniejszy kolor na pasku, żeby to on dostał nowy kolor."
      : "Jaśniejsze odcienie zleją się w biel i zniknie cieniowanie. Wybierz trochę ciemniejszy kolor albo kliknij "
        + "najjaśniejszy kolor na pasku, żeby to on dostał nowy kolor.";
  }

  function renderChosen() {
    const members = new Set();
    for (const seed of seeds) {
      for (const value of info?.groups[info.groupOf.get(seed)]?.colours || []) members.add(value);
    }
    const ordered = [...members].sort((a, b) => info.lch.get(a).L - info.lch.get(b).L);
    const recent = [...excluded].slice(-CHOSEN_SHOWN / 2).reverse(); // ostatnio odznaczone
    const shown = stripColours(ordered, [anchor, ...recent], CHOSEN_SHOWN);
    chosenBox.replaceChildren(...shown.map((value) => {
      const hex = toHex(value);
      const off = excluded.has(value);
      const hint = off ? "Odznaczony, nie zmieni się. Kliknij, żeby znowu go zmieniać."
        : value === anchor ? "Ten odcień dostanie dokładnie nowy kolor. Shift+klik: nie zmieniaj go."
          : "Kliknij: ten odcień dostanie dokładnie nowy kolor. Shift+klik: nie zmieniaj go.";
      return h("button", {
        type: "button", class: `swatch${off ? " off" : ""}${value === anchor ? " anchor" : ""}`, style: `background:${hex}`,
        title: `${hex}. ${hint}`,
        "aria-label": `Kolor ${hex}${off ? " (odznaczony)" : ""}`,
        onclick: (event) => toggleColour(value, event.shiftKey),
      });
    }), ordered.length > shown.length ? h("span", { class: "muted more" }, `+${ordered.length - shown.length}`) : "");
  }

  function renderGroups() {
    const groups = info?.groups || [];
    const visible = showAll ? groups : groups.slice(0, GROUPS_SHOWN);
    const seeded = new Set(seeds.map((seed) => info?.groupOf.get(seed)));
    groupsBox.classList.toggle("all", showAll);
    groupsBox.replaceChildren(...(visible.length ? visible.map((group, index) => h("button", {
      type: "button", class: `group${seeded.has(index) ? " active" : ""}`,
      title: seeded.has(index) ? "Kliknij, żeby odznaczyć tę grupę" : "Kliknij, żeby zaznaczyć tę grupę",
      onclick: () => toggleGroup(group),
      onpointerenter: () => hoverGroup(index),
      onpointerleave: () => hoverGroup(-1),
    }, h("span", { class: "strip" }, sample(group.colours, STRIP).map((value) => h("span", { style: `background:${toHex(value)}` }))),
    h("span", { class: "muted" }, `${plural(group.colours.length, "kolor", "kolory", "kolorów")} · `
      + `${Math.max(1, Math.round((100 * group.count) / info.total))}%`)))
      : [h("p", { class: "muted" }, "Brak kolorów w wybranym obszarze.")]));
    moreButton.hidden = groups.length <= GROUPS_SHOWN;
    moreButton.textContent = showAll ? "Pokaż mniej" : `Pokaż wszystkie (${groups.length})`;
    // Lista narysowana od nowa: przycisk pod myszą mógł zniknąć (bez pointerleave) albo pokazać inną grupę.
    if (hovered >= visible.length) hovered = -1;
    else if (hovered >= 0) paintHighlight();
  }

  function paintHighlight() {
    const buffer = editor.buffer();
    const colours = new Set(info.groups[hovered].colours);
    paintFlags(highlight, affectedFlags(buffer, scope, colours), buffer.width, buffer.height, DARK, true);
  }

  function hoverGroup(index) {
    hovered = index;
    if (index >= 0) paintHighlight();
    editor.redraw();
  }

  // ---------------------------------------------------------------- wybór kolorów

  /** Pierwszy wybór: nowy kolor na start to kliknięty (nic się jeszcze nie zmienia), chyba że już go wybrano. */
  function startWith(value) {
    if (targetChosen) return;
    quiet = true;
    editor.setColour(toHex(value));
    quiet = false;
  }

  function addSeed(value) {
    excluded.delete(value);
    if (chosen.has(value)) return;
    if (!chosen.size) startWith(value);
    seeds.push(value);
  }

  /** Klik w kolor: niezaznaczony zaznacza z grupą, odznaczony znowu zaznacza, zaznaczony robi kotwicą. */
  function pickShade(value) {
    if (excluded.delete(value)) return;
    const group = info.groupOf.get(value);
    if (group !== undefined && seeds.some((seed) => info.groupOf.get(seed) === group)) {
      seeds = [value, ...seeds.filter((seed) => seed !== value)];
    } else addSeed(value);
  }

  /** Shift+klik: jeden kolor bez zmiany albo z powrotem do zmiany. false, gdy nie był zaznaczony. */
  function toggleExcluded(value) {
    if (excluded.delete(value)) return true;
    if (!chosen.has(value)) return false;
    excluded.add(value);
    return true;
  }

  /** Klik na pasku zaznaczonych (tak samo jak na skinie). */
  function toggleColour(value, shift) {
    flush();
    if (shift) toggleExcluded(value);
    else pickShade(value);
    invalidate("chosen");
  }

  /** group z narysowanej listy: po flush() grupy mogą być już policzone od nowa (np. inny zakres). */
  function toggleGroup(group) {
    flush();
    const members = new Set(group.colours);
    if (seeds.some((seed) => members.has(seed))) {
      seeds = seeds.filter((seed) => !members.has(seed));
      group.colours.forEach((value) => excluded.delete(value));
    } else addSeed(group.main);
    invalidate("chosen");
  }

  function clearColours() {
    seeds = [];
    excluded.clear();
    invalidate("chosen");
  }

  function clearMask() {
    mask = null;
    invalidate("preview");
  }

  function resetState() {
    seeds = [];
    excluded.clear();
    mask = null;
    adjust = { ...NEUTRAL };
    targetChosen = false;
    syncSliders();
    invalidate("chosen");
  }

  function cancel() {
    resetState();
  }

  function apply() {
    flush();
    if (!changes) return;
    const buffer = editor.buffer();
    const stroke = new Stroke(buffer);
    const count = applyRecolour(buffer, target, mapping, (index, value) => stroke.set(index, value));
    const area = stroke.takeDirty();
    const change = stroke.finish();
    resetState();
    editor.commit(change, area);
    toast(`Przebarwiono ${plural(count, "piksel", "piksele", "pikseli")}. Ctrl+Z cofa.`);
  }

  // ---------------------------------------------------------------- mysz na płótnie

  /** Klik na płótnie (Ctrl i Alt są pipetą i tu nie docierają). */
  function pointerDown(point, event) {
    if (mode === "brush") return startBrush(point, event.shiftKey);
    flush(); // grupy muszą być aktualne
    const buffer = editor.buffer();
    const index = point[1] * buffer.width + point[0];
    const value = buffer.pixels[index];
    if (alphaOf(value) === 0) return toast("Ten piksel jest przezroczysty.");
    if (!scope[index]) return toast("To miejsce jest poza wybranym obszarem („Maluj tylko”).");
    if (event.shiftKey) {
      if (!toggleExcluded(value)) return toast("Ten kolor nie jest zaznaczony.");
    } else pickShade(value);
    invalidate("chosen");
  }

  function startBrush(point, erase) {
    const buffer = editor.buffer();
    if (!mask || mask.length !== buffer.pixels.length) mask = new Uint8Array(buffer.pixels.length);
    painting = { stroke: new MaskStroke(mask), previous: null, erase };
    brushTo(point);
  }

  function brushTo(point) {
    const size = editor.brushSize();
    const cell = ([x, y]) => [Math.floor(x / size), Math.floor(y / size)];
    const options = { selection: editor.selection, mirror: editor.mirrored() };
    for (const [x, y] of line(cell(painting.previous || point), cell(point))) {
      brush(editor.layout(), painting.stroke, [x * size, y * size], size, painting.erase ? 0 : 1, options);
    }
    painting.previous = point;
    if (painting.stroke.changed) {
      painting.stroke.changed = false;
      invalidate("preview");
    }
  }

  // ---------------------------------------------------------------- dla edytora

  return {
    element,
    get active() { return active; },
    setActive(on) {
      if (on === active) return;
      active = on;
      element.hidden = !on;
      hovered = -1;
      painting = null;
      if (on) {
        targetChosen = false;
        schedule();
      } else {
        clearTimeout(timer);
        if (frame !== null) cancelAnimationFrame(frame);
        frame = null;
        if (changes) toast("Przebarwienie czeka: wróć do niego (K) i kliknij Zastosuj albo Anuluj.", false, 5);
        editor.redraw();
        editor.refresh();
      }
    },
    /** Co narysować na płótnie zamiast tekstury i nad nią (null: zwykła tekstura). */
    view() {
      if (!active) return null;
      const layers = [];
      if (hovered >= 0) layers.push(highlight);
      else if (shaded && dimBox.checked) layers.push(shade);
      if (mask && mode === "brush") layers.push(brushed);
      return { texture: previewing ? preview : null, layers };
    },
    /** Tekstura do podglądu 3D, gdy jest przebarwienie do pokazania. */
    previewTexture: () => (active && previewing ? preview : null),
    brushing: () => active && mode === "brush",
    painting: () => Boolean(painting),
    pending: () => changes > 0,
    pointerDown,
    pointerMove(point) {
      if (!painting) return;
      if (point) brushTo(point);
      else painting.previous = null; // po powrocie na teksturę nie ciągnij kreski przez pół obrazu
    },
    pointerUp() { painting = null; },
    apply,
    cancel,
    /** Edytor zmienił kolor: to nowy kolor przebarwienia. */
    colourChanged() {
      if (!active) return;
      if (!quiet) targetChosen = true;
      invalidate("mapping");
    },
    /** Piksele, wybór „Maluj tylko” albo model się zmieniły: grupy liczą się od nowa. */
    imageChanged: () => invalidate("groups"),
    dispose() {
      clearTimeout(timer);
      if (frame !== null) cancelAnimationFrame(frame);
      factions.dispose();
    },
  };
}
