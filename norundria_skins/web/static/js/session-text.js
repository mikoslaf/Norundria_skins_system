// Zakładka „Sesje”: daty, listy osób i kawałki tekstu. Bez DOM, więc da się to sprawdzić w Node
// (tests/js/sessions.test.mjs).
import { plural } from "./ui.js";

export const STATES = { new: "bez raportu", draft: "szkic", done: "gotowy" };

const EVENING = 16 * 3600 * 1000; // dłuższa sesja to kilka połączonych wieczorów
const STORY = new Set(["say", "me", "do", "nar"]); // tylko od takiej linii zaczyna się i na takiej kończy sesja

const clock = (iso) => iso.slice(11, 16);
const dayOf = (iso) => iso.slice(0, 10);
const time = (iso) => new Date(iso).getTime();
const shortDay = (iso) => new Date(iso).toLocaleDateString("pl-PL", { day: "numeric", month: "long" });

/** „piątek, 8 maja 2026” */
export const dayLabel = (iso) =>
  new Date(iso).toLocaleDateString("pl-PL", { weekday: "long", day: "numeric", month: "long", year: "numeric" });

/** „20:00–22:10” (także po północy), a przy połączonych wieczorach „8 maja 20:00 – 9 maja 22:10”. */
export function hours(start, end) {
  if (time(end) - time(start) < EVENING) return `${clock(start)}–${clock(end)}`;
  return `${shortDay(start)} ${clock(start)} – ${shortDay(end)} ${clock(end)}`;
}

/** „2 godz. 10 min”. Puste przy połączonych wieczorach: liczyłby się też czas między nimi. */
export function lasted(start, end) {
  const length = time(end) - time(start);
  if (length >= EVENING) return "";
  const minutes = Math.max(1, Math.round(length / 60000));
  const rest = minutes % 60;
  if (minutes < 60) return `${minutes} min`;
  return `${Math.floor(minutes / 60)} godz.${rest ? ` ${rest} min` : ""}`;
}

/** „Baldrik, Mira i 2 inne osoby” */
export function namesLabel(names, most = 6) {
  if (names.length <= most) return names.join(", ");
  return `${names.slice(0, most - 1).join(", ")} i ${plural(names.length - most + 1, "inna osoba", "inne osoby", "innych osób")}`;
}

export const talkLabel = (lines) => plural(lines, "linia rozmowy", "linie rozmowy", "linii rozmowy");

/** Długość raportu: jedna wiadomość na Discordzie mieści 2000 znaków. */
export function lengthLabel(length, parts) {
  if (parts <= 1) return `${length.toLocaleString("pl-PL")} z 2000 znaków`;
  return `${plural(length, "znak", "znaki", "znaków")}, czyli ${plural(parts, "wiadomość", "wiadomości", "wiadomości")}`;
}

/** Wypowiedź „Dobrze. *kiwa głową* Ruszajmy.” podzielona na mowę i czynności: [{ text, action }]. */
export function speechParts(text) {
  return text.split(/(\*[^*]+\*)/).filter(Boolean)
    .map((part) => (/^\*[^*]+\*$/.test(part) ? { text: part.slice(1, -1), action: true } : { text: part, action: false }));
}

/** Podgląd raportu tak, jak pokaże go Discord: [{ text, strong }]. */
export function previewParts(text) {
  return text.split(/(\*\*[^*]+\*\*)/).filter(Boolean).map((part) => {
    const strong = /^\*\*[^*]+\*\*$/.test(part);
    return { text: (strong ? part.slice(2, -2) : part).replace(/\\([_*~`|>])/g, "$1"), strong };
  });
}

/** Wiersze rozmowy: godzina tylko tam, gdzie się zmienia, i osobny wiersz z datą, gdy sesja objęła kilka dni. */
export function conversationRows(lines) {
  const several = new Set(lines.map((line) => dayOf(line.at))).size > 1;
  const rows = [];
  let day = "";
  let shown = "";
  lines.forEach((line, index) => {
    if (several && dayOf(line.at) !== day) {
      rows.push({ day: dayLabel(line.at) });
      shown = "";
    }
    day = dayOf(line.at);
    const pause = line.kind === "pause"; // przerwa nie ma godziny, za to pierwsza linia po niej zawsze
    rows.push({ line, index, time: pause || clock(line.at) === shown ? "" : clock(line.at) });
    shown = pause ? "" : clock(line.at);
  });
  return rows;
}

/** Czy raport może zacząć się od tej linii (start) albo na niej skończyć (end). */
export function cutChoices(lines, index) {
  const story = (line) => STORY.has(line.kind);
  if (!lines[index] || !story(lines[index])) return { start: false, end: false };
  return { start: lines.slice(0, index).some(story), end: lines.slice(index + 1).some(story) };
}

/** Ostatnia linia rozmowy przed przerwą: na niej kończy się sesja rozdzielona w tym miejscu. */
export const beforePause = (lines, index) => lines.slice(0, index).findLast((line) => STORY.has(line.kind))?.at ?? null;

/** Sąsiednie sesje od najbliższej w czasie: tę najpewniej ktoś chce dołączyć. */
export const nearest = (sessions, start, end) => {
  const distance = (other) => (other.before ? time(start) - time(other.end) : time(other.start) - time(end));
  return [...sessions].sort((one, two) => distance(one) - distance(two));
};

/** Model AI na liście: „Claude Opus 5.6 (najlepszy, ok. 0,20 $ za opis)” */
export const modelLabel = ({ name, note }) => (note ? `${name} (${note})` : name);

/** Kto pisze, napisał albo dopiero napisze opis. writing i author: { model, why }, next: nazwa wybranego modelu. */
export function authorLabel({ writing, author, next }) {
  const who = ({ model, why }) => (why ? `${model}, bo ${why}` : model);
  if (writing?.model) return `Pisze ${who(writing)}.`;
  if (!author?.model) return `Opis napisze ${next}.`;
  return `Opis napisał ${who(author)}.${author.model === next ? "" : ` Następny napisze ${next}.`}`;
}

/** Tekst z dopisanym wierszem (nagroda zaproponowana przez AI). */
export const withRow = (text, row) => [text.trim(), row].filter(Boolean).join("\n");
