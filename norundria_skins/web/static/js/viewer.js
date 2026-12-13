// Podgląd 3D (biblioteka skinview3d, globalny obiekt `skinview3d`).
import { h } from "./ui.js";

const ANIMATIONS = [
  ["Stoi", () => new skinview3d.IdleAnimation()],
  ["Idzie", () => new skinview3d.WalkingAnimation()],
  ["Biegnie", () => new skinview3d.RunningAnimation()],
];
const toViewerModel = (model) => ({ slim: "slim", classic: "default" })[model] || "auto-detect";

/** Panel z postacią 3D i przełącznikami. Zwraca { element, load(źródło, model), dispose }. */
export function viewerPanel({ height = 420, width = 340, onModel } = {}) {
  const canvas = h("canvas");
  const element = h("div", { class: "viewer" }, canvas);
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
  let outer = true;

  const applyOuter = () => viewer.playerObject.skin.setOuterLayerVisible(outer);

  function show() {
    if (!source) return;
    try {
      const loading = viewer.loadSkin(source, { model: toViewerModel(model) });
      if (loading) loading.then(applyOuter).catch(() => {});
      else applyOuter();
    } catch {
      // Nietypowe wymiary: biblioteka 3D ich nie przyjmuje, zostaje poprzedni widok.
    }
  }

  const animationButtons = ANIMATIONS.map(([label, create], index) =>
    h("button", {
      type: "button",
      class: index === 0 ? "active" : "",
      onclick: (event) => {
        viewer.animation = create();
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

  element.append(h("div", { class: "controls" }, animationButtons),
    h("div", { class: "controls" }, h("label", {}, outerBox, " Warstwa zewnętrzna"), modelSelect));

  return {
    element,
    load(newSource, newModel = "unknown") {
      source = newSource;
      model = newModel;
      modelSelect.value = newModel === "slim" ? "slim" : "classic";
      show();
    },
    dispose: () => viewer.dispose(),
  };
}
