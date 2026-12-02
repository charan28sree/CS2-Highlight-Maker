"""Requirement checks for CS2 Highlight Maker (used by the app's 'Check requirements' window)."""
import glob, os, re, shutil, subprocess

import installers

CSDM_URL = "https://cs-demo-manager.com"


def _steam_dir():
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Valve\Steam") as k:
            return winreg.QueryValueEx(k, "SteamPath")[0].replace("/", "\\")
    except Exception:
        pass
    for p in (r"C:\Program Files (x86)\Steam", r"C:\Program Files\Steam"):
        if os.path.isdir(p):
            return p
    return None


def _steam_libraries():
    steam = _steam_dir()
    if not steam:
        return []
    libs = [steam]
    try:
        txt = open(os.path.join(steam, "steamapps", "libraryfolders.vdf"), encoding="utf-8", errors="ignore").read()
        libs += [m.replace("\\\\", "\\") for m in re.findall(r'"path"\s+"([^"]+)"', txt)]
    except Exception:
        pass
    return libs


def find_cs2_dir():
    """Folder where Counter-Strike 2 is installed (the one that contains 'game'), or None."""
    for lib in _steam_libraries():
        p = os.path.join(lib, "steamapps", "common", "Counter-Strike Global Offensive")
        if os.path.isdir(os.path.join(p, "game", "csgo")):
            return p
    return None


def find_replays_dir():
    """CS2 demo folder (game/csgo/replays) where 'Watch > Your Matches > Download' saves .dem files, or None."""
    cs2 = find_cs2_dir()
    if not cs2:
        return None
    p = os.path.join(cs2, "game", "csgo", "replays")
    return p if os.path.isdir(p) else None


def newest_demo(folder):
    demos = glob.glob(os.path.join(folder, "*.dem")) if folder else []
    return max(demos, key=os.path.getmtime) if demos else None


def check_cs2():
    steam = _steam_dir()
    if not steam:
        return dict(name="Steam + Counter-Strike 2", required=True, status="missing",
                    detail="Steam was not found. Install Steam, then install Counter-Strike 2 (free).",
                    url="https://store.steampowered.com/about/")
    libs = [steam]
    try:
        txt = open(os.path.join(steam, "steamapps", "libraryfolders.vdf"), encoding="utf-8", errors="ignore").read()
        libs += [m.replace("\\\\", "\\") for m in re.findall(r'"path"\s+"([^"]+)"', txt)]
    except Exception:
        pass
    for lib in libs:
        if os.path.isfile(os.path.join(lib, "steamapps", "appmanifest_730.acf")):
            return dict(name="Steam + Counter-Strike 2", required=True, status="ok", detail=f"CS2 found in {lib}", url=None)
    return dict(name="Steam + Counter-Strike 2", required=True, status="missing",
                detail="Steam is installed but Counter-Strike 2 was not found. Install it from Steam (free).",
                url="https://store.steampowered.com/app/730/CounterStrike_2/")


def check_csdm():
    exe = shutil.which("csdm")
    if not exe:
        return dict(name="CS Demo Manager", required=True, status="missing",
                    detail="Not found. Install CS Demo Manager, then restart this app so it can find the 'csdm' command.",
                    url=CSDM_URL, action="csdm")
    try:
        out = subprocess.run("csdm --version", shell=True, capture_output=True, text=True, timeout=20).stdout.strip()
    except Exception:
        out = ""
    return dict(name="CS Demo Manager", required=True, status="ok", detail=f"Found{(' - ' + out) if out else ''}", url=None)


def check_ffmpeg(tools_dir=None):
    found = installers.find_ffmpeg(tools_dir) if tools_dir else shutil.which("ffmpeg")
    if found:
        return dict(name="FFmpeg", required=False, status="ok", detail=f"Found: {found}", url=None)
    return dict(name="FFmpeg", required=False, status="warn",
                detail="Not found. CS Demo Manager may have its own copy, but the app can download one for you (about 90 MB).",
                url=installers.FFMPEG_PAGE, action="ffmpeg")


def check_nvidia():
    if shutil.which("nvidia-smi"):
        return dict(name="NVIDIA graphics driver", required=False, status="ok", detail="Found (fast NVENC encoding available).", url=None)
    return dict(name="NVIDIA graphics driver", required=False, status="warn",
                detail="Not detected. The app works without it, but encoding can be slower.",
                url="https://www.nvidia.com/Download/index.aspx")


def check_disk(path, need_gb=20):
    try:
        p = path if os.path.isdir(path) else os.path.dirname(os.path.abspath(path))
        free = shutil.disk_usage(p).free / 1e9
    except Exception:
        return dict(name="Free disk space", required=False, status="warn", detail="Could not check.", url=None)
    st = "ok" if free >= need_gb else "warn"
    return dict(name="Free disk space", required=False, status=st,
                detail=f"{free:.0f} GB free on the output drive (about {need_gb} GB or more is recommended).", url=None)


def check_all(output_path, tools_dir=None):
    return [check_csdm(), check_ffmpeg(tools_dir), check_nvidia(), check_disk(output_path)]


if __name__ == "__main__":
    for r in check_all("."):
        print(r["status"].upper().ljust(8), r["name"], "-", r["detail"])
