// Edytor skinów: kopia pikseli, płótno 2D z teksturą i podgląd 3D na żywo.
// Oryginał w repozytorium nigdy się nie zmienia — zapis zawsze tworzy nowy plik.
// Szkic zapisuje się sam na dysku i w przeglądarce (drafts.js), więc praca przetrwa awarię.
// Przebarwianie (zmiana całej grupy kolorów z zachowaniem cieniowania) jest w recolor-tool.js.
// Skin moba edytuje się tak samo, tylko bez narzędzi części ciała gracza (Maluj tylko, Lustro, konwersja).
import { get, postJson } from "./api.js";
import { DraftSaver, loadDraft } from "./drafts.js";
import { FactionStore, factionView } from "./factions.js";
import { loadMobModels } from "./mob-models.js";
import {
  History, PixelBuffer, Stroke, alphaOf, brush, brushCorner, fill, fromBase64, fromHex, line, palette, rescale,
  toBase64, toHex, toModern,
} from "./paint.js";
import { recolorTool } from "./recolor-tool.js";
import {
  FACE_NAMES, LAYER_NAMES, PART_GROUPS, PART_NAMES, buildLayout, isStandard, matches, mirrorPoint, scaleOf, standardSizes,
} from "./skin-layout.js";
import { copyAndTell, formatDate, h, sizeLabel, toast } from "./ui.js";
import { viewerPanel } from "./viewer.js";

const TOOLS = [["pencil", "Ołówek", "b"], ["eraser", "Gumka", "e"], ["fill", "Wiadro", "g"], ["picker", "Pipeta", "i"],
  ["recolor", "Przebarwianie", "k"]];
const COLOURS_KEY = "norundria:kolory";
const MOB = "mob:"; // wartość listy „Model” dla moba: mob:minecraft:pig
const NO_PARTS = { parts: [] }; // tekstura moba: bez podziału na części ciała gracza
const MAX_ZOOM = 64;
// Pipeta przy kursorze (Unicode nie ma takiej emotki): czubek w stronę kursora, w rurce kolor spod kursora.
const PIPETTE_ICON = '<svg viewBox="0 0 24 24" width="26" height="26" aria-hidden="true">'
  + '<g transform="rotate(45 12 12)" stroke="#13151a" stroke-width="1.2" stroke-linejoin="round">'
  + '<rect x="9" y="0.5" width="6" height="6.5" rx="3" fill="#e9ebef"/>'
  + '<rect x="7.5" y="6.5" width="9" height="2.2" rx="1.1" fill="#9aa4b2"/>'
  + '<path d="M9.6 8.7H14.4V17L12 23L9.6 17Z" fill="#e9ebef"/>'
  + '<path class="drop" d="M10.6 11.4H13.4V16.8L12 20.4L10.6 16.8Z" fill="none" stroke="none"/></g></svg>';

function stored(key) {
  try {
    return JSON.parse(localStorage.getItem(key));
  } catch {
    return null;
  }
}

export async function editorView(root, skinId, status) {
  root.replaceChildren(h("p", { class: "muted" }, "Ładuję…"));
  const [skin, raw, folderInfo, table, draft, factions, mobs] = await Promise.all([
    get(`/api/skins/${skinId}`), get(`/api/skins/${skinId}/pixels`), get("/api/folders"),
    get("/static/skin-layout.json"), loadDraft(skinId), FactionStore.load(), loadMobModels().catch(() => null)]);

  const original = new PixelBuffer(raw.width, raw.height, fromBase64(raw.data));
  const originalModel = skin.model === "slim" ? "slim" : "classic";
  const originalEntity = skin.entity || "";
  const defaultName = `${skin.name} (kopia)`.slice(0, 60);

  let buffer = draft ? new PixelBuffer(draft.width, draft.height, draft.data) : original.clone();
  let model = draft?.model === "slim" ? "slim" : draft?.model === "classic" ? "classic" : originalModel;
  let entity = draft ? draft.entity ?? originalEntity : originalEntity; // model moba w CustomNPC, pusty: gracz
  const makeLayout = () => buildLayout(entity ? NO_PARTS : table, buffer.width, buffer.height, model);
  let layout = makeLayout();
  const history = new History();
  const selection = { part: "", face: "", layer: "" };
  let tool = "pencil";
  let brushSize = 1;
  let mirrored = false;
  let colour = palette(buffer)[0] || "#3c8c46";
  let recent = stored(COLOURS_KEY) || [];

  const view = { zoom: 8, x: 0, y: 0, fitted: false };
  let hover = null;
  let stroke = null;
  let previous = null; // ostatni punkt pociągnięcia
  let panning = null;
  let spaceHeld = false;
  let picking = false; // przytrzymany Ctrl albo Alt: klik pobiera kolor (pipeta tylko na czas trzymania)
  let pointer = null; // ostatnie położenie myszy nad płótnem, dla ikonki pipety
  let frame = null;
  let previewTimer = null;
  let paletteTimer = null;
  let imageData = null; // widok na piksele bufora dla płótna

  // ---------------------------------------------------------------- elementy

  const board = h("canvas", { class: "board", tabindex: "0", "aria-label": "Tekstura skina" });
  const pipette = h("div", { class: "pipette-cursor", hidden: true, title: "" });
  pipette.innerHTML = PIPETTE_ICON;
  const pipetteDrop = pipette.querySelector(".drop");
  const context = board.getContext("2d");
  const texture = h("canvas"); // tekstura 1:1, źródło dla płótna i podglądu 3D
  const viewer = viewerPanel({ width: 270, height: 340, onModel: setModel });

  const toolButtons = TOOLS.map(([id, label, key]) => h("button", {
    type: "button", title: `Skrót: ${key.toUpperCase()}`, "data-tool": id, onclick: () => setTool(id),
  }, label));
  const brushSelect = h("select", { onchange: () => { setBrush(Number(brushSelect.value)); brushSelect.blur(); } });
  const brushLabel = h("label", {}, "Pędzel ", brushSelect);
  const mirrorButton = h("button", { type: "button", title: "Maluj po obu stronach postaci (M)", onclick: toggleMirror }, "Lustro");
  const undoButton = h("button", { type: "button", title: "Ctrl+Z", onclick: () => step("undo") }, "↶ Cofnij");
  const redoButton = h("button", { type: "button", title: "Ctrl+Y", onclick: () => step("redo") }, "↷ Ponów");
  const gridBox = h("input", { type: "checkbox", checked: true, onchange: () => requestDraw() });

  const options = (names) => Object.entries(names).map(([value, label]) => h("option", { value }, label));
  const chooser = (key, title, any, names, groups = null) => h("select", {
    title,
    "data-select": key,
    onchange: (event) => {
      selection[key] = event.target.value;
      event.target.blur(); // żeby działały skróty klawiszowe
      recolor.imageChanged();
      requestDraw();
    },
  }, h("option", { value: "" }, any), options(names), groups ? h("optgroup", { label: "Kilka części" }, options(groups)) : "");
  const partSelect = chooser("part", "Część ciała", "Cała postać", PART_NAMES, PART_GROUPS);
  const faceSelect = chooser("face", "Ściana", "Wszystkie ściany", FACE_NAMES);
  const layerSelect = chooser("layer", "Warstwa", "Obie warstwy", LAYER_NAMES);

  const colourInput = h("input", { type: "color", value: colour, title: "Wybierz kolor", oninput: () => setColour(colourInput.value) });
  const colourLabel = h("span", { class: "muted" }, colour);
  const recentBox = h("div", { class: "swatches" });
  const paletteBox = h("div", { class: "swatches" });

  const nameInput = h("input", { maxLength: 60, required: true, value: draft?.name ?? defaultName, oninput: () => saver.touch() });
  const folderInput = h("input", { value: draft?.folder ?? (skin.folder || folderInfo.default), list: "editor-folders", oninput: () => saver.touch() });
  const modelSelect = h("select", { onchange: () => setModel(modelSelect.value) },
    h("optgroup", { label: "Gracz" }, h("option", { value: "classic" }, "Klasyczny (Steve)"),
      h("option", { value: "slim" }, "Smukły (Alex)")),
    mobs && h("optgroup", { label: "Mob (model w CustomNPC)" }, mobs.entities().map(({ entity: id, name }) =>
      h("option", { value: MOB + id, title: id }, name))),
    entity && !mobs?.modelFor(entity) && h("option", { value: MOB + entity }, entity)); // model spoza programu
  const sizeSelect = h("select", { title: "Większa rozdzielczość to drobniejsze szczegóły", onchange: () => resize(Number(sizeSelect.value)) });
  const saveButton = h("button", { type: "submit", class: "primary", disabled: !status.can_write }, "Zapisz jako nowy skin");
  const openSaveButton = h("button", {
    type: "button", class: "primary save-open", title: "Nazwa, folder, model i rozdzielczość, potem zapis (Ctrl+S)",
    onclick: () => openSave(),
  }, "Zapisz…");
  const convertButton = h("button", { type: "button", onclick: convert, title: "Doda osobne lewe kończyny i drugą warstwę" }, "Konwertuj do 64×64");
  const resetButton = h("button", { type: "button", onclick: reset }, "Zacznij od oryginału");
  const draftState = h("p", { class: "draft-state muted" }, "Zmiany zapisują się same na tym komputerze.");
  const result = h("div");
  const sizeInfo = h("span");
  const mainFactions = factionView(factions, { current: () => colour, pick: (hex) => setColour(hex) });
  const recolor = recolorTool({
    buffer: () => buffer,
    layout: () => layout,
    selection,
    colour: () => colour,
    setColour: (hex) => setColour(hex),
    brushSize: () => brushSize,
    mirrored: () => mirrored,
    redraw: () => requestDraw(),
    refresh: () => refreshPreview(),
    commit: (change, area) => {
      if (!change) return;
      history.push(change);
      remember(colour);
      edited();
      changed(area);
    },
    factions,
  });

  const draftNotice = draft && h("div", { class: "alert draft" },
    h("span", {}, `Przywrócono niezapisany szkic z ${formatDate(draft.at) || "poprzedniego razu"}.`),
    h("button", { type: "button", onclick: reset }, "Zacznij od oryginału"));

  const saver = new DraftSaver({
    id: skin.id,
    snapshot: (at) => (buffer.equals(original) && model === originalModel && entity === originalEntity ? null : {
      id: skin.id, width: buffer.width, height: buffer.height, model, entity, name: nameInput.value,
      folder: folderInput.value, at, data: buffer.bytes.slice(),
    }),
    report: showDraftState,
    changedAt: draft?.at || 0,
  });

  // ---------------------------------------------------------------- rysowanie

  const checker = (() => {
    const tile = h("canvas", { width: 16, height: 16 });
    const paintTile = tile.getContext("2d");
    paintTile.fillStyle = "#262931";
    paintTile.fillRect(0, 0, 16, 16);
    paintTile.fillStyle = "#32363f";
    paintTile.fillRect(0, 0, 8, 8);
    paintTile.fillRect(8, 8, 8, 8);
    return context.createPattern(tile, "repeat");
  })();

  /** Przepisuje piksele na teksturę: cały obraz albo tylko zmieniony prostokąt (ważne w HD). */
  function syncTexture(area = null) {
    if (texture.width !== buffer.width || texture.height !== buffer.height) {
      texture.width = buffer.width;
      texture.height = buffer.height;
      area = null;
    }
    if (imageData?.data !== buffer.bytes) {
      imageData = new ImageData(buffer.bytes, buffer.width, buffer.height);
      area = null;
    }
    const target = texture.getContext("2d");
    if (area) target.putImageData(imageData, 0, 0, area.x, area.y, area.w, area.h);
    else target.putImageData(imageData, 0, 0);
  }

  function fit() {
    const exact = Math.min((board.clientWidth - 24) / buffer.width, (board.clientHeight - 24) / buffer.height);
    view.zoom = exact >= 2 ? Math.floor(exact) : exact;
    view.x = Math.round((board.clientWidth - buffer.width * view.zoom) / 2);
    view.y = Math.round((board.clientHeight - buffer.height * view.zoom) / 2);
    view.fitted = true;
  }

  function draw() {
    const { clientWidth, clientHeight } = board;
    if (!clientWidth) return;
    const ratio = window.devicePixelRatio || 1;
    const realWidth = Math.round(clientWidth * ratio);
    const realHeight = Math.round(clientHeight * ratio);
    if (board.width !== realWidth || board.height !== realHeight) {
      board.width = realWidth;
      board.height = realHeight;
    }
    if (!view.fitted) fit();

    context.setTransform(ratio, 0, 0, ratio, 0, 0);
    context.clearRect(0, 0, clientWidth, clientHeight);
    context.translate(view.x, view.y);
    const zoom = view.zoom;
    const width = buffer.width * zoom;
    const height = buffer.height * zoom;
    context.fillStyle = checker;
    context.fillRect(0, 0, width, height);
    context.imageSmoothingEnabled = zoom < 1; // pomniejszone HD: uśrednij zamiast gubić piksele
    context.imageSmoothingQuality = "high";
    const recolouring = recolor.view(); // podgląd przebarwienia zamiast tekstury, przyciemnienie, pędzel
    context.drawImage(recolouring?.texture || texture, 0, 0, width, height);
    for (const layer of recolouring?.layers || []) context.drawImage(layer, 0, 0, width, height);

    const filtered = Boolean(selection.part || selection.face || selection.layer);
    if (filtered) { // przyciemnij wszystko poza wybranym obszarem
      context.beginPath();
      context.rect(0, 0, width, height);
      for (const region of layout.regions) {
        if (matches(region, selection)) context.rect(region.x * zoom, region.y * zoom, region.w * zoom, region.h * zoom);
      }
      context.fillStyle = "rgba(8, 9, 12, .75)";
      context.fill("evenodd");
    }

    context.lineWidth = 1;
    const grid = (spacing, color) => {
      context.beginPath();
      for (let x = 0; x <= buffer.width; x += spacing) {
        context.moveTo(Math.round(x * zoom) + 0.5, 0);
        context.lineTo(Math.round(x * zoom) + 0.5, height);
      }
      for (let y = 0; y <= buffer.height; y += spacing) {
        context.moveTo(0, Math.round(y * zoom) + 0.5);
        context.lineTo(width, Math.round(y * zoom) + 0.5);
      }
      context.strokeStyle = color;
      context.stroke();
    };
    const scale = pixelScale();
    if (gridBox.checked && zoom >= 8) grid(1, "rgba(255, 255, 255, .09)");
    if (gridBox.checked && scale > 1 && zoom * scale >= 8) grid(scale, "rgba(255, 255, 255, .2)"); // piksele skina 64×64
    for (const region of layout.regions) {
      context.strokeStyle = filtered && matches(region, selection) ? "#63c46f" : "rgba(255, 255, 255, .35)";
      context.strokeRect(Math.round(region.x * zoom) + 0.5, Math.round(region.y * zoom) + 0.5,
        Math.round(region.w * zoom), Math.round(region.h * zoom));
    }

    if (hover) {
      const outline = (x, y, across, down, color) => {
        context.strokeStyle = color;
        context.lineWidth = 2;
        context.strokeRect(x * zoom, y * zoom, across * zoom, down * zoom);
      };
      const sampling = picksColour();
      const size = !sampling && (tool === "pencil" || tool === "eraser" || recolor.brushing()) ? brushSize : 1;
      const [left, top] = brushCorner(hover, size);
      outline(left, top, size, size, "#ffffff");
      const first = mirrored && !sampling && mirrorPoint(layout, left, top);
      const last = mirrored && !sampling && mirrorPoint(layout, left + size - 1, top + size - 1);
      if (first && last) {
        outline(Math.min(first[0], last[0]), Math.min(first[1], last[1]),
          Math.abs(first[0] - last[0]) + 1, Math.abs(first[1] - last[1]) + 1, "#e3b341");
      }
    }
  }

  function requestDraw() {
    frame ??= requestAnimationFrame(() => {
      frame = null;
      draw();
    });
  }

  function refreshPreview() {
    previewTimer ??= setTimeout(() => {
      previewTimer = null;
      viewer.load(recolor.previewTexture() || texture, model, entity);
    }, 100);
  }

  /** Po każdej zmianie pikseli; area to zmieniony prostokąt (bez niego odświeża całość). */
  function changed(area) {
    syncTexture(area);
    requestDraw();
    refreshPreview();
  }

  // ---------------------------------------------------------------- stan

  function setTool(next) {
    tool = next;
    toolButtons.forEach((button) => button.classList.toggle("active", button.dataset.tool === tool));
    recolor.setActive(tool === "recolor");
    editorBox.classList.toggle("recolouring", tool === "recolor"); // panel przebarwiania jako kolumna obok płótna
    requestDraw();
  }

  function setBrush(size) {
    brushSize = size;
    brushSelect.value = String(size);
    requestDraw();
  }

  function toggleMirror() {
    if (mirrorButton.disabled) return;
    mirrored = !mirrored;
    mirrorButton.classList.toggle("active", mirrored);
    requestDraw();
  }

  function setColour(hex) {
    colour = hex;
    colourInput.value = hex;
    colourLabel.textContent = hex;
    recolor.colourChanged(); // w przebarwianiu to nowy kolor
  }

  const swatch = (hex) => h("button", {
    type: "button", class: "swatch", style: `background:${hex}`, title: hex, "aria-label": `Kolor ${hex}`,
    onclick: () => setColour(hex),
  });

  function remember(hex) {
    recent = [hex, ...recent.filter((other) => other !== hex)].slice(0, 12);
    recentBox.replaceChildren(...recent.map(swatch));
    try {
      localStorage.setItem(COLOURS_KEY, JSON.stringify(recent));
    } catch { /* brak miejsca: ostatnie kolory nie są ważne */ }
  }

  /** Rozdzielczości tekstury moba: wielokrotności szerokości tekstury jego modelu (np. 64, 128, …, 1024). */
  function mobSizes() {
    const base = mobs?.modelFor(entity)?.texture[0];
    const sides = base ? [1, 2, 4, 8, 16].map((times) => base * times).filter((side) => side <= 1024) : [];
    return sides.includes(buffer.width) ? sides.map((side) => [side, (side * buffer.height) / buffer.width]) : [];
  }

  /** Ile pikseli tekstury to jeden piksel zwykłej tekstury: skina 64×64 albo tekstury modelu moba. */
  function pixelScale() {
    if (!entity) return scaleOf(buffer.width, buffer.height);
    const sizes = mobSizes();
    return sizes.length ? buffer.width / sizes[0][0] : 1;
  }

  /** Dopasowuje przyciski do wymiarów i modelu bieżącego obrazu. */
  function syncLayout() {
    layout = makeLayout();
    const standard = !entity && isStandard(buffer.width, buffer.height); // części ciała: tylko skin gracza
    const legacy = standard && buffer.width !== buffer.height;
    for (const option of partSelect.options) {
      const parts = option.value.split(",");
      option.disabled = Boolean(option.value) && !layout.regions.some((region) => parts.includes(region.part));
      if (option.disabled && selection.part === option.value) selection.part = partSelect.value = "";
    }
    for (const element of [partSelect, faceSelect, layerSelect, mirrorButton]) element.disabled = !standard;
    if (!standard) {
      mirrored = false;
      mirrorButton.classList.remove("active");
      for (const select of [partSelect, faceSelect, layerSelect]) selection[select.dataset.select] = select.value = "";
    }
    modelSelect.value = entity ? MOB + entity : legacy ? "classic" : model;
    modelSelect.querySelector('option[value="slim"]').disabled = legacy; // 64×32 to zawsze model klasyczny
    convertButton.hidden = !legacy;
    convertButton.textContent = `Konwertuj do ${sizeLabel(buffer.width, buffer.width)}`;

    const sizes = entity ? mobSizes() : standardSizes(buffer.width, buffer.height);
    sizeSelect.replaceChildren(...(sizes.length ? sizes : [[buffer.width, buffer.height]]).map(([across, down]) =>
      h("option", { value: across }, across === (sizes[0]?.[0] ?? 64) ? `${across}×${down} (zwykły)` : sizeLabel(across, down))));
    sizeSelect.value = String(buffer.width);
    sizeSelect.disabled = !sizes.length;

    const scale = pixelScale();
    const brushes = [];
    for (let size = 1; size <= scale; size *= 2) brushes.push(size);
    brushSelect.replaceChildren(...brushes.map((size) => h("option", { value: size }, `${size} px`)));
    brushSelect.title = `Grubość ołówka i gumki (klawisze [ i ]). ${scale} px to jeden piksel `
      + (entity && sizes.length ? `zwykłej tekstury tego moba (${sizeLabel(...sizes[0])}).` : "zwykłego skina 64×64.");
    setBrush(Math.min(brushSize, scale));
    brushLabel.hidden = scale === 1;

    sizeInfo.textContent = `Wymiary: ${sizeLabel(buffer.width, buffer.height)}.`
      + (entity ? ` Skin moba (${mobs?.entityName(entity) || entity}): bez podziału na części ciała i bez lustra.`
        : standard ? "" : " Nietypowe wymiary: bez podziału na części i bez podglądu 3D.");
    recolor.imageChanged(); // inny układ części (model, wymiary)
  }

  function updateHistoryButtons() {
    undoButton.disabled = !history.done.length;
    redoButton.disabled = !history.undone.length;
  }

  function edited() {
    updateHistoryButtons();
    recolor.imageChanged();
    clearTimeout(paletteTimer); // w dużym HD liczenie kolorów chwilę trwa, więc nie po każdym ruchu
    paletteTimer = setTimeout(() => paletteBox.replaceChildren(...palette(buffer).map(swatch)), 300);
    saver.touch();
  }

  /** next: "classic", "slim" albo "mob:<model z CustomNPC>" (z listy w zapisie albo z podglądu 3D). */
  function setModel(next) {
    const nextEntity = next.startsWith(MOB) ? next.slice(MOB.length) : "";
    const nextModel = nextEntity ? model : next;
    if (nextModel === model && nextEntity === entity) return;
    model = nextModel;
    entity = nextEntity;
    syncLayout();
    viewer.load(texture, model, entity);
    requestDraw();
    saver.touch();
  }

  function showDraftState({ disk, browser, removed, at }) {
    const time = new Date(at).toLocaleTimeString("pl-PL");
    const [text, kind] = removed ? ["Brak zmian względem oryginału.", "muted"]
      : disk ? [`✓ Szkic zapisany na tym komputerze o ${time}.`, "muted"]
        : browser ? [`Program nie odpowiada, więc szkic jest tylko w przeglądarce (${time}). `
          + "Uruchom program ponownie, zanim zapiszesz skin.", "warn"]
          : ["Nie udało się zapisać szkicu! Nie zamykaj tej karty i uruchom program ponownie.", "error"];
    draftState.textContent = text;
    draftState.className = `draft-state ${kind}`;
  }

  // ---------------------------------------------------------------- działania

  function finishStroke() {
    const change = stroke.finish();
    stroke = null;
    previous = null;
    if (!change) return;
    history.push(change);
    if (tool !== "eraser") remember(colour);
    edited();
  }

  function paintTo(point) {
    const size = brushSize;
    const value = fromHex(colour);
    const options = { selection, mirror: mirrored, erase: tool === "eraser" };
    const cell = ([x, y]) => [Math.floor(x / size), Math.floor(y / size)];
    for (const [x, y] of line(cell(previous || point), cell(point))) {
      brush(layout, stroke, [x * size, y * size], size, value, options);
    }
    previous = point;
    const area = stroke.takeDirty();
    if (area) changed(area);
  }

  function pick([x, y]) {
    const value = buffer.pixels[y * buffer.width + x];
    if (alphaOf(value) === 0) return toast("Ten piksel jest przezroczysty.");
    setColour(toHex(value));
    if (tool === "picker") setTool("pencil");
  }

  /** Czy klik pobierze kolor: narzędzie Pipeta albo przytrzymany Ctrl lub Alt (w każdym narzędziu). */
  const picksColour = () => picking || tool === "picker";

  function setPicking(on) {
    if (on === picking) return;
    picking = on;
    updatePipette();
    requestDraw(); // obrys pod myszą: jeden piksel zamiast pędzla
  }

  const trackModifiers = (event) => setPicking(Boolean(event.ctrlKey || event.metaKey || event.altKey));

  /** Ikonka pipety obok kursora, gdy klik pobierze kolor; w rurce kolor, który zostanie pobrany. */
  function updatePipette() {
    const show = Boolean(pointer && hover) && picksColour() && !panning && !spaceHeld;
    pipette.hidden = !show;
    if (!show) return;
    pipette.style.transform = `translate(${Math.round(pointer.x + 6)}px, ${Math.round(pointer.y - 30)}px)`;
    const value = buffer.pixels[hover[1] * buffer.width + hover[0]];
    pipetteDrop.setAttribute("fill", alphaOf(value) ? toHex(value) : "none");
  }

  /** Zmiana całego obrazu (konwersja, rozdzielczość, powrót do oryginału), którą też da się cofnąć. */
  function replaceImage(next) {
    history.push({ replaced: true, before: buffer, after: next });
    buffer = next;
    view.fitted = false;
    syncLayout();
    changed();
    edited();
  }

  function convert() {
    replaceImage(toModern(table, buffer));
    toast(`Zamieniono na ${sizeLabel(buffer.width, buffer.height)}: lewa ręka i noga to lustro prawych.`);
  }

  /** Przełącza rozdzielczość (64×64 ↔ HD), zachowując proporcje. */
  function resize(width) {
    sizeSelect.blur();
    if (width === buffer.width) return;
    const height = (width * buffer.height) / buffer.width;
    const factor = Math.max(width, buffer.width) / Math.min(width, buffer.width);
    const smaller = width < buffer.width;
    replaceImage(rescale(buffer, width, height));
    toast(smaller
      ? `Zmniejszono do ${sizeLabel(width, height)}: z każdego kwadratu ${factor}×${factor} został najczęstszy kolor. `
        + "Ctrl+Z cofa."
      : `Powiększono do ${sizeLabel(width, height)}. Wygląd się nie zmienił: każdy piksel to teraz kwadrat `
        + `${factor}×${factor}, więc możesz malować drobniejsze szczegóły. Pędzel ${pixelScale()} px maluje `
        + "jak dawniej jeden piksel.",
    false, 7);
  }

  function reset() {
    draftNotice?.remove();
    result.replaceChildren();
    model = originalModel;
    entity = originalEntity;
    nameInput.value = defaultName;
    if (buffer.equals(original)) {
      syncLayout();
      viewer.load(texture, model, entity);
      saver.touch();
    } else replaceImage(original.clone());
  }

  function step(direction) {
    if (stroke) return;
    const next = direction === "undo" ? history.undo(buffer) : history.redo(buffer);
    if (!next) return;
    if (next !== buffer) {
      buffer = next;
      view.fitted = false;
      syncLayout();
    }
    changed();
    edited();
  }

  const texelAt = (event) => {
    const x = Math.floor((event.offsetX - view.x) / view.zoom);
    const y = Math.floor((event.offsetY - view.y) / view.zoom);
    return x >= 0 && y >= 0 && x < buffer.width && y < buffer.height ? [x, y] : null;
  };

  board.addEventListener("pointerdown", (event) => {
    event.preventDefault();
    board.focus({ preventScroll: true }); // przewinięcie strony przesunęłoby punkt kliknięcia
    board.setPointerCapture(event.pointerId);
    const point = texelAt(event);
    if (spaceHeld || event.button !== 0 || !point) { // przesuwanie widoku
      panning = { x: event.clientX - view.x, y: event.clientY - view.y };
      board.classList.add("panning");
      updatePipette();
      return;
    }
    trackModifiers(event);
    if (picksColour()) return pick(point);
    if (tool === "recolor") return recolor.pointerDown(point, event);
    stroke = new Stroke(buffer);
    if (tool === "fill") {
      const refused = fill(layout, stroke, point, fromHex(colour), { selection, mirror: mirrored });
      if (refused) toast("To miejsce jest poza wybranym obszarem.");
      const area = stroke.takeDirty();
      finishStroke();
      if (area) changed(area);
      return;
    }
    if (tool === "eraser" && layout.regions[layout.map[point[1] * buffer.width + point[0]]]?.layer === "inner") {
      toast("Gumka działa tylko na warstwie zewnętrznej.");
    }
    paintTo(point);
  });

  board.addEventListener("pointermove", (event) => {
    if (panning) {
      view.x = event.clientX - panning.x;
      view.y = event.clientY - panning.y;
      return requestDraw();
    }
    const point = texelAt(event);
    if (String(point) !== String(hover)) {
      hover = point;
      requestDraw();
    }
    pointer = { x: event.clientX, y: event.clientY };
    trackModifiers(event);
    updatePipette();
    recolor.pointerMove(point);
    if (!stroke) return;
    if (point) paintTo(point);
    else previous = null; // po powrocie na teksturę nie ciągnij kreski przez pół obrazu
  });

  const release = () => {
    panning = null;
    updatePipette();
    if (!spaceHeld) board.classList.remove("panning");
    recolor.pointerUp();
    if (stroke) finishStroke();
  };
  board.addEventListener("pointerup", release);
  board.addEventListener("pointercancel", release);
  board.addEventListener("pointerleave", () => {
    hover = null;
    pointer = null;
    updatePipette();
    requestDraw();
  });
  board.addEventListener("contextmenu", (event) => event.preventDefault());

  board.addEventListener("wheel", (event) => {
    event.preventDefault();
    const zoom = Math.min(MAX_ZOOM, Math.max(0.25, view.zoom * (event.deltaY < 0 ? 1.25 : 0.8)));
    view.x = event.offsetX - ((event.offsetX - view.x) / view.zoom) * zoom;
    view.y = event.offsetY - ((event.offsetY - view.y) / view.zoom) * zoom;
    view.zoom = zoom;
    requestDraw();
  }, { passive: false });

  function onKeyDown(event) {
    trackModifiers(event); // Ctrl albo Alt w dół: pipeta, póki są wciśnięte
    if (saveDialog.open) return; // okienko zapisu: Esc zamyka je samo, skróty edytora czekają
    if ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === "s") {
      event.preventDefault(); // nie „Zapisz stronę” przeglądarki
      return openSave();
    }
    if (event.target.closest?.("textarea, select, input:not([type=color]):not([type=checkbox])")) return;
    const key = event.key.toLowerCase();
    if (event.ctrlKey || event.metaKey) {
      if (key === "z") step(event.shiftKey ? "redo" : "undo");
      else if (key === "y") step("redo");
      else return;
    } else if (event.code === "Space") {
      if (!hover && document.activeElement !== board) return;
      spaceHeld = true;
      board.classList.add("panning");
      updatePipette();
    } else if (event.altKey) {
      if (!hover) return;
    } else if (recolor.active && key === "escape") {
      recolor.cancel();
    } else if (recolor.active && key === "enter" && (document.activeElement === board || document.activeElement === document.body)) {
      recolor.apply();
    } else if (key === "m") {
      toggleMirror();
    } else if (key === "[" || key === "]") {
      const sizes = [...brushSelect.options].map((option) => Number(option.value));
      const next = sizes[sizes.indexOf(brushSize) + (key === "]" ? 1 : -1)];
      if (!next) return;
      setBrush(next);
    } else {
      const chosen = TOOLS.find(([, , shortcut]) => shortcut === key);
      if (!chosen) return;
      setTool(chosen[0]);
    }
    event.preventDefault();
  }

  function onKeyUp(event) {
    trackModifiers(event);
    if (event.key === "Alt" && hover) event.preventDefault(); // nie otwieraj menu przeglądarki
    if (event.code !== "Space") return;
    spaceHeld = false;
    if (!panning) board.classList.remove("panning");
    updatePipette();
  }

  // ---------------------------------------------------------------- zapis

  async function save(event) {
    event.preventDefault();
    const name = nameInput.value.trim();
    if (!name) return nameInput.focus();
    if (recolor.pending()) {
      return result.replaceChildren(h("p", { class: "error" },
        "Przebarwienie czeka na zastosowanie: w panelu Przebarwianie (K) kliknij Zastosuj albo Anuluj."));
    }
    if (buffer.equals(original)) {
      return result.replaceChildren(h("p", { class: "muted" }, "To ten sam skin co oryginał — najpierw coś zmień."));
    }
    saveButton.disabled = true;
    result.replaceChildren(h("p", { class: "muted" }, "Wysyłam…"));
    try {
      const sentAt = saver.changedAt; // stan wysłany do repo
      const choice = modelSelect.value; // model z listy, bez zgadywania: „player” to skin gracza
      const sent = await postJson("/api/import/pixels", {
        width: buffer.width, height: buffer.height, data: toBase64(buffer.bytes), name,
        folder: folderInput.value.trim(), parent: skin.id, model: choice.startsWith(MOB) ? "" : choice,
        entity: choice.startsWith(MOB) ? choice.slice(MOB.length) : "player",
      });
      if (saver.changedAt === sentAt) { // zmiany zrobione w trakcie wysyłania zostają w szkicu
        await saver.discard(); // te piksele są już w repo, szkic nie jest potrzebny
        draftNotice?.remove();
        draftState.textContent = "Skin jest w repozytorium, więc szkic usunięto. Dalsze zmiany znów zapiszą się same.";
        draftState.className = "draft-state muted";
      }
      result.replaceChildren(h("div", { class: "panel result" },
        h("strong", {}, sent.duplicate
          ? `Taki skin już jest w repo („${sent.name}”, folder ${sent.folder}) — nic nie wysłano.`
          : `Zapisano w ${String(sent.seconds).replace(".", ",")} s.`),
        h("div", { class: "row" },
          h("input", { readOnly: true, value: sent.link, onfocus: (focus) => focus.target.select() }),
          h("button", { type: "button", onclick: (event) => copyAndTell(sent.link, event.currentTarget) }, "Kopiuj link")),
        h("p", {}, h("a", { href: `#/skin/${sent.id}` }, "Zobacz ten skin"))));
      await copyAndTell(sent.link);
    } catch (error) {
      result.replaceChildren(h("p", { class: "error" }, error.message));
    } finally {
      saveButton.disabled = !status.can_write;
    }
  }

  // ---------------------------------------------------------------- widok

  const separator = () => h("span", { class: "sep" });
  // Zapis i ustawienia skina w okienku pod przyciskiem „Zapisz…”, żeby obok płótna był tylko podgląd i kolory.
  const saveDialog = h("dialog", { class: "panel save-dialog", "aria-label": "Zapis jako nowy skin" },
    h("form", { onsubmit: save },
      h("div", { class: "row between" }, h("h2", {}, "Zapis jako nowy skin"),
        h("button", { type: "button", class: "link close", title: "Zamknij (Esc)", "aria-label": "Zamknij", onclick: () => saveDialog.close() }, "×")),
      status.can_write ? "" : h("p", { class: "error" }, "Teraz nie można zapisać (powód na górze strony). Szkic jest bezpieczny na tym komputerze."),
      h("label", { class: "field" }, h("span", {}, "Nazwa nowego skina"), nameInput),
      h("label", { class: "field" }, h("span", {}, "Folder"), folderInput),
      h("datalist", { id: "editor-folders" }, folderInfo.folders.map((folder) => h("option", { value: folder }))),
      h("label", { class: "field" }, h("span", {}, "Model"), modelSelect),
      h("label", { class: "field" }, h("span", {}, "Rozdzielczość (HD: drobniejsze szczegóły)"), sizeSelect),
      h("div", { class: "actions" }, saveButton, convertButton, resetButton),
      result));
  const editorBox = h("div", { class: "editor" },
    recolor.element,
    h("div", { class: "main" },
      h("div", { class: "toolbar" },
        toolButtons, separator(), mirrorButton, separator(), undoButton, redoButton, separator(),
        h("label", {}, gridBox, " Siatka"),
        h("button", { type: "button", onclick: () => { view.fitted = false; requestDraw(); } }, "Dopasuj widok"),
        openSaveButton),
      h("div", { class: "toolbar" }, h("span", { class: "muted" }, "Maluj tylko:"), partSelect, faceSelect, layerSelect,
        brushLabel),
      board,
      draftState,
      h("p", { class: "muted hint" },
        "Kółko myszy: przybliżanie · spacja i przeciąganie: przesuwanie · przytrzymany Ctrl (albo Alt) i klik: pipeta · "
        + "[ i ]: grubość pędzla w HD · K: przebarwianie · Ctrl+S: zapis. Oryginał się nie zmieni. ", sizeInfo)),
    h("div", { class: "side" },
      h("div", { class: "panel" }, viewer.element),
      h("div", { class: "panel" },
        h("div", { class: "row center" }, colourInput, colourLabel),
        h("p", { class: "muted label" }, "Ostatnie kolory"), recentBox,
        h("p", { class: "muted label" }, "Kolory frakcji"), mainFactions.element,
        h("p", { class: "muted label" }, "Kolory tego skina"), paletteBox)));
  root.replaceChildren(h("h1", {}, `Edycja: ${skin.name}`), pipette, draftNotice || "", editorBox, saveDialog);

  function openSave() {
    if (!saveDialog.open) saveDialog.showModal();
    if (!result.childElementCount) nameInput.focus();
  }

  setTool(tool);
  syncLayout();
  syncTexture();
  viewer.load(texture, model, entity);
  recentBox.replaceChildren(...recent.map(swatch));
  paletteBox.replaceChildren(...palette(buffer).map(swatch));
  updateHistoryButtons();
  if (draft && draft.where !== "disk") saver.touch(draft.at); // szkic tylko z przeglądarki: od razu kopia na dysk

  // Zamykanie karty: zapis od razu, a jeśli jeszcze trwa, przeglądarka zapyta, czy na pewno wyjść.
  const onBeforeUnload = (event) => {
    saver.flush({ keepalive: true });
    if (!saver.pending) return;
    event.preventDefault();
    event.returnValue = true; // starsze przeglądarki
  };
  const onPageHide = () => saver.flush({ keepalive: true });
  const onVisibility = () => { if (document.visibilityState === "hidden") saver.flush({ keepalive: true }); };
  const observer = new ResizeObserver(() => { view.fitted = false; requestDraw(); });
  observer.observe(board);
  document.addEventListener("keydown", onKeyDown);
  document.addEventListener("keyup", onKeyUp);
  const onBlur = () => setPicking(false); // np. Alt+Tab: puszczonego Ctrl okno już nie zobaczy
  window.addEventListener("blur", onBlur);
  document.addEventListener("visibilitychange", onVisibility);
  window.addEventListener("beforeunload", onBeforeUnload);
  window.addEventListener("pagehide", onPageHide);

  return () => {
    saver.flush();
    saver.close();
    observer.disconnect();
    document.removeEventListener("keydown", onKeyDown);
    document.removeEventListener("keyup", onKeyUp);
    window.removeEventListener("blur", onBlur);
    document.removeEventListener("visibilitychange", onVisibility);
    window.removeEventListener("beforeunload", onBeforeUnload);
    window.removeEventListener("pagehide", onPageHide);
    cancelAnimationFrame(frame);
    clearTimeout(previewTimer);
    clearTimeout(paletteTimer);
    recolor.dispose();
    mainFactions.dispose();
    viewer.dispose();
  };
}
