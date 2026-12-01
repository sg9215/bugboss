## [2026-12-01T10:00:00+00:00] SUMMON - bb-0001

**bb-0001 summoned - The Doppelganger**

> Checkout total differs between page refreshes

- Species: doppelganger (classified by classifier)
- Level 6 · HP 90/90 · Rarity: epic
- Lair: payments, checkout
- Symptoms (quoted data):
> Order total changes when the page is refreshed during payment; happens under concurrent load; each …
- Summoning ritual (repro):
  1. Open checkout for order 42
  2. Fire two concurrent POST /pay calls for the same order
  3. Compare the totals on each response

## [2026-12-01T10:00:00+00:00] WEAKEN - bb-0001 w1

**New weakness charted: w1**

> weakness: The order total is recomputed from a stale cache entry after an update

> attack: Add cache-miss logging and compare the first and second GET of the same order

## [2026-12-01T10:00:00+00:00] WEAKEN - bb-0001 w2

**New weakness charted: w2**

> weakness: Read-then-write race on order.total in OrderService: two requests interleave without a lo…

> attack: Reproduce with two concurrent POST /pay calls for the same order and log the interleaving

## [2026-12-01T10:00:00+00:00] STRIKE - bb-0001 w1

**Strike on w1: disproved** (-10 HP → 80/90)

> Wrong weakness - but the strike still taught you something.

> Cache showed a 100 percent hit rate; the stale-entry theory is dead

## [2026-12-01T10:00:00+00:00] STRIKE - bb-0001 w2

**Strike on w2: confirmed** (-40 HP → 40/90)

> The weakness is real - it staggers!

> Two concurrent payments interleaved: both requests read total=80, one wrote 160, the other wrote 100

## [2026-12-01T10:00:00+00:00] VANQUISH - bb-0001

**bb-0001 slain - The Doppelganger**

Killing blow (fix):
> Wrap the total read-modify-write in a per-order advisory lock (SELECT ... FOR UPDATE inside the sam…

Reproduction before the kill:
> Two concurrent payments: final total 160 instead of 80 (reproduced 5/5 runs)

Reproduction after the kill:
> Two concurrent payments: final total exactly 80 (verified 50/50 runs)

Loot (micro postmortem, dropped for the codex):
> Shared mutable state needs a lock at the write site, not at the caller. Any read-modify-write acros…
