"""Step 2: turn output/kills.json into a clip plan (every kill included) -> output/clips.json"""
import argparse, json, os

TICKRATE = 64
HERE = os.path.dirname(os.path.abspath(__file__))


def plan(data, pre_s, post_s, merge_gap_s):
    clips = []
    for r in data["rounds"]:
        if not r["kills"]:
            continue
        lo_limit, hi_limit = r["freeze_end_tick"], r["end_tick"] + 5 * TICKRATE  # post-round time still plays ~5s
        cur = None
        for k in r["kills"]:
            start = max(lo_limit, k["tick"] - int(pre_s * TICKRATE))
            end = min(hi_limit, k["tick"] + int(post_s * TICKRATE))
            if cur and start - cur["end_tick"] <= int(merge_gap_s * TICKRATE):
                cur["end_tick"] = max(cur["end_tick"], end)
                cur["kills"].append(k)
            else:
                if cur: clips.append(cur)
                cur = dict(round=r["round"], start_tick=start, end_tick=end, kills=[k],
                           round_won=r["round_won"], side=r["my_team"])
        if cur: clips.append(cur)
    for i, c in enumerate(clips, 1):
        c["id"] = i
        c["duration_s"] = round((c["end_tick"] - c["start_tick"]) / TICKRATE, 1)
        n = len(c["kills"])
        hs = sum(k["headshot"] for k in c["kills"])
        c["label"] = f"R{c['round']} {['','Single','Double','Triple','Quad','Ace'][min(n,5)]} kill" + ("s" if n > 1 else "") + (f" ({hs} HS)" if hs else "")
    return clips


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--kills", default=os.path.join(HERE, "..", "output", "kills.json"))
    ap.add_argument("--out", default=os.path.join(HERE, "..", "output", "clips.json"))
    ap.add_argument("--pre", type=float, default=4.0, help="seconds before first kill")
    ap.add_argument("--post", type=float, default=4.0, help="seconds after last kill")
    ap.add_argument("--merge-gap", type=float, default=9999, help="merge kills in the same round closer than this (s); default = one continuous clip per round")
    a = ap.parse_args()
    data = json.load(open(a.kills, encoding="utf-8"))
    clips = plan(data, a.pre, a.post, a.merge_gap)
    json.dump(dict(player=data["player"], map=data["map"], tickrate=TICKRATE, clips=clips),
              open(a.out, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    total = sum(c["duration_s"] for c in clips)
    nk = sum(len(c["kills"]) for c in clips)
    print(f"{nk} kills -> {len(clips)} clips, {total:.0f}s total ({total/60:.1f} min)\n")
    for c in clips:
        print(f"#{c['id']:>2} {c['label']:<22} ticks {c['start_tick']}-{c['end_tick']}  {c['duration_s']:>5}s  "
              + ", ".join(k['weapon'] for k in c['kills']))

main()
