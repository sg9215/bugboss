# Engine reference

`bugboss.py` - a single-file, zero-dependency campaign engine.
Python >= 3.10, standard library only, no network, no shell, no dynamic
execution, atomic JSON writes.

## Command line

All commands accept `--campaign DIR` (default `./.bugboss`).

### new - summon a boss

```
bugboss.py new --title TEXT --severity 1..5 --components "a, b"
               [--symptoms TEXT] [--repro STEP] [--repro STEP ...]
               [--species KEY] [--json FILE]
```

`--json FILE` (or `-` for stdin) accepts an object with keys `title`,
`severity`, `components` (list or comma string), `symptoms`, `repro`
(list), `species`. Unknown keys are rejected. Explicit flags override
JSON values. Output: the boss stat card, plus a duplicate warning for an
active boss with the same signature, plus a respawn alert for a slain
one.

### weaken - chart a root-cause hypothesis

```
bugboss.py weaken BOSS --hypothesis TEXT --attack TEXT
```

Weakness ids are assigned by the engine (`w1`, `w2`, ...). Max 10
weaknesses per boss.

### strike - record an experiment result

```
bugboss.py strike BOSS --weakness ID --verdict confirmed|disproved|inconclusive
                      [--evidence TEXT] [--note TEXT]
```

`confirmed` and `disproved` **require** `--evidence`. Verdicts may flip
as evidence improves; every strike is journaled. Damage: disproved 10,
inconclusive 15, confirmed 40 (HP cannot go below 0). Max 60 strikes per
boss.

### vanquish - the killing blow

```
bugboss.py vanquish BOSS --fix TEXT --loot TEXT
                        --evidence-before TEXT --evidence-after TEXT
                        [--weakness ID]
```

Refused unless: at least one strike exists; some weakness's current
verdict is `confirmed` (optionally the one named by `--weakness`); and
all four text fields are present. On success: HP -> 0, status `slain`,
victory record written, XP awarded, codex updated, victory scroll
printed.

### flee - retreat honestly

```
bugboss.py flee BOSS --why TEXT
```

Sets status `fled`. No XP. The boss stays in the codex, undefeated.

### codex - the bestiary

```
bugboss.py codex [--species KEY] [--slain] [--active] [--respawn-check FILE]
```

Without flags: lists every boss (id, species, severity, status icon,
strike count, title). `--respawn-check FILE` classifies a JSON report
(`title` required; `components`, `symptoms`, `species` optional;
defaults `components` to `["unknown"]`) and prints matching strategies
without creating anything.

### rank - the hunter's license

Prints rank, level, party XP, kills, top species tally, XP to next rank.

### stat / log - re-render artifacts

`stat BOSS` prints the current boss card. `log BOSS` prints the battle
log.

### validate - integrity with teeth

Checks every file against the schema and the formulas: bounds on all
text, derived stats recomputed (`max_hp`, `level`, `rarity`), id
sequencing, signature index completeness, kills vs. slain count, and
`party_xp` recomputed from the sum of victory XP. Exit 2 on any
failure, with one `FAIL <file>: <problems>` line per problem.

### selfcheck - engine invariants

13 formula/classifier/sanitation checks with no campaign involved.
Exit 1 on failure. Run by CI on every Python version.

## Exit codes

| Code | Meaning |
|---|---|
| 0 | success |
| 1 | usage or validation error (stderr message, no user content echoed) |
| 2 | integrity failure (validate only) |

## Campaign directory layout

```
.bugboss/
  codex.json          # party XP ledger, kills, species encounters,
                      # next id, respawn signature index
  bosses/bb-0001.json # one file per boss (full hunt state + victory)
  battlelog/bb-0001.md# append-only per-boss journal, newest at the end
```

Boss and weakness ids are engine-assigned; no user text ever becomes a
filename, so path traversal via a bug title is structurally impossible.

## Boss file schema (abridged)

```json
{
  "schema": 1, "id": "bb-0001", "title": "...", "species": "doppelganger",
  "species_source": "classifier", "components": ["payments"],
  "severity": 4, "symptoms": "...", "repro": ["step"],
  "max_hp": 90, "hp": 0, "level": 6, "rarity": "epic",
  "status": "active|slain|fled", "created": "...", "updated": "...",
  "weaknesses": [{"id": "w1", "hypothesis": "...", "attack": "...",
                   "verdict": "confirmed|disproved|inconclusive|untested",
                   "evidence": "..."}],
  "strikes": [{"ts": "...", "weakness": "w1", "verdict": "...",
                "damage": 40, "note": "..."}],
  "victory": null | {"ts": "...", "root_cause": "w2", "fix": "...",
                     "evidence_before": "...", "evidence_after": "...",
                     "loot": "...", "xp": 255, "strikes_taken": 2}
}
```

## Input limits (reject, never truncate)

| Field | Limit |
|---|---|
| title | 200 chars |
| symptoms | 4000 chars |
| repro | 20 steps x 500 chars |
| components | 5 x 80 chars |
| weaknesses | 10 per boss |
| hypothesis / attack | 1000 chars |
| evidence | 2000 chars |
| fix | 2000 chars |
| loot | 500 chars |
| note / flee reason | 500 chars |
| strikes | 60 per boss |
| bosses | 9999 per campaign |

Text sanitation on every field: non-strings and empty text rejected;
newlines normalized; Unicode control (Cc) and format (Cf) characters
stripped (RTL overrides, zero-width joiners and friends cannot smuggle
themselves into the record); oversize rejected. Display truncation
happens only at render time; storage keeps full sanitized text.

## Determinism and testing

No randomness of any kind: stats are formulas, ids are sequences. A
fixed clock for tests and docs is available via the `BUGBOSS_NOW`
environment variable (used by `examples/make-examples.sh`, which
regenerates every committed example from a real run; CI replays it and
fails on drift).

## Error handling philosophy

- Errors are specific, short, and never echo user-supplied content
  (injection-proof by construction).
- A campaign file that no longer matches the expected shape (manual
  edit, damage) produces `error: campaign data is corrupted - run
  'bugboss.py validate'` instead of a traceback.
- JSON writes are atomic (temp file + rename), so an interrupted write
  never destroys a campaign record.
