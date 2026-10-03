#!/usr/bin/env python3
"""Fetch pinned public source and apply local patches; never fetch game data."""
import argparse, hashlib, json, pathlib, subprocess, sys, tarfile, urllib.request

if sys.version_info < (3, 12):
    raise SystemExit('Use Python 3.12+ from the existing development environment (safe tar data filter required).')

root = pathlib.Path(__file__).resolve().parent
args = argparse.ArgumentParser()
args.add_argument('--with-llvm', action='store_true', help='also fetch the large optional LLVM checkout')
args.add_argument('--verify-only', action='store_true')
args.add_argument('--local-git-root', type=pathlib.Path,
    help='Use matching local Git mirrors for offline verification; never changes the pinned commits')
a = args.parse_args()
manifest = json.loads((root / 'sources.lock.json').read_text())

def git(*command, cwd=None):
    return subprocess.check_output(['git', *command], cwd=cwd, text=True).strip()

entries = list(manifest['git'])
if a.with_llvm:
    data = manifest['external']['LLVM']
    entries.append({'path': 'deps/llvm-project', 'url': data['url'], 'commit': data['commit']})
for data in entries:
    directory = root / data['path']
    patch = root / 'evidence/patches' / data['patch'] if data.get('patch') else None
    fetch_url = data['url']
    if a.local_git_root:
        mirror = a.local_git_root / data['url'].rstrip('/').rsplit('/', 1)[-1].removesuffix('.git')
        if (mirror / '.git').is_dir():
            fetch_url = str(mirror.resolve())
    if not directory.exists():
        if a.verify_only: raise SystemExit(f'Missing source: {directory}')
        directory.mkdir(parents=True)
        git('init', '-q', cwd=directory)
        git('remote', 'add', 'origin', data['url'], cwd=directory)
        git('fetch', '-q', '--depth=1', fetch_url, data['commit'], cwd=directory)
        git('checkout', '-q', '--detach', 'FETCH_HEAD', cwd=directory)
        if patch:
            git('apply', '--check', str(patch), cwd=directory)
            git('apply', str(patch), cwd=directory)
    assert git('rev-parse', 'HEAD', cwd=directory) == data['commit'], data['path']
    if patch:
        reverse = subprocess.run(['git', 'apply', '--reverse', '--check', str(patch)],
            cwd=directory, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        if reverse.returncode and not a.verify_only:
            # Resume a failed fresh fetch only when the pinned tree is clean.
            git('diff', '--exit-code', cwd=directory)
            assert not git('ls-files', '--others', '--exclude-standard', cwd=directory)
            git('apply', '--check', str(patch), cwd=directory)
            git('apply', str(patch), cwd=directory)
        git('apply', '--reverse', '--check', str(patch), cwd=directory)
    print('Verified', data['path'], data['commit'])

for data in manifest['archives']:
    directory = root / data['path']
    marker = directory / '.easyrpg-source.json'
    if directory.exists():
        if not marker.exists() or json.loads(marker.read_text()) != data:
            raise SystemExit(f'Existing source is not owned by this fetch: {directory}')
        print('Verified archive marker', data['path'])
        continue
    if a.verify_only: raise SystemExit(f'Missing source: {directory}')
    downloads = root / 'downloads'; downloads.mkdir(exist_ok=True)
    archive = downloads / data['url'].rsplit('/', 1)[-1]
    if not archive.exists():
        with urllib.request.urlopen(data['url'], timeout=60) as source, archive.open('wb') as output:
            import shutil
            shutil.copyfileobj(source, output)
    assert hashlib.sha256(archive.read_bytes()).hexdigest() == data['sha256'], archive
    temporary = downloads / (directory.name + '-extract')
    if temporary.exists(): raise SystemExit(f'Incomplete previous extraction: {temporary}')
    temporary.mkdir()
    with tarfile.open(archive) as source: source.extractall(temporary, filter='data')
    roots = list(temporary.iterdir())
    assert len(roots) == 1 and roots[0].is_dir(), archive
    directory.parent.mkdir(parents=True, exist_ok=True)
    roots[0].rename(directory); temporary.rmdir()
    marker.write_text(json.dumps(data, indent=2) + '\n')
    print('Fetched and checksum-verified', data['path'])

print('Pinned public sources ready. No game data, toolchain, or native cache downloaded.')
