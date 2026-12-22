"""Skiny mobów: modele z mob-models.json, dopasowanie wymiarów, zapis dla gry i wykrywanie modelu.

W metadanych skina pole „entity” to identyfikator modelu w CustomNPC (NpcModelData.EntityName, np.
„minecraft:pig”). Brak pola albo pusty napis to zwykły skin gracza.
"""

import hashlib
import json
import math
import re
from dataclasses import dataclass
from functools import cache
from pathlib import Path

from PIL import Image, ImageDraw

STATIC = Path(__file__).parent / "web" / "static"
ENTITY_ID = re.compile(r"^[a-z0-9_.-]{1,64}:[a-z0-9_./-]{1,64}$")
PAINTED = 8  # średnia przezroczystość piksela tekstury (0–255), od której uznajemy go za zamalowany
# Wykrywanie: mob wygrywa z graczem tylko z wyraźnie lepszym dopasowaniem, bo zły wybór psuje skin gracza
# (tekstura 2:1 zostałaby rozciągnięta do kwadratu).
MIN_SCORE = 0.75
PLAYER_MARGIN = 0.1
ALGORITHM = 1  # zwiększ po zmianie sposobu liczenia w scores(): zapamiętane wyniki policzą się od nowa


@dataclass(frozen=True)
class Box:
    uv: tuple[float, float]
    origin: tuple[float, float, float]
    size: tuple[float, float, float]
    inflate: float = 0.0
    mirror: bool = False
    overlay: bool = False


@dataclass(frozen=True)
class Part:
    pivot: tuple[float, float, float]
    rotation: tuple[float, float, float]  # stopnie
    boxes: tuple[Box, ...]
    children: tuple["Part", ...]
    scale: float = 1.0
    shown: bool = True
    translucent: bool = False


@dataclass(frozen=True)
class Model:
    id: str
    name: str
    texture: tuple[int, int]
    entities: dict[str, str]
    parts: tuple[Part, ...]
    note: str = ""
    detect: bool = True

    @property
    def entity(self) -> str:
        """Główny identyfikator w CustomNPC (pierwszy na liście)."""
        return next(iter(self.entities))


def _part(data: dict) -> Part:
    return Part(pivot=tuple(data.get("pivot", (0, 0, 0))), rotation=tuple(data.get("rotation", (0, 0, 0))),
                boxes=tuple(Box(uv=tuple(box["uv"]), origin=tuple(box["from"]), size=tuple(box["size"]),
                                inflate=box.get("inflate", 0.0), mirror=box.get("mirror", False),
                                overlay=box.get("overlay", False)) for box in data.get("boxes", ())),
                children=tuple(_part(child) for child in data.get("children", ())),
                scale=data.get("scale", 1.0), shown=data.get("shown", True),
                translucent=data.get("translucent", False))


@cache
def _data() -> tuple[dict[str, Model], dict[str, str]]:
    raw = json.loads((STATIC / "mob-models.json").read_text(encoding="utf-8"))
    models = {item["id"]: Model(id=item["id"], name=item["name"], texture=tuple(item["texture"]),
                                entities=dict(item["entities"]), parts=tuple(_part(part) for part in item["parts"]),
                                note=item.get("note", ""), detect=item.get("detect", True))
              for item in raw["models"]}
    return models, dict(raw["players"])


def models() -> list[Model]:
    return list(_data()[0].values())


def model_for(entity: str | None) -> Model | None:
    """Model moba dla identyfikatora z CustomNPC; None dla gracza i modeli, których program nie zna."""
    if not entity:
        return None
    return next((model for model in _data()[0].values() if entity in model.entities), None)


def player_model(entity: str | None) -> str | None:
    """„classic”/„slim” dla postaci-graczy z CustomNPC (np. customnpcs:customnpcalex), inaczej None."""
    return _data()[1].get(entity or "")


def clean_entity(value) -> str:
    """Identyfikator moba albo pusty napis (gracz). Postacie-gracze z CustomNPC to też gracz."""
    if not isinstance(value, str) or not ENTITY_ID.fullmatch(value) or player_model(value):
        return ""
    return value


def entity_name(entity: str) -> str:
    """Polska nazwa moba; dla nieznanego modelu sam identyfikator."""
    model = model_for(entity)
    return model.entities[entity] if model else entity


def fits(model: Model, width: int, height: int) -> bool:
    """Czy tekstura tych wymiarów pasuje do modelu: wielokrotność wymiarów z gry albo (dla modeli 2:1)
    kwadrat, czyli tekstura rozciągnięta w pionie, jaką program zapisuje dla CustomNPC."""
    base_width, base_height = model.texture
    if width < base_width or width % base_width:
        return False
    return height == width // base_width * base_height or (base_width == 2 * base_height and height == width)


def for_game(image: Image.Image) -> Image.Image:
    """Teksturę 2:1 rozciąga w pionie do kwadratu (każdy wiersz dwa razy). CustomNPC zamienia prostokątną
    teksturę z linku na układ skina gracza 64×64 także na modelu moba, a kwadrat zostawia w spokoju.
    Gra liczy uv względem wymiarów tekstury, więc rozciągnięta wygląda na modelu tak samo."""
    if image.width != 2 * image.height:
        return image
    return image.resize((image.width, image.width), Image.Resampling.NEAREST)


# ---------------------------------------------------------------- siatka tekstury

def face_rects(box: Box) -> list[tuple[float, float, float, float]]:
    """Prostokąty ścian w teksturze (u1, v1, u2, v2), jak w ModelRenderer.ModelBox."""
    (u, v), (width, height, depth) = box.uv, box.size
    return [(u + depth, v, u + depth + width, v + depth),  # góra
            (u + depth + width, v, u + depth + 2 * width, v + depth),  # spód
            (u, v + depth, u + depth, v + depth + height),  # bok -x
            (u + depth, v + depth, u + depth + width, v + depth + height),  # przód
            (u + depth + width, v + depth, u + 2 * depth + width, v + depth + height),  # bok +x
            (u + 2 * depth + width, v + depth, u + 2 * depth + 2 * width, v + depth + height)]  # tył


def boxes(model: Model) -> list[Box]:
    """Wszystkie prostopadłościany modelu, także ukryte w podglądzie (siodło, galareta szlamu)."""
    def walk(parts):
        for part in parts:
            yield from part.boxes
            yield from walk(part.children)
    return list(walk(model.parts))


def _mask(size: tuple[int, int], rects) -> bytes:
    mask = Image.new("L", size)
    draw = ImageDraw.Draw(mask)
    for u1, v1, u2, v2 in rects:
        if u2 > u1 and v2 > v1:
            draw.rectangle((math.floor(u1), math.floor(v1), math.ceil(u2) - 1, math.ceil(v2) - 1), fill=255)
    return mask.tobytes()


@cache
def _model_masks(model_id: str) -> tuple[bytes, bytes]:
    """(wszystkie ściany, ściany, które tekstura moba powinna mieć zamalowane)."""
    model = _data()[0][model_id]
    every = boxes(model)
    return (_mask(model.texture, [rect for box in every for rect in face_rects(box)]),
            _mask(model.texture, [rect for box in every if not box.overlay for rect in face_rects(box)]))


@cache
def _player_masks(layout: str) -> tuple[tuple[int, int], bytes, bytes, tuple[int, ...]]:
    """Siatki skina gracza („classic”, „slim” albo „legacy” 64×32): (wymiary, wszystkie ściany, ściany warstwy
    wewnętrznej, numer piksela warstwy zewnętrznej leżącego nad danym pikselem wewnętrznej albo -1)."""
    parts = json.loads((STATIC / "skin-layout.json").read_text(encoding="utf-8"))["parts"]
    size = (64, 32) if layout == "legacy" else (64, 64)
    inner, outer = [], []
    twin = [-1] * (size[0] * size[1])
    for part in parts:
        width, height, depth = part["box"]
        if part.get("arm") and layout == "slim":
            width = 3
        if layout == "legacy" and part["id"].startswith("left"):
            continue  # stary format: lewe kończyny to lustro prawych
        rects = face_rects(Box(tuple(part["inner"]), (0, 0, 0), (width, height, depth)))
        inner += rects
        if layout != "legacy" or part["id"] == "head":
            du, dv = part["outer"][0] - part["inner"][0], part["outer"][1] - part["inner"][1]
            outer += [(u1 + du, v1 + dv, u2 + du, v2 + dv) for u1, v1, u2, v2 in rects]
            for u1, v1, u2, v2 in rects:
                for y in range(int(v1), int(v2)):
                    for x in range(int(u1), int(u2)):
                        twin[y * size[0] + x] = (y + dv) * size[0] + x + du
    return size, _mask(size, inner + outer), _mask(size, inner), tuple(twin)


def _painted(image: Image.Image, size: tuple[int, int]) -> list[bool]:
    return [value >= PAINTED for value in image.getchannel("A").resize(size, Image.Resampling.BOX).tobytes()]


def _score(painted: list[bool], allowed: bytes, required: bytes, twin: tuple[int, ...] = ()) -> float:
    """Dokładność (jaka część zamalowanych pikseli leży na ścianach modelu) razy pokrycie (jaka część
    ścian, które powinny być zamalowane, jest zamalowana). U gracza piksel warstwy wewnętrznej może
    zakrywać leżący nad nim piksel zewnętrznej (są skiny malowane prawie tylko na niej)."""
    total = inside = covered = need = 0
    for index, (paint, allow, must) in enumerate(zip(painted, allowed, required)):
        if paint:
            total += 1
            inside += allow > 0
        if must:
            need += 1
            covered += paint or (bool(twin) and twin[index] >= 0 and painted[twin[index]])
    if not total or not need:
        return 0.0
    return inside / total * covered / need


def scores(image: Image.Image) -> tuple[float, list[tuple[float, Model]]]:
    """(dopasowanie do skina gracza, [(dopasowanie, model moba)] od najlepszego)."""
    width, height = image.size
    if height == width:
        layouts = ("classic", "slim")
    elif width == 2 * height:
        layouts = ("legacy",)
    else:
        layouts = ()
    player = 0.0
    for layout in layouts:
        size, allowed, required, twin = _player_masks(layout)
        player = max(player, _score(_painted(image, size), allowed, required, twin))
    found = [(_score(_painted(image, model.texture), *_model_masks(model.id)), model)
             for model in models() if model.detect and fits(model, width, height)]
    return player, sorted(found, key=lambda item: -item[0])


@cache
def detection_version() -> str:
    """Zmienia się razem z modelami, progami i sposobem wykrywania. Pod nią Catalog pamięta wyniki detect()."""
    source = (STATIC / "mob-models.json").read_bytes() + f"{PAINTED}/{MIN_SCORE}/{PLAYER_MARGIN}/{ALGORITHM}".encode()
    return hashlib.sha256(source).hexdigest()[:16]


def detect(image: Image.Image) -> str:
    """Identyfikator moba, dla którego wygląda ta tekstura, albo pusty napis (skin gracza)."""
    player, found = scores(image)
    if found:
        best, model = found[0]
        if best >= MIN_SCORE and best >= player + PLAYER_MARGIN:
            return model.entity
    return ""


# ---------------------------------------------------------------- geometria (miniatury)

Vector = tuple[float, float, float]
Matrix = tuple[Vector, Vector, Vector]
IDENTITY: Matrix = ((1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0))


def _multiply(a: Matrix, b: Matrix) -> Matrix:
    return tuple(tuple(sum(a[row][k] * b[k][column] for k in range(3)) for column in range(3)) for row in range(3))


def _apply(matrix: Matrix, vector: Vector) -> Vector:
    return tuple(sum(matrix[row][k] * vector[k] for k in range(3)) for row in range(3))


def rotation(degrees_x: float, degrees_y: float, degrees_z: float) -> Matrix:
    """Obrót jak w grze: najpierw wokół X, potem Y, potem Z (macierz Rz·Ry·Rx)."""
    x, y, z = (math.radians(value) for value in (degrees_x, degrees_y, degrees_z))
    rx = ((1, 0, 0), (0, math.cos(x), -math.sin(x)), (0, math.sin(x), math.cos(x)))
    ry = ((math.cos(y), 0, math.sin(y)), (0, 1, 0), (-math.sin(y), 0, math.cos(y)))
    rz = ((math.cos(z), -math.sin(z), 0), (math.sin(z), math.cos(z), 0), (0, 0, 1))
    return _multiply(rz, _multiply(ry, rx))


_NORMALS = ((0, -1, 0), (0, 1, 0), (-1, 0, 0), (0, 0, -1), (1, 0, 0), (0, 0, 1))


def quads(box: Box) -> list[tuple[list[Vector], list[tuple[float, float]], Vector]]:
    """Ściany prostopadłościanu: (4 wierzchołki, ich uv w pikselach tekstury, normalna na zewnątrz),
    w kolejności i z odbiciem jak w ModelRenderer.ModelBox i TexturedQuad."""
    (x1, y1, z1), (w, h, d), grow = box.origin, box.size, box.inflate
    x2, y2, z2 = x1 + w + grow, y1 + h + grow, z1 + d + grow
    x1, y1, z1 = x1 - grow, y1 - grow, z1 - grow
    if box.mirror:
        x1, x2 = x2, x1
    v7, v0, v1, v2 = (x1, y1, z1), (x2, y1, z1), (x2, y2, z1), (x1, y2, z1)
    v3, v4, v5, v6 = (x1, y1, z2), (x2, y1, z2), (x2, y2, z2), (x1, y2, z2)
    u, v = box.uv
    corners = [[v4, v3, v7, v0], [v1, v2, v6, v5], [v7, v3, v6, v2], [v0, v7, v2, v1], [v4, v0, v1, v5],
               [v3, v4, v5, v6]]
    texture = [(u + d, v, u + d + w, v + d), (u + d + w, v + d, u + d + 2 * w, v),
               (u, v + d, u + d, v + d + h), (u + d, v + d, u + d + w, v + d + h),
               (u + d + w, v + d, u + 2 * d + w, v + d + h), (u + 2 * d + w, v + d, u + 2 * d + 2 * w, v + d + h)]
    out = []
    for points, (ua, va, ub, vb), normal in zip(corners, texture, _NORMALS):
        uvs = [(ub, va), (ua, va), (ua, vb), (ub, vb)]
        if box.mirror:
            points, uvs, normal = points[::-1], uvs[::-1], (-normal[0], normal[1], normal[2])
        out.append((points, uvs, normal))
    return out


@dataclass
class Quad:
    points: list[Vector]  # w świecie: x w prawo, y w górę (0 = ziemia), z do patrzącego (mob patrzy w +z)
    uvs: list[tuple[float, float]]
    normal: Vector
    flat: bool  # ściana płaskiego prostopadłościanu: widać ją z obu stron
    translucent: bool


def world_quads(model: Model) -> list[Quad]:
    """Widoczne w grze ściany modelu w pozycji spoczynkowej, w układzie świata."""
    out = []

    def walk(parts, matrix: Matrix, offset: Vector, shown: bool, translucent: bool):
        for part in parts:
            visible = shown and part.shown
            see_through = translucent or part.translucent
            local = tuple(tuple(value * part.scale for value in row)
                          for row in rotation(*part.rotation))
            pivot = tuple(value * part.scale for value in part.pivot)
            here = _multiply(matrix, local)
            origin = tuple(a + b for a, b in zip(_apply(matrix, pivot), offset))
            if visible:
                for box in part.boxes:
                    flat = min(box.size) == 0
                    for points, uvs, normal in quads(box):
                        world = [tuple(a + b for a, b in zip(_apply(here, point), origin)) for point in points]
                        world = [(x, 24 - y, -z) for x, y, z in world]
                        nx, ny, nz = _apply(here, normal)
                        length = math.sqrt(nx * nx + ny * ny + nz * nz) or 1.0
                        out.append(Quad(world, uvs, (nx / length, -ny / length, -nz / length), flat, see_through))
            walk(part.children, here, origin, visible, see_through)

    walk(model.parts, IDENTITY, (0.0, 0.0, 0.0), True, False)
    return out
