"""The rules of the world, without MCP."""
import pytest

from dungeonmaster.adventure import new_adventure
from dungeonmaster.world import World, WorldError


@pytest.fixture
def world():
    w = World(seed=5)
    w.create_place("Taproom", "A low room.")
    w.create_place("Yard", "Mud.", "north", "Taproom")
    w.create_place("Cellar", "Cold.", "down", "Taproom")
    w.spawn("Ana", "hero", "Taproom", hp=12, armor=13, attack=3, damage="1d4", skills={"stealth": 2})
    w.spawn("Rat", "monster", "Taproom", hp=4, armor=11, attack=1, damage="1d4")
    w.create_item("Sword", damage="1d8", holder="Ana")
    return w


def test_dice_are_parsed_and_stay_in_range():
    w = World(seed=1)
    for _ in range(200):
        r = w.roll("3d6+2")
        assert len(r["faces"]) == 3 and all(1 <= f <= 6 for f in r["faces"]) and r["total"] == sum(r["faces"]) + 2
    assert w.roll("d20")["dice"] == "d20" and 1 <= w.roll("D20 - 1")["total"] + 1 <= 20
    for bad in ("", "d", "2d", "d1", "101d6", "2d6*2", "roll a 20", "20"):
        with pytest.raises(WorldError):
            w.roll(bad)


def test_the_same_seed_rolls_the_same_dice_and_a_loaded_world_goes_on_where_it_was(tmp_path):
    a, b = World(seed=9), World(seed=9)
    assert [a.roll("d20")["total"] for _ in range(30)] == [b.roll("d20")["total"] for _ in range(30)]
    assert [World(seed=10).roll("d20")["total"] for _ in range(30)] != [World(seed=9).roll("d20")["total"] for _ in range(30)]
    a.save(tmp_path / "w.json")
    loaded = World.load(tmp_path / "w.json")
    assert [loaded.roll("d20")["total"] for _ in range(10)] == [a.roll("d20")["total"] for _ in range(10)]


def test_moving_needs_an_exit_and_the_refusal_names_the_exits(world):
    assert "Yard" in world.move("Ana", "north")
    assert world.being("Ana").place == "yard"
    with pytest.raises(WorldError, match="Cellar is not next to Yard. Exits from Yard: south to Taproom"):
        world.move("Ana", "Cellar")
    world.move("Ana", "Taproom")
    world.move("Ana", "down")
    assert world.being("Ana").place == "cellar" and world.focus == "cellar"


def test_names_are_found_loosely_and_a_wrong_name_lists_the_known_ones(world):
    assert world.being("ana").name == "Ana" and world.place("tap").name == "Taproom"
    with pytest.raises(WorldError, match='no being called "Bob". Known: Ana, Rat'):
        world.being("Bob")
    world.spawn("Rat", "monster", "Yard", hp=4)
    assert world.being("rat-2").place == "yard"
    with pytest.raises(WorldError, match="could be Rat or Rat"):
        world.being("ra")


def test_a_fight_follows_the_dice_and_ends_with_death_and_dropped_items(world):
    world.create_item("Cheese", holder="Rat")
    for _ in range(40):
        if not world.being("Rat").alive:
            break
        before = world.being("Rat").hp
        text = world.attack("Ana", "Rat", "Sword")
        hit_roll = next(e for e in reversed(world.journal) if "attacks" in e["text"])
        natural = int(hit_roll["text"].rsplit("= ", 1)[1])
        if natural == 1 or (natural != 20 and natural + 3 < 11):
            assert "misses" in text and world.being("Rat").hp == before
        else:
            assert "hits" in text and world.being("Rat").hp < before
    rat = world.being("Rat")
    assert not rat.alive and rat.hp == 0
    assert world.item("Cheese").place == "taproom" and world.item("Cheese").holder == ""
    with pytest.raises(WorldError, match="Rat is dead"):
        world.attack("Ana", "Rat")
    with pytest.raises(WorldError, match="dead and goes nowhere"):
        world.move("Rat", "north")


def test_an_attack_needs_both_in_one_place_and_a_weapon_in_the_hand(world):
    world.move("Rat", "Yard")
    with pytest.raises(WorldError, match="cannot reach each other"):
        world.attack("Ana", "Rat")
    world.move("Rat", "Taproom")
    world.give("Sword", "Taproom")
    with pytest.raises(WorldError, match="Ana does not hold Sword"):
        world.attack("Ana", "Rat", "Sword")
    world.create_item("Torch", holder="Ana")
    with pytest.raises(WorldError, match="Torch is not a weapon"):
        world.attack("Ana", "Rat", "Torch")


def test_hit_points_stay_between_zero_and_the_maximum(world):
    world.change_hp("Ana", -5, "a trap")
    assert world.being("Ana").hp == 7
    world.change_hp("Ana", 50, "a potion")
    assert world.being("Ana").hp == 12
    assert "Ana dies and drops Sword" in world.change_hp("Ana", -99, "a long fall")
    assert world.being("Ana").hp == 0 and world.item("Sword").place == "taproom"
    with pytest.raises(WorldError, match="does not bring the dead back"):
        world.change_hp("Ana", 5, "a prayer")


def test_an_item_is_always_in_exactly_one_place_and_cannot_jump(world):
    world.move("Rat", "Yard")
    with pytest.raises(WorldError, match="Sword is in Taproom and Rat is in Yard"):
        world.give("Sword", "Rat")
    with pytest.raises(WorldError, match="put down where its holder stands"):
        world.give("Sword", "Yard")
    with pytest.raises(WorldError, match="exactly one"):
        world.create_item("Ghost", holder="Ana", place="Yard")
    world.give("Sword", "Taproom")
    assert (world.item("Sword").holder, world.item("Sword").place) == ("", "taproom")
    world.give("Sword", "Ana")
    assert (world.item("Sword").holder, world.item("Sword").place) == ("ana", "")


def test_places_cannot_overlap_and_exits_are_two_way(world):
    with pytest.raises(WorldError, match="already has an exit north, to Yard"):
        world.create_place("Garden", "Green.", "north", "Taproom")
    world.create_place("Stable", "Hay.", "east", "Yard")
    world.create_place("Kitchen", "Warm.", "east", "Taproom")
    assert world.place("Stable").exits == {"west": "yard"}
    with pytest.raises(WorldError, match="there is already Stable"):
        world.create_place("Shed", "Dark.", "north", "Kitchen")
    world.connect("Kitchen", "north", "Stable")
    assert world.place("Stable").exits["south"] == "kitchen"


def test_the_map_shows_the_level_of_the_heroes(world):
    world.create_place("Stable", "Hay.", "east", "Yard")
    drawn = world.map()
    assert drawn.splitlines()[:4] == ["Level 0", "[ 1]--[ 2]", "  |", "[ @]"]
    assert " 3 Taproom (heroes here), stairs down" in drawn
    world.move("Ana", "down")
    assert world.map().startswith("Level 1\n[ @]")


def test_memory_keeps_facts_and_says_when_nothing_is_established(world):
    world.remember("the miller's debt", "The miller owes the innkeeper 40 silver.")
    assert "40 silver" in world.recall("miller")
    assert "Nothing is established" in world.recall("dragon")
    world.move("Ana", "north")
    assert "Ana goes from Taproom to Yard" in world.recall("yard")


def test_time_moves(world):
    assert world.time() == "day 1, 08:00"
    world.pass_time(16 * 60 + 30)
    assert world.time() == "day 2, 00:30"


@pytest.mark.parametrize("seed", range(1, 41))
def test_every_generated_adventure_can_be_walked_from_the_taproom_to_the_treasure(seed):
    world = new_adventure(seed, ["Ana", "Beto"])
    # Every exit has its way back, and no two places share a spot.
    for place in world.places.values():
        for direction, target in place.exits.items():
            assert place.id in world.places[target].exits.values()
    spots = [(p.x, p.y, p.level) for p in world.places.values()]
    assert len(spots) == len(set(spots))
    # The treasure lies on the ground of a place that can be reached from the taproom.
    reached, frontier = {"taproom"}, ["taproom"]
    while frontier:
        for target in world.places[frontier.pop()].exits.values():
            if target not in reached:
                reached.add(target)
                frontier.append(target)
    assert reached == set(world.places) and 9 <= len(world.places) <= 11
    treasure = next(item for item in world.items.values() if item.place)
    assert treasure.place in reached and world.places[treasure.place].level == 1
    assert sum(1 for b in world.beings.values() if b.kind == "monster") >= 3
    assert "The heroes do not know" in world.recall("goal")
    # The same seed gives the same adventure.
    assert new_adventure(seed, ["Ana", "Beto"]).to_dict() == world.to_dict()
