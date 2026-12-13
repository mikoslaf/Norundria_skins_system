"""Tworzy ikonę programu (skróty na pulpicie i karta przeglądarki): głowa postaci w kapturze.

    uv run python tools/make_icon.py
"""

from pathlib import Path

from PIL import Image

PIXELS = [
    "GGGGGGGG",
    "GggggggG",
    "GSSSSSSG",
    "GWKSSKWG",
    "GSSNNSSG",
    "GSBSSBSG",
    "GSBBBBSG",
    "GGBBBBGG",
]
COLOURS = {"G": (38, 92, 52), "g": (63, 138, 74), "S": (224, 176, 136), "W": (245, 245, 245),
           "K": (40, 44, 60), "N": (200, 150, 112), "B": (107, 68, 40)}
TARGET = Path(__file__).resolve().parents[1] / "norundria_skins" / "web" / "static" / "ikona.ico"


def main():
    face = Image.new("RGBA", (8, 8))
    face.putdata([(*COLOURS[char], 255) for row in PIXELS for char in row])
    big = face.resize((256, 256), Image.Resampling.NEAREST)
    big.save(TARGET, sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)])
    print(TARGET, TARGET.stat().st_size, "B")


if __name__ == "__main__":
    main()
