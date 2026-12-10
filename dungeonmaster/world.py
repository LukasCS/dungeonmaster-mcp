"""The world and its rules, with no MCP in it: places, beings, items, dice, fights, facts and a journal.

The game master (an AI agent) tells the story. This module keeps what must not depend on the story teller's
memory or good will: where everybody is, how many hit points are left, who holds what, and what the dice said.
Every mistake is answered with a sentence that says what is possible instead, because the caller is a
language model that can only correct itself from the text it gets back.
"""
from __future__ import annotations

import json
import random
import re
from dataclasses import asdict, dataclass, field
from pathlib import Path

DIRECTIONS = {"north": (0, -1, "south"), "south": (0, 1, "north"), "east": (1, 0, "west"), "west": (-1, 0, "east"),
              "up": (0, 0, "down"), "down": (0, 0, "up")}
DICE = re.compile(r"^\s*(\d{0,3})d(\d{1,4})\s*(?:([+-])\s*(\d{1,4}))?\s*$", re.IGNORECASE)


class WorldError(Exception):
    """Something the game master asked for is not possible. The text says why, and what is."""


@dataclass
class Place:
    id: str
    name: str
    description: str
    x: int = 0
    y: int = 0
    level: int = 0
    exits: dict[str, str] = field(default_factory=dict)     # direction -> place id


@dataclass
class Being:
    id: str
    name: str
    kind: str                 # hero, npc or monster
    place: str
    hp: int
    max_hp: int
    armor: int = 10           # an attack must roll this or higher
    attack: int = 0           # added to the d20 of an attack
    damage: str = "1d4"
    skills: dict[str, int] = field(default_factory=dict)
    description: str = ""
    alive: bool = True


@dataclass
class Item:
    id: str
    name: str
    description: str = ""
    damage: str = ""          # a weapon has damage dice
    holder: str = ""          # a being id, or
    place: str = ""           # a place id: exactly one of the two is set


def slug(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-") or "thing"


class World:
    def __init__(self, seed: int = 1):
        self.seed = seed
        self.rolls = 0                      # how many dice rolls were made: the next roll depends on seed and this
        self.clock = 8 * 60                 # minutes since midnight of day 1
        self.places: dict[str, Place] = {}
        self.beings: dict[str, Being] = {}
        self.items: dict[str, Item] = {}
        self.facts: dict[str, str] = {}
        self.journal: list[dict] = []
        self.focus = ""                     # the place the table is looking at

    # ---- finding things by the name the game master uses ----

    def _find(self, table: dict, name: str, what: str):
        key = slug(name)
        if key in table:
            return table[key]
        matches = [thing for thing in table.values() if key in thing.id or name.lower() in thing.name.lower()]
        if len(matches) == 1:
            return matches[0]
        known = ", ".join(sorted(thing.name for thing in table.values())) or "none yet"
        if matches:
            raise WorldError(f'"{name}" could be {" or ".join(thing.name for thing in matches)}. Use the full name.')
        raise WorldError(f'There is no {what} called "{name}". Known: {known}.')

    def place(self, name: str) -> Place:
        return self._find(self.places, name, "place")

    def being(self, name: str) -> Being:
        return self._find(self.beings, name, "being")

    def item(self, name: str) -> Item:
        return self._find(self.items, name, "item")

    def _new_id(self, table: dict, name: str) -> str:
        base, n = slug(name), 2
        key = base
        while key in table:
            key, n = f"{base}-{n}", n + 1
        return key

    def note(self, kind: str, text: str) -> str:
        self.journal.append({"n": len(self.journal) + 1, "time": self.time(), "kind": kind, "text": text})
        return text

    def time(self) -> str:
        day, minutes = divmod(self.clock, 24 * 60)
        return f"day {day + 1}, {minutes // 60:02d}:{minutes % 60:02d}"

    # ---- dice: rolled here, never by the story teller ----

    def roll(self, dice: str, reason: str = "") -> dict:
        match = DICE.match(dice)
        if not match:
            raise WorldError(f'"{dice}" is not a dice expression. Examples: d20, 2d6, 1d8+2, 3d4-1.')
        count, sides = int(match.group(1) or 1), int(match.group(2))
        bonus = int(match.group(4) or 0) * (-1 if match.group(3) == "-" else 1)
        if not 1 <= count <= 100 or sides < 2:
            raise WorldError("Between 1 and 100 dice, each with at least 2 sides.")
        self.rolls += 1
        generator = random.Random(f"{self.seed}:{self.rolls}")
        faces = [generator.randint(1, sides) for _ in range(count)]
        result = {"dice": dice.replace(" ", "").lower(), "faces": faces, "bonus": bonus, "total": sum(faces) + bonus, "reason": reason}
        shown = "+".join(map(str, faces)) + (f"{bonus:+d}" if bonus else "")
        self.note("roll", f"Rolled {result['dice']}{' for ' + reason if reason else ''}: {shown} = {result['total']}")
        return result

    # ---- building the world ----

    def create_place(self, name: str, description: str, direction: str = "", of: str = "") -> Place:
        """A new place. With `direction` and `of` it is connected: "north" of "Taproom" also gives the way back."""
        place = Place(self._new_id(self.places, name), name, description)
        if direction or of:
            if direction not in DIRECTIONS:
                raise WorldError(f'"{direction}" is not a direction. Use one of: {", ".join(DIRECTIONS)}.')
            origin = self.place(of)
            if direction in origin.exits:
                raise WorldError(f"{origin.name} already has an exit {direction}, to {self.places[origin.exits[direction]].name}.")
            dx, dy, back = DIRECTIONS[direction]
            place.x, place.y = origin.x + dx, origin.y + dy
            place.level = origin.level + (1 if direction == "down" else -1 if direction == "up" else 0)
            taken = next((other for other in self.places.values() if (other.x, other.y, other.level) == (place.x, place.y, place.level)), None)
            if taken:
                raise WorldError(f"{direction.capitalize()} of {origin.name} there is already {taken.name}. Use connect to join the two.")
            origin.exits[direction] = place.id
            place.exits[back] = origin.id
        self.places[place.id] = place
        self.focus = self.focus or place.id
        self.note("world", f"New place: {name}" + (f", {direction} of {self.place(of).name}" if of else ""))
        return place

    def connect(self, a: str, direction: str, b: str) -> str:
        first, second = self.place(a), self.place(b)
        if direction not in DIRECTIONS:
            raise WorldError(f'"{direction}" is not a direction. Use one of: {", ".join(DIRECTIONS)}.')
        back = DIRECTIONS[direction][2]
        if direction in first.exits or back in second.exits:
            raise WorldError(f"That way is taken: {first.name} exits {self.exits_text(first)}; {second.name} exits {self.exits_text(second)}.")
        first.exits[direction], second.exits[back] = second.id, first.id
        return self.note("world", f"{first.name} now leads {direction} to {second.name}")

    def spawn(self, name: str, kind: str, place: str, hp: int, armor: int = 10, attack: int = 0, damage: str = "1d4",
              description: str = "", skills: dict[str, int] | None = None) -> Being:
        if kind not in ("hero", "npc", "monster"):
            raise WorldError('kind must be "hero", "npc" or "monster".')
        if not 1 <= hp <= 999:
            raise WorldError("Hit points must be between 1 and 999.")
        if not DICE.match(damage):
            raise WorldError(f'"{damage}" is not a dice expression. Examples: 1d6, 2d4+1.')
        where = self.place(place)
        being = Being(self._new_id(self.beings, name), name, kind, where.id, hp, hp, armor, attack, damage, skills or {}, description)
        self.beings[being.id] = being
        self.note("world", f"{name} ({kind}) appears in {where.name}")
        return being

    def create_item(self, name: str, description: str = "", damage: str = "", holder: str = "", place: str = "") -> Item:
        if bool(holder) == bool(place):
            raise WorldError("An item is either held by somebody (holder) or lies somewhere (place). Give exactly one.")
        if damage and not DICE.match(damage):
            raise WorldError(f'"{damage}" is not a dice expression. Examples: 1d6, 1d8+1.')
        item = Item(self._new_id(self.items, name), name, description, damage)
        if holder:
            item.holder = self.being(holder).id
        else:
            item.place = self.place(place).id
        self.items[item.id] = item
        self.note("world", f"New item: {name}, {'held by ' + self.beings[item.holder].name if holder else 'in ' + self.places[item.place].name}")
        return item

    # ---- playing ----

    def exits_text(self, place: Place) -> str:
        return ", ".join(f"{direction} to {self.places[target].name}" for direction, target in place.exits.items()) or "none"

    def look(self, place: str = "") -> str:
        where = self.place(place) if place else self.places.get(self.focus)
        if where is None:
            raise WorldError("The world is empty. Call new_adventure, or create_place for the first place.")
        self.focus = where.id
        here = [being for being in self.beings.values() if being.place == where.id]
        lying = [item.name for item in self.items.values() if item.place == where.id]
        lines = [f"{where.name} ({self.time()})", where.description, f"Exits: {self.exits_text(where)}."]
        for being in here:
            state = "dead" if not being.alive else f"{being.hp}/{being.max_hp} hp"
            held = [item.name for item in self.items.values() if item.holder == being.id]
            lines.append(f"- {being.name}, {being.kind}, {state}" + (f", holds {', '.join(held)}" if held else "") + (f". {being.description}" if being.description else ""))
        if lying:
            lines.append(f"On the ground: {', '.join(lying)}.")
        return "\n".join(lines)

    def move(self, who: str, to: str) -> str:
        being = self.being(who)
        if not being.alive:
            raise WorldError(f"{being.name} is dead and goes nowhere.")
        origin = self.places[being.place]
        target = next((self.places[t] for d, t in origin.exits.items() if d == to.lower()), None) or self.place(to)
        if target.id == origin.id:
            raise WorldError(f"{being.name} is already in {origin.name}.")
        if target.id not in origin.exits.values():
            raise WorldError(f"{target.name} is not next to {origin.name}. Exits from {origin.name}: {self.exits_text(origin)}.")
        being.place = target.id
        if being.kind == "hero":
            self.focus = target.id
        self.clock += 5
        return self.note("move", f"{being.name} goes from {origin.name} to {target.name}")

    def give(self, item: str, to: str) -> str:
        """Moves an item to a being or onto the ground of a place. Whoever hands it over must be in the same place."""
        thing = self.item(item)
        current = self.beings[thing.holder].place if thing.holder else thing.place
        receiver = self.beings.get(slug(to)) or next((b for b in self.beings.values() if b.name.lower() == to.lower()), None)
        if receiver is not None:
            if receiver.place != current:
                raise WorldError(f"{thing.name} is in {self.places[current].name} and {receiver.name} is in {self.places[receiver.place].name}. Move one of them first.")
            if not receiver.alive:
                raise WorldError(f"{receiver.name} is dead and cannot take anything.")
            thing.holder, thing.place = receiver.id, ""
            return self.note("item", f"{receiver.name} now holds {thing.name}")
        where = self.place(to)
        if where.id != current:
            raise WorldError(f"{thing.name} is in {self.places[current].name}, not in {where.name}. An item is put down where its holder stands.")
        thing.holder, thing.place = "", where.id
        return self.note("item", f"{thing.name} now lies in {where.name}")

    def change_hp(self, who: str, amount: int, reason: str) -> str:
        being = self.being(who)
        if not being.alive and amount > 0:
            raise WorldError(f"{being.name} is dead. Healing does not bring the dead back.")
        before = being.hp
        being.hp = max(0, min(being.max_hp, being.hp + amount))
        text = f"{being.name}: {before} to {being.hp} hp ({reason})"
        if being.hp == 0 and being.alive:
            text += ". " + self._dies(being)
        return self.note("hp", text)

    def _dies(self, being: Being) -> str:
        being.alive = False
        dropped = [item for item in self.items.values() if item.holder == being.id]
        for item in dropped:
            item.holder, item.place = "", being.place
        return f"{being.name} dies" + (f" and drops {', '.join(item.name for item in dropped)}" if dropped else "")

    def attack(self, attacker: str, target: str, weapon: str = "") -> str:
        """One attack: d20 plus the attack bonus against the armor of the target. A natural 20 doubles the dice."""
        one, other = self.being(attacker), self.being(target)
        if not one.alive or not other.alive:
            raise WorldError(f"{(one if not one.alive else other).name} is dead.")
        if one.id == other.id:
            raise WorldError("Nobody attacks themselves here.")
        if one.place != other.place:
            raise WorldError(f"{one.name} is in {self.places[one.place].name} and {other.name} is in {self.places[other.place].name}. They cannot reach each other.")
        dice, using = one.damage, ""
        if weapon:
            arm = self.item(weapon)
            if arm.holder != one.id:
                raise WorldError(f"{one.name} does not hold {arm.name}.")
            if not arm.damage:
                raise WorldError(f"{arm.name} is not a weapon.")
            dice, using = arm.damage, f" with {arm.name}"
        hit = self.roll("d20", f"{one.name} attacks {other.name}{using}")
        natural = hit["faces"][0]
        total = natural + one.attack
        self.clock += 1
        if natural == 1 or (natural != 20 and total < other.armor):
            return self.note("fight", f"{one.name} misses {other.name}: {natural}{one.attack:+d} = {total} against armor {other.armor}")
        harm = self.roll(dice, "damage")["total"]
        if natural == 20:
            harm += self.roll(dice, "critical hit: the dice again")["total"]
        harm = max(1, harm)
        other.hp = max(0, other.hp - harm)
        text = f"{one.name} hits {other.name}{using} for {harm}{' (critical)' if natural == 20 else ''}: {other.hp}/{other.max_hp} hp left"
        if other.hp == 0:
            text += ". " + self._dies(other)
        return self.note("fight", text)

    def check(self, who: str, skill: str, difficulty: int) -> str:
        being = self.being(who)
        if not 1 <= difficulty <= 40:
            raise WorldError("Difficulty goes from 1 to 40. 10 is easy, 15 is hard, 20 is very hard.")
        bonus = being.skills.get(skill.lower(), 0)
        natural = self.roll("d20", f"{being.name} tries {skill}")["faces"][0]
        passed = natural + bonus >= difficulty
        return self.note("check", f"{being.name} {'succeeds' if passed else 'fails'} at {skill}: {natural}{bonus:+d} = {natural + bonus} against {difficulty}")

    def pass_time(self, minutes: int) -> str:
        if not 1 <= minutes <= 7 * 24 * 60:
            raise WorldError("Between 1 minute and 7 days.")
        self.clock += minutes
        return self.note("time", f"{minutes} minutes pass. It is now {self.time()}")

    # ---- the memory of the game master ----

    def remember(self, key: str, fact: str) -> str:
        self.facts[slug(key)] = fact
        return self.note("fact", f"Established: {key} = {fact}")

    def recall(self, about: str = "") -> str:
        words = about.lower().split()
        facts = [f"{key}: {fact}" for key, fact in self.facts.items() if not words or any(w in key or w in fact.lower() for w in words)]
        events = [f"#{e['n']} {e['time']}: {e['text']}" for e in self.journal if e["kind"] != "fact" and words and any(w in e["text"].lower() for w in words)]
        if not facts and not events:
            return f'Nothing is established about "{about}". What is not written here is not canon yet: decide it and call remember.'
        return "\n".join((["Facts:"] + facts if facts else []) + (["In the journal:"] + events[-12:] if events else []))

    def sheet(self, who: str) -> str:
        being = self.being(who)
        held = [f"{item.name}{' (' + item.damage + ')' if item.damage else ''}" for item in self.items.values() if item.holder == being.id]
        skills = ", ".join(f"{name} {bonus:+d}" for name, bonus in being.skills.items()) or "none"
        return (f"{being.name}, {being.kind}, {'alive' if being.alive else 'dead'}, in {self.places[being.place].name}\n"
                f"Hit points {being.hp}/{being.max_hp}, armor {being.armor}, attack {being.attack:+d}, damage {being.damage}\n"
                f"Skills: {skills}\nHolds: {', '.join(held) or 'nothing'}" + (f"\n{being.description}" if being.description else ""))

    def map(self) -> str:
        """The places of the level the table is looking at, drawn on a grid. @ marks where heroes are."""
        if not self.places:
            return "(no places yet)"
        level = self.places[self.focus].level if self.focus in self.places else 0
        here = [place for place in self.places.values() if place.level == level]
        heroes = {being.place for being in self.beings.values() if being.kind == "hero" and being.alive}
        min_x, min_y = min(p.x for p in here), min(p.y for p in here)
        width, height = max(p.x for p in here) - min_x + 1, max(p.y for p in here) - min_y + 1
        grid = [[" "] * (width * 6) for _ in range(height * 2)]
        legend = []
        for number, place in enumerate(sorted(here, key=lambda p: (p.y, p.x)), 1):
            col, row = (place.x - min_x) * 6, (place.y - min_y) * 2
            label = "@" if place.id in heroes else str(number % 100)
            grid[row][col:col + 4] = list(f"[{label:>2}]")
            if "east" in place.exits and self.places[place.exits["east"]].level == level:
                grid[row][col + 4:col + 6] = list("--")
            if "south" in place.exits and self.places[place.exits["south"]].level == level:
                grid[row + 1][col + 2] = "|"
            stairs = [d for d in ("up", "down") if d in place.exits]
            legend.append(f"{number:>2} {place.name}" + (" (heroes here)" if place.id in heroes else "") + (f", stairs {' and '.join(stairs)}" if stairs else ""))
        drawing = "\n".join("".join(row).rstrip() for row in grid).rstrip()
        return f"Level {level}\n{drawing}\n\n" + "\n".join(legend)

    # ---- saving ----

    def to_dict(self) -> dict:
        return {"seed": self.seed, "rolls": self.rolls, "clock": self.clock, "focus": self.focus, "facts": self.facts, "journal": self.journal,
                "places": [asdict(p) for p in self.places.values()], "beings": [asdict(b) for b in self.beings.values()],
                "items": [asdict(i) for i in self.items.values()]}

    @classmethod
    def from_dict(cls, data: dict) -> "World":
        world = cls(data["seed"])
        world.rolls, world.clock, world.focus = data["rolls"], data["clock"], data["focus"]
        world.facts, world.journal = data["facts"], data["journal"]
        world.places = {p["id"]: Place(**p) for p in data["places"]}
        world.beings = {b["id"]: Being(**b) for b in data["beings"]}
        world.items = {i["id"]: Item(**i) for i in data["items"]}
        return world

    def save(self, path: Path) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        temporary = path.with_suffix(".tmp")
        temporary.write_text(json.dumps(self.to_dict(), indent=1), encoding="utf-8")
        temporary.replace(path)     # the save file is never half written

    @classmethod
    def load(cls, path: Path) -> "World":
        return cls.from_dict(json.loads(path.read_text(encoding="utf-8")))
