# A recorded session

A real session of an AI agent at this table, unedited except that the client's own tool-loading call at the
start is left out. The agent was Claude Sonnet 5.5 in Claude Code (`claude -p`, with this server as its only
tool source), on 2026-12-10. It made 17 tool calls in 26 seconds; the world refused none of them.

The task it was given: run a short solo session for the hero Ana with seed 7, ask the innkeeper about the
cellar, go down, fight two monsters, stop under 5 hit points. Lines starting with **a tool name** are the
agent's calls; the boxes are what the server answered; the rest is the agent's story.

The dice were not kind. The agent could not make them kinder: that is the point of the server.

The world at the end of this session is in `examples/session-world.json`.

---

Ana steps out of the rain and into a tale not yet written. The table is set, and the dice are ready.

> **new_adventure**(heroes=["Ana"], seed=7)

> ```
> A new adventure begins in The Drowned Piper (seed 7). Heroes: Ana.
> 
> Taproom (day 1, 08:00)
> The common room of The Drowned Piper. A low fire, four tables, and a trapdoor behind the bar that nobody looks at.
> Exits: north to Yard, down to Cellar Stairs.
> - Irsa Vane, npc, 8/8 hp, holds Rusty Key. The innkeeper. Friendly, quick with the jug, and watchful whenever the cellar is mentioned.
> - Ana, hero, 12/12 hp, holds Ana's Sword, Torch. A traveller who came in out of the rain.
> 
> Secrets and the goal are in recall().
> ```

> **recall**()

> ```
> Facts:
> the-inn: The Drowned Piper, the only inn of the village of Lowmere
> secret-of-irsa-vane: Irsa Vane sells the cellar's old wine without knowing whose cellar it was. The heroes do not know this yet.
> the-goal: The Sealed Ledger lies in the Mushroom Garden, the deepest room. The heroes do not know it exists.
> ```

> **check**(who="Ana", skill="persuasion", difficulty=10)

> ```
> Ana fails at persuasion: 3+2 = 5 against 10
> ```

> **move**(who="Ana", to="down")

> ```
> Ana goes from Taproom to Cellar Stairs
> ```

Ana's torch throws a shaky glow down the damp steps. She looks around before going any further.

> **look**()

> ```
> Cellar Stairs (day 1, 08:05)
> Worn steps under the trapdoor. The air that comes up is colder than a cellar should be.
> Exits: up to Taproom, east to Collapsed Hall.
> - Ana, hero, 12/12 hp, holds Ana's Sword, Torch. A traveller who came in out of the rain.
> ```

The cold air tugs at Ana's cloak, and the only way forward is east. She follows it.

> **move**(who="Ana", to="east")

> ```
> Ana goes from Cellar Stairs to Collapsed Hall
> ```

> **look**()

> ```
> Collapsed Hall (day 1, 08:10)
> Half the ceiling lies on the floor. Cold air comes from behind the rubble.
> Exits: west to Cellar Stairs, north to Old Chapel.
> - Ana, hero, 12/12 hp, holds Ana's Sword, Torch. A traveller who came in out of the rain.
> ```

Rubble crunches under Ana's boots, and the hall is empty. A gap in the north wall leads toward what looks like a chapel.

> **move**(who="Ana", to="north")

> ```
> Ana goes from Collapsed Hall to Old Chapel
> ```

> **look**()

> ```
> Old Chapel (day 1, 08:15)
> A stone table, a cracked basin and a painting of a face that was scratched out.
> Exits: south to Collapsed Hall, east to Flooded Passage.
> - Cellar Rat, monster, 4/4 hp. As long as a forearm, and not afraid.
> - Ana, hero, 12/12 hp, holds Ana's Sword, Torch. A traveller who came in out of the rain.
> ```

A Cellar Rat the length of a forearm bares its teeth beside the stone table. Ana raises her sword and strikes first.

> **attack**(attacker="Ana", target="Cellar Rat", weapon="Ana's Sword")

> ```
> Ana hits Cellar Rat with Ana's Sword for 6: 0/4 hp left. Cellar Rat dies
> ```

The blade bites deep, and the rat falls still before it can answer. Ana wipes the steel and looks for the way on, east into the flooded passage.

> **move**(who="Ana", to="east")

> ```
> Ana goes from Old Chapel to Flooded Passage
> ```

> **look**()

> ```
> Flooded Passage (day 1, 08:21)
> Black water stands ankle deep. Something has worn a path through the silt.
> Exits: west to Old Chapel, north to Bone Niche.
> - Mould Hound, monster, 9/9 hp. A dog shape of grey fur and spores. It makes no sound at all.
> - Ana, hero, 12/12 hp, holds Ana's Sword, Torch. A traveller who came in out of the rain.
> ```

A silent hound of grey spores rises from the black water. Ana sets her feet in the silt and swings.

> **attack**(attacker="Ana", target="Mould Hound", weapon="Ana's Sword")

> ```
> Ana hits Mould Hound with Ana's Sword for 1: 8/9 hp left
> ```

The blade barely scratches the spore-furred hide. The hound lunges back in answer.

> **attack**(attacker="Mould Hound", target="Ana")

> ```
> Mould Hound hits Ana for 6 (critical): 6/12 hp left
> ```

The hound's jaws clamp hard on Ana's arm and tear. She grits her teeth and cuts back.

> **attack**(attacker="Ana", target="Mould Hound", weapon="Ana's Sword")

> ```
> Ana misses Mould Hound: 3+3 = 6 against armor 12
> ```

Her swing skids off wet fur and finds only air. The hound closes in again.

> **attack**(attacker="Mould Hound", target="Ana")

> ```
> Mould Hound hits Ana for 5: 1/12 hp left
> ```

Ana is down to 1 hit point, which is below the 5 hit points the session allows. She has met two monsters and fought both with her sword, so the session ends here.

**Recap:** Irsa Vane stonewalled Ana's question about the cellar. Ana went down anyway, killed a Cellar Rat in the Old Chapel with one blow, then met a Mould Hound in the Flooded Passage. The hound left her at 1 of 12 hit points with the beast still on its feet at 8 of 9, so she must retreat to the stairs.
