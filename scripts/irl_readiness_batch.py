"""Plan or execute one explicitly identified, already analysed inbox batch."""
import argparse
from contextlib import closing
import json
from pathlib import Path
import sqlite3
import sys
import tempfile
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from irl.catalogue import Catalogue, digest
from irl.filing import plan_asset, file_asset, cleanup_inbox


def backup(source, target):
    with closing(sqlite3.connect(source.resolve().as_uri() + '?mode=ro', uri=True)) as db:
        with closing(sqlite3.connect(target)) as out:
            db.backup(out)
            if out.execute('PRAGMA integrity_check').fetchone()[0] != 'ok':
                raise ValueError('Backup integrity check failed.')


def batch_ids(data, job):
    with closing(sqlite3.connect((data / 'catalogue.sqlite3').resolve().as_uri() + '?mode=ro', uri=True)) as db:
        row = db.execute('SELECT kind,state FROM jobs WHERE id=?', (job,)).fetchone()
        if row != ('classify','completed'): raise ValueError('Expected completed classification job.')
        rows = db.execute("SELECT item,state FROM job_items WHERE job_id=? ORDER BY item", (job,)).fetchall()
        if len(rows) != 12 or any(s != 'done' for _,s in rows):
            raise ValueError('Expected exactly 12 completed items.')
        return [i for i,_ in rows]


def main():
    p = argparse.ArgumentParser()
    p.add_argument('action', choices=['plan','execute'])
    p.add_argument('--data', type=Path, required=True)
    p.add_argument('--job', required=True)
    p.add_argument('--report', type=Path, required=True)
    p.add_argument('--confirm-job')
    a = p.parse_args()
    config = json.loads((a.data / 'config.json').read_text(encoding='utf-8'))
    ids = batch_ids(a.data, a.job)
    if a.action == 'plan':
        if a.report.exists(): raise SystemExit('Report already exists.')
        with tempfile.TemporaryDirectory() as temp:
            copy = Path(temp)
            backup(a.data / 'catalogue.sqlite3', copy / 'catalogue.sqlite3')
            cat = Catalogue(copy, config['roots'])
            cat.approve_suggestions(ids)
            rows = []
            for ident in ids:
                item = cat.get(ident)
                cat.content(ident)
                rows.append(dict(id=ident, source=item['path'], title=item['title'], sha256=item['sha256'],
                                 **plan_asset(cat, ident)))
            report = {'job':a.job,'rows':rows}
            with a.report.open('x', encoding='utf-8') as f: json.dump(report,f,indent=2,ensure_ascii=False)
        print('Planned', len(rows), 'items:', a.report)
        return
    if a.confirm_job != a.job: raise SystemExit('Exact --confirm-job required.')
    report = json.loads(a.report.read_text(encoding='utf-8'))
    if report['job'] != a.job or sorted(r['id'] for r in report['rows']) != sorted(ids):
        raise SystemExit('Plan does not match the batch.')
    stamp = time.strftime('%Y%m%d-%H%M%S')
    backup_path = a.data / ('before-readiness-' + stamp + '.sqlite3')
    if backup_path.exists(): raise SystemExit('Backup already exists.')
    backup(a.data / 'catalogue.sqlite3', backup_path)
    cat = Catalogue(a.data, config['roots'])
    for row in report['rows']:
        item = cat.get(row['id'])
        if item['sha256'] != row['sha256'] or item['path'] != row['source']:
            raise SystemExit('Batch changed since planning.')
        cat.content(row['id'])
    cat.approve_suggestions(ids)
    result_path = a.report.with_suffix('.results.jsonl')
    with result_path.open('x', encoding='utf-8') as out:
        for row in report['rows']:
            ident = row['id']
            if plan_asset(cat, ident)['relative'] != row['relative']:
                raise ValueError('Destination changed; stop and review ' + ident)
            filed = file_asset(cat, ident, True)
            saved = cleanup_inbox(cat, ident, True)
            dest = cat.path('archive', row['relative'])
            if digest(dest) != row['sha256'] or digest(saved) != row['sha256']:
                raise ValueError('Final verification failed: ' + ident)
            result = dict(id=ident, source=row['source'], destination=row['relative'],
                          sha256=row['sha256'], operation=filed['operation'],
                          archive_asset=filed['archive_asset'], recovery=str(saved),
                          source_removed=not cat.path('inbox', row['source']).exists())
            out.write(json.dumps(result,ensure_ascii=False) + '\n'); out.flush()
            print('Filed and verified', ident, flush=True)
    print('Backup:', backup_path, 'Results:', result_path)


if __name__ == '__main__': main()
