#!/usr/bin/env python3
"""Check embedded browser JavaScript before deploying Brigarde AI.

Requires only Python and Node.js. Invoked by GitHub Actions, not PebbleHost.
"""
from pathlib import Path
import re
import subprocess
import tempfile

source = Path(__file__).with_name("bot.py").read_text(encoding="utf-8")
html_match = re.search(r"HTML_PAGE\s*=\s*r'''([\s\S]*?)'''", source)
if not html_match:
    raise SystemExit("ERROR: HTML_PAGE template missing.")

html = html_match.group(1)
scripts = re.findall(r"<script[^>]*>([\s\S]*?)</script>", html)
if len(scripts) != 1:
    raise SystemExit(f"ERROR: Expected one main UI script, found {len(scripts)}.")

javascript = scripts[0]
required = (
    "async function init()",
    "async function sendMessage()",
    "async function createGeneratedImage()",
    "function downloadGeneratedImage()",
    "async function secureDownload(path,filename)",
    "init();",
)
missing = [item for item in required if item not in javascript]
if missing:
    raise SystemExit(f"ERROR: Missing browser helpers: {missing}")

with tempfile.TemporaryDirectory() as folder:
    file = Path(folder) / "brigarde_frontend.js"
    file.write_text(javascript, encoding="utf-8")
    check = subprocess.run(
        ["node", "--check", str(file)],
        capture_output=True, text=True, timeout=15,
    )
    if check.returncode:
        raise SystemExit("Frontend JavaScript syntax error:\n" + check.stderr)

print("Brigarde AI frontend JavaScript: OK")
