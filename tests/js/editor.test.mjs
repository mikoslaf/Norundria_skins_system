// Logika edytora (układ tekstury i malowanie). Uruchomienie: node --test tests/js/editor.test.mjs
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { test } from "node:test";

import { DraftSaver, newest } from "../../norundria_skins/web/static/js/drafts.js";
import {
  History, PixelBuffer, Stroke, TRANSPARENT, alphaOf, brush, brushCorner, fill, fromBase64, fromHex, line, paint,
  palette, rescale, rgba, toBase64, toHex, toModern,
} from "../../norundria_skins/web/static/js/paint.js";
import {
  buildLayout, matches, mirrorPoint, scaleOf, standardSizes,
} from "../../norundria_skins/web/static/js/skin-layout.js";

const table = JSON.parse(readFileSync(new URL("../../norundria_skins/web/static/skin-layout.json", import.meta.url)));
const RED = rgba(255, 0, 0);
const BLUE = rgba(0, 0, 255);

const region = (layout, part, layer, face) =>
  layout.regions.find((r) => r.part === part && r.layer === layer && r.face === face);
const box = ({ x, y, w, h }) => [x, y, w, h];
const at = (buffer, x, y) => buffer.pixels[y * buffer.width + x];

test("64×64: 72 ściany, które się nie nakładają", () => {
  const layout = buildLayout(table, 64, 64, "classic");
  assert.equal(layout.regions.length, 72);
  const area = layout.regions.reduce((sum, r) => sum + r.w * r.h, 0);
  assert.equal(layout.map.filter((index) => index >= 0).length, area);
});

test("znane współrzędne z Minecrafta", () => {
  const layout = buildLayout(table, 64, 64, "classic");
  assert.deepEqual(box(region(layout, "head", "inner", "front")), [8, 8, 8, 8]);
  assert.deepEqual(box(region(layout, "head", "outer", "front")), [40, 8, 8, 8]);
  assert.deepEqual(box(region(layout, "body", "inner", "back")), [32, 20, 8, 12]);
  assert.deepEqual(box(region(layout, "rightArm", "inner", "front")), [44, 20, 4, 12]);
  assert.deepEqual(box(region(layout, "leftArm", "inner", "front")), [36, 52, 4, 12]);
  assert.deepEqual(box(region(layout, "rightLeg", "outer", "front")), [4, 36, 4, 12]);
  assert.deepEqual(box(region(layout, "leftLeg", "outer", "front")), [4, 52, 4, 12]);
});

test("model smukły ma ręce szerokości 3 px", () => {
  const layout = buildLayout(table, 64, 64, "slim");
  assert.deepEqual(box(region(layout, "rightArm", "inner", "front")), [44, 20, 3, 12]);
  assert.deepEqual(box(region(layout, "rightArm", "inner", "back")), [51, 20, 3, 12]);
  assert.deepEqual(box(region(layout, "leftArm", "inner", "left")), [39, 52, 4, 12]);
  assert.deepEqual(box(region(layout, "rightLeg", "inner", "front")), [4, 20, 4, 12]);
});

test("stary format i HD", () => {
  const legacy = buildLayout(table, 64, 32, "slim");
  assert.equal(legacy.regions.some((r) => r.part.startsWith("left")), false);
  assert.deepEqual([...new Set(legacy.regions.filter((r) => r.layer === "outer").map((r) => r.part))], ["head"]);
  assert.deepEqual(box(region(legacy, "rightArm", "inner", "front")), [44, 20, 4, 12]); // zawsze klasyczny
  const hd = buildLayout(table, 128, 128, "classic");
  assert.deepEqual(box(region(hd, "head", "inner", "front")), [16, 16, 16, 16]);
  assert.equal(buildLayout(table, 100, 50, "classic").regions.length, 0);
});

test("lustro: prawa strona na lewą i z powrotem", () => {
  for (const model of ["classic", "slim"]) {
    const layout = buildLayout(table, 64, 64, model);
    for (let y = 0; y < 64; y++) {
      for (let x = 0; x < 64; x++) {
        const other = mirrorPoint(layout, x, y);
        if (other) assert.deepEqual(mirrorPoint(layout, ...other), [x, y]);
      }
    }
  }
  const layout = buildLayout(table, 64, 64, "classic");
  assert.deepEqual(mirrorPoint(layout, 8, 8), [15, 8]);
  assert.deepEqual(mirrorPoint(layout, 0, 8), [23, 8]); // tył prawego boku ↔ tył lewego boku
  assert.deepEqual(mirrorPoint(layout, 44, 20), [39, 52]);
  assert.equal(mirrorPoint(layout, 0, 0), null);
});

test("malowanie: wybór obszaru, lustro i gumka tylko na zewnątrz", () => {
  const layout = buildLayout(table, 64, 64, "classic");
  const buffer = new PixelBuffer(64, 64);
  const stroke = new Stroke(buffer);
  const head = { part: "head", face: "", layer: "" };
  assert.equal(paint(layout, stroke, 20, 20, RED, { selection: head }), "outside");
  assert.equal(paint(layout, stroke, 8, 8, RED, { selection: head, mirror: true }), null);
  assert.equal(at(buffer, 8, 8), RED);
  assert.equal(at(buffer, 15, 8), RED);
  assert.equal(paint(layout, stroke, 8, 8, RED, { erase: true }), "inner");
  paint(layout, stroke, 40, 8, BLUE);
  assert.equal(paint(layout, stroke, 40, 8, BLUE, { erase: true }), null);
  assert.equal(at(buffer, 40, 8), TRANSPARENT);
  assert.equal(matches(undefined, { part: "", face: "", layer: "" }), true);
});

test("wiadro nie wychodzi poza ścianę", () => {
  const layout = buildLayout(table, 64, 64, "classic");
  const buffer = new PixelBuffer(64, 64);
  fill(layout, new Stroke(buffer), [10, 10], RED);
  assert.equal(buffer.pixels.filter((value) => value === RED).length, 64);
  assert.equal(at(buffer, 8, 8), RED);
  assert.equal(at(buffer, 16, 8), TRANSPARENT); // sąsiednia ściana
  fill(layout, new Stroke(buffer), [0, 0], BLUE); // nieużywany róg
  assert.equal(buffer.pixels.filter((value) => value === BLUE).length, 64);
});

test("cofanie i ponawianie", () => {
  const buffer = new PixelBuffer(64, 64);
  const history = new History(2);
  for (const [index, colour] of [[0, RED], [1, BLUE], [2, RED]]) {
    const stroke = new Stroke(buffer);
    stroke.set(index, colour);
    history.push(stroke.finish());
  }
  assert.equal(history.done.length, 2); // limit
  history.undo(buffer);
  history.undo(buffer);
  assert.equal(history.undo(buffer), null);
  assert.deepEqual([...buffer.pixels.slice(0, 3)], [RED, TRANSPARENT, TRANSPARENT]);
  history.redo(buffer);
  assert.equal(buffer.pixels[1], BLUE);
  const empty = new Stroke(buffer);
  empty.set(0, RED);
  assert.equal(empty.finish(), null); // bez zmian nie ma czego cofać
});

test("cofnięcie zmiany całego obrazu", () => {
  const before = new PixelBuffer(64, 32);
  const after = new PixelBuffer(64, 64);
  const history = new History();
  history.push({ replaced: true, before, after });
  assert.equal(history.undo(after), before);
  assert.equal(history.redo(before), after);
});

test("konwersja 64×32 → 64×64", () => {
  const old = new PixelBuffer(64, 32);
  old.pixels.fill(rgba(10, 20, 30)); // także „czapka” cała zamalowana
  old.pixels[20 * 64 + 44] = RED; // lewy górny piksel przodu prawej ręki
  old.pixels[20 * 64 + 4] = BLUE; // i prawej nogi
  const modern = toModern(table, old);
  assert.equal(modern.height, 64);
  assert.equal(at(modern, 44, 20), RED);
  assert.equal(at(modern, 39, 52), RED); // lustro po lewej
  assert.equal(at(modern, 23, 52), BLUE);
  assert.equal(at(modern, 40, 8), TRANSPARENT); // pełna czapka znika, jak w grze
  assert.equal(at(modern, 4, 40), TRANSPARENT); // nowa warstwa zewnętrzna jest pusta

  old.pixels[0 * 64 + 63] = TRANSPARENT; // jest przezroczystość: czapka zostaje
  assert.equal(alphaOf(at(toModern(table, old), 40, 8)), 255);
});

test("pomocnicze: kolory, base64, odcinek, paleta", () => {
  assert.equal(toHex(fromHex("#3c8c46")), "#3c8c46");
  const bytes = new Uint8ClampedArray(70000).map((_, index) => index % 251);
  assert.deepEqual(fromBase64(toBase64(bytes)), bytes);
  assert.deepEqual(line([0, 0], [3, 1]), [[0, 0], [1, 0], [2, 1], [3, 1]]);
  assert.deepEqual(line([5, 5], [5, 5]), [[5, 5]]);
  const buffer = new PixelBuffer(64, 64);
  buffer.pixels.fill(RED, 0, 10);
  buffer.pixels.fill(BLUE, 10, 12);
  assert.deepEqual(palette(buffer), ["#ff0000", "#0000ff"]);
});

// ---------------------------------------------------------------- HD

/** Losowy skin z kolorami w obu warstwach (także przezroczystymi o różnych barwach). */
function randomSkin(width, height, seed = 1) {
  const buffer = new PixelBuffer(width, height);
  let state = seed;
  for (let index = 0; index < buffer.pixels.length; index++) {
    state = (state * 1103515245 + 12345) >>> 0;
    buffer.pixels[index] = rgba(state & 255, (state >> 8) & 255, (state >> 16) & 255, state % 3 ? 255 : 0);
  }
  return buffer;
}

test("rozdzielczości HD: te same proporcje, skala względem 64×64", () => {
  assert.deepEqual(standardSizes(64, 64), [[64, 64], [128, 128], [256, 256], [512, 512], [1024, 1024]]);
  assert.deepEqual(standardSizes(256, 128).map(([w, h]) => `${w}×${h}`), ["64×32", "128×64", "256×128", "512×256", "1024×512"]);
  assert.deepEqual(standardSizes(100, 50), []);
  assert.deepEqual([scaleOf(64, 32), scaleOf(512, 512), scaleOf(100, 50)], [1, 8, 1]);
});

test("powiększenie do HD nie zmienia wyglądu, a zmniejszenie wraca do oryginału", () => {
  const skin = randomSkin(64, 64);
  for (const side of [128, 256, 1024]) {
    const hd = rescale(skin, side, side);
    const factor = side / 64;
    assert.equal(hd.width, side);
    for (const [x, y] of [[0, 0], [8, 8], [63, 63], [40, 21]]) {
      for (const [dx, dy] of [[0, 0], [factor - 1, factor - 1]]) {
        assert.equal(at(hd, x * factor + dx, y * factor + dy), at(skin, x, y)); // dokładnie, także przezroczyste
      }
    }
    assert.ok(rescale(hd, 64, 64).equals(skin));
  }
  const legacy = rescale(randomSkin(64, 32), 256, 128);
  assert.deepEqual([legacy.width, legacy.height], [256, 128]);
  assert.ok(rescale(rescale(legacy, 512, 256), 128, 64).equals(rescale(legacy, 128, 64)));
});

test("zmniejszenie: najczęstszy kolor kwadratu, przezroczyste liczą się razem", () => {
  const hd = new PixelBuffer(128, 128);
  const block = (x, y, values) => values.forEach((value, index) => {
    hd.pixels[(y + (index >> 1)) * 128 + x + (index & 1)] = value;
  });
  block(0, 0, [RED, BLUE, RED, rgba(1, 2, 3, 0)]);
  block(2, 0, [rgba(9, 9, 9, 0), rgba(5, 5, 5, 0), RED, BLUE]); // dwa różne przezroczyste wygrywają z RED i BLUE
  block(4, 0, [BLUE, RED, rgba(0, 0, 0, 0), rgba(7, 7, 7, 0)]);
  const small = rescale(hd, 64, 64);
  assert.equal(at(small, 0, 0), RED);
  assert.equal(at(small, 1, 0), rgba(9, 9, 9, 0)); // pierwszy z przezroczystych, z jego kolorem
  assert.equal(alphaOf(at(small, 2, 0)), 0);
});

test("pędzel w HD: kwadrat na siatce, granice wyboru i lustro", () => {
  const layout = buildLayout(table, 256, 256, "classic"); // skala 4
  const buffer = new PixelBuffer(256, 256);
  const stroke = new Stroke(buffer);
  assert.deepEqual(brushCorner([37, 38], 4), [36, 36]);
  brush(layout, stroke, [37, 38], 4, RED, { selection: { part: "head", face: "front", layer: "" }, mirror: true });
  // przód głowy zaczyna się w (32, 32); kwadrat 36–39 to jeden piksel skina 64×64 (9, 9)
  assert.equal(buffer.pixels.filter((value) => value === RED).length, 32);
  assert.equal(at(buffer, 36, 36), RED);
  assert.equal(at(buffer, 39, 39), RED);
  assert.equal(at(buffer, 40, 36), TRANSPARENT);
  assert.equal(at(buffer, 59, 36), RED); // lustro: (6, 9) w skali 64×64 to x 24–27 + 32
  assert.deepEqual(stroke.takeDirty(), { x: 36, y: 36, w: 24, h: 4 });
  assert.equal(stroke.takeDirty(), null);
  const change = stroke.finish();
  assert.equal(change.indices.length, 32);

  const edge = new Stroke(buffer); // kwadrat na granicy ściany: maluje tylko to, co w wyborze
  brush(layout, edge, [31, 32], 8, BLUE, { selection: { part: "head", face: "front", layer: "" } });
  assert.equal(buffer.pixels.filter((value) => value === BLUE).length, 0); // kwadrat 24–31 leży obok przodu
  brush(layout, edge, [33, 33], 8, BLUE, { selection: { part: "head", face: "front", layer: "" } });
  assert.equal(at(buffer, 33, 33), BLUE);
  assert.equal(at(buffer, 36, 36), BLUE); // nadpisany wcześniejszy RED
});

test("historia pilnuje pamięci, ale zostawia ostatni krok", () => {
  const history = new History(100, 12 * 10);
  const change = (count) => ({ indices: new Int32Array(count), before: new Uint32Array(count), after: new Uint32Array(count) });
  history.push(change(4));
  history.push(change(4));
  assert.equal(history.done.length, 2);
  history.push(change(4)); // 12 pikseli = 144 B > 120 B
  assert.equal(history.done.length, 2);
  history.push(change(50));
  assert.equal(history.done.length, 1);
  const big = new History(100, 10);
  big.push({ replaced: true, before: new PixelBuffer(64, 64), after: new PixelBuffer(128, 128) });
  assert.equal(big.done.length, 1);
});

test("paleta dużego HD liczy co któryś piksel", () => {
  const hd = rescale(randomSkin(64, 64, 7), 1024, 1024);
  assert.deepEqual(palette(hd), palette(randomSkin(64, 64, 7)));
});

// ---------------------------------------------------------------- szkice

const sleep = (ms) => new Promise((resolve) => setTimeout(resolve, ms));

/** Czeka na stan, a nie stały czas: zajęty komputer (i zegar Windows co ~15 ms) spóźnia timery.
 *  Krótkie sleep zostają tam, gdzie sprawdzamy, że coś się NIE stało, bo spóźnienie tego nie psuje. */
async function until(condition, label) {
  const end = Date.now() + 5000;
  while (!condition()) {
    if (Date.now() > end) throw new Error(`Nie doczekano się: ${label}`);
    await sleep(1);
  }
}

/** Po teście, także nieudanym, autozapis nie może działać dalej w tle, bo proces testów by się nie skończył. */
const stopAfter = (t, saver) => t.after(() => saver.discard());
const SAVER_TEST = { timeout: 20_000 }; // zawieszony test kończy się błędem, a nie wisi

test("szkic: wybór nowszej kopii", () => {
  const draft = (at, where, size = 1) => ({ at, where, width: size, height: 1, data: new Uint8ClampedArray(4) });
  assert.equal(newest([draft(5, "disk"), draft(9, "browser"), draft(7, "browser")]).where, "browser");
  assert.equal(newest([draft(9, "disk"), draft(9, "browser")]).where, "disk");
  assert.equal(newest([draft(3, "disk", 2), { where: "browser" }, null]), null); // niepełne dane się nie liczą
});

test("autozapis: po chwili, bez dwóch zapisów naraz, z ponowieniem po błędzie", SAVER_TEST, async (t) => {
  const writes = [];
  let running = 0;
  let fail = false;
  let started = () => {};
  const storage = {
    async save(record) {
      running++;
      assert.equal(running, 1);
      started();
      await sleep(15);
      running--;
      writes.push(record.value);
      return fail ? { disk: false, browser: false } : { disk: true, browser: true };
    },
    async remove() {
      writes.push("usunięto");
      return { disk: true, browser: true };
    },
  };
  let value = 0;
  const reports = [];
  const saver = new DraftSaver({
    id: "abc", delay: 5, storage, report: (state) => reports.push(state),
    snapshot: () => (value === 0 ? null : { at: value, value }),
  });
  stopAfter(t, saver);
  value = 1;
  const saving = new Promise((resolve) => { started = resolve; });
  saver.touch();
  saver.touch();
  assert.equal(saver.pending, true);
  await saving; // pierwszy zapis właśnie trwa
  value = 2; // zmiana w trakcie zapisu: zapisze się zaraz po nim
  saver.touch();
  await until(() => writes.length === 2 && !saver.pending, "drugi zapis");
  assert.deepEqual(writes, [1, 2]);
  assert.equal(reports.at(-1).disk, true);

  value = 0; // obraz jak oryginał: szkic zbędny
  saver.touch();
  await until(() => writes.at(-1) === "usunięto" && !saver.pending, "usunięcie szkicu");
  assert.equal(reports.at(-1).removed, true);

  fail = true;
  value = 3;
  saver.touch();
  await saver.flush();
  await sleep(1);
  assert.equal(saver.pending, true); // nie zapisało się nigdzie, więc zmiana dalej czeka
  fail = false;
  await saver.flush();
  await sleep(1);
  assert.equal(saver.pending, false);

  value = 4;
  saver.touch();
  const done = saver.flush();
  await saver.discard(); // czeka na trwający zapis, potem usuwa
  await done;
  assert.deepEqual(writes.slice(-2), [4, "usunięto"]);
  assert.equal(saver.pending, false);
});

test("autozapis: czas zmiany zamiast czasu zapisu, rosnący nawet przy cofniętym zegarze", async () => {
  const times = [];
  const future = Date.now() + 10 ** 9; // np. szkic sprzed przestawienia zegara
  const saver = new DraftSaver({
    id: "abc", delay: 1, changedAt: future, snapshot: (at) => ({ at }),
    storage: { save: async (record) => { times.push(record.at); return { disk: true }; }, remove: async () => {} },
  });
  saver.touch();
  await saver.flush();
  saver.touch(123); // przywrócony szkic zachowuje swój czas
  await saver.flush();
  assert.deepEqual(times, [future + 1, 123]);
});

/** Szkic, który zapisuje się na dysk tylko wtedy, gdy program działa (state.up). */
function saverWithProgram(state, options = {}) {
  return new DraftSaver({
    id: "abc", delay: 1, retry: 5, snapshot: (at) => ({ at }), ...options,
    storage: {
      save: async (record) => {
        state.saves.push(record.at);
        await sleep(state.slow || 0);
        return { disk: state.up, browser: state.browser ?? true };
      },
      remove: async () => ({ disk: true, browser: true }),
      alive: async () => {
        state.checks = (state.checks || 0) + 1;
        return state.up;
      },
    },
  });
}

test("autozapis: gdy program wróci, szkic z przeglądarki sam trafia na dysk", SAVER_TEST, async (t) => {
  const state = { up: false, saves: [] };
  const reports = [];
  const saver = saverWithProgram(state, { report: (report) => reports.push(report) });
  stopAfter(t, saver);
  saver.touch(100);
  await saver.flush();
  assert.equal(reports.at(-1).disk, false);
  assert.equal(saver.pending, false); // kopia w przeglądarce wystarczy: zamknięcie karty bez pytania
  await until(() => state.checks >= 2, "dwa sprawdzenia programu");
  assert.deepEqual(state.saves, [100]); // bez programu nie zapisuje w kółko tego samego
  state.up = true;
  await until(() => reports.at(-1).disk === true, "zapis na dysku");
  assert.deepEqual(state.saves, [100, 100]); // ten sam szkic z tym samym czasem
  const checks = state.checks;
  await sleep(30);
  assert.equal(state.checks, checks); // na dysku: koniec sprawdzania
});

test("autozapis: po porzuceniu szkicu i po wyjściu z edytora nie czeka na program", SAVER_TEST, async (t) => {
  for (const finish of ["discard", "close"]) {
    const state = { up: false, saves: [] };
    const saver = saverWithProgram(state);
    stopAfter(t, saver);
    saver.touch(1);
    await saver.flush();
    if (finish === "discard") await saver.discard();
    else saver.close();
    state.up = true;
    await sleep(30);
    assert.deepEqual(state.saves, [1], finish); // szkic porzucony np. w galerii nie wraca
  }
});

test("autozapis: porzucenie w trakcie nieudanego zapisu nie wskrzesza szkicu", SAVER_TEST, async (t) => {
  const state = { up: false, browser: false, slow: 5, saves: [] };
  const saver = saverWithProgram(state);
  stopAfter(t, saver);
  saver.touch(1);
  saver.flush();
  await saver.discard();
  await sleep(30);
  assert.deepEqual(state.saves, [1]);
  assert.equal(saver.pending, false);
});

test("autozapis: po wyjściu z edytora zapis, który nie udał się nigdzie, dalej się ponawia", SAVER_TEST, async (t) => {
  const state = { up: false, browser: false, saves: [] };
  const saver = saverWithProgram(state);
  stopAfter(t, saver);
  saver.touch(1);
  saver.flush();
  saver.close();
  await sleep(8);
  state.up = true;
  state.browser = true;
  await until(() => state.saves.length >= 2 && !saver.pending, "udany zapis po wyjściu z edytora");
  const saves = state.saves.length;
  await sleep(30);
  assert.equal(state.saves.length, saves);
});
