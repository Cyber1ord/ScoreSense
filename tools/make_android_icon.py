"""Writes the Android launcher icons (all densities) into android/app/src/main/res/."""
from pathlib import Path

from icon_art import draw_icon

SIZES = {"mdpi": 48, "hdpi": 72, "xhdpi": 96, "xxhdpi": 144, "xxxhdpi": 192}


def main():
    res = Path(__file__).resolve().parent.parent / "android" / "app" / "src" / "main" / "res"
    for name, px in SIZES.items():
        out = res / f"mipmap-{name}"
        out.mkdir(parents=True, exist_ok=True)
        for fname in ("ic_launcher.png",):
            draw_icon(px).save(out / fname)
    print("icons written to", res)


if __name__ == "__main__":
    main()
