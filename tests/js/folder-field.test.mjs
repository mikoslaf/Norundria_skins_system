// Podpowiedzi folderów przy dodawaniu skina, bez przeglądarki. Uruchomienie: node --test tests/js/folder-field.test.mjs
import assert from "node:assert/strict";
import { test } from "node:test";

import { cleanFolder, suggestedFolders } from "../../norundria_skins/web/static/js/folder-field.js";

const FOLDERS = ["gracze", "moby", "npc", "npc/kupcy", "npc/straz"];

test("folder zapisany tak jak przez program: małe litery, ukośniki, bez skins/", () => {
  assert.equal(cleanFolder("  NPC "), "npc");
  assert.equal(cleanFolder("npc\\Kupcy\\"), "npc/kupcy");
  assert.equal(cleanFolder("/skins/npc/"), "npc");
  assert.equal(cleanFolder("skins"), "skins"); // sam „skins” to zwykła nazwa folderu
  assert.equal(cleanFolder(""), "");
});

test("pole z istniejącym folderem albo puste: widać wszystkie foldery", () => {
  assert.deepEqual(suggestedFolders(FOLDERS, "npc"), FOLDERS); // folder domyślny wpisany z góry
  assert.deepEqual(suggestedFolders(FOLDERS, " Gracze "), FOLDERS);
  assert.deepEqual(suggestedFolders(FOLDERS, ""), FOLDERS);
});

test("wpisywanie zawęża podpowiedzi, a nowy folder nie ma żadnej", () => {
  assert.deepEqual(suggestedFolders(FOLDERS, "np"), ["npc", "npc/kupcy", "npc/straz"]);
  assert.deepEqual(suggestedFolders(FOLDERS, "KUP"), ["npc/kupcy"]);
  assert.deepEqual(suggestedFolders(FOLDERS, "zwierzeta"), []);
});
