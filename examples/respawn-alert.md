╔══════════════════════════════════════════════════════════════╗

  ⚔  BOSS CARD - bb-0002
  The Doppelganger · [RARE] · never the same face twice
  "Gift card balance race on redemption"
  ──────────────────────────────────────────────────────────
  Level 3    HP 60/60    Severity 3/5
  Lair: payments
  Weaknesses: 0 found · 0 tested · 0 confirmed

  Hunt hint: Hunt shared mutable state and read-modify-write seq…

╚══════════════════════════════════════════════════════════════╝

⚠  RESPAWN ALERT ⚠
A The Doppelganger with this signature has been slain before (bb-0001, slain 2026-12-01).
It came back. They always come back. Prior strategy:

  Root cause that killed it: Read-then-write race on order.total in OrderService: tw…
  Attack that confirmed it: Reproduce with two concurrent POST /pay calls for the s…
  Loot it dropped: Shared mutable state needs a lock at the write site, not at…

The old weakness is the first place to strike.
