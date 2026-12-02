"""Step 1: parse a CS2 .dem and extract one player's kills, multi-kills and clutches -> output/kills.json"""
import argparse, glob, json, os, sys
import pandas as pd
from demoparser2 import DemoParser

TICKRATE = 64
MULTI_WINDOW_S = 10  # kills within this many seconds belong to one multi-kill


def norm_team(t):
    return "CT" if str(t).upper().startswith("C") else "T"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--demo", default=None)
    ap.add_argument("--player", required=True)
    ap.add_argument("--out", default=os.path.join(os.path.dirname(__file__), "..", "output", "kills.json"))
    a = ap.parse_args()
    demo = a.demo or glob.glob(os.path.join(os.path.dirname(__file__), "..", "dem file", "*.dem"))[0]

    p = DemoParser(demo)
    hdr = p.parse_header()
    ev = dict(p.parse_events(["player_death", "round_freeze_end", "round_end", "bomb_planted", "bomb_defused"]))
    deaths = ev["player_death"].sort_values("tick").reset_index(drop=True)
    freeze = ev["round_freeze_end"].sort_values("tick")["tick"].tolist()
    ends = ev["round_end"].sort_values("tick")
    plant = ev.get("bomb_planted", pd.DataFrame(columns=["tick"]))["tick"].tolist()

    me = deaths.loc[deaths["attacker_name"] == a.player, "attacker_steamid"]
    me = str(me.iloc[0] if len(me) else deaths.loc[deaths["user_name"] == a.player, "user_steamid"].iloc[0])

    rosters = p.parse_ticks(["team_name", "name"], ticks=freeze)
    rounds = []
    for i, (ft, (_, er)) in enumerate(zip(freeze, ends.iterrows()), start=1):
        et = int(er["tick"])
        r = rosters[rosters["tick"] == ft]
        team = {str(row.steamid): norm_team(row.team_name) for row in r.itertuples()}
        if me not in team:
            continue
        mine = team[me]
        alive = {s: True for s in team}
        d = deaths[(deaths["tick"] >= ft) & (deaths["tick"] <= et)]
        kills, my_death, clutch = [], None, None
        for row in d.itertuples():
            victim = str(row.user_steamid)
            if victim in alive:
                alive[victim] = False
            if str(row.attacker_steamid) == me and victim != me and team.get(me) != team.get(victim):
                kills.append(dict(tick=int(row.tick), t=round((row.tick - ft) / TICKRATE, 1), victim=row.user_name,
                                  weapon=row.weapon, headshot=bool(row.headshot), wallbang=bool(row.penetrated),
                                  noscope=bool(row.noscope), thrusmoke=bool(row.thrusmoke),
                                  attackerblind=bool(row.attackerblind), distance=round(float(row.distance), 1)))
            if victim == me:
                my_death = int(row.tick)
            mates = sum(v for s, v in alive.items() if team[s] == mine)
            foes = sum(v for s, v in alive.items() if team[s] != mine)
            if alive.get(me) and mates == 1 and foes >= 1 and clutch is None:
                clutch = dict(vs=foes, start_tick=int(row.tick))
        winner = norm_team(er["winner"])
        if clutch:
            clutch["won"] = winner == mine
        # group kills into multi-kill bursts
        groups, cur = [], []
        for k in kills:
            if cur and k["tick"] - cur[-1]["tick"] > MULTI_WINDOW_S * TICKRATE:
                groups.append(cur); cur = []
            cur.append(k)
        if cur: groups.append(cur)
        best = max((len(g) for g in groups), default=0)
        rounds.append(dict(round=i, freeze_end_tick=int(ft), end_tick=et, my_team=mine, winner=winner,
                           round_won=winner == mine, bomb_planted=any(ft <= t <= et for t in plant),
                           kills=kills, n_kills=len(kills), best_multikill=best,
                           died_tick=my_death, clutch=clutch, bursts=[[k["tick"] for k in g] for g in groups]))

    out = dict(demo=os.path.basename(demo), map=hdr.get("map_name"), tickrate=TICKRATE, player=a.player,
               steamid=str(me), rounds=rounds)
    os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
    with open(a.out, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=1)

    print(f"{a.player} on {out['map']}: {sum(r['n_kills'] for r in rounds)} kills, {sum(1 for r in rounds if r['died_tick'])} deaths over {len(rounds)} rounds\n")
    print("rnd side won kills best  died  clutch  weapons")
    for r in rounds:
        c = f"1v{r['clutch']['vs']}{'W' if r['clutch']['won'] else 'L'}" if r["clutch"] else "-"
        w = ",".join(k["weapon"] + ("*" if k["headshot"] else "") for k in r["kills"])
        print(f"{r['round']:>3} {r['my_team']:<4} {'Y' if r['round_won'] else 'n'}   {r['n_kills']:>3}  {r['best_multikill']:>3}   {'Y' if r['died_tick'] else '-'}    {c:<6}  {w}")
    print("\n(* = headshot) wrote", os.path.abspath(a.out))

main()
