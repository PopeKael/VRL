"""Read-only archive sample verification using a disposable local catalogue."""
import argparse
import sqlite3
import sys
from pathlib import Path
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from irl.catalogue import Catalogue, digest

p = argparse.ArgumentParser()
p.add_argument('--data', type=Path, required=True)
p.add_argument('--archive', type=Path, required=True)
a = p.parse_args()
with sqlite3.connect((a.data / 'catalogue.sqlite3').resolve().as_uri() + '?mode=ro', uri=True) as db:
    paths = [r[0] for r in db.execute("SELECT path FROM assets WHERE root='archive' AND sha256<>'' AND size<10000000 LIMIT 3")]
if len(paths) != 3: raise SystemExit('Three verified samples are required.')
with tempfile.TemporaryDirectory() as temp:
    cat = Catalogue(Path(temp) / 'data', {'archive':a.archive})
    for relative in paths:
        path = cat.path('archive', relative); before = digest(path)
        ident = cat.index('archive', relative)
        assert cat.get(ident)['sha256'] == before
        assert cat.thumbnail(ident).startswith(b'\xff\xd8')
        cat.review(ident, {'category':'nature','tags':['sample-review']})
        assert cat.search('sample-review')['total'] >= 1
        assert digest(path) == before
print('PASS: three real archive images indexed and reviewed in a disposable catalogue; source hashes unchanged.')
