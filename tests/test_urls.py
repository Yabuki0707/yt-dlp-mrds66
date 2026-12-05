from __future__ import annotations

import pytest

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
