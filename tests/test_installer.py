from __future__ import annotations

import importlib.util
import json
import os
import re
import shutil
import socket
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path
from unittest.mock import patch

import pytest

ROOT = Path(__file__).resolve().parents[1]
SERVER_PY = ROOT / 'installer' / 'server.py'
CORE_PS1 = ROOT / 'installer' / 'core.ps1'
SERVER_PS1 = ROOT / 'installer' / 'server.ps1'


def _load_server_module():
    spec = importlib.util.spec_from_file_location('mrds66_installer_server_test', SERVER_PY)
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


srv = _load_server_module()


# ---------------------------------------------------------------------------
# Pure cross-platform Python installer logic
# ---------------------------------------------------------------------------

def _assets():
    return [
        {'name': 'Captae_0.5.0_aarch64.dmg'},
        {'name': 'Captae_0.5.0_amd64.AppImage'},
        {'name': 'Captae_0.5.0_amd64.deb'},
        {'name': 'Captae_0.5.0_x64-setup.exe'},
        {'name': 'SHA256SUMS.txt'},
    ]


def test_select_captae_asset_respects_os_and_arch() -> None:
    assets = _assets()
    assert srv.select_captae_asset(assets, 'mac', 'arm64')['name'] == 'Captae_0.5.0_aarch64.dmg'
    assert srv.select_captae_asset(assets, 'linux', 'x86_64')['name'] == 'Captae_0.5.0_amd64.AppImage'

    # Linux arm64 must never receive amd64 packages when unavailable.
    with pytest.raises(RuntimeError, match='arm64'):
        srv.select_captae_asset(assets, 'linux', 'aarch64')
    assert srv.select_captae_asset(assets + [{'name': 'Captae_arm64.deb'}], 'linux', 'arm64')['name'] == 'Captae_arm64.deb'

    # Intel Mac must not silently download an Apple Silicon-only dmg.
    with pytest.raises(RuntimeError, match='x64'):
        srv.select_captae_asset([assets[0]], 'mac', 'x86_64')
    mac_universal = [{'name': 'Captae_0.5.0_aarch64.dmg'}]
    assert srv.select_captae_asset(mac_universal, 'mac', 'arm64')['name'] == 'Captae_0.5.0_aarch64.dmg'
    assert srv.select_captae_asset([{'name': 'Captae_0.5.0.dmg'}], 'mac', 'arm64')['name'] == 'Captae_0.5.0.dmg'


def test_expected_sha256_exact_filename_match() -> None:
    a_hash = 'a' * 64
    b_hash = 'b' * 64
    text = f'{b_hash} *Captae_x64-setup.exe.sig\n{a_hash}  Captae_x64-setup.exe\n'
    assert srv.expected_sha256(text, 'Captae_x64-setup.exe') == a_hash
    with pytest.raises(RuntimeError):
        srv.expected_sha256(f'{b_hash} *Captae_x64-setup.exe.sig\n', 'Captae_x64-setup.exe')


@pytest.mark.parametrize('url', [
    'https://example.com/archives/123456/',
    'http://127.0.0.1:8080/page',
])
def test_validate_probe_url_accepts_http(url: str) -> None:
    assert srv.validate_probe_url(url) is True


@pytest.mark.parametrize('url', [
    'file:///C:/Windows/win.ini',
    'javascript:alert(1)',
    'https://example.com/\r\nX-Evil: 1',
    'https://example.com/' + 'a' * 3000,
    '',
    'ftp://example.com/x',
])
def test_validate_probe_url_rejects_bad_input(url: str) -> None:
    assert srv.validate_probe_url(url) is False


def test_windows_gui_and_cli_finders_and_running_state_are_separate(tmp_path, monkeypatch) -> None:
    local = tmp_path / 'Local'
    install = local / 'Captae'
    install.mkdir(parents=True)
    cli = install / 'captae.exe'
    gui = install / 'captae-desktop.exe'
    cli.write_bytes(b'fake-cli')
    monkeypatch.setenv('LOCALAPPDATA', str(local))
    monkeypatch.setattr(srv.platform, 'machine', lambda: 'AMD64')
    monkeypatch.setattr(srv, 'get_os_tag', lambda: 'win')
    monkeypatch.setattr(srv.shutil, 'which', lambda name: None)
    monkeypatch.setattr(srv, '_windows_captae_uninstall_entries', lambda: [])

    # Only sidecar installed -> GUI not installed.
    assert srv.find_captae_cli() == str(cli)
    assert srv.find_captae_gui() == ''

    gui.write_bytes(b'fake-gui')
    assert srv.find_captae_gui() == str(gui)
    assert srv.find_captae_cli() == str(cli)

    # Only `captae.exe` process in tasklist output -> running=False; never a GUI.
    fake_result = subprocess.CompletedProcess(args=[], returncode=0, stdout=b'"captae.exe","34932","Console","1","20,000 K"\r\n')
    with patch.object(srv.subprocess, 'run', return_value=fake_result):
        assert srv.is_captae_running() is False

    gui_rows = fake_result.stdout + b'"captae-desktop.exe","12345","Console","1","80,000 K"\r\n'
    with patch.object(srv.subprocess, 'run', return_value=subprocess.CompletedProcess([], 0, stdout=gui_rows)):
        assert srv.is_captae_running() is True


def test_manage_launch_never_starts_cli_when_gui_missing(tmp_path, monkeypatch) -> None:
    monkeypatch.setattr(srv, 'find_captae_gui', lambda: '')
    monkeypatch.setattr(srv, 'find_captae_cli', lambda: str(tmp_path / 'captae.exe'))
    with patch.object(srv.subprocess, 'Popen') as popen:
        ok, err = srv.manage_captae_launch(restart=True)
    assert ok is False and '桌面' in err
    popen.assert_not_called()


def test_manage_launch_restarts_gui_and_confirms_process(tmp_path, monkeypatch) -> None:
    gui = tmp_path / 'captae-desktop.exe'
    gui.write_bytes(b'x')
    monkeypatch.setattr(srv, 'find_captae_gui', lambda: str(gui))
    monkeypatch.setattr(srv, 'stop_captae_gui', lambda: True)

    running_states = iter([True, False, True])
    monkeypatch.setattr(srv, 'is_captae_running', lambda: next(running_states, True))
    with patch.object(srv.subprocess, 'Popen') as popen:
        ok, err = srv.manage_captae_launch(restart=True, wait_seconds=2)
    assert ok is True, err
    assert popen.called
    cmd = popen.call_args.args[0]
    assert cmd == [str(gui)] and 'captae.exe' not in cmd[0].replace('captae-desktop.exe', '')


def test_mac_install_linux_appimage_helpers(tmp_path, monkeypatch) -> None:
    home = tmp_path / 'home'
    home.mkdir()
    monkeypatch.setattr(srv.Path, 'home', classmethod(lambda cls: home))
    appimage_src = tmp_path / 'Captae_amd64.AppImage'
    appimage_src.write_bytes(b'appimage-payload')

    job = srv.Job('verify')
    result = job._install_captae_linux_appimage(appimage_src)
    assert result.is_file()
    if os.name != 'nt':
        assert (result.stat().st_mode & 0o111) != 0
    desktop = home / '.local' / 'share' / 'applications' / 'captae.desktop'
    assert desktop.is_file() and 'Exec="' in desktop.read_text('utf-8')


def test_plugin_current_checks_parser_hash_too(tmp_path, monkeypatch) -> None:
    src = tmp_path / 'src'
    (src / 'extractor').mkdir(parents=True)
    (src / 'extractor' / 'mrds66.py').write_text('main-v1', 'utf-8')
    (src / 'extractor' / '_mrds_parser.py').write_text('parser-v1', 'utf-8')
    monkeypatch.setattr(srv, 'SOURCE_DIR', src)
    monkeypatch.setenv('MRDS66_PLUGINS_ROOT', str(tmp_path / 'plugins'))
    monkeypatch.setattr(srv, 'find_captae_gui', lambda: '')
    monkeypatch.setattr(srv, 'find_captae_cli', lambda: '')
    monkeypatch.setattr(srv, 'find_ytdlp', lambda: '')
    monkeypatch.setattr(srv, 'is_captae_running', lambda: False)

    job = srv.Job('install-plugin')
    monkeypatch.setattr(job, '_verify_ytdlp', lambda exe: None)
    assert job._write_plugin() is True
    st = srv.get_env_state()
    assert st['plugin']['current'] is True

    # Only parser file differs -> must detect update needed.
    installed_parser = Path(st['plugin']['targetDir']) / 'yt_dlp_plugins' / 'extractor' / '_mrds_parser.py'
    installed_parser.write_text('parser-OLD', 'utf-8')
    assert srv.get_env_state()['plugin']['current'] is False


def test_verify_ytdlp_does_not_false_green_on_403_when_plugin_loaded() -> None:
    job = srv.Job('verify', probe_url='https://example.invalid/archives/123456/')

    def fake_run(args, timeout=60):
        if '--dump-single-json' in args:
            return False, 1, 'ERROR: [mrds66] HTTP Error 403: Forbidden\n'
        return False, 1, '[debug] Extractor Plugins: Mrds66IE\nWARNING: 无法下载页面'

    with patch.object(srv, 'run_captured', side_effect=fake_run):
        job._verify_ytdlp('/fake/yt-dlp')
    done = [ln for ln in job.lines if ln.startswith('DONE|verify-ytdlp|')]
    assert done and done[0].startswith('DONE|verify-ytdlp|warn|'), done


def test_verify_ytdlp_ok_on_real_mrds66_json() -> None:
    job = srv.Job('verify', probe_url='https://example.invalid/archives/123456/')
    with patch.object(srv, 'run_captured', return_value=(False, 0, '{"extractor_key":"Mrds66","id":"x"}')):
        job._verify_ytdlp('/fake/yt-dlp')
    assert any(x.startswith('DONE|verify-ytdlp|ok|') for x in job.lines)


def test_job_plan_all_steps_have_done_and_fresh_state(tmp_path, monkeypatch) -> None:
    src = tmp_path / 'src'
    (src / 'extractor').mkdir(parents=True)
    (src / 'extractor' / 'mrds66.py').write_text('x', 'utf-8')
    (src / 'extractor' / '_mrds_parser.py').write_text('y', 'utf-8')
    monkeypatch.setattr(srv, 'SOURCE_DIR', src)
    monkeypatch.setenv('MRDS66_PLUGINS_ROOT', str(tmp_path / 'plugins'))

    job = srv.Job('install-plugin')
    monkeypatch.setattr(srv, 'find_captae_cli', lambda: str(tmp_path / 'captae.exe'))
    with patch.object(job, '_verify_captae', side_effect=lambda exe: job.complete('verify-captae', 'ok', 'mock')) as vc, \
            patch.object(job, '_verify_ytdlp', side_effect=lambda exes: job.complete('verify-ytdlp', 'ok', 'mock')):
        job._run()

    plan = next(ln for ln in job.lines if ln.startswith('PLAN|'))
    planned_ids = [p.split('=')[0] for p in plan.split('|')[1:]]
    done_ids = [ln.split('|')[1] for ln in job.lines if ln.startswith('DONE|')]
    assert set(planned_ids) <= set(done_ids)
    assert any(ln.startswith('END|') for ln in job.lines)


# ---------------------------------------------------------------------------
# Windows PowerShell 5.1 / HTTP server tests (offline, isolated plugin dir)
# ---------------------------------------------------------------------------

def _run_ps(shell: str, args: list[str], env: dict, timeout: int = 60) -> subprocess.CompletedProcess:
    return subprocess.run(
        [shell, *args],
        capture_output=True,
        text=True,
        encoding='utf-8',
        errors='replace',
        timeout=timeout,
        env=env,
    )


@pytest.mark.skipif(sys.platform != 'win32', reason='Windows PowerShell scripts only')
def test_ps1_utf8_bom_and_powershell51_parse() -> None:
    for script in (CORE_PS1, SERVER_PS1):
        assert script.read_bytes()[:3] == b'\xef\xbb\xbf', f'{script.name} must have UTF-8 BOM'
    p1 = str(CORE_PS1).replace("'", "''")
    p2 = str(SERVER_PS1).replace("'", "''")
    code = (
        "$errs=$null;$tok=$null;"
        f"foreach($f in @('{p1}','{p2}')){{"
        '[void][System.Management.Automation.Language.Parser]::ParseFile($f,[ref]$tok,[ref]$errs);'
        'if($errs.Count -gt 0){$errs | ForEach-Object {Write-Error $_.Message};exit 1}}'
    )
    r = subprocess.run(
        ['powershell.exe', '-NoProfile', '-Command', code],
        capture_output=True, text=True, timeout=30,
    )
    assert r.returncode == 0, r.stderr


@pytest.mark.skipif(sys.platform != 'win32', reason='Windows PowerShell scripts only')
def test_core_ps1_offline_install_status_uninstall_isolated(tmp_path) -> None:
    env = dict(os.environ)
    env['MRDS66_PLUGINS_ROOT'] = str(tmp_path / 'plugins')
    env['MRDS66_SKIP_ONLINE_VERIFY'] = '1'

    r = _run_ps('powershell.exe', ['-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', str(CORE_PS1), '-Action', 'install-plugin'], env)
    assert r.returncode == 0, r.stdout + r.stderr
    assert 'END|ok' in r.stdout
    pkg = Path(env['MRDS66_PLUGINS_ROOT']) / 'yt-dlp-mrds66'
    assert (pkg / 'yt_dlp_plugins' / 'extractor' / 'mrds66.py').is_file()

    # Tamper with parser file -> status must report current=false.
    (pkg / 'yt_dlp_plugins' / 'extractor' / '_mrds_parser.py').write_text('stale', 'utf-8')
    st_out = _run_ps('powershell.exe', ['-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', str(CORE_PS1), '-Action', 'status'], env).stdout
    st = json.loads(st_out[st_out.index('{'):])
    assert st['plugin']['installed'] is True and st['plugin']['current'] is False

    # Real status must separate GUI and CLI paths and GUI running flag.
    assert st['captae']['path'].lower().endswith('captae-desktop.exe') if st['captae']['installed'] else True

    r_del = _run_ps('powershell.exe', ['-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', str(CORE_PS1), '-Action', 'uninstall'], env)
    assert r_del.returncode == 0 and 'END|ok' in r_del.stdout
    assert not pkg.exists()


def _free_port() -> int:
    with socket.socket() as s:
        s.bind(('127.0.0.1', 0))
        return s.getsockname()[1]


@pytest.mark.skipif(sys.platform != 'win32', reason='Windows HTTP server')
def test_server_ps1_end_to_end_api_offline(tmp_path) -> None:
    port = _free_port()
    env = dict(os.environ)
    env['MRDS66_PLUGINS_ROOT'] = str(tmp_path / 'plugins')
    env['MRDS66_SKIP_ONLINE_VERIFY'] = '1'
    proc = subprocess.Popen(
        ['powershell.exe', '-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', str(SERVER_PS1), '-NoBrowser', '-Port', str(port)],
        env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
    )
    base = f'http://127.0.0.1:{port}'
    token = None
    try:
        deadline = time.monotonic() + 20
        while time.monotonic() < deadline and token is None:
            try:
                with urllib.request.urlopen(f'{base}/', timeout=2) as resp:
                    html = resp.read().decode('utf-8')
                m = re.search(r'name="mrds-token" content="([0-9a-f]+)"', html)
                if m:
                    token = m.group(1)
                    break
            except Exception:
                time.sleep(0.3)
        assert token, 'server.ps1 did not become ready in time'

        def req(path, method='GET', body=None, tok=token):
            data = json.dumps(body).encode('utf-8') if body is not None else None
            headers = {'X-Token': tok} if tok else {}
            if data is not None:
                headers['Content-Type'] = 'application/json'
            r = urllib.request.Request(base + path, data=data, headers=headers, method=method)
            with urllib.request.urlopen(r, timeout=10) as resp:
                return resp.status, json.loads(resp.read().decode('utf-8'))

        # Bad token rejected.
        with pytest.raises(urllib.error.HTTPError) as exc_info:
            req('/api/status', tok='wrong-token')
        assert exc_info.value.code == 403

        # Bad probe URL rejected with 400.
        with pytest.raises(urllib.error.HTTPError) as exc_info2:
            req('/api/run', method='POST', body={'action': 'verify', 'probeUrl': 'file:///C:/boot.ini'})
        assert exc_info2.value.code == 400

        # Status separates GUI from CLI and does not claim GUI running just because sidecars exist.
        _, st_resp = req('/api/status')
        cap = st_resp['state']['captae']
        if cap['path']:
            assert cap['path'].lower().endswith('captae-desktop.exe')

        # Run offline install-plugin then poll job to completion.
        _, run_resp = req('/api/run', method='POST', body={'action': 'install-plugin'})
        jid = run_resp['id']
        since = 0
        all_lines = []
        deadline = time.monotonic() + 45
        job_done = False
        while time.monotonic() < deadline:
            _, jr = req(f'/api/job?id={jid}&since={since}')
            all_lines.extend(jr['lines'])
            since = jr['next']
            if jr['done']:
                job_done = True
                break
            time.sleep(0.3)
        assert job_done, 'install-plugin job timed out: ' + '\n'.join(all_lines)
        assert any(ln == 'END|ok' for ln in all_lines), all_lines

        # Quit server cleanly and verify child exits.
        req('/api/quit', method='POST', body={})
        assert proc.wait(timeout=10) == 0
    finally:
        if proc.poll() is None:
            proc.kill()
            try:
                proc.wait(timeout=5)
            except Exception:
                pass


def test_build_release_zip_layouts(tmp_path, monkeypatch) -> None:
    spec = importlib.util.spec_from_file_location('mrds66_build_release_test', ROOT / 'scripts' / 'build_release.py')
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    monkeypatch.setattr(mod, 'DIST', tmp_path)
    plugin_zip, portable_zip = mod._write_zips('1.0.1')
    import zipfile
    with zipfile.ZipFile(plugin_zip) as zf:
        assert 'yt_dlp_plugins/extractor/mrds66.py' in zf.namelist()
        assert 'yt_dlp_plugins/extractor/_mrds_parser.py' in zf.namelist()
        assert not any('__pycache__' in n or n.endswith('.pyc') for n in zf.namelist())
    with zipfile.ZipFile(portable_zip) as zf:
        names = set(zf.namelist())
        assert 'yt-dlp-mrds66/一键安装.bat' in names
        assert 'yt-dlp-mrds66/installer/core.ps1' in names
        assert 'yt-dlp-mrds66/yt_dlp_plugins/extractor/_mrds_parser.py' in names
        assert not any('__pycache__' in n or n.endswith('.pyc') for n in names)


def test_manage_launch_mac_app_bundle_uses_open(tmp_path, monkeypatch) -> None:
    bundle = tmp_path / 'Captae.app'
    gui = bundle / 'Contents' / 'MacOS' / 'captae-desktop'
    gui.parent.mkdir(parents=True)
    gui.write_bytes(b'bin')
    monkeypatch.setattr(srv, 'get_os_tag', lambda: 'mac')
    monkeypatch.setattr(srv, 'find_captae_gui', lambda: str(gui))
    states = iter([False, True])
    monkeypatch.setattr(srv, 'is_captae_running', lambda: next(states, True))
    with patch.object(srv.subprocess, 'Popen') as popen:
        ok, err = srv.manage_captae_launch(restart=False)
    assert ok is True and not err
    assert popen.call_args.args[0] == ['open', str(bundle)]
