// Przebarwianie i kolory frakcji (bez przeglądarki). Uruchomienie: node --test tests/js/recolor.test.mjs
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { test } from "node:test";

import { MAX_NAME, withColour, withoutColour } from "../../norundria_skins/web/static/js/factions.js";
import { PixelBuffer, Stroke, alphaOf, brush, rescale, rgba, toHex } from "../../norundria_skins/web/static/js/paint.js";
import {
  GRAY, MaskStroke, NEUTRAL, affectedFlags, anchorOf, applyRecolour, chosenColours, collapsedShare, colourGroups,
  fromOklch, hueGap,
  isNeutral, rangeLimits, recolourMap, sample, scopeFlags, stripColours, toOklch,
} from "../../norundria_skins/web/static/js/recolor.js";
import { PART_GROUPS, PART_NAMES, buildLayout, matches } from "../../norundria_skins/web/static/js/skin-layout.js";

const table = JSON.parse(readFileSync(new URL("../../norundria_skins/web/static/skin-layout.json", import.meta.url)));
const layout = buildLayout(table, 64, 64, "classic");
const at = (buffer, x, y) => buffer.pixels[y * buffer.width + x];

function fillPart(buffer, part, layer, colour) {
  for (const region of layout.regions) {
    if (region.part !== part || region.layer !== layer) continue;
    for (let y = region.y; y < region.y + region.h; y++) {
      for (let x = region.x; x < region.x + region.w; x++) buffer.pixels[y * 64 + x] = colour(x, y, region);
    }
  }
}

/** Skin jak malowany ręcznie: czerwone ubranie z szumem, blada twarz w podobnym odcieniu i brązowy pas. */
function noisySkin() {
  const buffer = new PixelBuffer(64, 64);
  let seed = 12345;
  const random = () => ((seed = (seed * 1103515245 + 12345) >>> 0) / 2 ** 32);
  const jitter = (value, spread) => Math.max(0, Math.min(255, Math.round(value + (random() * 2 - 1) * spread)));
  const cloth = () => {
    const shade = 0.6 + random() * 0.6;
    return rgba(jitter(150 * shade, 18), jitter(35 * shade, 10), jitter(35 * shade, 10));
  };
  for (const part of ["body", "rightArm", "leftArm"]) fillPart(buffer, part, "inner", cloth);
  fillPart(buffer, "head", "inner", () => rgba(jitter(205, 12), jitter(165, 12), jitter(150, 12)));
  for (let x = 20; x < 28; x++) for (const y of [26, 27]) buffer.pixels[y * 64 + x] = rgba(110, 70, 40);
  return buffer;
}

const clothPixels = (callback) => {
  for (const region of layout.regions) {
    if (!["body", "rightArm", "leftArm"].includes(region.part) || region.layer !== "inner") continue;
    for (let y = region.y; y < region.y + region.h; y++) {
      for (let x = region.x; x < region.x + region.w; x++) {
        if (region.part === "body" && region.face === "front" && (y === 26 || y === 27)) continue; // pas
        callback(x, y);
      }
    }
  }
};

test("OKLCH: kolor wraca dokładnie ten sam", () => {
  for (let red = 0; red < 256; red += 15) {
    for (let green = 0; green < 256; green += 15) {
      for (let blue = 0; blue < 256; blue += 15) {
        const value = rgba(red, green, blue, 200);
        const { L, C, h } = toOklch(value);
        assert.equal(fromOklch(L, C, h, 200), value, toHex(value));
      }
    }
  }
  assert.ok(toOklch(rgba(255, 255, 255)).L > 0.999 && toOklch(rgba(0, 0, 0)).L < 0.001);
  assert.ok(toOklch(rgba(128, 128, 128)).C < GRAY);
  assert.equal(hueGap(350, 10), 20);
  assert.equal(hueGap(10, 190), 180);
});

test("OKLCH: za mocny kolor traci nasycenie, a nie jasność", () => {
  const value = fromOklch(0.5, 0.5, 150); // tak nasyconej zieleni ekran nie pokaże
  const result = toOklch(value);
  assert.ok(Math.abs(result.L - 0.5) < 0.01, `jasność ${result.L}`);
  assert.ok(result.C > 0.05 && result.C < 0.5);
  assert.ok(hueGap(result.h, 150) < 2);
});

test("przebarwienie: kliknięty odcień dostaje dokładnie nowy kolor, cieniowanie zostaje", () => {
  const shades = [rgba(60, 12, 12), rgba(110, 25, 25), rgba(160, 40, 38), rgba(205, 90, 80, 128)];
  const anchor = shades[1];
  const target = rgba(47, 95, 200);
  const mapping = recolourMap(shades, anchor, target);
  assert.equal(mapping.get(anchor), target);
  const before = shades.map((value) => toOklch(value).L);
  const after = shades.map((value) => toOklch(mapping.get(value)).L);
  for (let index = 1; index < shades.length; index++) {
    assert.ok(before[index] > before[index - 1] && after[index] > after[index - 1], "ciemniejsze zostają ciemniejsze");
  }
  for (const value of shades) assert.ok(hueGap(toOklch(mapping.get(value)).h, toOklch(target).h) < 12, toHex(value));
  assert.equal(alphaOf(mapping.get(shades[3])), 128); // przezroczystość zostaje
});

test("przebarwienie: bez zmiany nic nie robi, czerń i biel zostają", () => {
  const red = rgba(150, 30, 30);
  assert.equal(recolourMap([red], red, red).size, 0);
  assert.equal(recolourMap([red], undefined, rgba(0, 0, 255)).size, 0);
  const mapping = recolourMap([rgba(0, 0, 0), red, rgba(255, 255, 255)], red, rgba(40, 80, 200));
  assert.equal(mapping.get(rgba(0, 0, 0)), rgba(0, 0, 0));
  assert.equal(mapping.get(rgba(255, 255, 255)), rgba(255, 255, 255));
});

test("przebarwienie: szary koloryzujemy, a na szary zmieniamy bez odcienia", () => {
  const grays = [rgba(60, 60, 60), rgba(120, 120, 120), rgba(190, 190, 190)];
  const gold = rgba(200, 150, 40);
  const colourized = recolourMap(grays, grays[1], gold);
  assert.equal(colourized.get(grays[1]), gold);
  for (const value of grays) {
    const result = toOklch(colourized.get(value));
    assert.ok(result.C > 0.03 && hueGap(result.h, toOklch(gold).h) < 8, toHex(colourized.get(value)));
  }
  const reds = [rgba(90, 20, 20), rgba(150, 35, 35)];
  const gray = rgba(128, 128, 128);
  const greyed = recolourMap(reds, reds[1], gray);
  for (const value of reds) assert.ok(toOklch(greyed.get(value)).C < 0.005);
  // Koloryzuj: wszystkie zaznaczone w jednym odcieniu, także kolorowe
  const mixed = [rgba(150, 35, 35), rgba(150, 120, 30)];
  const single = recolourMap(mixed, mixed[0], rgba(40, 80, 200), { ...NEUTRAL, colorize: true });
  assert.ok(hueGap(toOklch(single.get(mixed[0])).h, toOklch(single.get(mixed[1])).h) < 3);
});

test("przebarwienie: ostrzeżenie, gdy cienie zleją się w czerń albo światła w biel", () => {
  const shades = [rgba(90, 20, 20), rgba(150, 35, 35), rgba(200, 70, 60)];
  const counts = new Map(shades.map((value) => [value, 10]));
  const gray = (value) => rgba(value, value, value);
  const black = collapsedShare(shades, recolourMap(shades, shades[1], gray(0)), counts);
  assert.ok(black.dark > 0.6 && black.light === 0, JSON.stringify(black)); // cień i kotwica w jedną czerń
  const white = collapsedShare(shades, recolourMap(shades, shades[1], gray(255)), counts);
  assert.ok(white.light > 0.6 && white.dark === 0, JSON.stringify(white));
  // najciemniejszy odcień jako kotwica: czerń dostaje tylko on, reszta jaśnieje, nic się nie zlewa
  assert.deepEqual(collapsedShare(shades, recolourMap(shades, shades[0], gray(0)), counts), { dark: 0, light: 0 });
  assert.deepEqual(collapsedShare(shades, recolourMap(shades, shades[1], rgba(40, 80, 200)), counts), { dark: 0, light: 0 });
  // czerń, która już była czarna, się nie liczy
  const outline = [gray(0), ...shades];
  const kept = collapsedShare(outline, recolourMap(outline, shades[1], rgba(40, 80, 200)), new Map(outline.map((v) => [v, 10])));
  assert.equal(kept.dark, 0);
});

test("przebarwienie: suwaki odcienia, nasycenia, jasności i kontrastu", () => {
  const shades = [rgba(90, 20, 20), rgba(150, 35, 35), rgba(200, 70, 60)];
  const anchor = shades[1];
  const plain = recolourMap(shades, anchor, anchor, { ...NEUTRAL, hue: 120 });
  assert.ok(hueGap(toOklch(plain.get(anchor)).h, toOklch(anchor).h + 120) < 3);
  const pale = recolourMap(shades, anchor, anchor, { ...NEUTRAL, saturation: -100 });
  assert.ok(toOklch(pale.get(anchor)).C < 0.005);
  const lighter = recolourMap(shades, anchor, anchor, { ...NEUTRAL, lightness: 20 });
  assert.ok(Math.abs(toOklch(lighter.get(anchor)).L - toOklch(anchor).L - 0.2) < 0.01);
  const spread = (mapping) => toOklch(mapping.get(shades[2])).L - toOklch(mapping.get(shades[0])).L;
  const flat = recolourMap(shades, anchor, anchor, { ...NEUTRAL, contrast: 50 });
  const strong = recolourMap(shades, anchor, anchor, { ...NEUTRAL, contrast: 150 });
  assert.ok(spread(flat) < spread(strong));
  assert.ok(isNeutral(NEUTRAL) && !isNeutral({ ...NEUTRAL, contrast: 120 }));
});

test("zasięg: wybór „Maluj tylko”, tylko używane ściany i pomalowane pędzlem miejsce", () => {
  const all = scopeFlags(layout, {});
  assert.equal(all[0], 0); // lewy górny róg tekstury nie należy do żadnej ściany
  assert.equal(all[8 * 64 + 8], 1); // przód głowy
  const body = scopeFlags(layout, { part: "body" });
  assert.equal(body[8 * 64 + 8], 0);
  assert.equal(body[20 * 64 + 20], 1);
  const mask = new Uint8Array(64 * 64);
  mask[20 * 64 + 21] = 1;
  const brushed = scopeFlags(layout, { part: "body" }, mask);
  assert.deepEqual([brushed[20 * 64 + 20], brushed[20 * 64 + 21]], [0, 1]);
  const odd = buildLayout(table, 100, 50, "classic"); // nietypowe wymiary: cały obraz
  assert.ok(scopeFlags(odd, {}).every((flag) => flag === 1));
});

test("kilka części naraz w wyborze „Maluj tylko”", () => {
  const arm = layout.regions.find((region) => region.part === "leftArm");
  const head = layout.regions.find((region) => region.part === "head");
  assert.ok(matches(arm, { part: "body,rightArm,leftArm" }));
  assert.ok(!matches(head, { part: "body,rightArm,leftArm" }));
  assert.ok(matches(arm, { part: "leftArm", layer: "" }) && !matches(arm, { part: "body" }));
  for (const key of Object.keys(PART_GROUPS)) {
    assert.ok(key.split(",").every((part) => part in PART_NAMES), key);
  }
});

test("grupy: szum w materiale razem, blada twarz i pas osobno", () => {
  const buffer = noisySkin();
  const info = colourGroups(buffer, layout, scopeFlags(layout, {}), 50);
  const cloth = info.groupOf.get(at(buffer, 24, 22));
  let inside = 0;
  let total = 0;
  clothPixels((x, y) => {
    total++;
    if (info.groupOf.get(at(buffer, x, y)) === cloth) inside++;
  });
  assert.equal(inside, total, "cały materiał w jednej grupie");
  assert.notEqual(info.groupOf.get(at(buffer, 10, 10)), cloth, "twarz osobno");
  assert.notEqual(info.groupOf.get(at(buffer, 22, 26)), cloth, "pas osobno");
  assert.equal(info.groups[0].colours.includes(at(buffer, 24, 22)), true, "największa grupa pierwsza");
  assert.equal(info.total, info.groups.reduce((sum, group) => sum + group.count, 0));
  const colours = info.groups[0].colours;
  for (let index = 1; index < colours.length; index++) {
    assert.ok(info.lch.get(colours[index]).L >= info.lch.get(colours[index - 1]).L, "od najciemniejszego");
  }
  // Duży zakres łączy luźniej (pas dołącza), mały dzieli bardziej.
  const loose = colourGroups(buffer, layout, scopeFlags(layout, {}), 100);
  assert.equal(loose.groupOf.get(at(buffer, 22, 26)), loose.groupOf.get(at(buffer, 24, 22)));
  assert.ok(colourGroups(buffer, layout, scopeFlags(layout, {}), 0).groups.length > info.groups.length);
  assert.ok(rangeLimits(0).hue < rangeLimits(100).hue);
});

test("grupy: w HD wychodzą te same co w 64×64, w wybranym obszarze tylko jego kolory", () => {
  const buffer = noisySkin();
  const small = colourGroups(buffer, layout, scopeFlags(layout, {}), 50);
  const big = rescale(buffer, 256, 256);
  const bigLayout = buildLayout(table, 256, 256, "classic");
  const large = colourGroups(big, bigLayout, scopeFlags(bigLayout, {}), 50);
  const values = [...small.groupOf.keys()];
  for (const first of values) {
    for (const second of values.slice(0, 40)) {
      assert.equal(small.groupOf.get(first) === small.groupOf.get(second),
        large.groupOf.get(first) === large.groupOf.get(second));
    }
  }
  const headOnly = colourGroups(buffer, layout, scopeFlags(layout, { part: "head" }), 50);
  assert.equal(headOnly.groupOf.has(at(buffer, 24, 22)), false);
  assert.equal(headOnly.groupOf.has(at(buffer, 10, 10)), true);
});

test("grupy: obraz z bardzo wieloma kolorami też się liczy", () => {
  const buffer = new PixelBuffer(128, 128);
  buffer.pixels.forEach((_, index) => { buffer.pixels[index] = rgba(index % 256, (index >> 8) % 256, (index * 7) % 256); });
  const big = buildLayout(table, 128, 128, "classic");
  const info = colourGroups(buffer, big, scopeFlags(big, {}), 50);
  assert.ok(info.lch.size > 4000);
  for (const value of info.lch.keys()) assert.ok(info.groupOf.has(value));
  const empty = colourGroups(new PixelBuffer(64, 64), layout, scopeFlags(layout, {}), 50);
  assert.deepEqual([empty.groups.length, empty.total], [0, 0]);
});

test("zaznaczenie: grupy klikniętych kolorów bez odznaczonych, kotwica", () => {
  const buffer = noisySkin();
  const info = colourGroups(buffer, layout, scopeFlags(layout, {}), 50);
  const clicked = at(buffer, 24, 22);
  const chosen = chosenColours(info, [clicked]);
  assert.deepEqual([...chosen].sort(), [...info.groups[info.groupOf.get(clicked)].colours].sort());
  assert.equal(anchorOf(info, [clicked], chosen), clicked);
  const without = chosenColours(info, [clicked], new Set([clicked]));
  assert.equal(without.has(clicked), false);
  const fallback = anchorOf(info, [clicked], without); // kliknięty odznaczony: najczęstszy z pozostałych
  assert.ok(without.has(fallback));
  for (const value of without) assert.ok(info.counts.get(value) <= info.counts.get(fallback));
  assert.equal(chosenColours(info, [rgba(1, 2, 3)]).size, 0); // koloru nie ma w obszarze
});

test("zastosowanie: tylko w zasięgu, z cofaniem; przyciemnienie reszty", () => {
  const buffer = noisySkin();
  const flags = scopeFlags(layout, { part: "body" });
  const info = colourGroups(buffer, layout, scopeFlags(layout, {}), 50);
  const chosen = chosenColours(info, [at(buffer, 24, 22)]);
  const mapping = recolourMap(chosen, at(buffer, 24, 22), rgba(40, 80, 200), NEUTRAL, (value) => info.lch.get(value));
  const armBefore = at(buffer, 44, 22);
  const original = buffer.clone();
  const stroke = new Stroke(buffer);
  const count = applyRecolour(buffer, flags, mapping, (index, value) => stroke.set(index, value));
  assert.ok(count > 100);
  assert.equal(at(buffer, 44, 22), armBefore, "ręka poza wyborem bez zmian");
  assert.notEqual(at(buffer, 24, 22), at(original, 24, 22));
  assert.equal(at(buffer, 22, 26), at(original, 22, 26), "pas nie był zaznaczony");
  const change = stroke.finish();
  assert.equal(change.indices.length, count);
  change.indices.forEach((index, position) => { buffer.pixels[index] = change.before[position]; });
  assert.ok(buffer.equals(original));
  const affected = affectedFlags(buffer, flags, chosen);
  assert.equal(affected[22 * 64 + 24], 1);
  assert.equal(affected[22 * 64 + 44], 0);
  assert.equal(applyRecolour(buffer, flags, new Map()), 0);
});

test("pędzel przebarwiania zapisuje maskę: wybór obszaru i lustro jak przy malowaniu", () => {
  const mask = new Uint8Array(64 * 64);
  const stroke = new MaskStroke(mask);
  brush(layout, stroke, [44, 22], 1, 1, { selection: { part: "rightArm" }, mirror: true });
  assert.equal(mask[22 * 64 + 44], 1);
  assert.equal(mask.reduce((sum, flag) => sum + flag, 0), 2); // prawa ręka i jej lustro na lewej
  assert.ok(stroke.changed);
  brush(layout, stroke, [24, 22], 1, 1, { selection: { part: "rightArm" } });
  assert.equal(mask[22 * 64 + 24], 0); // tułów poza wyborem
  brush(layout, stroke, [44, 22], 1, 0, {});
  assert.equal(mask[22 * 64 + 44], 0); // zmazywanie
});

test("próbki na pasek: od najciemniejszego do najjaśniejszego, najwyżej tyle, ile się zmieści", () => {
  const colours = Array.from({ length: 50 }, (_, index) => index);
  const shown = sample(colours, 12);
  assert.equal(shown.length, 12);
  assert.deepEqual([shown[0], shown.at(-1)], [0, 49]);
  assert.deepEqual(sample([1, 2, 3], 12), [1, 2, 3]);
  assert.deepEqual([sample(colours, 1), sample(colours, 0)], [[25], []]);
});

test("pasek zaznaczonych: kotwica i odznaczone zawsze widać, nawet w tysiącu kolorów", () => {
  const colours = Array.from({ length: 1000 }, (_, index) => index);
  const shown = stripColours(colours, [517, 3, 998, 5000], 30);
  assert.equal(shown.length, 30);
  for (const value of [517, 3, 998]) assert.ok(shown.includes(value), String(value));
  assert.deepEqual(shown, [...shown].sort((a, b) => a - b)); // kolejność jak w kolejności wejściowej
  assert.deepEqual(stripColours([1, 2, 3], [undefined, 2], 30), [1, 2, 3]);
  assert.deepEqual(stripColours(colours, colours.slice(0, 50), 30), colours.slice(0, 30));
});

test("kolory frakcji: ta sama nazwa zmienia kolor, nowa dopisuje się na końcu", () => {
  const start = [{ name: "Granat straży", hex: "#1f3a8a" }];
  assert.deepEqual(withColour(start, "Zieleń elfów", "#2E8B57"),
    [{ name: "Granat straży", hex: "#1f3a8a" }, { name: "Zieleń elfów", hex: "#2e8b57" }]);
  assert.deepEqual(withColour(start, " granat STRAŻY ", "#000080"), [{ name: "granat STRAŻY", hex: "#000080" }]);
  assert.equal(withColour([], "x".repeat(80), "#000000")[0].name.length, MAX_NAME);
  assert.deepEqual(withoutColour(start, "GRANAT straży"), []);
  assert.deepEqual(withoutColour(start, "Inny"), start);
});
