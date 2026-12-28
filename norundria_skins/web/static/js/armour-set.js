// Zestaw pancerza NPC: miejsca na postaci i liczenie punktów, ceny i wagi. Bez DOM, więc da się to sprawdzić w Node.
//
// Zestaw to tylko części i ich jakość, np. { head2: { item: "armet", quality: "dobra" } }. Liczby zawsze pochodzą
// z armour.json (Cennik 3.0, zakładka „Pancerze”), więc gdy tam się zmienią, stare zestawy policzą się po nowemu.

export const NAME_LIMIT = 60;
const MAX_LABELS = 8; // tak samo jak w armour.py
const LABEL_LIMIT = 30;

/** Strefy w kolejności, w jakiej liczby wpisuje się w grze. */
export const ZONES = [
  ["head", "Głowa"], ["body", "Tułów"], ["leftArm", "Lewa ręka"], ["rightArm", "Prawa ręka"],
  ["leftLeg", "Lewa noga"], ["rightLeg", "Prawa noga"],
];

/**
 * Miejsca na pancerz, rzędami tak jak na ekwipunku w grze: prawa strona postaci jest po lewej. Spodnie są tylko
 * w cenniku, więc mają wolne pole między stopami. zone to strefa, którą chroni zwykły przedmiot z tego miejsca.
 */
export const SLOTS = [
  ["head2", "G. głowa", "head"],
  ["head1", "D. głowa", "head"],
  ["right-hand", "P. dłoń", "arms"], ["right-arm2", "P. ręka", "arms"], ["torso3", "G. tors", "torso"],
  ["left-arm2", "L. ręka", "arms"], ["left-hand", "L. dłoń", "arms"],
  ["torso2", "Ś. tors", "torso"],
  ["right-leg3", "P. noga", "legs"], ["torso1", "D. tors", "torso"], ["left-leg3", "L. noga", "legs"],
  ["right-foot", "P. stopa", "legs"], ["trousers", "Spodnie", "legs"], ["left-foot", "L. stopa", "legs"],
].map(([id, name, zone]) => {
  const [kind, side = ""] = id.split("-").reverse(); // kind to pole „fits” w armour.json
  return { id, name, zone, side, kind };
});

const slotOf = (id) => SLOTS.find((slot) => slot.id === id);

/** Miejsca, których dotyczy zmiana: to jedno, a przy both także takie samo po drugiej stronie postaci. */
export function sidesOf(id, both) {
  const { kind, side } = slotOf(id);
  return both && side ? [id, `${side === "right" ? "left" : "right"}-${kind}`] : [id];
}

/** Zakłada część { item, quality }, przy both po obu stronach. */
export const put = (worn, slotId, piece, both = false) => (
  { ...worn, ...Object.fromEntries(sidesOf(slotId, both).map((id) => [id, piece])) });

/** Opróżnia miejsce, przy both po obu stronach. */
export const takeOff = (worn, slotId, both = false) => (
  Object.fromEntries(Object.entries(worn).filter(([id]) => !sidesOf(slotId, both).includes(id))));

/** Punkty, ceny i wagi trzymamy w tysięcznych jako liczby całkowite, żeby dodawanie ułamków niczego nie zgubiło. */
const thousandths = (value) => (Array.isArray(value) ? value.map(thousandths) : Math.round(value * 1000));
const polish = new Intl.NumberFormat("pl"); // 7,5 i 5600, ale 28 735
const written = (value) => polish.format(value / 1000);
export const exact = (points) => points.map(written).join("/");
/** Gra przyjmuje tylko liczby całkowite. Zaokrąglamy w dół dopiero sumę, nie każdy przedmiot osobno. */
export const whole = (points) => points.map((value) => Math.floor(value / 1000)).join("/");
/**
 * Specjalizacja „Chodząca twierdza”: o ile procent rosną punkty na poziomach 0–4. To cecha postaci, a nie pancerza,
 * więc powiększa tylko wynik i nie zapisuje się w zestawie.
 */
export const FORTRESS = [0, 15, 30, 45, 60];
/** Punkty większe o percent procent. Mnożenie przez 1,15 zgubiłoby punkt: 100 × 1,15 to dla komputera 114,99… */
export const strengthened = (points, percent) => points.map((value) => (value * (100 + percent)) / 100);
export const coins = (price) => `${written(price)}\u00a0₳`;
export const kilos = (weight) => `${written(weight)}\u00a0kg`;

export class Armoury {
  constructor({ qualities, items, templates }) {
    this.qualities = qualities;
    this.items = new Map(items.map((item) => [item.id, {
      ...item, points: thousandths(item.points), price: thousandths(item.price), weight: thousandths(item.weight),
    }]));
    /**
     * Szablony wyglądają jak zapisane zestawy, ale są w programie, a nie w repozytorium. W armour.json to same listy
     * przedmiotów: te na ręce i nogi zakłada się po obu stronach, a jakość każdej części jest standardowa.
     */
    this.templates = templates.map((template) => ({
      id: `szablon ${template.name}`, version: 0, name: template.name, labels: [], author: "Szablony", mine: false, created_at: "",
      slots: Object.fromEntries(SLOTS.flatMap(({ id, kind }) => (
        template.items.filter((item) => this.items.get(item)?.fits === kind).map((item) => [id, { item, quality: "standardowa" }])))),
    }));
  }

  /** Przedmioty, które można założyć w tym miejscu. */
  choices(slotId) {
    return [...this.items.values()].filter((item) => item.fits === slotOf(slotId).kind);
  }

  /** Jedna część: punkty [cięte, kolne, obuchowe], cena i waga. */
  values({ item, quality }) {
    const { points, price, weight } = this.items.get(item);
    const level = this.qualities.findIndex(({ id }) => id === quality);
    return { points: points[level], price: price[level], weight: weight[level] };
  }

  /** Dzieli części z pliku na te, które program umie policzyć, i nieznane: wycofane z cennika albo z nowszej wersji programu. */
  read(slots) {
    const worn = {};
    const unknown = {};
    for (const [id, piece] of Object.entries(slots)) {
      const known = slotOf(id) && this.items.get(piece.item)?.fits === slotOf(id).kind
        && this.qualities.some((quality) => quality.id === piece.quality);
      (known ? worn : unknown)[id] = { item: piece.item, quality: piece.quality };
    }
    return { worn, unknown };
  }

  /** Jakość każdej części o step stopni wyżej albo niżej, najdalej do skrajnej. Nieznana jakość zostaje. */
  regrade(slots, step) {
    return Object.fromEntries(Object.entries(slots).map(([id, { item, quality }]) => {
      const level = this.qualities.findIndex((each) => each.id === quality);
      const next = this.qualities[Math.min(Math.max(level + step, 0), this.qualities.length - 1)];
      return [id, { item, quality: level < 0 ? quality : next.id }];
    }));
  }

  /** Suma punktów w każdej strefie, w kolejności ZONES. */
  totals(worn) {
    const sums = Object.fromEntries(ZONES.map(([zone]) => [zone, [0, 0, 0]]));
    for (const [id, piece] of Object.entries(worn)) {
      const { side } = slotOf(id);
      const sides = side ? [side] : ["left", "right"]; // przeszywanica chroni obie ręce, naręczak jedną
      const zones = this.items.get(piece.item).covers.flatMap((cover) => (
        cover === "arms" ? sides.map((one) => `${one}Arm`) : cover === "legs" ? sides.map((one) => `${one}Leg`)
          : cover === "torso" ? "body" : cover));
      for (const zone of zones) this.values(piece).points.forEach((value, i) => { sums[zone][i] += value; });
    }
    return ZONES.map(([zone]) => sums[zone]);
  }

  /** Cena i waga zestawu. Naręczaki, rękawice, bigwanty i trzewiki są w cenniku na sztuki, więc para liczy się podwójnie. */
  sums(worn) {
    const pieces = Object.values(worn).map((piece) => this.values(piece));
    const sum = (what) => pieces.reduce((total, piece) => total + piece[what], 0);
    return { price: sum("price"), weight: sum("weight") };
  }
}

/** Nazwa, części i etykiety jako jeden napis: po nim widać, czy coś się zmieniło od zapisu. */
export const fingerprint = (name, slots, labels = []) => JSON.stringify([
  name.trim(), Object.keys(slots).sort().map((id) => [id, slots[id].item, slots[id].quality]), ...labels,
]);

/** Do porównywania tekstów: bez różnicy między wielkimi i małymi literami i bez polskich znaków. */
const fold = (text) => text.toLocaleLowerCase("pl").replaceAll("ł", "l").normalize("NFD").replace(/\p{M}/gu, "");

/** Najwyżej length znaków z początku. Emoji to jeden znak, tak samo jak dla serwera. */
const cut = (text, length) => [...text].slice(0, length).join("").trim();

/** Etykiety wpisane po przecinku, bez pustych i powtórzonych. */
export function labelsOf(text) {
  const labels = text.split(",").map((label) => cut(label.trim().replace(/\s+/g, " "), LABEL_LIMIT)).filter(Boolean);
  return labels.filter((label, i) => labels.findIndex((other) => fold(other) === fold(label)) === i).slice(0, MAX_LABELS);
}

/** Etykiety z wielu zestawów, alfabetycznie: { key, label, count }. Klucz jest wspólny dla „Straż” i „straz”. */
export function labelCounts(builds) {
  const counts = new Map();
  for (const label of builds.flatMap((build) => build.labels)) {
    const { count = 0, ...known } = counts.get(fold(label)) ?? { key: fold(label), label };
    counts.set(fold(label), { ...known, count: count + 1 });
  }
  return [...counts.values()].sort((one, other) => one.label.localeCompare(other.label, "pl"));
}

/** Czy zestaw pasuje do wyszukiwania: wszystkie słowa są w nazwie, nicku albo etykietach i ma wybraną etykietę (key). */
export function matches(build, { text, label }) {
  const words = fold(text).split(/[\s,]+/);
  const all = fold([build.name, build.author, ...build.labels].join("\n"));
  return words.every((word) => all.includes(word)) && (!label || build.labels.some((each) => fold(each) === label));
}

/** Nazwa dla kopii: „Straż (kopia)”, a gdy taka już jest, „Straż (kopia 2)”. */
export function copyName(name, taken) {
  const base = name.replace(/ \(kopia(?: \d+)?\)$/, "");
  for (let number = 1; ; number++) {
    const ending = number === 1 ? " (kopia)" : ` (kopia ${number})`;
    const copy = cut(base, NAME_LIMIT - ending.length) + ending;
    if (!taken.includes(copy)) return copy;
  }
}
