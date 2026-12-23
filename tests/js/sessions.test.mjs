// Daty i kawałki tekstu w zakładce „Sesje”. Uruchomienie: node --test tests/js/sessions.test.mjs
import assert from "node:assert/strict";
import { test } from "node:test";

import {
  authorLabel, beforePause, conversationRows, cutChoices, dayLabel, hours, lasted, lengthLabel, modelLabel, namesLabel,
  nearest, previewParts, speechParts, talkLabel, withRow,
} from "../../norundria_skins/web/static/js/session-text.js";

const line = (kind, at, text = "") => ({ kind, at: `2026-05-08T${at}.000`, text });

test("sesja: dzień, godziny i czas trwania", () => {
  assert.equal(dayLabel("2026-05-08T20:00:20.000"), "piątek, 8 maja 2026");
  assert.equal(hours("2026-05-08T20:00:20.000", "2026-05-08T22:10:00.000"), "20:00–22:10");
  assert.equal(lasted("2026-05-08T20:00:20.000", "2026-05-08T22:10:00.000"), "2 godz. 10 min");
  assert.equal(lasted("2026-05-08T20:00:00.000", "2026-05-08T22:00:00.000"), "2 godz.");
  assert.equal(lasted("2026-05-08T20:00:00.000", "2026-05-08T20:25:00.000"), "25 min");
});

test("sesja po północy to dalej jeden wieczór, a połączone wieczory mają daty", () => {
  assert.equal(hours("2026-05-08T21:30:00.000", "2026-05-09T00:40:00.000"), "21:30–00:40");
  assert.equal(lasted("2026-05-08T21:30:00.000", "2026-05-09T00:40:00.000"), "3 godz. 10 min");
  assert.equal(hours("2026-05-08T20:00:00.000", "2026-05-09T22:10:00.000"), "8 maja 20:00 – 9 maja 22:10");
  assert.equal(lasted("2026-05-08T20:00:00.000", "2026-05-09T22:10:00.000"), "");
});

test("lista osób skraca się z polską odmianą", () => {
  assert.equal(namesLabel([]), "");
  assert.equal(namesLabel(["Baldrik", "Mira"]), "Baldrik, Mira");
  assert.equal(namesLabel(["A", "B", "C"], 3), "A, B, C");
  assert.equal(namesLabel(["A", "B", "C", "D"], 3), "A, B i 2 inne osoby");
  assert.equal(namesLabel(["A", "B", "C", "D", "E", "F", "G"], 3), "A, B i 5 innych osób");
  assert.equal(talkLabel(1), "1 linia rozmowy");
  assert.equal(talkLabel(344), "344 linie rozmowy");
});

test("długość raportu: jedna wiadomość albo kilka", () => {
  assert.equal(lengthLabel(812, 1), "812 z 2000 znaków");
  assert.match(lengthLabel(2902, 2), /^2\s?902 znaki, czyli 2 wiadomości$/);
});

test("modele AI na liście", () => {
  assert.equal(modelLabel({ name: "Claude Opus 5.6", note: "najlepszy" }), "Claude Opus 5.6 (najlepszy)");
  assert.equal(modelLabel({ name: "Gemini 3.6 Flash", note: "" }), "Gemini 3.6 Flash");
});

test("kto pisze, napisał albo dopiero napisze opis", () => {
  const next = "Gemini Helium";
  const other = { model: "Gemini 3.6 Flash", why: "Gemini Helium był przeciążony" };
  assert.equal(authorLabel({ next }), "Opis napisze Gemini Helium.");
  assert.equal(authorLabel({ next, author: { model: "", why: "" } }), "Opis napisze Gemini Helium."); // wklejony albo własny
  assert.equal(authorLabel({ next, author: { model: next, why: "" } }), "Opis napisał Gemini Helium.");
  assert.equal(authorLabel({ next, author: other }),
    "Opis napisał Gemini 3.6 Flash, bo Gemini Helium był przeciążony. Następny napisze Gemini Helium.");
  assert.equal(authorLabel({ next, author: { model: next, why: "" }, writing: other }),
    "Pisze Gemini 3.6 Flash, bo Gemini Helium był przeciążony.");
});

test("czynności w wypowiedzi", () => {
  assert.deepEqual(speechParts("Dobrze. *kiwa głową* Ruszajmy."), [
    { text: "Dobrze. ", action: false }, { text: "kiwa głową", action: true }, { text: " Ruszajmy.", action: false }]);
  assert.deepEqual(speechParts("*wzdycha*"), [{ text: "wzdycha", action: true }]);
  assert.deepEqual(speechParts("2 * 3 = 6"), [{ text: "2 * 3 = 6", action: false }]);
  assert.deepEqual(speechParts(""), []);
});

test("podgląd raportu: pogrubienia i podkreślenia jak na Discordzie", () => {
  assert.deepEqual(previewParts("**Uczestnicy:**\n- Kasia\\_K"), [
    { text: "Uczestnicy:", strong: true }, { text: "\n- Kasia_K", strong: false }]);
});

test("rozmowa: godzina tylko, gdy się zmienia, a data przy kilku dniach", () => {
  const sameDay = conversationRows([line("say", "20:00:10"), line("say", "20:00:40"), line("say", "20:01:05")]);
  assert.deepEqual(sameDay.map((row) => row.time), ["20:00", "", "20:01"]);
  assert.deepEqual(sameDay.map((row) => row.index), [0, 1, 2]);
  const twoDays = conversationRows([line("say", "23:59:10"), { ...line("say", "00:01:00"), at: "2026-05-09T00:01:00.000" }]);
  assert.deepEqual(twoDays.map((row) => row.day || row.time), ["piątek, 8 maja 2026", "23:59", "sobota, 9 maja 2026", "00:01"]);
  const pause = conversationRows([line("say", "20:00:10"), line("pause", "21:05:00"), line("say", "21:05:00")]);
  assert.deepEqual(pause.map((row) => row.time), ["20:00", "", "21:05"]); // po przerwie godzina zawsze
  assert.deepEqual(conversationRows([]), []);
});

test("początek i koniec raportu tylko na liniach rozmowy", () => {
  const lines = [line("say", "20:00:00"), line("fight", "20:01:00"), line("me", "20:02:00"), line("points", "20:03:00"),
    line("pause", "21:00:00"), line("nar", "21:00:00")];
  assert.deepEqual(cutChoices(lines, 0), { start: false, end: true });
  assert.deepEqual(cutChoices(lines, 1), { start: false, end: false });
  assert.deepEqual(cutChoices(lines, 2), { start: true, end: true });
  assert.deepEqual(cutChoices(lines, 5), { start: true, end: false });
  assert.deepEqual(cutChoices(lines, 99), { start: false, end: false });
  assert.equal(beforePause(lines, 4), "2026-05-08T20:02:00.000");
  assert.equal(beforePause(lines, 0), null);
});

test("do połączenia najpierw najbliższa sesja", () => {
  const other = (id, before, start, end) => ({ id, before, start: `2026-05-${start}:00.000`, end: `2026-05-${end}:00.000` });
  const found = [other("dawna", true, "02T20:00", "02T22:00"), other("przed chwilą", true, "08T19:00", "08T19:40"),
    other("jutro", false, "09T20:00", "09T22:00")];
  assert.deepEqual(nearest(found, "2026-05-08T20:00:00.000", "2026-05-08T22:00:00.000").map((one) => one.id),
    ["przed chwilą", "jutro", "dawna"]);
});

test("nagroda od AI dochodzi w nowym wierszu", () => {
  assert.equal(withRow("3 punkty dla każdego\n", "Mira: +Łuk"), "3 punkty dla każdego\nMira: +Łuk");
  assert.equal(withRow("  ", "Mira: +Łuk"), "Mira: +Łuk");
});
