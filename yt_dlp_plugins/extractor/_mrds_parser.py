"""HTML parsing for mrds66 pages.

Kept free of yt-dlp imports so the parser can be tested in isolation.
Input is untrusted: every field is bounded and every conversion is guarded.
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
        self._title_buffer: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        attributes: dict[str, str] = {}
        for key, value in attrs:
            # HTML parsers keep the first occurrence of a duplicated attribute.
            attributes.setdefault(key, value or '')
        tag = tag.lower()

        if tag == 'div':
            classes = attributes.get('class', '').lower().split()
            if 'dplayer' in classes:
                self.players.append(attributes)
        elif tag == 'meta':
            key = attributes.get('property') or attributes.get('name')
            if key and attributes.get('content'):
                self.meta.setdefault(key, attributes['content'])
        elif tag == 'script':
            if self._in_ld_json:
                # Unclosed previous script: drop its partial buffer.
                self._script_buffer = []
            content_type = attributes.get('type', '').split(';', 1)[0].strip().lower()
            self._in_ld_json = content_type == 'application/ld+json'
            self._script_buffer = []
        elif tag == 'title':
            if not self._title_done:
                self._in_title = True
                self._title_buffer = []

    def handle_endtag(self, tag: str) -> None:
        tag = tag.lower()
        if tag == 'script' and self._in_ld_json:
            self._in_ld_json = False
            raw = ''.join(self._script_buffer).strip()
            if raw:
                self.json_ld_blocks.append(raw)
            self._script_buffer = []
        elif tag == 'title' and self._in_title:
            self._in_title = False
            self._title_done = True
            self.document_title = ''.join(self._title_buffer).strip()

    def handle_data(self, data: str) -> None:
        if self._in_ld_json:
            self._script_buffer.append(data)
        elif self._in_title:
            self._title_buffer.append(data)


_MAX_JSON_LENGTH = 2_000_000
_MAX_JSON_NODES = 100_000
_MAX_PLAYERS = 64
_MAX_TITLE_LENGTH = 400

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
_CACHE_BUST_RE = re.compile(r'([?&])t=[^&]*')


def _iter_json_nodes(blocks: list[Any]) -> Iterator[dict[str, Any]]:
    queue: deque[Any] = deque()
    for block in blocks:
        if isinstance(block, str):
            try:
                block = _safe_json_loads(block)
            except PageParseError:
                continue
        if isinstance(block, (dict, list)):
            queue.append(block)

    seen = 0
    while queue and seen < _MAX_JSON_NODES:
        node = queue.popleft()
        seen += 1
        if isinstance(node, dict):
            yield node
            for key, value in node.items():
                if key == '@context':
                    continue
                if isinstance(value, (dict, list)):
                    queue.append(value)
        elif isinstance(node, list):
            queue.extend(node)


def _is_video_object(node: dict[str, Any]) -> bool:
    node_type = node.get('@type')
    if isinstance(node_type, str):
        return node_type.lower().split('/')[-1] == 'videoobject'
    return isinstance(node_type, list) and any(
        isinstance(item, str) and item.lower().split('/')[-1] == 'videoobject'
        for item in node_type
    )


def _video_objects(blocks: list[Any]) -> list[dict[str, Any]]:
    return [node for node in _iter_json_nodes(blocks) if _is_video_object(node)]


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


def _first_url(value: Any) -> str | None:
    if isinstance(value, str):
        return value if _is_public_http_url(value) else None
    if isinstance(value, list):
        for item in value:
            if isinstance(item, str) and _is_public_http_url(item):
                return item
    return None


def _is_public_http_url(url: Any) -> bool:
    if not isinstance(url, str) or not url or len(url) > 2048:
        return False
    if any(char in url for char in '\r\n\x00'):
        return False
    try:
        parts = urlsplit(url)
    except ValueError:
        return False
    if parts.scheme not in ('http', 'https') or not parts.hostname:
        return False
    host = parts.hostname.lower()
    if host == 'localhost' or host.endswith('.local'):
        return False
    try:
        address = ipaddress.ip_address(host)
    except ValueError:
        return True
    return address.is_global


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
    try:
        config = _safe_json_loads(raw)
    except PageParseError:
        raise
    if not isinstance(config, dict):
        raise PageParseError('data-config 不是 JSON 对象')
    return config


def _entry_video_id(player: dict[str, str], page_id: str, index: int) -> str:
    candidate = player.get('data-video_id', '')
    if _SAFE_ID_RE.fullmatch(candidate):
        return candidate
    return f'{page_id}-{index}'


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
            return candidate.strip()
    return None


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
    collector.feed(html_text)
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
    for index, player in enumerate(collector.players, start=1):
        try:
            config = _load_config(player.get('data-config', ''))
        except PageParseError as exc:
            errors.append(f'播放器 {index}: {exc}')
            continue

        video_object = _metadata_for_player(player, video_objects, len(collector.players))
        raw_tags = player.get('data-video_tag_name', '')
        entries.append(VideoEntry(
            video_id=_entry_video_id(player, page_id, index),
            title=_entry_title(player, video_object, page_title, index, len(collector.players)),
            h264_url=_media_url(config, 'video'),
            h265_url=_media_url(config, 'video_h265'),
            thumbnail=_first_url(video_object.get('thumbnailUrl')) or _first_url(collector.meta.get('og:image')),
            duration=_iso_duration_seconds(video_object.get('duration')),
            timestamp=_iso_datetime_timestamp(video_object.get('uploadDate')),
            description=_entry_description(video_object, collector.meta),
            tags=tuple(tag.strip() for tag in _TAG_SPLIT_RE.split(raw_tags) if tag.strip()),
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
