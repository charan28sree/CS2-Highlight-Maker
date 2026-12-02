"""Download helpers: fetch CS Demo Manager's installer and a private FFmpeg copy for the user."""
import json, os, re, shutil, tempfile, urllib.request, zipfile

UA = {"User-Agent": "CS2HighlightMaker/1.0"}
CSDM_API = "https://api.github.com/repos/akiver/cs-demo-manager/releases/latest"
CSDM_PAGE = "https://github.com/akiver/cs-demo-manager/releases/latest"
FFMPEG_PAGE = "https://github.com/BtbN/FFmpeg-Builds/releases/latest"
FFMPEG_URL = "https://github.com/BtbN/FFmpeg-Builds/releases/download/latest/ffmpeg-master-latest-win64-gpl-shared.zip"


def download(url, dest, progress=None):
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=60) as r, open(dest, "wb") as f:
        total = int(r.headers.get("Content-Length") or 0)
        done = 0
        while True:
            chunk = r.read(1 << 16)
            if not chunk:
                break
            f.write(chunk)
            done += len(chunk)
            if progress:
                progress(done, total)
    return dest


def csdm_installer_asset():
    """Ask GitHub for the newest CS Demo Manager release and pick the Windows installer. None if unsure."""
    req = urllib.request.Request(CSDM_API, headers={**UA, "Accept": "application/vnd.github+json"})
    data = json.load(urllib.request.urlopen(req, timeout=30))
    exes = [a for a in data.get("assets", []) if a["name"].lower().endswith(".exe") and "arm" not in a["name"].lower()]
    pref = [a for a in exes if re.search(r"setup|install", a["name"], re.I)]
    pick = pref or exes
    return (pick[0]["browser_download_url"], pick[0]["name"]) if pick else None


def install_csdm(progress=None):
    """Download the CS Demo Manager installer and launch it. The user clicks through the wizard."""
    found = csdm_installer_asset()
    if not found:
        raise RuntimeError("Could not identify the Windows installer on the release page.")
    url, name = found
    dest = download(url, os.path.join(tempfile.mkdtemp(), name), progress)
    if hasattr(os, "startfile"):
        os.startfile(dest)
    return dest


def find_ffmpeg(tools_dir):
    ours = os.path.join(tools_dir, "ffmpeg", "ffmpeg.exe")
    return ours if os.path.isfile(ours) else shutil.which("ffmpeg")


def install_ffmpeg(tools_dir, progress=None, url=FFMPEG_URL):
    """Download FFmpeg (Windows build) and unpack its bin folder into <tools_dir>/ffmpeg."""
    tmp = os.path.join(tempfile.mkdtemp(), "ffmpeg.zip")
    download(url, tmp, progress)
    out = os.path.join(tools_dir, "ffmpeg")
    os.makedirs(out, exist_ok=True)
    with zipfile.ZipFile(tmp) as z:
        for n in z.namelist():
            if "/bin/" in n and not n.endswith("/"):
                with z.open(n) as src, open(os.path.join(out, os.path.basename(n)), "wb") as dst:
                    shutil.copyfileobj(src, dst)
    exe = os.path.join(out, "ffmpeg.exe")
    if not os.path.isfile(exe):
        raise RuntimeError("ffmpeg.exe was not found in the download.")
    return exe
