// Operacje na pikselach skina. Bez dostępu do strony, więc łatwo je sprawdzić testami.
import { buildLayout, matches, mirrorPoint } from "./skin-layout.js";

const bytes4 = new Uint8Array(4);
const word = new Uint32Array(bytes4.buffer);

export const TRANSPARENT = 0;
export const rgba = (r, g, b, a = 255) => { bytes4.set([r, g, b, a]); return word[0]; };
export const alphaOf = (value) => { word[0] = value; return bytes4[3]; };
export const fromHex = (hex) => rgba(...[1, 3, 5].map((at) => parseInt(hex.slice(at, at + 2), 16)));
export const toHex = (value) => {
  word[0] = value;
  return `#${[0, 1, 2].map((channel) => bytes4[channel].toString(16).padStart(2, "0")).join("")}`;
};

export function toBase64(bytes) {
  let binary = "";
  for (let at = 0; at < bytes.length; at += 0x8000) binary += String.fromCharCode(...bytes.subarray(at, at + 0x8000));
  return btoa(binary);
}
export const fromBase64 = (text) => Uint8ClampedArray.from(atob(text), (char) => char.charCodeAt(0));

/** Dokładne piksele RGBA (canvas przeglądarki gubiłby kolory przezroczystych). */
export class PixelBuffer {
  constructor(width, height, data) {
    this.width = width;
    this.height = height;
    this.bytes = new Uint8ClampedArray(width * height * 4);
    if (data) this.bytes.set(data);
    this.pixels = new Uint32Array(this.bytes.buffer);
  }
  clone() { return new PixelBuffer(this.width, this.height, this.bytes); }
  equals(other) {
    return this.width === other.width && this.height === other.height
      && this.pixels.every((value, index) => value === other.pixels[index]);
  }
}

/** Jedno pociągnięcie: pamięta poprzednie kolory, żeby dało się je cofnąć. */
export class Stroke {
  constructor(buffer) {
    this.buffer = buffer;
    this.previous = new Map();
  }
  set(index, value) {
    const current = this.buffer.pixels[index];
    if (current === value) return;
    if (!this.previous.has(index)) this.previous.set(index, current);
    this.buffer.pixels[index] = value;
  }
  finish() {
    const changed = [...this.previous].filter(([index, value]) => this.buffer.pixels[index] !== value);
    if (!changed.length) return null;
    const indices = Int32Array.from(changed, ([index]) => index);
    return {
      indices,
      before: Uint32Array.from(changed, ([, value]) => value),
      after: Uint32Array.from(indices, (index) => this.buffer.pixels[index]),
    };
  }
}

/** Cofanie i ponawianie. Zmiana to albo lista pikseli, albo {replaced: true, before, after} (cały obraz). */
export class History {
  constructor(limit = 100) {
    this.limit = limit;
    this.done = [];
    this.undone = [];
  }
  push(change) {
    this.done.push(change);
    if (this.done.length > this.limit) this.done.shift();
    this.undone = [];
  }
  undo(buffer) { return this.#move(this.done, this.undone, "before", buffer); }
  redo(buffer) { return this.#move(this.undone, this.done, "after", buffer); }
  /** Zwraca bufor po zmianie albo null, gdy nie ma czego cofnąć/ponowić. */
  #move(from, to, side, buffer) {
    const change = from.pop();
    if (!change) return null;
    to.push(change);
    if (change.replaced) return change[side];
    change.indices.forEach((index, at) => { buffer.pixels[index] = change[side][at]; });
    return buffer;
  }
}

/** Punkty odcinka, żeby szybki ruch myszy nie zostawiał dziur. */
export function line([x0, y0], [x1, y1]) {
  const steps = Math.max(Math.abs(x1 - x0), Math.abs(y1 - y0));
  return Array.from({ length: steps + 1 }, (_, step) => {
    const at = steps ? step / steps : 0;
    return [Math.round(x0 + (x1 - x0) * at), Math.round(y0 + (y1 - y0) * at)];
  });
}

/** Maluje piksel. Zwraca null albo powód odmowy: "outside" (poza wyborem), "inner" (gumka). */
export function paint(layout, stroke, x, y, value, { selection, mirror = false, erase = false } = {}) {
  const index = y * layout.width + x;
  const region = layout.regions[layout.map[index]];
  if (!matches(region, selection)) return "outside";
  if (erase && region?.layer === "inner") return "inner";
  const colour = erase ? TRANSPARENT : value;
  stroke.set(index, colour);
  const other = mirror && mirrorPoint(layout, x, y);
  if (other) stroke.set(other[1] * layout.width + other[0], colour);
  return null;
}

/** Wiadro: spójny obszar tego samego koloru, nie dalej niż granica ściany. */
export function fill(layout, stroke, [x, y], value, options = {}) {
  const { width, height, map } = layout;
  const pixels = stroke.buffer.pixels;
  const start = y * width + x;
  if (!matches(layout.regions[map[start]], options.selection)) return "outside";
  const target = pixels[start];
  const clear = alphaOf(target) === 0;
  const seen = new Uint8Array(pixels.length);
  const queue = [start];
  const found = [];
  seen[start] = 1;
  while (queue.length) {
    const index = queue.pop();
    found.push(index);
    const column = index % width;
    const row = (index - column) / width;
    for (const [nx, ny] of [[column - 1, row], [column + 1, row], [column, row - 1], [column, row + 1]]) {
      const next = ny * width + nx;
      if (nx < 0 || ny < 0 || nx >= width || ny >= height || seen[next] || map[next] !== map[start]) continue;
      if (pixels[next] !== target && !(clear && alphaOf(pixels[next]) === 0)) continue;
      seen[next] = 1;
      queue.push(next);
    }
  }
  for (const index of found) paint(layout, stroke, index % width, Math.floor(index / width), value, options);
  return null;
}

/** 64×32 → 64×64 tak jak robi to Minecraft: lewa ręka i noga to lustro prawych. */
export function toModern(table, buffer) {
  const { width } = buffer;
  const scale = width / 64;
  const result = new PixelBuffer(width, width, buffer.bytes);
  // Stary format bez żadnej przezroczystości przy „czapce” gra traktuje jak brak czapki.
  let solid = true;
  for (let y = 0; y < 32 * scale && solid; y++) {
    for (let x = 32 * scale; x < width && solid; x++) solid = alphaOf(result.pixels[y * width + x]) >= 128;
  }
  if (solid) {
    for (let y = 0; y < 16 * scale; y++) result.pixels.fill(TRANSPARENT, y * width + 32 * scale, (y + 1) * width);
  }
  const layout = buildLayout(table, width, width, "classic");
  for (const region of layout.regions) {
    if (region.layer !== "inner" || !region.part.startsWith("left")) continue;
    for (let y = region.y; y < region.y + region.h; y++) {
      for (let x = region.x; x < region.x + region.w; x++) {
        const [sourceX, sourceY] = mirrorPoint(layout, x, y);
        result.pixels[y * width + x] = result.pixels[sourceY * width + sourceX];
      }
    }
  }
  return result;
}

/** Najczęstsze kolory skina (bez przezroczystych). */
export function palette(buffer, limit = 40) {
  const counts = new Map();
  for (const value of buffer.pixels) {
    if (alphaOf(value) > 0) counts.set(value, (counts.get(value) || 0) + 1);
  }
  const sorted = [...counts].sort((a, b) => b[1] - a[1]).map(([value]) => toHex(value));
  return [...new Set(sorted)].slice(0, limit);
}
