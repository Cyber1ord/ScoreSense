"""Draws the Mac app icon to build/ScoreSense.icns."""
from pathlib import Path

from icon_art import draw_icon


def main() -> None:
    out = Path(__file__).resolve().parent.parent / "build" / "ScoreSense.icns"
    out.parent.mkdir(exist_ok=True)
    img = draw_icon(1024)
    img.save(out, format="ICNS")
    print("icon", out)


if __name__ == "__main__":
    main()
