// Tekst na czat Minecrafta podzielony na bloczki: jeden bloczek to jedna wiadomość. Same obliczenia, bez strony.
//
// Stan to { blocks, index, caret }: bloczki, który z nich jest pisany i gdzie stoi w nim kursor. Bloczek to
// { id, text, carried }. carried ma tylko bloczek, do którego tekst przeszedł sam, bo zabrakło miejsca: to komenda
// i gwiazdka powtórzone na jego początku (albo pusty napis). Wiadomość zaczęta przez piszącego ma carried: null.

export const LIMIT = 256; // tyle znaków mieści pole czatu, razem z komendą

// Komenda, którą trzeba powtórzyć przed dalszym ciągiem. Narracja (oprócz tej dla wszystkich) ma w niej jeszcze zasięg,
// a szept adresata.
const COMMAND = /^\/(?:(?!global)\w*nar +\d+|(?:privnar|msg|tell|whisper|w) +\S+|[^\s*]+) +/i;
const command = (text) => COMMAND.exec(text)?.[0] ?? "";
const actionOpen = (text) => text.split("*").length % 2 === 0; // „*kiwa głową”: czynność bez drugiej gwiazdki

let lastId = 0;
const block = (text, carried = null) => ({ id: ++lastId, text, carried });

export const empty = () => ({ blocks: [block("")], index: 0, caret: 0 });
export const isEmpty = ({ text, carried }) => !text.trim() || text === carried;

/**
 * Dzieli za długi tekst przed ostatnim słowem, które się nie mieści. Czynność przerwaną w środku zamyka gwiazdką, a dalszy
 * ciąg od niej zaczyna. start to miejsce w tekście, od którego zaczyna się dalszy ciąg.
 */
export function cut(text) {
  const prefix = command(text);
  let at = LIMIT;
  let head;
  for (; at > prefix.length; at--) {
    head = text.slice(0, at).trimEnd();
    if (/\s/.test(text[at]) && head.length > prefix.length && head.length + actionOpen(head) <= LIMIT
      && !(actionOpen(head) && head.endsWith("*"))) break; // sama gwiazdka na końcu: czynność idzie dalej w całości
  }
  if (at === prefix.length) { // słowo dłuższe niż wiadomość
    at = LIMIT - 1;
    if (/[\ud800-\udbff]/.test(text[at - 1])) at--; // nie w środku emotki
    head = text.slice(0, at);
  }
  let start = at + text.slice(at).search(/\S|$/);
  let carried = prefix && `${prefix.trimEnd()} `;
  if (actionOpen(head)) {
    head += "*";
    if (text[start] === "*") start += 1 + text.slice(start + 1).search(/\S|$/); // czynność i tak się tu kończyła
    else carried += "*";
  }
  return { head, carried, tail: text.slice(start), start };
}

/** Skleja dwa bloczki. seam to miejsce styku. Znikają komenda i gwiazdki powtórzone przy dzieleniu. */
export function glue(first, second) {
  let left = first.text;
  let right = second.text;
  if (command(right).trim() === command(left).trim()) right = right.slice(command(right).length);
  if (second.carried?.endsWith("*") && right.startsWith("*") && (left.endsWith("*") || actionOpen(left))) {
    left = left.replace(/\*$/, "");
    right = right.slice(1);
  }
  right = right.trimStart();
  if (right) left = left.trimEnd();
  return { text: left && right ? `${left} ${right}` : left + right, seam: left.length };
}

const clean = (text) => text.replace(/[\t\u00a0]/g, " ").replace(/[^\P{Cc}\n]/gu, "");

/** Porządkuje stan po każdej zmianie: wklejone wiersze to osobne wiadomości, a nadmiar przechodzi do następnego bloczka. */
export function settle({ blocks, index, caret }) {
  const before = clean(blocks[index].text.slice(0, caret)).split("\n");
  const after = clean(blocks[index].text.slice(caret)).split("\n");
  const lines = [...before.slice(0, -1), before.at(-1) + after[0], ...after.slice(1)].map((text, line) => ({ text, line }));
  let here = lines[before.length - 1];
  caret = before.at(-1).length;
  const full = lines.filter(({ text }) => text.trim());
  if (full.length && !full.includes(here)) { // np. wklejony tekst kończy się pustym wierszem
    const above = full.findLast(({ line }) => line < here.line);
    here = above ?? full[0];
    caret = above ? above.text.length : 0;
  }
  const kept = full.length ? full : [here];
  const done = blocks.toSpliced(index, 1, ...kept.map(({ text }, i) => ({ ...(i ? block("") : blocks[index]), text })));
  index += kept.indexOf(here);

  for (let i = 0; i < done.length; i++) {
    if (done[i].text.length <= LIMIT) continue;
    let { text } = done[i];
    const next = done[i + 1]?.carried != null ? done[i + 1] : null;
    if (next) { // dalszy ciąg już jest: nadmiar idzie na jego początek
      const glued = glue(done[i], next);
      if (index === i + 1) [index, caret] = [i, Math.max(glued.seam, glued.text.length - next.text.length + caret)];
      ({ text } = glued);
    }
    const { head, carried, tail, start } = cut(text);
    done[i] = { ...done[i], text: head };
    done.splice(i + 1, next ? 1 : 0, { ...(next ?? block("")), text: carried + tail, carried });
    if (index === i && caret > Math.min(head.length, start - 1)) [index, caret] = [i + 1, carried.length + Math.max(0, caret - start)];
    else if (index > i && !next) index++;
  }
  return { blocks: done, index, caret };
}

/** Enter: nowa wiadomość. W środku tekstu dzieli go na dwie, każdą z komendą i pełną czynnością. */
export function enter({ blocks, index, caret }) {
  const { text } = blocks[index];
  const prefix = command(text);
  let left = text.slice(0, caret).trimEnd();
  let right = text.slice(caret).trim();
  if (!text.trim()) return { blocks, index, caret };
  if (right && actionOpen(left)) {
    if (left.endsWith("*")) [left, right] = [left.slice(0, -1).trimEnd(), `*${right}`]; // cała czynność idzie dalej
    else [left, right] = [`${left}*`, right.startsWith("*") ? right.slice(1).trimStart() : `*${right}`];
  }
  const above = right && (!left || left.length < prefix.length); // kursor na początku: miejsce na wiadomość przed tą
  if (right && !above) {
    return { blocks: blocks.toSpliced(index, 1, { ...blocks[index], text: left }, block(prefix + right)),
      index: index + 1, caret: prefix.length };
  }
  const at = above ? index : index + 1;
  const rest = blocks.slice(at).map((item, i) => (i ? item : { ...item, carried: null })); // to już inna wiadomość
  return { blocks: [...blocks.slice(0, at), block(""), ...rest], index: at, caret: 0 };
}

/** Backspace na początku bloczka (albo gdy jest w nim tylko powtórzony początek): wraca do poprzedniego. Inaczej null. */
export function backspace({ blocks, index, caret }) {
  const { text, carried } = blocks[index];
  return index && (caret === 0 || (text === carried && caret === text.length)) ? merge(blocks, index - 1) : null;
}

/** Delete na końcu bloczka: dołącza następny. Inaczej null. */
export function del({ blocks, index, caret }) {
  return caret === blocks[index].text.length && index + 1 < blocks.length ? merge(blocks, index) : null;
}

function merge(blocks, index) {
  const [first, second] = blocks.slice(index, index + 2);
  if (isEmpty(first)) return { blocks: blocks.toSpliced(index, 1), index, caret: 0 };
  const { text, seam } = glue(first, second);
  return settle({ blocks: blocks.toSpliced(index, 2, { ...first, text }), index, caret: seam });
}

/** Puste bloczki znikają, gdy pisze się już w innym. */
export function tidy({ blocks, index, caret }) {
  const left = [];
  let orphan = false; // zniknęła wiadomość, której dalszym ciągiem był następny bloczek
  blocks.forEach((item, i) => {
    if (i !== index && isEmpty(item)) {
      orphan ||= item.carried === null;
      return;
    }
    left.push(orphan ? { ...item, carried: null } : item);
    orphan = false;
  });
  return { blocks: left, index: left.findIndex(({ id }) => id === blocks[index].id), caret };
}

/** Wstawia podpowiedź w miejsce słowa. Kursor zostaje tam, gdzie się pisało. */
export function replace({ blocks, index, caret }, id, at, length, word) {
  const changed = blocks.map((item) => (item.id !== id ? item
    : { ...item, text: item.text.slice(0, at) + word + item.text.slice(at + length) }));
  if (blocks[index].id === id && caret >= at) caret = at + word.length + Math.max(0, caret - at - length);
  return settle({ blocks: changed, index, caret });
}

/** Gdzie po komendzie zaczyna się właściwy tekst. */
const afterCommand = (text) => command(text).length || (text.startsWith("/") ? text.search(/\s|$/) : 0);

/** Kawałki do sprawdzenia: słowa razem z interpunkcją, bez komendy i gwiazdek. */
export function chunks(text) {
  const from = afterCommand(text);
  return [...text.slice(from).matchAll(/[^\s*]+/g)].filter(([word]) => /\p{L}/u.test(word))
    .map((match) => ({ at: from + match.index, text: match[0] }));
}

/**
 * Zdania do sprawdzenia w całości, od znaku do znaku (gwiazdka też kończy zdanie). Zdanie, które przeszło do następnego
 * bloczka, jest tu jedno. at to miejsce zdania w całej wiadomości, a parts mówi, od którego miejsca wiadomości (at) i którego
 * miejsca w bloczku (from) zaczyna się tekst każdego z bloczków.
 */
export function sentences(blocks) {
  const found = [];
  for (let i = 0; i < blocks.length;) {
    let { id, text } = blocks[i];
    const start = afterCommand(text);
    const parts = [{ id, at: 0, from: 0 }];
    while (blocks[++i]?.carried != null) {
      const glued = glue({ text }, blocks[i]);
      const at = Math.min(glued.seam && glued.seam + 1, glued.text.length);
      ({ id, text } = { ...blocks[i], text: glued.text });
      parts.push({ id, at, from: blocks[i].text.length - (text.length - at) });
    }
    for (const match of text.slice(start).matchAll(/[^\s.?!…*][^.?!…*]{0,2999}/g)) {
      if (/\p{L}.*\s.*\p{L}/u.test(match[0])) found.push({ text: match[0].trimEnd(), at: start + match.index, parts });
    }
  }
  return found;
}

/** Miejsce w zdaniu jako miejsce w bloczku. */
export function locate({ at, parts }, offset) {
  const part = parts.findLast((candidate) => candidate.at <= at + offset);
  return { id: part.id, at: at + offset - part.at + part.from };
}

/** Czy kursor w bloczku id stoi w tym zdaniu albo tuż przy nim. */
export function holds({ text, at, parts }, id, caret) {
  const part = parts.find((candidate) => candidate.id === id);
  const offset = part && part.at + caret - part.from - at;
  return offset >= 0 && offset <= text.length;
}

/** Podpowiedzi do zdania sprzed zmiany (old), które nadal pasują: stoją przed zmienionym fragmentem albo za nim. */
export function carry(old, text) {
  if (!old) return [];
  const shorter = Math.min(old.text.length, text.length);
  let head = 0;
  while (head < shorter && old.text[head] === text[head]) head++;
  let tail = 0;
  while (tail < shorter - head && old.text.at(-1 - tail) === text.at(-1 - tail)) tail++;
  return old.hints.flatMap((hint) => {
    if (hint.at + hint.length < head) return [hint];
    return hint.at > old.text.length - tail ? [{ ...hint, at: hint.at + text.length - old.text.length }] : [];
  });
}

/** Cofanie i ponawianie. Kolejne zmiany z tym samym group (np. litery jednego słowa) cofają się razem. */
export class History {
  #past = [];
  #future = [];
  #group = null;

  constructor(state) {
    this.state = state;
  }

  record(state, group = null) {
    if (group === null || group !== this.#group) this.#past.push(this.state);
    if (this.#past.length > 500) this.#past.shift();
    this.#future = [];
    this.#group = group;
    this.state = state;
  }

  get canUndo() {
    return this.#past.length > 0;
  }

  undo() {
    return this.#move(this.#past, this.#future);
  }

  redo() {
    return this.#move(this.#future, this.#past);
  }

  #move(from, to) {
    if (!from.length) return false;
    to.push(this.state);
    this.state = from.pop();
    this.#group = null;
    return true;
  }
}
