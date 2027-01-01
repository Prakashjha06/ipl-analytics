"""Step 5 (optional) - regenerate the README screenshots with headless Chrome or Edge.

Run:  python -I src/05_screenshots.py
The dashboard's ?shot flag switches off animations so the images show final values.
"""
import os
import pathlib
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = ROOT / "screenshots"
OUT.mkdir(exist_ok=True)
URL = (ROOT / "dashboard" / "ipl_lens.html").as_uri()

CANDIDATES = [
    r"C:\Program Files\Google\Chrome\Application\chrome.exe",
    r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
    r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
    r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
]
browser = next((p for p in CANDIDATES if os.path.exists(p)), None)
if not browser:
    sys.exit("Chrome or Edge not found; edit CANDIDATES in src/05_screenshots.py")

# (tab, file name, window width, window height) - heights are set to the content height of each view
SHOTS = [("overview", "01_evolution", 1440, 2325), ("teams", "02_teams", 1440, 1750),
         ("players", "03_players", 1440, 1975), ("grounds", "04_grounds_toss", 1440, 2250),
         ("lab", "05_match_lab", 1440, 1065)]
for tab, name, w, h in SHOTS:
    target = OUT / f"{name}.png"
    subprocess.run([browser, "--headless=new", "--disable-gpu", "--hide-scrollbars",
                    "--force-device-scale-factor=1", f"--window-size={w},{h}", "--virtual-time-budget=4000",
                    f"--screenshot={target}", f"{URL}?shot#{tab}"], check=True,
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    print("wrote", target)
