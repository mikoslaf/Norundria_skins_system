// Treść zakładki „Poradnik” bez przeglądarki. Uruchomienie: node --test tests/js/guide.test.mjs
import assert from "node:assert/strict";
import { test } from "node:test";

import { ESSENTIALS, GUIDE, blockTexts, inlineParts, visibleGroups } from "../../norundria_skins/web/static/js/guide-text.js";

const PAGES = /^#\/(add|tools|sessions|write|help(\/[a-z0-9-]+)?)?$/; // strony, które ma program (app.js)

function allTexts() {
  const texts = [...ESSENTIALS];
  for (const group of GUIDE) {
    texts.push(group.title, group.hint);
    for (const topic of group.topics || []) texts.push(topic.title, ...topic.body.flatMap(blockTexts));
    texts.push(...(group.body || []).flatMap(blockTexts));
  }
  return texts;
}

test("znaczniki: pogrubienie, klawisz, polecenie i link", () => {
  assert.deepEqual(inlineParts("Kliknij **Wyślij** i [[Ctrl+V]], potem `:g` albo [Narzędzia](#/tools)."), [
    { type: "text", text: "Kliknij " }, { type: "strong", text: "Wyślij" }, { type: "text", text: " i " },
    { type: "key", text: "Ctrl+V" }, { type: "text", text: ", potem " }, { type: "code", text: ":g" },
    { type: "text", text: " albo " }, { type: "link", text: "Narzędzia", href: "#/tools" }, { type: "text", text: "." },
  ]);
  assert.deepEqual(inlineParts("bez znaczników"), [{ type: "text", text: "bez znaczników" }]);
  assert.deepEqual(inlineParts(""), []);
});

test("poradnik: każdy dział i temat ma własny adres, tytuł i treść", () => {
  const ids = [];
  for (const group of GUIDE) {
    assert.ok(group.title && group.hint, group.id);
    assert.ok((group.topics?.length || 0) + (group.body?.length || 0) > 0, group.id);
    ids.push(group.id);
    for (const topic of group.topics || []) {
      assert.ok(topic.title && topic.body.length, topic.id);
      ids.push(topic.id);
    }
  }
  assert.ok(ids.every((id) => /^[a-z0-9-]+$/.test(id)), ids.join(" "));
  assert.equal(new Set(ids).size, ids.length, "powtórzony adres tematu");
});

test("poradnik: działy o zakładkach, które nie każdy ma, widać tylko razem z tymi zakładkami", () => {
  const ids = (status) => visibleGroups(status).map((group) => group.id);
  const all = GUIDE.map((group) => group.id);
  assert.deepEqual(ids({ sessions: true, writing: true }), all);
  assert.deepEqual(ids({ sessions: true, writing: false }), all.filter((id) => id !== "pisanie"));
  assert.deepEqual(ids({ sessions: false, writing: true }), all.filter((id) => id !== "sesje"));
  assert.deepEqual(ids(), all.filter((id) => id !== "sesje" && id !== "pisanie"));
});

test("poradnik: linki do tych zakładek są tylko w dziale, który znika razem z zakładką", () => {
  const texts = (status) => visibleGroups(status).flatMap((group) => [...(group.topics || []).flatMap((topic) => topic.body), ...(group.body || [])])
    .flatMap(blockTexts);
  for (const text of [...ESSENTIALS, ...texts({ writing: true })]) assert.doesNotMatch(text, /#\/sessions/, text);
  for (const text of [...ESSENTIALS, ...texts({ sessions: true })]) assert.doesNotMatch(text, /#\/write/, text);
});

test("poradnik: znaczniki są domknięte, a linki prowadzą do stron programu", () => {
  for (const text of allTexts()) {
    assert.ok(text && typeof text === "string", String(text));
    for (const part of inlineParts(text)) {
      if (part.type === "text") assert.doesNotMatch(part.text, /\*\*|\[\[|\]\]|`|\]\(/, text);
      if (part.type === "link") assert.match(part.href, PAGES, text);
    }
  }
});
