"""Packages ScoreSense into a stand-alone program with PyInstaller. On a Mac it makes dist/ScoreSense.app."""
import os
import sys
from pathlib import Path

import PyInstaller.__main__

ROOT = Path(__file__).resolve().parent.parent
os.chdir(ROOT)
args = ["scoresense_app.py", "--name", "ScoreSense", "--noconfirm", "--clean",
        "--collect-all", "streamlit", "--copy-metadata", "streamlit", "--paths", str(ROOT), "--exclude-module", "pkg_resources",
        "--add-data", f"app.py{os.pathsep}.", "--add-data", f".streamlit{os.pathsep}.streamlit"]
# app.py (loaded by Streamlit, not imported by us) uses these, so PyInstaller must be told about them
for module in ["scoresense"] + [f"scoresense.{p.stem}" for p in (ROOT / "scoresense").glob("*.py") if p.stem != "__init__"]:
    args += ["--hidden-import", module]
if sys.platform == "darwin":
    args += ["--windowed", "--osx-bundle-identifier", "com.scoresense.app",
             "--hidden-import", "webview.platforms.cocoa"]
    if Path("build/ScoreSense.icns").exists():
        args += ["--icon", "build/ScoreSense.icns"]
PyInstaller.__main__.run(args)
