import asyncio
import json
import os
import re
import subprocess
import time
from typing import Union

import aiohttp
import yt_dlp
from pyrogram.enums import MessageEntityType
from pyrogram.types import Message
from py_yt import VideosSearch, Playlist

DOWNLOAD_DIR = "downloads"

AUDIO_EXTENSIONS = ("webm", "m4a", "mp3", "ogg")
VIDEO_EXTENSIONS = ("mp4", "mkv", "webm")

# API pool tuning
API_COOLDOWN = 60
MAX_CONSECUTIVE_FAILS = 2
CONNECT_TIMEOUT = 8
READ_TIMEOUT = 20
STAGGER_DELAY = 3

# Legacy single-API fallback
LEGACY_API_URL = os.environ.get(
    "SHRUTI_API_URL", "https://api.shrutibots.in"
).strip()
LEGACY_API_KEY = os.environ.get("SHRUTI_API_KEY", "").strip()

# yt-dlp fallback
COOKIES_FILE = os.environ.get("COOKIES_FILE", "Nand.txt")
USE_YTDLP_FALLBACK = os.environ.get(
    "USE_YTDLP_FALLBACK", "true"
).lower() == "true"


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
        if base and full.startswith(base + os.sep):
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


def time_to_seconds(time):
    stringt = str(time)
    return sum(int(x) * 60 ** i for i, x in enumerate(reversed(stringt.split(":"))))


async def _verify_audio(file_path) -> bool:
    """Check karo file mein audio stream hai ya nahi."""
    if not file_path or not os.path.isfile(file_path):
        return False
    if os.path.getsize(file_path) < 1024:
        return False

    def _probe():
        try:
            proc = subprocess.run(
                [
                    "ffprobe", "-v", "error",
                    "-select_streams", "a",
                    "-show_entries", "stream=codec_type",
                    "-of", "json",
                    file_path,
                ],
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                timeout=15,
            )
            data = json.loads(proc.stdout.decode() or "{}")
            return bool(data.get("streams"))
        except Exception:
            return False

    return await asyncio.get_event_loop().run_in_executor(None, _probe)


# =========================================================
# Shruti API Pool — staggered race
# =========================================================

class ShrutiAPI:
    def __init__(self, url: str, key: str, label: str = None):
        self.url = url.rstrip("/")
        self.key = key
        self.label = label or f"{self.url} [{key[:6]}...]"
        self.fail_count = 0
        self.cooldown_until = 0.0
        self.total_calls = 0
        self.total_ok = 0

    @property
    def available(self) -> bool:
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
        state = "ok" if self.available else f"cool({int(self.cooldown_until - time.time())}s)"
        return f"<{self.label} {state} ok={self.total_ok}/{self.total_calls}>"


class ShrutiAPIPool:
    def __init__(self):
        self.apis = []
        self._index = 0
        self._load()

    def _load(self):
        urls_raw = (os.environ.get("SHRUTI_API_URLS") or "").strip()
        keys_raw = (os.environ.get("SHRUTI_API_KEYS") or "").strip()

        urls = [u.strip() for u in urls_raw.split(",") if u.strip()] if urls_raw else []
        keys = [k.strip() for k in keys_raw.split(",") if k.strip()] if keys_raw else []

        if urls:
            for i, u in enumerate(urls):
                k = keys[i] if i < len(keys) else (keys[-1] if keys else "")
                if k:
                    label = f"{u} [key{i+1}:{k[:6]}...]"
                    self.apis.append(ShrutiAPI(u, k, label))

        if not self.apis and LEGACY_API_URL and LEGACY_API_KEY:
            self.apis.append(
                ShrutiAPI(LEGACY_API_URL, LEGACY_API_KEY, f"{LEGACY_API_URL} [legacy]")
            )

        print(f"[ShrutiAPI] Loaded {len(self.apis)} API(s): {self.apis}")

    @property
    def has_apis(self) -> bool:
        return bool(self.apis)

    def _ordered(self):
        n = len(self.apis)
        if n == 0:
            return []
        rotated = [self.apis[(self._index + i) % n] for i in range(n)]
        healthy = [a for a in rotated if a.available]
        cooled = [a for a in rotated if not a.available]
        return healthy + cooled

    def _advance(self):
        if self.apis:
            self._index = (self._index + 1) % len(self.apis)

    async def get_json(self, endpoint: str, params: dict, timeout: int = 20):
        if not self.apis:
            return None
        for api in self._ordered():
            p = dict(params)
            p["api_key"] = api.key
            url = f"{api.url}{endpoint}"
            try:
                async with aiohttp.ClientSession() as session:
                    async with session.get(
                        url,
                        params=p,
                        timeout=aiohttp.ClientTimeout(total=timeout),
                    ) as resp:
                        if resp.status == 200:
                            try:
                                data = await resp.json()
                            except Exception:
                                data = await resp.text()
                            api.mark_success()
                            self._advance()
                            return data
                        api.mark_failure()
            except (asyncio.TimeoutError, aiohttp.ClientError):
                api.mark_failure()
            except Exception:
                api.mark_failure()
        return None

    async def download_to_file(self, endpoint, params, file_path, timeout=90):
        """Staggered race — pehle 1 API, 3s baad 2nd, 6s baad 3rd..."""
        if not self.apis:
            return False, None

        async def _try_one(api):
            p = dict(params)
            p["api_key"] = api.key
            url = f"{api.url}{endpoint}"
            tmp = f"{file_path}.{api.key[:6]}.tmp"
            try:
                async with aiohttp.ClientSession() as session:
                    async with session.get(
                        url,
                        params=p,
                        timeout=aiohttp.ClientTimeout(
                            connect=CONNECT_TIMEOUT,
                            sock_read=READ_TIMEOUT,
                            total=timeout,
                        ),
                    ) as resp:
                        if resp.status != 200:
                            api.mark_failure()
                            return None
                        written = 0
                        with open(tmp, "wb") as f:
                            async for chunk in resp.content.iter_chunked(131072):
                                f.write(chunk)
                                written += len(chunk)
                        if written < 1024 or not os.path.isfile(tmp):
                            api.mark_failure()
                            try:
                                os.remove(tmp)
                            except Exception:
                                pass
                            return None
                        api.mark_success()
                        return tmp
            except (asyncio.TimeoutError, aiohttp.ClientError):
                api.mark_failure()
                try:
                    if os.path.isfile(tmp):
                        os.remove(tmp)
                except Exception:
                    pass
                return None
            except Exception:
                api.mark_failure()
                try:
                    if os.path.isfile(tmp):
                        os.remove(tmp)
                except Exception:
                    pass
                return None

        candidates = [a for a in self.apis if a.available] or list(self.apis)
        if not candidates:
            return False, None

        tasks = []
        winner = None

        try:
            for i, api in enumerate(candidates):
                if i > 0:
                    done, _pending = await asyncio.wait(
                        tasks,
                        timeout=STAGGER_DELAY,
                        return_when=asyncio.FIRST_COMPLETED,
                    )
                    for fut in done:
                        try:
                            result = fut.result()
                            if (result and os.path.isfile(result)
                                    and os.path.getsize(result) > 1024):
                                winner = result
                                break
                        except Exception:
                            pass
                    if winner:
                        break
                tasks.append(asyncio.ensure_future(_try_one(api)))

            if not winner and tasks:
                while tasks:
                    done, pending = await asyncio.wait(
                        tasks, return_when=asyncio.FIRST_COMPLETED
                    )
                    tasks = list(pending)
                    for fut in done:
                        try:
                            result = fut.result()
                            if (result and os.path.isfile(result)
                                    and os.path.getsize(result) > 1024):
                                winner = result
                                break
                        except Exception:
                            pass
                    if winner:
                        break

            self._advance()

        finally:
            for t in tasks:
                if not t.done():
                    t.cancel()
            for t in tasks:
                try:
                    if t.done() and not t.cancelled():
                        leftover = t.result()
                        if (leftover and leftover != winner
                                and os.path.isfile(leftover)):
                            os.remove(leftover)
                except Exception:
                    pass

        if not winner:
            return False, None

        try:
            if os.path.isfile(file_path):
                os.remove(file_path)
            os.replace(winner, file_path)
        except Exception:
            return False, None

        return True, None


API_POOL = ShrutiAPIPool()


# =========================================================
# yt-dlp fallback
# =========================================================

async def _download_via_ytdlp(video_id: str, audio: bool = True):
    """API fail hone pe direct yt-dlp se download."""
    if not video_id or len(video_id) < 3:
        return None

    url = f"https://www.youtube.com/watch?v={video_id}"
    ext = "mp3" if audio else "mp4"
    out_path = os.path.join(DOWNLOAD_DIR, f"{video_id}.{ext}")

    if os.path.isfile(out_path) and os.path.getsize(out_path) > 0:
        return out_path

    os.makedirs(DOWNLOAD_DIR, exist_ok=True)

    ydl_opts = {
        "quiet": True,
        "no_warnings": True,
        "noplaylist": True,
        "outtmpl": os.path.join(DOWNLOAD_DIR, f"{video_id}.%(ext)s"),
        "format": "bestaudio/best" if audio else "best[height<=480]/best",
        "retries": 3,
        "socket_timeout": 30,
        "nocheckcertificate": True,
        "prefer_ffmpeg": True,
    }

    if os.path.isfile(COOKIES_FILE):
        ydl_opts["cookiefile"] = COOKIES_FILE

    if audio:
        ydl_opts["postprocessors"] = [
            {
                "key": "FFmpegExtractAudio",
                "preferredcodec": "mp3",
                "preferredquality": "192",
            }
        ]

    def _run():
        try:
            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                ydl.download([url])
            return True
        except Exception as e:
            print(f"[yt-dlp fallback] {video_id}: {e}")
            return False

    loop = asyncio.get_event_loop()
    ok = await loop.run_in_executor(None, _run)
    if not ok:
        return None

    if os.path.isfile(out_path) and os.path.getsize(out_path) > 0:
        return out_path

    # Post-processor ke baad extension badal jata hai
    for candidate in os.listdir(DOWNLOAD_DIR):
        if candidate.startswith(video_id + "."):
            path = os.path.join(DOWNLOAD_DIR, candidate)
            if os.path.isfile(path) and os.path.getsize(path) > 0:
                return path
    return None


# =========================================================
# Download helpers
# =========================================================

async def _download_media(link: str, kind: str, timeout: int) -> str:
    video_id = link.split("v=")[-1].split("&")[0] if "v=" in link else link
    if not video_id or len(video_id) < 3:
        return None

    is_audio = kind == "audio"
    external = AUDIO_DOWNLOAD_PATH if is_audio else VIDEO_DOWNLOAD_PATH
    extensions = AUDIO_EXTENSIONS if is_audio else VIDEO_EXTENSIONS

    if external:
        found = _find_external(external, video_id, extensions)
        if found:
            return found

    os.makedirs(DOWNLOAD_DIR, exist_ok=True)
    file_path = os.path.join(
        DOWNLOAD_DIR, f"{video_id}.{'mp3' if is_audio else 'mp4'}"
    )
    if os.path.isfile(file_path) and os.path.getsize(file_path) > 0:
        return file_path

    target = file_path
    if external:
        os.makedirs(external, exist_ok=True)
        ext = "mp3" if is_audio else "mp4"
        target = os.path.join(external, f"{video_id}.{ext}")

    # Step 1: API pool try karo
    ok, _api = await API_POOL.download_to_file(
        "/download",
        {"url": video_id, "type": kind},
        target,
        timeout=timeout,
    )

    if ok:
        if external:
            found = _find_external(external, video_id, extensions)
            if found:
                return found
        if os.path.isfile(target) and os.path.getsize(target) > 0:
            # Audio verify karo
            if is_audio and not await _verify_audio(target):
                try:
                    os.remove(target)
                except Exception:
                    pass
                print(f"[API] File has no audio: {video_id}, trying yt-dlp")
                ok = False
            else:
                return target

    # Step 2: API fail ya audio nahi mila → yt-dlp fallback
    if not ok and USE_YTDLP_FALLBACK:
        print(f"[Fallback] yt-dlp for {video_id}")
        fallback = await _download_via_ytdlp(video_id, audio=is_audio)
        if fallback:
            return fallback

    return None


async def download_song(link: str) -> str:
    return await _download_media(link, "audio", 90)


async def download_video(link: str) -> str:
    return await _download_media(link, "video", 180)


# =========================================================
# Autoplay
# =========================================================

AUTOPLAY_REQUEST_TIMEOUT = 20
AUTOPLAY_MAX_RETRIES = 3
AUTOPLAY_RETRY_DELAY = 1


async def get_autoplay(
    video_id: str,
    timeout: int = AUTOPLAY_REQUEST_TIMEOUT,
    retries: int = AUTOPLAY_MAX_RETRIES,
    seed_id: str = None,
) -> list:
    video_id = video_id.split("v=")[-1].split("&")[0] if "v=" in video_id else video_id
    if not video_id or len(video_id) < 3:
        return []

    params = {"video_id": video_id}
    if seed_id and seed_id != video_id:
        params["seed_id"] = seed_id

    for attempt in range(retries):
        data = await API_POOL.get_json("/autoplay", params, timeout=timeout)
        if isinstance(data, dict):
            tracks = data.get("tracks") or []
            if tracks:
                return tracks
        if attempt < retries - 1:
            await asyncio.sleep(AUTOPLAY_RETRY_DELAY)
    return []


# =========================================================
# YouTubeAPI — same public interface
# =========================================================

class YouTubeAPI:
    def __init__(self):
        self.base = "https://www.youtube.com/watch?v="
        self.regex = r"(?:youtube\.com|youtu\.be)"
        self.status = "https://www.youtube.com/oembed?url="
        self.listbase = "https://youtube.com/playlist?list="
        self.reg = re.compile(r"\x1B(?:[@-Z\\-_]|\[[0-?]*[ -/]*[@-~])")

    async def exists(self, link: str, videoid: Union[bool, str] = None):
        if videoid:
            link = self.base + link
        return bool(re.search(self.regex, link))

    async def url(self, message_1: Message) -> Union[str, None]:
        messages = [message_1]
        if message_1.reply_to_message:
            messages.append(message_1.reply_to_message)
        for message in messages:
            if message.entities:
                for entity in message.entities:
                    if entity.type == MessageEntityType.URL:
                        text = message.text or message.caption
                        return text[entity.offset: entity.offset + entity.length]
            elif message.caption_entities:
                for entity in message.caption_entities:
                    if entity.type == MessageEntityType.TEXT_LINK:
                        return entity.url
        return None

    async def details(self, link: str, videoid: Union[bool, str] = None):
        if videoid:
            link = self.base + link
        if "&" in link:
            link = link.split("&")[0]
        results = VideosSearch(link, limit=1)
        for result in (await results.next())["result"]:
            title = result["title"]
            duration_min = result["duration"]
            thumbnail = result["thumbnails"][0]["url"].split("?")[0]
            vidid = result["id"]
            duration_sec = int(time_to_seconds(duration_min)) if duration_min else 0
        return title, duration_min, duration_sec, thumbnail, vidid

    async def title(self, link: str, videoid: Union[bool, str] = None):
        if videoid:
            link = self.base + link
        if "&" in link:
            link = link.split("&")[0]
        results = VideosSearch(link, limit=1)
        for result in (await results.next())["result"]:
            return result["title"]

    async def duration(self, link: str, videoid: Union[bool, str] = None):
        if videoid:
            link = self.base + link
        if "&" in link:
            link = link.split("&")[0]
        results = VideosSearch(link, limit=1)
        for result in (await results.next())["result"]:
            return result["duration"]

    async def thumbnail(self, link: str, videoid: Union[bool, str] = None):
        if videoid:
            link = self.base + link
        if "&" in link:
            link = link.split("&")[0]
        results = VideosSearch(link, limit=1)
        for result in (await results.next())["result"]:
            return result["thumbnails"][0]["url"].split("?")[0]

    async def video(self, link: str, videoid: Union[bool, str] = None):
        if videoid:
            link = self.base + link
        if "&" in link:
            link = link.split("&")[0]
        try:
            downloaded_file = await download_video(link)
            if downloaded_file:
                return 1, downloaded_file
            return 0, "Video download failed"
        except Exception as e:
            return 0, f"Video download error: {e}"

    async def playlist(self, link, limit, user_id, videoid: Union[bool, str] = None):
        if videoid:
            link = self.listbase + link
        if "&" in link:
            link = link.split("&")[0]
        try:
            plist = await Playlist.get(link)
        except Exception:
            return []
        videos = plist.get("videos") or []
        ids = []
        for data in videos[:limit]:
            if not data:
                continue
            vid = data.get("id")
            if not vid:
                continue
            ids.append(vid)
        return ids

    async def track(self, link: str, videoid: Union[bool, str] = None):
        if videoid:
            link = self.base + link
        if "&" in link:
            link = link.split("&")[0]
        results = VideosSearch(link, limit=1)
        for result in (await results.next())["result"]:
            title = result["title"]
            duration_min = result["duration"]
            vidid = result["id"]
            yturl = result["link"]
            thumbnail = result["thumbnails"][0]["url"].split("?")[0]
        track_details = {
            "title": title,
            "link": yturl,
            "vidid": vidid,
            "duration_min": duration_min,
            "thumb": thumbnail,
        }
        return track_details, vidid

    async def formats(self, link: str, videoid: Union[bool, str] = None):
        if videoid:
            link = self.base + link
        if "&" in link:
            link = link.split("&")[0]
        ytdl_opts = {"quiet": True}
        if os.path.isfile(COOKIES_FILE):
            ytdl_opts["cookiefile"] = COOKIES_FILE
        ydl = yt_dlp.YoutubeDL(ytdl_opts)
        with ydl:
            formats_available = []
            r = ydl.extract_info(link, download=False)
            for format in r["formats"]:
                try:
                    if "dash" not in str(format["format"]).lower():
                        formats_available.append(
                            {
                                "format": format["format"],
                                "filesize": format.get("filesize"),
                                "format_id": format["format_id"],
                                "ext": format["ext"],
                                "format_note": format["format_note"],
                                "yturl": link,
                            }
                        )
                except Exception:
                    continue
        return formats_available, link

    async def slider(self, link: str, query_type: int, videoid: Union[bool, str] = None):
        if videoid:
            link = self.base + link
        if "&" in link:
            link = link.split("&")[0]
        a = VideosSearch(link, limit=10)
        result = (await a.next()).get("result")
        title = result[query_type]["title"]
        duration_min = result[query_type]["duration"]
        vidid = result[query_type]["id"]
        thumbnail = result[query_type]["thumbnails"][0]["url"].split("?")[0]
        return title, duration_min, thumbnail, vidid

    async def download(
        self,
        link: str,
        mystic,
        video: Union[bool, str] = None,
        videoid: Union[bool, str] = None,
        songaudio: Union[bool, str] = None,
        songvideo: Union[bool, str] = None,
        format_id: Union[bool, str] = None,
        title: Union[bool, str] = None,
    ) -> str:
        if videoid:
            link = self.base + link
        try:
            if video:
                downloaded_file = await download_video(link)
            else:
                downloaded_file = await download_song(link)
            if downloaded_file:
                return downloaded_file, True
            return None, False
        except Exception:
            return None, False


YouTube = YouTubeAPI()
