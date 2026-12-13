// Logika edytora (układ tekstury i malowanie). Uruchomienie: node --test tests/js/editor.test.mjs
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { test } from "node:test";

import {
  History, PixelBuffer, Stroke, TRANSPARENT, alphaOf, fill, fromBase64, fromHex, line, paint, palette, rgba, toBase64,
  toHex, toModern,
} from "../../norundria_skins/web/static/js/paint.js";
import { buildLayout, matches, mirrorPoint } from "../../norundria_skins/web/static/js/skin-layout.js";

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
