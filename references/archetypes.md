# The Bestiary: species, stats, damage, XP and ranks

Everything in this file is pinned by tests (`tests/test_regressions.py`).
The engine is fully deterministic: no randomness of any kind. Every number
below is a formula, not a die roll.

## Classification

The engine classifies a boss by scanning the title + symptoms
(case-insensitive) against the catalog below, **in priority order - the
first species whose keyword appears wins**. Specific classes rank above
generic ones (a "regression of a race condition" is a Revenant: it came
back, and that is the more important fact). The operator can override the
classifier with `--species`; the override is recorded in the boss file
(`species_source: operator`) and is never silently mixed with classifier
results.

| Species | Archetype | Lore | Signature keywords (examples) |
|---|---|---|---|
| revenant | The Revenant | a boss that came back from the dead | regression, used to work, broke again, came back |
| iron-maiden | The Iron Maiden | holds your threads and never lets go | deadlock, mutex, circular wait |
| doppelganger | The Doppelganger | never the same face twice | race condition, concurrent, interleav |
| devourer | The Devourer | consumes everything and is never full | memory leak, oom, grows over time |
| mimic | The Mimic | pretends to be a real failure | flaky, intermittent, passes on retry |
| phantom | The Phantom | vanishes the moment you observe it | heisenbug, disappears when, only when debugging |
| hydra | The Hydra | cut one head, two more appear | dependency, version conflict, module not found |
| babel-serpent | The Babel Serpent | speaks in tongues | unicode, mojibake, charset |
| timekeeper | The Timekeeper | strikes at midnight, and at nine other times | timezone, utc, dst, leap year |
| gatekeeper | The Gatekeeper | blocks the worthy and unworthy alike | 401, 403, unauthorized, permission denied |
| banshee | The Banshee | screams when distant realms are unreachable | timeout, connection reset, cors, 502 |
| corruptor | The Corruptor | poisons everything it touches | data loss, truncat, silently dropped |
| trickster | The Trickster | fences are its playground | off by one, fencepost, boundary |
| void | The Void | stares back and consumes the unwary | null, none, segfault, keyerror |
| colossus | The Colossus | slow, patient, and enormous | slow, latency, n+1, grinds |
| shapeshifter | The Shapeshifter | a different beast in every realm | config, env var, works on my machine |
| nameless | The Nameless | not yet identified - still very killable | (fallback) |

Classification is a heuristic, not a law. It is correct often enough to
be useful and wrong harmlessly: the hunt hint it prints is a starting
point, and the operator can always override.

## Hunt hints

Every species carries a hunt hint printed on its stat card - the attack
pattern that most often kills that class (e.g. Doppelganger: hunt shared
mutable state and read-modify-write sequences; Timekeeper: run the case
with a fixed, injected clock in two timezones). The full list lives in
`SPECIES` in `bugboss.py`.

## Stats

- **HP** = `20 x severity + 10 x min(components - 1, 3)` - HP estimates
  the effort ahead, not the danger (severity does that). Range: 20-130.
- **Level** = `min(10, severity + min(components - 1, 3) + (1 if
  severity >= 4 else 0))` - scope and blast radius raise the level.
- **Rarity**: legendary if severity 5 or level >= 8; epic if severity 4;
  rare if severity 3; else common.
- **Severity** is the operator's honest rating of user impact on the
  classic 1-5 incident scale (1 cosmetic ... 5 production-down).

## Damage table

| Strike verdict | Damage | Meaning |
|---|---|---|
| disproved | 10 | hypothesis eliminated (still progress) |
| inconclusive | 15 | the experiment needs another blow |
| confirmed | 40 | root cause exposed - the boss staggers |

HP is an effort meter. It can hit zero with no confirmed weakness; the
engine then prints "The boss staggers but does not fall" and **still
refuses `vanquish`**. The only path to a kill is a confirmed weakness.
The damage values are deliberately small: a kill requires real
investigation, not button-mashing.

## XP

```
xp = severity * 30 + level * 10
   + 50  if this is the first boss of this species the party has slain
   + 25  if the kill took at most 3 strikes (efficient hunt)
```

Example: severity 4, level 6, first of species, 2 strikes = 120 + 60 +
50 + 25 = **255 XP** (this exact case is the demo campaign in
`examples/`, and is pinned by tests).

## Hunter ranks

| XP | Rank (level) |
|---|---|
| 0 | Intern Adventurer (1) |
| 100 | Bug Squire (2) |
| 250 | Debug Scout (3) |
| 450 | Crash Knight (4) |
| 700 | Root-Cause Ranger (5) |
| 1000 | Regression Reaper (6) |
| 1400 | Production Slayer (7) |
| 2000 | Tenfold Wizard (8) |
| 3000 | Grandmaster of the Void (9) |

XP is honest by construction: `validate` recomputes `party_xp` as the
sum of every recorded victory's XP and fails on any drift. You cannot
edit the save file and keep your rank.

## Respawn detection

A boss's signature is `species + "|" + first component` (case-folded).
When a new summon matches the signature of:

- a **slain** boss - the engine prints a RESPAWN ALERT with the prior
  root cause, prior attack and prior loot: a regression, and the old
  weakness is the first place to strike;
- an **active** boss - the engine warns that this fight is already
  open; one boss at a time.

Signature matching is deliberately conservative (exact species and
primary component). A same-species boss in a different component is a
new fight, not a respawn. For a broader search, use
`codex --respawn-check` with different candidate components.
