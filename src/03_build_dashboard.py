"""Step 3 - bake data.json into the HTML template -> one self-contained dashboard file.

Run:  python -I src/03_build_dashboard.py
Open: dashboard/ipl_lens.html  (double-click, no server needed, works offline)
"""
import os

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
tpl = open(os.path.join(ROOT, "src", "dashboard_template.html"), encoding="utf-8").read()
data = open(os.path.join(ROOT, "dashboard", "data.json"), encoding="utf-8").read()
assert "__DATA__" in tpl
# "</" inside a <script> block would end it early
html = tpl.replace("__DATA__", data.replace("</", "<\\/"))
out = os.path.join(ROOT, "dashboard", "ipl_lens.html")
with open(out, "w", encoding="utf-8") as f:
    f.write(html)
print(f"wrote {out} ({len(html)/1e6:.2f} MB)")
