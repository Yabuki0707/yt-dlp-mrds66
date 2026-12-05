from __future__ import annotations

from unittest.mock import patch
from urllib.parse import parse_qs, urlsplit

import pytest
from yt_dlp import YoutubeDL

from yt_dlp_plugins.extractor.mrds66 import Mrds66IE


@pytest.mark.parametrize('url', [
    'https://www.mrds66.com/archives/200543/',
    'https://bean.crkgmdsbd.cc/archives/193439/',
    'https://m.mrds66.com/video/162111',
    'https://mrds.fun/archives/200543?t=123',
])
def test_matches_article_pages(url: str) -> None:
    assert Mrds66IE.suitable(url)


@pytest.mark.parametrize('url', [
    # Other sites with their own extractors must not be claimed.
    'https://www.foxnews.com/video/6328632286112',
    'https://www.douyin.com/video/7300000000000000000',
    'https://www.bilibili.com/video/BV1xx411c7mD',
    # Similar paths with ids of the wrong length.
    'https://example.com/archives/1234',
    'https://example.com/video/1234567',
    # Right id, wrong path.
    'https://example.com/category/200543',
])
def test_does_not_match_other_sites(url: str) -> None:
    assert not Mrds66IE.suitable(url)


@pytest.mark.parametrize(('url', 'expected_fragment', 'expected_extra'), [
    ('https://www.mrds66.com/archives/200543/', '', {}),
    ('https://www.mrds66.com/archives/200543/#comments', 'comments', {}),
    ('https://www.mrds66.com/archives/200543/?a=1&t=old#top', 'top', {'a': ['1']}),
    ('https://www.mrds66.com/archives/200543/?t=old', '', {}),
])
def test_cache_bust_preserves_query_and_fragment(
    url: str,
    expected_fragment: str,
    expected_extra: dict[str, list[str]],
) -> None:
    busted = Mrds66IE._cache_bust(url)
    parts = urlsplit(busted)
    params = parse_qs(parts.query)

    assert parts.fragment == expected_fragment
    assert 't' in params and len(params['t']) == 1 and params['t'][0].isdigit()
    for key, value in expected_extra.items():
        assert params[key] == value


def test_delegate_hands_off_to_instantiated_matching_extractor() -> None:
    url = 'https://www.dailymotion.com/video/123456'
    with YoutubeDL({'quiet': True, 'no_warnings': True}) as ydl:
        ie = Mrds66IE(ydl)
        dm = ydl.get_info_extractor('Dailymotion')
        with patch.object(dm, 'extract', return_value={'id': '123456', 'extractor': 'Dailymotion'}) as mock_dm:
            with patch.object(ydl.get_info_extractor('Generic'), 'extract') as mock_generic:
                result = ie._delegate(url)

    assert result == {'id': '123456', 'extractor': 'Dailymotion'}
    mock_dm.assert_called_once_with(url)
    mock_generic.assert_not_called()


def test_delegate_falls_back_to_generic_when_no_other_extractor_matches() -> None:
    url = 'https://example.com/archives/123456/'
    with YoutubeDL({'quiet': True, 'no_warnings': True}) as ydl:
        ie = Mrds66IE(ydl)
        generic = ydl.get_info_extractor('Generic')
        with patch.object(generic, 'extract', return_value={'id': '123456', 'extractor': 'Generic'}) as mock_generic:
            result = ie._delegate(url)

    assert result == {'id': '123456', 'extractor': 'Generic'}
    mock_generic.assert_called_once_with(url)
