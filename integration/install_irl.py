"""Install the IRL module into a clean Ariadne checkout, or stage a review copy."""
import argparse
from pathlib import Path
import shutil
import subprocess

ROOT = Path(__file__).resolve().parents[1]


def replace(text, old, new):
    if text.count(old) != 1:
        raise ValueError('Expected one integration anchor: ' + old[:80])
    return text.replace(old, new, 1)


def build(ariadne):
    cp = ariadne / 'control-plane'
    files = {name: (cp / name).read_text(encoding='utf-8') for name in
             ('server.py', 'create.html', 'workspace.css', 'page-shell.js', 'vrl-workspace.html')}
    s = files['server.py']
    anchor = '        if self.workspace_request():\n'
    if s.count(anchor) != 2: raise ValueError('Unexpected workspace dispatch count.')
    # The GET hook runs after the canonical-origin redirect. POST is handled below.
    hook = '        import irl_bridge\n        if irl_bridge.handle(self, gpu_admission=ai_gpu_admission, model_activity=model_activity):\n            return\n'
    s = s.replace(anchor, hook + anchor, 1)
    s = replace(s, '"/visual-reference-library", "/system"',
                '"/visual-reference-library", "/image-reference-library", "/visual-reference-library/discover", "/system"')
    s = replace(s, '        from news_sync_api import handle_post\n',
                hook + '        from news_sync_api import handle_post\n')
    files['server.py'] = s
    h = files['create.html']
    start = h.index('  <section class="vrl-banner"')
    end = h.index('  <div class="lane-heading studio-heading">', start)
    h = h[:start] + '''  <section class="library-pair" aria-label="Reference libraries">
    <article class="vrl-banner"><div class="vrl-banner-mark" aria-hidden="true">▧</div>
      <div><span class="workspace-kicker">CURATED</span><h2>Visual Reference Library</h2>
      <p>Approved production references and visual continuity.</p></div>
      <a class="ws-button primary" href="/visual-reference-library">Open library</a></article>
    <article class="vrl-banner irl-banner"><div class="vrl-banner-mark" aria-hidden="true">▧</div>
      <div><span class="workspace-kicker">ARCHIVE</span><h2>Image Reference Library</h2>
      <p>Discover, classify and manage the image archive.</p></div>
      <a class="ws-button primary" href="/image-reference-library">Open library</a></article>
  </section>
''' + h[end:]
    files['create.html'] = h
    files['workspace.css'] += '''\n.create-page .library-pair{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:12px}
.create-page .library-pair .vrl-banner{min-height:100px;gap:10px;padding:14px;min-width:0}
.create-page .library-pair .vrl-banner-mark{width:36px;flex-shrink:0;font-size:28px}
.create-page .library-pair h2{font-size:clamp(17px,1.5vw,23px)}
.create-page .irl-banner{border-color:#8667a8;background:linear-gradient(115deg,#29243d,#101d2b)}
@media(max-width:950px){.create-page .library-pair{grid-template-columns:1fr}}
@media(max-width:650px){.create-page .library-pair .vrl-banner{flex-wrap:wrap}}
'''
    files['page-shell.js'] = replace(files['page-shell.js'], '["/create","/image","/video"',
                                     '["/create","/image-reference-library","/visual-reference-library/discover","/image","/video"')
    files['vrl-workspace.html'] = replace(files['vrl-workspace.html'],
        '<iframe title="Visual Reference Library"',
        '<a class="ws-button" href="/visual-reference-library/discover">Discover from IRL</a>\n<iframe allow="fullscreen" allowfullscreen title="Visual Reference Library"')
    return files


def main():
    p = argparse.ArgumentParser()
    p.add_argument('ariadne', type=Path)
    p.add_argument('--stage', type=Path)
    args = p.parse_args()
    if not args.stage:
        status = subprocess.check_output(['git', '-C', str(args.ariadne), 'status', '--porcelain'], text=True)
        if status.strip(): raise SystemExit('Ariadne must have a clean working tree.')
    files = build(args.ariadne)
    target = args.stage or args.ariadne / 'control-plane'
    target.mkdir(parents=True, exist_ok=True)
    if (target / 'irl').exists() or (target / 'irl_bridge.py').exists():
        raise SystemExit('IRL already installed; review and update the existing files explicitly.')
    for name, content in files.items():
        (target / name).write_text(content, encoding='utf-8')
    shutil.copytree(ROOT / 'irl', target / 'irl', ignore=shutil.ignore_patterns('__pycache__', '*.pyc'))
    shutil.copytree(ROOT / 'reference_viewer', target / 'reference_viewer', dirs_exist_ok=True,
                    ignore=shutil.ignore_patterns('__pycache__', '*.pyc', 'README.md'))
    shutil.copyfile(ROOT / 'integration' / 'irl_bridge.py', target / 'irl_bridge.py')
    shutil.copytree(ROOT / 'operation_state', target / 'operation_state', dirs_exist_ok=True,
                    ignore=shutil.ignore_patterns('__pycache__', '*.pyc'))
    shutil.copyfile(ROOT / 'integration' / 'library_activity.py', target / 'library_activity.py')
    print('IRL integration written to', target)


if __name__ == '__main__': main()
