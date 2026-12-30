"""Read-only audit of the archive root and existing catalogue evidence."""
import argparse
import collections
import json
import os
from pathlib import Path
import sqlite3

EXTENSIONS = {'.jpg', '.jpeg', '.png', '.webp', '.tif', '.tiff', '.bmp', '.gif', '.avif'}


def audit(root, database):
    # mode=ro permits reading the live WAL without changing catalogue rows.
    uri = Path(database).resolve().as_uri() + '?mode=ro'
    with sqlite3.connect(uri, uri=True) as db:
        db.row_factory = sqlite3.Row
        db.execute('PRAGMA query_only=ON')
        db.execute('BEGIN')
        rows = {r['path_key']: dict(r) for r in db.execute('''SELECT a.id,a.path,a.path_key,
            a.status,a.title,a.description,a.category,a.tags,a.sha256,a.size,a.mtime_ns,
            EXISTS(SELECT 1 FROM suggestions s WHERE s.asset_id=a.id) suggested,
            EXISTS(SELECT 1 FROM enrichments e WHERE e.asset_id=a.id) enriched,
            EXISTS(SELECT 1 FROM exceptions e WHERE e.asset_id=a.id AND e.resolved=0) exception
            FROM assets a WHERE a.root='archive' AND instr(a.path,'/')=0 AND instr(a.path,char(92))=0''')}
        counts = dict(db.execute('SELECT root,count(*) FROM assets GROUP BY root'))
        physical = collections.Counter()
        seen = set()
        with os.scandir(root) as entries:
            for entry in entries:
                if entry.is_dir(follow_symlinks=False):
                    physical['excluded_directories'] += 1
                    continue
                if entry.is_symlink() or not entry.is_file(follow_symlinks=False) or Path(entry.name).suffix.lower() not in EXTENSIONS:
                    continue
                attrs = getattr(entry.stat(follow_symlinks=False), 'st_file_attributes', 0)
                if attrs & 0x400:
                    physical['excluded_reparse'] += 1
                    continue
                physical['root_images'] += 1
                key = entry.name.casefold(); seen.add(key)
                row = rows.get(key)
                if not row:
                    physical['not_catalogued'] += 1
                    continue
                physical['catalogued'] += 1
                physical['status:' + row['status']] += 1
                physical['saved_suggestion'] += bool(row['suggested'])
                physical['saved_enrichment'] += bool(row['enriched'])
                physical['has_category'] += bool(row['category'])
                physical['unresolved_exception'] += bool(row['exception'])
                info = entry.stat(follow_symlinks=False)
                physical['stat_changed'] += (row['size'], row['mtime_ns']) != (info.st_size, info.st_mtime_ns)
        physical['catalogue_missing_on_disk'] = len(set(rows) - seen)
        return {'catalogue_totals': counts, 'root': dict(physical),
                'scope': 'Direct files only. No image decoding, hashing, writes or recursive traversal.'}


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--root', required=True)
    parser.add_argument('--database', required=True)
    args = parser.parse_args()
    print(json.dumps(audit(args.root, args.database), indent=2))
