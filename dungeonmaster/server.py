"""The MCP server: the world of world.py offered as tools, resources and a prompt to any AI agent.

The agent is the game master and tells the story. The server is the table: it holds the map, the character
sheets, the dice and the notes, and it does not let the story teller bend them.
"""
from __future__ import annotations

import functools
import random
from pathlib import Path

from mcp.server.mcpserver import MCPServer
from mcp.server.mcpserver.exceptions import ToolError
from mcp.types import ToolAnnotations

from .adventure import new_adventure as build_adventure
from .world import World, WorldError

INSTRUCTIONS = """You are the game master of a tabletop adventure, and this server is your table.
Tell the story yourself; use the tools for everything that must stay true.
- Start with new_adventure (or build your own world with create_place, spawn, create_item), then look.
- Never invent a dice result, hit points, or where somebody is. Call roll, attack, check, change_hp, move.
- Before you describe a place or a person again, call look or recall, so that the story does not contradict itself.
- When you decide something new about the world (a name, a motive, a secret), call remember.
- A tool that refuses tells you what is possible instead. Follow it; do not narrate around it."""

READ_ONLY = ToolAnnotations(read_only_hint=True)


def create_server(save: Path | None = None) -> MCPServer:
    """save: the file the world is written to after every change and read from at the start."""
    server = MCPServer("dungeonmaster", title="DungeonMaster", instructions=INSTRUCTIONS, version="1.0.0")
    state = {"world": World.load(save) if save and save.exists() else World()}
    server.state = state      # the table screen and the tests read the world here

    # Plain text results. The default would wrap every answer as {"result": "..."} with the line breaks
    # escaped, which a language model reads worse than the text itself (seen in a session with a real agent).
    tool = functools.partial(server.tool, structured_output=False)

    def play(action):
        """Runs one action on the world, saves, and turns a refusal of the world into a tool error."""
        try:
            result = action(state["world"])
        except WorldError as refusal:
            raise ToolError(str(refusal)) from None
        if save:
            state["world"].save(save)
        return result

    # ---- starting ----

    @tool()
    def new_adventure(heroes: list[str], seed: int = 0) -> str:
        """Start a new adventure: an inn, a cellar with 6 to 8 rooms, monsters, a treasure and an innkeeper with a
        secret. REPLACES the current world. heroes: the names of the player characters. seed: the same seed
        builds the same adventure and rolls the same dice; 0 picks one at random."""
        if not heroes or any(not name.strip() for name in heroes) or len(heroes) > 6:
            raise ToolError("Give one to six hero names.")
        state["world"] = build_adventure(seed or random.randint(1, 999_999), [name.strip() for name in heroes])
        return play(lambda world: world.journal[-1]["text"] + "\n\n" + world.look() + "\n\nSecrets and the goal are in recall().")

    # ---- reading the table ----

    @tool(annotations=READ_ONLY)
    def look(place: str = "") -> str:
        """What is in a place: its description, exits, everybody there with hit points, and items on the ground.
        Without a place: where the heroes are. Call this before you describe a scene."""
        return play(lambda world: world.look(place))

    @tool(name="map", annotations=READ_ONLY)
    def show_map() -> str:
        """The map of the level the heroes are on, as text. @ marks the place with heroes in it."""
        return play(lambda world: world.map())

    @tool(annotations=READ_ONLY)
    def sheet(who: str) -> str:
        """The character sheet of a hero, NPC or monster: hit points, armor, attack, skills, what it holds."""
        return play(lambda world: world.sheet(who))

    @tool(annotations=READ_ONLY)
    def journal(last: int = 15) -> str:
        """The newest entries of the journal: every move, roll, fight and fact, in order."""
        return play(lambda world: "\n".join(f"#{e['n']} {e['time']}: {e['text']}" for e in world.journal[-max(1, min(last, 100)):]) or "(empty)")

    @tool(annotations=READ_ONLY)
    def recall(about: str = "") -> str:
        """What is established about a subject: the facts you stored with remember and matching journal entries.
        Without a subject: all facts. Call this before you say something about the past of the world."""
        return play(lambda world: world.recall(about))

    # ---- the rules ----

    @tool()
    def roll(dice: str, reason: str = "") -> str:
        """Roll dice, for example d20, 2d6 or 1d8+2. The server rolls; the result goes into the journal."""
        return play(lambda world: world.journal[-1]["text"] if world.roll(dice, reason) else "")

    @tool()
    def attack(attacker: str, target: str, weapon: str = "") -> str:
        """One attack. d20 plus the attacker's bonus must reach the target's armor; a natural 20 doubles the
        damage dice, a natural 1 always misses. weapon: an item the attacker holds; without it, bare hands or claws."""
        return play(lambda world: world.attack(attacker, target, weapon))

    @tool()
    def check(who: str, skill: str, difficulty: int) -> str:
        """A skill check: d20 plus the skill bonus against a difficulty (10 easy, 15 hard, 20 very hard)."""
        return play(lambda world: world.check(who, skill, difficulty))

    @tool()
    def change_hp(who: str, amount: int, reason: str) -> str:
        """Hurt (negative) or heal (positive) outside an attack: a trap, a fall, a potion, a night's rest.
        Hit points stay between 0 and the maximum. At 0 the being dies and drops what it holds."""
        return play(lambda world: world.change_hp(who, amount, reason))

    @tool()
    def move(who: str, to: str) -> str:
        """Move a being through an exit, by direction ("down") or by the name of the neighbouring place."""
        return play(lambda world: world.move(who, to))

    @tool()
    def give(item: str, to: str) -> str:
        """Hand an item to a being, or put it down in a place. Giver and receiver must be in the same place."""
        return play(lambda world: world.give(item, to))

    @tool()
    def pass_time(minutes: int) -> str:
        """Let time pass: a rest, a journey, a night."""
        return play(lambda world: world.pass_time(minutes))

    # ---- building the world and keeping it consistent ----

    @tool()
    def create_place(name: str, description: str, direction: str = "", of: str = "") -> str:
        """Add a place. direction and of connect it: direction "north", of "Taproom" puts it north of the
        Taproom, with the way back. Directions: north, south, east, west, up, down."""
        return play(lambda world: f"{world.create_place(name, description, direction, of).name} created. " + world.journal[-1]["text"])

    @tool()
    def connect(a: str, direction: str, b: str) -> str:
        """Join two existing places with a new exit (and the way back)."""
        return play(lambda world: world.connect(a, direction, b))

    @tool()
    def spawn(name: str, kind: str, place: str, hp: int, armor: int = 10, attack_bonus: int = 0, damage: str = "1d4", description: str = "") -> str:
        """Put a being into the world. kind: hero, npc or monster. A weak monster has 4 hp and armor 11, a
        dangerous one 20 hp and armor 14."""
        return play(lambda world: world.sheet(world.spawn(name, kind, place, hp, armor, attack_bonus, damage, description).name))

    @tool()
    def create_item(name: str, description: str = "", damage: str = "", holder: str = "", place: str = "") -> str:
        """Add an item. Give either holder (a being) or place. damage, for example 1d8, makes it a weapon."""
        return play(lambda world: f"{world.create_item(name, description, damage, holder, place).name} created.")

    @tool()
    def remember(key: str, fact: str) -> str:
        """Write down something you decided about the world, so that it stays true: a name, a motive, a secret,
        a promise an NPC made. key: a short subject, for example "the miller's debt"."""
        return play(lambda world: world.remember(key, fact))

    # ---- the same table as resources, for clients that show them ----

    @server.resource("world://scene", mime_type="text/plain")
    def scene() -> str:
        """The place the heroes are in."""
        return state["world"].look() if state["world"].places else "(no adventure yet)"

    @server.resource("world://map", mime_type="text/plain")
    def map_resource() -> str:
        """The map of the current level."""
        return state["world"].map()

    @server.resource("world://journal", mime_type="text/plain")
    def journal_resource() -> str:
        """The whole journal."""
        return "\n".join(f"#{e['n']} {e['time']}: {e['text']}" for e in state["world"].journal) or "(empty)"

    @server.resource("world://sheet/{name}", mime_type="text/plain")
    def sheet_resource(name: str) -> str:
        """The character sheet of one being."""
        return state["world"].sheet(name)

    @server.prompt()
    def game_master(tone: str = "dry and a little eerie") -> str:
        """How to run a session at this table."""
        return (f"{INSTRUCTIONS}\n\nTone: {tone}. Speak to the players in the second person. Keep each turn short: "
                "what they see, what happens, then ask what they do. Play the monsters to win and the innkeeper to keep the secret.")

    return server
