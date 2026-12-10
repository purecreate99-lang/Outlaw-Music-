import asyncio
import os
import re
import time
from typing import Union
from urllib.parse import urlparse, parse_qs

import aiohttp
import yt_dlp
from pyrogram.enums import MessageEntityType
from pyrogram.types import Message

DOWNLOAD_DIR = "downloads"
AUDIO_EXTENSIONS = ("mp3", "m4a", "webm", "ogg")
VIDEO_EXTENSIONS = ("mp4", "mkv", "webm")
API_COOLDOWN = 90
MAX_CONSECUTIVE_FAILS = 2
AUTOPLAY_REQUEST_TIMEOUT = 20
AUTOPLAY_MAX_RETRIES = 3
AUTOPLAY_RETRY_DELAY = 1


def _env_dir(name: str) -> str:
    value = os.environ.get(name, "").strip()
    return os.path.abspath(os.path.expanduser(value)) if value else ""


AUDIO_DOWNLOAD_PATH = _env_dir("AUDIO_DOWNLOAD_PATH")
VIDEO_DOWNLOAD_PATH = _env_dir("VIDEO_DOWNLOAD_PATH")


def is_external_path(path) -> bool:
    if not path:
        return False
    full = os.path.abspath(str(path))
    for base in (AUDIO_DOWNLOAD_PATH, VIDEO_DOWNLOAD_PATH):
        if base and (full == base or full.startswith(base + os.sep)):
            return True
    return False


def _find_external(directory, video_id, extensions, resp=None):
    names = []
    if resp is not None:
        try:
            disposition = resp.content_disposition
            if disposition and disposition.filename:
                name = os.path.basename(disposition.filename)
                if name.startswith(video_id + "."):
                    names.append(name)
        except Exception:
            pass
    names.extend(f"{video_id}.{ext}" for ext in extensions)
    for name in names:
        path = os.path.join(directory, name)
        if os.path.isfile(path) and os.path.getsize(path) > 0:
            return path
    return None


def time_to_seconds(value):
    try:
        return sum(int(x) * 60 ** i for i, x in enumerate(reversed(str(value).split(":"))))
    except (TypeError, ValueError):
        return 0


def _video_id(value):
    value = str(value or "").strip()
    if not value:
        return ""
    if "youtu.be/" in value:
        return value.split("youtu.be/", 1)[1].split("?", 1)[0].split("&", 1)[0]
    if "youtube.com" in value:
        parsed = urlparse(value)
        if parsed.path == "/watch":
            return parse_qs(parsed.query).get("v", [""])[0]
        if "/shorts/" in parsed.path or "/embed/" in parsed.path:
            return parsed.path.split("/")[-1]
    return value.split("&", 1)[0]


def _normalise_track(item):
    if not isinstance(item, dict):
        return None
    vid = item.get("vidid") or item.get("video_id") or item.get("id")
    link = item.get("link") or item.get("url")
    if not vid and link:
        vid = _video_id(link)
    if not vid:
        return None
    duration = item.get("duration_min") or item.get("duration") or ""
    if isinstance(duration, (int, float)):
        duration_sec = int(duration)
        duration_min = f"{duration_sec // 60}:{duration_sec % 60:02d}"
    else:
        duration_min = str(duration or "")
        duration_sec = int(item.get("duration_sec") or time_to_seconds(duration_min))
    return {
        "title": item.get("title") or "YouTube Track",
        "link": link or f"https://www.youtube.com/watch?v={vid}",
        "vidid": str(vid),
        "duration_min": duration_min,
        "duration_sec": duration_sec,
        "thumb": item.get("thumbnail") or item.get("thumb") or item.get("image") or "",
        "thumbnail": item.get("thumbnail") or item.get("thumb") or item.get("image") or "",
    }


class ShrutiAPI:
    """Compatibility wrapper: internal ShrutiAPI name, RiteshAPI backend."""
    def __init__(self, url: str, key: str, label: str = None):
        self.url = url.rstrip("/")
        self.key = key
        self.label = label or f"{self.url} [configured key]"
        self.fail_count = 0
        self.cooldown_until = 0.0
        self.total_calls = 0
        self.total_ok = 0

    @property
    def available(self):
        return time.time() >= self.cooldown_until

    def mark_success(self):
        self.fail_count = 0
        self.cooldown_until = 0.0
        self.total_calls += 1
        self.total_ok += 1

    def mark_failure(self):
        self.fail_count += 1
        self.total_calls += 1
        if self.fail_count >= MAX_CONSECUTIVE_FAILS:
            self.cooldown_until = time.time() + API_COOLDOWN

    def __repr__(self):
        state = "ok" if self.available else f"cool({int(self.cooldown_until-time.time())}s)"
        return f"<{self.label} {state} ok={self.total_ok}/{self.total_calls}>"


class ShrutiAPIPool:
    def __init__(self):
        self.apis = []
        self._index = 0
        self._load()

    def _load(self):
        urls_raw = (os.environ.get("SHRUTI_API_URLS") or "").strip()
        keys_raw = (os.environ.get("SHRUTI_API_KEYS") or "").strip()
        urls = [x.strip() for x in urls_raw.split(",") if x.strip()]
        keys = [x.strip() for x in keys_raw.split(",") if x.strip()]
        if urls:
            for i, url in enumerate(urls):
                key = keys[i] if i < len(keys) else (keys[-1] if keys else "")
                if key:
                    self.apis.append(ShrutiAPI(url, key, f"{url} [key{i+1}]") )
        if not self.apis:
            url = (os.environ.get("SHRUTI_API_URL") or "https://api.riteshyt.in").strip()
            key = (os.environ.get("SHRUTI_API_KEY") or "").strip()
            if url and key:
                self.apis.append(ShrutiAPI(url, key, f"{url} [legacy config]"))
        print(f"[ShrutiAPI] Loaded {len(self.apis)} RiteshAPI backend(s): {self.apis}")

    @property
    def has_apis(self):
        return bool(self.apis)

    def _ordered(self):
        if not self.apis:
            return []
        rotated = [self.apis[(self._index+i) % len(self.apis)] for i in range(len(self.apis))]
        return [a for a in rotated if a.available] + [a for a in rotated if not a.available]

    def _advance(self):
        if self.apis:
            self._index = (self._index + 1) % len(self.apis)

    async def request_json(self, endpoint, params, timeout=25):
        for api in self._ordered():
            query = dict(params)
            query["api_key"] = api.key
            try:
                async with aiohttp.ClientSession() as session:
                    async with session.get(api.url + endpoint, params=query,
                        timeout=aiohttp.ClientTimeout(total=timeout)) as resp:
                        if resp.status != 200:
                            api.mark_failure(); continue
                        try:
                            data = await resp.json(content_type=None)
                        except Exception:
                            data = {"error": await resp.text()}
                        if isinstance(data, dict) and (data.get("error") or data.get("success") is False):
                            api.mark_failure(); continue
                        api.mark_success(); self._advance()
                        return data
            except (asyncio.TimeoutError, aiohttp.ClientError, Exception):
                api.mark_failure()
        return None

    async def get_json(self, endpoint, params, timeout=25):
        # Legacy caller compatibility. RiteshAPI has no autoplay route.
        if endpoint == "/autoplay":
            return None
        return await self.request_json(endpoint, params, timeout)

    async def download_to_file(self, endpoint, params, file_path, timeout=300):
        for api in self._ordered():
            query = dict(params)
            query["api_key"] = api.key
            try:
                os.makedirs(os.path.dirname(file_path) or ".", exist_ok=True)
                async with aiohttp.ClientSession() as session:
                    async with session.get(api.url + endpoint, params=query,
                        timeout=aiohttp.ClientTimeout(total=timeout)) as resp:
                        if resp.status != 200:
                            api.mark_failure(); continue
                        content_type = (resp.headers.get("Content-Type") or "").lower()
                        if "json" in content_type:
                            try: data = await resp.json(content_type=None)
                            except Exception: data = {}
                            api.mark_failure(); continue
                        written = 0
                        with open(file_path, "wb") as handle:
                            async for chunk in resp.content.iter_chunked(131072):
                                handle.write(chunk); written += len(chunk)
                        if not written:
                            api.mark_failure()
                            try: os.remove(file_path)
                            except OSError: pass
                            continue
                        api.mark_success(); self._advance()
                        return True, api
            except Exception:
                api.mark_failure()
                try: os.remove(file_path)
                except OSError: pass
        return False, None


API_POOL = ShrutiAPIPool()


async def _download_media(link: str, kind: str, timeout: int) -> str:
    vid = _video_id(link)
    if not vid or len(vid) < 3:
        return None
    audio = kind == "audio"
    external = AUDIO_DOWNLOAD_PATH if audio else VIDEO_DOWNLOAD_PATH
    extensions = AUDIO_EXTENSIONS if audio else VIDEO_EXTENSIONS
    if external:
        found = _find_external(external, vid, extensions)
        if found: return found
    os.makedirs(DOWNLOAD_DIR, exist_ok=True)
    target_dir = external or DOWNLOAD_DIR
    os.makedirs(target_dir, exist_ok=True)
    target = os.path.join(target_dir, f"{vid}.{'mp3' if audio else 'mp4'}")
    if os.path.isfile(target) and os.path.getsize(target) > 0:
        return target
    params = {"query": f"https://www.youtube.com/watch?v={vid}", "dl_type": kind}
    ok, _ = await API_POOL.download_to_file("/download", params, target, timeout)
    if not ok:
        return None
    if external:
        return _find_external(external, vid, extensions) or (target if os.path.isfile(target) else None)
    return target if os.path.isfile(target) and os.path.getsize(target) else None


async def download_song(link: str) -> str:
    return await _download_media(link, "audio", 300)


async def download_video(link: str) -> str:
    return await _download_media(link, "video", 600)


async def get_autoplay(video_id: str, timeout=AUTOPLAY_REQUEST_TIMEOUT,
                       retries=AUTOPLAY_MAX_RETRIES, seed_id: str = None) -> list:
    """RiteshAPI has no autoplay endpoint; find related candidates via /search."""
    vid = _video_id(video_id)
    if not vid:
        return []
    details = await API_POOL.request_json("/details", {"link": f"https://www.youtube.com/watch?v={vid}"}, timeout)
    if not isinstance(details, dict):
        return []
    title = details.get("title")
    if not title:
        return []
    for attempt in range(max(1, retries)):
        data = await API_POOL.request_json("/search", {"q": title, "limit": 10}, timeout)
        results = data.get("result", []) if isinstance(data, dict) else []
        tracks = []
        for item in results:
            track = _normalise_track(item)
            if track and track["vidid"] not in {vid, str(seed_id or "")}:
                tracks.append({"video_id": track["vidid"], "title": track["title"],
                               "duration": track["duration_sec"], "link": track["link"]})
        if tracks:
            return tracks
        if attempt < retries - 1:
            await asyncio.sleep(AUTOPLAY_RETRY_DELAY)
    return []


class YouTubeAPI:
    def __init__(self):
        self.base = "https://www.youtube.com/watch?v="
        self.regex = r"(?:youtube\.com|youtu\.be)"
        self.status = "https://www.youtube.com/oembed?url="
        self.listbase = "https://youtube.com/playlist?list="
        self.reg = re.compile(r"\x1B(?:[@-Z\\-_]|\[[0-?]*[ -/]*[@-~])")

    async def exists(self, link: str, videoid: Union[bool, str] = None):
        if videoid: link = self.base + link
        return bool(re.search(self.regex, link or ""))

    async def url(self, message_1: Message) -> Union[str, None]:
        messages = [message_1]
        if message_1.reply_to_message: messages.append(message_1.reply_to_message)
        for message in messages:
            if message.entities:
                for entity in message.entities:
                    if entity.type == MessageEntityType.URL:
                        text = message.text or message.caption or ""
                        return text[entity.offset:entity.offset + entity.length]
            if message.caption_entities:
                for entity in message.caption_entities:
                    if entity.type == MessageEntityType.TEXT_LINK: return entity.url
        return None

    async def _details(self, link):
        vid = _video_id(link)
        data = await API_POOL.request_json("/details", {"link": link if "youtube" in link or "youtu.be" in link else self.base + vid})
        if not isinstance(data, dict): return None
        # Some deployments wrap the payload in a data object.
        if isinstance(data.get("result"), dict): data = data["result"]
        if isinstance(data.get("data"), dict): data = data["data"]
        return _normalise_track(data)

    async def _search(self, query, limit=1):
        data = await API_POOL.request_json("/search", {"q": query, "limit": limit})
        if not isinstance(data, dict): return []
        results = data.get("result") or []
        if isinstance(results, dict): results = [results]
        return [t for t in (_normalise_track(x) for x in results) if t]

    async def details(self, link: str, videoid: Union[bool, str] = None):
        if videoid: link = self.base + str(link)
        item = await self._details(link)
        if not item:
            results = await self._search(link, 1)
            item = results[0] if results else None
        if not item: raise ValueError("YouTube details not found from RiteshAPI")
        return (item["title"], item["duration_min"], item["duration_sec"],
                item["thumbnail"], item["vidid"])

    async def title(self, link: str, videoid: Union[bool, str] = None):
        return (await self.details(link, videoid))[0]

    async def duration(self, link: str, videoid: Union[bool, str] = None):
        return (await self.details(link, videoid))[1]

    async def thumbnail(self, link: str, videoid: Union[bool, str] = None):
        return (await self.details(link, videoid))[3]

    async def video(self, link: str, videoid: Union[bool, str] = None):
        if videoid: link = self.base + str(link)
        try:
            path = await download_video(link)
            return (1, path) if path else (0, "Video download failed")
        except Exception as exc:
            return 0, f"Video download error: {exc}"

    async def playlist(self, link, limit, user_id, videoid: Union[bool, str] = None):
        if videoid: link = self.listbase + str(link)
        data = await API_POOL.request_json("/playlist", {"link": link, "limit": limit}, timeout=45)
        if not isinstance(data, dict): return []
        videos = data.get("videos") or []
        ids = []
        for item in videos[:limit]:
            if isinstance(item, dict):
                vid = item.get("vidid") or item.get("id") or _video_id(item.get("link") or "")
                if vid: ids.append(vid)
        return ids

    async def track(self, link: str, videoid: Union[bool, str] = None):
        if videoid: link = self.base + str(link)
        item = await self._details(link)
        if not item:
            results = await self._search(link, 1)
            item = results[0] if results else None
        if not item: raise ValueError("YouTube track not found from RiteshAPI")
        result = {"title": item["title"], "link": item["link"], "vidid": item["vidid"],
                  "duration_min": item["duration_min"], "thumb": item["thumbnail"]}
        return result, item["vidid"]

    async def formats(self, link: str, videoid: Union[bool, str] = None):
        if videoid: link = self.base + str(link)
        if "&" in link: link = link.split("&", 1)[0]
        ydl = yt_dlp.YoutubeDL({"quiet": True})
        with ydl:
            info = ydl.extract_info(link, download=False)
            formats = []
            for item in info.get("formats", []):
                try:
                    if "dash" not in str(item.get("format", "")).lower():
                        formats.append({"format": item.get("format"), "filesize": item.get("filesize"),
                            "format_id": item.get("format_id"), "ext": item.get("ext"),
                            "format_note": item.get("format_note"), "yturl": link})
                except Exception: continue
        return formats, link

    async def slider(self, link: str, query_type: int, videoid: Union[bool, str] = None):
        if videoid: link = self.base + str(link)
        results = await self._search(link, max(10, query_type + 1))
        item = results[query_type]
        return item["title"], item["duration_min"], item["thumbnail"], item["vidid"]

    async def download(self, link: str, mystic, video: Union[bool, str] = None,
                       videoid: Union[bool, str] = None, songaudio: Union[bool, str] = None,
                       songvideo: Union[bool, str] = None, format_id: Union[bool, str] = None,
                       title: Union[bool, str] = None) -> str:
        if videoid: link = self.base + str(link)
        try:
            path = await (download_video(link) if video else download_song(link))
            return (path, True) if path else (None, False)
        except Exception:
            return None, False


YouTube = YouTubeAPI()
