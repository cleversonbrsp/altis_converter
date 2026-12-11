"""Gera assets/icon.png e assets/icon.ico (precisa de Pillow). Mesmo desenho do icon.svg."""

from pathlib import Path

from PIL import Image, ImageDraw

SIZE, SCALE = 256, 4
ASSETS = Path(__file__).resolve().parent.parent / "assets"


def main() -> None:
    big = SIZE * SCALE
    start, end = (229, 51, 63), (255, 122, 69)
    ramp = Image.new("RGB", (256, 256))
    ramp.putdata([
        tuple(a + (b - a) * (x + y) // 510 for a, b in zip(start, end))
        for y in range(256) for x in range(256)
    ])
    mask = Image.new("L", (big, big), 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, big - 1, big - 1), 58 * SCALE, fill=255)
    icon = Image.new("RGBA", (big, big), (0, 0, 0, 0))
    icon.paste(ramp.resize((big, big)), (0, 0), mask)
    draw = ImageDraw.Draw(icon)
    draw.ellipse((38 * SCALE, 38 * SCALE, 218 * SCALE, 218 * SCALE), outline="white", width=16 * SCALE)
    draw.polygon([(104 * SCALE, 86 * SCALE), (178 * SCALE, 128 * SCALE), (104 * SCALE, 170 * SCALE)],
                 fill="white")
    icon = icon.resize((SIZE, SIZE), Image.LANCZOS)
    ASSETS.mkdir(exist_ok=True)
    icon.save(ASSETS / "icon.png")
    icon.save(ASSETS / "icon.ico", sizes=[(n, n) for n in (16, 32, 48, 64, 128, 256)])


if __name__ == "__main__":
    main()
