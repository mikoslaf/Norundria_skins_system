// Modele mobów dla podglądu 3D, bez przeglądarki. Uruchomienie: node --test tests/js/mobs.test.mjs
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { test } from "node:test";

import {
  boxArrays, boxQuads, hasOverlay, index, modelBounds, rotation, swingAngle,
} from "../../norundria_skins/web/static/js/mob-models.js";

const data = JSON.parse(readFileSync(new URL("../../norundria_skins/web/static/mob-models.json", import.meta.url), "utf8"));
const mobs = index(data);
const model = (id) => mobs.models.find((candidate) => candidate.id === id);
const close = (actual, expected) => actual.forEach((value, i) => assert.ok(Math.abs(value - expected[i]) < 1e-9,
  `${actual} zamiast ${expected}`));

test("indeks: nazwy po polsku, model dla każdego identyfikatora i postacie-gracze", () => {
  assert.equal(mobs.entityName("minecraft:pig"), "Świnia");
  assert.equal(mobs.entityName("betteranimalsplus:moose"), "betteranimalsplus:moose"); // nieznany: sam identyfikator
  assert.equal(mobs.modelFor("minecraft:cave_spider").id, "spider");
  assert.equal(mobs.modelFor(""), null);
  assert.equal(mobs.modelFor("minecraft:dolphin"), null);
  assert.equal(mobs.playerModel("customnpcs:customnpcalex"), "slim");
  assert.equal(mobs.playerModel("minecraft:pig"), null);
});

test("lista mobów: każdy raz, alfabetycznie po polsku", () => {
  const entities = mobs.entities();
  assert.equal(new Set(entities.map((item) => item.entity)).size, entities.length);
  const names = entities.map((item) => item.name);
  assert.deepEqual(names, [...names].sort((a, b) => a.localeCompare(b, "pl")));
  assert.ok(names.indexOf("Szlam") < names.indexOf("Świnia") && names.indexOf("Świnia") < names.indexOf("Topielec"));
  assert.ok(entities.every((item) => item.model.entities[item.entity] === item.name));
});

test("ściany prostopadłościanu w kolejności z gry, także odbite", () => {
  const [, up, , north] = boxQuads({ uv: [0, 0], from: [0, 0, 0], size: [8, 8, 8] });
  assert.deepEqual(north.points, [[8, 0, 0], [0, 0, 0], [0, 8, 0], [8, 8, 0]]);
  assert.deepEqual(north.uvs, [[16, 8], [8, 8], [8, 16], [16, 16]]);
  assert.deepEqual(north.normal, [0, 0, -1]);
  assert.deepEqual(up.uvs, [[24, 8], [16, 8], [16, 0], [24, 0]]); // spód ma odwrócone v
  const mirrored = boxQuads({ uv: [0, 0], from: [0, 0, 0], size: [8, 8, 8], mirror: true });
  assert.deepEqual(mirrored[3].points, [[0, 8, 0], [8, 8, 0], [8, 0, 0], [0, 0, 0]]);
  assert.deepEqual(mirrored[3].uvs, [[16, 16], [8, 16], [8, 8], [16, 8]]);
  assert.deepEqual(mirrored[2].normal, [1, 0, 0]); // ściana „zachodnia” po odbiciu leży po stronie +x
});

test("powiększenie (inflate) rośnie bryła, ale nie tekstura", () => {
  const plain = boxQuads({ uv: [0, 0], from: [0, 0, 0], size: [2, 2, 2] });
  const grown = boxQuads({ uv: [0, 0], from: [0, 0, 0], size: [2, 2, 2], inflate: 0.5 });
  assert.deepEqual(grown[3].points, [[2.5, -0.5, -0.5], [-0.5, -0.5, -0.5], [-0.5, 2.5, -0.5], [2.5, 2.5, -0.5]]);
  assert.deepEqual(grown.map((quad) => quad.uvs), plain.map((quad) => quad.uvs));
});

test("tablice dla three.js: uv od 0 do 1 z v od dołu, dwa trójkąty na ścianę", () => {
  const arrays = boxArrays({ uv: [0, 0], from: [0, 0, 0], size: [8, 8, 8] }, [64, 32]);
  assert.equal(arrays.positions.length, 6 * 4 * 3);
  assert.equal(arrays.normals.length, 6 * 4 * 3);
  assert.equal(arrays.indices.length, 6 * 2 * 3);
  const north = 3 * 4 * 2; // czwarta ściana, po 2 liczby uv na wierzchołek
  assert.deepEqual(arrays.uvs.slice(north, north + 2), [16 / 64, 1 - 8 / 32]);
  assert.deepEqual(arrays.indices.slice(0, 6), [0, 1, 2, 0, 2, 3]);
});

test("obrót jak w grze: najpierw X, potem Y, potem Z", () => {
  const apply = (matrix, vector) => matrix.map((row) => row.reduce((sum, value, k) => sum + value * vector[k], 0));
  close(apply(rotation([90, 0, 0]), [0, 1, 0]), [0, 0, 1]);
  close(apply(rotation([0, 90, 0]), [1, 0, 0]), [0, 0, -1]);
  close(apply(rotation([90, 90, 0]), [0, 1, 0]), [1, 0, 0]); // X przenosi y na z, potem Y przenosi z na x
  close(apply(rotation(), [1, 2, 3]), [1, 2, 3]);
});

test("mob stoi na ziemi, głową w stronę +z", () => {
  const pig = modelBounds(model("pig"));
  close([pig.min[1], pig.max[1]], [0, 16]);
  assert.ok(pig.max[2] > 10); // ryjek z przodu
  for (const candidate of mobs.models) {
    const { min, max } = modelBounds(candidate);
    assert.ok(Math.abs(min[1]) < 1.5, `${candidate.id} wisi nad ziemią albo jest pod nią: ${min[1]}`);
    assert.ok(max[1] > min[1] && max[0] > min[0] && max[2] > min[2], candidate.id);
  }
});

test("ukryte części nie liczą się do rozmiaru, zmniejszone są mniejsze", () => {
  const slime = modelBounds(model("slime")); // zewnętrzną galaretę rysuje gra swoją teksturą
  close([slime.max[1]], [7]);
  const npcSlime = modelBounds(model("npcslime")); // galareta 16³ w skali 0,5
  close([npcSlime.min[0], npcSlime.max[0], npcSlime.max[1]], [-4, 4, 8]);
});

test("druga warstwa do ukrycia tylko tam, gdzie model ją ma", () => {
  assert.equal(hasOverlay(model("villager")), true);
  assert.equal(hasOverlay(model("zombie")), true);
  assert.equal(hasOverlay(model("pig")), false);
  assert.equal(hasOverlay(model("horse")), false); // siodło i uzda są schowane, więc nie ma czego przełączać
});

test("nogi w chodzie: druga para pół kroku później", () => {
  assert.equal(swingAngle(0, 0, 0.5), 0);
  assert.ok(Math.abs(swingAngle(0, Math.PI / 12, 0.5) - 0.5) < 1e-12);
  assert.ok(Math.abs(swingAngle(1, Math.PI / 12, 0.5) + 0.5) < 1e-12);
});
