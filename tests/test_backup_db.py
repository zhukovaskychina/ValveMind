import sqlite3

from scripts.backup_db import backup_databases


def _make_db(path):
    conn = sqlite3.connect(str(path))
    conn.execute("CREATE TABLE t (id INTEGER PRIMARY KEY, name TEXT)")
    conn.execute("INSERT INTO t (name) VALUES ('x')")
    conn.commit()
    conn.close()


def test_backup_databases_creates_readable_copies(tmp_path):
    source = tmp_path / "jobs.db"
    _make_db(source)
    missing = tmp_path / "missing.db"

    out_dir = tmp_path / "backups"
    written = backup_databases([source, missing], out_dir)

    assert len(written) == 1
    copies = list(out_dir.glob("jobs-*.db"))
    assert len(copies) == 1
    conn = sqlite3.connect(str(copies[0]))
    assert conn.execute("SELECT name FROM t").fetchone()[0] == "x"
    conn.close()
