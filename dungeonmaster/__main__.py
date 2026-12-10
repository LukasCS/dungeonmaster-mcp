"""Use: python -m dungeonmaster [--save saves/world.json] [--table 4141]

Speaks MCP over stdin and stdout, the way desktop AI clients start a server. --table also opens the players'
screen on http://127.0.0.1:<port>.
"""
import argparse
from pathlib import Path

from . import table
from .server import create_server


def main() -> None:
    parser = argparse.ArgumentParser(prog="dungeonmaster", description="An MCP server that lets an AI agent run a tabletop adventure.")
    parser.add_argument("--save", type=Path, default=Path("saves/world.json"), help="file the world is kept in (default: saves/world.json)")
    parser.add_argument("--table", type=int, default=0, metavar="PORT", help="also serve the players' screen on this port of 127.0.0.1")
    options = parser.parse_args()
    server = create_server(options.save)
    if options.table:
        table.start(server.state, options.table)
    server.run()


if __name__ == "__main__":
    main()
