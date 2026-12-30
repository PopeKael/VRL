"""Exercise historical filing on disposable copies of at most three root images."""
import argparse
from collections import Counter
import json
import os
from pathlib import Path
import shutil
import sqlite3
import sys
import tempfile
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from irl import historical
from irl.catalogue import Catalogue, digest, dump, store_details
from irl.jobs import Jobs


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--root', required=True)
    p.add_argument('--ariadne-control-plane', type=Path,
                   help='Use the existing admitted Ariadne vision adapter instead of simulated classification.')
    p.add_argument('--reviewed-catalogue', type=Path,
                   help='Copy up to three complete reviewed records from a read-only catalogue.')
    args = p.parse_args()
    records = {}
    if args.reviewed_catalogue:
        from irl.semantic import quality
        uri = args.reviewed_catalogue.resolve().as_uri() + '?mode=ro'
        with sqlite3.connect(uri,uri=True) as db:
            db.row_factory = sqlite3.Row
            db.execute('PRAGMA query_only=ON')
            for r in db.execute("""SELECT a.*,d.details FROM assets a LEFT JOIN asset_details d ON d.asset_id=a.id
                WHERE a.root='archive' AND a.status='reviewed' AND instr(a.path,'/')=0
                AND instr(a.path,char(92))=0 ORDER BY a.path_key"""):
                item = dict(r,details=json.loads(r['details'] or '{}'),tags=json.loads(r['tags']))
                if (historical.root_name(item['path']) and not quality(item,args.reviewed_catalogue.parent)
                        and item['category'].split('/')[0] not in ('','other')):
                    records[item['path']] = item
                    if len(records)==3: break
        paths = [Path(args.root)/name for name in records]
    else:
        with os.scandir(args.root) as entries:
            paths = []
            for entry in entries:
                if (historical.root_name(entry.name) and entry.is_file(follow_symlinks=False)
                        and not entry.is_symlink() and not getattr(entry.stat(follow_symlinks=False), 'st_file_attributes', 0) & 0x400):
                    paths.append(Path(entry.path))
                    if len(paths) == 3: break
    if not paths: raise SystemExit('No root images found.')
    with tempfile.TemporaryDirectory(prefix='irl-historical-check-') as temp:
        base = Path(temp); archive = base / 'archive'; archive.mkdir()
        hashes = {}
        for src in paths:
            dst = archive / src.name
            shutil.copy2(src,dst)
            hashes[src.name] = digest(dst)
        cat = Catalogue(base/'data', {'archive':archive})
        for name,record in records.items():
            ident = cat.index('archive',name)
            with cat.connect() as db:
                db.execute("""UPDATE assets SET title=?,description=?,category=?,tags=?,status='reviewed',
                  metadata=?,image_date=?,date_source=? WHERE id=?""",
                  (record['title'],record['description'],record['category'],dump(record['tags']),
                   record['metadata'],record['image_date'],record['date_source'],ident))
                store_details(db,ident,record['details'])
        # This checks the pipeline with deterministic test metadata, not vision quality.
        result = dict(short_name='Verification image', description='A verification image for filing tests.',
                      category='nature', tags=['verification'], asset_type='photograph',
                      confidence=.99, uncertainty='')
        classifier = lambda path:(result,'simulated')
        if records:
            def classifier(path):
                raise RuntimeError('Reviewed metadata should be reused without inference.')
        if args.ariadne_control_plane:
            from functools import partial
            sys.path.insert(1,str(args.ariadne_control_plane.resolve()))
            import server
            from irl.ariadne_ai import classify
            classifier = partial(classify,gpu_admission=server.ai_gpu_admission,
                                 model_activity=server.model_activity)
        jobs = Jobs(cat,classifier,allow_writes=True)
        try:
            for _ in range(600):
                scan = historical.inventory(cat)
                if not scan.get('scanning'): break
                time.sleep(.1)
            job = historical.start(jobs,confirmed=True,limit=len(paths))['job']
            for _ in range(1200):
                with cat.connect() as db:
                    state = db.execute('SELECT state FROM jobs WHERE id=?',(job,)).fetchone()[0]
                if state in ('completed','paused'): break
                time.sleep(.1)
            if state != 'completed': raise RuntimeError('Verification job did not complete: '+state)
            with cat.connect() as db:
                rows = db.execute('''SELECT h.source,h.state,h.destination,h.error,a.sha256,a.path
                  FROM historical_items h LEFT JOIN assets a ON a.id=h.asset_id''').fetchall()
                integrity = db.execute('PRAGMA integrity_check').fetchone()[0]
            for row in rows:
                if row['state']=='filed':
                    if (row['destination']!=row['path'] or
                        digest(cat.path('archive',row['path']))!=hashes[row['source']] or
                        (archive/row['source']).exists()):
                        raise RuntimeError('File or catalogue verification failed.')
                elif not (archive/row['source']).is_file() or digest(archive/row['source'])!=hashes[row['source']]:
                    raise RuntimeError('Held source was not preserved.')
            if len(rows)!=len(paths) or integrity!='ok': raise RuntimeError('Catalogue verification failed.')
            print(json.dumps({'controlled_copies':len(rows),'filed':sum(r['state']=='filed' for r in rows),
                              'held_or_failed':sum(r['state']!='filed' for r in rows),'sqlite':integrity,
                              'reasons':dict(Counter(r['error'].replace(str(base),'<temporary>')
                                  .replace(r['source'],'<image>') for r in rows if r['error'])),
                              'classifier':('Ariadne admitted' if args.ariadne_control_plane else
                                            'reviewed metadata' if records else 'simulated'),
                              'reviewed_records':len(records),
                              'originals_modified':False},indent=2))
        finally:
            jobs.close()


if __name__ == '__main__': main()
