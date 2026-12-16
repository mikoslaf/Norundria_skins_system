// Przebarwianie: zmiana całej grupy kolorów (np. czerwonego płaszcza na niebieski) z zachowaniem cieniowania.
// Kolory liczymy w przestrzeni OKLCH, w której jasność odpowiada temu, jak widzi ją oko: niebieski nie wychodzi
// ciemniejszy od czerwonego. Bez dostępu do strony, więc łatwo to sprawdzić testami.
import { alphaOf, rgba } from "./paint.js";
import { matches, scaleOf } from "./skin-layout.js";

const bytes4 = new Uint8Array(4);
const word = new Uint32Array(bytes4.buffer);
const DEGREES = 180 / Math.PI;
const LINEAR = Float64Array.from({ length: 256 }, (_, value) => {
  const channel = value / 255;
  return channel <= 0.04045 ? channel / 12.92 : ((channel + 0.055) / 1.055) ** 2.4;
});

/** Kolor bez wyraźnego odcienia (szarości, czerń, biel), gdy nasycenie OKLCH jest mniejsze. */
export const GRAY = 0.025;
/** Suwaki w położeniu wyjściowym: nic nie zmieniają. */
export const NEUTRAL = Object.freeze({ hue: 0, saturation: 0, lightness: 0, contrast: 100, colorize: false });

/** Kolor (liczba z PixelBuffer) jako {L, C, h}: jasność 0–1, nasycenie, odcień w stopniach. */
export function toOklch(value) {
  word[0] = value;
  const red = LINEAR[bytes4[0]];
  const green = LINEAR[bytes4[1]];
  const blue = LINEAR[bytes4[2]];
  const l = Math.cbrt(0.4122214708 * red + 0.5363325363 * green + 0.0514459929 * blue);
  const m = Math.cbrt(0.2119034982 * red + 0.6806995451 * green + 0.1073969566 * blue);
  const s = Math.cbrt(0.0883024619 * red + 0.2817188376 * green + 0.6299787005 * blue);
  const L = 0.2104542553 * l + 0.793617785 * m - 0.0040720468 * s;
  const a = 1.9779984951 * l - 2.428592205 * m + 0.4505937099 * s;
  const b = 0.0259040371 * l + 0.7827717662 * m - 0.808675766 * s;
  const C = Math.hypot(a, b);
  return { L, C, h: C < 1e-7 ? 0 : (Math.atan2(b, a) * DEGREES + 360) % 360 };
}

function linearRgb(L, C, h) {
  const a = C * Math.cos(h / DEGREES);
  const b = C * Math.sin(h / DEGREES);
  const l = (L + 0.3963377774 * a + 0.2158037573 * b) ** 3;
  const m = (L - 0.1055613458 * a - 0.0638541728 * b) ** 3;
  const s = (L - 0.0894841775 * a - 1.291485548 * b) ** 3;
  return [
    4.0767416621 * l - 3.3077115913 * m + 0.2309699292 * s,
    -1.2684380046 * l + 2.6097574011 * m - 0.3413193965 * s,
    -0.0041960863 * l - 0.7034186147 * m + 1.707614701 * s,
  ];
}

const inGamut = (rgb) => rgb.every((channel) => channel >= -1e-4 && channel <= 1 + 1e-4);
const encode = (channel) => {
  const value = Math.min(1, Math.max(0, channel));
  return Math.round(255 * (value <= 0.0031308 ? 12.92 * value : 1.055 * value ** (1 / 2.4) - 0.055));
};

/** Kolor z OKLCH. Gdy nie da się go pokazać (za mocne nasycenie), obniża nasycenie, nie jasność:
 *  cieniowanie zostaje. */
export function fromOklch(L, C, h, alpha = 255) {
  const lightness = Math.min(1, Math.max(0, L));
  let rgb = linearRgb(lightness, C, h);
  if (!inGamut(rgb)) {
    let low = 0;
    let high = C;
    for (let step = 0; step < 24; step++) {
      const middle = (low + high) / 2;
      if (inGamut(linearRgb(lightness, middle, h))) low = middle;
      else high = middle;
    }
    rgb = linearRgb(lightness, low, h);
  }
  return rgba(encode(rgb[0]), encode(rgb[1]), encode(rgb[2]), alpha);
}

/** Odległość dwóch odcieni na kole barw (0–180°). */
export const hueGap = (first, second) => Math.abs((((first - second) % 360) + 540) % 360 - 180);

/** 1 dla pikseli, które przebarwianie może zmienić: w wyborze „Maluj tylko”, na używanej części tekstury
 *  i, jeśli coś pomalowano pędzlem przebarwiania, tylko tam. */
export function scopeFlags(layout, selection, mask = null) {
  const { map, regions } = layout;
  const flags = new Uint8Array(map.length);
  const allowed = regions.map((region) => matches(region, selection));
  const standard = regions.length > 0; // nietypowe wymiary: bez podziału na części, cały obraz
  for (let index = 0; index < flags.length; index++) {
    if (standard && (map[index] < 0 || !allowed[map[index]])) continue;
    if (mask && !mask[index]) continue;
    flags[index] = 1;
  }
  return flags;
}

/** Jak luźno łączyć odcienie dla suwaka „Zakres” (0–100). Kolorowe: różnica odcienia (stopnie) między sąsiadami
 *  i rozpiętość odcieni całej grupy, krotność nasycenia między sąsiadami i w całej grupie. Szarości: skok
 *  jasności między sąsiadami i rozpiętość jasności grupy. */
export function rangeLimits(range) {
  const share = Math.min(100, Math.max(0, range)) / 100;
  return {
    hue: 8 + 32 * share, hueSpan: 12 + 48 * share,
    saturation: 1.4 + 1.2 * share, saturationSpan: 1.6 + 1.6 * share,
    step: 0.06 + 0.24 * share, span: 0.25 + 0.5 * share,
  };
}

const NEAR = 0.02; // prawie ten sam kolor (OKLab): łączy odcienie, które nigdzie się nie stykają
const CLEAR = 0.05; // od tego nasycenia odcień jest pewny; bledsze kolory łączą się luźniej
const NODE_LIMIT = 4000; // powyżej tylu różnych kolorów prawie identyczne liczą się razem
/** Obrót od 0 do drugiego odcienia krótszą drogą (−180…180°). */
const signedTurn = (turn) => ((((turn % 360) + 540) % 360) - 180);

/**
 * Grupy kolorów, czyli odcienie jednego materiału (płaszcz, skóra, metal…). Dwa kolory trafiają do jednej grupy,
 * gdy stykają się na tej samej ścianie albo są prawie identyczne, a przy tym mają podobny odcień i nasycenie
 * (ciemniejsze i jaśniejsze odcienie, czyli cieniowanie, nie przeszkadzają).
 * Szarości łączą się tylko z szarościami o podobnej jasności. Pod uwagę idą tylko piksele z flags.
 * Zwraca {groups: [{colours (od najciemniejszego), main, count}], groupOf: Map kolor → numer grupy,
 * lch i counts: Map kolor → OKLCH i liczba pikseli, total: wszystkie piksele}.
 */
export function colourGroups(buffer, layout, flags, range = 50) {
  const { pixels, width } = buffer;
  const { map } = layout;
  const limits = rangeLimits(range);
  const idOf = new Map();
  const values = [];
  const counts = [];
  const ids = new Int32Array(pixels.length).fill(-1);
  let total = 0;
  let lastValue = null;
  let lastId = -1;
  for (let index = 0; index < pixels.length; index++) {
    if (!flags[index]) continue;
    const value = pixels[index];
    if (alphaOf(value) === 0) continue;
    let id = value === lastValue ? lastId : idOf.get(value); // w HD kolory idą długimi odcinkami
    if (id === undefined) {
      id = values.length;
      idOf.set(value, id);
      values.push(value);
      counts.push(0);
    }
    lastValue = value;
    lastId = id;
    counts[id]++;
    ids[index] = id;
    total++;
  }
  // Węzły do łączenia: zwykle po prostu kolory. Malowane HD bywa w setkach tysięcy kolorów: wtedy prawie
  // identyczne (różniące się o kilka stopni na kanał) liczymy razem, żeby grupy policzyły się od razu.
  const exactLch = values.map(toOklch);
  let nodeOf = null;
  let n = values.length;
  if (n > NODE_LIMIT) {
    for (let shift = 1; shift <= 5 && n > NODE_LIMIT; shift++) {
      const bins = new Map();
      nodeOf = Int32Array.from(values, (value) => {
        word[0] = value;
        const key = ((bytes4[0] >> shift) << 16) | ((bytes4[1] >> shift) << 8) | (bytes4[2] >> shift);
        if (!bins.has(key)) bins.set(key, bins.size);
        return bins.get(key);
      });
      n = bins.size;
    }
    for (let index = 0; index < ids.length; index++) if (ids[index] >= 0) ids[index] = nodeOf[ids[index]];
  }
  const weightOf = nodeOf ? new Float64Array(n) : counts;
  let lab = exactLch.map(({ L, C, h }) => [L, C * Math.cos(h / DEGREES), C * Math.sin(h / DEGREES)]);
  if (nodeOf) { // węzeł: średni kolor swoich kolorów
    const sums = Array.from({ length: n }, () => [0, 0, 0]);
    lab.forEach((point, id) => {
      const node = nodeOf[id];
      weightOf[node] += counts[id];
      for (let axis = 0; axis < 3; axis++) sums[node][axis] += point[axis] * counts[id];
    });
    lab = sums.map((sum, node) => sum.map((value) => value / weightOf[node]));
  }
  const lch = nodeOf
    ? lab.map(([L, a, b]) => ({ L, C: Math.hypot(a, b), h: (Math.atan2(b, a) * DEGREES + 360) % 360 }))
    : exactLch;
  const distance = (a, b) => Math.hypot(lab[a][0] - lab[b][0], lab[a][1] - lab[b][1], lab[a][2] - lab[b][2]);

  // Sąsiedzi na tej samej ścianie: ile razy dwa kolory się stykają i ilu sąsiadów ma każdy kolor.
  const touches = new Map(); // a * n + b (a < b) → liczba styków
  const sides = new Float64Array(n);
  const neighbour = (index, next) => {
    const id = ids[index];
    const other = ids[next];
    if (other < 0 || map[next] !== map[index]) return;
    sides[id]++;
    sides[other]++;
    if (other === id) return;
    const key = id < other ? id * n + other : other * n + id;
    touches.set(key, (touches.get(key) || 0) + 1);
  };
  for (let index = 0; index < pixels.length; index++) {
    if (ids[index] < 0) continue;
    if ((index + 1) % width !== 0) neighbour(index, index + 1);
    if (index + width < pixels.length) neighbour(index, index + width);
  }
  // Kandydaci do połączenia: stykające się kolory i kolory prawie identyczne.
  const pairs = new Set(touches.keys());
  const addPair = (a, b) => pairs.add(a < b ? a * n + b : b * n + a);
  const cells = new Map();
  const cellOf = (point) => point.map((coordinate) => Math.floor(coordinate / NEAR));
  lab.forEach((point, id) => {
    const key = cellOf(point).join(",");
    if (!cells.has(key)) cells.set(key, []);
    cells.get(key).push(id);
  });
  lab.forEach((point, id) => {
    const [x, y, z] = cellOf(point);
    for (let dx = -1; dx <= 1; dx++) {
      for (let dy = -1; dy <= 1; dy++) {
        for (let dz = -1; dz <= 1; dz++) {
          for (const other of cells.get(`${x + dx},${y + dy},${z + dz}`) || []) {
            if (other > id && distance(id, other) < NEAR) addPair(id, other);
          }
        }
      }
    }
  });
  const edges = [...pairs].map((key) => {
    const a = Math.floor(key / n);
    const b = key - a * n;
    return [distance(a, b), a, b];
  }).sort((first, second) => first[0] - second[0]);

  // Łączenie od najbliższych par. Grupa pamięta rozpiętość odcieni i nasycenia, więc nie „wędruje” stopniowo
  // od czerwonego płaszcza do bladej skóry twarzy, nawet gdy po drodze są kolory pośrednie.
  const parent = Int32Array.from({ length: n }, (_, id) => id);
  const find = (id) => {
    while (parent[id] !== id) {
      parent[id] = parent[parent[id]];
      id = parent[id];
    }
    return id;
  };
  const gray = lch.map(({ C }) => C < GRAY);
  const saturation = lch.map(({ L, C }) => C / (L + 0.1)); // jak „żywy” jest kolor, niezależnie od cienia
  const weight = Float64Array.from(weightOf);
  const base = lch.map(({ h }) => h); // odcienie grupy liczone względem tego (pewne tylko przy wyraźnym kolorze)
  const low = new Float64Array(n);
  const high = new Float64Array(n);
  const hasHue = lch.map(({ C }) => C >= CLEAR);
  const palest = saturation.slice();
  const liveliest = saturation.slice();
  const darkest = lch.map(({ L }) => L);
  const lightest = darkest.slice();
  const hueX = lch.map(({ C, h }, id) => weightOf[id] * C * Math.cos(h / DEGREES)); // średni odcień grupy
  const hueY = lch.map(({ C, h }, id) => weightOf[id] * C * Math.sin(h / DEGREES));
  const lively = saturation.map((value, id) => value * weightOf[id]); // średnie nasycenie grupy
  const shade = lch.map(({ L }, id) => L * weightOf[id]); // średnia jasność grupy

  function join(keep, gone) {
    parent[gone] = keep;
    weight[keep] += weight[gone];
    if (hasHue[gone] && !hasHue[keep]) {
      base[keep] = base[gone];
      low[keep] = low[gone];
      high[keep] = high[gone];
      hasHue[keep] = true;
    } else if (hasHue[gone]) {
      const shift = signedTurn(base[gone] - base[keep]);
      low[keep] = Math.min(low[keep], low[gone] + shift);
      high[keep] = Math.max(high[keep], high[gone] + shift);
    }
    palest[keep] = Math.min(palest[keep], palest[gone]);
    liveliest[keep] = Math.max(liveliest[keep], liveliest[gone]);
    darkest[keep] = Math.min(darkest[keep], darkest[gone]);
    lightest[keep] = Math.max(lightest[keep], lightest[gone]);
    hueX[keep] += hueX[gone];
    hueY[keep] += hueY[gone];
    lively[keep] += lively[gone];
    shade[keep] += shade[gone];
  }

  for (const [, a, b] of edges) {
    const first = find(a);
    const second = find(b);
    if (first === second || gray[a] !== gray[b]) continue;
    if (gray[a]) {
      if (Math.abs(lch[a].L - lch[b].L) > limits.step) continue;
      if (Math.max(lightest[first], lightest[second]) - Math.min(darkest[first], darkest[second]) > limits.span) continue;
    } else {
      const looser = 1 + Math.max(0, CLEAR - Math.min(lch[a].C, lch[b].C)) / CLEAR; // blady kolor: odcień niepewny
      if (hueGap(lch[a].h, lch[b].h) > limits.hue * looser) continue;
      if (Math.max(saturation[a], saturation[b]) / Math.min(saturation[a], saturation[b]) > limits.saturation) continue;
      if (Math.max(liveliest[first], liveliest[second]) / Math.min(palest[first], palest[second]) > limits.saturationSpan) {
        continue;
      }
      const shift = signedTurn(base[second] - base[first]);
      if (hasHue[first] && hasHue[second]
        && Math.max(high[first], high[second] + shift) - Math.min(low[first], low[second] + shift) > limits.hueSpan) continue;
    }
    if (weight[first] >= weight[second]) join(first, second);
    else join(second, first);
  }

  // Drobinki: na malowanych skinach w materiale bywają pojedyncze piksele innych kolorów (szum). Gdy taki
  // rozsiany kolor prawie wszędzie styka się z jednym, dużo większym materiałem o tym samym odcieniu
  // i podobnym nasyceniu, należy do niego. Zwarte kształty (pasek, guzik) zostają osobno.
  const meanHue = (root) => (Math.atan2(hueY[root], hueX[root]) * DEGREES + 360) % 360;
  const scale = scaleOf(buffer.width, buffer.height); // w HD drobinka to kwadrat scale×scale pikseli
  for (let round = 0; round < 3; round++) {
    const around = new Float64Array(n); // sąsiedzi pikseli grupy na tej samej ścianie
    const border = new Float64Array(n); // z tego: sąsiedzi z innej grupy
    for (let id = 0; id < n; id++) around[find(id)] += sides[id];
    const touching = new Map(); // grupa * n + sąsiednia grupa → liczba styków
    for (const [key, count] of touches) {
      const first = find(Math.floor(key / n));
      const second = find(key % n);
      if (first === second) continue;
      border[first] += count;
      border[second] += count;
      touching.set(first * n + second, (touching.get(first * n + second) || 0) + count);
      touching.set(second * n + first, (touching.get(second * n + first) || 0) + count);
    }
    const strongest = new Map(); // grupa → [sąsiad, styki]
    for (const [key, count] of touching) {
      const group = Math.floor(key / n);
      const best = strongest.get(group);
      if (!best || count > best[1]) strongest.set(group, [key - group * n, count]);
    }
    let joined = false;
    for (const [group, [host, count]] of [...strongest].sort((first, second) => weight[first[0]] - weight[second[0]])) {
      if (find(group) !== group || find(host) !== host || gray[group] !== gray[host]) continue;
      if (weight[group] > 0.25 * weight[host] || border[group] * scale < 0.6 * around[group] || count < 0.6 * border[group]) continue;
      if (gray[group]) {
        if (Math.abs(shade[group] / weight[group] - shade[host] / weight[host]) > limits.span) continue;
      } else {
        if (hueGap(meanHue(group), meanHue(host)) > limits.hueSpan) continue;
        const ratio = (lively[group] / weight[group]) / (lively[host] / weight[host]);
        if (Math.max(ratio, 1 / ratio) > limits.saturationSpan) continue;
      }
      join(host, group);
      joined = true;
    }
    if (!joined) break;
  }

  const byRoot = new Map();
  values.forEach((value, id) => {
    const root = find(nodeOf ? nodeOf[id] : id);
    if (!byRoot.has(root)) byRoot.set(root, []);
    byRoot.get(root).push(id);
  });
  const groups = [...byRoot.values()].map((members) => {
    members.sort((a, b) => exactLch[a].L - exactLch[b].L);
    const main = members.reduce((best, id) => (counts[id] > counts[best] ? id : best), members[0]);
    return {
      colours: members.map((id) => values[id]),
      main: values[main],
      count: members.reduce((sum, id) => sum + counts[id], 0),
    };
  }).sort((first, second) => second.count - first.count || first.main - second.main);
  const groupOf = new Map();
  groups.forEach((group, index) => group.colours.forEach((value) => groupOf.set(value, index)));
  return {
    groups, groupOf, total,
    lch: new Map(values.map((value, id) => [value, exactLch[id]])),
    counts: new Map(values.map((value, id) => [value, counts[id]])),
  };
}

/** Kolory do zmiany: grupy klikniętych kolorów bez kolorów wyłączonych ręcznie. */
export function chosenColours(info, seeds, excluded = new Set()) {
  const chosen = new Set();
  for (const seed of seeds) {
    const group = info.groups[info.groupOf.get(seed)];
    for (const value of group?.colours || []) if (!excluded.has(value)) chosen.add(value);
  }
  return chosen;
}

/** Odcień, który dostanie nowy kolor: pierwszy kliknięty, a gdy go wyłączono, najczęstszy z zaznaczonych. */
export function anchorOf(info, seeds, chosen) {
  const seed = seeds.find((value) => chosen.has(value));
  if (seed !== undefined) return seed;
  let best;
  for (const value of chosen) if (best === undefined || info.counts.get(value) > info.counts.get(best)) best = value;
  return best;
}

const rgbOf = (value) => {
  word[0] = value;
  return bytes4[0] | (bytes4[1] << 8) | (bytes4[2] << 16);
};
const smoothstep = (value, from, to) => {
  const share = Math.min(1, Math.max(0, (value - from) / (to - from)));
  return share * share * (3 - 2 * share);
};
/** Jasność: kotwica przechodzi dokładnie na cel, czerń zostaje czernią, biel bielą, a odcienie pomiędzy
 *  rozciągają się proporcjonalnie (bez obcinania). Tylko cel bliski czerni albo bieli ściska cienie albo światła
 *  w jeden kolor: o tym ostrzega collapsedShare. */
const lightnessCurve = (from, to) => (L) => {
  if (L <= from && from > 0) return (L / from) * to;
  return from >= 1 ? to : to + ((L - from) / (1 - from)) * (1 - to);
};

/**
 * Nowe kolory (Map stary → nowy) dla zaznaczonych. Kotwica (kliknięty odcień) dostaje dokładnie kolor docelowy,
 * a pozostałe przesuwają się tak samo: ciemniejsze zostają ciemniejsze, jaśniejsze jaśniejsze, a różnice
 * odcienia między nimi (np. chłodniejsze cienie) zostają. Szary nie ma odcienia, więc szarą kotwicę
 * koloryzujemy: odcień i nasycenie z koloru docelowego, jasność ze starego koloru (tak samo przy adjust.colorize).
 * Suwaki: hue (stopnie), saturation (−100…100 %), lightness (−50…50), contrast (50…200 %). Przezroczystość zostaje.
 */
export function recolourMap(colours, anchor, target, adjust = NEUTRAL, lchOf = toOklch) {
  const result = new Map();
  if (anchor === undefined || (rgbOf(anchor) === rgbOf(target) && isNeutral(adjust))) return result;
  const from = lchOf(anchor);
  const to = toOklch(target);
  const relative = adjust.colorize ? 0 : smoothstep(from.C, 0.02, 0.06); // 1: przesuwamy odcienie, 0: koloryzujemy
  const ratio = from.C > 1e-6 ? to.C / from.C : 0;
  const curve = lightnessCurve(from.L, to.L);
  const contrast = adjust.contrast / 100;
  const saturation = 1 + adjust.saturation / 100;
  const lift = adjust.lightness / 100;
  for (const value of colours) {
    const { L, C, h } = lchOf(value);
    const lightness = to.L + (curve(L) - to.L) * contrast + lift;
    const shifted = h + to.h - from.h;
    const turn = ((((to.h - shifted) % 360) + 540) % 360) - 180; // od przesuniętego do docelowego, krótszą drogą
    const hue = shifted + turn * (1 - relative) + adjust.hue;
    const strength = (relative * C * ratio + (1 - relative) * to.C) * saturation;
    result.set(value, fromOklch(lightness, Math.max(0, strength), hue, alphaOf(value)));
  }
  return result;
}

/**
 * Jaka część pikseli zaznaczonych kolorów zleje się w czystą czerń (dark) albo biel (light), gdy w jeden taki kolor
 * przejdą co najmniej dwa różne odcienie. Tak bywa, gdy nowy kolor to prawie czerń: ciemniejszych od klikniętego
 * odcienia nie da się już przyciemnić. Wartości od 0 do 1, liczone po pikselach.
 */
export function collapsedShare(colours, mapping, counts) {
  const merged = { dark: [0, 0], light: [0, 0] }; // [ile odcieni, ile pikseli]
  let total = 0;
  for (const value of colours) {
    const count = counts.get(value) || 0;
    total += count;
    const next = mapping.get(value);
    if (next === undefined) continue;
    const rgb = rgbOf(next);
    const side = rgb === 0 ? merged.dark : rgb === 0xffffff ? merged.light : null;
    if (side && rgbOf(value) !== rgb) {
      side[0]++;
      side[1] += count;
    }
  }
  const share = ([kinds, pixels]) => (kinds >= 2 && total ? pixels / total : 0);
  return { dark: share(merged.dark), light: share(merged.light) };
}

/** Wpisuje nowe kolory w pikselach z flags. write(indeks, kolor) pozwala zapisać zmianę do cofania. */
export function applyRecolour(buffer, flags, mapping, write = (index, value) => { buffer.pixels[index] = value; }) {
  let changed = 0;
  if (!mapping.size) return changed;
  const { pixels } = buffer;
  for (let index = 0; index < pixels.length; index++) {
    if (!flags[index]) continue;
    const next = mapping.get(pixels[index]);
    if (next === undefined || next === pixels[index]) continue;
    write(index, next);
    changed++;
  }
  return changed;
}

/** 1 dla pikseli, które się zmienią (do przyciemnienia reszty na podglądzie). */
export function affectedFlags(buffer, flags, colours) {
  const { pixels } = buffer;
  const affected = new Uint8Array(pixels.length);
  if (!colours.size) return affected;
  for (let index = 0; index < pixels.length; index++) {
    if (flags[index] && colours.has(pixels[index])) affected[index] = 1;
  }
  return affected;
}

/** „Pociągnięcie” pędzla przebarwiania: zapisuje miejsca w masce zamiast kolorów (to samo API co Stroke). */
export class MaskStroke {
  constructor(mask) {
    this.mask = mask;
    this.changed = false;
  }
  set(index, value) {
    const next = value ? 1 : 0;
    if (this.mask[index] === next) return;
    this.mask[index] = next;
    this.changed = true;
  }
}

/** Najwyżej limit kolorów z listy (od najciemniejszego), równo rozłożonych: na pasek próbek. */
export function sample(colours, limit) {
  if (colours.length <= limit) return colours.slice();
  if (limit <= 1) return limit === 1 ? [colours[colours.length >> 1]] : [];
  return Array.from({ length: limit }, (_, at) => colours[Math.round((at * (colours.length - 1)) / (limit - 1))]);
}

/**
 * Kolory na pasek zaznaczonych: te z `keep` (kotwica, ostatnio odznaczone) zawsze, a resztę miejsc wypełnia równa
 * próbka; kolejność jak w `ordered` (od najciemniejszego). Bez tego w grupie z tysiącem kolorów kotwicy mogłoby nie być.
 */
export function stripColours(ordered, keep, limit) {
  const present = new Set(ordered);
  const kept = new Set(keep.filter((value) => present.has(value)).slice(0, limit));
  const shown = new Set([...kept, ...sample(ordered.filter((value) => !kept.has(value)), limit - kept.size)]);
  return ordered.filter((value) => shown.has(value));
}

/** Czy suwaki „Dopracuj” stoją w położeniu wyjściowym. */
export const isNeutral = (adjust) => adjust.hue === 0 && adjust.saturation === 0 && adjust.lightness === 0
  && adjust.contrast === 100 && !adjust.colorize;
