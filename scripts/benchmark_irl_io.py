"""Read-only timing of a small indexed sample. No catalogue writes."""
import argparse
import hashlib
import os
from pathlib import Path
import sqlite3
import statistics
import time
from PIL import Image

p = argparse.ArgumentParser()
p.add_argument('--data', type=Path, required=True)
p.add_argument('--archive', type=Path, required=True)
a = p.parse_args()
with sqlite3.connect((a.data / 'catalogue.sqlite3').resolve().as_uri() + '?mode=ro', uri=True) as db:
    paths = [r[0] for r in db.execute("SELECT path FROM assets WHERE root='archive' LIMIT 10")]
times = []
for name in paths:
    p = a.archive / name
    t0 = time.perf_counter(); p.lstat(); t1 = time.perf_counter()
    with p.open('rb') as f:
        os.fstat(f.fileno()); t2 = time.perf_counter()
        h = hashlib.sha256()
        for chunk in iter(lambda: f.read(1024 * 1024), b''): h.update(chunk)
        t3 = time.perf_counter(); f.seek(0)
        with Image.open(f) as im: im.getexif()
        t4 = time.perf_counter()
    p.stat(); t5 = time.perf_counter()
    times.append([1000*(b-c) for c,b in zip([t0,t1,t2,t3,t4],[t1,t2,t3,t4,t5])])
print('Sample size', len(times), 'median ms lstat/open/read/header/stat',
      [round(statistics.median(x[i] for x in times), 1) for i in range(5)])
