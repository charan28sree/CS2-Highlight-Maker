"""Core logic for the CS2 Highlight Maker: read demo -> pick player -> plan clips -> CS Demo Manager video config."""
import argparse, glob, json, os
from demoparser2 import DemoParser

TICKRATE = 64


def norm_team(t):
    return "CT" if str(t).upper().startswith("C") else "T"


def list_players(demo):
    """Return map name and the 10 players (steamid, name, team at the start of the match)."""
    p = DemoParser(demo)
    hdr = p.parse_header()
    ev = dict(p.parse_events(["round_freeze_end"]))
    first = int(ev["round_freeze_end"]["tick"].min())
    r = p.parse_ticks(["name", "team_name", "user_id"], ticks=[first])
    # CS2 spectator slot = user id + 1 (same rule CS Demo Manager uses)
    players = [dict(steamid=str(x.steamid), name=x.name, team=norm_team(x.team_name), slot=int(x.user_id) + 1) for x in r.itertuples()]
    players.sort(key=lambda x: (x["team"], x["name"].lower()))
    return dict(map=hdr.get("map_name", "?"), players=players)


def extract_player(demo, steamid):
    """Return, per round, the chosen player's kills (with ticks) and round boundaries."""
    steamid = str(steamid)
    p = DemoParser(demo)
    ev = dict(p.parse_events(["player_death", "round_freeze_end", "round_end"]))
    deaths = ev["player_death"].sort_values("tick").reset_index(drop=True)
    freeze = sorted(ev["round_freeze_end"]["tick"].tolist())
    ends = ev["round_end"].sort_values("tick")
    rosters = p.parse_ticks(["name", "team_name"], ticks=freeze)
    rounds = []
    for i, (ft, (_, er)) in enumerate(zip(freeze, ends.iterrows()), start=1):
        et = int(er["tick"])
        r = rosters[rosters["tick"] == ft]
        team = {str(x.steamid): norm_team(x.team_name) for x in r.itertuples()}
        if steamid not in team:
            continue
        d = deaths[(deaths["tick"] >= ft) & (deaths["tick"] <= et)]
        kills, died = [], None
        for row in d.itertuples():
            victim = str(row.user_steamid)
            if str(row.attacker_steamid) == steamid and victim != steamid and team.get(victim) != team[steamid]:
                kills.append(dict(tick=int(row.tick), victim=row.user_name, weapon=row.weapon, headshot=bool(row.headshot)))
            if victim == steamid:
                died = int(row.tick)
        rounds.append(dict(round=i, freeze_end_tick=int(ft), end_tick=et, side=team[steamid],
                           won=norm_team(er["winner"]) == team[steamid], kills=kills, died_tick=died))
    return rounds


def plan_clips(rounds, pre_s=4.0, post_s=4.0, continuous=True, merge_gap_s=1.0, post_round_s=5.0):
    """Turn per-round kills into clips. continuous=True -> one clip per round, first kill to last kill, nothing cut out."""
    clips = []
    for r in rounds:
        if not r["kills"]:
            continue
        lo, hi = r["freeze_end_tick"], r["end_tick"] + int(post_round_s * TICKRATE)
        cur = None
        for k in r["kills"]:
            start = max(lo, k["tick"] - int(pre_s * TICKRATE))
            end = min(hi, k["tick"] + int(post_s * TICKRATE))
            if cur and (continuous or start - cur["end_tick"] <= int(merge_gap_s * TICKRATE)):
                cur["end_tick"] = max(cur["end_tick"], end)
                cur["kills"].append(k)
            else:
                if cur:
                    clips.append(cur)
                cur = dict(round=r["round"], start_tick=start, end_tick=end, kills=[k], died_tick=r.get("died_tick"))
        if cur:
            clips.append(cur)
    names = ["", "Single kill", "Double kill", "Triple kill", "Quad kill", "Ace"]
    for i, c in enumerate(clips, 1):
        c["id"] = i
        c["duration_s"] = round((c["end_tick"] - c["start_tick"]) / TICKRATE, 1)
        n = len(c["kills"]); hs = sum(k["headshot"] for k in c["kills"])
        c["label"] = f"R{c['round']} {names[min(n, 5)]}" + ("s" if n > 4 else "") + (f" ({hs} HS)" if hs else "")
    return clips


def parse_timestamp(s):
    """'3656' -> ticks; '00:57' or '1:03:20' -> demo time converted to ticks."""
    s = str(s).strip()
    if not s:
        raise ValueError("empty timestamp")
    if ":" in s:
        sec = 0.0
        for part in s.split(":"):
            sec = sec * 60 + float(part)
        return int(round(sec * TICKRATE))
    return int(float(s))


def fmt_time(tick):
    s = int(tick / TICKRATE)
    return f"{s // 60:02d}:{s % 60:02d}"


def custom_clip(start_tick, end_tick, cid=1):
    return dict(id=cid, round=0, start_tick=int(start_tick), end_tick=int(end_tick), kills=[],
                duration_s=round((end_tick - start_tick) / TICKRATE, 1), label="Custom clip")


def camera_cmd(slot):
    """Console command that puts the CS2 spectator camera in first person on the player's slot."""
    return f"spec_mode 1; spec_player {int(slot)}"


def build_config(demo_path, steamid, player_name, players, clips, out_folder, width=1920, height=1080, fps=60,
                 crf=18, recording_system="HLAE", cam_lead=32, only_death_notices=True, close_game=True,
                 concatenate=True, record_audio=True, show_all_kills=True, ffmpeg_path=None, relock_s=1.0):
    steamid = str(steamid)
    me = next((p for p in players if p["steamid"] == steamid), None)
    slot_cmd = camera_cmd(me["slot"]) if me and me.get("slot") else None

    def cam_ticks(c):
        """Focus the player just before the clip, then re-assert it every relock_s seconds while they are alive."""
        first = max(0, c["start_tick"] - cam_lead)
        ticks = [first]
        if relock_s and relock_s > 0:
            last_alive = (c["died_tick"] - 16) if c.get("died_tick") and c["died_tick"] <= c["end_tick"] else c["end_tick"]
            t = c["start_tick"] + int(relock_s * TICKRATE)
            while t < last_alive:
                ticks.append(t)
                t += int(relock_s * TICKRATE)
        return ticks

    def seq(c, number):
        return dict(
            number=number, startTick=c["start_tick"], endTick=c["end_tick"],
            showOnlyDeathNotices=only_death_notices, deathNoticesDuration=5,
            playersOptions=[dict(steamId=p["steamid"], playerName=p["name"], showKill=(show_all_kills or p["steamid"] == steamid),
                                 highlightKill=(p["steamid"] == steamid), isVoiceEnabled=False) for p in players],
            playerCameras=[dict(tick=t, playerSteamId=steamid, playerName=player_name) for t in cam_ticks(c)],
            cameras=[], showXRay=False, showAssists=True, playerVoicesEnabled=False, recordAudio=record_audio,
            **({"cfg": slot_cmd} if slot_cmd else {}))

    return dict(
        demoPath=demo_path, outputFolderPath=out_folder, recordingSystem=recording_system, recordingOutput="video",
        encoderSoftware="FFmpeg", width=width, height=height, framerate=fps, closeGameAfterRecording=close_game,
        concatenateSequences=concatenate,
        ffmpegSettings=dict(audioBitrate=256, constantRateFactor=crf, customLocationEnabled=bool(ffmpeg_path),
                            customExecutableLocation=ffmpeg_path or "", videoContainer="mp4", videoCodec="libx264",
                            audioCodec="aac", inputParameters="", outputParameters=""),
        sequences=[seq(c, i) for i, c in enumerate(clips, 1)])


def save_config(cfg, path):
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(cfg, f, ensure_ascii=False, indent=2)
    return path


def parse_cs2_video(text):
    """Read the resolution from the text of cs2_video.txt. Returns (w, h) or None."""
    import re
    w = re.search(r'"setting\.defaultres"\s+"(\d+)"', text)
    h = re.search(r'"setting\.defaultresheight"\s+"(\d+)"', text)
    return (int(w.group(1)), int(h.group(1))) if w and h else None


def detect_cs2_resolution():
    """Best effort: find the newest Steam userdata/*/730/local/cfg/cs2_video.txt and read the resolution."""
    steam = None
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Valve\Steam") as k:
            steam = winreg.QueryValueEx(k, "SteamPath")[0]
    except Exception:
        pass
    cands = [steam] if steam else []
    cands += [r"C:\Program Files (x86)\Steam", r"C:\Program Files\Steam"]
    files = []
    for s in cands:
        files += glob.glob(os.path.join(s, "userdata", "*", "730", "local", "cfg", "cs2_video.txt"))
    for f in sorted(files, key=lambda x: os.path.getmtime(x), reverse=True):
        try:
            r = parse_cs2_video(open(f, encoding="utf-8", errors="ignore").read())
            if r:
                return r
        except Exception:
            continue
    return None


if __name__ == "__main__":  # quick headless test
    ap = argparse.ArgumentParser()
    ap.add_argument("--demo"); ap.add_argument("--player", required=True)
    ap.add_argument("--pre", type=float, default=4.0); ap.add_argument("--post", type=float, default=4.0)
    a = ap.parse_args()
    demo = a.demo or glob.glob(os.path.join(os.path.dirname(__file__), "..", "dem file", "*.dem"))[0]
    info = list_players(demo)
    me = next(p for p in info["players"] if p["name"] == a.player)
    rounds = extract_player(demo, me["steamid"])
    clips = plan_clips(rounds, a.pre, a.post)
    print(info["map"], len(info["players"]), "players;", sum(len(c["kills"]) for c in clips), "kills ->", len(clips), "clips,",
          round(sum(c["duration_s"] for c in clips)), "s")
    for c in clips:
        print(c["id"], c["label"], c["start_tick"], c["end_tick"], c["duration_s"])
