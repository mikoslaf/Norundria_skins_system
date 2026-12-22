// Modele mobów (mob-models.json) i ich geometria. Bez DOM i bez three.js, więc da się to sprawdzić w Node.
// Układ jak w grze: oś y w dół, przód moba w stronę -z; świat podglądu: y w górę, mob patrzy w +z.

let loading = null;

/** Wczytuje modele raz na stronę. Zwraca indeks z index(). */
export function loadMobModels() {
  loading ??= fetch("/static/mob-models.json").then((response) => {
    if (!response.ok) throw new Error(`Błąd ${response.status}`);
    return response.json();
  }).then(index).catch((error) => {
    loading = null; // następna próba spróbuje jeszcze raz
    throw error;
  });
  return loading;
}

/** { models, modelFor(entity), entityName(entity), isPlayer(entity), groups } z surowego pliku. */
export function index(data) {
  const byEntity = new Map();
  for (const model of data.models) for (const entity of Object.keys(model.entities)) byEntity.set(entity, model);
  const modelFor = (entity) => (entity ? byEntity.get(entity) || null : null);
  return {
    models: data.models,
    modelFor,
    entityName: (entity) => modelFor(entity)?.entities[entity] || entity,
    playerModel: (entity) => data.players[entity] || null,
    /** Wszystkie moby do listy wyboru: [{ entity, name, model }], po polsku alfabetycznie. */
    entities: () => data.models.flatMap((model) => Object.entries(model.entities)
      .map(([entity, name]) => ({ entity, name, model }))).sort((a, b) => a.name.localeCompare(b.name, "pl")),
  };
}

const radians = (degrees) => (degrees * Math.PI) / 180;

/** Ściany prostopadłościanu jak w ModelRenderer.ModelBox i TexturedQuad z gry: [{ points, uvs, normal }]. */
export function boxQuads(box) {
  const [u, v] = box.uv;
  const [w, h, d] = box.size;
  const grow = box.inflate || 0;
  let [x1, y1, z1] = box.from;
  let x2 = x1 + w + grow;
  const y2 = y1 + h + grow;
  const z2 = z1 + d + grow;
  x1 -= grow; y1 -= grow; z1 -= grow;
  if (box.mirror) [x1, x2] = [x2, x1];
  const v7 = [x1, y1, z1], v0 = [x2, y1, z1], v1 = [x2, y2, z1], v2 = [x1, y2, z1];
  const v3 = [x1, y1, z2], v4 = [x2, y1, z2], v5 = [x2, y2, z2], v6 = [x1, y2, z2];
  const faces = [
    [[v4, v3, v7, v0], [u + d, v, u + d + w, v + d], [0, -1, 0]],
    [[v1, v2, v6, v5], [u + d + w, v + d, u + d + 2 * w, v], [0, 1, 0]],
    [[v7, v3, v6, v2], [u, v + d, u + d, v + d + h], [-1, 0, 0]],
    [[v0, v7, v2, v1], [u + d, v + d, u + d + w, v + d + h], [0, 0, -1]],
    [[v4, v0, v1, v5], [u + d + w, v + d, u + 2 * d + w, v + d + h], [1, 0, 0]],
    [[v3, v4, v5, v6], [u + 2 * d + w, v + d, u + 2 * d + 2 * w, v + d + h], [0, 0, 1]],
  ];
  return faces.map(([points, [ua, va, ub, vb], normal]) => {
    let uvs = [[ub, va], [ua, va], [ua, vb], [ub, vb]];
    if (box.mirror) {
      points = [...points].reverse();
      uvs = uvs.reverse();
      normal = [-normal[0], normal[1], normal[2]];
    }
    return { points, uvs, normal };
  });
}

/** Tablice dla BufferGeometry: pozycje, normalne, uv (0–1, v od dołu jak w three.js) i indeksy trójkątów. */
export function boxArrays(box, [textureWidth, textureHeight]) {
  const positions = [], normals = [], uvs = [], indices = [];
  boxQuads(box).forEach((quad, face) => {
    quad.points.forEach((point, corner) => {
      positions.push(...point);
      normals.push(...quad.normal);
      uvs.push(quad.uvs[corner][0] / textureWidth, 1 - quad.uvs[corner][1] / textureHeight);
    });
    const first = face * 4;
    indices.push(first, first + 1, first + 2, first, first + 2, first + 3);
  });
  return { positions, normals, uvs, indices };
}

// Macierze 3×3 jako tablice wierszy.
const multiply = (a, b) => a.map((row) => [0, 1, 2].map((column) => row.reduce((sum, value, k) => sum + value * b[k][column], 0)));
const apply = (matrix, vector) => matrix.map((row) => row.reduce((sum, value, k) => sum + value * vector[k], 0));

/** Obrót jak w grze: Rz·Ry·Rx (najpierw X). */
export function rotation([x, y, z] = [0, 0, 0]) {
  const [cx, sx, cy, sy, cz, sz] = [x, y, z].flatMap((angle) => [Math.cos(radians(angle)), Math.sin(radians(angle))]);
  const rx = [[1, 0, 0], [0, cx, -sx], [0, sx, cx]];
  const ry = [[cy, 0, sy], [0, 1, 0], [-sy, 0, cy]];
  const rz = [[cz, -sz, 0], [sz, cz, 0], [0, 0, 1]];
  return multiply(rz, multiply(ry, rx));
}

/** Zakres widocznych w podglądzie części w układzie świata (y w górę, ziemia na 0): { min, max }. */
export function modelBounds(model) {
  const min = [Infinity, Infinity, Infinity], max = [-Infinity, -Infinity, -Infinity];
  const walk = (parts, matrix, offset, shown) => {
    for (const part of parts) {
      const visible = shown && part.shown !== false;
      const scale = part.scale ?? 1;
      const local = rotation(part.rotation).map((row) => row.map((value) => value * scale));
      const here = multiply(matrix, local);
      const origin = apply(matrix, (part.pivot || [0, 0, 0]).map((value) => value * scale)).map((value, i) => value + offset[i]);
      if (visible) {
        for (const box of part.boxes || []) {
          for (const quad of boxQuads(box)) {
            for (const point of quad.points) {
              const [x, y, z] = apply(here, point).map((value, i) => value + origin[i]);
              [x, 24 - y, -z].forEach((value, i) => { min[i] = Math.min(min[i], value); max[i] = Math.max(max[i], value); });
            }
          }
        }
      }
      walk(part.children || [], here, origin, visible);
    }
  };
  walk(model.parts, [[1, 0, 0], [0, 1, 0], [0, 0, 1]], [0, 0, 0], true);
  return { min, max };
}

/** Czy model ma części zwykle przezroczyste (czapka), które można ukryć jak drugą warstwę skina gracza. */
export function hasOverlay(model) {
  const walk = (parts) => parts.some((part) => part.shown !== false
    && ((part.boxes || []).some((box) => box.overlay) || walk(part.children || [])));
  return walk(model.parts);
}

/** Kąt nogi w animacji chodu: faza 0 albo 1 (pół kroku później), czas w sekundach. */
export const swingAngle = (phase, time, amplitude) => Math.sin(time * 6 + phase * Math.PI) * amplitude;

export { radians };
