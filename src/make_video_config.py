"""Step 3: turn output/clips.json into a CS Demo Manager video config (csdm video --config-file ...)"""
import argparse, glob, json, os
from demoparser2 import DemoParser

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, ".."))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--win-root", default=r"G:\CS2 highlight maker APP", help="project folder as Windows sees it")
    ap.add_argument("--recording-system", default="HLAE", choices=["HLAE", "CS"])
    ap.add_argument("--width", type=int, default=1920)
    ap.add_argument("--height", type=int, default=1080)
    ap.add_argument("--fps", type=int, default=60)
    ap.add_argument("--crf", type=int, default=18)
    ap.add_argument("--cam-lead", type=int, default=6, help="ticks before start to place the camera")
    a = ap.parse_args()

    clips = json.load(open(os.path.join(ROOT, "output", "clips.json"), encoding="utf-8"))
    kills = json.load(open(os.path.join(ROOT, "output", "kills.json"), encoding="utf-8"))
    me, my_name = str(kills["steamid"]), clips["player"]

    demo_local = glob.glob(os.path.join(ROOT, "dem file", "*.dem"))[0]
    demo_win = a.win_root + "\\dem file\\" + os.path.basename(demo_local)
    p = DemoParser(demo_local)
    first = int(p.parse_events(["round_freeze_end"])[0][1]["tick"].iloc[0])
    r = p.parse_ticks(["name"], ticks=[first])
    players = {str(x.steamid): x.name for x in r.itertuples()}

    def seq(c, number):
        return dict(
            number=number, startTick=c["start_tick"], endTick=c["end_tick"],
            showOnlyDeathNotices=True, deathNoticesDuration=5,
            playersOptions=[dict(steamId=s, playerName=n, showKill=(s == me), highlightKill=(s == me), isVoiceEnabled=False)
                            for s, n in players.items()],
            playerCameras=[dict(tick=c["start_tick"] - a.cam_lead, playerSteamId=me, playerName=my_name)],
            cameras=[], showXRay=False, showAssists=True, playerVoicesEnabled=False, recordAudio=True)

    def config(cs, out_folder):
        return dict(
            demoPath=demo_win, outputFolderPath=out_folder, recordingSystem=a.recording_system,
            recordingOutput="video", encoderSoftware="FFmpeg", width=a.width, height=a.height, framerate=a.fps,
            closeGameAfterRecording=True, concatenateSequences=True,
            ffmpegSettings=dict(audioBitrate=256, constantRateFactor=a.crf, customLocationEnabled=False,
                                customExecutableLocation="", videoContainer="mp4", videoCodec="libx264",
                                audioCodec="aac", inputParameters="", outputParameters=""),
            sequences=[seq(c, i) for i, c in enumerate(cs, 1)])

    out = os.path.join(ROOT, "output")
    json.dump(config(clips["clips"][:1], a.win_root + r"\output\video"), open(os.path.join(out, "video_config_test.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    json.dump(config(clips["clips"], a.win_root + r"\output\video"), open(os.path.join(out, "video_config.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    with open(os.path.join(ROOT, "run_test_clip.bat"), "w") as f:
        f.write('@echo off\r\ncsdm video --config-file "%s\\output\\video_config_test.json"\r\npause\r\n' % a.win_root)
    with open(os.path.join(ROOT, "run_full_video.bat"), "w") as f:
        f.write('@echo off\r\ncsdm video --config-file "%s\\output\\video_config.json"\r\npause\r\n' % a.win_root)
    print("players:", len(players), "| sequences (full):", len(clips["clips"]), "| recording:", a.recording_system, f"{a.width}x{a.height}@{a.fps}")
    print("wrote video_config_test.json, video_config.json, run_test_clip.bat, run_full_video.bat")

main()
