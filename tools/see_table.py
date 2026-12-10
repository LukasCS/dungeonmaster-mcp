"""Starts the server on the world of the recorded session with the players' screen switched on, opens the
screen in a headless Chrome, checks it and takes a picture. Stops the server afterwards.

Use: python tools/see_table.py      (needs: pip install playwright). Ends with exit code 1 when a check fails.
"""
import pathlib
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.request

from playwright.sync_api import sync_playwright

ROOT = pathlib.Path(__file__).resolve().parent.parent
PORT = 4141
checks = []


def check(name, good, detail=""):
    checks.append(good)
    print(("ok   " if good else "FAIL ") + name, detail)


with tempfile.TemporaryDirectory() as folder:
    save = pathlib.Path(folder) / "world.json"
    shutil.copy(ROOT / "examples" / "session-world.json", save)
    python = ROOT / ".venv" / ("Scripts/python.exe" if sys.platform == "win32" else "bin/python")
    # stdin stays open: the server speaks MCP there and ends when it closes.
    server = subprocess.Popen([str(python if python.exists() else sys.executable), "-m", "dungeonmaster", "--save", str(save), "--table", str(PORT)],
                              cwd=ROOT, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        for _ in range(50):
            try:
                urllib.request.urlopen(f"http://127.0.0.1:{PORT}/state.json", timeout=1)
                break
            except OSError:
                time.sleep(0.2)
        with sync_playwright() as p:
            browser = p.chromium.launch(channel="chrome", headless=True)
            page = browser.new_page(viewport={"width": 1120, "height": 820})
            errors = []
            page.on("pageerror", lambda e: errors.append(str(e)))
            page.goto(f"http://127.0.0.1:{PORT}/")
            page.wait_for_function("document.getElementById('journal').children.length > 5")
            check("the scene is the Flooded Passage", page.locator("#scene").inner_text().startswith("Flooded Passage"))
            check("the party shows Ana at 1 of 12 hit points", "Ana: 1/12 hp" in page.locator("#party").inner_text())
            check("the map marks the heroes", "[ @]" in page.locator("#map").inner_text())
            check("the journal shows the dice", page.locator("#journal li.roll").count() >= 5, f"{page.locator('#journal li.roll').count()} rolls")
            check("the secrets are not on the screen", "Sealed Ledger" not in page.inner_text("body") and "do not know" not in page.inner_text("body"))
            check("no errors on the page", not errors, str(errors))
            (ROOT / "docs").mkdir(exist_ok=True)
            page.screenshot(path=str(ROOT / "docs" / "table.png"))
            browser.close()
    finally:
        server.stdin.close()
        try:
            server.wait(timeout=10)
        except subprocess.TimeoutExpired:
            server.terminate()
sys.exit(0 if all(checks) else 1)
