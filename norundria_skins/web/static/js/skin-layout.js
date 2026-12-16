// Gdzie na teksturze leżą ściany poszczególnych części ciała. Współrzędne: ../skin-layout.json.

export const PART_NAMES = {
  head: "Głowa", body: "Tułów", rightArm: "Prawa ręka", leftArm: "Lewa ręka",
  rightLeg: "Prawa noga", leftLeg: "Lewa noga",
};
/** Kilka części naraz (np. całe ubranie), w wyborze „Maluj tylko” po pojedynczych częściach. */
export const PART_GROUPS = {
  "rightArm,leftArm": "Ręce", "rightLeg,leftLeg": "Nogi", "body,rightArm,leftArm": "Tułów i ręce",
  "body,rightArm,leftArm,rightLeg,leftLeg": "Wszystko bez głowy",
};
export const FACE_NAMES = { front: "Przód", back: "Tył", right: "Prawy bok", left: "Lewy bok", top: "Góra", bottom: "Dół" };
export const LAYER_NAMES = { inner: "Wewnętrzna", outer: "Zewnętrzna" };

const MIRRORED_FACE = { front: "front", back: "back", top: "top", bottom: "bottom", right: "left", left: "right" };

export const STANDARD_WIDTHS = [64, 128, 256, 512, 1024];

export const isStandard = (width, height) =>
  STANDARD_WIDTHS.includes(width) && (height === width || height === width / 2);

/** Ile pikseli tekstury przypada na jeden piksel zwykłego skina 64×64 (1 dla nietypowych wymiarów). */
export const scaleOf = (width, height) => (isStandard(width, height) ? width / 64 : 1);

/** Typowe rozdzielczości o tych samych proporcjach: [[64, 64], [128, 128], …] albo [[64, 32], …]. */
export const standardSizes = (width, height) =>
  (isStandard(width, height) ? STANDARD_WIDTHS.map((side) => [side, (side * height) / width]) : []);

/** Ściany dla danych wymiarów i modelu. map[piksel] = numer ściany albo -1 (obszar nieużywany). */
export function buildLayout(table, width, height, model) {
  const regions = [];
  const map = new Int16Array(width * height).fill(-1);
  const scale = width / 64;
  const legacy = height !== width;
  for (const part of isStandard(width, height) ? table.parts : []) {
    let [w, h, d] = part.box;
    if (part.arm && model === "slim" && !legacy) w = 3;
    for (const layer of ["inner", "outer"]) {
      const [u, v] = part[layer];
      const faces = [
        ["top", u + d, v, w, d], ["bottom", u + d + w, v, w, d], ["right", u, v + d, d, h],
        ["front", u + d, v + d, w, h], ["left", u + d + w, v + d, d, h], ["back", u + 2 * d + w, v + d, w, h],
      ];
      for (const [face, x, y, faceWidth, faceHeight] of faces) {
        if ((x + faceWidth) * scale > width || (y + faceHeight) * scale > height) continue; // brak w 64×32
        regions.push({
          part: part.id, mirrorPart: part.mirror || part.id, layer, face,
          x: x * scale, y: y * scale, w: faceWidth * scale, h: faceHeight * scale,
        });
      }
    }
  }
  regions.forEach((region, index) => {
    region.mirror = regions.findIndex((other) =>
      other.part === region.mirrorPart && other.layer === region.layer && other.face === MIRRORED_FACE[region.face]);
    for (let row = region.y; row < region.y + region.h; row++) {
      map.fill(index, row * width + region.x, row * width + region.x + region.w);
    }
  });
  return { width, height, regions, map };
}

/** Lustrzane odbicie piksela (lewa strona postaci ↔ prawa) albo null. */
export function mirrorPoint(layout, x, y) {
  const region = layout.regions[layout.map[y * layout.width + x]];
  const target = region && layout.regions[region.mirror];
  return target ? [target.x + target.w - 1 - (x - region.x), target.y + (y - region.y)] : null;
}

/** Czy ściana mieści się w wyborze {part, face, layer}; puste pole znaczy „dowolne”,
 *  a kilka wartości po przecinku (np. "body,rightArm,leftArm") — „którakolwiek z nich”. */
export function matches(region, selection) {
  const wanted = Object.entries(selection || {}).filter(([, value]) => value);
  return !wanted.length || Boolean(region && wanted.every(([key, value]) => value.split(",").includes(region[key])));
}
