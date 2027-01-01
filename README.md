# IPL Lens: 19 seasons of ball-by-ball analytics

**How has the IPL changed since 2008, which teams and players drove it, and what separates winning from losing?**

A Python data-analytics project: raw ball-by-ball files are cleaned into a relational dataset, analysed with pandas,
validated against known IPL records, and published as a single interactive dashboard that opens offline in any browser.

**Open the dashboard:** [`dashboard/ipl_lens.html`](dashboard/ipl_lens.html) (double-click; no server, no internet needed).

![Evolution view: the heartbeat ridgeline, KPIs, phases and key findings](screenshots/01_evolution.png)

## Numbers behind it
| | |
|---|---|
| Matches | 1,243 (IPL 2008 to 2026) |
| Deliveries analysed | 295,557 (regular innings; super overs excluded) |
| Players | 807 |
| Teams | 15 franchises, renames merged |
| Validation | 16 of 16 checks pass (`src/04_validate.py`) |

## Headline findings
Every number is computed in [`src/02_analyze.py`](src/02_analyze.py) and listed in [`docs/insights.md`](docs/insights.md).
- The average first-innings score rose from **159 (2008-10) to 190 (2024-26)**; 200+ totals went from 21 to 158.
- Sixes per match almost **doubled (9.8 to 18.2)** while fours barely moved.
- Powerplay run rate: **7.61 to 9.73**.
- The toss is close to a coin flip (**51.4%**), yet captains choosing to field went from 43% to 79%.
- Chasing a 200+ target succeeds only **24%** of the time; a 61+ powerplay batting first goes with a **65%** win rate.
- Home teams win **53%** versus 48.5% away. CSK and MI have five titles each.

These are associations in historical data, not proof of cause (for example the Impact Player rule from 2023 coincides with higher
scores, but the trend was already rising).

## The dashboard
Drag across the season timeline at the top to pick an era; every view recalculates from it.

| View | What is unique about it |
|---|---|
| **Evolution** | *Heartbeat ridgeline*: runs per over for all 19 seasons as stacked ridges, so the powerplay and death-over surge is visible at a glance. Scoreboard KPIs, sixes per match, phase run rates, hall of champions with cap winners. |
| **Teams** | *Dynasty grid*: position, playoffs and titles for every team and season. Team DNA radar (powerplay/middle/death batting and bowling vs the league), season path, head-to-head. |
| **Players** | Leaderboards (batting and bowling, 9 + 7 metrics, minimum-balls control), searchable player cards with phase profile and batter-vs-bowler nemesis tables, and a strike-rate vs average quadrant map. |
| **Grounds & Toss** | Venue bubble map (run-scoring vs chasing advantage), chase success by target, toss trends, and powerplay vs final total with r-squared. |
| **Match Lab** | Browse all 1,243 matches (closest finishes, biggest wins, highest totals) with a *worm chart* of every innings and wickets marked over by over. |

**Teams** (dynasty grid, team DNA radar, season path, rivalries)
![Teams view](screenshots/02_teams.png)

**Players** (leaderboards, player card with nemesis tables, batter map)
![Players view](screenshots/03_players.png)

**Grounds & Toss** (venue map, chase success, toss trends, powerplay vs total)
![Grounds and toss view](screenshots/04_grounds_toss.png)

**Match Lab** (worm chart for any of the 1,243 matches)
![Match Lab view](screenshots/05_match_lab.png)

No chart library is used: every chart is hand-written SVG and JavaScript, so the file is self-contained (about 1 MB including the data).

## Pipeline
```
data/raw/cricsheet/*.csv  --01-->  data/processed/{matches,deliveries,players}.csv
                          --02-->  season_summary, team_season, batting_season, bowling_season, batter_vs_bowler, innings (.csv)
                                   dashboard/data.json, docs/insights.md
                          --03-->  dashboard/ipl_lens.html
                          --04-->  16 validation checks
```
| Script | Job |
|---|---|
| `src/01_build_dataset.py` | Parse 1,243 match + info files, merge franchise renames, fix venue spellings and season labels, derive ball-level features (phase, boundaries, dots, bowler-credited wickets). |
| `src/02_analyze.py` | Season, team, player, venue and match aggregates; league tables with net run rate; insight generation; dashboard JSON. |
| `src/03_build_dashboard.py` | Bake the JSON into `src/dashboard_template.html`. |
| `src/04_validate.py` | Consistency checks and external checks against known records (175 by Gayle, 59 sixes in 2012, Kohli's 973 in 2016, SRH 287/3). |
| `src/05_screenshots.py` | Optional: regenerate the images in `screenshots/` with headless Chrome or Edge. |

## Run it
```powershell
python -m pip install -r requirements.txt
powershell -ExecutionPolicy Bypass -File run_all.ps1
```
The raw files come from Cricsheet's [IPL CSV download](https://cricsheet.org/downloads/ipl_csv2.zip); unzip them into `data/raw/cricsheet/`.

## Data issues found and fixed
- The zip also ships `all_matches.csv`, a copy of every delivery. Reading it alongside the per-match files **doubled every statistic** (Kohli at 18,672 runs). The loader now reads only `<id>.csv` files and the validator compares row counts to the raw files.
- Season labels `2007/08`, `2009/10` and `2020/21` are mapped to 2008, 2010 and 2020 (otherwise 2009 showed 117 matches and 2010 none).
- Several stadiums appear under two or three spellings (for example Chinnaswamy, Feroz Shah Kotla / Arun Jaitley, Motera / Narendra Modi); 41 venue names reduce to 37 grounds.
- Playoffs have no match number in the source; they are identified as matches without one, and the final is the last by date.
- Ties decided by a super over are credited to the super-over winner.

## Limits
- League position uses points then an approximate net run rate, so it can differ from the official table on ties; playoff qualification is taken from the actual fixtures.
- The Cricsheet data for 2008 is missing one league match.
- Player names are Cricsheet's short form (initials plus surname); two players sharing a short name would merge.
- "Team" shown next to a player is the team they scored or bowled most for in their best season within the chosen era.
- Data for 2026 is included as supplied by Cricsheet (released 3 Nov 2026).

## Data and licence
[Cricsheet](https://cricsheet.org) ball-by-ball data, released under the Open Data Commons Attribution License (ODC-By), see `data/raw/cricsheet/LICENSE.txt`. Credit Cricsheet if you redistribute.
