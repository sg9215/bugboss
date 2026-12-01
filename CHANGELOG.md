# Changelog

All notable changes to this project are documented in this file.
The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/)
and the project uses [Semantic Versioning](https://semver.org/).

## [1.0.0] - 2026-12-01

### Added

- Boss battle campaign engine: summon (`new`), `weaken`, `strike`,
  `vanquish`, `flee`, `codex`, `rank`, `stat`, `log`, `validate`,
  `selfcheck`.
- 17-species bestiary with classifier (priority-ordered keywords),
  per-species hunt hints, and operator override with recorded source.
- Deterministic stats: HP, level, rarity formulas; damage table
  (disproved 10 / inconclusive 15 / confirmed 40); XP formula
  (severity + level + first-of-species + efficient-hunt bonuses);
  9-tier hunter rank ladder.
- Victory gate: no kill without at least one strike, a confirmed
  root-cause weakness, and before/after reproduction evidence; loot
  (micro postmortem) required at the moment of victory.
- Monster Codex: persistent bestiary with respawn (regression)
  detection by species + primary-component signature, serving prior
  root causes, attacks and loot; duplicate-fight warning for active
  signatures.
- Untrusted-data policy: control/format Unicode stripped, input
  bounds on every field, verbatim storage, quoted rendering in all
  logs, no user content in error messages.
- Integrity: `validate` recomputes derived stats, id sequences,
  signature index, kill counts and the XP ledger (exit 2 on drift);
  atomic JSON writes; corruption net for damaged files.
- 90 unit tests (engine, validation, adversarial security, spec pins)
  and a 13-check selftest, run by CI on Python 3.10-3.13.
- Reproducible examples: `examples/make-examples.sh` replays the demo
  campaign with a fixed clock; CI verifies byte-identical output.

[1.0.0]: https://github.com/sg9215/bugboss/releases/tag/v1.0.0
