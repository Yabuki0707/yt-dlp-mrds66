from __future__ import annotations

import importlib.util
import json
import sys
from datetime import datetime
from pathlib import Path

import pytest

# Load the parser straight from the source tree. Importing it as a package can be
# hijacked by yt-dlp's plugin finder, which prefers plugins installed under the
# user's config directory over the checkout being tested.
_PARSER_PATH = Path(__file__).resolve().parents[1] / 'yt_dlp_plugins' / 'extractor' / '_mrds_parser.py'
_spec = importlib.util.spec_from_file_location('_mrds_parser_under_test', _PARSER_PATH)
assert _spec and _spec.loader
_parser = importlib.util.module_from_spec(_spec)
sys.modules[_spec.name] = _parser
_spec.loader.exec_module(_parser)

PageParseError = _parser.PageParseError
_clean_document_title = _parser._clean_document_title
_iso_duration_seconds = _parser._iso_duration_seconds
parse_page = _parser.parse_page


def _config(h264: str | None = 'https://hls.example/a.m3u8?auth_key=1',
            h265: str | None = 'https://hls.example/b.m3u8?auth_key=2') -> dict:
    config: dict = {'live': False}
    if h264:
        config['video'] = {'url': h264, 'type': 'hls'}
    if h265:
        config['video_h265'] = {'url': h265, 'type': 'hls'}
    return config


def _player(config: dict | str, *, video_id: str = '200543001',
            title: str = '播放器标题', tags: str = '推特,福利姬',
            quote: str = "'") -> str:
    raw = config if isinstance(config, str) else json.dumps(config, ensure_ascii=False)
    if quote == "'":
        raw = raw.replace("'", '&#39;')
        return (
            f'<div class="dplayer" data-video_id="{video_id}" '
            f'data-video_title="{title}" data-video_tag_name="{tags}" '
            f"data-config='{raw}'></div>"
        )
    raw = raw.replace('"', '&quot;')
    return (
        f'<div class="dplayer" data-video_id="{video_id}" '
        f'data-video_title="{title}" data-video_tag_name="{tags}" '
        f'data-config="{raw}"></div>'
    )


def _video_object(name: str = 'JSON-LD 标题', **overrides) -> dict:
    obj = {
        '@type': 'VideoObject',
        'name': name,
        'duration': 'PT11M38S',
        'uploadDate': '2026-11-06T00:30:00+07:00',
        'thumbnailUrl': ['https://img.example/cover.jpg'],
        'description': 'JSON-LD 描述',
    }
    obj.update(overrides)
    return obj


def _page(players: list[str], *, video_objects: list[dict] | None = None,
          title: str = '测试视频 - 每日大赛', metas: dict | None = None) -> str:
    graph = [{'@type': 'WebPage', 'name': '页面'}, *(video_objects or [])]
    ld = json.dumps({'@context': 'https://schema.org', '@graph': graph}, ensure_ascii=False)
    meta_html = ''.join(f'<meta property="{key}" content="{value}">' for key, value in (metas or {}).items())
    return (
        f'<html><head><title>{title}</title>{meta_html}'
        f'<script type="application/ld+json">{ld}</script></head>'
        f'<body>{"".join(players)}</body></html>'
    )


def test_single_video() -> None:
    page = _page(
        [_player(_config())],
        video_objects=[_video_object()],
        metas={'og:description': 'OG 描述', 'og:image': 'https://img.example/og.jpg'},
    )

    info = parse_page(page, '200543')

    assert info.title == '测试视频'
    assert info.description == 'OG 描述'
    assert len(info.entries) == 1
    entry = info.entries[0]
    assert entry.video_id == '200543001'
    assert entry.title == 'JSON-LD 标题'
    assert entry.h264_url == 'https://hls.example/a.m3u8?auth_key=1'
    assert entry.h265_url == 'https://hls.example/b.m3u8?auth_key=2'
    assert entry.thumbnail == 'https://img.example/cover.jpg'
    assert entry.duration == 698
    assert entry.timestamp == int(datetime.fromisoformat('2026-11-06T00:30:00+07:00').timestamp())
    assert entry.tags == ('推特', '福利姬')


def test_multiple_players_use_player_titles() -> None:
    page = _page(
        [
            _player(_config(), video_id='200543001', title='第一段'),
            _player(_config(), video_id='200543002', title='第二段'),
        ],
        video_objects=[_video_object('第一段 JSON-LD'), _video_object('第二段 JSON-LD')],
    )

    info = parse_page(page, '200543')

    assert [entry.video_id for entry in info.entries] == ['200543001', '200543002']
    # Page-level JSON-LD cannot be paired reliably with several players.
    assert [entry.title for entry in info.entries] == ['第一段', '第二段']


def test_multiple_players_without_video_objects_use_player_titles() -> None:
    page = _page([
        _player(_config(), video_id='1', title='第一段'),
        _player(_config(), video_id='2', title='第二段'),
    ])

    info = parse_page(page, '200543')

    assert [entry.title for entry in info.entries] == ['第一段', '第二段']


def test_broken_config_is_skipped_when_another_is_valid() -> None:
    page = _page([
        _player('not json', video_id='broken'),
        _player(_config(), video_id='200543001'),
    ])

    info = parse_page(page, '200543')

    assert len(info.entries) == 1
    assert info.entries[0].video_id == '200543001'
    assert info.player_count == 2
    assert info.errors


def test_all_configs_broken_raises() -> None:
    page = _page([_player('not json'), _player('[]')])

    with pytest.raises(PageParseError, match='所有视频配置都无法解析'):
        parse_page(page, '200543')


def test_missing_player_raises() -> None:
    with pytest.raises(PageParseError, match='没有找到视频播放器'):
        parse_page('<html><body><p>普通页面</p></body></html>', '1')


def test_double_quoted_data_config() -> None:
    page = _page([_player(_config(), quote='"')], video_objects=[_video_object()])

    info = parse_page(page, '200543')

    assert info.entries[0].h264_url == 'https://hls.example/a.m3u8?auth_key=1'


def test_video_id_falls_back_to_page_id() -> None:
    player = (
        '<div class="dplayer" data-config=\''
        + json.dumps(_config())
        + "'></div>"
    )
    page = _page([player], video_objects=[_video_object()])

    info = parse_page(page, '200543')

    assert info.entries[0].video_id == '200543-1'


def test_unsafe_video_id_falls_back_to_page_id() -> None:
    player = (
        '<div class="dplayer" data-video_id="../../evil" data-config=\''
        + json.dumps(_config())
        + "'></div>"
    )
    page = _page([player], video_objects=[_video_object()])

    info = parse_page(page, '200543')

    assert info.entries[0].video_id == '200543-1'


def test_missing_optional_metadata_falls_back_to_player_and_og() -> None:
    page = _page(
        [_player(_config(), title='播放器标题')],
        metas={'og:description': 'OG 描述', 'og:image': 'https://img.example/og.jpg'},
        title='页面标题 - 每日大赛',
    )

    info = parse_page(page, '200543')

    entry = info.entries[0]
    assert entry.title == '播放器标题'
    assert entry.description == 'OG 描述'
    assert entry.thumbnail == 'https://img.example/og.jpg'
    assert entry.duration is None
    assert entry.timestamp is None


def test_title_suffix_is_stripped() -> None:
    assert _clean_document_title('标题 - 每日大赛') == '标题'
    assert _clean_document_title('标题 | 每日大赛') == '标题'
    assert _clean_document_title('标题 - 别的站') == '标题 - 别的站'


@pytest.mark.parametrize(('value', 'expected'), [
    ('PT11M38S', 698),
    ('PT30S', 30),
    ('PT1H2M3S', 3723),
    ('P1DT2H', 93600),
    ('PT0S', 0),
    ('PT1.5S', 1),
    ('11:38', None),
    (None, None),
])
def test_iso_duration_seconds(value, expected) -> None:
    assert _iso_duration_seconds(value) == expected

def test_long_title_does_not_hang() -> None:
    import time

    title = 'a' + ' ' * 100_000 + 'b'
    page = _page([_player(_config())], video_objects=[_video_object()], title=title)
    started = time.monotonic()
    info = parse_page(page, '200543')
    assert time.monotonic() - started < 1.0
    assert info.entries


def test_duration_and_date_are_bounded() -> None:
    page = _page(
        [_player(_config())],
        video_objects=[_video_object(
            duration='PT' + '9' * 400 + 'S',
            uploadDate='0001-01-01T00:00:00',
        )],
    )

    info = parse_page(page, '200543')

    assert info.entries[0].duration is None
    assert info.entries[0].timestamp is None


def test_deep_json_does_not_crash() -> None:
    deep = '[' * 20_000 + ']' * 20_000
    page = _page([_player(_config())], video_objects=[])
    page = page.replace('</head>', f'<script type="application/ld+json">{deep}</script></head>')

    info = parse_page(page, '200543')

    assert info.entries


def test_private_media_url_is_rejected() -> None:
    page = _page(
        [_player(_config(h264='http://127.0.0.1:9/x.m3u8', h265=None))],
        video_objects=[_video_object()],
    )

    info = parse_page(page, '200543')

    assert info.entries[0].h264_url is None


def test_javascript_thumbnail_is_rejected() -> None:
    page = _page(
        [_player(_config())],
        video_objects=[_video_object(thumbnailUrl=['javascript:alert(1)'])],
    )

    info = parse_page(page, '200543')

    assert info.entries[0].thumbnail is None


def test_duplicate_data_config_keeps_first() -> None:
    first = json.dumps(_config(h264='https://hls.example/first.m3u8', h265=None))
    second = json.dumps(_config(h264='https://hls.example/second.m3u8', h265=None))
    player = (
        "<div class=\"dplayer\" data-video_id=\"1\" data-config='" + first + "' "
        "data-config='" + second + "'></div>"
    )
    page = _page([player], video_objects=[_video_object()])

    info = parse_page(page, '200543')

    assert info.entries[0].h264_url == 'https://hls.example/first.m3u8'


def test_class_is_case_insensitive() -> None:
    player = (
        "<div class=\"DPlayer\" data-video_id=\"1\" data-config='"
        + json.dumps(_config())
        + "'></div>"
    )
    page = _page([player], video_objects=[_video_object()])

    info = parse_page(page, '200543')

    assert info.entries


def test_tags_split_on_chinese_comma() -> None:
    page = _page(
        [_player(_config(), tags='推特，福利姬,足控')],
        video_objects=[_video_object()],
    )

    info = parse_page(page, '200543')

    assert info.entries[0].tags == ('推特', '福利姬', '足控')


@pytest.mark.parametrize('url', [
    'http://2130706433/x.m3u8',              # decimal 127.0.0.1
    'http://127.1/x.m3u8',                    # short loopback
    'http://0x7f000001/x.m3u8',               # hex loopback
    'http://0X7F000001/x.m3u8',               # uppercase hex
    'http://0177.0.0.1/x.m3u8',               # octal 127.0.0.1
    'http://2130706433./x.m3u8',              # trailing dot
    'http://[::ffff:127.0.0.1]/x.m3u8',       # IPv4-mapped IPv6 loopback
    'http://[::ffff:10.0.0.1]/x.m3u8',        # IPv4-mapped IPv6 private
    'http://localhost./x.m3u8',               # trailing-dot localhost
    'http://sub.local./x.m3u8',               # trailing-dot .local
    'http://127.1./x.m3u8',                   # trailing-dot short IP
    'http://192.168.1.1/x.m3u8',              # RFC1918
    'http://10.0.0.2/x.m3u8',                 # RFC1918
    'http://172.16.0.1/x.m3u8',               # RFC1918
    'http://169.254.169.254/latest/x',        # link-local metadata service
    'http://100.64.0.1/x.m3u8',               # carrier-grade NAT non-global
    'http://0.0.0.0/x.m3u8',                  # unspecified
    'http://[::1]/x.m3u8',                    # IPv6 loopback
    'http://[fe80::1%25eth0]/x.m3u8',         # IPv6 zone identifier
    'http://user:pass@127.0.0.1:8/x.m3u8',    # userinfo + loopback
    'http://127.0.0.1:badport/x.m3u8',        # invalid port (urlsplit raises ValueError)
])
def test_non_public_url_variants_rejected(url: str) -> None:
    assert _parser._is_public_http_url(url) is False


@pytest.mark.parametrize('url', [
    'https://cdn.example.com/x.m3u8?auth_key=abc',
    'http://1.1.1.1/x.m3u8',
    'https://dead.beef/x.m3u8',               # letters outside numeric prefix stay domain
])
def test_public_urls_still_accepted(url: str) -> None:
    assert _parser._is_public_http_url(url) is True


def test_duplicate_video_ids_get_unique_entry_ids() -> None:
    page = _page([
        _player(_config(), video_id='dup'),
        _player(_config(h264='https://cdn.example/other.m3u8'), video_id='dup'),
    ])
    info = parse_page(page, '200543')
    ids = [e.video_id for e in info.entries]
    assert len(ids) == 2 and len(set(ids)) == 2
    assert len(info.entries) == info.player_count


def test_description_and_tags_are_bounded() -> None:
    tags = ','.join(f'tag{i}-' + 'x' * 200 for i in range(80))
    page = _page(
        [_player(_config(), tags=tags)],
        metas={'og:description': '长描述' * 5000},
    )
    info = parse_page(page, '200543')
    entry = info.entries[0]
    assert entry.description and len(entry.description) <= 2000
    assert len(entry.tags) == 32
    assert all(len(t) <= 80 for t in entry.tags)


def test_many_ld_json_blocks_and_wide_lists_are_bounded() -> None:
    block = json.dumps({'@graph': [{'@type': 'VideoObject', 'name': f'n{i}'} for i in range(500)]})
    extra = '<script type="application/ld+json">' + block + '</script>' * 500
    page = _page([_player(_config())]).replace('</head>', extra + '</head>')
    info = parse_page(page, '200543')
    assert info.entries
