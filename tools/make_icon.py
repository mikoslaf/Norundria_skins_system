"""Tworzy ikonę programu (skróty na pulpicie, ikonka przy zegarze i karta przeglądarki) z logo Norundrii.

    uv run python tools/make_icon.py

Całe logo (ozdobna ramka, szare skrzydła, drobny wzór) w 16–48 px zlewa się w szum. Ikona to więc sama
litera N z logo na zaokrąglonej płytce w kolorze pergaminu, z ciemną obwódką widoczną na każdej tapecie.
W małych rozmiarach kreski litery są grubsze i mają ciemny obrys, żeby dało się ją rozpoznać.
"""

from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter

STATIC = Path(__file__).resolve().parents[1] / "norundria_skins" / "web" / "static"
SOURCE = STATIC / "logo.png"
TARGET = STATIC / "ikona.ico"
SIZES = (16, 24, 32, 48, 64, 128, 256)
SCALE = 4  # każda klatka jest rysowana 4 razy większa i dopiero potem zmniejszana

PAPER_LIGHT, PAPER_DARK = (226, 196, 140), (178, 138, 82)  # pergamin: jaśniejszy w środku płytki
EDGE = (74, 48, 22)  # obwódka płytki
OUTLINE = (14, 22, 62)  # obrys litery
FILL = (34, 58, 150)  # niebieski w miejscach, o które litera jest pogrubiona
SHADOW = (60, 40, 20)
# Grubość pogrubienia i obrysu w pikselach ikony (litera z logo ma cienkie kreski).
THICKEN = {16: 0.2, 24: 0.4, 32: 0.5, 48: 0.4, 64: 0.3}
RING = {16: 0.6, 24: 0.9, 32: 1.1, 48: 1.2, 64: 1.2}


def letter_mask(logo: Image.Image) -> Image.Image:
    """Niebieskie piksele litery N: tylko największy spójny kawałek, bez plamek z ramki."""
    mask = Image.new("L", logo.size)
    source, target = logo.load(), mask.load()
    for y in range(logo.height):
        for x in range(logo.width):
            r, g, b = source[x, y][:3]
            if b > r + 25 and b > g + 5:
                target[x, y] = 255
    mask = mask.filter(ImageFilter.MinFilter(3)).filter(ImageFilter.MaxFilter(3))
    pixels, seen, best = mask.load(), set(), []
    for y in range(mask.height):
        for x in range(mask.width):
            if not pixels[x, y] or (x, y) in seen:
                continue
            stack, part = [(x, y)], []
            seen.add((x, y))
            while stack:
                cx, cy = stack.pop()
                part.append((cx, cy))
                for nx, ny in ((cx + 1, cy), (cx - 1, cy), (cx, cy + 1), (cx, cy - 1)):
                    if 0 <= nx < mask.width and 0 <= ny < mask.height and pixels[nx, ny] and (nx, ny) not in seen:
                        seen.add((nx, ny))
                        stack.append((nx, ny))
            if len(part) > len(best):
                best = part
    clean = Image.new("L", mask.size)
    out = clean.load()
    for x, y in best:
        out[x, y] = 255
    return clean


def grow(mask: Image.Image, radius: float) -> Image.Image:
    size = 2 * round(radius) + 1
    return mask.filter(ImageFilter.MaxFilter(size)) if size > 1 else mask


def plate(big: int) -> Image.Image:
    radius = round(big * 0.2)
    border = max(round(SCALE * 0.8), round(big * 0.028))
    outer, inner = Image.new("L", (big, big)), Image.new("L", (big, big))
    ImageDraw.Draw(outer).rounded_rectangle((0, 0, big - 1, big - 1), radius, fill=255)
    ImageDraw.Draw(inner).rounded_rectangle((border, border, big - 1 - border, big - 1 - border),
                                            max(radius - border, 1), fill=255)
    gradient = Image.radial_gradient("L").resize((big, big))  # 0 w środku, 255 na brzegu
    paper = Image.composite(Image.new("RGB", (big, big), PAPER_DARK), Image.new("RGB", (big, big), PAPER_LIGHT),
                            gradient)
    out = Image.new("RGBA", (big, big))
    out.paste(Image.new("RGB", (big, big), EDGE), (0, 0), outer)
    out.paste(paper, (0, 0), inner)
    return out


def frame(size: int, logo: Image.Image, mask: Image.Image) -> Image.Image:
    big, unit = size * SCALE, SCALE  # unit: jeden piksel ikony w pikselach roboczych
    out = plate(big)
    box = mask.getbbox()
    letter, shape = logo.crop(box), mask.crop(box)
    k = big * (0.9 if size <= 24 else 0.84) / max(letter.size)
    letter = letter.resize((round(letter.width * k), round(letter.height * k)), Image.Resampling.LANCZOS)
    shape = shape.resize(letter.size, Image.Resampling.LANCZOS)
    body = grow(shape, THICKEN.get(size, 0.2) * unit)
    ring = grow(body, RING.get(size, 1.4) * unit)
    colour = Image.composite(letter, Image.new("RGB", letter.size, FILL), shape.point(lambda v: 255 if v > 128 else 0))
    if size <= 32:  # drobny wzór na literze to w małej ikonie szum: kolor bardziej jednolity
        colour = Image.blend(colour, colour.filter(ImageFilter.GaussianBlur(unit * 0.8)), 0.6)
    x, y = (big - letter.width) // 2, (big - letter.height) // 2
    shadow = ring.filter(ImageFilter.GaussianBlur(unit * 0.8)).point(lambda v: v // 2)
    out.paste(Image.new("RGB", letter.size, SHADOW), (x + round(unit * 0.6), y + round(unit * 0.8)), shadow)
    out.paste(Image.new("RGB", letter.size, OUTLINE), (x, y), ring)
    out.paste(colour, (x, y), body)
    small = out.resize((size, size), Image.Resampling.LANCZOS)
    if size <= 48:
        small = small.filter(ImageFilter.UnsharpMask(radius=0.6, percent=60, threshold=0))
    return small


def main():
    logo = Image.open(SOURCE).convert("RGB")
    mask = letter_mask(logo)
    images = [frame(size, logo, mask) for size in SIZES]
    images[-1].save(TARGET, sizes=[image.size for image in images], append_images=images[:-1])
    print(TARGET, TARGET.stat().st_size, "B")


if __name__ == "__main__":
    main()
