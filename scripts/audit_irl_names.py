"""Read-only audit of a saved analysis group and recent archive filenames."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
import json
from pathlib import Path
import sqlite3

from irl.catalogue import Catalogue
from irl.batches import candidate
from irl.filing_policy import machine_name, proposal, validate_filename


class ReadOnlyCatalogue(Catalogue):
    def __init__(self, config):
        cfg = json.loads(config.read_text(encoding='utf-8'))
        self.data = Path(cfg['data'])
        self.db = self.data/'catalogue.sqlite3'
        self.roots = {k:Path(v) for k,v in cfg['roots'].items()}

    @contextmanager
    def connect(self):
        db = sqlite3.connect(self.db.resolve().as_uri()+'?mode=ro',uri=True)
        db.row_factory = sqlite3.Row
        try: yield db
        finally: db.close()


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--config',type=Path,required=True)
    p.add_argument('--batch',required=True)
    p.add_argument('--recent',type=int,default=60)
    p.add_argument('--check-files',action='store_true')
    args = p.parse_args()
    cat = ReadOnlyCatalogue(args.config)
    with cat.connect() as db:
        ids = [r[0] for r in db.execute('SELECT item FROM job_items WHERE job_id=? ORDER BY item',(args.batch,))]
        recent = [dict(r) for r in db.execute("""SELECT a.id,a.path,MAX(l.created) AS filed
            FROM asset_links l JOIN assets a ON a.id=l.target_id WHERE l.relation='filed_as'
            GROUP BY a.id ORDER BY filed DESC LIMIT ?""",(max(0,args.recent),))]
    def proposed(ident):
        try:
            item = cat.get(ident)
            fields = candidate(item,item.get('suggestion') or {})
            plan = proposal(cat,dict(item,**fields),fields['details'])
            validate_filename(plan['filename'])
            return {'id':ident,'machine_title':machine_name(item['title']),**plan}
        except (ValueError,OSError,KeyError) as exc:
            return {'id':ident,'error':str(exc)}
    def existing(row):
        try: validate_filename(Path(row['path']).name); error = None
        except ValueError as exc: error = str(exc)
        if args.check_files:
            row['file_present'] = (cat.roots['archive']/row['path']).is_file()
        return dict(row,error=error)
    with ThreadPoolExecutor(max_workers=4) as pool:
        plans = list(pool.map(proposed,ids))
        archived = list(pool.map(existing,recent))
    print(json.dumps({'batch':args.batch,'batch_count':len(plans),
        'machine_titles':sum(p.get('machine_title',False) for p in plans),
        'proposal_errors':sum('error' in p for p in plans),'proposals':plans,
        'recent_count':len(archived),'noncompliant':[r for r in archived if r['error']],
        'missing_files':[r for r in archived if r.get('file_present') is False]},indent=2))


if __name__ == '__main__': main()
