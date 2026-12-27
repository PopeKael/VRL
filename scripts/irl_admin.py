"""Local IRL administration. Scan reads source files and writes only the local catalogue."""
import argparse
import json
from pathlib import Path
import sqlite3
import sys
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from irl.catalogue import Catalogue
from irl.jobs import Jobs


def main():
    p = argparse.ArgumentParser()
    p.add_argument('command', choices=['inventory', 'scan', 'resume', 'stats', 'backup'])
    p.add_argument('--data', type=Path, required=True)
    p.add_argument('--archive', type=Path)
    p.add_argument('--inbox', type=Path)
    p.add_argument('--root', choices=['archive', 'inbox'], default='archive')
    p.add_argument('--output', type=Path)
    p.add_argument('--job')
    a = p.parse_args()
    if a.command in ('stats', 'backup'):
        dbpath = (a.data / 'catalogue.sqlite3').resolve()
        if not dbpath.is_file(): raise SystemExit('Catalogue not found.')
        with sqlite3.connect(dbpath.as_uri() + '?mode=ro', uri=True) as db:
            if a.command == 'stats':
                print(json.dumps({'assets':dict(db.execute('SELECT root,count(*) FROM assets GROUP BY root')),
                                  'status':dict(db.execute('SELECT status,count(*) FROM assets GROUP BY status')),
                                  'verified_hashes':db.execute("SELECT count(*) FROM assets WHERE sha256<>''").fetchone()[0],
                                  'jobs':list(db.execute('SELECT id,kind,state,error FROM jobs ORDER BY created DESC LIMIT 10'))}, indent=2))
            else:
                if not a.output or a.output.exists(): raise SystemExit('Choose a new backup file with --output.')
                with sqlite3.connect(a.output) as backup:
                    db.backup(backup)
                    if backup.execute('PRAGMA integrity_check').fetchone()[0] != 'ok': raise SystemExit('Backup failed integrity check.')
                print('Verified backup:', a.output)
        return
    config = a.data / 'config.json'
    roots = json.loads(config.read_text(encoding='utf-8')).get('roots', {}) if config.is_file() else {}
    if a.archive: roots['archive'] = str(a.archive)
    if a.inbox: roots['inbox'] = str(a.inbox)
    if a.root not in roots: raise SystemExit('Configure the selected root in config.json or pass its path.')
    cat = Catalogue(a.data, roots)
    jobs = Jobs(cat, maintenance=True)
    try:
        if a.command == 'resume':
            if not a.job: raise SystemExit('Specify --job to resume.')
            ident = a.job
            # The worker marks interrupted jobs paused after acquiring ownership.
            end = time.monotonic() + 10
            while time.monotonic() < end:
                row = next((r for r in jobs.list() if r['id'] == ident), None)
                if row and row['state'] == 'paused': break
                time.sleep(.1)
            jobs.action(ident, 'resume')
        else:
            ident = jobs.submit('inventory' if a.command == 'inventory' else 'scan', root=a.root)
        print('Read-only scan job', ident, flush=True)
        while True:
            row = next(r for r in jobs.list() if r['id'] == ident)
            print(json.dumps(row), flush=True)
            if jobs.stop.is_set():
                print('Yielded to application work. Ariadne can continue the queued scan.', flush=True)
                break
            if row['state'] in ('completed', 'paused', 'cancelled'):
                if row['state'] != 'completed' or row['failed']: raise SystemExit(1)
                break
            time.sleep(15)
    except KeyboardInterrupt:
        if 'ident' in locals():
            try: jobs.action(ident, 'pause')
            except ValueError: pass
        print('Scan paused. Resume from the IRL job view.', flush=True)
    finally:
        jobs.close()


if __name__ == '__main__': main()
