"""Inspect local SQLite schema and row counts without creating journal files."""
import argparse
from pathlib import Path
import json
import sqlite3
import time


def inspect(path):
    uri = path.resolve().as_uri() + "?mode=ro&immutable=1"
    with sqlite3.connect(uri, uri=True) as db:
        db.row_factory = sqlite3.Row
        tables = {}
        for row in db.execute("SELECT name, sql FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'"):
            name = row["name"]
            quoted = '"' + name.replace('"', '""') + '"'
            columns = [dict(r) for r in db.execute("PRAGMA table_info(" + quoted + ")")]
            indexes = [dict(r) for r in db.execute("PRAGMA index_list(" + quoted + ")")]
            start = time.perf_counter()
            count = db.execute("SELECT count(*) FROM " + quoted).fetchone()[0]
            tables[name] = {"rows":count, "columns":[c["name"] for c in columns],
                            "indexes":[i["name"] for i in indexes],
                            "count_ms":round((time.perf_counter()-start)*1000, 2)}
        return {"file":str(path), "bytes":path.stat().st_size,
                "user_version":db.execute("PRAGMA user_version").fetchone()[0],
                "wal_present":Path(str(path)+"-wal").exists(), "tables":tables}


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("paths", type=Path, nargs="+")
    args = p.parse_args()
    print(json.dumps([inspect(path) for path in args.paths], indent=2))
