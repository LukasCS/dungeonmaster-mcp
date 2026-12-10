"""A starting adventure made from a seed: an inn, a cellar that goes deeper than it should, something living
down there and something worth going for. The same seed always builds the same place."""
from __future__ import annotations

import random

from .world import DIRECTIONS, World

INN_FIRST = ["Drowned", "Laughing", "Crooked", "Silent", "Gilded", "Thirsty", "Last", "Blind"]
INN_SECOND = ["Lantern", "Heron", "Anchor", "Mule", "Crow", "Bell", "Piper", "Stag"]
KEEPERS = ["Marta Quill", "Old Benno", "Irsa Vane", "Tomas Reed", "Hesper Dunn"]
SECRETS = [
    "walled the lower cellar up years ago and tells nobody why",
    "sells the cellar's old wine without knowing whose cellar it was",
    "lost a brother down there and still leaves a candle on the stairs",
    "is paid by somebody to keep travellers out of the cellar",
]
ROOMS = [
    ("Wine Vault", "Racks of dusty bottles lean against each other. Half of them are empty, none of them broken."),
    ("Flooded Passage", "Black water stands ankle deep. Something has worn a path through the silt."),
    ("Bone Niche", "Shelves cut into the rock hold bones sorted by size, with great care."),
    ("Collapsed Hall", "Half the ceiling lies on the floor. Cold air comes from behind the rubble."),
    ("Mushroom Garden", "Pale mushrooms as tall as a child glow faintly and turn to follow the light."),
    ("Old Chapel", "A stone table, a cracked basin and a painting of a face that was scratched out."),
    ("Root Cellar", "Roots as thick as arms have pushed through the wall and hold the room in a slow fist."),
    ("Counting Room", "A desk, a tipped chair, and a ledger whose last page was torn out."),
    ("Well Chamber", "A well with no rope. A coin dropped into it is never heard to land."),
]
MONSTERS = [
    ("Cellar Rat", 4, 11, 1, "1d4", "As long as a forearm, and not afraid."),
    ("Mould Hound", 9, 12, 2, "1d6", "A dog shape of grey fur and spores. It makes no sound at all."),
    ("Bottle Imp", 7, 13, 3, "1d6", "It lives in a green bottle and comes out only to bite."),
    ("Pale Lurker", 14, 13, 3, "1d8", "Long white arms and a face that has never seen the sun."),
    ("The Cellarer", 22, 14, 4, "1d10", "It wears the apron of an innkeeper who died two hundred years ago."),
]
TREASURES = [
    ("Sealed Ledger", "A ledger bound in wire. The names in it are those of families still living in the village."),
    ("Silver Tap", "The tap of a barrel, of heavy silver. Whatever it is fitted to pours without ever running dry."),
    ("Brother's Lantern", "A storm lantern that still burns. The initials on it are the innkeeper's family's."),
]


def new_adventure(seed: int, heroes: list[str]) -> World:
    world = World(seed)
    choose = random.Random(f"adventure:{seed}")
    inn = f"The {choose.choice(INN_FIRST)} {choose.choice(INN_SECOND)}"
    keeper, secret = choose.choice(KEEPERS), choose.choice(SECRETS)

    world.create_place("Taproom", f"The common room of {inn}. A low fire, four tables, and a trapdoor behind the bar that nobody looks at.")
    world.create_place("Yard", "A muddy yard with a well, a stable for two horses and the road out of the village.", "north", "Taproom")
    world.create_place("Cellar Stairs", "Worn steps under the trapdoor. The air that comes up is colder than a cellar should be.", "down", "Taproom")

    # The cellar: a walk from the stairs that never crosses itself, 6 to 8 rooms long, with one or two side rooms.
    rooms = choose.sample(ROOMS, k=choose.randint(6, 8))
    taken = {(0, 0)}
    position, last, path = (0, 0), "Cellar Stairs", []
    for name, description in rooms:
        free = [(d, (position[0] + dx, position[1] + dy)) for d, (dx, dy, _) in DIRECTIONS.items()
                if d not in ("up", "down") and (position[0] + dx, position[1] + dy) not in taken]
        if not free:       # walked into a corner: branch off an earlier room that still has a free side
            for earlier_name, earlier_position in reversed(path):
                free = [(d, (earlier_position[0] + dx, earlier_position[1] + dy)) for d, (dx, dy, _) in DIRECTIONS.items()
                        if d not in ("up", "down") and (earlier_position[0] + dx, earlier_position[1] + dy) not in taken]
                if free:
                    last, position = earlier_name, earlier_position
                    break
        direction, position = choose.choice(free)
        taken.add(position)
        world.create_place(name, description, direction, last)
        path.append((name, position))
        last = name

    world.spawn(keeper, "npc", "Taproom", hp=8, armor=10, attack=0, damage="1d4", skills={"deception": 3},
                description="The innkeeper. Friendly, quick with the jug, and watchful whenever the cellar is mentioned.")
    world.remember("the inn", f"{inn}, the only inn of the village of Lowmere")
    world.remember(f"secret of {keeper}", f"{keeper} {secret}. The heroes do not know this yet.")

    deepest = path[-1][0]
    empty = []
    for depth, (room, _) in enumerate(path):
        if depth == 0:
            continue                    # the first room is safe
        if depth < len(path) - 1 and choose.random() < 0.35:
            empty.append(room)          # some rooms are empty
            continue
        strength = min(len(MONSTERS) - 2, depth * (len(MONSTERS) - 1) // len(path))
        name, hp, armor, attack, damage, description = MONSTERS[-1] if room == deepest else MONSTERS[choose.randint(max(0, strength - 1), strength)]
        world.spawn(name, "monster", room, hp=hp, armor=armor, attack=attack, damage=damage, description=description)
    while sum(1 for being in world.beings.values() if being.kind == "monster") < 3 and empty:
        name, hp, armor, attack, damage, description = MONSTERS[0]      # never a cellar with nothing in it
        world.spawn(name, "monster", empty.pop(0), hp=hp, armor=armor, attack=attack, damage=damage, description=description)
    treasure, treasure_text = choose.choice(TREASURES)
    world.create_item(treasure, treasure_text, place=deepest)
    world.remember("the goal", f"The {treasure} lies in the {deepest}, the deepest room. The heroes do not know it exists.")
    world.create_item("Rusty Key", "A key on a nail behind the bar. It fits the trapdoor.", holder=keeper)

    for hero in heroes:
        world.spawn(hero, "hero", "Taproom", hp=12, armor=13, attack=3, damage="1d4",
                    skills={"stealth": 2, "persuasion": 2, "perception": 1}, description="A traveller who came in out of the rain.")
        world.create_item(f"{hero}'s Sword", "A plain short sword, well kept.", damage="1d8", holder=hero)
    world.create_item("Torch", "Burns for an hour.", holder=heroes[0])
    world.focus = "taproom"
    world.journal.clear()
    world.note("world", f"A new adventure begins in {inn} (seed {seed}). Heroes: {', '.join(heroes)}.")
    return world
