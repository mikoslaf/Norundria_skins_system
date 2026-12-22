// Podgląd 3D (biblioteka skinview3d, globalny obiekt `skinview3d`). Moby budujemy z klas three.js, które
// biblioteka ma w sobie: nie udostępnia ich wprost, więc bierzemy je z jej własnych obiektów.
import { boxArrays, hasOverlay, loadMobModels, modelBounds, radians, swingAngle } from "./mob-models.js";
import { h } from "./ui.js";

// [nazwa, animacja gracza, wychylenie nóg moba w radianach]
const ANIMATIONS = [
  ["Stoi", () => new skinview3d.IdleAnimation(), 0],
  ["Idzie", () => new skinview3d.WalkingAnimation(), 0.5],
  ["Biegnie", () => new skinview3d.RunningAnimation(), 0.9],
];
const toViewerModel = (model) => ({ slim: "slim", classic: "default" })[model] || "auto-detect";
const MOB_RADIUS = 18; // mniej więcej tyle co postać gracza: moby różnej wielkości wypełniają podgląd tak samo
const MOB_YAW = -35; // stopnie: na start widać przód i bok moba

function threeClasses(viewer) {
  const mesh = viewer.playerObject.skin.head.innerLayer;
  return {
    Group: Object.getPrototypeOf(skinview3d.BodyPart),
    Mesh: mesh.constructor,
    BufferGeometry: Object.getPrototypeOf(mesh.geometry.constructor),
    Attribute: mesh.geometry.getAttribute("position").constructor,
    Material: viewer.playerObject.skin.layer1Material.constructor,
  };
}

/** Mob z modelu: { object, legs, overlays, dispose }. Gra rysuje moby bez odrzucania tylnych ścian. */
function buildMob(classes, model, materials) {
  const { Group, Mesh, BufferGeometry, Attribute } = classes;
  const legs = [], overlays = [], geometries = [];
  const build = (part, translucent) => {
    const group = new Group();
    const scale = part.scale ?? 1;
    const [x, y, z] = part.pivot || [0, 0, 0];
    const [rx, ry, rz] = (part.rotation || [0, 0, 0]).map(radians);
    group.position.set(x * scale, y * scale, z * scale);
    group.rotation.set(rx, ry, rz, "ZYX"); // jak w grze: macierz Rz·Ry·Rx
    group.scale.setScalar(scale);
    group.visible = part.shown !== false;
    const seeThrough = translucent || Boolean(part.translucent);
    for (const box of part.boxes || []) {
      const arrays = boxArrays(box, model.texture);
      const geometry = new BufferGeometry();
      geometry.setAttribute("position", new Attribute(arrays.positions, 3));
      geometry.setAttribute("normal", new Attribute(arrays.normals, 3));
      geometry.setAttribute("uv", new Attribute(arrays.uvs, 2));
      geometry.setIndex(arrays.indices);
      geometries.push(geometry);
      const mesh = new Mesh(geometry, seeThrough ? materials.translucent : materials.solid);
      if (seeThrough) mesh.renderOrder = 1;
      if (box.overlay) overlays.push(mesh);
      group.add(mesh);
    }
    for (const child of part.children || []) group.add(build(child, seeThrough));
    if (part.swing !== undefined) legs.push({ group, base: rx, phase: part.swing });
    return group;
  };
  const root = new Group();
  root.rotation.x = Math.PI; // układ gry (y w dół, przód w -z) na układ podglądu (y w górę, przód w +z)
  root.position.y = 24; // nogi na ziemi
  model.parts.forEach((part) => root.add(build(part, false)));
  const { min, max } = modelBounds(model);
  const center = min.map((value, i) => (value + max[i]) / 2);
  const radius = Math.hypot(...max.map((value, i) => value - min[i])) / 2 || 1;
  const scale = MOB_RADIUS / radius;
  const frame = new Group();
  frame.add(root);
  frame.scale.setScalar(scale);
  frame.position.set(-center[0] * scale, -center[1] * scale, -center[2] * scale);
  const object = new Group();
  object.add(frame);
  object.rotation.y = radians(MOB_YAW);
  return { object, legs, overlays, dispose: () => geometries.forEach((geometry) => geometry.dispose()) };
}

function loadImage(source) {
  if (typeof source !== "string") return Promise.resolve(source); // płótno albo obrazek
  return new Promise((resolve, reject) => {
    const image = new Image();
    image.onload = () => resolve(image);
    image.onerror = () => reject(new Error("Nie udało się wczytać tekstury."));
    image.src = source;
  });
}

/** Panel z postacią albo mobem 3D i przełącznikami. Zwraca { element, load(źródło, model, entity), dispose }.
 *  entity: identyfikator moba z CustomNPC (np. „minecraft:pig”); pusty: skin gracza. */
export function viewerPanel({ height = 420, width = 340, onModel } = {}) {
  const canvas = h("canvas");
  const flat = h("img", { class: "flat-texture", alt: "", hidden: true });
  const note = h("p", { class: "muted viewer-note", hidden: true });
  const element = h("div", { class: "viewer" }, canvas, flat);
  let viewer;
  try {
    viewer = new skinview3d.SkinViewer({ canvas, width, height });
  } catch (error) {
    element.replaceChildren(h("p", { class: "muted" }, "Ta przeglądarka nie potrafi wyświetlić podglądu 3D (brak WebGL)."));
    return { element, load() {}, dispose() {} };
  }
  viewer.zoom = 0.85;
  viewer.animation = ANIMATIONS[0][1]();

  let source = null;
  let model = "unknown";
  let entity = "";
  let outer = true;
  let animation = 0;
  let request = 0; // ostatnie wywołanie load(): starsze, które skończą się później, nic już nie zmieniają
  let classes = null;
  let materials = null;
  const mobs = new Map(); // id modelu -> zbudowany mob
  let mob = null; // pokazywany teraz

  class MobAnimation extends skinview3d.PlayerAnimation {
    constructor(amplitude) {
      super();
      this.amplitude = amplitude;
    }

    animate() {
      for (const leg of mob?.legs || []) leg.group.rotation.x = leg.base + swingAngle(leg.phase, this.progress, this.amplitude);
    }
  }

  const applyOuter = () => {
    viewer.playerObject.skin.setOuterLayerVisible(outer);
    mob?.overlays.forEach((mesh) => { mesh.visible = outer; });
  };

  function setAnimation() {
    viewer.animation = mob ? new MobAnimation(ANIMATIONS[animation][2]) : ANIMATIONS[animation][1]();
  }

  function showFlat(message) {
    canvas.hidden = true;
    flat.hidden = false;
    flat.src = typeof source === "string" ? source : source.src || source.toDataURL?.() || "";
    note.textContent = message;
    note.hidden = false;
    controls.forEach((row) => { row.hidden = true; });
  }

  function showCanvas() {
    canvas.hidden = false;
    flat.hidden = true;
    note.hidden = true;
    controls.forEach((row) => { row.hidden = false; });
  }

  function choose(next) {
    if (mob === next) return;
    if (mob) viewer.playerWrapper.remove(mob.object);
    mob = next;
    if (mob) viewer.playerWrapper.add(mob.object);
    viewer.playerObject.visible = !mob;
    modelSelect.hidden = Boolean(mob);
    setAnimation();
  }

  function drawTexture(image) {
    const target = viewer.skinCanvas;
    const resized = target.width !== image.width || target.height !== image.height;
    if (resized) {
      target.width = image.width;
      target.height = image.height;
    }
    const context = target.getContext("2d", { willReadFrequently: true });
    context.clearRect(0, 0, target.width, target.height);
    context.drawImage(image, 0, 0);
    if (resized || !viewer.skinTexture) viewer.recreateSkinTexture();
    else viewer.skinTexture.needsUpdate = true;
    for (const material of [materials.solid, materials.translucent]) {
      if (material.map !== viewer.skinTexture) {
        material.map = viewer.skinTexture;
        material.needsUpdate = true;
      }
    }
  }

  async function showMob(token) {
    const [index, image] = await Promise.all([loadMobModels(), loadImage(source)]);
    if (token !== request) return;
    const found = index.modelFor(entity);
    if (!found) {
      choose(null);
      showFlat(`Program nie zna modelu ${entity}, więc pokazuje samą teksturę.`);
      return;
    }
    classes ??= threeClasses(viewer);
    materials ??= {
      solid: new classes.Material({ side: 2, alphaTest: 0.1 }),
      translucent: new classes.Material({ side: 2, transparent: true, depthWrite: false, alphaTest: 1e-5 }),
    };
    if (!mobs.has(found.id)) mobs.set(found.id, buildMob(classes, found, materials));
    drawTexture(image);
    showCanvas();
    choose(mobs.get(found.id));
    outerBox.parentElement.hidden = !hasOverlay(found);
    applyOuter();
    note.textContent = found.note || "";
    note.hidden = !found.note;
  }

  async function showPlayer(token) {
    const image = await loadImage(source); // sami, żeby spóźniony obrazek nie nadpisał tekstury moba
    if (token !== request) return;
    choose(null);
    showCanvas();
    outerBox.parentElement.hidden = false;
    try {
      viewer.loadSkin(image, { model: toViewerModel(model) });
      applyOuter();
    } catch {
      // Nietypowe wymiary: biblioteka 3D ich nie przyjmuje, zostaje poprzedni widok.
    }
  }

  function show() {
    if (!source) return;
    const token = ++request;
    (entity ? showMob(token) : showPlayer(token)).catch(() => {
      if (token === request && entity) showFlat("Nie udało się pokazać modelu moba.");
    });
  }

  const animationButtons = ANIMATIONS.map(([label], index) =>
    h("button", {
      type: "button",
      class: index === 0 ? "active" : "",
      onclick: (event) => {
        animation = index;
        setAnimation();
        animationButtons.forEach((button) => button.classList.toggle("active", button === event.currentTarget));
      },
    }, label));

  const modelSelect = h("select", {
    title: "Grubość rąk w podglądzie",
    onchange: () => { model = modelSelect.value; show(); onModel?.(model); },
  }, h("option", { value: "classic" }, "Klasyczny"), h("option", { value: "slim" }, "Smukły"));

  const outerBox = h("input", {
    type: "checkbox",
    checked: true,
    onchange: () => { outer = outerBox.checked; applyOuter(); },
  });

  const controls = [h("div", { class: "controls" }, animationButtons),
    h("div", { class: "controls" }, h("label", {}, outerBox, " Warstwa zewnętrzna"), modelSelect)];
  element.append(...controls, note);

  return {
    element,
    load(newSource, newModel = "unknown", newEntity = "") {
      source = newSource;
      model = newModel;
      entity = newEntity || "";
      modelSelect.value = newModel === "slim" ? "slim" : "classic";
      show();
    },
    dispose: () => {
      mobs.forEach((built) => built.dispose());
      Object.values(materials || {}).forEach((material) => material.dispose());
      viewer.dispose();
    },
  };
}
