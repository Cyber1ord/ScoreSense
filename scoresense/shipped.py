"""History that travels inside the app: past games and their prices. ESPN shows a game's price only until it starts, so a phone that was not looking at the time can never
save it, while the models learn most from exactly those prices. tools/ship_history.py makes the files; each is added to the phone's own data once."""
import gzip
import json
import pkgutil
import zlib

FILES = ("bbseed.json.gz",)
_kept = {}


def raw(name):
    try:
        return pkgutil.get_data("scoresense", name) or b""
    except Exception:
        return b""


def read(name):
    """The file's content, or {} when the app came without it."""
    data = raw(name)
    tag = zlib.crc32(data)
    if _kept.get(name, (None,))[0] != tag:
        _kept[name] = (tag, json.loads(gzip.decompress(data)) if data else {})
    return _kept[name][1]


def _mark(conn, name):
    conn.execute("INSERT OR REPLACE INTO settings (key, value) VALUES (?, ?)", ("shipped_" + name.split(".")[0], f"{zlib.crc32(raw(name)):08x}"))


def had(conn):
    """Counts every file as already added: for a database that must hold only what somebody saved."""
    for name in FILES:
        if raw(name):
            _mark(conn, name)


def once(conn, name, add):
    """Runs add(content) the first time this phone meets this very file. Returns what add gives, or 0."""
    data = raw(name)
    row = conn.execute("SELECT value FROM settings WHERE key=?", ("shipped_" + name.split(".")[0],)).fetchone()
    if not data or (row and row[0] == f"{zlib.crc32(data):08x}"):
        return 0
    n = add(read(name))
    _mark(conn, name)
    conn.commit()
    return n
