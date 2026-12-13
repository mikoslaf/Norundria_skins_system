// Edytor skinów: kopia pikseli, płótno 2D z teksturą i podgląd 3D na żywo.
// Oryginał w repozytorium nigdy się nie zmienia — zapis zawsze tworzy nowy plik.
import { get, postJson } from "./api.js";
import {
  History, PixelBuffer, Stroke, alphaOf, fill, fromBase64, fromHex, line, paint, palette, toBase64, toHex, toModern,
} from "./paint.js";
import {
  FACE_NAMES, LAYER_NAMES, PART_NAMES, buildLayout, isStandard, matches, mirrorPoint,
} from "./skin-layout.js";
import { copyAndTell, formatDate, h, sizeLabel, toast } from "./ui.js";
import { viewerPanel } from "./viewer.js";

const TOOLS = [["pencil", "Ołówek", "b"], ["eraser", "Gumka", "e"], ["fill", "Wiadro", "g"], ["picker", "Pipeta", "i"]];
const COLOURS_KEY = "norundria:kolory";
const MAX_ZOOM = 64;

function stored(key) {
  try {
    return JSON.parse(localStorage.getItem(key));
  } catch {
    return null;
  }
}

function readDraft(key) {
  const saved = stored(key);
  if (!saved?.data) return null;
  try {
    const data = fromBase64(saved.data);
    if (data.length !== saved.width * saved.height * 4) return null;
    return { ...saved, buffer: new PixelBuffer(saved.width, saved.height, data) };
  } catch {
    return null;
  }
}

export async function editorView(root, skinId, status) {
  root.replaceChildren(h("p", { class: "muted" }, "Ładuję…"));
  const [skin, raw, folderInfo, table] = await Promise.all([
    get(`/api/skins/${skinId}`), get(`/api/skins/${skinId}/pixels`), get("/api/folders"),
    get("/static/skin-layout.json")]);

  const original = new PixelBuffer(raw.width, raw.height, fromBase64(raw.data));
  const originalModel = skin.model === "slim" ? "slim" : "classic";
  const draftKey = `norundria:szkic:${skin.id}`;
  const draft = readDraft(draftKey);

  let buffer = draft?.buffer || original.clone();
  let model = draft?.model === "slim" ? "slim" : draft?.model === "classic" ? "classic" : originalModel;
  let layout = buildLayout(table, buffer.width, buffer.height, model);
  const history = new History();
  const selection = { part: "", face: "", layer: "" };
  let tool = "pencil";
  let mirrored = false;
  let colour = palette(buffer)[0] || "#3c8c46";
  let recent = stored(COLOURS_KEY) || [];

  const view = { zoom: 8, x: 0, y: 0, fitted: false };
  let hover = null;
  let stroke = null;
  let previous = null; // ostatni punkt pociągnięcia
  let panning = null;
  let spaceHeld = false;
  let frame = null;
  let previewTimer = null;
  let draftTimer = null;
  let draftWarned = false;

  // ---------------------------------------------------------------- elementy

  const board = h("canvas", { class: "board", tabindex: "0", "aria-label": "Tekstura skina" });
  const context = board.getContext("2d");
  const texture = h("canvas"); // tekstura 1:1, źródło dla płótna i podglądu 3D
  const viewer = viewerPanel({ width: 320, height: 400, onModel: setModel });

  const toolButtons = TOOLS.map(([id, label, key]) => h("button", {
    type: "button", title: `Skrót: ${key.toUpperCase()}`, "data-tool": id, onclick: () => setTool(id),
  }, label));
  const mirrorButton = h("button", { type: "button", title: "Maluj po obu stronach postaci (M)", onclick: toggleMirror }, "Lustro");
  const undoButton = h("button", { type: "button", title: "Ctrl+Z", onclick: () => step("undo") }, "↶ Cofnij");
  const redoButton = h("button", { type: "button", title: "Ctrl+Y", onclick: () => step("redo") }, "↷ Ponów");
  const gridBox = h("input", { type: "checkbox", checked: true, onchange: () => requestDraw() });

  const chooser = (key, title, any, names) => h("select", {
    title,
    "data-select": key,
    onchange: (event) => {
      selection[key] = event.target.value;
      event.target.blur(); // żeby działały skróty klawiszowe
      requestDraw();
    },
  }, h("option", { value: "" }, any), Object.entries(names).map(([value, label]) => h("option", { value }, label)));
  const partSelect = chooser("part", "Część ciała", "Cała postać", PART_NAMES);
  const faceSelect = chooser("face", "Ściana", "Wszystkie ściany", FACE_NAMES);
  const layerSelect = chooser("layer", "Warstwa", "Obie warstwy", LAYER_NAMES);

  const colourInput = h("input", { type: "color", value: colour, title: "Wybierz kolor", oninput: () => setColour(colourInput.value) });
  const colourLabel = h("span", { class: "muted" }, colour);
  const recentBox = h("div", { class: "swatches" });
  const paletteBox = h("div", { class: "swatches" });

  const nameInput = h("input", { maxLength: 60, required: true, value: draft?.name ?? `${skin.name} (kopia)`.slice(0, 60), oninput: scheduleDraft });
  const folderInput = h("input", { value: draft?.folder ?? (skin.folder || folderInfo.default), list: "editor-folders", oninput: scheduleDraft });
  const modelSelect = h("select", { onchange: () => setModel(modelSelect.value) },
    h("option", { value: "classic" }, "Klasyczny (Steve)"), h("option", { value: "slim" }, "Smukły (Alex)"));
  const saveButton = h("button", { type: "submit", class: "primary", disabled: !status.can_write }, "Zapisz jako nowy skin");
  const convertButton = h("button", { type: "button", onclick: convert, title: "Doda osobne lewe kończyny i drugą warstwę" }, "Konwertuj do 64×64");
  const resetButton = h("button", { type: "button", onclick: reset }, "Zacznij od oryginału");
  const result = h("div");
  const sizeInfo = h("span");

  const draftNotice = draft && h("div", { class: "alert draft" },
    h("span", {}, `Przywrócono niezapisany szkic z ${formatDate(draft.at) || "poprzedniego razu"}.`),
    h("button", { type: "button", onclick: reset }, "Zacznij od oryginału"));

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

  function syncTexture() {
    if (texture.width !== buffer.width || texture.height !== buffer.height) {
      texture.width = buffer.width;
      texture.height = buffer.height;
    }
    texture.getContext("2d").putImageData(new ImageData(buffer.bytes, buffer.width, buffer.height), 0, 0);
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
    context.imageSmoothingEnabled = false;
    context.drawImage(texture, 0, 0, width, height);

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
    if (gridBox.checked && zoom >= 8) {
      context.beginPath();
      for (let x = 0; x <= buffer.width; x++) {
        context.moveTo(Math.round(x * zoom) + 0.5, 0);
        context.lineTo(Math.round(x * zoom) + 0.5, height);
      }
      for (let y = 0; y <= buffer.height; y++) {
        context.moveTo(0, Math.round(y * zoom) + 0.5);
        context.lineTo(width, Math.round(y * zoom) + 0.5);
      }
      context.strokeStyle = "rgba(255, 255, 255, .09)";
      context.stroke();
    }
    for (const region of layout.regions) {
      context.strokeStyle = filtered && matches(region, selection) ? "#63c46f" : "rgba(255, 255, 255, .35)";
      context.strokeRect(Math.round(region.x * zoom) + 0.5, Math.round(region.y * zoom) + 0.5,
        Math.round(region.w * zoom), Math.round(region.h * zoom));
    }

    if (hover) {
      const outline = ([x, y], color) => {
        context.strokeStyle = color;
        context.lineWidth = 2;
        context.strokeRect(x * zoom, y * zoom, zoom, zoom);
      };
      outline(hover, "#ffffff");
      const other = mirrored && mirrorPoint(layout, ...hover);
      if (other) outline(other, "#e3b341");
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
      viewer.load(texture, model);
    }, 100);
  }

  /** Po każdej zmianie pikseli. */
  function changed() {
    syncTexture();
    requestDraw();
    refreshPreview();
  }

  // ---------------------------------------------------------------- stan

  function setTool(next) {
    tool = next;
    toolButtons.forEach((button) => button.classList.toggle("active", button.dataset.tool === tool));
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

  /** Dopasowuje przyciski do wymiarów i modelu bieżącego obrazu. */
  function syncLayout() {
    layout = buildLayout(table, buffer.width, buffer.height, model);
    const standard = isStandard(buffer.width, buffer.height);
    const legacy = standard && buffer.width !== buffer.height;
    for (const option of partSelect.options) {
      option.disabled = Boolean(option.value) && !layout.regions.some((region) => region.part === option.value);
      if (option.disabled && selection.part === option.value) selection.part = partSelect.value = "";
    }
    for (const element of [partSelect, faceSelect, layerSelect, mirrorButton]) element.disabled = !standard;
    if (!standard) {
      mirrored = false;
      mirrorButton.classList.remove("active");
    }
    modelSelect.value = legacy ? "classic" : model;
    modelSelect.disabled = legacy;
    convertButton.hidden = !legacy;
    sizeInfo.textContent = `Wymiary: ${sizeLabel(buffer.width, buffer.height)}.`
      + (standard ? "" : " Nietypowe wymiary: bez podziału na części i bez podglądu 3D.");
  }

  function updateHistoryButtons() {
    undoButton.disabled = !history.done.length;
    redoButton.disabled = !history.undone.length;
  }

  function edited() {
    updateHistoryButtons();
    paletteBox.replaceChildren(...palette(buffer).map(swatch));
    scheduleDraft();
  }

  function setModel(next) {
    if (next === model) return;
    model = next;
    syncLayout();
    viewer.load(texture, model);
    requestDraw();
    scheduleDraft();
  }

  function writeDraft() {
    clearTimeout(draftTimer);
    draftTimer = null;
    try {
      if (buffer.equals(original) && model === originalModel) localStorage.removeItem(draftKey);
      else {
        localStorage.setItem(draftKey, JSON.stringify({
          width: buffer.width, height: buffer.height, model, name: nameInput.value, folder: folderInput.value,
          data: toBase64(buffer.bytes), at: new Date().toISOString(),
        }));
      }
    } catch {
      if (!draftWarned) toast("Nie udało się zapisać szkicu w przeglądarce. Zapisz skin przed wyjściem.", true);
      draftWarned = true;
    }
  }

  function scheduleDraft() {
    clearTimeout(draftTimer);
    draftTimer = setTimeout(writeDraft, 500);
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
    for (const [x, y] of line(previous || point, point)) {
      paint(layout, stroke, x, y, fromHex(colour), { selection, mirror: mirrored, erase: tool === "eraser" });
    }
    previous = point;
    changed();
  }

  function pick([x, y]) {
    const value = buffer.pixels[y * buffer.width + x];
    if (alphaOf(value) === 0) return toast("Ten piksel jest przezroczysty.");
    setColour(toHex(value));
    if (tool === "picker") setTool("pencil");
  }

  /** Zmiana całego obrazu (konwersja, powrót do oryginału), którą też da się cofnąć. */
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
    toast("Zamieniono na 64×64: lewa ręka i noga to lustro prawych.");
  }

  function reset() {
    draftNotice?.remove();
    result.replaceChildren();
    model = originalModel;
    nameInput.value = `${skin.name} (kopia)`.slice(0, 60);
    if (buffer.equals(original)) {
      syncLayout();
      viewer.load(texture, model);
      scheduleDraft();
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
    board.focus();
    board.setPointerCapture(event.pointerId);
    const point = texelAt(event);
    if (spaceHeld || event.button !== 0 || !point) { // przesuwanie widoku
      panning = { x: event.clientX - view.x, y: event.clientY - view.y };
      board.classList.add("panning");
      return;
    }
    if (event.altKey || tool === "picker") return pick(point);
    stroke = new Stroke(buffer);
    if (tool === "fill") {
      const refused = fill(layout, stroke, point, fromHex(colour), { selection, mirror: mirrored });
      if (refused) toast("To miejsce jest poza wybranym obszarem.");
      finishStroke();
      return changed();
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
    if (!stroke) return;
    if (point) paintTo(point);
    else previous = null; // po powrocie na teksturę nie ciągnij kreski przez pół obrazu
  });

  const release = () => {
    panning = null;
    if (!spaceHeld) board.classList.remove("panning");
    if (stroke) finishStroke();
  };
  board.addEventListener("pointerup", release);
  board.addEventListener("pointercancel", release);
  board.addEventListener("pointerleave", () => { hover = null; requestDraw(); });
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
    } else if (event.altKey) {
      if (!hover) return;
    } else if (key === "m") {
      toggleMirror();
    } else {
      const chosen = TOOLS.find(([, , shortcut]) => shortcut === key);
      if (!chosen) return;
      setTool(chosen[0]);
    }
    event.preventDefault();
  }

  function onKeyUp(event) {
    if (event.key === "Alt" && hover) event.preventDefault(); // nie otwieraj menu przeglądarki
    if (event.code !== "Space") return;
    spaceHeld = false;
    if (!panning) board.classList.remove("panning");
  }

  // ---------------------------------------------------------------- zapis

  async function save(event) {
    event.preventDefault();
    const name = nameInput.value.trim();
    if (!name) return nameInput.focus();
    if (buffer.equals(original)) {
      return result.replaceChildren(h("p", { class: "muted" }, "To ten sam skin co oryginał — najpierw coś zmień."));
    }
    saveButton.disabled = true;
    result.replaceChildren(h("p", { class: "muted" }, "Wysyłam…"));
    try {
      const sent = await postJson("/api/import/pixels", {
        width: buffer.width, height: buffer.height, data: toBase64(buffer.bytes), name,
        folder: folderInput.value.trim(), model: modelSelect.value, parent: skin.id,
      });
      clearTimeout(draftTimer); // te piksele są już w repo, szkic nie jest potrzebny
      draftTimer = null;
      localStorage.removeItem(draftKey);
      draftNotice?.remove();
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
  root.replaceChildren(
    h("h1", {}, `Edycja: ${skin.name}`),
    draftNotice || "",
    h("div", { class: "editor" },
      h("div", {},
        h("div", { class: "toolbar" },
          toolButtons, separator(), mirrorButton, separator(), undoButton, redoButton, separator(),
          h("label", {}, gridBox, " Siatka"),
          h("button", { type: "button", onclick: () => { view.fitted = false; requestDraw(); } }, "Dopasuj widok")),
        h("div", { class: "toolbar" }, h("span", { class: "muted" }, "Maluj tylko:"), partSelect, faceSelect, layerSelect),
        board,
        h("p", { class: "muted hint" },
          "Kółko myszy: przybliżanie · spacja i przeciąganie: przesuwanie · Alt+klik: pobranie koloru. ",
          "Oryginał się nie zmieni. ", sizeInfo)),
      h("div", { class: "side" },
        h("div", { class: "panel" }, viewer.element),
        h("div", { class: "panel" },
          h("div", { class: "row center" }, colourInput, colourLabel),
          h("p", { class: "muted label" }, "Ostatnie kolory"), recentBox,
          h("p", { class: "muted label" }, "Kolory tego skina"), paletteBox),
        h("form", { class: "panel", onsubmit: save },
          status.can_write ? "" : h("p", { class: "error" }, "Brak klucza: nie można zapisać. Wpisz :klucz w czarnym oknie programu."),
          h("label", { class: "field" }, h("span", {}, "Nazwa nowego skina"), nameInput),
          h("label", { class: "field" }, h("span", {}, "Folder"), folderInput),
          h("datalist", { id: "editor-folders" }, folderInfo.folders.map((folder) => h("option", { value: folder }))),
          h("label", { class: "field" }, h("span", {}, "Model"), modelSelect),
          h("div", { class: "actions" }, saveButton, convertButton, resetButton),
          result))));

  setTool(tool);
  syncLayout();
  syncTexture();
  viewer.load(texture, model);
  recentBox.replaceChildren(...recent.map(swatch));
  paletteBox.replaceChildren(...palette(buffer).map(swatch));
  updateHistoryButtons();

  const flush = () => { if (draftTimer) writeDraft(); };
  const observer = new ResizeObserver(() => { view.fitted = false; requestDraw(); });
  observer.observe(board);
  document.addEventListener("keydown", onKeyDown);
  document.addEventListener("keyup", onKeyUp);
  window.addEventListener("beforeunload", flush);

  return () => {
    flush();
    observer.disconnect();
    document.removeEventListener("keydown", onKeyDown);
    document.removeEventListener("keyup", onKeyUp);
    window.removeEventListener("beforeunload", flush);
    cancelAnimationFrame(frame);
    clearTimeout(previewTimer);
    viewer.dispose();
  };
}
