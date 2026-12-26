"""yt-dlp extractor plugin for mrds66.com (每日大赛)."""

from __future__ import annotations

import hashlib
import re
import time
import urllib.parse

from yt_dlp.extractor.common import InfoExtractor
from yt_dlp.networking import Request
from yt_dlp.utils import ExtractorError

from ._mrds_parser import PageParseError, VideoEntry, parse_page

_CACHE_BUST_RE = re.compile(r'([?&])t=[^&]*')
_POW_CHALLENGE_RE = re.compile(r'\bvar\s+c\s*=\s*["\']([0-9a-fA-F]{8,64})["\']')
_POW_COOKIE_NAME = 'mdv'


class Mrds66IE(InfoExtractor):
    IE_NAME = 'mrds66'
    IE_DESC = '每日大赛'
    # The site rotates throwaway domains but keeps six-digit article ids.
    # Candidate URLs are verified by page fingerprint; non-target pages are
    # handed to the extractor that would have handled them without this plugin.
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

    def _impersonate_spec(self):
        """Respect a user-supplied --impersonate target, else request Chrome."""
        return self.get_param('impersonate') or 'chrome'

    def _chrome_impersonation(self):
        """Return a resolved ImpersonateTarget (or None when unavailable)."""
        spec = self._impersonate_spec()
        if not isinstance(spec, str):
            return spec
        parse_targets = getattr(self._downloader, '_parse_impersonate_targets', None)
        if not parse_targets:
            return None
        try:
            target, _ = parse_targets((spec,))
        except Exception as exc:
            self.write_debug(f'impersonation target {spec!r} unavailable: {exc}')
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
        lowered = webpage.lower()
        return (
            'data-config' in lowered
            and 'dplayer' in lowered
            and ('data-video_id' in lowered or 'data-media_id' in lowered)
        )

    @staticmethod
    def _pow_challenge_token(webpage: str) -> str | None:
        """Recognise the site's JS SHA-256 PoW interstitial and extract its seed."""
        if not webpage or 'mdv=' not in webpage or 'sha256' not in webpage or 'reload(' not in webpage:
            return None
        if 'data-config' in webpage and 'dplayer' in webpage.lower():
            return None
        m = _POW_CHALLENGE_RE.search(webpage)
        return m.group(1) if m else None

    @staticmethod
    def _solve_pow_token(challenge: str) -> str:
        """Solve sha256(challenge + ':' + n) starting with hex '000' (12 zero bits)."""
        prefix = challenge.encode('ascii') + b':'
        sha256 = hashlib.sha256
        started = time.monotonic()
        max_iters = 5_000_000
        for n in range(max_iters):
            digest = sha256(prefix + str(n).encode('ascii')).digest()
            if digest[0] == 0 and digest[1] == 0 and digest[2] < 16:
                return str(n)
            if n and n % 16384 == 0 and (time.monotonic() - started) > 12:
                break
        raise ExtractorError('PoW 验证值计算超出时间/迭代上限', expected=True)

    def _fetch_page(self, url: str, page_id: str, headers: dict) -> tuple[int, str]:
        """Fetch HTML, allowing 403/429/503 bodies so PoW challenges can be read."""
        spec = self._impersonate_spec()
        impersonate_kwarg = spec if isinstance(spec, str) else None
        require_imp = self._configuration_flag('requireimpersonate')
        try:
            content, urlh = self._download_webpage_handle(
                url,
                page_id,
                note='下载页面',
                errnote='无法下载页面',
                fatal=True,
                expected_status=lambda status: status in (403, 429, 503),
                headers=headers,
                impersonate=impersonate_kwarg,
                require_impersonation=require_imp,
            )
        except ExtractorError as exc:
            message = str(exc)
            curl_tls_local_issue = any(k in message for k in ('curl: (77)', 'CAfile', 'trust anchors'))
            if not impersonate_kwarg or require_imp or not curl_tls_local_issue:
                raise
            self.report_warning(
                '浏览器 TLS 模拟因本地证书路径读取失败（常见于非英文路径下的 curl_cffi），已回退默认请求方式'
            )
            content, urlh = self._download_webpage_handle(
                url,
                page_id,
                note='回退默认方式下载页面',
                errnote='无法下载页面',
                fatal=True,
                expected_status=lambda status: status in (403, 429, 503),
                headers=headers,
                impersonate=None,
                require_impersonation=False,
            )
        status = getattr(urlh, 'status', None)
        if status is None:
            try:
                status = urlh.getcode()
            except Exception:
                status = 200
        return int(status or 200), content

    def _download_page(self, url: str, page_id: str) -> str:
        fetch_url = url if self._configuration_flag('norefresh') else self._cache_bust(url)
        headers = {
            'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8',
            'Accept-Language': 'zh-CN,zh;q=0.9,en;q=0.8',
        }
        known_cookie = getattr(self, '_pow_cookie', None)
        if known_cookie:
            headers['Cookie'] = known_cookie

        last_status = 200
        try:
            last_status, webpage = self._fetch_page(fetch_url, page_id, headers)
            for attempt in range(2):
                challenge = self._pow_challenge_token(webpage)
                if not challenge:
                    break
                nonce = self._solve_pow_token(challenge)
                cookie = f'{_POW_COOKIE_NAME}={nonce}'
                self._pow_cookie = cookie
                headers['Cookie'] = cookie
                if attempt == 0:
                    self.to_screen(f'{page_id}: 检测到站点 PoW 反爬验证，已本地解出并自动重试')
                else:
                    self.report_warning('第一次 PoW Cookie 未被接受，使用新挑战重试一次')
                last_status, webpage = self._fetch_page(fetch_url, page_id, headers)
        except ExtractorError as exc:
            raise ExtractorError(
                f'页面下载失败（目标站可能暂时不可用、换域名或拦截当前网络）: {exc}',
                expected=True,
                video_id=page_id,
            ) from exc

        if self._pow_challenge_token(webpage):
            raise ExtractorError(
                '目标站 PoW 验证仍未放行（可能触发了验证频率限制，请稍后重试或更换网络节点）',
                expected=True,
                video_id=page_id,
            )
        if last_status >= 400 and not self._is_target_page(webpage):
            raise ExtractorError(
                f'页面返回 HTTP {last_status}（目标站可能拦截当前网络、链接失效或域名轮换）',
                expected=True,
                video_id=page_id,
            )
        return webpage

    def _delegate(self, url: str):
        """Hand a non-target page to the extractor that would have matched."""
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

    @staticmethod
    def _normalize_formats(extracted: list[dict], base_id: str, preference: int, note: str, page_url: str, impersonate) -> list[dict]:
        """Give streams clean, unique format_ids so `-f h264` / `-f h265` work."""
        used: set[str] = set()
        normalized: list[dict] = []
        for index, fmt in enumerate(extracted):
            candidate = base_id if index == 0 else f'{base_id}-{index}'
            serial = 2
            while candidate in used:
                candidate = f'{base_id}-{index}-{serial}'
                serial += 1
            used.add(candidate)
            fmt['format_id'] = candidate
            if fmt.get('vcodec') != 'none':
                fmt['preference'] = preference
            note_parts = [p for p in (fmt.get('format_note'), note) if p and str(p).strip()]
            fmt['format_note'] = ' / '.join(dict.fromkeys(str(p).strip() for p in note_parts)) or note
            fmt.setdefault('http_headers', {})['Referer'] = page_url
            if impersonate is not None:
                fmt['impersonate'] = impersonate
            normalized.append(fmt)
        return normalized

    def _extract_formats(self, entry: VideoEntry, page_url: str) -> list[dict]:
        formats: list[dict] = []
        errors: list[str] = []
        impersonate = self._chrome_impersonation()
        if impersonate is None:
            self.report_warning(
                '当前 yt-dlp 环境未提供可用的浏览器 TLS impersonation（可安装 curl_cffi 或升级 yt-dlp），部分站点可能返回 403',
                only_once=True,
            )
        headers = {'Referer': page_url}
        use_impersonate = impersonate

        sources = (
            (entry.h264_url, 'h264', 0, 'H.264'),
            (entry.h265_url, 'h265', -1, 'HEVC'),
        )
        for url, m3u8_id, preference, note in sources:
            if not url:
                continue
            extensions = {'impersonate': use_impersonate} if use_impersonate else None
            try:
                extracted = self._extract_m3u8_formats(
                    Request(url, headers=headers, extensions=extensions),
                    entry.video_id,
                    'mp4',
                    entry_protocol='m3u8_native',
                    m3u8_id=m3u8_id,
                    fatal=True,
                )
            except ExtractorError as exc:
                msg = str(exc)
                is_ca_path_issue = any(k in msg for k in ('curl: (77)', 'CAfile', 'trust anchors'))
                if use_impersonate is not None and is_ca_path_issue and not self._configuration_flag('requireimpersonate'):
                    use_impersonate = None
                    self.report_warning('m3u8 请求因 curl_cffi 本地证书路径读取失败，已回退默认 TLS 方式')
                    try:
                        extracted = self._extract_m3u8_formats(
                            Request(url, headers=headers),
                            entry.video_id,
                            'mp4',
                            entry_protocol='m3u8_native',
                            m3u8_id=m3u8_id,
                            fatal=True,
                        )
                    except ExtractorError as retry_exc:
                        errors.append(f'{m3u8_id}: {retry_exc}')
                        continue
                else:
                    errors.append(f'{m3u8_id}: {exc}')
                    continue
            formats.extend(self._normalize_formats(
                extracted, m3u8_id, preference, note, page_url, use_impersonate,
            ))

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
        # Page download failures raise ExtractorError directly (no second Generic request).
        webpage = self._download_page(url, page_id)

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
                    raise ExtractorError(
                        f'重试重新下载页面失败: {exc}', expected=True, video_id=page_id,
                    ) from exc

            try:
                page = parse_page(webpage, page_id)
            except PageParseError as exc:
                if attempt == 0:
                    self.report_warning(f'页面解析失败，重试: {exc}')
                    continue
                raise ExtractorError(str(exc), expected=True) from exc

            entries = []
            attempt_errors: list[str] = []
            for entry in page.entries:
                try:
                    entries.append(self._build_entry(entry, url))
                except ExtractorError as exc:
                    attempt_errors.append(f'{entry.video_id}: {exc}')

            last_errors = [*attempt_errors, *page.errors]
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
