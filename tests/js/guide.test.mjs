// Treść zakładki „Poradnik” bez przeglądarki. Uruchomienie: node --test tests/js/guide.test.mjs
import assert from "node:assert/strict";
import { test } from "node:test";

import { ESSENTIALS, GUIDE, blockTexts, inlineParts, visibleGroups } from "../../norundria_skins/web/static/js/guide-text.js";

const PAGES = /^#\/(add|tools|sessions|write|armour|help(\/[a-z0-9-]+)?)?$/; // strony, które ma program (app.js)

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

test("poradnik: dział o sesjach widać tylko z włączoną zakładką", () => {
  const ids = (status) => visibleGroups(status).map((group) => group.id);
  assert.ok(ids({ sessions: true }).includes("sesje"));
  assert.equal(ids({ sessions: true }).length, GUIDE.length);
  assert.ok(!ids({ sessions: false }).includes("sesje"));
  assert.deepEqual(ids(), GUIDE.map((group) => group.id).filter((id) => id !== "sesje"));
});

test("poradnik: linki do sesji są tylko w dziale, który znika razem z zakładką", () => {
  const texts = visibleGroups({}).flatMap((group) => [...(group.topics || []).flatMap((topic) => topic.body), ...(group.body || [])])
    .flatMap(blockTexts);
  for (const text of [...ESSENTIALS, ...texts]) assert.doesNotMatch(text, /#\/sessions/, text);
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
