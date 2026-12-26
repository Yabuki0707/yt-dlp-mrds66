"""HTML parsing for mrds66 pages.

Kept free of yt-dlp imports so the parser can be tested in isolation.
Input is untrusted: sizes, node counts and metadata fields are bounded, and
media/thumbnail URLs are restricted to public HTTP(S) hosts (literal IP checks).
"""

from __future__ import annotations

import ipaddress
import json
import re
from collections import deque
from dataclasses import dataclass
from datetime import datetime
from html.parser import HTMLParser
from typing import Any, Iterator
from urllib.parse import urlsplit


class PageParseError(ValueError):
    """The page does not contain a usable video player."""


@dataclass(frozen=True)
class VideoEntry:
    video_id: str
    title: str
    h264_url: str | None
    h265_url: str | None
    thumbnail: str | None
    duration: int | None
    timestamp: int | None
    description: str | None
    tags: tuple[str, ...]


@dataclass(frozen=True)
class PageInfo:
    title: str
    description: str | None
    thumbnail: str | None
    entries: tuple[VideoEntry, ...]
    player_count: int
    errors: tuple[str, ...]


_MAX_HTML_LENGTH = 8_000_000
_MAX_JSON_LENGTH = 2_000_000
_MAX_JSON_NODES = 100_000
_MAX_LD_BLOCKS = 64
_MAX_LD_TOTAL_CHARS = 4_000_000
_MAX_PLAYERS = 64
_MAX_TITLE_LENGTH = 400
_MAX_DESCRIPTION_LENGTH = 2_000
_MAX_TAGS = 32
_MAX_TAG_LENGTH = 80


class _PageCollector(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.players: list[dict[str, str]] = []
        self.json_ld_blocks: list[Any] = []
        self.meta: dict[str, str] = {}
        self.document_title = ''
        self._in_ld_json = False
        self._in_title = False
        self._title_done = False
        self._script_buffer: list[str] = []
        self._script_chars = 0
        self._ld_blocks_seen = 0
        self._ld_total_chars = 0
        self._title_buffer: list[str] = []
        self._title_chars = 0

    def _reset_script(self) -> None:
        self._script_buffer = []
        self._script_chars = 0

    def _start_ld_json(self) -> bool:
        return (
            self._ld_blocks_seen < _MAX_LD_BLOCKS
            and self._ld_total_chars < _MAX_LD_TOTAL_CHARS
        )

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        attributes: dict[str, str] = {}
        for key, value in attrs:
            # HTML parsers keep the first occurrence of a duplicated attribute.
            attributes.setdefault(key, value or '')
        tag = tag.lower()

        if tag == 'div':
            classes = attributes.get('class', '').lower().split()
            if 'dplayer' in classes and len(self.players) <= _MAX_PLAYERS:
                self.players.append(attributes)
        elif tag == 'meta':
            key = attributes.get('property') or attributes.get('name')
            if key and attributes.get('content'):
                self.meta.setdefault(key, attributes['content'])
        elif tag == 'script':
            if self._in_ld_json:
                self._ld_blocks_seen += 1
            self._reset_script()
            content_type = attributes.get('type', '').split(';', 1)[0].strip().lower()
            self._in_ld_json = content_type == 'application/ld+json' and self._start_ld_json()
        elif tag == 'title':
            if not self._title_done:
                self._in_title = True
                self._title_buffer = []
                self._title_chars = 0

    def handle_endtag(self, tag: str) -> None:
        tag = tag.lower()
        if tag == 'script' and self._in_ld_json:
            self._in_ld_json = False
            raw = ''.join(self._script_buffer).strip()
            if raw:
                self.json_ld_blocks.append(raw)
            self._ld_blocks_seen += 1
            self._reset_script()
        elif tag == 'title' and self._in_title:
            self._in_title = False
            self._title_done = True
            self.document_title = ''.join(self._title_buffer).strip()

    def handle_data(self, data: str) -> None:
        if self._in_ld_json:
            budget = min(
                _MAX_JSON_LENGTH - self._script_chars,
                _MAX_LD_TOTAL_CHARS - self._ld_total_chars,
            )
            if budget > 0:
                piece = data[:budget]
                self._script_buffer.append(piece)
                self._script_chars += len(piece)
                self._ld_total_chars += len(piece)
        elif self._in_title:
            budget = _MAX_TITLE_LENGTH * 4 - self._title_chars
            if budget > 0:
                piece = data[:budget]
                self._title_buffer.append(piece)
                self._title_chars += len(piece)


_ISO_DURATION_RE = re.compile(
    r'P(?:(?P<days>\d{1,9})D)?'
    r'(?:T'
    r'(?:(?P<hours>\d{1,9})H)?'
    r'(?:(?P<minutes>\d{1,9})M)?'
    r'(?:(?P<seconds>\d{1,9}(?:\.\d{1,3})?)S)?'
    r')?$',
    re.IGNORECASE,
)
_TITLE_SUFFIXES = (
    ' - 每日大赛', ' – 每日大赛', ' — 每日大赛',
    ' | 每日大赛', '｜每日大赛', '|每日大赛',
)
_SAFE_ID_RE = re.compile(r'[A-Za-z0-9_-]{1,64}')
_TAG_SPLIT_RE = re.compile(r'[,，]')
_IPV4ISH_RE = re.compile(
    r'(?:0[xX][0-9A-Za-z]+|[0-9]+)'
    r'(?:\.(?:0[xX][0-9A-Za-z]+|[0-9]+)){0,3}$',
)


def _iter_json_nodes(blocks: list[Any]) -> Iterator[dict[str, Any]]:
    """Breadth-first walk with both node-count and queue-size budgets."""
    queue: deque[Any] = deque()
    block_count = 0
    total_chars = 0

    for block in blocks:
        if block_count >= _MAX_LD_BLOCKS:
            break
        if isinstance(block, str):
            total_chars += len(block)
            if total_chars > _MAX_LD_TOTAL_CHARS:
                break
            try:
                block = _safe_json_loads(block)
            except PageParseError:
                continue
            block_count += 1
        if isinstance(block, (dict, list)) and len(queue) < _MAX_JSON_NODES:
            queue.append(block)

    seen = 0
    while queue and seen < _MAX_JSON_NODES:
        node = queue.popleft()
        seen += 1
        if isinstance(node, dict):
            yield node
            for key, value in node.items():
                if key == '@context' or not isinstance(value, (dict, list)):
                    continue
                if len(queue) >= _MAX_JSON_NODES:
                    break
                queue.append(value)
        elif isinstance(node, list):
            for item in node:
                if len(queue) >= _MAX_JSON_NODES or not isinstance(item, (dict, list)):
                    if len(queue) >= _MAX_JSON_NODES:
                        break
                    continue
                queue.append(item)


def _is_video_object(node: dict[str, Any]) -> bool:
    node_type = node.get('@type')
    if isinstance(node_type, str):
        return node_type.lower().split('/')[-1] == 'videoobject'
    return isinstance(node_type, list) and any(
        isinstance(item, str) and item.lower().split('/')[-1] == 'videoobject'
        for item in node_type[:32]
    )


def _video_objects(blocks: list[Any]) -> list[dict[str, Any]]:
    result: list[dict[str, Any]] = []
    for node in _iter_json_nodes(blocks):
        if _is_video_object(node):
            result.append(node)
            if len(result) >= _MAX_PLAYERS:
                break
    return result


def _iso_duration_seconds(value: Any) -> int | None:
    if not isinstance(value, str) or len(value) > 64:
        return None
    match = _ISO_DURATION_RE.match(value.strip())
    if not match:
        return None
    parts = match.groupdict()
    if not any(parts.values()):
        return None
    try:
        seconds = (
            int(parts['days'] or 0) * 86400
            + int(parts['hours'] or 0) * 3600
            + int(parts['minutes'] or 0) * 60
            + float(parts['seconds'] or 0)
        )
    except (OverflowError, ValueError):
        return None
    if not 0 <= seconds <= 86400 * 365 * 10:
        return None
    return int(seconds)


def _iso_datetime_timestamp(value: Any) -> int | None:
    if not isinstance(value, str) or len(value) > 64:
        return None
    try:
        timestamp = int(datetime.fromisoformat(value.replace('Z', '+00:00')).timestamp())
    except (ValueError, OverflowError, OSError):
        return None
    if not 0 <= timestamp <= 4102444800:  # 2100-01-01
        return None
    return timestamp


def _safe_json_loads(raw: str) -> Any:
    if len(raw) > _MAX_JSON_LENGTH:
        raise PageParseError('JSON 过大')
    try:
        return json.loads(raw)
    except (ValueError, RecursionError) as exc:
        raise PageParseError(f'JSON 解析失败: {exc}') from exc


def _parse_ipv4_part(part: str) -> int | None:
    if not part:
        return None
    if part.lower().startswith('0x'):
        digits = part[2:]
        if not digits or any(c not in '0123456789abcdefABCDEF' for c in digits):
            return None
        value = int(digits, 16)
        return value if value <= 0xFFFFFFFF else None
    if len(part) > 1 and part[0] == '0':
        if any(c not in '01234567' for c in part):
            return None
        value = int(part, 8)
        return value if value <= 0xFFFFFFFF else None
    if not part.isascii() or not part.isdigit():
        return None
    value = int(part, 10)
    return value if value <= 0xFFFFFFFF else None


def _ipv4_from_int_parts(host: str) -> int | None:
    parts = host.split('.')
    values = [_parse_ipv4_part(p) for p in parts]
    if any(v is None for v in values):
        return -1  # Sentinel: looked like an IP literal but malformed.
    nums = [int(v) for v in values]
    count = len(nums)
    if count == 1:
        value = nums[0]
    elif count == 2:
        if nums[0] > 255 or nums[1] > 0xFFFFFF:
            return -1
        value = (nums[0] << 24) | nums[1]
    elif count == 3:
        if nums[0] > 255 or nums[1] > 255 or nums[2] > 0xFFFF:
            return -1
        value = (nums[0] << 24) | (nums[1] << 16) | nums[2]
    elif count == 4:
        if any(n > 255 for n in nums):
            return -1
        value = (nums[0] << 24) | (nums[1] << 16) | (nums[2] << 8) | nums[3]
    else:
        return -1
    return value


def _first_url(value: Any) -> str | None:
    if isinstance(value, str):
        return value if _is_public_http_url(value) else None
    if isinstance(value, list):
        for item in value[:16]:
            if isinstance(item, str) and _is_public_http_url(item):
                return item
    return None


def _is_public_http_url(url: Any) -> bool:
    """Allow HTTP(S) URLs whose host is not a localhost/private literal IP.

    Handles IPv4 shorthand, decimal, octal and hex forms as well as
    IPv4-mapped IPv6. This is a host-literal filter for parsed metadata; DNS
    resolution and HTTP redirects are outside its scope.
    """
    if not isinstance(url, str) or not url or len(url) > 2048:
        return False
    if any(ord(char) < 32 or ord(char) == 127 for char in url):
        return False
    try:
        parts = urlsplit(url)
        host = parts.hostname
    except ValueError:
        return False
    if parts.scheme not in ('http', 'https') or not host:
        return False
    host = host.rstrip('.').lower()
    if not host or '%' in host:
        return False
    if host == 'localhost' or host == 'local' or host.endswith('.local'):
        return False

    try:
        address: ipaddress.IPv4Address | ipaddress.IPv6Address | None
        if ':' in host:
            address = ipaddress.ip_address(host)
            if isinstance(address, ipaddress.IPv6Address) and address.ipv4_mapped is not None:
                address = address.ipv4_mapped
        elif _IPV4ISH_RE.fullmatch(host):
            packed = _ipv4_from_int_parts(host)
            if packed is None or packed < 0:
                return False
            address = ipaddress.IPv4Address(packed)
        else:
            address = None
    except ValueError:
        return False

    return True if address is None else bool(address.is_global)


def _media_url(config: dict[str, Any], key: str) -> str | None:
    media = config.get(key)
    if not isinstance(media, dict):
        return None
    url = media.get('url')
    return url if _is_public_http_url(url) else None


def _clean_document_title(title: str) -> str:
    title = (title or '').strip()
    for suffix in _TITLE_SUFFIXES:
        if title.endswith(suffix):
            title = title[:-len(suffix)]
            break
    return title.rstrip('-–—|｜ \t')[: _MAX_TITLE_LENGTH].strip()


def _load_config(raw: str) -> dict[str, Any]:
    config = _safe_json_loads(raw)
    if not isinstance(config, dict):
        raise PageParseError('data-config 不是 JSON 对象')
    return config


def _entry_video_id(player: dict[str, str], page_id: str, index: int) -> str:
    candidate = player.get('data-video_id', '')
    if _SAFE_ID_RE.fullmatch(candidate):
        return candidate
    return f'{page_id}-{index}'


def _unique_video_id(candidate: str, used: set[str]) -> str:
    if candidate not in used:
        used.add(candidate)
        return candidate
    serial = 2
    while True:
        alt = f'{candidate[:56]}-{serial}'
        if alt not in used:
            used.add(alt)
            return alt
        serial += 1


def _entry_title(
    player: dict[str, str],
    video_object: dict[str, Any],
    page_title: str,
    index: int,
    total: int,
) -> str:
    for candidate in (video_object.get('name'), player.get('data-video_title')):
        if isinstance(candidate, str) and candidate.strip():
            return candidate.strip()[:_MAX_TITLE_LENGTH]
    if total == 1:
        return page_title or f'每日大赛视频 {index}'
    return f'{page_title or "每日大赛视频"} ({index})'


def _entry_description(video_object: dict[str, Any], meta: dict[str, str]) -> str | None:
    for candidate in (meta.get('og:description'), video_object.get('description')):
        if isinstance(candidate, str) and candidate.strip():
            return candidate.strip()[:_MAX_DESCRIPTION_LENGTH]
    return None


def _entry_tags(raw_tags: str) -> tuple[str, ...]:
    if not raw_tags:
        return ()
    tags: list[str] = []
    for piece in _TAG_SPLIT_RE.split(raw_tags):
        tag = piece.strip()
        if tag:
            tags.append(tag[:_MAX_TAG_LENGTH])
            if len(tags) >= _MAX_TAGS:
                break
    return tuple(tags)


def _metadata_for_player(
    player: dict[str, str],
    video_objects: list[dict[str, Any]],
    total: int,
) -> dict[str, Any]:
    if total != 1 or not video_objects:
        # Multiple players: page-level JSON-LD cannot be matched reliably.
        return {}
    player_title = player.get('data-video_title', '').strip()
    for video_object in video_objects:
        name = video_object.get('name')
        if isinstance(name, str) and player_title and name.strip() == player_title:
            return video_object
    return video_objects[0]


def parse_page(html_text: str, page_id: str) -> PageInfo:
    collector = _PageCollector()
    collector.feed(html_text[:_MAX_HTML_LENGTH])
    collector.close()

    if not collector.players:
        raise PageParseError('页面中没有找到视频播放器（data-config）')

    if len(collector.players) > _MAX_PLAYERS:
        raise PageParseError(f'播放器数量超过上限（{_MAX_PLAYERS}）')

    video_objects = _video_objects(collector.json_ld_blocks)
    page_title = _clean_document_title(
        collector.document_title or collector.meta.get('og:title', ''),
    )

    entries: list[VideoEntry] = []
    errors: list[str] = []
    used_ids: set[str] = set()
    for index, player in enumerate(collector.players, start=1):
        try:
            config = _load_config(player.get('data-config', ''))
        except PageParseError as exc:
            errors.append(f'播放器 {index}: {exc}')
            continue

        video_object = _metadata_for_player(player, video_objects, len(collector.players))
        raw_id = _entry_video_id(player, page_id, index)
        entries.append(VideoEntry(
            video_id=_unique_video_id(raw_id, used_ids),
            title=_entry_title(player, video_object, page_title, index, len(collector.players)),
            h264_url=_media_url(config, 'video'),
            h265_url=_media_url(config, 'video_h265'),
            thumbnail=_first_url(video_object.get('thumbnailUrl')) or _first_url(collector.meta.get('og:image')),
            duration=_iso_duration_seconds(video_object.get('duration')),
            timestamp=_iso_datetime_timestamp(video_object.get('uploadDate')),
            description=_entry_description(video_object, collector.meta),
            tags=_entry_tags(player.get('data-video_tag_name', '')),
        ))

    if not entries:
        detail = f': {errors[0]}' if errors else ''
        raise PageParseError(f'所有视频配置都无法解析{detail}')

    return PageInfo(
        title=page_title,
        description=next((entry.description for entry in entries if entry.description), None),
        thumbnail=next((entry.thumbnail for entry in entries if entry.thumbnail), None),
        entries=tuple(entries),
        player_count=len(collector.players),
        errors=tuple(errors),
    )
