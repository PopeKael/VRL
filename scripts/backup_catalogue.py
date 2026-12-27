"""Create a consistent SQLite snapshot before a catalogue migration."""
import argparse
from datetime import datetime, timezone
from pathlib import Path
import sqlite3
import uuid


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--data", type=Path, required=True)
    args = parser.parse_args()
    data = args.data.resolve()
    source = data / "catalogue.sqlite3"
    if not source.is_file():
        raise SystemExit("Catalogue does not exist.")
    directory = data / "backups"
    directory.mkdir(exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    target = directory / f"catalogue-{stamp}-{uuid.uuid4().hex[:8]}.sqlite3"
    with target.open("xb"):
        pass
    with sqlite3.connect(source.as_uri() + "?mode=ro", uri=True) as src:
        with sqlite3.connect(target) as dest:
            src.backup(dest)
            if dest.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
                raise SystemExit("Backup integrity check failed.")
    print(target)


if __name__ == "__main__":
    main()
