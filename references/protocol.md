# The protocol under the game

BugBoss is a game-shaped enforcement of four engineering disciplines that
are well known and routinely skipped under pressure. This file is the
serious part; the stat cards are just how it gets you to do it.

## 1. Reproduce before you fix

The summoning ritual. A boss cannot be charted until the report names
the repro steps, the components, and an honest severity. If you cannot
summon the boss, you cannot slay it - and that is the point: a bug you
cannot reproduce is a bug you cannot verify a fix for.

## 2. Hypothesize before you strike

A weakness is a root-cause hypothesis **paired with the experiment that
would confirm or disprove it** (`weaken --hypothesis ... --attack ...`).
A hypothesis without an attack is not accepted by the workflow - it is a
hunch, and hunches are how afternoons die. This mirrors the classical
scientific method applied to debugging, as taught by essentially every
serious debugging guide: form a hypothesis, design the experiment,
observe, conclude.

## 3. No fix without a confirmed root cause and evidence

The killing blow is the only place a "fix" can enter the campaign, and
the engine refuses it without:

1. at least one strike (you fought, not guessed);
2. a weakness whose *current* verdict is `confirmed` (you found the
   actual cause);
3. reproduction evidence **before** the fix and **after** the fix (the
   bug demonstrably existed and demonstrably stopped).

If the root-cause hypothesis is later overturned, the strike log still
holds every verdict flip - the campaign is an append-mostly record of
what was actually learned, not a story of what worked.

## 4. The postmortem that actually gets written

Postmortems fail socially: they are long, they are due at midnight, and
nobody reads them back. BugBoss makes the postmortem a **loot drop** -
one sentence, required at the moment of victory, stored forever in the
codex next to the bug it came from. The engine's rules enforce
blameless language by construction: bosses are the villains, people are
party members. "The Void attacked the checkout flow" is the only framing
the game naturally produces.

## Why gamified

Not for decoration. Empirical research on gamification in software
engineering reports positive effects on developer engagement and
motivation (e.g. Stol et al., "Gamification in software engineering: the
mediating role of developer engagement and job satisfaction", 2021;
Garcia et al., "A framework for gamification in software engineering",
2017), and boss fights are a recognized behavioral-design pattern for
structuring hard, effortful challenges. BugBoss uses that engagement
machinery to make the boring-but-right behaviors (writing the repro,
designing the experiment, recording evidence, writing the one-sentence
lesson) the *path to XP*, while making the tempting-but-wrong behavior
(random fixes, fake victories) impossible.

The XP system is honest on purpose:

- XP comes only from verified kills (fleeing awards nothing);
- every formula is public, deterministic, and pinned by tests;
- `validate` recomputes the XP ledger from the victory records, so an
  edited save file loses rank instead of gaining it;
- grind is visible: the codex shows strike counts per boss, so a boss
  that took 40 strikes reads as a warning, not a trophy.

## What BugBoss is not

- Not a bug tracker. It tracks *fights and what they taught you*, not
  assignment, workflow, or notifications. Use a tracker for those.
- Not a monitoring or crash-reporting tool. It starts after you have a
  report in hand.
- Not a root-cause oracle. The classifier and hunt hints are heuristics
  that give you a starting point; the confirmed weakness is the only
  thing the engine ever treats as truth, and a human confirmed it with
  an experiment.
- Not multiplayer infrastructure. The campaign is a local directory,
  versionable in git if a team wants shared codex history.

## Blameless language policy

The engine's copy never names people and never asks for a culprit. The
`flee` command's reason field is labeled blameless in the log, and the
loot format ("what this boss taught us") has no slot for blame. If a
user inserts blame into free-text fields, the log still renders it as
quoted data - visibly the speaker's words, not the campaign's.
