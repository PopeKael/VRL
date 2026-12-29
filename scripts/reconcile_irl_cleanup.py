"""Reconcile audited legacy filings. Dry-run unless --apply is supplied."""
import argparse
import json
from pathlib import Path

from irl.catalogue import Catalogue, digest
from irl.filing import cleanup_inbox


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--data', required=True)
    p.add_argument('--audit', required=True)
    p.add_argument('--apply', action='store_true')
    args = p.parse_args()
    data = Path(args.data)
    audit = json.loads(Path(args.audit).read_text(encoding='utf-8'))
    roots = json.loads((data/'config.json').read_text(encoding='utf-8'))['roots']
    cat = Catalogue(data, roots)
    held = {r['id'] for r in audit['selected']}
    if len(held) != 6:
        raise ValueError('Expected exactly six disputed assets; stopping.')

    def verify(r):
        item = cat.get(r['id'])
        with cat.connect() as db:
            op = db.execute('SELECT * FROM operations WHERE id=? AND asset_id=?',
                            (r['operation'], r['id'])).fetchone()
        if (not op or op['state'] not in ('indexed','retained') or
                op['destination'] != r['destination'] or op['sha256'] != r['sha256'] or
                item['sha256'] != r['sha256'] or item['path'] != r['path'] or
                not any(l['id']==r['archive_id'] and l['relation']=='filed_as'
                        and l['path']==r['destination'] for l in item['filing_links'])):
            raise ValueError('Catalogue or journal differs from audit.')
        if digest(cat.path('inbox', item['path'])) != r['sha256']:
            raise ValueError('Incoming source hash differs.')
        if digest(cat.path('archive', op['destination'])) != r['sha256']:
            raise ValueError('Archive hash differs.')
        if cat.get(r['archive_id'])['sha256'] != r['sha256']:
            raise ValueError('Archive catalogue hash differs.')

    pending = {r['id']:r for r in audit['pending_cleanup']}
    if not held.issubset(pending):
        raise ValueError('The six held assets are not all in the audited pending set.')
    for ident in held:
        verify(pending[ident])
    results = []
    for r in audit['pending_cleanup']:
        try:
            verify(r)
            if r['id'] in held:
                if args.apply:
                    cat.exception(r['id'], 'Filing approval disputed. Verified archive copy and incoming source retained. Review before any cleanup.')
                state = 'held'
            elif args.apply:
                recovery = cleanup_inbox(cat, r['id'], True)
                if digest(recovery) != r['sha256'] or cat.path('inbox',r['path']).exists():
                    raise ValueError('Post-cleanup verification failed.')
                state = 'cleaned'
            else:
                state = 'eligible'
            results.append({'id':r['id'], 'state':state})
        except (OSError, ValueError, KeyError) as exc:
            results.append({'id':r['id'], 'state':'blocked', 'reason':str(exc)})
    print(json.dumps(results, indent=2))
    if any(r['state']=='blocked' for r in results):
        raise SystemExit(1)


if __name__ == '__main__':
    main()
