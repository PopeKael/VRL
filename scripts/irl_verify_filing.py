"""Independently verify a recorded filing batch without changing image files."""
import argparse
from contextlib import closing
import json
from pathlib import Path
import sqlite3
import sys
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from irl.catalogue import Catalogue, digest, dump
from irl.source_metadata import companions
from scripts.irl_reconcile import ReadCatalogue


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--data', type=Path, required=True)
    p.add_argument('--results', type=Path, required=True)
    p.add_argument('--capture-provenance', action='store_true')
    p.add_argument('--link-metadata', action='store_true', help='Copy reviewed catalogue metadata to empty filed records and link provenance.')
    a = p.parse_args()
    start = time.monotonic()
    config = json.loads((a.data/'config.json').read_text(encoding='utf-8'))
    cat = Catalogue(a.data,config['roots']) if a.capture_provenance or a.link_metadata else ReadCatalogue(a.data,config['roots'])
    rows = [json.loads(line) for line in a.results.read_text(encoding='utf-8').splitlines() if line]
    for row in rows:
        dest = cat.path('archive',row['destination'])
        source = cat.path('inbox',row['source'])
        recovery = Path(row['recovery']).resolve()
        if not recovery.is_relative_to((a.data/'retained-inbox').resolve()):
            raise ValueError('Invalid recovery path.')
        if digest(dest)!=row['sha256'] or digest(recovery)!=row['sha256'] or source.exists():
            raise ValueError('File verification failed: '+row['id'])
        with cat.connect() as db:
            indexed = db.execute('SELECT sha256,path FROM assets WHERE id=? AND root=?', (row['archive_asset'],'archive')).fetchone()
            op = db.execute('SELECT state,sha256 FROM operations WHERE id=?', (row['operation'],)).fetchone()
            original = db.execute('SELECT status FROM assets WHERE id=?', (row['id'],)).fetchone()
        if not indexed or tuple(indexed)!=(row['sha256'],row['destination']) or not op or tuple(op)!=('cleaned',row['sha256']) or original[0]!='source_removed':
            raise ValueError('Catalogue verification failed: '+row['id'])
        if a.link_metadata:
            cat.link_filed(row['id'],row['archive_asset'])
        if a.capture_provenance:
            facts = cat.inspect_provenance(row['archive_asset'])
            facts['original_companions'] = companions(source)
            with cat.connect() as db:
                metadata = cat.get(row['archive_asset'])['metadata']
                metadata['source_provenance'] = facts
                db.execute('UPDATE assets SET metadata=? WHERE id=?', (dump(metadata),row['archive_asset']))
    with closing(sqlite3.connect((a.data/'catalogue.sqlite3').resolve().as_uri()+'?mode=ro',uri=True)) as db:
        integrity = db.execute('PRAGMA integrity_check').fetchone()[0]
    print(json.dumps({'verified':len(rows),'integrity':integrity,'elapsed_seconds':round(time.monotonic()-start,2),
                      'provenance_captured':a.capture_provenance,'metadata_linked':a.link_metadata}))


if __name__ == '__main__': main()
