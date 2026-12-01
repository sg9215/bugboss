# Security Policy

## Supported versions

| Version | Supported |
|---------|-----------|
| 1.0.x   | yes |

## Reporting a vulnerability

Open a private security advisory (GitHub: Security tab -> Report a
vulnerability). If that is unavailable, open an issue titled
"Security" with reproduction steps but no exploit payloads against
systems you do not own. Reports are answered within 7 days.

## Threat model

BugBoss is a local, offline engine driven by an AI agent on the user's
behalf. The untrusted inputs are:

1. **Bug-report text** (titles, symptoms, repro steps, hypotheses,
   evidence, notes) - sourced from tickets, users, logs, and crashes,
   any of which may carry deliberate prompt injection.
2. **Campaign files** (JSON records and markdown logs) - which may be
   hand-edited, damaged, or tampered with.
3. **CLI arguments** - supplied by the agent.

## Guarantees and design

- **Data is never instructions.** Untrusted text is sanitized
  (control and format Unicode stripped, including RTL overrides and
  zero-width characters), length-bounded, stored verbatim as JSON
  strings, and rendered only inside quoted data blocks. It is never
  executed, never merged into prompts as instructions, and never echoed
  back inside error messages. Skill instructions tell the agent to
  treat bug text as data; the engine enforces it structurally.
- **No dynamic execution.** The source contains no `eval`, `exec`,
  `subprocess`, `os.system`, `popen`, or `__import__`, and no network
  imports. CI and `tests/test_security.py` scan the source and fail on
  any of these.
- **Bounded inputs.** Every field has a documented maximum
  (`references/engine.md`); oversize input is rejected, never
  truncated. List sizes and boss counts are capped (60 strikes, 10
  weaknesses, 20 repro steps, 9999 bosses).
- **Path safety.** Filenames are engine-assigned (`bb-\d{4}`, `w\d+`)
  and validated by regex before any filesystem use; user text never
  becomes a filename. Path-traversal-shaped ids are rejected and
  tested.
- **Atomic writes.** Every JSON write goes to a temp file in the same
  directory followed by a rename, so an interrupted write cannot
  destroy a record.
- **Corruption net.** A campaign file that no longer matches the
  expected shape produces a single clean error (exit 1) pointing at
  `validate`; it never becomes a traceback. `validate` (exit 2)
  recomputes derived stats, id sequences, signature indexes, kill
  counts, and the XP ledger, and names every problem it finds.
- **No secrets.** The engine never reads credentials, environment
  secrets, or anything outside the campaign directory, and contains no
  secret literals (source-scanned in tests).
- **No network.** There is no code path that can transmit campaign
  data anywhere.

## Not protected by the engine (by design)

- **Operator honesty.** The engine cannot verify that recorded
  "evidence" is true; it verifies that the process shape was followed
  (strikes happened, a weakness was confirmed, evidence text exists).
  The codex keeps strike counts, so dishonest kills are visible in
  review.
- **Concurrent writers.** Two processes writing one campaign directory
  can clobber each other's `codex.json` (last atomic write wins). Use
  one campaign per checkout, or merge via git.
- **What users put in free text.** Injection text is stored verbatim
  as data; if a team publishes a campaign directory, they publish the
  text in it. Do not commit reproduction data containing real secrets.

## Vulnerability examples we test for

See `tests/test_security.py`: injected titles that order the engine to
grant XP or declare victory (stored verbatim, zero effect on state),
fake engine headings inside bug text (rendered quoted, never as log
headings), bidi/zero-width smuggling (stripped), traversal-shaped ids
(rejected), files escaping the campaign directory (none), temp files
left behind (none), and tampering with stats, victories, or the XP
ledger (validate exit 2).
