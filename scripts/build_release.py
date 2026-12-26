#!/usr/bin/env python3
"""Build reproducible release bundles for yt-dlp-mrds66.

Outputs into dist/ (cleaned of our own prior build artifacts):
- yt-dlp-mrds66-v<ver>-portable.zip  (root folder: yt-dlp-mrds66/)
- yt-dlp-mrds66-v<ver>-plugin.zip    (root folder: yt_dlp_plugins/)
- wheel (.whl) and source tarball (.tar.gz) via `python -m build`
- SHA256SUMS.txt
"""
from __future__ import annotations

import argparse
import hashlib
import os
from pathlib import Path
import subprocess
import sys
import tomllib
import zipfile

ROOT = Path(__file__).resolve().parents[1]
DIST = ROOT / 'dist'

PORTABLE_TOP_FILES = (
    '一键安装.bat',
    'README.md',
    'LICENSE',
    'pyproject.toml',
)


def _ignore(rel: Path) -> bool:
    parts = rel.parts
    if '__pycache__' in parts or '.pytest_cache' in parts:
        return True
    return rel.name.endswith(('.pyc', '.pyo', '.pyd')) or rel.name in ('.DS_Store', 'Thumbs.db')


def _project_version() -> str:
    data = tomllib.loads((ROOT / 'pyproject.toml').read_text('utf-8'))
    return str(data['project']['version'])


def _write_zips(version: str) -> tuple[Path, Path]:
    plugin_zip = DIST / f'yt-dlp-mrds66-v{version}-plugin.zip'
    portable_zip = DIST / f'yt-dlp-mrds66-v{version}-portable.zip'

    with zipfile.ZipFile(plugin_zip, 'w', compression=zipfile.ZIP_DEFLATED, compresslevel=9) as zf:
        base = ROOT / 'yt_dlp_plugins'
        for path in sorted(base.rglob('*')):
            if path.is_file() and not _ignore(path.relative_to(base)):
                zf.write(path, path.relative_to(ROOT).as_posix())

    with zipfile.ZipFile(portable_zip, 'w', compression=zipfile.ZIP_DEFLATED, compresslevel=9) as zf:
        prefix = 'yt-dlp-mrds66'
        for name in PORTABLE_TOP_FILES:
            src = ROOT / name
            if not src.is_file():
                raise SystemExit(f'missing required top-level file: {name}')
            zf.write(src, f'{prefix}/{name}')
        for folder in ('installer', 'yt_dlp_plugins'):
            base = ROOT / folder
            for path in sorted(base.rglob('*')):
                if path.is_file() and not _ignore(path.relative_to(base)):
                    rel = path.relative_to(ROOT).as_posix()
                    zf.write(path, f'{prefix}/{rel}')

    # Sanity-check the built zip layouts.
    with zipfile.ZipFile(plugin_zip) as zf:
        names = zf.namelist()
        for required in (
            'yt_dlp_plugins/extractor/mrds66.py',
            'yt_dlp_plugins/extractor/_mrds_parser.py',
        ):
            if required not in names:
                raise SystemExit(f'plugin zip missing {required}')
    with zipfile.ZipFile(portable_zip) as zf:
        names = zf.namelist()
        for required in (
            'yt-dlp-mrds66/一键安装.bat',
            'yt-dlp-mrds66/installer/core.ps1',
            'yt-dlp-mrds66/installer/server.ps1',
            'yt-dlp-mrds66/installer/server.py',
            'yt-dlp-mrds66/installer/install.sh',
            'yt-dlp-mrds66/yt_dlp_plugins/extractor/_mrds_parser.py',
        ):
            if required not in names:
                raise SystemExit(f'portable zip missing {required}')

    return plugin_zip, portable_zip


def _build_sdist_wheel(version: str, no_isolation: bool) -> tuple[Path, Path]:
    cmd = [sys.executable, '-m', 'build', '--sdist', '--wheel', '--outdir', str(DIST)]
    if no_isolation:
        cmd.append('--no-isolation')
    subprocess.run(cmd, cwd=ROOT, check=True)

    whl = DIST / f'yt_dlp_mrds66-{version}-py3-none-any.whl'
    tgz = DIST / f'yt_dlp_mrds66-{version}.tar.gz'
    for path in (whl, tgz):
        if not path.is_file():
            raise SystemExit(f'expected build output missing: {path.name}')
    with zipfile.ZipFile(whl) as zf:
        names = zf.namelist()
        if 'yt_dlp_plugins/extractor/mrds66.py' not in names or 'yt_dlp_plugins/extractor/_mrds_parser.py' not in names:
            raise SystemExit('wheel is missing extractor module or parser helper')
    return whl, tgz


def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open('rb') as fh:
        for chunk in iter(lambda: fh.read(65536), b''):
            h.update(chunk)
    return h.hexdigest()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--version', help='Override project version (defaults to pyproject.toml)')
    parser.add_argument('--no-isolation', action='store_true', help='Pass --no-isolation to python -m build')
    parser.add_argument('--skip-python-build', action='store_true', help='Only build plugin/portable zips and checksums')
    args = parser.parse_args()

    version = args.version or _project_version()
    tag = os.environ.get('GITHUB_REF_NAME', '')
    if tag.startswith('v') and tag[1:] != version:
        raise SystemExit(f'tag {tag} does not match pyproject.toml version {version}')

    DIST.mkdir(exist_ok=True)
    for old in DIST.iterdir():
        if old.is_file() and (
            old.name.startswith(('yt-dlp-mrds66-v', 'yt_dlp_mrds66-')) or old.name == 'SHA256SUMS.txt'
        ):
            old.unlink()

    outputs = list(_write_zips(version))
    if not args.skip_python_build:
        outputs.extend(_build_sdist_wheel(version, args.no_isolation))

    checksums = DIST / 'SHA256SUMS.txt'
    checksums.write_text(
        ''.join(f'{_sha256(p)}  {p.name}\n' for p in outputs),
        encoding='utf-8',
    )
    print('Built release files:')
    for p in (*outputs, checksums):
        print(f'  {p.relative_to(ROOT)} ({p.stat().st_size:,} bytes)')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
