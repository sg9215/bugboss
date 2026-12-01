# Examples - real artifacts from a real run

Every file in this directory is **verbatim engine output** from the demo
campaign below. Nothing was hand-written. `make-examples.sh` replays the
whole campaign with a fixed clock (`BUGBOSS_NOW`) and regenerates every
file deterministically; CI replays it and fails if the committed files
drift from the engine's actual output.

## The demo campaign

A checkout bug is reported: order totals differ between page refreshes
under concurrent load. The party summons the boss, charts two root-cause
hypotheses, strikes both (one disproved, one confirmed with evidence),
lands the killing blow, and later - after the same species resurfaces in
the gift-card flow - gets a respawn alert serving the old strategy.

| File | Command that produced it |
|---|---|
| `stat-card.md` | `new` - the boss card at the moment of summoning |
| `victory-scroll.md` | `vanquish` - the certified kill (+255 XP, rank-up) |
| `battle-log.md` | `log bb-0001` - the full append-only journal of the fight |
| `respawn-alert.md` | a second `new` (same species + component) - the regression alert with the prior winning strategy |
| `rank-card.md` | `rank` - the hunter's license after the day |
| `codex.json` | a copy of the campaign's codex ledger itself |

## Reproduce

```bash
bash examples/make-examples.sh
git diff --exit-code -- examples/   # must show no changes
```

The XP math, visible in `codex.json` and `victory-scroll.md`:
severity 4 (120) + level 6 (60) + first Doppelganger slain (50) +
efficient hunt, 2 strikes (25) = **255 XP** - Debug Scout.
