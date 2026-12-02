# CS2 Highlight Maker

> **Alpha test release (v1.0.1-alpha).** This is an early version for testing. Expect rough edges and bugs. More changes and improvements are coming soon. Feedback and bug reports are welcome (please attach `app.log`).

Turn a Counter-Strike 2 match demo (`.dem`) into a highlight video of **your own kills**, automatically.
Pick a demo, pick a player, press one button. The app finds every kill, cuts a clip around it, and records the clips
from the demo in-game, then joins them into a single video. Everything runs locally on your Windows PC.

> Not affiliated with or endorsed by Valve. Counter-Strike and CS2 are trademarks of Valve Corporation.

## What it does

- Reads a CS2 demo file and lists the 10 players. You choose whose kills to highlight.
- Finds every kill of that player from the demo's own recorded events (no screen reading, no AI guessing).
- Builds clips: you choose how many seconds to keep **before the first kill** and **after the last kill**.
  Kills in the same round can be kept as **one continuous clip** so nothing is cut out between them.
- Records the clips through CS Demo Manager and CS2, with the camera locked on your chosen player.
- Shows the full killfeed (everyone's kills), with your kills highlighted.
- Lets you record **all clips as one video** or **a single clip** picked from the table.
- Choose aspect ratio and resolution (16:9, 16:10, 4:3, 21:9, or 9:16 vertical for Shorts/Reels), FPS and quality.
- Checks that the required software is installed and can download FFmpeg for you.

## How it works

```mermaid
flowchart TD
  A["Install CS2HighlightMaker_Setup.exe"] --> B["Open CS2 Highlight Maker"]
  B --> C{"Requirements check"}
  C -- "CS Demo Manager missing" --> D["Download and install it, then reopen the app"]
  D --> B
  C -- "All found" --> E["Browse and Load demo (.dem)"]
  E --> F["Choose your player"]
  F --> G["Set seconds before and after, aspect ratio, resolution, FPS, quality"]
  G --> H["Preview clips"]
  H --> I{"What to record?"}
  I -- "Everything" --> J["RECORD VIDEOS"]
  I -- "One clip" --> K["Select a row, Record single clip"]
  J --> L["CS Demo Manager starts CS2 and records the clips"]
  K --> L
  L --> M["FFmpeg encodes and joins the clips"]
  M --> N["MP4 saved in Documents/CS2 Highlight Maker/output/video"]
```

### Under the hood

```mermaid
flowchart LR
  A[".dem file"] --> B["demoparser2<br/>reads game events"]
  B --> C["Kills of your player<br/>tick, weapon, headshot"]
  C --> D["Clip planner<br/>padding before and after"]
  D --> E["Video config JSON<br/>sequences + camera on you"]
  E --> F["csdm video<br/>CS Demo Manager"]
  F --> G["CS2 plays the demo<br/>HLAE records"]
  G --> H["FFmpeg<br/>encode and join"]
  H --> I["Highlight video .mp4"]
```

Kill timestamps come straight from the `player_death` events stored in the demo (the same events the game uses to draw
the killfeed). Demo time is in ticks, 64 per second. No AI model is involved.

## Requirements

| Software | Required | Notes |
|---|---|---|
| Windows 10 / 11 (64-bit) | Yes | CS Demo Manager's CS2 video recording is Windows-only |
| Counter-Strike 2 (Steam) | Yes | It plays and records the demo |
| [CS Demo Manager](https://cs-demo-manager.com) | Yes | Does the recording. The app can download its installer for you |
| FFmpeg | Recommended | The app can download its own copy (about 90 MB) |
| NVIDIA graphics driver | Optional | Faster encoding |
| 20 GB or more free disk space | Recommended | Recording uses temporary space |

Python is **not** needed when you use the installer.

## Install

1. Download `CS2HighlightMaker_Setup.exe` from the **Releases** page of this repository.
2. Run it. Windows SmartScreen may warn about an unknown publisher because the installer is not code-signed:
   choose **More info, then Run anyway**.
3. Start **CS2 Highlight Maker**. If CS Demo Manager is missing, the Requirements window opens and offers
   **Download && install**. After installing it, close and reopen CS2 Highlight Maker.

## Get a demo

In CS2: **Watch, Your Matches, Download**. Demos are saved here:

`C:\Program Files (x86)\Steam\steamapps\common\Counter-Strike Global Offensive\game\csgo\replays\`

Valve's matchmaking demos are only available for a limited time after the match, so download them soon.

## Use it

1. **Browse...** to your `.dem` file and click **Load demo** (a few seconds).
2. Choose **your player** in the list.
3. Set **Seconds BEFORE first kill** and **Seconds AFTER last kill** (default 4 and 4).
4. Leave **One continuous clip per round** ticked to keep a round's kills as one uninterrupted clip.
5. Pick **Aspect ratio**, **Resolution**, **FPS** and **Quality (CRF)**. **Use my CS2 setting** copies your game resolution.
6. Click **1. Preview clips** to see the table of clips and the total length.
7. Close CS Demo Manager and CS2, then click the green **RECORD VIDEOS** button. For one clip, click a row and press
   **Record single clip**.
8. Do not touch the game window while it records. When it finishes, click **Open folder**.

Videos are saved in `Documents\CS2 Highlight Maker\output\video`.

## Settings explained

- **Aspect ratio / Resolution** - the size of the video. 9:16 vertical is experimental.
- **FPS** - frames per second. 60 is a good default. Higher values take longer to record.
- **Quality (CRF)** - lower number means better picture and a bigger file. 16-18 looks the same as the original to
  most people. 20-23 gives smaller files. This setting is about video compression, not your graphics card.
- **Recorder** - HLAE (recommended, saves disk space) or CS (the game's own recorder, uses large temporary files).
- **Hide HUD** - show only the killfeed, or keep health, ammo and radar.
- **Show everyone's kills in the killfeed** - untick to show only your kills.
- **Record game audio** - game sound. Voice chat is off.
- **Close CS2 when done** - closes the game after recording.

## Troubleshooting

- **Errors** are saved to `Documents\CS2 Highlight Maker\app.log`. Include it when reporting a problem.
- **"CS Demo Manager needed"** - install it, then close and reopen this app so it can find the `csdm` command.
- **Camera on the wrong player** - CS2 opens every demo on a default view (the same for everyone who shares that match file), then the app switches the camera to the player you chose. Since v1.0.1 the app sends the player's spectator slot itself, and shows the chosen player's name, Steam ID and slot in the log. If a video still shows the wrong player, open the demo in CS Demo Manager, click **Analyze**, then record again, and send `app.log` with the issue.
- **Loading a demo takes long** - large demos can take up to a minute.

## Changelog

- **v1.0.1-alpha** - Camera now locked to the chosen player by spectator slot (no longer depends on CS Demo Manager's database), camera cue set earlier, player list and log show the Steam ID, and the app now finds your Counter-Strike 2 and demo (`replays`) folders automatically (including other Steam library drives), preselects your newest demo and opens Browse there.
- **v1.0.0-alpha** - First test release.

## Limitations

- This is an **alpha test application**. Features, settings and the interface will change in upcoming versions.
- Windows only. Works on demos from Valve matchmaking servers; other demo sources are untested.
- The installer is not code-signed, so Windows may show a warning.
- Recording plays the demo in real time, so a few minutes of highlights take at least that long to record.
- Vertical 9:16 output is experimental.

## Build from source

```
pip install demoparser2 pandas pyarrow polars numpy tqdm
python src/gui.py
```

To build the installer, install [Inno Setup 6](https://jrsoftware.org/isdl.php) and run `packaging\build_installer.bat`.
The installer appears in `installer_output\`.

## Credits

[CS Demo Manager](https://cs-demo-manager.com) (recording), [demoparser2](https://github.com/LaihoE/demoparser) (demo parsing),
[FFmpeg](https://ffmpeg.org) (encoding), HLAE (recording).
