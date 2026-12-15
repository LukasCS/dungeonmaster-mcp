# DungeonMaster MCP

An MCP server that lets any AI agent run a tabletop adventure as game master, with dice, hit points and a map
that the AI cannot fudge.

A language model is a good story teller and a bad bookkeeper. Left alone it forgets who holds the key, heals a
hero by accident and rolls a 20 whenever the story needs one. Here the model tells the story and this server
is the table: it holds the places, the character sheets, the items, the dice and the notes, and it refuses
what is not possible with a sentence that says what is.

**See it: https://lukascs.github.io/dungeonmaster-mcp/** (runs in your browser: the server code and the official MCP Python SDK
run in the tab with Pyodide, and a client in the same tab speaks MCP to it. You call the tools as the agent would, or
replay the recorded session below: `tools/check_pages.py` requires the 16 recorded answers, and they match.)

![The browser page after replaying the recorded session](docs/page.png)

![The players' screen after the recorded session](docs/table.png)

The picture is the players' screen (`--table`) at the end of a real session. The whole session, every tool
call and every answer, is in [docs/session.md](docs/session.md). The hero went into the cellar with 12 hit
points and came to a stop with 1: the dice were rolled by the server, and the agent had to tell that story.

## Use it

```
python -m venv .venv
.venv/Scripts/pip install -r requirements.txt        (Linux and macOS: .venv/bin/pip)
```

Then tell your MCP client to start it. For Claude Code, a `.mcp.json` in the folder you work in:

```json
{
  "mcpServers": {
    "dungeonmaster": {
      "command": "C:/path/to/dungeonmaster-mcp/.venv/Scripts/python.exe",
      "args": ["-m", "dungeonmaster", "--save", "saves/world.json", "--table", "4141"],
      "cwd": "C:/path/to/dungeonmaster-mcp"
    }
  }
}
```

Say "run an adventure for my character Ana" and open http://127.0.0.1:4141 for the players' screen.
The world is written to the save file after every change, so a session goes on after a restart, with the
same dice still to come.

## What the server offers

| Tools | |
|---|---|
| `new_adventure` | an inn, a cellar of 6 to 8 rooms, monsters, a treasure and an innkeeper with a secret, built from a seed |
| `look`, `map`, `sheet`, `journal`, `recall` | reading the table (marked read-only for the client) |
| `roll`, `attack`, `check`, `change_hp` | the rules: d20 against armor, natural 20 doubles the dice, natural 1 misses |
| `move`, `give`, `pass_time` | beings go only through exits; an item is in exactly one hand or one place |
| `create_place`, `connect`, `spawn`, `create_item` | building a world of your own |
| `remember` | writing down what the game master decided, so that it stays true |

Resources: `world://scene`, `world://map`, `world://journal`, `world://sheet/{name}`.
Prompt: `game_master(tone)`. The server also sends instructions to the client when it connects.

## Decisions

- **Refusals are written for a model.** `"Yard is not next to Cellar Stairs. Exits from Cellar Stairs: up to
  Taproom, east to Collapsed Hall."` A model can only correct itself from the text it gets back, so every
  error names what is possible. They arrive as MCP tool errors, not as exceptions of the server.
- **The dice depend on the seed and on how many rolls were made**, nothing else. The same seed and the same
  calls give the same game, a loaded world rolls what the old one would have rolled, and a test can check a
  whole fight.
- **Plain text results.** The SDK's default wrapped every answer as `{"result": "..."}` with escaped line
  breaks. The first session with a real agent showed that; the tools now return the text itself, and a test
  holds it.
- **Secrets stay off the players' screen.** Facts stored with `remember` (the goal, the innkeeper's secret)
  are for the game master. The screen shows scene, map, party and journal without them; a test checks it.
- **Names are matched loosely** ("tap" finds the Taproom); two matches are refused with both names.
- **The world is plain Python without MCP in it** (`dungeonmaster/world.py`); `server.py` only wraps it.

## How it was checked

- `python -m pytest`: 58 tests. 52 on the rules (40 generated adventures: every place can be reached, every
  exit has its way back, the treasure lies in the deepest room, the same seed builds the same world) and 6
  through the protocol, most of them against the server started as its own process over stdin and stdout,
  the way a client starts it: tools, resources, prompt, refusals, a fight to the death, a restart, the
  players' screen.
- A session with a real agent (Claude Sonnet 5.5 in Claude Code, 2026-12-10): 17 tool calls, none refused,
  no number in its story that the server had not given. Transcript: [docs/session.md](docs/session.md).
- `python tools/see_table.py` opens the players' screen in a headless Chrome on the world of that session,
  checks six things and takes the picture above.

Built with Python 3.13 and the MCP Python SDK 2.3 (`MCPServer`, `Client`).

## License

MIT
