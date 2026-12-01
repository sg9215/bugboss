# BugBoss ⚔

**Every bug is a boss fight. Slay it, loot it, and never fight the same boss
blind twice.**

[![CI](https://github.com/sg9215/bugboss/actions/workflows/ci.yml/badge.svg)](https://github.com/sg9215/bugboss/actions/workflows/ci.yml)
[![Python 3.10+](https://img.shields.io/badge/python-3.10%20%7C%203.11%20%7C%203.12%20%7C%203.13-blue)](#)
[![Zero dependencies](https://img.shields.io/badge/dependencies-0-success)](#)
[![License: MIT](https://img.shields.io/badge/license-MIT-green)](LICENSE)

BugBoss is an [agent skill](SKILL.md) that turns debugging into an RPG
campaign **with the discipline baked into the game rules**. Bugs are
summoned as bosses. Root-cause hypotheses are charted as weaknesses that
each require a concrete experiment. The fix is a killing blow the engine
refuses to certify without a confirmed root cause and before/after
reproduction evidence. Every kill drops loot - a one-sentence
micro-postmortem - into a persistent **Monster Codex**. And when a
long-dead boss **respawns** (hello, regression), the engine serves up the
winning strategy from last time before you take a single swing.

```
╔══════════════════════════════════════════════════════════════╗

  ⚔  BOSS CARD - bb-0001
  The Doppelganger · [EPIC] · never the same face twice
  "Checkout total differs between page refreshes"
  ──────────────────────────────────────────────────────────
  Level 6    HP 90/90    Severity 4/5
  Lair: payments, checkout
  Weaknesses: 0 found · 0 tested · 0 confirmed

  Hunt hint: Hunt shared mutable state and read-modify-write seq…

╚══════════════════════════════════════════════════════════════╝
```

## The problem

Debugging is where engineering discipline goes to die, especially under
pressure:

1. **Random-fix roulette.** Agents and humans alike start patching before
   understanding. The result: long afternoons, shaky fixes, and
   regressions that come back wearing a different hat.
2. **Postmortems never get written.** They are long, they are due at
   midnight, and nobody reads them back, so the same lessons get paid
   for again and again.
3. **Debugging knowledge evaporates.** When a bug "keeps happening",
   every fight starts from zero; the strategy that killed it last time
   lives in someone's fading memory.
4. **It is demoralizing.** Empirical work on gamification in software
   engineering (Stol et al. 2021; Garcia et al. 2017) consistently
   reports positive effects on developer engagement and motivation.

BugBoss attacks all four with one mechanism: **the game rules are the
engineering rules.**

## How a fight goes

| Command | What it does | What it enforces |
|---|---|---|
| `new` | Summons the boss: species, stats, hunt hint | A report without repro, components and severity cannot enter the campaign |
| `weaken` | Charts a root-cause hypothesis | A hypothesis without an attack (experiment) is rejected as a hunch |
| `strike` | Records the experiment result | Confirmed/disproved verdicts require evidence; disproved hypotheses still deal damage |
| `vanquish` | Certifies the kill | Refused without a confirmed root cause + before/after reproduction evidence |
| `flee` | Retreats honestly | No XP; no fake victories possible |
| `codex` | Lists the bestiary / checks respawns | Serves prior root causes, attacks and loot for a returning signature |
| `rank` | Hunter's license | XP is recomputed from victory records; editing the save file loses rank |
| `validate` | Integrity check | Exit 2 on any tampering with stats, XP ledger, or victory records |

The 17-species bestiary classifies the bug (**The Void** for nulls,
**The Mimic** for flaky tests, **The Revenant** for regressions,
**The Doppelganger** for races, **The Hydra** for dependency hell, ...)
and prints a **hunt hint** - the attack pattern that most often kills
that class.

## Quickstart

```bash
# summon the boss from a bug report
python3 bugboss.py new \
  --title "Checkout total differs between page refreshes" \
  --severity 4 --components "payments, checkout" \
  --symptoms "Order total changes on refresh under concurrent load" \
  --repro "Open checkout for order 42" \
  --repro "Fire two concurrent POST /pay calls" \
  --repro "Compare the totals on each response"

# chart two root-cause hypotheses with their experiments
python3 bugboss.py weaken bb-0001 \
  --hypothesis "Stale cache entry serves an old total" \
  --attack "Log cache hits; compare first vs second GET"
python3 bugboss.py weaken bb-0001 \
  --hypothesis "Read-then-write race on order.total" \
  --attack "Two concurrent POST /pay calls, log interleaving"

# strike both: one disproved, one confirmed - both with evidence
python3 bugboss.py strike bb-0001 --weakness w1 --verdict disproved \
  --evidence "100 percent cache hit rate; theory dead"
python3 bugboss.py strike bb-0001 --weakness w2 --verdict confirmed \
  --evidence "Both requests read total=80; one wrote 160, one wrote 100"

# the killing blow: fix + reproduction proof + loot (micro postmortem)
python3 bugboss.py vanquish bb-0001 --weakness w2 \
  --fix "Per-order advisory lock around the total update" \
  --evidence-before "Wrong total 5/5 runs" \
  --evidence-after "Correct total 50/50 runs" \
  --loot "Lock where the data lives, not where the caller sits."
```

All artifacts above are real engine output - see
[examples/](examples/), regenerated and byte-verified by CI.

## What makes it different

- **Not advice - an engine.** No "remember to do root-cause analysis";
  the workflow physically cannot reach a victory without it.
- **The bestiary is memory.** Respawn detection turns "this keeps
  happening" into "this exact boss died to this exact weakness - strike
  there first."
- **Micro-postmortems by design.** One sentence of loot per kill beats
  a blank postmortem template every time.
- **An honest XP ledger.** Formulas public, deterministic, and pinned
  by tests; `validate` recomputes the ledger from victory records, so
  tampering downgrades your rank.
- **Blameless by construction.** Bosses are the villains; people are
  party members.

## Architecture

```
bugboss.py            single-file engine (stdlib only, ~1200 lines)
references/           protocol, bestiary & formulas, CLI reference
examples/             real-run artifacts + reproducible replay script
tests/                90 unit tests: engine, validation, adversarial, pins
.github/workflows/    CI matrix, Python 3.10-3.13
SKILL.md              agent-facing entry point
```

Campaign data lives in one local directory (default `./.bugboss`):
`codex.json`, `bosses/*.json`, `battlelog/*.md`. Atomic JSON writes; no
user text ever becomes a filename.

## Security model

- **Untrusted data policy:** bug-report text may contain prompt
  injections. The engine treats it as data - sanitized (control/format
  Unicode stripped), length-bounded, stored verbatim, quoted in every
  log rendering, never executed, never honored as instructions, and
  never echoed back in error messages.
- **No network, no shell, no eval/exec/subprocess, no dependencies.**
  Pinned by source-scanning tests.
- **Bounded everything:** field lengths, list sizes, boss counts, all
  documented in [references/engine.md](references/engine.md).
- **Path safety:** engine-assigned ids only; traversal-shaped ids are
  rejected; the campaign sandbox is enforced and tested.
- **Atomic writes + corruption net:** interrupted writes never destroy
  records; a damaged file produces a clean corruption error, and
  `validate` names the exact problems.
- **No secrets:** the engine never asks for or stores credentials.
  Don't commit campaign directories containing sensitive reproduction
  data.

See [SECURITY.md](SECURITY.md) for the full policy and reporting
information.

## Testing

```bash
python3 -m py_compile bugboss.py     # syntax
python3 bugboss.py selfcheck         # 13 engine invariants
python3 -m unittest discover -s tests   # 90 tests
bash examples/make-examples.sh       # replay the demo campaign
git diff --exit-code -- examples/    # committed examples must match
```

CI runs all of the above on Python 3.10/3.11/3.12/3.13.

## Known limitations

- Classification is a keyword heuristic - useful starting point, not a
  truth engine. The operator can override with `--species`, and the
  override is recorded.
- Respawn detection matches `species + primary component` exactly;
  cross-component recurrences need a `codex --respawn-check` with
  candidate components.
- Single-machine, directory-shaped state: no server, no locking, no
  sync. Teams can share a codex via git; concurrent writers may clobber
  each other's `codex.json`.
- HP, levels and XP are motivation metrics, not project metrics. Do
  not put them in a performance review (seriously).
- Terminal output assumes UTF-8 (box-drawing characters); legacy
  Windows consoles may need `chcp 65001`.

## License

MIT - see [LICENSE](LICENSE).

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md). Bug reports and bestiary
contributions (new species with hunt hints!) are welcome - this repo
practices what it preaches, so a good bug report includes reproduction
steps and the codex entry it produced.
