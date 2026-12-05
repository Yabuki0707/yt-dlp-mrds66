"""yt-dlp extractor plugin for mrds66.com (每日大赛)."""

from __future__ import annotations

import time
import urllib.parse

from yt_dlp.extractor.common import InfoExtractor
from yt_dlp.utils import ExtractorError

from ._mrds_parser import PageParseError, VideoEntry, parse_page


class Mrds66IE(InfoExtractor):
    IE_NAME = 'mrds66'
    IE_DESC = '每日大赛 (任意镜像域名)'
    # 站点会换随机域名，不能靠域名白名单。匹配常见的文章路径，再用页面特征确认。
    _VALID_URL = r'https?://[^/]+/(?:archives|video)/(?P<id>\d{4,})(?:[/?#]|$)'

    @staticmethod
    def _is_target_page(webpage: str) -> bool:
        return (
            'data-config' in webpage
            and 'dplayer' in webpage
            and ('Mirages' in webpage or 'THEME_VERSION' in webpage)
        )

    _TESTS = [{
        'url': 'https://www.mrds66.com/archives/200543/?t=1',
        'only_matching': True,
    }]

    def _configuration_flag(self, key: str) -> bool:
        return bool(self._configuration_arg(key))

    def _chrome_impersonation(self):
        parse_targets = getattr(self._downloader, '_parse_impersonate_targets', None)
        if not parse_targets:
            return None
        try:
            target, _ = parse_targets(('chrome',))
        except Exception:
            return None
        return target

    @staticmethod
    def _cache_bust(url: str) -> str:
        parts = urllib.parse.urlsplit(url)
        query = [
            (key, value)
            for key, value in urllib.parse.parse_qsl(parts.query, keep_blank_values=True)
            if key != 't'
        ]
        query.append(('t', str(time.time_ns())))
        return urllib.parse.urlunsplit(parts._replace(query=urllib.parse.urlencode(query)))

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

    def _extract_formats(self, entry: VideoEntry) -> list[dict]:
        formats = []
        sources = (
            (entry.h264_url, 'h264', 0, 'H.264'),
            (entry.h265_url, 'h265', -1, 'HEVC'),
        )
        for url, m3u8_id, preference, note in sources:
            if not url:
                continue
            extracted = self._extract_m3u8_formats(
                url,
                entry.video_id,
                'mp4',
                entry_protocol='m3u8_native',
                m3u8_id=m3u8_id,
                fatal=False,
            )
            for fmt in extracted:
                fmt['preference'] = preference
                fmt['format_note'] = note
            formats.extend(extracted)
        return formats

    def _build_entry(self, entry: VideoEntry) -> dict:
        info = {
            'id': entry.video_id,
            'title': entry.title,
            'formats': self._extract_formats(entry),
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

    def _generic_fallback(self, url: str):
        return self._downloader.get_info_extractor('Generic').extract(url)

    def _real_extract(self, url: str):
        page_id = self._match_id(url)
        try:
            webpage = self._download_page(url, page_id)
        except ExtractorError:
            return self._generic_fallback(url)

        if not self._is_target_page(webpage):
            self.write_debug('页面不是每日大赛，交给通用提取器')
            return self._generic_fallback(url)

        entries: list[dict] = []

        for attempt in range(2):
            if attempt:
                try:
                    webpage = self._download_page(url, page_id)
                except ExtractorError:
                    break
            try:
                page = parse_page(webpage, page_id)
            except PageParseError as exc:
                raise ExtractorError(str(exc), expected=True) from exc

            entries = [self._build_entry(entry) for entry in page.entries]
            if all(entry['formats'] for entry in entries):
                break
            if attempt == 0:
                self.report_warning('视频地址可能已过期，正在重新获取页面')

        if not entries or not all(entry['formats'] for entry in entries):
            failed = ', '.join(entry['id'] for entry in entries if not entry['formats'])
            raise ExtractorError(f'未能提取到可用的视频地址: {failed}', expected=True)

        if len(entries) == 1:
            return entries[0]
        return self.playlist_result(entries, page_id, page.title)
