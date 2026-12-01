# Contributing to BugBoss

Thanks for joining the hunt.

## Ground rules

- Quality over quantity, evidence over claims. This repo's whole point
  is honest debugging; a PR that fakes a green build is the ultimate
  irony and will be closed.
- MIT license; by contributing you agree your contribution is MIT
  licensed.

## Reporting bugs

We practice what we preach, so a good bug report is a boss report:

1. Reproduction steps (the summoning ritual).
2. What you expected, what happened.
3. The command(s) that triggered it, and the campaign file if possible.
4. If the engine misbehaved: `python3 bugboss.py selfcheck` and
   `python3 bugboss.py validate --campaign <dir>` output.

## Development setup

```bash
git clone https://github.com/sg9215/bugboss
cd bugboss
python3 -m unittest discover -s tests   # 90 tests
python3 bugboss.py selfcheck            # 13 invariants
```

Python >= 3.10, standard library only. **Do not add dependencies** -
zero-dependency is a security feature here.

## What good changes look like

- **New species**: add to `SPECIES` in `bugboss.py` with a real hunt
  hint (the attack pattern that kills that bug class), keywords in
  priority position, then pin classification in
  `tests/test_regressions.py`. Wrong priority order will fail the pins.
- **New rules/formulas**: change the formula AND the pins in the same
  PR, and update `references/archetypes.md` and the CHANGELOG. The
  examples in `examples/` must still replay byte-identically or be
  regenerated in the same PR.
- **Engine behavior**: every behavior change ships with a test. Run
  `bash examples/make-examples.sh && git diff --exit-code -- examples/`
  before submitting.

## Commit style

`feat:`, `fix:`, `docs:`, `test:`, `ci:` prefixes; imperative mood;
one logical change per commit.

## Security

See [SECURITY.md](SECURITY.md). Do not open issues with live payloads
against systems you do not own.
