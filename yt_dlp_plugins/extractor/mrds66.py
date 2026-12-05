"""yt-dlp extractor plugin for mrds66.com (每日大赛)."""

from __future__ import annotations

import re
import time
import urllib.parse

from yt_dlp.extractor.common import InfoExtractor
from yt_dlp.networking import Request
from yt_dlp.utils import ExtractorError

from ._mrds_parser import PageParseError, VideoEntry, parse_page

_CACHE_BUST_RE = re.compile(r'([?&])t=[^&]*')


class Mrds66IE(InfoExtractor):
    IE_NAME = 'mrds66'
    IE_DESC = '每日大赛'
    # The site rotates throwaway domains but keeps six-digit article ids.
    # Matching is deliberately narrow; anything that is not the target page is
    # handed to the extractor that would have handled it without this plugin.
    _VALID_URL = r'https?://[^/]+/(?:archives|video)/(?P<id>\d{6})(?:[/?#]|$)'

    _TESTS = [{
        'url': 'https://www.mrds66.com/archives/200543/',
        'only_matching': True,
    }, {
        'url': 'https://bean.crkgmdsbd.cc/archives/193439/',
        'only_matching': True,
    }, {
        'url': 'https://m.mrds66.com/video/162111',
        'only_matching': True,
    }]

    def _configuration_flag(self, key: str) -> bool:
        values = self._configuration_arg(key)
        if not values:
            return False
        return values[0].strip().lower() in ('', '1', 'true', 'yes', 'on')

    def _chrome_impersonation(self):
        parse_targets = getattr(self._downloader, '_parse_impersonate_targets', None)
        if not parse_targets:
            return None
        try:
            target, _ = parse_targets(('chrome',))
        except Exception as exc:
            self.write_debug(f'chrome impersonation 不可用: {exc}')
            return None
        return target

    @staticmethod
    def _cache_bust(url: str) -> str:
        stamp = str(time.time_ns())
        parts = urllib.parse.urlsplit(url)
        if _CACHE_BUST_RE.search(f'?{parts.query}'):
            query = _CACHE_BUST_RE.sub(rf'\1t={stamp}', f'?{parts.query}', count=1)[1:]
        elif parts.query:
            query = f'{parts.query}&t={stamp}'
        else:
            query = f't={stamp}'
        return urllib.parse.urlunsplit((parts.scheme, parts.netloc, parts.path, query, parts.fragment))

    @staticmethod
    def _is_target_page(webpage: str) -> bool:
        return (
            'data-config' in webpage
            and 'dplayer' in webpage
            and ('data-video_id' in webpage or 'data-media_id' in webpage)
        )

    def _download_page(self, url: str, page_id: str) -> str:
        if not self._configuration_flag('norefresh'):
            url = self._cache_bust(url)
        return self._download_webpage(
            url,
            page_id,
            note='下载页面',
            errnote='无法下载页面',
            headers={
                'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8',
                'Accept-Language': 'zh-CN,zh;q=0.9,en;q=0.8',
            },
            impersonate=self._chrome_impersonation(),
        )

    def _delegate(self, url: str):
        """Hand the URL to the extractor that would have matched without us."""
        for key, extractor in self._downloader._ies.items():
            if key in (self.ie_key(), 'Generic'):
                continue
            try:
                matched = extractor.suitable(url)
            except Exception as exc:
                self.write_debug(f'{key}.suitable 失败: {exc}')
                continue
            if matched:
                self.write_debug(f'交给 {key}')
                return self._downloader.get_info_extractor(key).extract(url)
        return self._downloader.get_info_extractor('Generic').extract(url)

    def _extract_formats(self, entry: VideoEntry, page_url: str) -> list[dict]:
        formats: list[dict] = []
        errors: list[str] = []
        impersonate = self._chrome_impersonation()
        headers = {'Referer': page_url}
        extensions = {'impersonate': impersonate} if impersonate else None

        sources = (
            (entry.h264_url, 'h264', 0, 'H.264'),
            (entry.h265_url, 'h265', -1, 'HEVC'),
        )
        for url, m3u8_id, preference, note in sources:
            if not url:
                continue
            request = Request(url, headers=headers, extensions=extensions)
            try:
                extracted = self._extract_m3u8_formats(
                    request,
                    entry.video_id,
                    'mp4',
                    entry_protocol='m3u8_native',
                    m3u8_id=m3u8_id,
                    fatal=True,
                )
            except ExtractorError as exc:
                errors.append(f'{m3u8_id}: {exc}')
                continue
            for fmt in extracted:
                if fmt.get('vcodec') != 'none':
                    fmt['preference'] = preference
                    fmt['format_note'] = note
                fmt.setdefault('http_headers', {})['Referer'] = page_url
            formats.extend(extracted)

        if not formats and errors:
            raise ExtractorError('; '.join(errors), expected=True)
        return formats

    def _build_entry(self, entry: VideoEntry, page_url: str) -> dict:
        info = {
            'id': entry.video_id,
            'title': entry.title,
            'formats': self._extract_formats(entry, page_url),
        }
        if entry.description:
            info['description'] = entry.description
        if entry.thumbnail:
            info['thumbnail'] = entry.thumbnail
        if entry.timestamp:
            info['timestamp'] = entry.timestamp
        if entry.duration:
            info['duration'] = entry.duration
        if entry.tags:
            info['tags'] = list(entry.tags)
        return info

    def _real_extract(self, url: str):
        page_id = self._match_id(url)
        try:
            webpage = self._download_page(url, page_id)
        except ExtractorError as exc:
            self.report_warning(f'无法下载页面: {exc}')
            return self._delegate(url)

        if not self._is_target_page(webpage):
            self.write_debug('页面不是每日大赛，交给其他提取器')
            return self._delegate(url)

        page = None
        entries: list[dict] = []
        last_errors: list[str] = []

        for attempt in range(2):
            if attempt:
                try:
                    webpage = self._download_page(url, page_id)
                except ExtractorError as exc:
                    last_errors.append(f'页面重新下载失败: {exc}')
                    break
            try:
                page = parse_page(webpage, page_id)
            except PageParseError as exc:
                last_errors.append(str(exc))
                if attempt == 0:
                    self.report_warning(f'页面解析失败，重试: {exc}')
                    continue
                raise ExtractorError(str(exc), expected=True) from exc

            entries = []
            for entry in page.entries:
                try:
                    entries.append(self._build_entry(entry, url))
                except ExtractorError as exc:
                    last_errors.append(f'{entry.video_id}: {exc}')

            last_errors.extend(page.errors)
            complete = (
                len(entries) == page.player_count
                and all(item['formats'] for item in entries)
            )
            if complete:
                break
            if attempt == 0:
                self.report_warning('部分视频解析失败，重新获取页面')

        if page is None:
            raise ExtractorError('无法解析页面', expected=True)

        if len(entries) != page.player_count:
            missing = page.player_count - len(entries)
            detail = '; '.join(last_errors[:3])
            raise ExtractorError(
                f'有 {missing} 个播放器解析失败' + (f': {detail}' if detail else ''),
                expected=True,
            )

        missing_formats = [item['id'] for item in entries if not item['formats']]
        if missing_formats:
            detail = f' ({last_errors[0]})' if last_errors else ''
            raise ExtractorError(
                '未能提取到可用的视频地址: ' + ', '.join(missing_formats) + detail,
                expected=True,
            )

        if len(entries) == 1:
            return entries[0]
        return self.playlist_result(entries, page_id, page.title, multi_video=True)
