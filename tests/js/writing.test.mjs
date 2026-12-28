// Bloczki w zakładce „Pisanie”. Uruchomienie: node --test tests/js/writing.test.mjs
import assert from "node:assert/strict";
import { test } from "node:test";

import {
  History, LIMIT, backspace, carry, chunks, cut, del, empty, enter, holds, isEmpty, locate, replace, sentences, settle, tidy,
} from "../../norundria_skins/web/static/js/chat-text.js";

/** Wpisuje tekst w miejscu kursora: po literze jak z klawiatury albo naraz jak ze schowka. */
const insert = ({ blocks, index, caret }, text) => settle({
  blocks: blocks.map((block, i) => (i === index ? { ...block, text: block.text.slice(0, caret) + text + block.text.slice(caret) } : block)),
  index, caret: caret + text.length,
});
const type = (state, text) => [...text].reduce(insert, state);
const paste = (text) => insert(empty(), text);
const texts = ({ blocks }) => blocks.map(({ text }) => text);
const at = (state, index, caret) => ({ ...state, index, caret });
const here = ({ blocks, index, caret }) => `${blocks[index].text.slice(0, caret)}|${blocks[index].text.slice(caret)}`;
/** „aaaa aaaa …” o podanej długości. */
const words = (length, letter = "a") => `${letter.repeat(4)} `.repeat(length / 5 + 1).slice(0, length).replace(/ $/, letter);

test("tekst do 256 znaków zostaje w jednym bloczku", () => {
  const state = type(empty(), words(LIMIT));
  assert.deepEqual(texts(state), [words(LIMIT)]);
  assert.equal(state.caret, LIMIT);
});

test("słowo, które się nie mieści, przeskakuje w całości, a pisze się dalej", () => {
  const start = words(250);
  const state = type(empty(), `${start} krasnolud i elf`);
  assert.deepEqual(texts(state), [start, "krasnolud i elf"]);
  assert.equal(here(state), "krasnolud i elf|");
});

test("spacja za pełnym bloczkiem przenosi do następnego", () => {
  const state = type(empty(), `${words(LIMIT)} `);
  assert.deepEqual(texts(state), [words(LIMIT), ""]);
  assert.deepEqual([state.index, state.caret], [1, 0]);
  assert.deepEqual(texts(type(state, "dalej")), [words(LIMIT), "dalej"]);
});

test("czynność przerwana w środku zamyka się i zaczyna od nowa", () => {
  const state = type(empty(), `Dobrze. *${words(240)} wyciąga miecz* Ruszajmy!`);
  const [first, second] = texts(state);
  assert.equal(first, `Dobrze. *${words(240)}*`);
  assert.equal(second, "*wyciąga miecz* Ruszajmy!");
  // Gwiazdka też liczy się do limitu: 256 znaków razem z nią albo o słowo mniej.
  assert.equal(cut(`*${words(254)} b`).head.length, LIMIT);
  assert.equal(cut(`*${words(255)} b`).head, `*${words(249)}*`);
});

test("gwiazdka zamykająca nie przechodzi sama do następnego bloczka", () => {
  assert.deepEqual(cut(`*${words(254)} * Dobrze.`), { head: `*${words(254)}*`, carried: "", tail: "Dobrze.", start: 258 });
  assert.equal(cut(`${words(253)} *${"b".repeat(20)}*`).head, words(253)); // otwierająca nie zostaje sama na końcu
  assert.equal(cut(`${words(250)} * bbbb bbbb*`).tail, "* bbbb bbbb*");
});

test("komenda powtarza się w dalszym ciągu", () => {
  for (const command of ["/nar 25 ", "/globalnar ", "/me ", "/msg Baldrik ", "/privnar Baldrik ", "/NAR 100 "]) {
    const text = words(LIMIT - command.length);
    const state = type(empty(), `${command}${text} Drzwi się otwierają.`);
    assert.deepEqual(texts(state), [command + text, `${command}Drzwi się otwierają.`]);
    assert.equal(state.caret, state.blocks[1].text.length);
  }
  assert.equal(texts(type(empty(), `/nar 25 *${words(240)} skrzypią*`))[1], "/nar 25 *skrzypią*");
  assert.equal(texts(type(empty(), `/globalnar 5 osób ${words(238)} wchodzi`))[1], "/globalnar wchodzi"); // to nie zasięg
  // Druga spacja po komendzie nie przeszkadza w sklejaniu.
  const spaced = paste(`/nar 25  ${words(247)} dalej`);
  assert.deepEqual(texts(spaced), [`/nar 25  ${words(247)}`, "/nar 25 dalej"]);
  assert.equal(texts(type(at(spaced, 0, 9), "bbbb "))[1], "/nar 25 aaaa aa dalej");
  assert.equal(texts(type(empty(), `Idę 5/6 ${words(248)} dalej idę`))[1], "dalej idę");
});

test("poprawka w pełnym bloczku przesuwa nadmiar na początek dalszego ciągu, a kursor zostaje", () => {
  const long = type(empty(), `*${words(249)} idzie powoli do karczmy*`);
  assert.deepEqual(texts(long), [`*${words(249)}*`, "*idzie powoli do karczmy*"]);
  const state = type(at(long, 0, 5), " kowal");
  assert.deepEqual(texts(state), [`*aaaa kowal ${words(239)}*`, "*aaaa idzie powoli do karczmy*"]);
  assert.equal(state.blocks[1].id, long.blocks[1].id);
  assert.equal(here(state).slice(0, 12), "*aaaa kowal|");
});

test("nadmiar przechodzi przez kilka bloczków, ale nie wchodzi do osobnej wiadomości", () => {
  let state = paste(`${words(254)}\n${words(LIMIT, "c")}`);
  assert.deepEqual(texts(state), [words(254), words(LIMIT, "c")]);
  state = type(at(state, 0, 0), "bbb ");
  assert.deepEqual(texts(state), [`bbb ${words(249)}`, "aaaa", words(LIMIT, "c")]);
  assert.equal(here(state).slice(0, 5), "bbb |");

  const three = paste(words(700));
  assert.equal(three.blocks.length, 3);
  const pushed = type(at(three, 0, 0), "bbb bbb ");
  assert.equal(pushed.blocks.length, 3);
  assert.equal(texts(pushed).join(" "), `bbb bbb ${words(700)}`);
});

test("wklejony długi tekst sam dzieli się na bloczki, a kursor jest na końcu", () => {
  const text = words(1200);
  const state = paste(text);
  assert.equal(texts(state).join(" "), text);
  assert.ok(state.blocks.every((block) => block.text.length <= LIMIT));
  assert.equal(state.index, state.blocks.length - 1);
  assert.equal(state.caret, state.blocks.at(-1).text.length);
});

test("wklejone wiersze to osobne wiadomości", () => {
  let state = paste("Witaj.\r\n\r\n\tSiadaj.\nCo podać?\n".replaceAll("\r", ""));
  assert.deepEqual(texts(state), ["Witaj.", " Siadaj.", "Co podać?"]);
  assert.equal(here(state), "Co podać?|");
  assert.ok(state.blocks.every(({ carried }) => carried === null));
  state = insert(at(paste("początek koniec"), 0, 9), "jeden\ndwa ");
  assert.deepEqual(texts(state), ["początek jeden", "dwa koniec"]);
  assert.equal(here(state), "dwa |koniec");
  assert.deepEqual(texts(paste("\n\n")), [""]);
  assert.equal(here(insert(at(paste("słowo"), 0, 0), "\n")), "|słowo");
});

test("Backspace na początku dalszego ciągu wraca do poprzedniego bloczka", () => {
  // Zaraz po przeskoku: w nowym bloczku jest tylko powtórzony początek.
  let state = type(empty(), `/nar 25 *${words(246)} b`);
  assert.equal(here(state), "/nar 25 *b|");
  state = at({ ...state, blocks: [state.blocks[0], { ...state.blocks[1], text: "/nar 25 *" }] }, 1, 9);
  assert.equal(isEmpty(state.blocks[1]), true);
  state = backspace(state);
  assert.deepEqual(texts(state), [`/nar 25 *${words(246)}`]);
  assert.ok(here(state).endsWith("a|"));

  // Tekst, który znów się mieści, wraca bez powtórzonej komendy i gwiazdek.
  state = type(empty(), `/nar 25 *${words(246)} idzie dalej*`);
  state = { ...state, blocks: [{ ...state.blocks[0], text: "/nar 25 *Kowal*" }, state.blocks[1]] };
  state = backspace(at(state, 1, 0));
  assert.equal(here(state), "/nar 25 *Kowal| idzie dalej*");
  const [first, second] = type(empty(), `*${words(254)} idzie*`).blocks;
  const open = { ...first, text: "*Kowal" }; // ktoś skasował gwiazdkę na końcu
  assert.equal(here(backspace({ blocks: [open, second], index: 1, caret: 0 })), "*Kowal| idzie*");
  assert.equal(backspace(at(state, 0, 0)), null);
  assert.equal(backspace(at(paste("a\nb"), 1, 1)), null);
});

test("Backspace łączy też osobne wiadomości i nie rusza ich gwiazdek", () => {
  assert.equal(here(backspace(at(paste("*kiwa głową*\n*siada*"), 1, 0))), "*kiwa głową*| *siada*");
  assert.equal(here(backspace(at(paste("/me siada\n/me wstaje"), 1, 0))), "/me siada| wstaje");
  const full = backspace(at(paste(`${words(250)}\n${words(250, "b")}`), 1, 0));
  assert.equal(texts(full).join(" "), `${words(250)} ${words(250, "b")}`);
  assert.deepEqual([full.index, full.caret], [0, 250]);
});

test("Delete na końcu bloczka dołącza następny", () => {
  assert.equal(here(del(at(paste("raz\ndwa"), 0, 3))), "raz| dwa");
  assert.equal(del(at(paste("raz\ndwa"), 0, 2)), null);
  assert.equal(del(paste("raz\ndwa")), null);
  const gap = enter(at(paste("raz\ndwa"), 0, 3)); // pusty bloczek między nimi
  assert.deepEqual(texts(gap), ["raz", "", "dwa"]);
  assert.equal(here(del(gap)), "|dwa");
});

test("Enter zaczyna nową wiadomość", () => {
  let state = enter(paste("Witaj."));
  assert.deepEqual([texts(state), state.index, state.caret], [["Witaj.", ""], 1, 0]);
  assert.equal(enter(state).blocks.length, 2); // w pustym bloczku nic nie robi
  state = enter(at(paste("/nar 25 *Drzwi skrzypią i otwierają się*"), 0, 23));
  assert.deepEqual(texts(state), ["/nar 25 *Drzwi skrzypią*", "/nar 25 *i otwierają się*"]);
  assert.equal(here(state), "/nar 25 |*i otwierają się*");
  assert.deepEqual(texts(enter(at(paste("Witaj. *kiwa głową* Siadaj."), 0, 7))), ["Witaj.", "*kiwa głową* Siadaj."]);
  assert.deepEqual(texts(enter(at(paste("Witaj. *kiwa głową* Siadaj."), 0, 8))), ["Witaj.", "*kiwa głową* Siadaj."]);
  assert.deepEqual(texts(enter(at(paste("Witaj. *kiwa głową* Siadaj."), 0, 18))), ["Witaj. *kiwa głową*", "Siadaj."]);
  assert.deepEqual(texts(enter(paste("/nar 25 "))), ["/nar 25 ", ""]);
});

test("Enter na początku robi miejsce na wiadomość przed tą", () => {
  for (const [text, caret] of [["Witaj.", 0], ["/me siada", 4], ["*siada*", 1], ["/nar 25 *Drzwi*", 9]]) {
    const state = enter(at(paste(text), 0, caret));
    assert.deepEqual([texts(state), state.index, state.caret], [["", text], 0, 0], text);
  }
});

test("nowa wiadomość między bloczkami odcina dalszy ciąg", () => {
  const long = paste(words(400));
  const state = enter(at(long, 0, long.blocks[0].text.length));
  assert.deepEqual(state.blocks.map(({ carried }) => carried), [null, null, null]);
});

test("puste bloczki znikają, gdy pisze się w innym", () => {
  const gap = enter(at(paste("raz\ndwa"), 0, 3));
  assert.deepEqual(texts(tidy(gap)), ["raz", "", "dwa"]); // w pustym stoi kursor
  const left = tidy(at(gap, 2, 1));
  assert.deepEqual([texts(left), left.index, left.caret], [["raz", "dwa"], 1, 1]);
  const star = type(empty(), `*${words(254)}  `); // sama powtórzona gwiazdka
  assert.deepEqual(texts(star), [`*${words(254)}*`, "*"]);
  assert.deepEqual(texts(tidy(at(star, 0, 3))), [`*${words(254)}*`]);
});

test("podpowiedź zastępuje słowo, a kursor zostaje tam, gdzie się pisało", () => {
  const state = paste("ktury idzie");
  const { id } = state.blocks[0];
  assert.equal(here(replace(state, id, 0, 5, "który")), "który idzie|");
  assert.equal(here(replace(at(state, 0, 8), id, 0, 5, "ten")), "ten id|zie");
  assert.equal(here(replace(at(state, 0, 2), id, 0, 5, "który")), "który| idzie");
  assert.equal(here(replace(at(state, 0, 2), id, 6, 5, "stoi")), "kt|ury stoi");
  const full = paste(`niewiem ${words(248)}`); // poprawka dłuższa o spację: ostatnie słowo przechodzi dalej
  const fixed = replace(full, full.blocks[0].id, 0, 7, "nie wiem");
  assert.equal(texts(fixed).join(" "), `nie wiem ${words(248)}`);
  assert.equal(here(fixed), `${fixed.blocks[1].text}|`);
});

test("do sprawdzenia idą słowa bez komendy i gwiazdek", () => {
  assert.deepEqual(chunks("/nar 25 *Drzwi, 3 okna*...").map(({ text, at: place }) => [place, text]), [[9, "Drzwi,"], [18, "okna"]]);
  assert.deepEqual(chunks("/msg Baldrik Hej!").map(({ text }) => text), ["Hej!"]);
  assert.deepEqual(chunks("/nar"), []);
  assert.deepEqual(chunks("„Tak”, rzekł.").map(({ text }) => text), ["„Tak”,", "rzekł."]);
});

/** Każde słowo zdania musi leżeć dokładnie tam, gdzie wskazuje locate. */
const inPlace = ({ blocks }) => sentences(blocks).forEach((line) => {
  for (const { 0: word, index } of line.text.matchAll(/\S+/g)) {
    const { id, at: from } = locate(line, index);
    assert.equal(blocks.find((block) => block.id === id).text.slice(from, from + word.length), word);
  }
});

test("zdania kończą się na znakach i gwiazdkach, bez komendy i pojedynczych słów", () => {
  const state = paste("/nar 25 *Kiwa głową, po czym siada* Dobrze. „Wiem że to on”… Idziemy!\nCo tam? Nie teraz");
  assert.deepEqual(sentences(state.blocks).map(({ text }) => text),
    ["Kiwa głową, po czym siada", "„Wiem że to on”", "Co tam", "Nie teraz"]);
  inPlace(state);
  assert.deepEqual(sentences(paste("/msg Baldrik").blocks), []);
  assert.deepEqual(sentences(paste("a ".repeat(4000)).blocks).map(({ text }) => text.length), [2999, 2999, 1999]);
});

test("zdanie, które przeszło do następnego bloczka, jest nadal jedno", () => {
  const state = type(empty(), `/nar 25 *${words(230)} idzie powoli do starej karczmy* Witaj, kowalu.`);
  const [first, second] = state.blocks;
  const lines = sentences(state.blocks);
  assert.deepEqual(lines.map(({ text }) => text), [`${words(230)} idzie powoli do starej karczmy`, "Witaj, kowalu"]);
  inPlace(state);
  assert.deepEqual(locate(lines[0], lines[0].text.indexOf("karczmy")), { id: second.id, at: second.text.indexOf("karczmy") });
  assert.equal(holds(lines[0], first.id, 20), true);
  assert.equal(holds(lines[0], second.id, second.text.indexOf("karczmy")), true);
  assert.equal(holds(lines[1], second.id, second.text.length - 1), true); // tuż za ostatnim słowem
  assert.equal(holds(lines[1], second.id, second.text.length), false); // za kropką zdanie jest już skończone
  assert.equal(holds(lines[1], first.id, 20), false);
  // Osobna wiadomość to zawsze osobne zdanie, nawet bez kropki.
  assert.deepEqual(sentences(paste("Witaj kowalu\ndobry dzień").blocks).map(({ text }) => text), ["Witaj kowalu", "dobry dzień"]);
});

test("podpowiedzi zostają w niezmienionej części zdania", () => {
  const hint = (at, length) => ({ at, length, comma: true, hints: [] });
  const old = { text: "Wiem że krasnolud ruszą do kuźni bo wieje", hints: [hint(0, 4), hint(18, 5), hint(27, 5)] };
  const places = (text) => carry(old, text).map(({ at, length }) => text.slice(at, at + length));
  assert.deepEqual(places(`${old.text} mocno`), ["Wiem", "ruszą", "kuźni"]); // pisze się dalej
  assert.deepEqual(places("Wiem że stary krasnolud ruszą do kuźni bo wieje"), ["Wiem", "ruszą", "kuźni"]);
  assert.deepEqual(places("Wiem, że krasnolud ruszą do kuźni bo wieje"), ["ruszą", "kuźni"]); // przecinek już jest
  assert.deepEqual(places("Wiem że krasnolud rusza do kuźni bo wieje"), ["Wiem", "kuźni"]);
  assert.deepEqual(places("Coś zupełnie innego"), []);
  assert.deepEqual(carry(undefined, "Wiem że"), []);
});

test("słowo dłuższe niż wiadomość dzieli się w środku, ale nie w środku emotki", () => {
  assert.deepEqual(texts(paste("a".repeat(300))).map((text) => text.length), [255, 45]);
  const [first] = texts(paste(`${"a".repeat(254)}😀${"b".repeat(9)}`));
  assert.equal(first, "a".repeat(254));
});

test("cofanie: słowo naraz, a po ponowieniu to samo", () => {
  const history = new History("");
  assert.equal(history.canUndo, false);
  history.record("k", "1");
  assert.equal(history.canUndo, true);
  history.record("ktury", "1");
  history.record("ktury ", "2");
  history.record("który ");
  history.record("");
  assert.deepEqual([history.undo(), history.state], [true, "który "]);
  history.undo();
  history.undo();
  assert.equal(history.state, "ktury");
  history.undo();
  assert.deepEqual([history.state, history.canUndo, history.undo()], ["", false, false]);
  history.redo();
  history.redo();
  assert.equal(history.state, "ktury ");
  history.record("ktury x", "2"); // po cofnięciu zaczyna się nowy krok, a ponowić już nie ma czego
  assert.deepEqual([history.redo(), history.undo(), history.state], [false, true, "ktury "]);
});

test("przypadkowe pisanie: nic nie ginie, a każdy bloczek mieści się w wiadomości", () => {
  let seed = 12345;
  const random = (limit) => { seed = (seed * 1103515245 + 12345) % 2147483648; return seed % limit; };
  const pieces = ["krasnolud ", "i ", "*kiwa głową* ", "Dobrze. ", "*idzie przez las, ", "aż do karczmy* ", "wyciąga miecz ", "ż", " "];
  const plain = (state) => texts(state).join(" ").replace(/\/nar 25 |[*\s]/g, "");
  for (let round = 0; round < 60; round++) {
    let state = round % 2 ? insert(empty(), "/nar 25 ") : empty();
    let expected = "";
    for (let step = 0; step < 120; step++) {
      const piece = pieces[random(pieces.length)];
      if (random(8) === 0) { // kursor w przypadkowe miejsce, byle nie w komendzie
        const index = random(state.blocks.length);
        const { text } = state.blocks[index];
        const low = text.startsWith("/nar 25 ") ? 8 : 0;
        state = at(state, index, low + random(text.length - low + 1));
      }
      const place = plain({ blocks: [...state.blocks.slice(0, state.index),
        { text: state.blocks[state.index].text.slice(0, state.caret) }] }).length;
      const added = piece.replace(/[*\s]/g, "");
      expected = expected.slice(0, place) + added + expected.slice(place);
      state = random(2) ? type(state, piece) : insert(state, piece);
      assert.equal(plain(state), expected);
      inPlace(state);
      assert.ok(texts(state).every((text) => text.length <= LIMIT));
      const written = plain({ blocks: [...state.blocks.slice(0, state.index),
        { text: state.blocks[state.index].text.slice(0, state.caret) }] });
      assert.equal(written, expected.slice(0, place + added.length)); // kursor dalej stoi za tym, co wpisane
    }
  }
});
