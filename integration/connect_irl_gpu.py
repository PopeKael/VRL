"""Connect an installed IRL to the existing Ariadne GPU and model activity contexts."""
import argparse
from pathlib import Path


def connect(ariadne):
    path = ariadne / 'control-plane' / 'server.py'
    source = path.read_text(encoding='utf-8')
    old = 'irl_bridge.handle(self)'
    new = 'irl_bridge.handle(self, gpu_admission=ai_gpu_admission, model_activity=model_activity)'
    if source.count(new) == 2 and old not in source:
        return False
    if source.count(old) != 2 or new in source:
        raise ValueError('Unexpected IRL dispatch hooks; review server.py before connecting.')
    for name in ('def ai_gpu_admission(', 'def model_activity('):
        if name not in source:
            raise ValueError('Missing Ariadne context: ' + name)
    updated = source.replace(old, new)
    compile(updated, str(path), 'exec')
    path.write_text(updated, encoding='utf-8')
    return True


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('ariadne', type=Path)
    args = parser.parse_args()
    print('Connected IRL GPU activity.' if connect(args.ariadne) else 'Already connected.')
