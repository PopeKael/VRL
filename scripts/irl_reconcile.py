"""Inspect external archive changes and generate a non-destructive filing proposal."""
import argparse
from contextlib import contextmanager, closing
import csv
import json
from pathlib import Path
import sqlite3
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from irl.catalogue import Catalogue
from irl import reconciliation
from irl.filing_policy import routes, safe_component, slug


class ReadCatalogue(Catalogue):
    def __init__(self, data, roots):
        self.data = data
        self.roots = {k:Path(v).absolute() for k,v in roots.items()}
        self.db = data / 'catalogue.sqlite3'

    @contextmanager
    def connect(self):
        with closing(sqlite3.connect(self.db.resolve().as_uri()+'?mode=ro', uri=True)) as db:
            db.row_factory = sqlite3.Row
            yield db


def proposal_rows(cat):
    types, subjects = routes(cat.data)
    with cat.connect() as db:
        rows = db.execute("SELECT id,path,path_key,title,category,image_date,date_source,sha256 FROM assets WHERE root='archive' ORDER BY path_key").fetchall()
        occupied = {r['path_key']:r['sha256'] for r in rows}
        for row in rows:
            category = row['category'].split('/')[0]
            if not category or category == 'other' or not row['sha256']:
                yield [row['id'],row['path'],'','needs classification or verification',row['date_source'],row['sha256']]
                continue
            folder = safe_component(subjects.get(category,category.title()))
            year = row['image_date'][:4]
            if not year.isdigit():
                yield [row['id'],row['path'],'','date requires review',row['date_source'],row['sha256']]
                continue
            name = Path(row['path']).name
            target = f'{folder}/{year}/{name}'
            original = Path(target)
            number = 2
            while target.casefold() in occupied and occupied[target.casefold()] != row['sha256']:
                target = (original.parent / (original.stem+'-'+str(number)+original.suffix)).as_posix()
                number += 1
            occupied[target.casefold()] = row['sha256']
            yield [row['id'],row['path'],target,'catalogue proposal; verify live before moving',row['date_source'],row['sha256']]


def main():
    p = argparse.ArgumentParser()
    p.add_argument('action', choices=['inspect','apply','proposal'])
    p.add_argument('--data', type=Path, required=True)
    p.add_argument('--root', choices=['archive','inbox'], default='archive')
    p.add_argument('--report', type=Path, required=True)
    p.add_argument('--confirm-catalogue-only', action='store_true')
    p.add_argument('--max-hashes', type=int, default=200)
    a = p.parse_args()
    config = json.loads((a.data/'config.json').read_text(encoding='utf-8'))
    cat = ReadCatalogue(a.data, config['roots'])
    if a.action == 'inspect':
        plan = reconciliation.inspect(cat,a.root,a.max_hashes)
        plan['root_path'] = str(cat.roots[a.root])
        with a.report.open('x',encoding='utf-8') as f: json.dump(plan,f,indent=2,ensure_ascii=False)
        print('Unchanged',plan['unchanged'],'changes',len(plan['changes']))
    elif a.action == 'apply':
        if not a.confirm_catalogue_only: raise SystemExit('Explicit catalogue-only confirmation required.')
        plan = json.loads(a.report.read_text(encoding='utf-8'))
        if plan.get('root_path') != str(cat.roots[plan['root']]): raise SystemExit('Root mapping changed.')
        writable = Catalogue(a.data,config['roots'])
        print('Catalogue updates',len(reconciliation.apply(writable,plan)))
    else:
        with a.report.open('x',encoding='utf-8-sig',newline='') as f:
            writer = csv.writer(f)
            writer.writerow(['asset_id','current_path','proposed_path','assessment','date_source','recorded_sha256'])
            writer.writerows(proposal_rows(cat))
        print('Proposal written',a.report)


if __name__ == '__main__': main()
