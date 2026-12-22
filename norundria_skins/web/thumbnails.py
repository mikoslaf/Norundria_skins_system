"""Miniatury galerii: postać widziana z przodu (obie warstwy), tak jak rysuje ją gra, a mob z ukosa."""

import io
import json
import math
from functools import cache
from pathlib import Path

from PIL import Image

from .. import mobs
from ..imaging import MAX_SIDE, ImageError, is_standard_size

SIZE = (160, 320)
MOB_SIZE = (300, 240)
_SUPERSAMPLE = 2  # rysujemy w podwójnej rozdzielczości i zmniejszamy: gładkie krawędzie skośnych ścian
_VIEW = (20.0, -35.0)  # pochylenie i obrót kamery w stopniach: widać przód, lewy bok i grzbiet moba
# Oświetlenie jak u bytów w grze: dwa światła kierunkowe z góry i stałe tło.
_LIGHTS = tuple(tuple(value / math.dist((0, 0, 0), light) for value in light) for light in ((0.2, 1.0, -0.7),
                                                                                          (-0.2, 1.0, 0.7)))
# Ten sam układ tekstury, z którego korzysta edytor w przeglądarce.
_LAYOUT = Path(__file__).parent / "static" / "skin-layout.json"
PARTS = {part["id"]: part for part in json.loads(_LAYOUT.read_text(encoding="utf-8"))["parts"]}


def _open(png: bytes) -> Image.Image:
    with Image.open(io.BytesIO(png)) as source:
        if max(source.size) > MAX_SIDE:  # wymiary z nagłówka: obrazu „bomby” nawet nie dekodujemy
            raise ImageError(f"Obrazek jest za duży: {source.width}×{source.height} (limit {MAX_SIDE} px).")
        return source.convert("RGBA")


def front_view(png: bytes, model: str) -> bytes:
    image = _open(png)
    width, height = image.size
    if not is_standard_size(width, height):
        image.thumbnail(SIZE, Image.Resampling.NEAREST)  # nietypowe wymiary: pokazujemy teksturę
        return _png(image)

    scale = width // 64
    legacy = height != width
    arm = 3 if model == "slim" and not legacy else 4
    canvas = Image.new("RGBA", (16 * scale, 32 * scale))

    def front(name, layer):
        """Przednia ściana części: za górną i boczną ścianą w siatce."""
        width_, height_, depth = PARTS[name]["box"]
        if PARTS[name].get("arm"):
            width_ = arm
        u, v = PARTS[name][layer]
        x, y = u + depth, v + depth
        return image.crop((x * scale, y * scale, (x + width_) * scale, (y + height_) * scale))

    def base(piece, x, y):
        piece.putalpha(255)  # warstwa podstawowa jest w grze zawsze nieprzezroczysta
        canvas.paste(piece, (x * scale, y * scale))

    def overlay(piece, x, y):
        canvas.alpha_composite(piece, (x * scale, y * scale))

    places = {"head": (4, 0), "body": (4, 8), "rightArm": (4 - arm, 8), "leftArm": (12, 8),
              "rightLeg": (4, 20), "leftLeg": (8, 20)}
    inner = {}
    for name in PARTS:  # prawe kończyny są w pliku układu przed lewymi
        if legacy and name.startswith("left"):  # stary format: lewe to lustro prawych
            inner[name] = inner[name.replace("left", "right")].transpose(Image.Transpose.FLIP_LEFT_RIGHT)
        else:
            inner[name] = front(name, "inner")
        base(inner[name], *places[name])

    hat = front("head", "outer")
    # W starym formacie w pełni zamalowana „czapka” jest przez grę ignorowana.
    if not legacy or hat.getchannel("A").getextrema()[0] < 255:
        overlay(hat, *places["head"])
    if not legacy:
        for name in PARTS:
            if name != "head":
                overlay(front(name, "outer"), *places[name])
    # Powiększamy bez rozmywania pikseli. Większe od miniatury HD (1024) zmniejszamy, uśredniając,
    # bo samo pomijanie co któregoś piksela gubiłoby drobne szczegóły.
    smaller = canvas.width > SIZE[0]
    return _png(canvas.resize(SIZE, Image.Resampling.BOX if smaller else Image.Resampling.NEAREST))


def _png(image: Image.Image) -> bytes:
    buffer = io.BytesIO()
    image.save(buffer, "PNG")
    return buffer.getvalue()


# ---------------------------------------------------------------- moby

def _rotate(vector, pitch: float, yaw: float):
    x, y, z = vector
    x, z = x * math.cos(yaw) + z * math.sin(yaw), -x * math.sin(yaw) + z * math.cos(yaw)
    y, z = y * math.cos(pitch) - z * math.sin(pitch), y * math.sin(pitch) + z * math.cos(pitch)
    return x, y, z


@cache
def _scene(model_id: str) -> tuple[list[tuple], tuple[float, float, float, float]]:
    """Ściany modelu widziane z kamery: (punkty na ekranie z głębokością, uv, jasność, płaska, półprzezroczysta)
    oraz zakres ekranu (x od, y od, x do, y do). Jednostką jest piksel modelu."""
    model = next(model for model in mobs.models() if model.id == model_id)
    pitch, yaw = (math.radians(value) for value in _VIEW)
    faces = []
    for quad in mobs.world_quads(model):
        points = [_rotate(point, pitch, yaw) for point in quad.points]
        facing = _rotate(quad.normal, pitch, yaw)[2]
        if facing <= 1e-6 and not quad.flat:
            continue  # tylna ściana bryły: zasłania ją przednia
        normal = quad.normal if facing > 0 else tuple(-value for value in quad.normal)
        light = min(1.0, 0.45 + 0.55 * sum(max(0.0, sum(a * b for a, b in zip(normal, source)))
                                         for source in _LIGHTS))
        faces.append(([(x, -y, z) for x, y, z in points], quad.uvs, light, quad.translucent))
    xs = [x for points, *_ in faces for x, _, _ in points]
    ys = [y for points, *_ in faces for _, y, _ in points]
    return faces, (min(xs), min(ys), max(xs), max(ys))


def mob_view(png: bytes, entity: str) -> bytes:
    """Mob z ukosa, oświetlony jak w grze. Model, którego program nie zna: sama tekstura, w pikselach
    powiększona do rozmiaru miniatur mobów (całe razy) albo zmniejszona, gdy jest większa."""
    image = _open(png)
    model = mobs.model_for(entity)
    if model is None:
        times = min(MOB_SIZE[0] // image.width, MOB_SIZE[1] // image.height)
        if times > 1:
            image = image.resize((image.width * times, image.height * times), Image.Resampling.NEAREST)
        image.thumbnail(MOB_SIZE, Image.Resampling.NEAREST)
        return _png(image)
    faces, (left, top, right, bottom) = _scene(model.id)
    width, height = MOB_SIZE[0] * _SUPERSAMPLE, MOB_SIZE[1] * _SUPERSAMPLE
    scale = min(width * 0.92 / (right - left), height * 0.92 / (bottom - top))
    shift_x = (width - (right - left) * scale) / 2 - left * scale
    shift_y = (height - (bottom - top) * scale) / 2 - top * scale
    pixels = image.tobytes()
    texture_width, texture_height = image.size
    per_u, per_v = texture_width / model.texture[0], texture_height / model.texture[1]
    colour = bytearray(width * height * 4)
    depth = [-math.inf] * (width * height)
    for translucent_pass in (False, True):
        for points, uvs, light, translucent in faces:
            if translucent != translucent_pass:
                continue
            screen = [(x * scale + shift_x, y * scale + shift_y, z) for x, y, z in points]
            _fill(screen, uvs, light, translucent, pixels, texture_width, texture_height, per_u, per_v,
                  colour, depth, width, height)
    canvas = Image.frombytes("RGBA", (width, height), bytes(colour))
    # Zmniejszamy z przemnożoną przezroczystością, żeby krawędzie nie dostały ciemnej obwódki.
    return _png(canvas.convert("RGBa").resize(MOB_SIZE, Image.Resampling.BOX).convert("RGBA"))


def _fill(screen, uvs, light, translucent, pixels, texture_width, texture_height, per_u, per_v,
          colour, depth, width, height) -> None:
    """Rysuje jedną ścianę (równoległobok) z buforem głębokości. Ściana zaczyna się w wierzchołku 1:
    oś s biegnie do wierzchołka 0, oś t do wierzchołka 2."""
    (x0, y0, z0), (x1, y1, z1), (x2, y2, z2), _ = screen
    sx, sy, tx, ty = x0 - x1, y0 - y1, x2 - x1, y2 - y1
    det = sx * ty - sy * tx
    if abs(det) < 1e-9:
        return  # ściana widziana z boku
    (u0, v0), (u1, v1), (u2, v2), _ = uvs
    du_s, du_t, dv_s, dv_t = u0 - u1, u2 - u1, v0 - v1, v2 - v1
    dz_s, dz_t = z0 - z1, z2 - z1
    # Piksele tekstury tej ściany (do przycięcia próbki na krawędzi).
    first_u = math.floor(min(u0, u1, u2) * per_u)
    last_u = max(first_u, math.ceil(max(u0, u1, u2) * per_u) - 1)
    first_v = math.floor(min(v0, v1, v2) * per_v)
    last_v = max(first_v, math.ceil(max(v0, v1, v2) * per_v) - 1)
    last_u, last_v = min(last_u, texture_width - 1), min(last_v, texture_height - 1)
    xs = [point[0] for point in screen]
    ys = [point[1] for point in screen]
    row_from, row_to = max(0, math.floor(min(ys))), min(height - 1, math.ceil(max(ys)))
    column_from, column_to = max(0, math.floor(min(xs))), min(width - 1, math.ceil(max(xs)))
    # s i t zmieniają się liniowo wzdłuż wiersza.
    s_dx, t_dx = ty / det, -sy / det
    for row in range(row_from, row_to + 1):
        py = row + 0.5 - y1
        # s(x) = s_base + s_dx * (x + 0.5 - x1), t(x) analogicznie; szukamy x, dla których oba są w [0, 1].
        s_base, t_base = -py * tx / det, py * sx / det
        low, high = float(column_from), float(column_to)
        for base, step in ((s_base, s_dx), (t_base, t_dx)):
            if abs(step) < 1e-12:
                if not 0.0 <= base <= 1.0:
                    low, high = 1.0, 0.0
                continue
            a, b = (0.0 - base) / step, (1.0 - base) / step
            if a > b:
                a, b = b, a
            low, high = max(low, a + x1 - 0.5), min(high, b + x1 - 0.5)
        if low > high:
            continue
        for column in range(max(column_from, math.ceil(low)), min(column_to, math.floor(high)) + 1):
            px = column + 0.5 - x1
            s = s_base + s_dx * px
            t = t_base + t_dx * px
            z = z1 + s * dz_s + t * dz_t
            index = row * width + column
            if z <= depth[index]:
                continue
            u = min(max(math.floor((u1 + s * du_s + t * du_t) * per_u), first_u), last_u)
            v = min(max(math.floor((v1 + s * dv_s + t * dv_t) * per_v), first_v), last_v)
            at = (v * texture_width + u) * 4
            alpha = pixels[at + 3]
            if alpha < 26:  # jak w grze: prawie przezroczyste piksele nie są rysowane
                continue
            out = index * 4
            if translucent:
                keep = 1.0 - alpha / 255.0
                for channel in range(3):
                    colour[out + channel] = int(colour[out + channel] * keep + pixels[at + channel] * light
                                                * (1.0 - keep))
                colour[out + 3] = max(colour[out + 3], alpha)
            else:
                depth[index] = z
                colour[out] = int(pixels[at] * light)
                colour[out + 1] = int(pixels[at + 1] * light)
                colour[out + 2] = int(pixels[at + 2] * light)
                colour[out + 3] = 255
