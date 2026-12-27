"""Create a local IRL configuration without overwriting an existing file."""
import argparse
import json
from pathlib import Path

p = argparse.ArgumentParser()
p.add_argument('--data', type=Path, required=True)
p.add_argument('--archive', required=True)
p.add_argument('--inbox', required=True)
a = p.parse_args()
a.data.mkdir(parents=True, exist_ok=True)
config = {'data':str(a.data.resolve()), 'roots':{'archive':a.archive, 'inbox':a.inbox},
          'allow_archive_writes':False, 'allow_inbox_cleanup':False}
with (a.data / 'config.json').open('x', encoding='utf-8') as f:
    json.dump(config, f, indent=2); f.write('\n')
print('Created', a.data / 'config.json')
