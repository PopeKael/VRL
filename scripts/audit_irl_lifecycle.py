"""Read-only IRL source, archive, catalogue and journal reconciliation."""
import argparse
import hashlib
import json
import sqlite3
from pathlib import Path, PureWindowsPath


def safe_path(root, relative):
    p = PureWindowsPath(relative)
    if p.is_absolute() or p.drive or '..' in p.parts: raise ValueError('Unsafe relative path')
    return Path(root).joinpath(*p.parts)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--data', required=True)
    parser.add_argument('--job', required=True)
    parser.add_argument('--output', required=True)
    args = parser.parse_args()
    data = Path(args.data)
    roots = json.loads((data/'config.json').read_text(encoding='utf-8'))['roots']
    db = sqlite3.connect((data/'catalogue.sqlite3').as_uri()+'?mode=ro', uri=True)
    db.row_factory = sqlite3.Row
    cache = {}
    def check(path, expected):
        key = str(path)
        if key not in cache:
            try:
                h = hashlib.sha256()
                with path.open('rb') as f:
                    for chunk in iter(lambda:f.read(1024*1024), b''): h.update(chunk)
                cache[key] = {'sha256':h.hexdigest()}
            except OSError as exc: cache[key] = {'error':str(exc)}
        return dict(cache[key], matches=cache[key].get('sha256')==expected)
    def inspect(row):
        r = dict(row); sha = r['sha256']
        r['source_path'] = str(safe_path(roots['inbox'],r['path']))
        r['source_check'] = check(Path(r['source_path']),sha)
        if r.get('destination'):
            r['destination_path'] = str(safe_path(roots['archive'],r['destination']))
            r['destination_check'] = check(Path(r['destination_path']),sha)
        return r
    sql = '''SELECT a.id,a.path,a.title,a.status,a.sha256,o.id operation,o.destination,o.state,
      (SELECT l.target_id FROM asset_links l WHERE l.source_id=a.id AND l.relation='filed_as' LIMIT 1) archive_id,
      (SELECT b.sha256 FROM assets b WHERE b.root='archive' AND b.path_key=lower(o.destination) LIMIT 1) archive_sha256
      FROM assets a LEFT JOIN operations o ON o.asset_id=a.id WHERE a.root='inbox' '''
    six = [inspect(r) for r in db.execute(sql+''' AND a.id IN (SELECT item FROM job_items WHERE job_id=?)
      AND o.id=(SELECT id FROM operations WHERE asset_id=a.id ORDER BY updated DESC LIMIT 1) ORDER BY a.id''',(args.job,))]
    pending = [inspect(r) for r in db.execute(sql+" AND o.state IN ('indexed','retained') ORDER BY a.id")]
    report = {'analysis_job':args.job,'selected':six,'pending_cleanup':pending}
    Path(args.output).write_text(json.dumps(report,indent=2),encoding='utf-8')
    print(json.dumps({'selected':len(six),'selected_source_ok':sum(r['source_check']['matches'] for r in six),
      'selected_destination_ok':sum(r.get('destination_check',{}).get('matches',False) for r in six),
      'pending_cleanup':len(pending),'pending_source_ok':sum(r['source_check']['matches'] for r in pending),
      'pending_destination_ok':sum(r.get('destination_check',{}).get('matches',False) for r in pending)}))


if __name__=='__main__': main()
