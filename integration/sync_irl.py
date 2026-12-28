"""Update the installed IRL package only. Review Ariadne's diff before committing."""
import argparse
from pathlib import Path
import shutil

ROOT = Path(__file__).resolve().parents[1]

if __name__ == '__main__':
    p = argparse.ArgumentParser(); p.add_argument('ariadne', type=Path); a = p.parse_args()
    target = a.ariadne / 'control-plane' / 'irl'
    if not (target / 'catalogue.py').is_file(): raise SystemExit('IRL is not installed.')
    for source in (ROOT / 'irl').rglob('*'):
        if source.is_file() and '__pycache__' not in source.parts and source.suffix != '.pyc':
            dest = target / source.relative_to(ROOT / 'irl')
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(source, dest)
    shutil.copyfile(ROOT / 'integration' / 'irl_bridge.py', target.parent / 'irl_bridge.py')
    shutil.copytree(ROOT / 'reference_viewer', target.parent / 'reference_viewer', dirs_exist_ok=True,
                    ignore=shutil.ignore_patterns('__pycache__', '*.pyc', 'README.md'))
    shutil.copytree(ROOT / 'operation_state', target.parent / 'operation_state', dirs_exist_ok=True,
                    ignore=shutil.ignore_patterns('__pycache__', '*.pyc'))
    shutil.copyfile(ROOT / 'integration' / 'library_activity.py', target.parent / 'library_activity.py')
    print('Updated installed IRL package in', target)
