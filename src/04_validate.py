"""Step 4 - validation. Internal consistency checks plus well-known IPL records as an external check.

Run:  python -I src/04_validate.py      (exit code 1 if any check fails)
"""
import json
import os
import sys

import pandas as pd

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
P = os.path.join(ROOT, "data", "processed")
m = pd.read_csv(os.path.join(P, "matches.csv"))
d = pd.read_csv(os.path.join(P, "deliveries.csv"), low_memory=False)
bat = pd.read_csv(os.path.join(P, "batting_season.csv"))
bowl = pd.read_csv(os.path.join(P, "bowling_season.csv"))
ts = pd.read_csv(os.path.join(P, "team_season.csv"))
dash = json.load(open(os.path.join(ROOT, "dashboard", "data.json"), encoding="utf-8"))
reg = d[~d.is_super_over]

results = []
def check(name, ok, detail=""):
    results.append(ok)
    print(f"[{'PASS' if ok else 'FAIL'}] {name}" + (f"  ({detail})" if detail else ""))

# ---- internal consistency
check("one row per match", m.match_id.is_unique and len(m) == 1243, f"{len(m)} matches")
check("every delivery belongs to a known match", d.match_id.isin(m.match_id).all())
# delivery rows per match must equal the lines in that match's raw file (catches double-reading all_matches.csv)
RAW = os.path.join(ROOT, "data", "raw", "cricsheet")
raw_n = {int(f[:-4]): sum(1 for _ in open(os.path.join(RAW, f), encoding="utf-8")) - 1
         for f in os.listdir(RAW) if f.endswith(".csv") and f[:-4].isdigit()}
proc_n = d.groupby("match_id").size().to_dict()
check("delivery rows per match == lines in each raw match file", raw_n == proc_n, f"{sum(proc_n.values()):,} rows")
check("batter season runs == delivery runs off the bat", bat.runs.sum() == reg.runs_off_bat.sum(),
      f"{bat.runs.sum():,}")
check("bowler runs + byes/leg-byes/penalty == total runs",
      (bowl.runs.sum() + reg.byes.sum() + reg.legbyes.sum() + reg.penalty.sum()) == reg.total_runs.sum())
check("bowler wickets == non-run-out dismissals credited to bowlers",
      bowl.wkts.sum() == reg.is_bowler_wicket.sum(), f"{bowl.wkts.sum():,}")
dec = m[m.winner.notna()]
check("team wins in the table == decided matches", ts.w_all.sum() == len(dec), f"{len(dec)} decided")
check("exactly one final per season", (m[m.stage == "Final"].groupby("season").size() == 1).all()
      and m[m.stage == "Final"].season.nunique() == 19)
check("league points add up (2 per win, 1 per no-result)",
      (ts.points == ts.won * 2 + ts.nr).all())
check("dashboard has every match", len(dash["matches"]) == len(m))
check("deliveries shown in dashboard == regular-innings delivery rows", dash["meta"]["balls"] == len(reg),
      f"{dash['meta']['balls']:,}")

# ---- external: records every IPL follower knows
g = reg.groupby(["match_id", "striker"]).runs_off_bat.sum()
check("highest individual score is 175 by CH Gayle (2013)", g.max() == 175 and g.idxmax()[1] == "CH Gayle")
sx = reg[reg.striker == "CH Gayle"].groupby("season").is_six.sum()
check("most sixes in a season: CH Gayle 59 (2012)", sx.max() == 59 and sx.idxmax() == 2012)
orange16 = bat[bat.season == 2016].sort_values("runs", ascending=False).iloc[0]
check("2016 Orange Cap: V Kohli 973", orange16.player == "V Kohli" and orange16.runs == 973)
inn = reg.groupby(["match_id", "innings"]).total_runs.sum()
check("highest innings total in data is 287 (SRH v RCB, 2024) or higher", inn.max() >= 287, f"max {inn.max()}")
check("Gayle career sixes 357", int(reg[reg.striker == "CH Gayle"].is_six.sum()) == 357)

print(f"\n{sum(results)}/{len(results)} checks passed")
sys.exit(0 if all(results) else 1)
