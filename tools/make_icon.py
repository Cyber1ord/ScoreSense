"""Draws the app icon (yellow S on dark gray) to build/ScoreSense.icns."""
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

FONTS = ["/System/Library/Fonts/Supplemental/Arial Bold.ttf", "/System/Library/Fonts/Helvetica.ttc",
         "DejaVuSans-Bold.ttf"]


def main() -> None:
    out = Path(__file__).resolve().parent.parent / "build" / "ScoreSense.icns"
    out.parent.mkdir(exist_ok=True)
    img = Image.new("RGBA", (1024, 1024), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle((60, 60, 964, 964), radius=200, fill=(28, 28, 28, 255), outline=(255, 212, 0, 255), width=28)
    font = None
    for name in FONTS:
        try:
            font = ImageFont.truetype(name, 620)
            break
        except OSError:
            continue
    d.text((512, 520), "S", fill=(255, 212, 0, 255), font=font or ImageFont.load_default(620), anchor="mm")
    img.save(out, format="ICNS")
    print("icon", out)


if __name__ == "__main__":
    main()
