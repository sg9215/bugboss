#!/usr/bin/env bash
# Regenerate every artifact in examples/ from a real engine run.
#
# The whole demo campaign is replayed with a fixed clock (BUGBOSS_NOW),
# so the output is byte-for-byte reproducible; CI reruns this script and
# fails if the committed examples drift from what the engine produces.
#
# Usage: bash examples/make-examples.sh

set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
CAMP="$(mktemp -d)/demo-campaign"
export BUGBOSS_NOW="2026-12-01T10:00:00+00:00"

py() { python3 "$ROOT/bugboss.py" --campaign "$CAMP" "$@"; }

# 1. A boss is summoned: the checkout doppelganger
py new --title "Checkout total differs between page refreshes" \
    --severity 4 --components "payments, checkout" \
    --symptoms "Order total changes when the page is refreshed during payment; happens under concurrent load; each reload shows a different total; no errors are logged" \
    --repro "Open checkout for order 42" \
    --repro "Fire two concurrent POST /pay calls for the same order" \
    --repro "Compare the totals on each response" \
    > "$ROOT/examples/stat-card.md"

# 2. Chart two root-cause hypotheses (weaknesses) with their attacks
py weaken bb-0001 \
    --hypothesis "The order total is recomputed from a stale cache entry after an update" \
    --attack "Add cache-miss logging and compare the first and second GET of the same order" \
    > /dev/null
py weaken bb-0001 \
    --hypothesis "Read-then-write race on order.total in OrderService: two requests interleave without a lock" \
    --attack "Reproduce with two concurrent POST /pay calls for the same order and log the interleaving" \
    > /dev/null

# 3. Strike both: one weakness disproved, one confirmed
py strike bb-0001 --weakness w1 --verdict disproved \
    --evidence "Cache showed a 100 percent hit rate; the stale-entry theory is dead" \
    > /dev/null
py strike bb-0001 --weakness w2 --verdict confirmed \
    --evidence "Two concurrent payments interleaved: both requests read total=80, one wrote 160, the other wrote 100" \
    > /dev/null

# 4. The killing blow: fix + before/after reproduction evidence + loot
py vanquish bb-0001 --weakness w2 \
    --fix "Wrap the total read-modify-write in a per-order advisory lock (SELECT ... FOR UPDATE inside the same transaction)" \
    --loot "Shared mutable state needs a lock at the write site, not at the caller. Any read-modify-write across a network hop is a race waiting to happen - take the lock where the data lives." \
    --evidence-before "Two concurrent payments: final total 160 instead of 80 (reproduced 5/5 runs)" \
    --evidence-after "Two concurrent payments: final total exactly 80 (verified 50/50 runs)" \
    > "$ROOT/examples/victory-scroll.md"

# 5. The full battle log of the slain boss
py log bb-0001 > "$ROOT/examples/battle-log.md"

# 6. A respawn: the same species returns in the gift-card flow
py new --title "Gift card balance race on redemption" \
    --severity 3 --components payments \
    --symptoms "Two concurrent redemptions race; the balance differs between refreshes" \
    > "$ROOT/examples/respawn-alert.md"

# 7. The hunter's license after the campaign day
py rank > "$ROOT/examples/rank-card.md"

# 8. The campaign's codex data file, exactly as the engine keeps it
cp "$CAMP/codex.json" "$ROOT/examples/codex.json"

# 9. The freshly replayed campaign must validate clean
py validate > /dev/null

echo "examples regenerated from a real engine run (campaign: demo-campaign)"
