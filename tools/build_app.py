"""Builds dist/ScoreSense.app and dist/ScoreSense-Mac.zip from this folder. Run: python tools/build_app.py"""
import os
import plistlib
import shutil
import subprocess
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
DIST = ROOT / "dist"
APP = DIST / "ScoreSense.app"


def icon(path: Path) -> None:
    img = Image.new("RGBA", (1024, 1024), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle((60, 60, 964, 964), radius=200, fill=(28, 28, 28, 255))
    d.rounded_rectangle((60, 60, 964, 964), radius=200, outline=(255, 212, 0, 255), width=28)
    try:
        font = ImageFont.truetype("DejaVuSans-Bold.ttf", 620)
    except OSError:
        font = ImageFont.load_default()
    d.text((512, 520), "S", fill=(255, 212, 0, 255), font=font, anchor="mm")
    img.save(path, format="ICNS")


def main() -> None:
    shutil.rmtree(DIST, ignore_errors=True)
    macos, res = APP / "Contents" / "MacOS", APP / "Contents" / "Resources"
    (res / "app").mkdir(parents=True)
    macos.mkdir(parents=True)
    ignore = shutil.ignore_patterns("__pycache__", "*.pyc")
    shutil.copytree(ROOT / "scoresense", res / "app" / "scoresense", ignore=ignore)
    shutil.copytree(ROOT / ".streamlit", res / "app" / ".streamlit")
    for name in ("app.py", "requirements.txt"):
        shutil.copy(ROOT / name, res / "app" / name)
    shutil.copy(ROOT / "tools" / "launcher.sh", macos / "ScoreSense")
    os.chmod(macos / "ScoreSense", 0o755)
    icon(res / "ScoreSense.icns")
    (APP / "Contents" / "Info.plist").write_bytes(plistlib.dumps({
        "CFBundleName": "ScoreSense", "CFBundleDisplayName": "ScoreSense",
        "CFBundleIdentifier": "com.scoresense.app", "CFBundleVersion": "0.2", "CFBundleShortVersionString": "0.2",
        "CFBundlePackageType": "APPL", "CFBundleExecutable": "ScoreSense", "CFBundleIconFile": "ScoreSense",
        "LSMinimumSystemVersion": "12.0", "LSUIElement": True, "NSHighResolutionCapable": True}))
    shutil.copy(ROOT / "tools" / "MAC-README.txt", DIST / "READ ME FIRST.txt")
    subprocess.run(["zip", "-qry", "ScoreSense-Mac.zip", "ScoreSense.app", "READ ME FIRST.txt"], cwd=DIST, check=True)
    print("built", DIST / "ScoreSense-Mac.zip")


if __name__ == "__main__":
    main()
