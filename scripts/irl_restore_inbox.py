"""Restore a filed inbox copy without removing the archive or overwriting files."""
import argparse
from contextlib import closing
import json
import os
from pathlib import Path
import shutil
import sqlite3
import sys
import uuid

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from irl.catalogue import Catalogue, digest, stamp
from irl.filing import filing_lock
from scripts.irl_reconcile import ReadCatalogue


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--data', type=Path, required=True)
    p.add_argument('--operation', required=True)
    p.add_argument('--confirm-operation')
    a = p.parse_args()
    config = json.loads((a.data/'config.json').read_text(encoding='utf-8'))
    cat = ReadCatalogue(a.data,config['roots'])
    with cat.connect() as db:
        op = db.execute('SELECT * FROM operations WHERE id=?', (a.operation,)).fetchone()
        if not op or op['state'] != 'cleaned': raise ValueError('Expected a cleaned filing operation.')
        asset = db.execute('SELECT root,path,sha256 FROM assets WHERE id=?', (op['asset_id'],)).fetchone()
    if not asset or asset['root']!='inbox' or asset['sha256']!=op['sha256']:
        raise ValueError('Source record does not match the operation.')
    dest = cat.path('archive',op['destination'])
    source = cat.path('inbox',asset['path'])
    recovery = a.data/'retained-inbox'/(op['id']+'.original')
    if digest(dest)!=op['sha256'] or digest(recovery)!=op['sha256']:
        raise ValueError('Archive or recovery copy failed verification.')
    if source.exists() and digest(source)!=op['sha256']: raise ValueError('Inbox path is occupied.')
    print('Restore',source,'from',recovery,'; archive remains',dest)
    if not a.confirm_operation: return
    if a.confirm_operation!=a.operation: raise ValueError('Exact operation confirmation required.')
    writable = Catalogue(a.data,config['roots'])
    with filing_lock(writable):
        if not source.exists():
            source.parent.mkdir(parents=True,exist_ok=True)
            partial = source.with_name(source.name+'.'+str(uuid.uuid4())+'.partial')
            with recovery.open('rb') as src, partial.open('xb') as out:
                shutil.copyfileobj(src,out,1024*1024); out.flush(); os.fsync(out.fileno())
            if digest(partial)!=op['sha256']: raise ValueError('Restore staging failed verification.')
            if os.name=='nt': os.rename(partial,source)
            else: os.link(partial,source); partial.unlink()
        if digest(source)!=op['sha256']: raise ValueError('Restored file failed verification.')
        with writable.connect() as db:
            db.execute("UPDATE assets SET status='reviewed' WHERE id=?", (op['asset_id'],))
            db.execute("UPDATE operations SET state='restored',updated=? WHERE id=?", (stamp(),op['id']))
            writable.event(db,'inbox_restored',op['asset_id'],{'operation':op['id']})
    print('Restored and verified. Archive and recovery copies retained.')


if __name__ == '__main__': main()
