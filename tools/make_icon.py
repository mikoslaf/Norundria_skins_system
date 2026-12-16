"""Tworzy ikonę programu (skróty na pulpicie, ikonka przy zegarze i karta przeglądarki) z logo Norundrii.

    uv run python tools/make_icon.py
"""

from pathlib import Path

from PIL import Image

STATIC = Path(__file__).resolve().parents[1] / "norundria_skins" / "web" / "static"
SOURCE = STATIC / "logo.png"
TARGET = STATIC / "ikona.ico"
SIZES = (16, 24, 32, 48, 64, 128, 256)
SMALL = 48  # do tego rozmiaru ozdobna ramka zlewa się w szum, więc ją przycinamy
FRAME = 0.07  # szerokość ramki jako część boku logo


def main():
    logo = Image.open(SOURCE).convert("RGBA")
    border = round(logo.width * FRAME)
    inner = logo.crop((border, border, logo.width - border, logo.height - border))
    images = [(inner if size <= SMALL else logo).resize((size, size), Image.Resampling.LANCZOS) for size in SIZES]
    images[-1].save(TARGET, sizes=[image.size for image in images], append_images=images[:-1])
    print(TARGET, TARGET.stat().st_size, "B")


if __name__ == "__main__":
    main()
