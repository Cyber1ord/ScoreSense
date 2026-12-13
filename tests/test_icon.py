import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
from icon_art import draw_icon, GREEN, YELLOW  # noqa: E402


def test_icon_has_ball_ring_and_clear_corners():
    im = draw_icon(200)
    assert im.size == (200, 200)
    assert im.getpixel((2, 2))[3] == 0                      # rounded corner is see-through
    assert im.getpixel((70, 70))[:3] == YELLOW[:3]         # ball
    assert im.getpixel((88, 98))[:3] == (28, 28, 28)        # the bold check mark (the proof) in dark on the ball
    column = [im.getpixel((100, y))[:3] for y in range(5, 40)]
    assert GREEN[:3] in column                              # top of the green ring


def test_android_files_for_icon_and_screens_exist():
    main = ROOT / "android/app/src/main"
    for d in ("mdpi", "hdpi", "xhdpi", "xxhdpi", "xxxhdpi"):
        assert (main / f"res/mipmap-{d}/ic_launcher.png").exists()
    assert 'android:icon="@mipmap/ic_launcher"' in (main / "AndroidManifest.xml").read_text()
    for page in ("splash.html", "goodbye.html"):
        assert "Adeyemo Raphael" in (main / "assets" / page).read_text()
