// Pomoce interfejsu bez przeglądarki. Uruchomienie: node --test tests/js/ui.test.mjs
import assert from "node:assert/strict";
import { test } from "node:test";

import { pageNumbers, plural } from "../../norundria_skins/web/static/js/ui.js";

test("strony: przy kilku stronach widać wszystkie numery", () => {
  assert.deepEqual(pageNumbers(1, 1), [1]);
  assert.deepEqual(pageNumbers(1, 2), [1, 2]);
  assert.deepEqual(pageNumbers(3, 7), [1, 2, 3, 4, 5, 6, 7]);
});

test("strony: przy wielu stronach pierwsza, ostatnia i sąsiedzi bieżącej", () => {
  assert.deepEqual(pageNumbers(1, 20), [1, 2, 3, null, 20]);
  assert.deepEqual(pageNumbers(10, 20), [1, null, 8, 9, 10, 11, 12, null, 20]);
  assert.deepEqual(pageNumbers(20, 20), [1, null, 18, 19, 20]);
});

test("strony: „…” nigdy nie zastępuje jednej strony", () => {
  assert.deepEqual(pageNumbers(5, 20), [1, 2, 3, 4, 5, 6, 7, null, 20]); // 2 zamiast „…” między 1 a 3
  assert.deepEqual(pageNumbers(16, 20), [1, null, 14, 15, 16, 17, 18, 19, 20]);
});

test("odmiana liczebników", () => {
  assert.equal(plural(1, "kolor", "kolory", "kolorów"), "1 kolor");
  assert.equal(plural(3, "kolor", "kolory", "kolorów"), "3 kolory");
  assert.equal(plural(5, "kolor", "kolory", "kolorów"), "5 kolorów");
  assert.equal(plural(12, "kolor", "kolory", "kolorów"), "12 kolorów");
  assert.equal(plural(22, "piksel", "piksele", "pikseli"), "22 piksele");
  assert.equal(plural(112, "piksel", "piksele", "pikseli"), "112 pikseli");
  assert.equal(plural(0, "piksel", "piksele", "pikseli"), "0 pikseli");
});
