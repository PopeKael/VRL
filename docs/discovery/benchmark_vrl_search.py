"""Synthetic in-memory scale check of the current VRL list implementation."""
from contextlib import contextmanager
import json
from pathlib import Path
import sqlite3
import statistics
import sys
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from vrl.library import Library


def main():
    db = sqlite3.connect(":memory:")
    db.row_factory = sqlite3.Row
    db.executescript("""
      CREATE TABLE assets(id TEXT, title TEXT, description TEXT, tags TEXT, origin TEXT,
          purpose TEXT, kind TEXT, approved INTEGER, created_at TEXT);
      CREATE TABLE versions(asset_id TEXT, ref_id TEXT);
      CREATE TABLE refs(id TEXT, name TEXT, category TEXT);
    """)
    db.executemany("INSERT INTO assets VALUES(?,?,?,?,?,?,?,?,?)", (
        (str(i), f"Landscape {i}", "Synthetic description", '["landscape"]',
         "photograph", "reference", "photograph", 1, f"{i:08d}") for i in range(25963)))
    class MemoryLibrary(Library):
        def __init__(self):
            pass
        @contextmanager
        def connect(self):
            yield db
    lib = MemoryLibrary()
    timings = []
    for _ in range(5):
        start = time.perf_counter()
        result = lib.assets(query="landscape 120", limit=60)
        timings.append(round((time.perf_counter()-start)*1000, 2))
    print(json.dumps({"synthetic_rows":25963, "matches":result["total"],
        "milliseconds":timings, "median_ms":statistics.median(timings),
        "scope":"in-memory SQLite, no reference memberships, current Python filtering"}, indent=2))
    db.close()


if __name__ == "__main__":
    main()
