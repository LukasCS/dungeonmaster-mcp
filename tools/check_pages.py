"""Checks the browser page in docs/ (the server and the MCP SDK in Pyodide, a client in the same tab).

    python tools/check_pages.py                      serve docs/ here and check it
    python tools/check_pages.py --url https://...    check the published page
    python tools/check_pages.py --shots DIR          also save a picture

The package dungeonmaster/ is copied into docs/py/ first, so the page runs the files of this repository. The check
compares the tools the page lists with the tools the server offers in Python, replays the 16 calls of the recorded
session (docs/session.json, from docs/session.md) and requires the recorded answers, and makes the server refuse an
impossible move.
"""
from __future__ import annotations

import argparse
import functools
import http.server
import shutil
import sys
import threading
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))


def copy_code() -> None:
    target = ROOT / "docs" / "py" / "dungeonmaster"
    target.mkdir(parents=True, exist_ok=True)
    for f in ("__init__.py", "server.py", "world.py", "adventure.py", "table.py"):
        shutil.copyfile(ROOT / "dungeonmaster" / f, target / f)


def serve():
    copy_code()
    handler = functools.partial(http.server.SimpleHTTPRequestHandler, directory=str(ROOT / "docs"))
    handler.log_message = lambda *a: None
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return f"http://127.0.0.1:{server.server_address[1]}/", server


def python_tools() -> list[str]:
    import asyncio

    from mcp import Client

    from dungeonmaster.server import create_server

    async def run():
        async with Client(create_server()) as client:
            return [t.name for t in (await client.list_tools()).tools]

    return asyncio.run(run())


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--url")
    parser.add_argument("--shots", type=Path)
    parser.add_argument("--channel", default=None)
    args = parser.parse_args()
    url, server = (args.url, None) if args.url else serve()
    want = python_tools()   # before Playwright: its sync API keeps an event loop running
    failures = []

    def check(ok: bool, what: str) -> None:
        print(("ok   " if ok else "FAIL ") + what)
        if not ok:
            failures.append(what)

    with sync_playwright() as p:
        browser = p.chromium.launch(channel=args.channel) if args.channel else p.chromium.launch()
        page = browser.new_page(viewport={"width": 1280, "height": 1100})
        errors = []
        page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
        page.on("pageerror", lambda e: errors.append(str(e)))
        response = page.goto(url)
        check(response is not None and response.status == 200, f"page answers 200 ({url})")
        page.wait_for_function("window.dmReady === true", timeout=300_000)
        print("     " + page.inner_text("#status"))
        in_tab = page.evaluate("window.dmTools")
        check(in_tab == want, f"tools/list in the tab gives the same {len(want)} tools as the server in Python")
        result = page.evaluate("window.dmReplay()")
        check(result["calls"] == 16 and result["same"] == 16, f"the recorded session replayed in the tab: {result['same']} of {result['calls']} answers as recorded")
        hp = page.inner_text("#party")
        check("Ana: 1/12 hp" in hp, "the players' screen shows Ana at 1/12 hp, as at the end of the recording: " + hp.strip()[:60])
        if args.shots:
            args.shots.mkdir(parents=True, exist_ok=True)
            page.screenshot(path=str(args.shots / "page.png"))
        refused = page.evaluate("window.dmCall('move', {who: 'Ana', to: 'Taproom'})")
        check(bool(refused["isError"]) and "is not next to" in refused["text"], "an impossible move is refused: " + refused["text"][:100])
        page.select_option("#tool", "roll")
        page.fill("#arg-dice", "2d6+1")
        page.click("#call")
        page.wait_for_timeout(1500)
        first = page.locator("#log .call").first.inner_text()
        check("2d6+1" in first and "refused" not in first, "a roll typed into the form is answered: " + first.replace("\n", " ")[:100])
        check(not errors, "no console errors" + ("" if not errors else ": " + " | ".join(errors[:3])))
        browser.close()
    if server:
        server.shutdown()
    print(f"{len(failures)} failed")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
