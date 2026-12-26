from __future__ import annotations

import json
from unittest.mock import patch

import pytest
from yt_dlp import YoutubeDL
from yt_dlp.utils import ExtractorError

from yt_dlp_plugins.extractor.mrds66 import Mrds66IE
from yt_dlp_plugins.extractor._mrds_parser import VideoEntry

PAGE_URL = 'https://mirror.example/archives/200543/'


def _page_html(h264: str | None = 'https://cdn.example/h264.m3u8?auth_key=1',
               h265: str | None = 'https://cdn.example/h265.m3u8?auth_key=2',
               *, upper_class: bool = False) -> str:
    config: dict = {}
    if h264:
        config['video'] = {'url': h264, 'type': 'hls'}
    if h265:
        config['video_h265'] = {'url': h265, 'type': 'hls'}
    cls = 'DPlayer' if upper_class else 'dplayer'
    raw = json.dumps(config).replace("'", '&#39;')
    return (
        f'<html><head><title>测试视频 - 每日大赛</title></head><body>'
        f'<div class="{cls}" data-video_id="200543001" data-config=\'{raw}\'></div>'
        f'</body></html>'
    )


def _fake_m3u8_formats(url_or_req, *args, **kwargs):
    base = kwargs['m3u8_id']
    codec = 'h264' if base == 'h264' else 'hevc'
    # Mimic yt-dlp's real format_id behaviour: m3u8_id + bandwidth suffix.
    return [
        {'format_id': f'{base}-1000', 'url': f'https://cdn/{base}/0.m3u8', 'vcodec': codec,
         'acodec': 'aac', 'height': 1080, 'tbr': 1000, 'ext': 'mp4', 'protocol': 'm3u8_native'},
        {'format_id': f'{base}-2000', 'url': f'https://cdn/{base}/1.m3u8', 'vcodec': codec,
         'acodec': 'aac', 'height': 720, 'tbr': 700, 'ext': 'mp4', 'protocol': 'm3u8_native'},
    ]


def _info_from(url: str, **extract_patches) -> dict:
    with YoutubeDL({'quiet': True, 'no_warnings': True}) as ydl:
        ie = Mrds66IE(ydl)
        with patch.object(ie, '_fetch_page', return_value=(200, _page_html())), \
                patch.object(ie, '_extract_m3u8_formats', side_effect=extract_patches.get('m3u8', _fake_m3u8_formats)):
            info = ie._real_extract(url)
    info.setdefault('extractor', 'mrds66')
    info.setdefault('extractor_key', 'Mrds66')
    info.setdefault('webpage_url', url)
    return info


def test_format_selectors_h264_and_h265_match_exact_ids() -> None:
    for selector, expected_prefix in (('h264', 'h264'), ('h265', 'h265')):
        with YoutubeDL({
            'quiet': True, 'no_warnings': True, 'skip_download': True, 'format': selector,
        }) as ydl:
            info = _info_from(PAGE_URL)
            result = ydl.process_ie_result(info, download=False)

    assert result['format_id'] == selector
    assert result['format_id'].startswith(expected_prefix)


def test_default_format_still_prefers_h264() -> None:
    with YoutubeDL({'quiet': True, 'no_warnings': True, 'skip_download': True}) as ydl:
        result = ydl.process_ie_result(_info_from(PAGE_URL), download=False)
    assert result['format_id'] == 'h264'


def test_multi_variant_format_ids_are_unique() -> None:
    with YoutubeDL({'quiet': True, 'no_warnings': True}) as ydl:
        ie = Mrds66IE(ydl)
        with patch.object(ie, '_extract_m3u8_formats', side_effect=_fake_m3u8_formats):
            entry = VideoEntry('v1', 't', 'https://c/a.m3u8', 'https://c/b.m3u8', None, None, None, None, ())
            formats = ie._extract_formats(entry, PAGE_URL)
    ids = [f['format_id'] for f in formats]
    assert ids[0] == 'h264'
    assert len(ids) == len(set(ids))


def test_extract_formats_sets_referer_and_impersonation_on_formats_and_requests() -> None:
    captured_requests = []

    def fake_m3u8(request, *args, **kwargs):
        captured_requests.append(request)
        return [{'format_id': 'x-1', 'url': 'https://cdn/v.m3u8', 'vcodec': 'h264', 'ext': 'mp4'}]

    with YoutubeDL({'quiet': True}) as ydl:
        ie = Mrds66IE(ydl)
        fake_target = object()
        with patch.object(ie, '_chrome_impersonation', return_value=fake_target), \
                patch.object(ie, '_extract_m3u8_formats', side_effect=fake_m3u8):
            entry = VideoEntry('v1', 't', 'https://c/a.m3u8', None, None, None, None, None, ())
            formats = ie._extract_formats(entry, PAGE_URL)

    assert formats[0]['http_headers']['Referer'] == PAGE_URL
    assert formats[0]['impersonate'] is fake_target
    assert captured_requests[0].headers['Referer'] == PAGE_URL
    assert captured_requests[0].extensions.get('impersonate') is fake_target


def test_h264_failure_falls_back_to_h265() -> None:
    def m3u8(url_or_req, *args, **kwargs):
        if kwargs['m3u8_id'] == 'h264':
            raise ExtractorError('403 forbidden', expected=True)
        return [{'format_id': 'h265-1', 'url': 'https://cdn/265.m3u8', 'vcodec': 'hevc', 'ext': 'mp4'}]

    with YoutubeDL({'quiet': True, 'no_warnings': True, 'skip_download': True, 'format': 'h265'}) as ydl:
        ie = Mrds66IE(ydl)
        with patch.object(ie, '_fetch_page', return_value=(200, _page_html())), \
                patch.object(ie, '_extract_m3u8_formats', side_effect=m3u8):
            info = ie._real_extract(PAGE_URL)
        info.update(extractor='mrds66', extractor_key='Mrds66', webpage_url=PAGE_URL)
        result = ydl.process_ie_result(info, download=False)
    assert result['format_id'] == 'h265'


def test_retry_refetches_page_and_succeeds_without_stale_errors() -> None:
    calls = {'page': 0, 'm3u8': 0}

    def fake_download(url, page_id, headers):
        calls['page'] += 1
        stamp = 'fresh' if calls['page'] > 1 else 'stale'
        return 200, _page_html(h264=f'https://cdn.example/{stamp}.m3u8', h265=None)

    def fake_m3u8(request, *args, **kwargs):
        calls['m3u8'] += 1
        if 'stale' in request.url:
            raise ExtractorError('expired auth_key 403', expected=True)
        return [{'format_id': 'x-1', 'url': 'https://cdn/ok.m3u8', 'vcodec': 'h264', 'ext': 'mp4'}]

    with YoutubeDL({'quiet': True, 'no_warnings': True}) as ydl:
        ie = Mrds66IE(ydl)
        with patch.object(ie, '_fetch_page', side_effect=fake_download), \
                patch.object(ie, '_extract_m3u8_formats', side_effect=fake_m3u8):
            info = ie._real_extract(PAGE_URL)

    assert calls['page'] == 2
    assert info['id'] == '200543001'
    assert info['formats'][0]['format_id'] == 'h264'


def test_page_download_error_is_not_masked_or_retried_by_generic() -> None:
    with YoutubeDL({'quiet': True, 'no_warnings': True}) as ydl:
        ie = Mrds66IE(ydl)
        with patch.object(ie, '_fetch_page', side_effect=ExtractorError('HTTP Error 503', expected=True)), \
                patch.object(ie, '_delegate') as mock_delegate:
            with pytest.raises(ExtractorError, match='503'):
                ie._real_extract(PAGE_URL)
    mock_delegate.assert_not_called()


def test_non_target_downloaded_page_delegates() -> None:
    with YoutubeDL({'quiet': True, 'no_warnings': True}) as ydl:
        ie = Mrds66IE(ydl)
        expected = {'id': '1', 'extractor': 'Generic'}
        with patch.object(ie, '_fetch_page', return_value=(200, '<html><body>other site</body></html>')), \
                patch.object(ie, '_delegate', return_value=expected) as mock_delegate:
            result = ie._real_extract(PAGE_URL)
    assert result == expected
    mock_delegate.assert_called_once_with(PAGE_URL)


def test_target_fingerprint_is_case_insensitive() -> None:
    with YoutubeDL({'quiet': True, 'no_warnings': True}) as ydl:
        ie = Mrds66IE(ydl)
        html = _page_html(upper_class=True).replace('data-video_id', 'DATA-VIDEO_ID')
        assert ie._is_target_page(html)


class _FakeUrlh:
    status = 200


def test_requireimpersonate_cli_arg() -> None:
    from yt_dlp.options import parseOpts

    _, opts, _ = parseOpts(['--extractor-args', 'mrds66:requireimpersonate'])
    with YoutubeDL({'quiet': True, 'extractor_args': opts.extractor_args}) as ydl:
        ie = Mrds66IE(ydl)
        with patch.object(ie, '_download_webpage_handle', return_value=('<html></html>', _FakeUrlh())) as mock_dl:
            ie._download_page(PAGE_URL, '200543')
    assert mock_dl.call_args.kwargs['require_impersonation'] is True
    assert mock_dl.call_args.kwargs['impersonate'] == 'chrome'
    assert mock_dl.call_args.kwargs['expected_status'](403) is True
    assert mock_dl.call_args.kwargs['expected_status'](200) is False


def test_norefresh_bare_cli_arg_disables_cache_bust() -> None:
    from yt_dlp.options import parseOpts

    _, opts, _ = parseOpts(['--extractor-args', 'mrds66:norefresh'])
    with YoutubeDL({'quiet': True, 'extractor_args': opts.extractor_args}) as ydl:
        ie = Mrds66IE(ydl)
        with patch.object(ie, '_fetch_page', return_value=(200, '<html></html>')) as mock_fetch:
            ie._download_page(PAGE_URL, '200543')
    assert mock_fetch.call_args.args[0] == PAGE_URL


_POW_SEED = 'e301ae6bb5abd008051120ab'


def _pow_html(seed: str = _POW_SEED) -> str:
    # Same JS structure as the live challenge page.
    return (
        '<!doctype html><html><body><script>var c="' + seed + '",n=0;'
        'for(;n<50000000;n++){if(sha256(c+":"+n).slice(0,3)==="000")break;}'
        'document.cookie="mdv="+n+"; path=/; max-age=86400; SameSite=Lax";location.reload();'
        '</script></body></html>'
    )


def test_pow_challenge_detection_and_nonce() -> None:
    import hashlib

    seed = Mrds66IE._pow_challenge_token(_pow_html())
    assert seed == _POW_SEED
    assert Mrds66IE._pow_challenge_token(_page_html()) is None
    nonce = Mrds66IE._solve_pow_token(seed)
    assert hashlib.sha256(f'{seed}:{nonce}'.encode()).hexdigest().startswith('000')


def test_pow_flow_solves_and_reuses_cookie_on_same_url() -> None:
    seen: list[tuple[str, dict]] = []

    def fake_fetch(fetch_url, page_id, headers):
        seen.append((fetch_url, dict(headers)))
        if 'Cookie' not in headers:
            return 403, _pow_html()
        return 200, _page_html()

    with YoutubeDL({'quiet': True, 'no_warnings': True}) as ydl:
        ie = Mrds66IE(ydl)
        with patch.object(ie, '_fetch_page', side_effect=fake_fetch), \
                patch.object(ie, '_extract_m3u8_formats', side_effect=_fake_m3u8_formats):
            info = ie._real_extract(PAGE_URL)
            # Next download on another URL reuses the solved mdv cookie upfront.
            assert ie._pow_cookie and ie._pow_cookie.startswith('mdv=')
            ie._download_page('https://mirror.example/archives/200544/', '200544')

    assert len(seen) == 3
    assert 'Cookie' not in seen[0][1]
    assert seen[1][1]['Cookie'] == ie._pow_cookie
    # Retry reuses the exact same cache-busted URL (server challenge consistency).
    assert seen[0][0] == seen[1][0]
    assert seen[2][1]['Cookie'] == ie._pow_cookie
    assert info['formats']


def test_non_pow_http_error_status_raises_instead_of_delegating() -> None:
    with YoutubeDL({'quiet': True, 'no_warnings': True}) as ydl:
        ie = Mrds66IE(ydl)
        with patch.object(ie, '_fetch_page', return_value=(503, '<html>Service Unavailable</html>')), \
                patch.object(ie, '_delegate') as mock_delegate:
            with pytest.raises(ExtractorError, match='503'):
                ie._real_extract(PAGE_URL)
    mock_delegate.assert_not_called()


def test_curl_ca_path_error_falls_back_without_impersonation() -> None:
    with YoutubeDL({'quiet': True, 'no_warnings': True}) as ydl:
        ie = Mrds66IE(ydl)
        handle = type('H', (), {'status': 200})()
        calls = []

        def fake_handle(url, vid, **kw):
            calls.append(kw.get('impersonate'))
            if kw.get('impersonate') is not None:
                raise ExtractorError('curl: (77) error adding trust anchors from file CAfile: C:\\\\中文\\\\cacert.pem')
            return _page_html(), handle

        with patch.object(ie, '_download_webpage_handle', side_effect=fake_handle):
            webpage = ie._download_page(PAGE_URL, '200543')
    assert ie._is_target_page(webpage)
    assert len(calls) == 2 and calls[0] == 'chrome' and calls[1] is None


def test_m3u8_curl_ca_path_error_falls_back() -> None:
    seen_ext = []

    def fake_m3u8(req, *args, **kwargs):
        ext = req.extensions or {}
        seen_ext.append(ext.get('impersonate'))
        if ext.get('impersonate') is not None:
            raise ExtractorError('curl: (77) error adding trust anchors CAfile')
        return [{'format_id': 'x', 'url': 'https://cdn/v.m3u8', 'vcodec': 'h264', 'ext': 'mp4', 'protocol': 'm3u8_native'}]

    with YoutubeDL({'quiet': True, 'no_warnings': True}) as ydl:
        ie = Mrds66IE(ydl)
        with patch.object(ie, '_fetch_page', return_value=(200, _page_html())), \
                patch.object(ie, '_chrome_impersonation', return_value='fake-impersonate-target'), \
                patch.object(ie, '_extract_m3u8_formats', side_effect=fake_m3u8):
            info = ie._real_extract(PAGE_URL)
    assert info['formats'] and all('impersonate' not in f for f in info['formats'])
    assert seen_ext == ['fake-impersonate-target', None, None]  # h264 impersonated fail -> h264 plain ok -> h265 plain ok
