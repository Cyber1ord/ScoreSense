import glob, os, shutil, subprocess
import pytest

OLD = next((p for p in (shutil.which(x) for x in ("python3.10", "python3.11")) if p), None)


@pytest.mark.skipif(OLD is None, reason="no older Python installed")
def test_every_module_compiles_on_the_phones_older_python():
    """The Android app runs Python 3.10, which rejects syntax newer Pythons allow (a backslash inside an f-string expression crashed the app at start-up)."""
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    for f in glob.glob(os.path.join(root, "scoresense", "**", "*.py"), recursive=True):
        r = subprocess.run([OLD, "-c", "import sys;compile(open(sys.argv[1],encoding='utf-8').read(),sys.argv[1],'exec')", f], capture_output=True, text=True)
        assert r.returncode == 0, f"{f}: {r.stderr[-300:]}"
