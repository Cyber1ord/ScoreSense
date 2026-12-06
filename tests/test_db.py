from scoresense.db import connect, init_schema


def test_init_schema_creates_tables_and_is_idempotent():
    conn = connect(":memory:")
    init_schema(conn)
    init_schema(conn)  # second call must not fail
    names = {r["name"] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    assert {"matches", "fixtures", "aliases", "predictions"} <= names
