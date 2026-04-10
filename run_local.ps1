# ==============================================================================
# File: run_local.ps1
# Description: PowerShell script to run the Time Entry Portal locally for development.
# Author: Roo Code / Elite Python Architect
# Version: 2.0.0
# Date: 2026-04-10
# Notes: Sets environment variables for local mock database usage.
# ==============================================================================

$env:LOCAL_TESTING="true"
$env:PORT="8080"
pip install -r requirements.txt
python main.py
