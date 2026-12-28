"""Benchmark a disposable catalogue copy against the configured real archive."""
import argparse
import json
from pathlib import Path
import sqlite3
import statistics
import sys
import tempfile
import time
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from irl.catalogue import Catalogue
from irl import webapi


def timed(fn, repeats=1):
    values = []
    result = None
    for _ in range(repeats):
        start = time.perf_counter()
        result = fn()
        values.append((time.perf_counter() - start) * 1000)
    return result, round(statistics.median(values), 2)


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--data', type=Path, required=True)
    p.add_argument('--work', type=Path, default=Path('.work'))
    a = p.parse_args()
    config = json.loads((a.data / 'config.json').read_text(encoding='utf-8'))
    dbfile = (a.data / 'catalogue.sqlite3').resolve()
    # Immutable reads are safe only for a checkpointed database without a WAL.
    wal = Path(str(dbfile) + '-wal')
    if wal.exists() and wal.stat().st_size:
        raise SystemExit('Active WAL found. Use a SQLite backup snapshot as --data.')
    src = sqlite3.connect(dbfile.as_uri() + '?mode=ro&immutable=1', uri=True)
    a.work.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=a.work) as tmp:
        target = sqlite3.connect(str(Path(tmp) / 'catalogue.sqlite3'))
        src.backup(target)
        src.close()
        count = target.execute("SELECT count(*) FROM assets WHERE root='archive'").fetchone()[0]
        sample = [r[0] for r in target.execute("SELECT id FROM assets WHERE root='archive' ORDER BY id LIMIT 10")]
        def baseline():
            target.execute("SELECT count(*) FROM assets WHERE root='archive'").fetchone()
            return target.execute("SELECT * FROM assets WHERE root='archive' ORDER BY id LIMIT 40").fetchall()
        _, before = timed(baseline, 10)
        field_counts = {}
        for field in ('title', 'description', 'category', 'tags'):
            field_counts[field] = target.execute('SELECT count(*) FROM asset_search WHERE asset_search MATCH ?',
                                                  (field + ':city*',)).fetchone()[0]
        target.close()
        cat, migration = timed(lambda: Catalogue(tmp, config['roots']))
        webapi._instance = cat, SimpleNamespace(classifier=None, allow_writes=False, allow_cleanup=False)
        _, after = timed(lambda: cat.search(root='archive', compact=True), 10)
        _, api_ms = timed(lambda: webapi.dispatch('GET', '/irl/api/v1/assets?root=archive&compact=1'), 10)
        search, search_ms = timed(lambda: cat.search('city', root='archive', sort='relevance', compact=True), 10)
        cold, warm = [], []
        for ident in sample:
            _, ms = timed(lambda: cat.thumbnail(ident)); cold.append(ms)
            _, ms = timed(lambda: cat.thumbnail(ident)); warm.append(ms)
        with cat.connect() as db:
            plan = [r[3] for r in db.execute("EXPLAIN QUERY PLAN SELECT id FROM assets WHERE root='archive' ORDER BY image_date DESC,id DESC LIMIT 40")]
            dates = dict(db.execute("SELECT date_source,count(*) FROM assets WHERE root='archive' GROUP BY date_source"))
            jobs = [tuple(r) for r in db.execute('SELECT kind,state,count(*) FROM jobs GROUP BY kind,state')]
        print(json.dumps(dict(archive_count=count, baseline_list_median_ms=before,
            indexed_list_median_ms=after, dispatch_median_ms=api_ms, migration_ms=migration,
            cold_thumbnail_ms=cold, warm_thumbnail_ms=warm, city_results=search['total'],
            city_field_counts=field_counts, city_relevance_ms=search_ms, date_sources=dates,
            query_plan=plan, jobs=jobs), indent=2))
        webapi._instance = None


if __name__ == '__main__':
    main()
