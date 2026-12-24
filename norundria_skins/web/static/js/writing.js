// Zakładka „Pisanie”: pole na to, co postać mówi i robi, z podkreślaniem błędów. Tekst sam dzieli się na bloczki,
// z których każdy mieści się w jednej wiadomości na czacie (chat-text.js). Nic się nie zapisuje: tekst jest tylko tutaj.
import { get, postJson } from "./api.js";
import {
  History, LIMIT, backspace, carry, chunks, del, empty, enter, holds, locate, replace, sentences, settle, tidy,
} from "./chat-text.js";
import { afterClick, h, toast } from "./ui.js";

const PAUSE_MS = 800; // dopiero po takiej przerwie sprawdza słowo i zdanie, które właśnie się pisze
const NAMES_MS = 1500; // co tyle pyta od nowa, dopóki program czyta z logów imiona postaci
const BATCH = 500; // tyle kawałków tekstu naraz idzie do sprawdzenia …
const SENTENCES = 40; // … i tyle zdań
const TYPED = /^(insertText|insertCompositionText|deleteContent(Backward|Forward))$/;
const SINGLE_WORD = /^\p{L}+(?:[-'’]\p{L}+)*$/u;

const steps = new History(empty()); // przetrwa przejście do innej zakładki, ale nie odświeżenie strony

export async function writingView(root) {
  const { spelling, words } = await get("/api/writing");
  const known = new Map(); // sprawdzony kawałek tekstu → błędy w nim
  const advice = new Map(); // sprawdzone zdanie → brakujące przecinki i słowa, które w nim nie pasują
  let shown = []; // zdania z ostatniego malowania, z podpowiedziami
  const rows = new Map(); // id bloczka → jego elementy na stronie i podkreślone miejsca
  let typing = false; // słowo przy kursorze jest w trakcie pisania
  let pause = null;
  let names = null;
  let checking = null;
  let menu = null; // otwarte podpowiedzi

  const list = h("div", { class: "messages" });
  const problem = h("p", { class: "error", hidden: true });
  const dictionary = h("details", { class: "dictionary" });

  // ---------------------------------------------------------------- bloczki na stronie

  const place = (id) => steps.state.blocks.findIndex((block) => block.id === id);

  function record(state, group = null) {
    typing = group !== null;
    clearTimeout(pause);
    if (typing) pause = setTimeout(() => { typing = false; paint(); check(); }, PAUSE_MS);
    steps.record(state, group);
    show();
  }

  function show() {
    closeMenu();
    const { blocks, index, caret } = steps.state;
    for (const [id, { box }] of rows) {
      if (place(id) >= 0) continue;
      box.remove();
      rows.delete(id);
    }
    blocks.forEach(({ id, text }, i) => {
      if (!rows.has(id)) rows.set(id, newRow(id));
      const { box, area } = rows.get(id);
      if (list.children[i] !== box) list.insertBefore(box, list.children[i] ?? null);
      if (area.value !== text) area.value = text;
      area.placeholder = blocks.length > 1 ? "" : "Napisz, co postać mówi albo robi, np. Dobrze. *kiwa głową* Ruszajmy.";
    });
    paint();
    focus(blocks[index].id, caret);
    check();
  }

  function focus(id, caret) {
    const { area } = rows.get(id);
    if (document.activeElement !== area) area.focus();
    if (area.selectionStart !== caret || area.selectionEnd !== caret) area.setSelectionRange(caret, caret);
  }

  /** Pod polem leży „kartka” z tym samym tekstem: od niej zależy wysokość pola i na niej są podkreślenia. */
  function paint() {
    const { blocks, index, caret } = steps.state;
    // Zdanie, które się właśnie pisze, zachowuje podpowiedzi sprzed zmiany: podkreślenia nie migają przy każdej literze.
    shown = sentences(blocks).map((line, i) => ({ ...line, hints: advice.get(line.text) ?? carry(shown[i], line.text) }));
    const doubts = shown.flatMap((line) => line.hints.map((hint) => ({ ...hint, ...locate(line, hint.at) })));
    blocks.forEach(({ id, text }, i) => {
      const row = rows.get(id);
      row.count.textContent = `${text.length}/${LIMIT}`;
      const wrong = chunks(text).filter((chunk) => !(typing && i === index && beingTyped(chunk, caret)))
        .flatMap((chunk) => (known.get(chunk.text) ?? []).map((mistake) => ({ ...mistake, at: chunk.at + mistake.at })));
      const apart = (one, other) => one.at + one.length <= other.at || other.at + other.length <= one.at;
      row.mistakes = [...wrong, ...doubts.filter((doubt) => doubt.id === id && wrong.every((other) => apart(doubt, other)))]
        .sort((one, other) => one.at - other.at)
        .map((mistake) => ({ ...mistake, id, word: text.slice(mistake.at, mistake.at + mistake.length) }));
      let from = 0;
      const parts = [];
      for (const mistake of row.mistakes) {
        mistake.mark = h("mark", { class: "comma" in mistake ? "doubt" : null }, mistake.word);
        parts.push(text.slice(from, mistake.at), mistake.mark);
        from = mistake.at + mistake.length;
      }
      row.paper.replaceChildren(...parts, text.slice(from), "\u200b"); // niewidoczny znak: pusty wiersz też ma wysokość
    });
  }

  const beingTyped = ({ at, text }, caret) => at < caret && caret <= at + text.length;

  function newRow(id) {
    const area = h("textarea", {
      rows: 1, lang: "pl", autocomplete: "off", "aria-label": `Wiadomość do ${LIMIT} znaków`,
      onbeforeinput: (event) => beforeInput(id, event),
      oninput: (event) => { if (!event.isComposing) typed(id, event.inputType); },
      oncompositionend: () => typed(id, "insertCompositionText"),
      onkeydown: (event) => { if (!event.isComposing) key(id, event); },
      onfocus: () => focused(id),
      onclick: (event) => { if (area.selectionStart === area.selectionEnd) openMenu(hit(id, event)); },
      oncontextmenu: (event) => { if (openMenu(hit(id, event))) event.preventDefault(); },
    });
    area.spellcheck = !spelling; // bez polskiego korektora w Windows zostaje ten z przeglądarki
    const paper = h("div", { class: "paper", "aria-hidden": "true" });
    const count = h("span", { class: "count" });
    return { area, paper, count, box: h("div", { class: "message" }, paper, area, count), mistakes: [] };
  }

  // ---------------------------------------------------------------- pisanie

  /** Stan z kursorem tam, gdzie naprawdę stoi w polu. Zaznaczony tekst: kursor na jego początku. */
  const current = (id) => ({ blocks: steps.state.blocks, index: place(id), caret: rows.get(id).area.selectionStart });

  function beforeInput(id, event) {
    if (/^history(Undo|Redo)$/.test(event.inputType)) { // także „Cofnij” z menu pod prawym przyciskiem
      event.preventDefault();
      step(event.inputType === "historyUndo");
    } else {
      steps.state = current(id); // po cofnięciu kursor wróci w to miejsce
    }
  }

  function typed(id, inputType) {
    const { blocks, index, caret } = current(id);
    const text = rows.get(id).area.value;
    if (text === blocks[index].text) return; // np. kolejne zdarzenia po wstawieniu kilku wierszy naraz
    const group = TYPED.test(inputType) ? `${inputType} ${id} ${text.slice(0, caret).split(/\s+/).length}` : null;
    record(settle({ blocks: blocks.with(index, { ...blocks[index], text }), index, caret }), group);
  }

  function step(back) {
    if (!(back ? steps.undo() : steps.redo())) return;
    typing = false;
    show();
  }

  function key(id, event) {
    const { area } = rows.get(id);
    const control = event.ctrlKey && !event.altKey; // Ctrl z Alt to prawy Alt: nim pisze się ż, ą, ć
    const letter = event.key.toLowerCase();
    const collapsed = area.selectionStart === area.selectionEnd;
    const plain = collapsed && !event.ctrlKey && !event.altKey && !event.shiftKey;
    const { blocks, index, caret } = current(id);
    let next = null;
    if (menu && !control && menuKey(event.key)) return void event.preventDefault();
    if (!/^(Control|Shift|Alt|AltGraph)$/.test(event.key)) closeMenu();
    if (control && (letter === "z" || letter === "y")) {
      event.preventDefault();
      step(letter === "z" && !event.shiftKey);
    } else if (control && event.key === " ") {
      event.preventDefault();
      nearestMistake(id);
    } else if (event.key === "Enter") {
      event.preventDefault();
      const text = blocks[index].text.slice(0, caret) + blocks[index].text.slice(area.selectionEnd);
      next = enter({ blocks: blocks.with(index, { ...blocks[index], text }), index, caret });
      if (next.blocks.length === blocks.length) next = null; // w pustym bloczku nie ma czego kończyć
    } else if (event.key === "Backspace" && collapsed) {
      next = backspace({ blocks, index, caret });
    } else if (event.key === "Delete" && collapsed) {
      next = del({ blocks, index, caret });
    } else if (plain && event.key === "ArrowLeft" && caret === 0 && index > 0) {
      event.preventDefault();
      focus(blocks[index - 1].id, blocks[index - 1].text.length);
    } else if (plain && event.key === "ArrowRight" && caret === area.value.length && index + 1 < blocks.length) {
      event.preventDefault();
      focus(blocks[index + 1].id, 0);
    } else if (plain && (event.key === "ArrowUp" || event.key === "ArrowDown")) {
      if (leap(id, event.key === "ArrowUp")) event.preventDefault();
    }
    if (!next) return;
    event.preventDefault();
    steps.state = { blocks, index, caret };
    record(next);
  }

  /** Strzałka w górę z pierwszego wiersza albo w dół z ostatniego: do sąsiedniego bloczka, w to samo miejsce w poziomie. */
  function leap(id, up) {
    const { blocks, index, caret } = current(id);
    const other = blocks[index + (up ? -1 : 1)];
    const from = spot(id, caret);
    if (!other || from.top !== spot(id, up ? 0 : blocks[index].text.length).top) return false;
    let best = up ? other.text.length : 0;
    const { top } = spot(other.id, best);
    const distance = (at) => Math.abs(spot(other.id, at).left - from.left);
    for (let at = best; at >= 0 && at <= other.text.length && spot(other.id, at).top === top; at += up ? -1 : 1) {
      if (distance(at) < distance(best)) best = at;
    }
    focus(other.id, best);
    return true;
  }

  /** Gdzie na stronie stoi znak. Kartka pod polem ma te same wiersze co pole. */
  function spot(id, at) {
    const range = document.createRange();
    for (const node of rows.get(id).paper.childNodes) {
      const { length } = node.textContent;
      if (at <= length) {
        range.setStart(node.firstChild ?? node, at);
        break;
      }
      at -= length;
    }
    return range.getBoundingClientRect();
  }

  /** Puste bloczki znikają, gdy pisze się już w innym, ale dopiero po puszczeniu myszy: nic nie ucieka spod kursora. */
  async function focused(id) {
    await afterClick();
    if (!rows.has(id) || document.activeElement !== rows.get(id).area) return;
    const { area } = rows.get(id);
    const selection = [area.selectionStart, area.selectionEnd];
    const left = tidy(current(id));
    if (left.blocks.length === steps.state.blocks.length) return;
    steps.state = left;
    show();
    area.setSelectionRange(...selection);
  }

  function clear() {
    if (steps.state.blocks.length > 1 || steps.state.blocks[0].text) {
      record(empty());
      toast("Wyczyszczone. Ctrl+Z przywraca tekst.");
    }
    focus(steps.state.blocks[0].id, 0);
  }

  // ---------------------------------------------------------------- sprawdzanie

  const written = () => {
    const { blocks, index, caret } = steps.state;
    return new Set(blocks.flatMap(({ text }, i) => chunks(text)
      .filter((chunk) => !(typing && i === index && beingTyped(chunk, caret))).map((chunk) => chunk.text)));
  };

  async function ask(texts) {
    for (let from = 0; from < texts.length; from += BATCH) {
      const part = texts.slice(from, from + BATCH);
      const { mistakes, complete } = await postJson("/api/writing/check", { chunks: part });
      part.forEach((text, i) => known.set(text, mistakes[i]));
      if (!complete && mistakes.some((found) => found.length)) names ??= setTimeout(() => { names = null; again(); }, NAMES_MS);
    }
  }

  const finished = () => {
    const { blocks, index, caret } = steps.state;
    return new Set(sentences(blocks).filter((line) => !(typing && holds(line, blocks[index].id, caret))).map(({ text }) => text));
  };

  /** Pyta o słowa i zdania, których jeszcze nie sprawdzono. Naraz idzie jedno zapytanie, słowa mają pierwszeństwo. */
  function check() {
    checking ??= checkNew().finally(() => { checking = null; });
    return checking;
  }

  async function checkNew() {
    try {
      for (;;) {
        const words = spelling ? [...written()].filter((text) => !known.has(text)) : [];
        const lines = [...finished()].filter((text) => !advice.has(text)).slice(0, SENTENCES);
        if (words.length) {
          await ask(words);
        } else if (lines.length) {
          const { hints } = await postJson("/api/writing/sentences", { sentences: lines });
          lines.forEach((text, i) => advice.set(text, hints[i]));
        } else {
          break;
        }
        if (root.isConnected) paint();
      }
      problem.hidden = true;
    } catch (error) {
      problem.textContent = `Nie udało się sprawdzić tekstu. ${error.message}`;
      problem.hidden = false;
    }
  }

  /** Sprawdza wszystko od nowa: zmienił się słownik albo doszły imiona z logów. */
  async function again() {
    if (!root.isConnected) return;
    const present = written();
    for (const text of known.keys()) if (!present.has(text)) known.delete(text);
    try {
      await ask([...known.keys()]);
      paint();
    } catch {
      known.clear(); // zapyta przy następnej zmianie tekstu
    }
  }

  // ---------------------------------------------------------------- podpowiedzi

  const hit = (id, { clientX, clientY }) => rows.get(id).mistakes.find(({ mark }) => [...mark.getClientRects()]
    .some(({ left, right, top, bottom }) => clientX >= left && clientX <= right && clientY >= top && clientY <= bottom));

  /** Podpowiedzi z klawiatury: ostatnie podkreślone słowo przed kursorem, a gdy go nie ma, pierwsze za nim. */
  async function nearestMistake(id) {
    typing = false;
    paint();
    await check();
    if (!rows.has(id)) return;
    const { blocks, index, caret } = current(id);
    const all = blocks.flatMap((block, i) => rows.get(block.id).mistakes.map((mistake) => ({ i, mistake })));
    const before = all.filter(({ i, mistake }) => i < index || (i === index && mistake.at <= caret));
    const found = before.at(-1) ?? all[0];
    if (found) openMenu(found.mistake);
    else toast("Nie ma podkreślonych słów.");
  }

  function openMenu(mistake) {
    closeMenu();
    if (!mistake) return false;
    const { id, at, length, word, hints, comma, mark } = mistake;
    const doubt = comma !== undefined; // słowo istnieje, ale coś nie gra w zdaniu
    const options = hints.map((hint) => ({ label: hint, run: () => {
      const writing = [...rows.keys()].find((other) => rows.get(other).area === document.activeElement) ?? id;
      steps.state = current(writing);
      record(replace(steps.state, id, at, length, comma ? `${word},` : hint)); // podpowiedź pokazuje też następne słowo
    } }));
    if (!doubt && SINGLE_WORD.test(word)) {
      options.push({ label: `Dodaj „${word}” do słownika`, apart: true, run: () => { closeMenu(); changeWords("", word); } });
    }
    const buttons = options.map(({ label, apart, run }, i) => h("button", {
      type: "button", tabindex: "-1", class: apart ? "apart" : null, onclick: run, onpointerenter: () => choose(i),
    }, label));
    const box = h("div", { class: "hints", onmousedown: (event) => event.preventDefault() }, // pole nie traci kursora
      doubt && h("p", { class: "muted" }, comma ? "Chyba brakuje przecinka:" : "Chyba miało być:"),
      !hints.length && h("p", { class: "muted" }, "Nie mam podpowiedzi."), buttons);
    const frame = rows.get(id).box;
    frame.append(box);
    const from = frame.getBoundingClientRect();
    const [under] = mark.getClientRects();
    box.style.left = `${Math.max(0, Math.min(under.left - from.left, frame.clientWidth - box.offsetWidth))}px`;
    box.style.top = `${under.bottom - from.top + 4}px`;
    menu = { box, buttons, options, chosen: 0 };
    choose(0);
    box.scrollIntoView({ block: "nearest" });
    return true;
  }

  function closeMenu() {
    menu?.box.remove();
    menu = null;
  }

  function choose(i) {
    menu.chosen = (i + menu.buttons.length) % menu.buttons.length;
    menu.buttons.forEach((button, j) => button.classList.toggle("chosen", j === menu.chosen));
  }

  /** Klawisze przy otwartych podpowiedziach. Każdy inny po prostu pisze dalej. */
  function menuKey(name) {
    if (name === "ArrowDown") choose(menu.chosen + 1);
    else if (name === "ArrowUp") choose(menu.chosen - 1);
    else if (name === "Escape") closeMenu();
    else if (name === "Enter" && menu.options.length) menu.options[menu.chosen].run();
    else return false;
    return true;
  }

  // ---------------------------------------------------------------- słownik

  async function changeWords(path, word) {
    try {
      const answer = await postJson(`/api/writing/words${path}`, { word });
      showWords(answer.words);
      await again();
    } catch (error) {
      toast(error.message, true);
    }
  }

  function showWords(saved) {
    dictionary.hidden = !saved.length;
    dictionary.replaceChildren(h("summary", {}, `Twój słownik (${saved.length})`),
      h("p", { class: "muted" }, "Te słowa nie są błędem, także w odmianie."),
      h("div", { class: "chips" }, saved.map((word) => h("button", {
        type: "button", title: `Usuń „${word}” ze słownika`, onclick: () => changeWords("/remove", word),
      }, word, h("span", { class: "count" }, "×")))));
  }

  // ---------------------------------------------------------------- strona

  const outside = (event) => { if (menu && !menu.box.contains(event.target)) closeMenu(); };
  document.addEventListener("pointerdown", outside);
  root.replaceChildren(h("div", { class: "writing" },
    h("div", { class: "sessions-head" }, h("h1", {}, "Pisanie"),
      h("button", { type: "button", onclick: clear }, "Wyczyść")),
    h("p", { class: "muted" }, `Jeden bloczek to jedna wiadomość na czacie (do ${LIMIT} znaków). Dłuższy tekst sam przechodzi `
      + "do następnego. Nic się nie zapisuje: tekst jest tu tylko do zamknięcia strony."),
    list, problem,
    h("p", { class: "muted small" },
      spelling ? "Czerwone podkreślenie: nie ma takiego słowa. Żółte: " : "Żółte podkreślenie: ",
      "chyba brakuje przecinka albo pasuje inna forma. Kliknij je albo naciśnij Ctrl+Spacja. Enter zaczyna nową wiadomość.",
      !spelling && " W tym Windows nie ma polskiego słownika, więc literówki podkreśla przeglądarka, a podpowiedzi do nich są "
        + "pod prawym przyciskiem myszy. Słownik dodasz w ustawieniach Windows: Czas i język → Język → Dodaj język → Polski."),
    dictionary));
  showWords(words);
  show();
  return () => {
    clearTimeout(pause);
    clearTimeout(names);
    document.removeEventListener("pointerdown", outside);
  };
}
