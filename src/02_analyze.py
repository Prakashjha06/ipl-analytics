"""Step 2 - analysis. Turns the clean ball-by-ball tables into aggregates, insights and dashboard data.

Input : data/processed/{matches,deliveries}.csv
Output: data/processed/*.csv (analysis tables), dashboard/data.json, docs/insights.md

Run:  python -I src/02_analyze.py
"""
import json
import os

import numpy as np
import pandas as pd

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
PROC = os.path.join(ROOT, "data", "processed")
DASH = os.path.join(ROOT, "dashboard")
DOCS = os.path.join(ROOT, "docs")
for p in (DASH, DOCS):
    os.makedirs(p, exist_ok=True)

TEAMS = {  # name: (short, colour, active_in_2026, home cities)
    "Chennai Super Kings": ("CSK", "#F9CD05", True, {"Chennai"}),
    "Mumbai Indians": ("MI", "#2E8BFF", True, {"Mumbai"}),
    "Kolkata Knight Riders": ("KKR", "#8E5BE8", True, {"Kolkata"}),
    "Royal Challengers Bengaluru": ("RCB", "#EF3B3B", True, {"Bengaluru"}),
    "Delhi Capitals": ("DC", "#3D7BFF", True, {"Delhi"}),
    "Punjab Kings": ("PBKS", "#FF5A5F", True, {"Chandigarh", "Mohali", "New Chandigarh", "Dharamsala"}),
    "Rajasthan Royals": ("RR", "#FF4FA3", True, {"Jaipur"}),
    "Sunrisers Hyderabad": ("SRH", "#FF8A1F", True, {"Hyderabad"}),
    "Gujarat Titans": ("GT", "#5BC7E8", True, {"Ahmedabad"}),
    "Lucknow Super Giants": ("LSG", "#2FD3C9", True, {"Lucknow"}),
    "Deccan Chargers": ("DEC", "#8892A6", False, {"Hyderabad"}),
    "Pune Warriors": ("PWI", "#6C7A96", False, {"Pune"}),
    "Gujarat Lions": ("GL", "#E0713A", False, {"Rajkot"}),
    "Rising Pune Supergiants": ("RPS", "#B07CC6", False, {"Pune"}),
    "Kochi Tuskers Kerala": ("KTK", "#C08E4B", False, {"Kochi"}),
}
TEAM_LIST = list(TEAMS)
TIDX = {t: i for i, t in enumerate(TEAM_LIST)}
PH = {"Powerplay": 0, "Middle": 1, "Death": 2}

m = pd.read_csv(os.path.join(PROC, "matches.csv"), parse_dates=["date"])
d = pd.read_csv(os.path.join(PROC, "deliveries.csv"), low_memory=False)
d = d[~d["is_super_over"]].copy()
d["out"] = (d["player_dismissed"].notna() & (d["wicket_type"] != "retired hurt")).astype(int)
d["bowler_dot"] = ((d["bowler_runs"] == 0) & (d["is_legal"] == 1)).astype(int)
d["ph"] = d["phase"].map(PH)
SEASONS = sorted(m["season"].unique().tolist())

# --------------------------------------------------------------------------- innings level
inn = (d.groupby(["match_id", "innings", "batting_team", "bowling_team"])
         .agg(runs=("total_runs", "sum"), balls=("is_legal", "sum"), wkts=("out", "sum"),
              sixes=("is_six", "sum"), fours=("is_four", "sum"), dots=("is_dot", "sum"))
         .reset_index())
inn = inn.merge(m[["match_id", "season", "venue", "stage", "winner", "method", "date"]], on="match_id")
inn["won"] = inn["winner"] == inn["batting_team"]

pp = d[d.ph == 0].groupby(["match_id", "innings"])["total_runs"].sum().rename("pp_runs")
dr = d[d.ph == 2].groupby(["match_id", "innings"])["total_runs"].sum().rename("death_runs")
inn = inn.merge(pp, on=["match_id", "innings"], how="left").merge(dr, on=["match_id", "innings"], how="left")

# --------------------------------------------------------------------------- season summary
def phase_share(df):
    t = df.groupby("season")["total_runs"].sum()
    return {k: (df[df.ph == v].groupby("season")["total_runs"].sum() / t) for k, v in PH.items()}

ss = pd.DataFrame(index=SEASONS)
ss.index.name = "season"
ss["matches"] = m.groupby("season").size()
ss["teams"] = inn.groupby("season")["batting_team"].nunique()
ss["runs"] = inn.groupby("season")["runs"].sum()
ss["balls"] = inn.groupby("season")["balls"].sum()
ss["run_rate"] = ss["runs"] / ss["balls"] * 6
ss["avg_inn1"] = inn[inn.innings == 1].groupby("season")["runs"].mean()
ss["avg_inn2"] = inn[inn.innings == 2].groupby("season")["runs"].mean()
ss["sixes"] = inn.groupby("season")["sixes"].sum()
ss["fours"] = inn.groupby("season")["fours"].sum()
ss["sixes_per_match"] = ss["sixes"] / ss["matches"]
ss["fours_per_match"] = ss["fours"] / ss["matches"]
ss["dot_pct"] = inn.groupby("season")["dots"].sum() / ss["balls"] * 100
ss["wkts_per_match"] = inn.groupby("season")["wkts"].sum() / ss["matches"]
ss["scores_200"] = inn[inn.runs >= 200].groupby("season").size()
ss["scores_200"] = ss["scores_200"].fillna(0).astype(int)
for k, s in phase_share(d).items():
    ss[f"share_{k.lower()}"] = s * 100
for k, v in PH.items():
    sub = d[d.ph == v].groupby("season").agg(r=("total_runs", "sum"), b=("is_legal", "sum"))
    ss[f"rr_{k.lower()}"] = sub["r"] / sub["b"] * 6
fin = m[m.stage == "Final"].set_index("season")
ss["champion"] = fin["winner"]
ss["runner_up"] = np.where(fin["winner"] == fin["team1"], fin["team2"], fin["team1"])
decided = m[m.winner.notna()]
ss["toss_field_pct"] = m.groupby("season").apply(lambda g: (g.toss_decision == "field").mean() * 100)
ss["chase_win_pct"] = decided.groupby("season").apply(lambda g: g.chased.astype(float).mean() * 100)
ss["toss_winner_win_pct"] = decided.groupby("season").apply(lambda g: g.toss_winner_won_match.astype(float).mean() * 100)

# --------------------------------------------------------------------------- batting & bowling
bi = (d.groupby(["striker", "season", "match_id", "innings"])
        .agg(runs=("runs_off_bat", "sum"), balls=("batter_ball_faced", "sum"), team=("batting_team", "first"))
        .reset_index())
bi_g = bi.groupby(["striker", "season"]).agg(
    inns=("runs", "size"), hs=("runs", "max"),
    f50=("runs", lambda s: int(((s >= 50) & (s < 100)).sum())), f100=("runs", lambda s: int((s >= 100).sum())),
    ducks=("runs", lambda s: int((s == 0).sum())))
core = d.groupby(["striker", "season"]).agg(runs=("runs_off_bat", "sum"), balls=("batter_ball_faced", "sum"),
                                              fours=("is_four", "sum"), sixes=("is_six", "sum"))
outs = d[d.out == 1].groupby(["player_dismissed", "season"]).size().rename("outs")
outs.index.names = ["striker", "season"]
phz = (d.groupby(["striker", "season", "ph"]).agg(r=("runs_off_bat", "sum"), b=("batter_ball_faced", "sum"))
         .unstack("ph", fill_value=0))
phz.columns = [f"{a}{b}" for a, b in phz.columns]
tcount = d.groupby(["striker", "season", "batting_team"]).size().rename("n").reset_index()
tmain = tcount.sort_values("n").groupby(["striker", "season"]).tail(1).set_index(["striker", "season"])["batting_team"]
bat = core.join(bi_g).join(outs).join(phz).join(tmain.rename("team")).fillna(0).reset_index()
bat = bat.rename(columns={"striker": "player", "r0": "pp_r", "b0": "pp_b", "r1": "mid_r", "b1": "mid_b",
                          "r2": "death_r", "b2": "death_b"})
for c in bat.columns:
    if c not in ("player", "team"):
        bat[c] = bat[c].astype(int)

bw_core = d.groupby(["bowler", "season"]).agg(balls=("is_legal", "sum"), runs=("bowler_runs", "sum"),
                                                 wkts=("is_bowler_wicket", "sum"), dots=("bowler_dot", "sum"),
                                                 sixes_c=("is_six", "sum"), fours_c=("is_four", "sum"))
bw_inn = (d.groupby(["bowler", "season", "match_id"]).agg(w=("is_bowler_wicket", "sum")).reset_index()
            .groupby(["bowler", "season"]).agg(inns=("w", "size"), w4=("w", lambda s: int((s >= 4).sum()))))
bw_ph = (d.groupby(["bowler", "season", "ph"]).agg(r=("bowler_runs", "sum"), b=("is_legal", "sum"),
                                                     w=("is_bowler_wicket", "sum")).unstack("ph", fill_value=0))
bw_ph.columns = [f"{a}{b}" for a, b in bw_ph.columns]
tc = d.groupby(["bowler", "season", "bowling_team"]).size().rename("n").reset_index()
tmb = tc.sort_values("n").groupby(["bowler", "season"]).tail(1).set_index(["bowler", "season"])["bowling_team"]
bowl = bw_core.join(bw_inn).join(bw_ph).join(tmb.rename("team")).fillna(0).reset_index().rename(
    columns={"bowler": "player", "b0": "pp_b", "r0": "pp_r", "w0": "pp_w", "b1": "mid_b", "r1": "mid_r", "w1": "mid_w",
             "b2": "death_b", "r2": "death_r", "w2": "death_w"})
for c in bowl.columns:
    if c not in ("player", "team"):
        bowl[c] = bowl[c].astype(int)

# batter vs bowler matchups (all seasons)
mu = d.groupby(["striker", "bowler"]).agg(balls=("batter_ball_faced", "sum"), runs=("runs_off_bat", "sum"))
mu_out = (d[(d.is_bowler_wicket == 1) & (d.player_dismissed == d.striker)]
          .groupby(["striker", "bowler"]).size().rename("outs"))
mu = mu.join(mu_out).fillna(0).astype(int)
mu = mu[mu.balls >= 24].reset_index()

# --------------------------------------------------------------------------- team season table
tm = pd.concat([m.assign(team=m.team1, opp=m.team2), m.assign(team=m.team2, opp=m.team1)], ignore_index=True)
tm["win"] = (tm["winner"] == tm["team"]).astype(int)
tm["loss"] = (tm["winner"].notna() & (tm["winner"] != tm["team"])).astype(int)
tm["nr"] = tm["winner"].isna().astype(int)
tm["home"] = tm.apply(lambda r: r["city"] in TEAMS[r["team"]][3], axis=1)
tm["bat_first"] = (tm["bat_first_team"] == tm["team"]).astype(int)

lg = tm[tm.stage == "League"]
ts = lg.groupby(["season", "team"]).agg(played=("win", "size"), won=("win", "sum"), lost=("loss", "sum"),
                                         nr=("nr", "sum")).reset_index()
ts["points"] = ts["won"] * 2 + ts["nr"]

# net run rate (league matches without D/L)
li = inn[(inn.stage == "League") & inn.method.isna()].copy()
li["overs"] = np.where(li["wkts"] >= 10, 20, li["balls"] / 6)
a = li[["match_id", "innings", "batting_team", "runs", "overs", "season"]].rename(columns={"batting_team": "team"})
b = li[["match_id", "bowling_team", "runs", "overs"]].rename(
    columns={"bowling_team": "team", "runs": "runs_against", "overs": "overs_against"})
nrr = a.merge(b, on=["match_id", "team"])  # a = the team batting; b = the same team's bowling innings
nrr = nrr.groupby(["season", "team"]).agg(rf=("runs", "sum"), of=("overs", "sum"),
                                           ra=("runs_against", "sum"), oa=("overs_against", "sum")).reset_index()
nrr["nrr"] = nrr["rf"] / nrr["of"] - nrr["ra"] / nrr["oa"]
ts = ts.merge(nrr[["season", "team", "nrr"]], on=["season", "team"], how="left")
ts["nrr"] = ts["nrr"].fillna(0)
ts = ts.sort_values(["season", "points", "nrr"], ascending=[True, False, False])
ts["pos"] = ts.groupby("season").cumcount() + 1
po_teams = set(map(tuple, tm[tm.is_playoff][["season", "team"]].drop_duplicates().values))
ts["playoff"] = [int((s, t) in po_teams) for s, t in zip(ts["season"], ts["team"])]
champ = set(map(tuple, m[m.stage == "Final"][["season", "winner"]].values))
ts["champion"] = [int((s, t) in champ) for s, t in zip(ts["season"], ts["team"])]
allm = tm.groupby(["season", "team"]).agg(m_all=("win", "size"), w_all=("win", "sum")).reset_index()
ts = ts.merge(allm, on=["season", "team"])

# team-phase (batting & bowling) per season
tb = d.groupby(["season", "batting_team", "ph"]).agg(bat_r=("total_runs", "sum"), bat_b=("is_legal", "sum"),
                                                     bat_w=("out", "sum"), sixes=("is_six", "sum")).reset_index()
tbw = d.groupby(["season", "bowling_team", "ph"]).agg(bowl_r=("bowler_runs", "sum"), bowl_b=("is_legal", "sum"),
                                                      bowl_w=("out", "sum")).reset_index()
tph = tb.rename(columns={"batting_team": "team"}).merge(tbw.rename(columns={"bowling_team": "team"}),
                                                        on=["season", "team", "ph"], how="outer").fillna(0)

# batting first / chasing splits per team-season
bf = tm[tm.winner.notna()].groupby(["season", "team", "bat_first"]).agg(n=("win", "size"), w=("win", "sum")).reset_index()

# head to head (season x pair)
h2h = []
for (s, a_, b_), g in m[m.winner.notna()].assign(
        a=lambda x: np.where(x.team1 < x.team2, x.team1, x.team2),
        b=lambda x: np.where(x.team1 < x.team2, x.team2, x.team1)).groupby(["season", "a", "b"]):
    h2h.append([int(s), TIDX[a_], TIDX[b_], int((g.winner == a_).sum()), int((g.winner == b_).sum())])

# --------------------------------------------------------------------------- venues & toss & chase
VEN = sorted(m["venue"].unique())
VIDX = {v: i for i, v in enumerate(VEN)}
vcity = m.groupby("venue")["city"].agg(lambda s: s.mode().iat[0]).to_dict()
vs = []
for (s, v), g in m.groupby(["season", "venue"]):
    i1 = inn[(inn.match_id.isin(g.match_id)) & (inn.innings == 1)]
    i2 = inn[(inn.match_id.isin(g.match_id)) & (inn.innings == 2)]
    dec = g[g.winner.notna()]
    vs.append([int(s), VIDX[v], len(g), int(i1.runs.sum()), len(i1), int(i2.runs.sum()), len(i2),
               int(dec.chased.astype(float).sum()), len(dec), int(i1.sixes.sum() + i2.sixes.sum()),
               int((g.toss_decision == "field").sum())])

BUCKETS = [(0, 140, "<140"), (140, 160, "140-159"), (160, 180, "160-179"), (180, 200, "180-199"), (200, 999, "200+")]
i1 = inn[inn.innings == 1][["match_id", "season", "runs"]].rename(columns={"runs": "t1"})
ch = m[m.winner.notna() & m.method.isna()].merge(i1, on=["match_id", "season"])
chase_rows = []
for s, g in ch.groupby("season"):
    for k, (lo, hi, _) in enumerate(BUCKETS):
        gg = g[(g.t1 >= lo) & (g.t1 < hi)]
        chase_rows.append([int(s), k, len(gg), int(gg.chased.astype(float).sum())])

# --------------------------------------------------------------------------- over-by-over & matches
ov = d.groupby(["season", "over"]).agg(r=("total_runs", "sum"), w=("out", "sum")).reset_index()
ninn = inn.groupby("season").size()
overs = {int(s): [[round(float(g.loc[g.over == o, "r"].sum() / ninn[s]), 3),
                   round(float(g.loc[g.over == o, "w"].sum() / ninn[s]), 3)] for o in range(20)]
         for s, g in ov.groupby("season")}

per_over = d.groupby(["match_id", "innings", "over"]).agg(r=("total_runs", "sum"), w=("out", "sum"))
pov = {}
for (mid, i), g in per_over.groupby(level=[0, 1]):
    r = [0] * 20
    w = [0] * 20
    for (_, _, o), row in g.iterrows():
        if 0 <= o < 20:
            r[o] = int(row["r"])
            w[o] = int(row["w"])
    pov[(mid, i)] = (r, w)

inn_idx = inn.set_index(["match_id", "innings"])
mrows = []
for r in m.sort_values(["date", "match_id"]).itertuples():
    sc, wr, ww, pps, drs = [], [], [], [], []
    bat_order = []
    for i in (1, 2):
        if (r.match_id, i) not in inn_idx.index:
            sc.append([0, 0, 0]); wr.append([0] * 20); ww.append([0] * 20); pps.append(0); drs.append(0)
            bat_order.append(-1)
            continue
        row = inn_idx.loc[(r.match_id, i)]
        sc.append([int(row.runs), int(row.wkts), int(row.balls)])
        wr.append(pov[(r.match_id, i)][0]); ww.append(pov[(r.match_id, i)][1])
        pps.append(int(0 if pd.isna(row.pp_runs) else row.pp_runs)); drs.append(int(0 if pd.isna(row.death_runs) else row.death_runs))
        bat_order.append(TIDX[row.batting_team])
    # abandoned matches can have a missing innings: fall back to the two listed teams
    if -1 in bat_order:
        pair = [TIDX[r.bat_first_team], TIDX[r.team2 if r.bat_first_team == r.team1 else r.team1]]
        bat_order = pair if bat_order == [-1, -1] else [pair[0] if bat_order[0] == -1 else bat_order[0],
                                                          pair[1] if bat_order[1] == -1 else bat_order[1]]
    if r.result == "tie (super over)":
        margin = "tie - won in Super Over"
    elif r.result == "no result":
        margin = "no result"
    elif not pd.isna(r.win_by_runs):
        margin = f"by {int(r.win_by_runs)} runs"
    elif not pd.isna(r.win_by_wickets):
        margin = f"by {int(r.win_by_wickets)} wickets"
    else:
        margin = ""
    if isinstance(r.method, str):
        margin += " (D/L)"
    mrows.append({
        "id": int(r.match_id), "s": int(r.season), "d": r.date.strftime("%Y-%m-%d"),
        "t": bat_order, "w": TIDX[r.winner] if isinstance(r.winner, str) else -1, "mg": margin,
        "rb": None if pd.isna(r.win_by_runs) else int(r.win_by_runs),
        "wk": None if pd.isna(r.win_by_wickets) else int(r.win_by_wickets),
        "v": VIDX[r.venue], "pom": r.player_of_match if isinstance(r.player_of_match, str) else "",
        "tw": TIDX[r.toss_winner], "td": r.toss_decision[0], "st": r.stage[0],  # L / P / F
        "sc": sc, "pp": pps, "dr": drs, "wr": wr, "ww": ww,
    })

# --------------------------------------------------------------------------- insights (every number computed)
ins = []
F = lambda x, n=1: f"{x:.{n}f}"
early, late = [2008, 2009, 2010], SEASONS[-3:]
e_inn1 = inn[(inn.innings == 1) & inn.season.isin(early)].runs.mean()
l_inn1 = inn[(inn.innings == 1) & inn.season.isin(late)].runs.mean()
ins.append(dict(tag="Scoring", big=f"+{F(l_inn1 - e_inn1, 0)}", unit="runs per 1st innings",
                head="The par score has exploded",
                body=f"The average first-innings total rose from {F(e_inn1,0)} in 2008-10 to {F(l_inn1,0)} in {late[0]}-{late[-1]}. "
                     f"Scores of 200+ went from {int(ss.loc[early,'scores_200'].sum())} innings in the first three seasons to {int(ss.loc[late,'scores_200'].sum())} in the last three."))

e6, l6 = ss.loc[early, "sixes_per_match"].mean(), ss.loc[late, "sixes_per_match"].mean()
ins.append(dict(tag="Power hitting", big=f"{F(l6/e6,1)}x", unit="more sixes per match",
                head="Six-hitting is the new currency",
                body=f"Matches averaged {F(e6)} sixes in 2008-10 and {F(l6)} in {late[0]}-{late[-1]}. "
                     f"Fours barely moved ({F(ss.loc[early,'fours_per_match'].mean())} to {F(ss.loc[late,'fours_per_match'].mean())} per match), so the growth is all in clearing the rope."))

e_d, l_d = ss.loc[early, "share_death"].mean(), ss.loc[late, "share_death"].mean()
e_p, l_p = ss.loc[early, "share_powerplay"].mean(), ss.loc[late, "share_powerplay"].mean()
ins.append(dict(tag="Phases", big=f"{F(l_p,0)}%", unit="of runs in the powerplay",
                head="Teams now attack from ball one",
                body=f"The powerplay share of all runs moved from {F(e_p)}% to {F(l_p)}%, and the death overs from {F(e_d)}% to {F(l_d)}%. "
                     f"Powerplay run rate: {F(ss.loc[early,'rr_powerplay'].mean(),2)} then, {F(ss.loc[late,'rr_powerplay'].mean(),2)} now."))

dec = m[m.winner.notna()]
tw = dec.toss_winner_won_match.astype(float).mean() * 100
fe = m[m.season.isin(early)].toss_decision.eq("field").mean() * 100
fl = m[m.season.isin(late)].toss_decision.eq("field").mean() * 100
ins.append(dict(tag="Toss", big=f"{F(tw)}%", unit="toss winners win the match",
                head="The toss is close to a coin flip",
                body=f"Across {len(dec)} decided matches the toss winner won {F(tw)}% of the time. "
                     f"Captains have changed their mind though: {F(fe,0)}% chose to field in 2008-10, {F(fl,0)}% in {late[0]}-{late[-1]}. "
                     f"Chasing teams won {F(dec.chased.astype(float).mean()*100)}% overall."))

i1p = inn[(inn.innings == 1) & inn.winner.notna() & inn.method.isna()].copy()
i1p["b"] = pd.cut(i1p.pp_runs, [-1, 40, 50, 60, 200], labels=["<=40", "41-50", "51-60", "61+"])
ppw = i1p.groupby("b", observed=True)["won"].agg(["mean", "size"])
ins.append(dict(tag="Powerplay", big=f"{F(ppw.loc['61+','mean']*100,0)}%", unit="win rate with 61+ in PP (bat 1st)",
                head="A flying powerplay is worth a lot",
                body=f"Batting first, teams scoring 61+ in the first six overs won {F(ppw.loc['61+','mean']*100)}% of {int(ppw.loc['61+','size'])} matches, "
                     f"against {F(ppw.loc['<=40','mean']*100)}% when held to 40 or fewer. An association, not proof: good teams also start well."))

cr = ch.copy()
cr["b"] = pd.cut(cr.t1, [0, 140, 160, 180, 200, 999], labels=[b[2] for b in BUCKETS], right=False)
crs = cr.groupby("b", observed=True)["chased"].agg(lambda s: s.astype(float).mean() * 100)
ins.append(dict(tag="Chasing", big=f"{F(crs.loc['200+'],0)}%", unit="chase success vs 200+ target",
                head="Big totals are still brutal to chase",
                body=f"Chasers won {F(crs.loc['<140'],0)}% against <140, {F(crs.loc['160-179'],0)}% against 160-179 and {F(crs.loc['200+'],0)}% against 200+ "
                     f"(non-D/L matches). Defending a big total is still the better bet."))

tmm = tm[tm.winner.notna()]
hw = tmm[tmm.home].win.mean() * 100
aw = tmm[~tmm.home].win.mean() * 100
hm = tmm[tmm.home].groupby("team").win.agg(["mean", "size"])
hm = hm[hm["size"] >= 30].sort_values("mean", ascending=False)
ins.append(dict(tag="Home edge", big=f"{F(hw,0)}%", unit="win rate at home",
                head="Home advantage is real but modest",
                body=f"Teams won {F(hw)}% of matches in their home city versus {F(aw)}% elsewhere (neutral venues, such as the 2020 UAE season, count as away). "
                     f"Strongest fortress: {TEAMS[hm.index[0]][0]} at {F(hm.iloc[0]['mean']*100,0)}% ({int(hm.iloc[0]['size'])} home games)."))

titles = m[m.stage == "Final"].winner.value_counts()
po_cnt = tm[tm.is_playoff].groupby("team").season.nunique().sort_values(ascending=False)
wr_all = tm[tm.winner.notna()].groupby("team").win.agg(["mean", "size"])
wr_all = wr_all[wr_all["size"] >= 100].sort_values("mean", ascending=False)
ins.append(dict(tag="Dynasties", big=f"{int(titles.iloc[0])}", unit=f"titles - {TEAMS[titles.index[0]][0]} lead" + (" (tied with " + TEAMS[titles.index[1]][0] + ")" if titles.iloc[0] == titles.iloc[1] else ""),
                head="Two franchises own the trophy cabinet",
                body=f"{TEAMS[titles.index[0]][0]} have {int(titles.iloc[0])} titles, {TEAMS[titles.index[1]][0]} {int(titles.iloc[1])}. "
                     f"Best win rate (100+ matches): {TEAMS[wr_all.index[0]][0]} at {F(wr_all.iloc[0]['mean']*100)}%. "
                     f"Most playoff seasons: {TEAMS[po_cnt.index[0]][0]} with {int(po_cnt.iloc[0])}. {len(set(m[m.stage=='Final'].winner))} different champions in {len(SEASONS)} seasons."))

close = dec[((dec.win_by_runs <= 10) | (dec.win_by_wickets <= 2))]
last_over = inn[(inn.innings == 2)].merge(ch[["match_id"]], on="match_id")
ins.append(dict(tag="Thrillers", big=f"{F(len(close)/len(dec)*100,0)}%", unit="of matches go to the wire",
                head=f"About one match in {round(len(dec)/len(close))} goes to the wire",
                body=f"{len(close)} of {len(dec)} decided matches ended by 10 runs or fewer, or by 2 wickets or fewer. "
                     f"{int((m.result=='tie (super over)').sum())} matches were tied and needed a Super Over."))

dotp0, dotp1 = ss.loc[early, "dot_pct"].mean(), ss.loc[late, "dot_pct"].mean()
ins.append(dict(tag="Bowling", big=f"{F(dotp1,0)}%", unit="balls are dots now",
                head="Fewer dot balls, same number of wickets",
                body=f"Dot-ball share fell from {F(dotp0)}% in 2008-10 to {F(dotp1)}% in {late[0]}-{late[-1]}. "
                     f"Wickets per match moved from {F(ss.loc[early,'wkts_per_match'].mean(),1)} to {F(ss.loc[late,'wkts_per_match'].mean(),1)}: batters take more risk, but bowlers are not collecting many more wickets."))

pre = inn[(inn.innings == 1) & inn.season.between(2019, 2022)].runs.mean()
post = inn[(inn.innings == 1) & (inn.season >= 2023)].runs.mean()
ins.append(dict(tag="Impact Player", big=f"+{F(post-pre,0)}", unit="runs in 1st innings since 2023",
                head="The Impact Player era: higher totals",
                body=f"First-innings average was {F(pre,0)} in 2019-22 and {F(post,0)} from 2023, the seasons played with the Impact Player substitute. "
                     f"Correlation, not causation: the trend was already rising, and batting-friendly pitches and rules matter too."))

vstat = []
for v, g in inn[inn.innings == 1].groupby("venue"):
    if len(g) >= 25:
        vstat.append((v, g.runs.mean(), len(g)))
vstat.sort(key=lambda x: x[1])
ins.append(dict(tag="Venues", big=f"{F(vstat[-1][1],0)}", unit=f"avg 1st inns at {vstat[-1][0].split(',')[0]}",
                head="Where the runs flow",
                body=f"Among grounds with 25+ matches, {vstat[-1][0]} is the highest scoring ({F(vstat[-1][1],0)} average first innings) and "
                     f"{vstat[0][0]} the lowest ({F(vstat[0][1],0)}), a gap of {F(vstat[-1][1]-vstat[0][1],0)} runs."))

bt = bat.groupby("player").agg(runs=("runs", "sum"), balls=("balls", "sum"), sixes=("sixes", "sum"),
                                outs=("outs", "sum"), f100=("f100", "sum"), d_r=("death_r", "sum"), d_b=("death_b", "sum"))
bt["avg"] = bt.runs / bt.outs.replace(0, np.nan)
bt["sr"] = bt.runs / bt.balls * 100
bt["d_sr"] = bt.d_r / bt.d_b.replace(0, np.nan) * 100
top = bt.sort_values("runs", ascending=False)
six = bt.sort_values("sixes", ascending=False)
best_d = bt[bt.d_b >= 400].sort_values("d_sr", ascending=False)
ins.append(dict(tag="Batters", big=f"{int(top.runs.iloc[0]):,}", unit=f"IPL runs - {top.index[0]}",
                head="The run machines",
                body=f"{top.index[0]} leads the all-time run charts with {int(top.runs.iloc[0]):,} runs; {top.index[1]} ({int(top.runs.iloc[1]):,}) and {top.index[2]} ({int(top.runs.iloc[2]):,}) follow. "
                     f"Most sixes: {six.index[0]} ({int(six.sixes.iloc[0])}). Best death-overs strike rate (400+ balls): {best_d.index[0]} at {F(best_d.d_sr.iloc[0],0)}."))

bo = bowl.groupby("player").agg(wkts=("wkts", "sum"), balls=("balls", "sum"), runs=("runs", "sum"),
                                  d_b=("death_b", "sum"), d_r=("death_r", "sum"), d_w=("death_w", "sum"))
bo["econ"] = bo.runs / bo.balls * 6
bo["d_econ"] = bo.d_r / bo.d_b.replace(0, np.nan) * 6
tw_ = bo.sort_values("wkts", ascending=False)
best_de = bo[bo.d_b >= 300].sort_values("d_econ")
ins.append(dict(tag="Bowlers", big=f"{int(tw_.wkts.iloc[0])}", unit=f"IPL wickets - {tw_.index[0]}",
                head="The wicket-takers",
                body=f"{tw_.index[0]} has {int(tw_.wkts.iloc[0])} wickets, then {tw_.index[1]} ({int(tw_.wkts.iloc[1])}) and {tw_.index[2]} ({int(tw_.wkts.iloc[2])}). "
                     f"Best death-over economy (300+ balls): {best_de.index[0]} at {F(best_de.d_econ.iloc[0],2)}."))

dis = d[d.out == 1].wicket_type.value_counts(normalize=True) * 100
ins.append(dict(tag="Dismissals", big=f"{F(dis['caught'],0)}%", unit="of wickets are catches",
                head="Catch it and you win it",
                body=f"Catches (including caught-and-bowled {F(dis['caught and bowled'],1)}%) account for {F(dis['caught']+dis['caught and bowled'],0)}% of dismissals; "
                     f"bowled {F(dis['bowled'],0)}%, run out {F(dis['run out'],0)}%, lbw {F(dis['lbw'],0)}%, stumped {F(dis['stumped'],1)}%."))

# --------------------------------------------------------------------------- write tables
ss.reset_index().round(3).to_csv(os.path.join(PROC, "season_summary.csv"), index=False)
ts.round(3).to_csv(os.path.join(PROC, "team_season.csv"), index=False)
bat.to_csv(os.path.join(PROC, "batting_season.csv"), index=False)
bowl.to_csv(os.path.join(PROC, "bowling_season.csv"), index=False)
mu.to_csv(os.path.join(PROC, "batter_vs_bowler.csv"), index=False)
inn.to_csv(os.path.join(PROC, "innings.csv"), index=False)

# --------------------------------------------------------------------------- dashboard json
PL = sorted(set(bat.player) | set(bowl.player) | set(mu.striker) | set(mu.bowler))
PIDX = {p: i for i, p in enumerate(PL)}

def rows(df, cols):
    return [[(x.item() if hasattr(x, "item") else x) for x in r] for r in df[cols].itertuples(index=False, name=None)]

bat_cols = ["season", "inns", "runs", "balls", "fours", "sixes", "outs", "hs", "f50", "f100", "ducks",
            "pp_r", "pp_b", "mid_r", "mid_b", "death_r", "death_b"]
bowl_cols = ["season", "inns", "balls", "runs", "wkts", "dots", "sixes_c", "fours_c", "w4",
             "pp_b", "pp_r", "pp_w", "mid_b", "mid_r", "mid_w", "death_b", "death_r", "death_w"]
bat["pi"] = bat.player.map(PIDX); bat["ti"] = bat.team.map(TIDX)
bowl["pi"] = bowl.player.map(PIDX); bowl["ti"] = bowl.team.map(TIDX)
mu["si"] = mu.striker.map(PIDX); mu["bi"] = mu.bowler.map(PIDX)
tph["ti"] = tph.team.map(TIDX)
ts["ti"] = ts.team.map(TIDX)
bf["ti"] = bf.team.map(TIDX)

season_out = []
for s in SEASONS:
    r = ss.loc[s]
    orange = bat[bat.season == s].sort_values("runs", ascending=False).iloc[0]
    purple = bowl[bowl.season == s].sort_values(["wkts", "runs"], ascending=[False, True]).iloc[0]
    season_out.append({
        "s": int(s), "matches": int(r.matches), "teams": int(r.teams), "runs": int(r.runs), "rr": round(r.run_rate, 3),
        "a1": round(r.avg_inn1, 2), "a2": round(r.avg_inn2, 2), "six": int(r.sixes), "four": int(r.fours),
        "spm": round(r.sixes_per_match, 2), "fpm": round(r.fours_per_match, 2), "dot": round(r.dot_pct, 2),
        "wpm": round(r.wkts_per_match, 2), "s200": int(r.scores_200),
        "rrp": round(r.rr_powerplay, 3), "rrm": round(r.rr_middle, 3), "rrd": round(r.rr_death, 3),
        "shp": round(r.share_powerplay, 2), "shm": round(r.share_middle, 2), "shd": round(r.share_death, 2),
        "champ": TIDX[r.champion], "ru": TIDX[r.runner_up],
        "tf": round(r.toss_field_pct, 1), "cw": round(r.chase_win_pct, 1), "tww": round(r.toss_winner_win_pct, 1),
        "orange": [orange.player, int(orange.runs), TIDX[orange.team]],
        "purple": [purple.player, int(purple.wkts), TIDX[purple.team]],
    })

payload = {
    "meta": {"matches": int(len(m)), "balls": int(len(d)), "seasons": [SEASONS[0], SEASONS[-1]], "players": len(PL),
             "source": "Cricsheet ball-by-ball data (ODC-By)"},
    "teams": [{"n": t, "s": TEAMS[t][0], "c": TEAMS[t][1], "a": TEAMS[t][2]} for t in TEAM_LIST],
    "players": PL,
    "venues": [{"n": v, "c": vcity[v]} for v in VEN],
    "seasons": season_out,
    "overs": overs,
    "teamSeason": {"cols": ["season", "ti", "played", "won", "lost", "nr", "points", "nrr", "pos", "playoff", "champion", "m_all", "w_all"],
                   "rows": rows(ts, ["season", "ti", "played", "won", "lost", "nr", "points", "nrr", "pos", "playoff", "champion", "m_all", "w_all"])},
    "teamPhase": {"cols": ["season", "ti", "ph", "bat_r", "bat_b", "bat_w", "sixes", "bowl_r", "bowl_b", "bowl_w"],
                  "rows": rows(tph, ["season", "ti", "ph", "bat_r", "bat_b", "bat_w", "sixes", "bowl_r", "bowl_b", "bowl_w"])},
    "batFirst": rows(bf, ["season", "ti", "bat_first", "n", "w"]),
    "h2h": h2h,
    "bat": {"cols": ["pi", "ti"] + bat_cols, "rows": rows(bat, ["pi", "ti"] + bat_cols)},
    "bowl": {"cols": ["pi", "ti"] + bowl_cols, "rows": rows(bowl, ["pi", "ti"] + bowl_cols)},
    "matchups": rows(mu, ["si", "bi", "balls", "runs", "outs"]),
    "venueSeason": vs,
    "chase": {"buckets": [b[2] for b in BUCKETS], "rows": chase_rows},
    "matches": mrows,
    "insights": ins,
}
with open(os.path.join(DASH, "data.json"), "w", encoding="utf-8") as f:
    json.dump(payload, f, separators=(",", ":"), default=lambda o: o.item() if hasattr(o, "item") else str(o))

with open(os.path.join(DOCS, "insights.md"), "w", encoding="utf-8") as f:
    f.write("# IPL insights (2008-%d)\n\nEvery figure below is computed by `src/02_analyze.py` from the cleaned Cricsheet data. "
            "Super overs are excluded from all batting, bowling and run-rate numbers. "
            "Findings are associations in historical data, not proof of cause.\n\n" % SEASONS[-1])
    for i, x in enumerate(ins, 1):
        f.write(f"## {i}. {x['head']}  \n**{x['big']}** {x['unit']}  \n\n{x['body']}\n\n")

size = os.path.getsize(os.path.join(DASH, "data.json")) / 1e6
print(f"data.json {size:.2f} MB | players {len(PL)} | bat rows {len(bat)} | bowl rows {len(bowl)} | matchups {len(mu)} | matches {len(mrows)}")
for x in ins:
    print(f"- [{x['tag']}] {x['big']} {x['unit']} :: {x['head']}\n    {x['body']}")
