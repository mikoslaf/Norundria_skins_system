"""Miniatury galerii: postać widziana z przodu (obie warstwy), tak jak rysuje ją gra."""

import io
import json
from pathlib import Path

from PIL import Image

from ..imaging import MAX_SIDE, ImageError, is_standard_size

SIZE = (160, 320)
# Ten sam układ tekstury, z którego korzysta edytor w przeglądarce.
_LAYOUT = Path(__file__).parent / "static" / "skin-layout.json"
PARTS = {part["id"]: part for part in json.loads(_LAYOUT.read_text(encoding="utf-8"))["parts"]}


def front_view(png: bytes, model: str) -> bytes:
    with Image.open(io.BytesIO(png)) as source:
        if max(source.size) > MAX_SIDE:  # wymiary z nagłówka: obrazu „bomby” nawet nie dekodujemy
            raise ImageError(f"Obrazek jest za duży: {source.width}×{source.height} (limit {MAX_SIDE} px).")
        image = source.convert("RGBA")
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
