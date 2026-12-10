"""The table screen: a small web page for the players that shows the map, the party and the journal while the
AI runs the game in the chat. It reads the same world the MCP tools change, and can change nothing itself."""
from __future__ import annotations

import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

PAGE = """<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>DungeonMaster: the table</title>
<style>
  body { margin: 0; background: #14110f; color: #eadfc8; font: 15px/1.5 Georgia, serif; }
  main { max-width: 1100px; margin: 0 auto; padding: 18px 16px 40px; display: grid; grid-template-columns: 1fr 1fr; gap: 14px; }
  h1 { grid-column: 1 / -1; margin: 0; font-size: 24px; } h1 small { color: #a8987a; font-size: 14px; font-weight: 400; margin-left: 10px; }
  h2 { margin: 0 0 6px; font-size: 13px; color: #a8987a; text-transform: uppercase; letter-spacing: .06em; }
  section { background: #1e1a16; border: 1px solid #3a3128; border-radius: 8px; padding: 12px 14px; min-width: 0; }
  pre { margin: 0; font: 13.5px/1.35 ui-monospace, Consolas, monospace; white-space: pre-wrap; }
  .bar { height: 10px; background: #3a3128; border-radius: 5px; overflow: hidden; margin: 2px 0 8px; }
  .bar i { display: block; height: 100%; background: #c0503a; }
  .dead { color: #8a7d68; text-decoration: line-through; }
  ol { margin: 0; padding: 0; list-style: none; font-size: 14px; max-height: 420px; overflow-y: auto; }
  li { padding: 2px 0; border-top: 1px solid #2a241e; } li b { color: #a8987a; font-weight: 400; margin-right: 6px; }
  li.roll { color: #e9c46a; } li.fight { color: #f0a48f; } li.fact { color: #9fc3a3; }
  @media (max-width: 760px) { main { grid-template-columns: 1fr; } }
</style></head><body><main>
  <h1>The table <small id="time"></small></h1>
  <section><h2>Where we are</h2><pre id="scene"></pre></section>
  <section><h2>Map</h2><pre id="map"></pre></section>
  <section><h2>The party</h2><div id="party"></div></section>
  <section><h2>Journal</h2><ol id="journal"></ol></section>
</main><script>
const $ = id => document.getElementById(id);
const el = (tag, props, ...children) => { const node = Object.assign(document.createElement(tag), props); node.append(...children); return node; };
async function refresh() {
  try {
    const state = await (await fetch("state.json")).json();
    $("time").textContent = state.time;
    $("scene").textContent = state.scene;
    $("map").textContent = state.map;
    $("party").replaceChildren(...state.heroes.flatMap(hero => {
      const bar = el("div", { className: "bar" }, el("i"));
      bar.firstChild.style.width = `${100 * hero.hp / hero.max_hp}%`;
      return [el("div", { className: hero.alive ? "" : "dead", textContent: `${hero.name}: ${hero.hp}/${hero.max_hp} hp, in ${hero.place}` + (hero.holds.length ? `, holds ${hero.holds.join(", ")}` : "") }), bar];
    }));
    $("journal").replaceChildren(...state.journal.map(entry => el("li", { className: entry.kind }, el("b", { textContent: `#${entry.n}` }), entry.text)));
  } catch (error) { $("time").textContent = "(the server is not answering)"; }
}
refresh(); setInterval(refresh, 1000);
</script></body></html>"""


def state_of(world) -> dict:
    """What the players may see. Facts are left out: they hold the game master's secrets."""
    heroes = [{"name": b.name, "hp": b.hp, "max_hp": b.max_hp, "alive": b.alive, "place": world.places[b.place].name,
               "holds": [item.name for item in world.items.values() if item.holder == b.id]}
              for b in world.beings.values() if b.kind == "hero"]
    return {"time": world.time() if world.places else "", "scene": world.look() if world.places else "No adventure yet.",
            "map": world.map(), "heroes": heroes, "journal": [e for e in world.journal if e["kind"] != "fact"][-40:][::-1]}


def start(state: dict, port: int) -> ThreadingHTTPServer:
    """Serves the table screen on 127.0.0.1:port in a background thread. state["world"] is the live world."""

    class Table(BaseHTTPRequestHandler):
        def do_GET(self):
            if self.path.split("?")[0] == "/state.json":
                body, kind = json.dumps(state_of(state["world"])).encode(), "application/json"
            elif self.path == "/":
                body, kind = PAGE.encode(), "text/html; charset=utf-8"
            else:
                return self.send_error(404)
            self.send_response(200)
            self.send_header("Content-Type", kind)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *arguments):   # stdout belongs to the MCP protocol: nothing may be printed there
            pass

    server = ThreadingHTTPServer(("127.0.0.1", port), Table)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server
