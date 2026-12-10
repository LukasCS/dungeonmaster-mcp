"""The server as an AI client sees it: started as its own process and spoken to over MCP (stdin and stdout)."""
import json
import sys
import urllib.request
from pathlib import Path

import pytest
from mcp import Client, StdioServerParameters

from dungeonmaster.server import create_server

ROOT = Path(__file__).resolve().parent.parent
pytestmark = pytest.mark.anyio


@pytest.fixture
def anyio_backend():
    return "asyncio"


def text(result) -> str:
    return "\n".join(block.text for block in result.content if hasattr(block, "text"))


def process(save: Path, *more: str) -> StdioServerParameters:
    return StdioServerParameters(command=sys.executable, args=["-m", "dungeonmaster", "--save", str(save), *more], cwd=str(ROOT))


async def test_the_server_offers_its_tools_resources_and_prompt(tmp_path):
    async with Client(process(tmp_path / "w.json")) as client:
        tools = {tool.name: tool for tool in (await client.list_tools()).tools}
        assert set(tools) == {"new_adventure", "look", "map", "sheet", "journal", "recall", "roll", "attack", "check", "change_hp",
                              "move", "give", "pass_time", "create_place", "connect", "spawn", "create_item", "remember"}
        assert all(tool.description and len(tool.description) > 40 for tool in tools.values())
        assert tools["look"].annotations.read_only_hint is True and not (tools["attack"].annotations and tools["attack"].annotations.read_only_hint)
        assert tools["attack"].input_schema["required"] == ["attacker", "target"]
        assert "Never invent a dice result" in client.instructions
        resources = {str(resource.uri) for resource in (await client.list_resources()).resources}
        assert {"world://scene", "world://map", "world://journal"} <= resources
        prompt = await client.get_prompt("game_master", {"tone": "cheerful"})
        assert "Tone: cheerful" in prompt.messages[0].content.text


async def test_a_whole_session_over_the_protocol(tmp_path):
    async with Client(process(tmp_path / "w.json")) as client:
        opening = text(await client.call_tool("new_adventure", {"heroes": ["Ana", "Beto"], "seed": 7}))
        assert "Taproom" in opening and "Ana, hero, 12/12 hp" in opening
        assert "The heroes do not know" in text(await client.call_tool("recall", {"about": "goal"}))

        assert "Ana goes from Taproom to Cellar Stairs" in text(await client.call_tool("move", {"who": "Ana", "to": "down"}))
        drawn = text(await client.call_tool("map"))
        assert drawn.startswith("Level 1") and "[ @]" in drawn

        # The world refuses what is not possible, as a tool error with a sentence the model can act on.
        refused = await client.call_tool("move", {"who": "Ana", "to": "Yard"})
        assert refused.is_error and "Yard is not next to Cellar Stairs. Exits from Cellar Stairs:" in text(refused)
        refused = await client.call_tool("roll", {"dice": "a natural 20 please"})
        assert refused.is_error and "is not a dice expression" in text(refused)
        refused = await client.call_tool("attack", {"attacker": "Ana", "target": "Beto"})
        assert refused.is_error and "cannot reach each other" in text(refused)

        rolled = text(await client.call_tool("roll", {"dice": "2d6+1", "reason": "the rain"}))
        assert rolled.startswith("Rolled 2d6+1 for the rain: ")
        await client.call_tool("remember", {"key": "the rain", "fact": "It has rained for nine days."})
        assert "nine days" in text(await client.call_tool("recall", {"about": "rain"}))

        sheet = (await client.read_resource("world://sheet/Ana")).contents[0].text
        assert "Hit points 12/12, armor 13, attack +3" in sheet and "Ana's Sword (1d8)" in sheet
        assert "Cellar Stairs" in (await client.read_resource("world://scene")).contents[0].text


async def test_the_world_survives_a_restart_of_the_server(tmp_path):
    save = tmp_path / "w.json"
    async with Client(process(save)) as client:
        await client.call_tool("new_adventure", {"heroes": ["Ana"], "seed": 3})
        await client.call_tool("move", {"who": "Ana", "to": "north"})
        await client.call_tool("change_hp", {"who": "Ana", "amount": -4, "reason": "a slip in the mud"})
        first_rolls = [text(await client.call_tool("roll", {"dice": "d20"})) for _ in range(3)]
    assert json.loads(save.read_text(encoding="utf-8"))["rolls"] == 3
    async with Client(process(save)) as client:
        scene = text(await client.call_tool("look"))
        assert scene.startswith("Yard") and "Ana, hero, 8/12 hp" in scene
        assert "a slip in the mud" in text(await client.call_tool("journal", {"last": 5}))
        fourth = text(await client.call_tool("roll", {"dice": "d20"}))
    # A fresh world with the same seed that makes the same three rolls gets the same fourth one.
    async with Client(process(tmp_path / "other.json")) as client:
        await client.call_tool("new_adventure", {"heroes": ["Ana"], "seed": 3})
        again = [text(await client.call_tool("roll", {"dice": "d20"})) for _ in range(4)]
    assert again[:3] == first_rolls and again[3] == fourth


async def test_a_fight_to_the_end_keeps_the_books(tmp_path):
    async with Client(create_server(tmp_path / "w.json")) as client:      # in the same process: quicker
        await client.call_tool("create_place", {"name": "Arena", "description": "Sand."})
        await client.call_tool("spawn", {"name": "Ana", "kind": "hero", "place": "Arena", "hp": 30, "armor": 14, "attack_bonus": 4, "damage": "1d8"})
        await client.call_tool("spawn", {"name": "Ogre", "kind": "monster", "place": "Arena", "hp": 25, "armor": 12, "attack_bonus": 3, "damage": "1d10"})
        await client.call_tool("create_item", {"name": "Club", "damage": "1d10", "holder": "Ogre"})
        for _ in range(100):
            scene = text(await client.call_tool("look"))
            if "dead" in scene:
                break
            await client.call_tool("attack", {"attacker": "Ana", "target": "Ogre"})
            if "Ogre, monster, dead" not in text(await client.call_tool("look")):
                await client.call_tool("attack", {"attacker": "Ogre", "target": "Ana", "weapon": "Club"})
        scene = text(await client.call_tool("look"))
        assert scene.count("dead") == 1
        # The loser dropped the club, or still holds nothing it should not: the club is in exactly one place.
        assert ("On the ground: Club" in scene) != ("holds Club" in scene)
        journal = (await client.read_resource("world://journal")).contents[0].text
        hits = [line for line in journal.splitlines() if " hits " in line]
        assert hits and all("hp left" in line for line in hits)


async def test_the_table_screen_shows_the_world_and_keeps_the_secrets(tmp_path):
    async with Client(process(tmp_path / "w.json", "--table", "4141")) as client:
        await client.call_tool("new_adventure", {"heroes": ["Ana"], "seed": 7})
        await client.call_tool("roll", {"dice": "d20", "reason": "luck"})
        page = urllib.request.urlopen("http://127.0.0.1:4141/", timeout=5).read().decode()
        state = json.loads(urllib.request.urlopen("http://127.0.0.1:4141/state.json", timeout=5).read())
    assert "<title>DungeonMaster: the table</title>" in page
    assert state["heroes"] == [{"name": "Ana", "hp": 12, "max_hp": 12, "alive": True, "place": "Taproom", "holds": ["Ana's Sword", "Torch"]}]
    assert state["journal"][0]["text"].startswith("Rolled d20 for luck")
    assert "do not know" not in json.dumps(state), "the game master's secrets are on the players' screen"


async def test_tool_results_are_plain_text_with_real_line_breaks(tmp_path):
    async with Client(create_server(tmp_path / "w.json")) as client:
        result = await client.call_tool("new_adventure", {"heroes": ["Ana"], "seed": 7})
        assert [block.type for block in result.content] == ["text"]
        assert result.content[0].text.startswith("A new adventure begins in The Drowned Piper (seed 7). Heroes: Ana.\n\nTaproom")
        assert not result.structured_content
