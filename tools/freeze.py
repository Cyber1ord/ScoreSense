"""Packages ScoreSense into a stand-alone program with PyInstaller. On a Mac it makes dist/ScoreSense.app."""
import os
import sys
from pathlib import Path

import PyInstaller.__main__

ROOT = Path(__file__).resolve().parent.parent
os.chdir(ROOT)
args = ["scoresense_app.py", "--name", "ScoreSense", "--noconfirm", "--clean",
        "--paths", str(ROOT), "--exclude-module", "pkg_resources"]
for p in (ROOT / "scoresense").glob("*.py"):
    args += ["--hidden-import", "scoresense" if p.stem == "__init__" else f"scoresense.{p.stem}"]
if sys.platform == "darwin":
    args += ["--windowed", "--osx-bundle-identifier", "com.scoresense.app"]
    if Path("build/ScoreSense.icns").exists():
        args += ["--icon", "build/ScoreSense.icns"]
PyInstaller.__main__.run(args)
