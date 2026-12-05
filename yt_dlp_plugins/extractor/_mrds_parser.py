"""HTML parsing for mrds66.com pages.

Kept free of yt-dlp imports so the parser can be tested in isolation.
"""

from __future__ import annotations

import json
import re
from collections import deque
from dataclasses import dataclass
from datetime import datetime
from html.parser import HTMLParser
from typing import Any, Iterator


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


class _PageCollector(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.players: list[dict[str, str]] = []
        self.json_ld_blocks: list[Any] = []
        self.meta: dict[str, str] = {}
        self.document_title = ''
        self._in_ld_json = False
        self._in_title = False
        self._script_buffer: list[str] = []
        self._title_buffer: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        attributes = {key: value or '' for key, value in attrs}
        if tag == 'div':
            classes = attributes.get('class', '').split()
            if 'dplayer' in classes and attributes.get('data-config'):
                self.players.append(attributes)
        elif tag == 'meta':
            key = attributes.get('property') or attributes.get('name')
            if key and attributes.get('content'):
                self.meta.setdefault(key, attributes['content'])
        elif tag == 'script' and attributes.get('type') == 'application/ld+json':
            self._in_ld_json = True
            self._script_buffer = []
        elif tag == 'title':
            self._in_title = True
            self._title_buffer = []

    def handle_endtag(self, tag: str) -> None:
        if tag == 'script' and self._in_ld_json:
            self._in_ld_json = False
            raw = ''.join(self._script_buffer).strip()
            if raw:
                try:
                    self.json_ld_blocks.append(json.loads(raw))
                except json.JSONDecodeError:
                    pass
            self._script_buffer = []
        elif tag == 'title' and self._in_title:
            self._in_title = False
            self.document_title = ''.join(self._title_buffer).strip()

    def handle_data(self, data: str) -> None:
        if self._in_ld_json:
            self._script_buffer.append(data)
        elif self._in_title:
            self._title_buffer.append(data)


_ISO_DURATION_RE = re.compile(
    r'^P(?:(?P<days>\d+)D)?'
    r'(?:T(?:(?P<hours>\d+)H)?(?:(?P<minutes>\d+)M)?(?:(?P<seconds>\d+(?:\.\d+)?)S)?)?$',
    re.IGNORECASE,
)
_TITLE_SUFFIX_RE = re.compile(r'\s*[-–—|]\s*每日大赛\s*$')
_SAFE_ID_RE = re.compile(r'^[A-Za-z0-9_-]{1,64}$')


def _iter_json_nodes(blocks: list[Any]) -> Iterator[dict[str, Any]]:
    queue: deque[Any] = deque(blocks)
    while queue:
        node = queue.popleft()
        if isinstance(node, dict):
            yield node
            queue.extend(value for value in node.values() if isinstance(value, (dict, list)))
        elif isinstance(node, list):
            queue.extend(node)


def _is_video_object(node: dict[str, Any]) -> bool:
    node_type = node.get('@type')
    if isinstance(node_type, str):
        return node_type == 'VideoObject'
    return isinstance(node_type, list) and 'VideoObject' in node_type


def _video_objects(blocks: list[Any]) -> list[dict[str, Any]]:
    return [node for node in _iter_json_nodes(blocks) if _is_video_object(node)]


def _iso_duration_seconds(value: Any) -> int | None:
    if not isinstance(value, str):
        return None
    match = _ISO_DURATION_RE.match(value.strip())
    if not match:
        return None
    parts = match.groupdict()
    if not any(parts.values()):
        return None
    seconds = (
        int(parts['days'] or 0) * 86400
        + int(parts['hours'] or 0) * 3600
        + int(parts['minutes'] or 0) * 60
        + float(parts['seconds'] or 0)
    )
    return int(seconds)


def _iso_datetime_timestamp(value: Any) -> int | None:
    if not isinstance(value, str):
        return None
    try:
        return int(datetime.fromisoformat(value.replace('Z', '+00:00')).timestamp())
    except ValueError:
        return None


def _first_url(value: Any) -> str | None:
    if isinstance(value, str):
        return value or None
    if isinstance(value, list):
        return next((item for item in value if isinstance(item, str) and item), None)
    return None


def _media_url(config: dict[str, Any], key: str) -> str | None:
    media = config.get(key)
    if not isinstance(media, dict):
        return None
    url = media.get('url')
    if isinstance(url, str) and url.startswith(('http://', 'https://')):
        return url
    return None


def _clean_document_title(title: str) -> str:
    return _TITLE_SUFFIX_RE.sub('', title).strip()


def _load_config(raw: str) -> dict[str, Any]:
    try:
        config = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise PageParseError(f'data-config 不是合法 JSON: {exc}') from exc
    if not isinstance(config, dict):
        raise PageParseError('data-config 不是 JSON 对象')
    return config


def _entry_video_id(player: dict[str, str], page_id: str, index: int) -> str:
    candidate = player.get('data-video_id', '')
    if _SAFE_ID_RE.match(candidate):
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
            return candidate.strip()
    if total == 1:
        return page_title or f'每日大赛视频 {index}'
    return f'{page_title or "每日大赛视频"} ({index})'


def parse_page(html_text: str, page_id: str) -> PageInfo:
    collector = _PageCollector()
    collector.feed(html_text)
    collector.close()

    if not collector.players:
        raise PageParseError('页面中没有找到视频播放器（data-config）')

    video_objects = _video_objects(collector.json_ld_blocks)
    paired = len(video_objects) == len(collector.players)
    page_title = _clean_document_title(
        collector.document_title or collector.meta.get('og:title', ''),
    )

    entries: list[VideoEntry] = []
    errors: list[str] = []
    for index, player in enumerate(collector.players, start=1):
        try:
            config = _load_config(player.get('data-config', ''))
        except PageParseError as exc:
            errors.append(str(exc))
            continue

        video_object = video_objects[index - 1] if paired else (video_objects[0] if len(collector.players) == 1 and video_objects else {})
        raw_tags = player.get('data-video_tag_name', '')
        entries.append(VideoEntry(
            video_id=_entry_video_id(player, page_id, index),
            title=_entry_title(player, video_object, page_title, index, len(collector.players)),
            h264_url=_media_url(config, 'video'),
            h265_url=_media_url(config, 'video_h265'),
            thumbnail=_first_url(video_object.get('thumbnailUrl')) or collector.meta.get('og:image'),
            duration=_iso_duration_seconds(video_object.get('duration')),
            timestamp=_iso_datetime_timestamp(video_object.get('uploadDate')),
            description=collector.meta.get('og:description') or video_object.get('description'),
            tags=tuple(tag.strip() for tag in raw_tags.split(',') if tag.strip()),
        ))

    if not entries:
        detail = f': {errors[0]}' if errors else ''
        raise PageParseError(f'所有视频配置都无法解析{detail}')

    return PageInfo(
        title=page_title,
        description=next((entry.description for entry in entries if entry.description), None),
        thumbnail=next((entry.thumbnail for entry in entries if entry.thumbnail), None),
        entries=tuple(entries),
    )
