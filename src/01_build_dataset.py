"""Step 1 - build a clean IPL dataset from Cricsheet ball-by-ball CSVs.

Input : data/raw/cricsheet/<match_id>.csv and <match_id>_info.csv
Output: data/processed/{matches,deliveries,players}.csv  + data_quality.json

Run:  python -I src/01_build_dataset.py
"""
import csv
import glob
import json
import os
import re

import numpy as np
import pandas as pd

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
RAW = os.path.join(ROOT, "data", "raw", "cricsheet")
OUT = os.path.join(ROOT, "data", "processed")
os.makedirs(OUT, exist_ok=True)

# Franchises that renamed: map every old name to the current one so history is continuous.
TEAM_MAP = {
    "Delhi Daredevils": "Delhi Capitals",
    "Kings XI Punjab": "Punjab Kings",
    "Royal Challengers Bangalore": "Royal Challengers Bengaluru",
    "Rising Pune Supergiant": "Rising Pune Supergiants",
}
TEAM_SHORT = {
    "Chennai Super Kings": "CSK", "Mumbai Indians": "MI", "Kolkata Knight Riders": "KKR",
    "Royal Challengers Bengaluru": "RCB", "Delhi Capitals": "DC", "Punjab Kings": "PBKS",
    "Rajasthan Royals": "RR", "Sunrisers Hyderabad": "SRH", "Gujarat Titans": "GT",
    "Lucknow Super Giants": "LSG", "Deccan Chargers": "DEC", "Pune Warriors": "PWI",
    "Gujarat Lions": "GL", "Rising Pune Supergiants": "RPS", "Kochi Tuskers Kerala": "KTK",
}
# Same stadium appears under several spellings in the source.
VENUE_FIX = {
    "M Chinnaswamy Stadium, Bengaluru": "M Chinnaswamy Stadium",
    "M.Chinnaswamy Stadium": "M Chinnaswamy Stadium",
    "Wankhede Stadium, Mumbai": "Wankhede Stadium",
    "Eden Gardens, Kolkata": "Eden Gardens",
    "Feroz Shah Kotla": "Arun Jaitley Stadium",
    "Arun Jaitley Stadium, Delhi": "Arun Jaitley Stadium",
    "MA Chidambaram Stadium, Chepauk": "MA Chidambaram Stadium",
    "MA Chidambaram Stadium, Chepauk, Chennai": "MA Chidambaram Stadium",
    "Punjab Cricket Association Stadium, Mohali": "Punjab Cricket Association IS Bindra Stadium",
    "Punjab Cricket Association IS Bindra Stadium, Mohali": "Punjab Cricket Association IS Bindra Stadium",
    "Punjab Cricket Association IS Bindra Stadium, Mohali, Chandigarh": "Punjab Cricket Association IS Bindra Stadium",
    "Rajiv Gandhi International Stadium, Uppal": "Rajiv Gandhi International Stadium",
    "Rajiv Gandhi International Stadium, Uppal, Hyderabad": "Rajiv Gandhi International Stadium",
    "Sawai Mansingh Stadium, Jaipur": "Sawai Mansingh Stadium",
    "Dr DY Patil Sports Academy, Mumbai": "Dr DY Patil Sports Academy",
    "Brabourne Stadium, Mumbai": "Brabourne Stadium",
    "Narendra Modi Stadium, Ahmedabad": "Narendra Modi Stadium",
    "Sardar Patel Stadium, Motera": "Narendra Modi Stadium",
    "Maharashtra Cricket Association Stadium, Pune": "Maharashtra Cricket Association Stadium",
    "Himachal Pradesh Cricket Association Stadium, Dharamsala": "Himachal Pradesh Cricket Association Stadium",
    "Dr. Y.S. Rajasekhara Reddy ACA-VDCA Cricket Stadium, Visakhapatnam": "Dr YS Rajasekhara Reddy ACA-VDCA Cricket Stadium",
    "Barsapara Cricket Stadium, Guwahati": "Barsapara Cricket Stadium",
    "Ekana Cricket Stadium, Lucknow": "Ekana Cricket Stadium",
    "Feroz Shah Kotla, Delhi": "Arun Jaitley Stadium",
    "M Chinnaswamy Stadium, Bangalore": "M Chinnaswamy Stadium",
    "Dr DY Patil Sports Academy, Navi Mumbai": "Dr DY Patil Sports Academy",
    "Punjab Cricket Association Stadium, Mohali, Chandigarh": "Punjab Cricket Association IS Bindra Stadium",
    "Sardar Patel Stadium, Motera, Ahmedabad": "Narendra Modi Stadium",
    "Maharaja Yadavindra Singh International Cricket Stadium, New Chandigarh": "Maharaja Yadavindra Singh Stadium, New Chandigarh",
    "Andhra Cricket Association-Visakhapatnam District Cricket Association Stadium, Visakhapatnam": "Dr YS Rajasekhara Reddy ACA-VDCA Cricket Stadium",
    "Sheikh Zayed Stadium, Abu Dhabi": "Sheikh Zayed Stadium",
    "Bharat Ratna Shri Atal Bihari Vajpayee Ekana Cricket Stadium, Lucknow": "Ekana Cricket Stadium",
}
CITY_FIX = {"Bangalore": "Bengaluru", "Navi Mumbai": "Mumbai"}


def season_year(s: str) -> int:
    """Cricsheet labels some seasons '2007/08', '2009/10', '2020/21'.
    IPL 2008 and IPL 2010 are named by the later year; IPL 2020 was played in the UAE in late 2020."""
    s = str(s)
    if "/" in s:
        a, _ = s.split("/")
        return int(a) + 1 if a in ("2007", "2009") else int(a)
    return int(s)


def parse_info(path: str) -> dict:
    d, teams, players, umpires = {}, [], [], []
    with open(path, newline="", encoding="utf-8") as f:
        for row in csv.reader(f):
            if len(row) < 3 or row[0] != "info":
                continue
            k, v = row[1], row[2:]
            if k == "team":
                teams.append(v[0])
            elif k == "player":
                players.append((v[0], v[1]))
            elif k == "umpire":
                umpires.append(v[0])
            elif k in ("target_runs", "target_overs"):
                d[k] = v[-1]
            elif k in ("registry",):
                continue
            else:
                d.setdefault(k, v[0])
    d["teams"] = teams
    d["players"] = players
    d["umpires"] = umpires
    return d


def main():
    info_files = sorted(glob.glob(os.path.join(RAW, "*_info.csv")))
    print(f"{len(info_files)} matches found")

    match_rows, player_rows = [], []
    for p in info_files:
        i = parse_info(p)
        mid = int(os.path.basename(p).split("_")[0])
        t1, t2 = (i["teams"] + [None, None])[:2]
        match_rows.append({
            "match_id": mid,
            "season": season_year(i.get("season", "0")),
            "date": pd.to_datetime(i.get("date", "").replace("/", "-"), errors="coerce"),
            "match_number": i.get("match_number"),
            "venue": i.get("venue"),
            "city": i.get("city"),
            "team1": t1, "team2": t2,
            "toss_winner": i.get("toss_winner"),
            "toss_decision": i.get("toss_decision"),
            "winner": i.get("winner"),
            "win_by_runs": i.get("winner_runs"),
            "win_by_wickets": i.get("winner_wickets"),
            "outcome": i.get("outcome"),
            "super_over_winner": i.get("eliminator") or i.get("bowl_out"),
            "method": i.get("method"),
            "player_of_match": i.get("player_of_match"),
            "target_runs": i.get("target_runs"),
            "umpire1": (i["umpires"] + [None, None])[0],
            "umpire2": (i["umpires"] + [None, None])[1],
        })
        for team, name in i["players"]:
            player_rows.append({"match_id": mid, "team": team, "player": name})

    m = pd.DataFrame(match_rows)
    players = pd.DataFrame(player_rows)

    # ---- deliveries
    frames = []
    for p in sorted(glob.glob(os.path.join(RAW, "*.csv"))):
        # only per-match files (<id>.csv). The zip also ships all_matches.csv, which repeats every
        # delivery and would double every statistic if it were read as well.
        if not re.fullmatch(r"\d+\.csv", os.path.basename(p)):
            continue
        frames.append(pd.read_csv(p, low_memory=False))
    d = pd.concat(frames, ignore_index=True)
    print(f"{len(d):,} raw deliveries from {len(frames)} match files")
    assert not d.duplicated().any(), "exact duplicate deliveries - is a combined file being read twice?"

    # ---- standardise names
    for col in ("team1", "team2", "toss_winner", "winner"):
        m[col] = m[col].replace(TEAM_MAP)
    for col in ("batting_team", "bowling_team"):
        d[col] = d[col].replace(TEAM_MAP)
    players["team"] = players["team"].replace(TEAM_MAP)
    m["venue"] = m["venue"].replace(VENUE_FIX)
    d["venue"] = d["venue"].replace(VENUE_FIX)
    m["city"] = m["city"].replace(CITY_FIX)
    # some venues lack a city in the source; recover it from the venue name
    m.loc[m["city"].isna(), "city"] = m.loc[m["city"].isna(), "venue"].map(
        lambda v: {"Sharjah Cricket Stadium": "Sharjah", "Dubai International Cricket Stadium": "Dubai",
                   "Sheikh Zayed Stadium": "Abu Dhabi"}.get(v)
    )

    for c in ("win_by_runs", "win_by_wickets", "target_runs"):
        m[c] = pd.to_numeric(m[c], errors="coerce")
    # Matches without a league match number are the knockout games (3 in 2008-09, 4 from 2010)
    m["is_playoff"] = m["match_number"].isna()
    m = m.sort_values(["season", "date", "match_id"]).reset_index(drop=True)
    # the final is the last knockout game of the season by date (match ids are not always in date order)
    po = m[m["is_playoff"]].sort_values(["season", "date", "match_id"])
    final_ids = set(po.groupby("season").tail(1)["match_id"])
    m["stage"] = np.where(~m["is_playoff"], "League", np.where(m["match_id"].isin(final_ids), "Final", "Playoff"))
    # ties settled by a super over: credit the super-over winner
    m["winner"] = m["winner"].fillna(m["super_over_winner"].replace(TEAM_MAP))
    m["result"] = np.select(
        [m["super_over_winner"].notna(), m["winner"].notna(), m["outcome"].fillna("") == "tie",
         m["outcome"].fillna("") == "no result"],
        ["tie (super over)", "win", "tie", "no result"], default="other")
    m["toss_winner_won_match"] = np.where(m["winner"].notna(), m["toss_winner"] == m["winner"], np.nan)
    m["bat_first_team"] = np.where(m["toss_decision"] == "bat", m["toss_winner"],
                                   np.where(m["toss_winner"] == m["team1"], m["team2"], m["team1"]))
    m["chased"] = np.where(m["winner"].notna(), m["winner"] != m["bat_first_team"], np.nan)

    # ---- delivery features
    d["season"] = d["season"].map(season_year)
    for c in ("wides", "noballs", "byes", "legbyes", "penalty"):
        d[c] = d[c].fillna(0)
    d["total_runs"] = d["runs_off_bat"] + d["extras"]
    d["is_legal"] = ((d["wides"] == 0) & (d["noballs"] == 0)).astype(int)
    d["over"] = np.floor(d["ball"]).astype(int)          # 0-indexed over number
    d["over_no"] = d["over"] + 1                           # 1..20 for humans
    d["phase"] = np.select([d["over"] <= 5, d["over"] <= 14], ["Powerplay", "Middle"], default="Death")
    d["is_super_over"] = d["innings"] > 2
    d["is_four"] = ((d["runs_off_bat"] == 4) & d["non_boundary"].isna()).astype(int)
    d["is_six"] = (d["runs_off_bat"] == 6).astype(int)
    d["is_dot"] = ((d["total_runs"] == 0) & (d["is_legal"] == 1)).astype(int)
    d["is_wicket"] = d["player_dismissed"].notna().astype(int)
    bowler_wkts = ["bowled", "caught", "caught and bowled", "lbw", "stumped", "hit wicket"]
    d["is_bowler_wicket"] = d["wicket_type"].isin(bowler_wkts).astype(int)
    # runs conceded by a bowler exclude byes, leg-byes and penalty runs
    d["bowler_runs"] = d["runs_off_bat"] + d["wides"] + d["noballs"]
    d["batter_ball_faced"] = (d["wides"] == 0).astype(int)  # wides are not balls faced
    d = d.drop(columns=["actual_delivery"], errors="ignore")

    d = d.merge(m[["match_id", "date"]], on="match_id", how="left")

    # ---- quality checks
    dq = {
        "matches": int(len(m)),
        "deliveries": int(len(d)),
        "seasons": f"{int(m.season.min())}-{int(m.season.max())}",
        "matches_per_season": {int(k): int(v) for k, v in m.groupby("season").size().items()},
        "duplicate_match_ids": int(m.match_id.duplicated().sum()),
        "matches_without_winner": int(m["winner"].isna().sum()),
        "results": m["result"].value_counts().to_dict(),
        "playoff_matches": int(m["is_playoff"].sum()),
        "teams": sorted(set(m.team1.dropna()) | set(m.team2.dropna())),
        "venues_after_cleaning": int(m.venue.nunique()),
        "missing_city": int(m.city.isna().sum()),
        "deliveries_without_match_info": int(d["date"].isna().sum()),
        "deliveries_without_matching_match_row": int((~d.match_id.isin(m.match_id)).sum()),
    }

    m.to_csv(os.path.join(OUT, "matches.csv"), index=False)
    d.to_csv(os.path.join(OUT, "deliveries.csv"), index=False)
    players.to_csv(os.path.join(OUT, "players.csv"), index=False)
    with open(os.path.join(OUT, "data_quality.json"), "w") as f:
        json.dump(dq, f, indent=2, default=str)
    print(json.dumps(dq, indent=2, default=str))


if __name__ == "__main__":
    main()
