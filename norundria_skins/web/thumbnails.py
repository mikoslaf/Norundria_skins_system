"""Miniatury galerii: postać widziana z przodu (obie warstwy), tak jak rysuje ją gra."""

import io

from PIL import Image

from ..imaging import is_standard_size

SIZE = (160, 320)


def front_view(png: bytes, model: str) -> bytes:
    with Image.open(io.BytesIO(png)) as source:
        image = source.convert("RGBA")
    width, height = image.size
    if not is_standard_size(width, height):
        image.thumbnail(SIZE, Image.Resampling.NEAREST)  # nietypowe wymiary: pokazujemy teksturę
        return _png(image)

    scale = width // 64
    legacy = height != width
    arm = 3 if model == "slim" and not legacy else 4
    canvas = Image.new("RGBA", (16 * scale, 32 * scale))

    def part(x, y, w, h):
        return image.crop((x * scale, y * scale, (x + w) * scale, (y + h) * scale))

    def base(piece, x, y):
        piece.putalpha(255)  # warstwa podstawowa jest w grze zawsze nieprzezroczysta
        canvas.paste(piece, (x * scale, y * scale))

    def overlay(piece, x, y):
        canvas.alpha_composite(piece, (x * scale, y * scale))

    right_arm, right_leg = part(44, 20, arm, 12), part(4, 20, 4, 12)
    if legacy:  # stary format: lewe kończyny to lustro prawych
        left_arm = right_arm.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
        left_leg = right_leg.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
    else:
        left_arm, left_leg = part(36, 52, arm, 12), part(20, 52, 4, 12)

    base(part(8, 8, 8, 8), 4, 0)
    base(part(20, 20, 8, 12), 4, 8)
    base(right_arm, 4 - arm, 8)
    base(left_arm, 12, 8)
    base(right_leg, 4, 20)
    base(left_leg, 8, 20)

    hat = part(40, 8, 8, 8)
    # W starym formacie w pełni zamalowana „czapka” jest przez grę ignorowana.
    if not legacy or hat.getchannel("A").getextrema()[0] < 255:
        overlay(hat, 4, 0)
    if not legacy:
        overlay(part(20, 36, 8, 12), 4, 8)
        overlay(part(44, 36, arm, 12), 4 - arm, 8)
        overlay(part(52, 52, arm, 12), 12, 8)
        overlay(part(4, 36, 4, 12), 4, 20)
        overlay(part(4, 52, 4, 12), 8, 20)
    return _png(canvas.resize(SIZE, Image.Resampling.NEAREST))


def _png(image: Image.Image) -> bytes:
    buffer = io.BytesIO()
    image.save(buffer, "PNG")
    return buffer.getvalue()
