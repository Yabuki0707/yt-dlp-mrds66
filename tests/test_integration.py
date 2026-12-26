"""Live-site tests. Disabled unless MRDS66_INTEGRATION=1 is set."""

from __future__ import annotations

import os

import pytest

pytest.importorskip('yt_dlp')

from yt_dlp import YoutubeDL  # noqa: E402

pytestmark = [
    pytest.mark.integration,
    pytest.mark.skipif(
        os.environ.get('MRDS66_INTEGRATION') != '1',
        reason='set MRDS66_INTEGRATION=1 to run live-site tests',
    ),
]

URL = os.environ.get('MRDS66_PROBE_URL') or 'https://www.mrds66.com/archives/200543/'


def test_live_page_extracts_playable_formats() -> None:
    options = {
        'quiet': True,
        'no_warnings': True,
        'skip_download': True,
        'format': 'h264',
    }
    with YoutubeDL(options) as ydl:
        info = ydl.extract_info(URL, download=False)

    assert info['id']
    assert info['title']
    assert info.get('formats')
    # On playlist/multi-video pages, download=False with a format selector may
    # return per-entry results; check the selected entry formats when present.
    formats = info.get('formats') or []
    if formats:
        assert all(f.get('protocol', '').startswith('m3u8') for f in formats)
        assert all('format_id' in f for f in formats)
