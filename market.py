"""Everything that isn't the window: reading the site, downloading, and setting the wallpaper."""
import html, json, os, re, subprocess, tempfile, urllib.parse, urllib.request
from pathlib import Path

SITE = "https://motionbgs.com"
PLUGIN = "luisbocanegra.smart.video.wallpaper.reborn"
LIBRARY = Path.home() / ".local/share/wallpapers/videos"
STATE = Path(os.environ.get("XDG_STATE_HOME") or Path.home() / ".local/state") / "wallpaper-market"
VIDEO_TYPES = {".mp4", ".webm", ".mkv", ".mov", ".gif"}
MAX_BYTES = 1_500_000_000
AGENT = "Mozilla/5.0 (X11; Linux x86_64)"
CATEGORIES = [("Newest", ""), ("4K", "4k"), ("Black & white", "tag:black-and-white"), ("Dark", "tag:dark"), ("Anime", "tag:anime"),
              ("Games", "tag:games"), ("Cars", "tag:car"), ("Nature", "tag:nature"), ("Space", "tag:space"), ("Cyberpunk", "tag:cyberpunk"),
              ("Rain", "tag:rain"), ("Fantasy", "tag:fantasy"), ("Horror", "tag:horror"), ("Technology", "tag:technology")]


def fetch(url, timeout=20):
    if not url.startswith(SITE + "/"):
        raise ValueError("not a wallpaper site address")
    res = urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": AGENT}), timeout=timeout)
    if not res.geturl().startswith(SITE + "/"):
        raise ValueError("the site sent us somewhere else")
    return res


def list_url(path="", query="", page=1):
    if query:
        return f"{SITE}/search?" + urllib.parse.urlencode({"q": query, **({"page": page} if page > 1 else {})})
    return f"{SITE}/{path + '/' if path else ''}{f'{page}/' if page > 1 else ''}"


def parse_list(text):
    """Cards on a list page, and the address of the next page if there is one."""
    cards, seen = [], set()
    for _, href, body in re.findall(r'<a title="([^"]*)" href=["\']?(/[a-z0-9-]+)["\']?[^>]*>(.*?)</a>', text, re.S):
        img = re.search(r'src=["\']?(/i/c/364x205/media/(\d+)/([\w.%-]+?)(?:\.\d+x\d+)?\.(?:jpg|jpeg|png|webp))', body)
        title = re.search(r"<span class=[\"']?ttl[\"']?>(.*?)</span>", body, re.S)
        if not img or href in seen:
            continue
        seen.add(href)
        cards.append({"id": img[2], "slug": href[1:], "page": SITE + href,
                      "title": html.unescape(re.sub("<[^>]+>", "", title[1])).strip() if title else href[1:].replace("-", " ").title(),
                      "thumb": SITE + img[1], "preview": f"{SITE}/media/{img[2]}/{img[3]}.960x540.mp4", "is4k": "4K" in body.rsplit("</figure>", 1)[-1]})
    nxt = re.search(r'<link href=["\']?(https://motionbgs\.com/[^"\' >]+)["\']? rel=["\']?next', text)
    if nxt:
        return cards, html.unescape(nxt[1])
    # the front page has more pages but does not announce them
    return cards, SITE + "/2/" if cards and re.search(r'href=["\']?/2/', text) and "canonical" in text and re.search(r"<link href=[\"']?https://motionbgs\.com/?[\"']? rel=[\"']?canonical", text) else ""


def parse_details(text):
    """Download choices on a wallpaper's own page: [{quality, size, url}]."""
    out = []
    for q, num in dict.fromkeys(re.findall(r'href=["\']?/dl/(hd|4k)/(\d+)', text)):
        near = text[text.index(f"/dl/{q}/{num}"):][:1600]
        size = re.search(r"\(([\d.]+ ?[MG]b)\)", near, re.I)
        out.append({"quality": q.upper(), "size": size[1].upper().replace("MB", " MB").replace("  ", " ") if size else "", "url": f"{SITE}/dl/{q}/{num}/"})
    return sorted(out, key=lambda d: d["quality"] != "4K")


def download(url, slug, quality, progress=lambda f: None, folder=None, cancelled=lambda: False):
    folder = Path(folder or LIBRARY)
    folder.mkdir(parents=True, exist_ok=True)
    name = re.sub(r"[^a-z0-9-]+", "-", slug.lower()).strip("-") or "wallpaper"
    target = folder / f"{name}-{quality.lower()}.mp4"
    if target.exists():
        return target
    with fetch(url, 30) as res:
        if not (res.headers.get("Content-Type") or "").startswith("video/"):
            raise ValueError("the site did not send a video")
        total, got = int(res.headers.get("Content-Length") or 0), 0
        fd, part = tempfile.mkstemp(dir=folder, prefix=".", suffix=".part")
        try:
            with os.fdopen(fd, "wb") as f:
                while chunk := res.read(262144):
                    if cancelled():
                        raise InterruptedError("cancelled")
                    got += len(chunk)
                    if got > MAX_BYTES:
                        raise ValueError("that file is too big")
                    f.write(chunk)
                    progress(got / total if total else 0)
            if total and got != total:
                raise ValueError("the download stopped early")
            os.chmod(part, 0o644)
            os.replace(part, target)
        finally:
            if os.path.exists(part):
                os.unlink(part)
    return target


def library(folder=None):
    folder = Path(folder or LIBRARY)
    files = [f for f in folder.iterdir() if f.suffix.lower() in VIDEO_TYPES and not f.name.startswith(".")] if folder.is_dir() else []
    return sorted(files, key=lambda f: -f.stat().st_mtime)


def plasma(script):
    env = {k: v for k, v in os.environ.items() if not k.startswith(("LD_LIBRARY", "QT_PLUGIN", "QML"))}
    r = subprocess.run(["qdbus", "org.kde.plasmashell", "/PlasmaShell", "org.kde.PlasmaShell.evaluateScript", script],
                       capture_output=True, text=True, timeout=15, env=env)
    if r.returncode or "Error" in r.stdout:
        raise RuntimeError((r.stderr or r.stdout).strip() or "Plasma did not answer")
    return r.stdout.strip()


GROUP = f'["Wallpaper", "{PLUGIN}", "General"]'


def current():
    out = plasma(f'''var r = []; for (var d of desktops()) if (d.screen >= 0) {{ d.currentConfigGroup = {GROUP};
        r.push({{plugin: d.wallpaperPlugin, urls: d.readConfig("VideoUrls", "")}}); }} print(JSON.stringify(r));''')
    return json.loads(out or "[]")


def current_file():
    try:
        for d in current():
            if d["plugin"] == PLUGIN:
                return next((urllib.parse.unquote(v["filename"].removeprefix("file://")) for v in json.loads(d["urls"]) if v.get("enabled", True)), "")
    except Exception:
        pass
    return ""


def installed():
    data = [Path.home() / ".local/share", *map(Path, (os.environ.get("XDG_DATA_DIRS") or "/run/current-system/sw/share").split(":"))]
    return any((d / "plasma/wallpapers" / PLUGIN).is_dir() for d in data)


def set_wallpaper(file):
    """Point the plugin at one video on every screen. Its other settings (blur, pausing, volume) stay as they are."""
    file = Path(file).resolve()
    if not file.is_file() or file.suffix.lower() not in VIDEO_TYPES:
        raise ValueError("that video is not there any more")
    if not installed():
        raise RuntimeError("Smart Video Wallpaper Reborn is not installed")
    STATE.mkdir(parents=True, exist_ok=True)
    (STATE / "previous.json").write_text(json.dumps(current()))
    uri = file.as_uri()
    urls = json.dumps([{"filename": uri, "enabled": True, "duration": 0, "customDuration": 0, "playbackRate": 0,
                        "alternativePlaybackRate": 0, "loop": True, "dayNightPhase": 4}], separators=(",", ":"))
    plasma(f'''for (var d of desktops()) if (d.screen >= 0) {{ d.wallpaperPlugin = "{PLUGIN}"; d.currentConfigGroup = {GROUP};
        d.writeConfig("LastVideoPosition", 0); d.writeConfig("LastVideo", {json.dumps(uri)});
        d.writeConfig("VideoUrls", {json.dumps(urls)}); d.reloadConfig(); }}''')
    if current_file() != str(file):
        raise RuntimeError("Plasma did not keep the new wallpaper")
