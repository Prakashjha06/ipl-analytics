# Rebuild everything from the raw Cricsheet files and open the dashboard.
# Usage (from the ipl-analytics folder):  powershell -ExecutionPolicy Bypass -File run_all.ps1
$ErrorActionPreference = "Stop"
python -I src/01_build_dataset.py
python -I src/02_analyze.py
python -I src/03_build_dashboard.py
python -I src/04_validate.py
Start-Process "dashboard/ipl_lens.html"
