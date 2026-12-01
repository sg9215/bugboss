"""End-to-end engine tests: the full hunt cycle, stats, XP, respawn, flee."""

try:
    from .util import CampaignCase, run
except ImportError:  # flat discovery (python -m unittest discover -s tests)
    from util import CampaignCase, run


def summon(campaign, *extra):
    return run("new",
               "--title", "Checkout total differs between page refreshes",
               "--severity", "4",
               "--components", "payments, checkout",
               "--symptoms", "Order total changes on refresh under "
                            "concurrent load",
               *extra, campaign=campaign)


def hunt_cycle(campaign, boss="bb-0001"):
    """Summon, chart two weaknesses, strike both (disproved, confirmed)."""
    summon(campaign)
    run("weaken", boss,
        "--hypothesis", "Stale cache entry serves an old total",
        "--attack", "Log cache hits and compare first vs second GET",
        campaign=campaign)
    run("weaken", boss,
        "--hypothesis", "Read-then-write race on order.total",
        "--attack", "Two concurrent POST /pay calls, log interleaving",
        campaign=campaign)
    run("strike", boss, "--weakness", "w1", "--verdict", "disproved",
        "--evidence", "100 percent cache hit rate; theory dead",
        campaign=campaign)
    run("strike", boss, "--weakness", "w2", "--verdict", "confirmed",
        "--evidence", "Two concurrent payments interleaved; totals diverged",
        campaign=campaign)


def vanquish(campaign, boss="bb-0001", weakness=None):
    args = ["vanquish", boss,
            "--fix", "Per-order advisory lock around the total update",
            "--loot", "Lock where the data lives, not where the caller sits",
            "--evidence-before", "Wrong total 5/5 runs",
            "--evidence-after", "Correct total 50/50 runs"]
    if weakness is not None:
        args += ["--weakness", weakness]
    return run(*args, campaign=campaign)


class TestSummon(CampaignCase):

    def test_summon_creates_card_codex_and_log(self):
        result = summon(self.campaign)
        self.assertTrue(result.ok, result.err)
        self.assertIn("BOSS CARD - bb-0001", result.out)
        self.assertIn("The Doppelganger", result.out)
        boss = self.read_json("bosses/bb-0001.json")
        self.assertEqual(boss["status"], "active")
        self.assertEqual(boss["species"], "doppelganger")
        self.assertEqual(boss["species_source"], "classifier")
        self.assertEqual(boss["components"], ["payments", "checkout"])
        self.assertEqual(boss["severity"], 4)
        self.assertEqual(boss["max_hp"], 90)
        self.assertEqual(boss["hp"], 90)
        self.assertEqual(boss["level"], 6)
        self.assertEqual(boss["rarity"], "epic")
        codex = self.read_json("codex.json")
        self.assertEqual(codex["next_boss"], 2)
        self.assertEqual(codex["species_encounters"], {"doppelganger": 1})
        self.assertIn("doppelganger|payments",
                      codex["signature_index"])
        log = self.read_text("battlelog/bb-0001.md")
        self.assertIn("SUMMON - bb-0001", log)

    def test_ids_sequence_and_stats_vary_with_severity(self):
        summon(self.campaign)
        result = run("new", "--title", "Nightly timeout on report export",
                     "--severity", "5", "--components", "billing, reports, etl",
                     campaign=self.campaign)
        self.assertTrue(result.ok, result.err)
        self.assertIn("BOSS CARD - bb-0002", result.out)
        boss = self.read_json("bosses/bb-0002.json")
        self.assertEqual(boss["species"], "banshee")
        self.assertEqual(boss["max_hp"], 120)
        self.assertEqual(boss["level"], 8)
        self.assertEqual(boss["rarity"], "legendary")

    def test_species_override_wins_over_classifier(self):
        result = run("new", "--title", "Weird glitch nobody understands",
                     "--severity", "2", "--components", "ui",
                     "--species", "phantom", campaign=self.campaign)
        self.assertTrue(result.ok, result.err)
        boss = self.read_json("bosses/bb-0001.json")
        self.assertEqual(boss["species"], "phantom")
        self.assertEqual(boss["species_source"], "operator")

    def test_json_input_via_stdin(self):
        payload = ('{"title": "Null crash on empty cart", "severity": 2,'
                   ' "components": ["cart"], "symptoms": "AttributeError:'
                   ' NoneType has no attribute items",'
                   ' "repro": ["Empty the cart", "Open checkout"]}')
        result = run("new", "--json", "-", campaign=self.campaign,
                     stdin=payload)
        self.assertTrue(result.ok, result.err)
        boss = self.read_json("bosses/bb-0001.json")
        self.assertEqual(boss["species"], "void")
        self.assertEqual(boss["repro"],
                         ["Empty the cart", "Open checkout"])

    def test_flag_overrides_json(self):
        payload = '{"title": "From JSON", "severity": 1, "components": ["api"]}'
        result = run("new", "--json", "-", "--severity", "3",
                     campaign=self.campaign, stdin=payload)
        self.assertTrue(result.ok, result.err)
        boss = self.read_json("bosses/bb-0001.json")
        self.assertEqual(boss["severity"], 3)
        self.assertEqual(boss["title"], "From JSON")


class TestStrikeCycle(CampaignCase):

    def test_weaken_assigns_sequential_ids(self):
        summon(self.campaign)
        first = run("weaken", "bb-0001", "--hypothesis", "h1",
                    "--attack", "a1", campaign=self.campaign)
        second = run("weaken", "bb-0001", "--hypothesis", "h2",
                     "--attack", "a2", campaign=self.campaign)
        self.assertIn("w1 charted", first.out)
        self.assertIn("w2 charted", second.out)
        boss = self.read_json("bosses/bb-0001.json")
        self.assertEqual([w["id"] for w in boss["weaknesses"]],
                         ["w1", "w2"])
        self.assertTrue(all(w["verdict"] == "untested"
                             for w in boss["weaknesses"]))

    def test_strike_damage_and_verdicts(self):
        summon(self.campaign)
        run("weaken", "bb-0001", "--hypothesis", "h",
            "--attack", "a", campaign=self.campaign)
        result = run("strike", "bb-0001", "--weakness", "w1",
                    "--verdict", "disproved", "--evidence", "e",
                    campaign=self.campaign)
        self.assertIn("w1: disproved", result.out)
        self.assertIn("(-10 HP, 80/90 HP left)", result.out)
        result = run("strike", "bb-0001", "--weakness", "w1",
                    "--verdict", "confirmed", "--evidence", "e2",
                    campaign=self.campaign)
        self.assertIn("(-40 HP, 40/90 HP left)", result.out)
        boss = self.read_json("bosses/bb-0001.json")
        self.assertEqual(boss["hp"], 40)
        self.assertEqual(boss["weaknesses"][0]["verdict"], "confirmed")
        self.assertEqual(boss["weaknesses"][0]["evidence"], "e2")
        self.assertEqual(len(boss["strikes"]), 2)

    def test_staggered_boss_cannot_fall_without_confirmed_root_cause(self):
        summon(self.campaign)
        run("weaken", "bb-0001", "--hypothesis", "h",
            "--attack", "a", campaign=self.campaign)
        # six inconclusive strikes = 90 damage: HP hits zero, boss still
        # stands, because no root cause was ever confirmed
        for _ in range(6):
            run("strike", "bb-0001", "--weakness", "w1",
                "--verdict", "inconclusive", campaign=self.campaign)
        result = run("strike", "bb-0001", "--weakness", "w1",
                    "--verdict", "inconclusive", campaign=self.campaign)
        self.assertIn("The boss staggers but does not fall", result.out)
        boss = self.read_json("bosses/bb-0001.json")
        self.assertEqual(boss["hp"], 0)
        self.assertEqual(boss["status"], "active")
        blocked = vanquish(self.campaign)
        self.assertEqual(blocked.code, 1)
        self.assertIn("no kill without proof", blocked.err)

    def test_strike_keeps_history_when_verdict_flips(self):
        summon(self.campaign)
        run("weaken", "bb-0001", "--hypothesis", "h",
            "--attack", "a", campaign=self.campaign)
        run("strike", "bb-0001", "--weakness", "w1",
            "--verdict", "confirmed", "--evidence", "first",
            campaign=self.campaign)
        run("strike", "bb-0001", "--weakness", "w1",
            "--verdict", "disproved", "--evidence", "second",
            campaign=self.campaign)
        boss = self.read_json("bosses/bb-0001.json")
        self.assertEqual(boss["weaknesses"][0]["verdict"], "disproved")
        self.assertEqual(len(boss["strikes"]), 2)


class TestVanquish(CampaignCase):

    def test_vanquish_awards_xp_and_updates_codex(self):
        hunt_cycle(self.campaign)
        result = vanquish(self.campaign, weakness="w2")
        self.assertTrue(result.ok, result.err)
        self.assertIn("VICTORY SCROLL", result.out)
        self.assertIn("slain after 2 strike(s)", result.out)
        self.assertIn("+255 XP", result.out)
        self.assertIn("Debug Scout", result.out)
        boss = self.read_json("bosses/bb-0001.json")
        self.assertEqual(boss["status"], "slain")
        self.assertEqual(boss["hp"], 0)
        self.assertEqual(boss["victory"]["root_cause"], "w2")
        self.assertEqual(boss["victory"]["xp"], 255)
        codex = self.read_json("codex.json")
        self.assertEqual(codex["party_xp"], 255)
        self.assertEqual(codex["kills"], 1)
        log = self.read_text("battlelog/bb-0001.md")
        self.assertIn("VANQUISH - bb-0001", log)
        self.assertIn("micro postmortem", log)

    def test_first_of_species_bonus_applies_once(self):
        hunt_cycle(self.campaign)
        vanquish(self.campaign)
        # second boss of a different species: no first-kill bonus
        run("new", "--title", "Null crash on empty cart", "--severity", "1",
            "--components", "cart", campaign=self.campaign)
        run("weaken", "bb-0002", "--hypothesis", "h",
            "--attack", "a", campaign=self.campaign)
        run("strike", "bb-0002", "--weakness", "w1",
            "--verdict", "confirmed", "--evidence", "e",
            campaign=self.campaign)
        result = vanquish(self.campaign, "bb-0002")
        self.assertTrue(result.ok, result.err)
        boss = self.read_json("bosses/bb-0002.json")
        # severity 1, level 1, first of species (void), 2 strikes -> 30+10+50+25
        self.assertEqual(boss["victory"]["xp"], 115)

    def test_vanquish_requires_at_least_one_strike(self):
        summon(self.campaign)
        run("weaken", "bb-0001", "--hypothesis", "h",
            "--attack", "a", campaign=self.campaign)
        blocked = vanquish(self.campaign)
        self.assertEqual(blocked.code, 1)
        self.assertIn("no kill without a fight", blocked.err)

    def test_vanquish_requires_confirmed_weakness_id(self):
        hunt_cycle(self.campaign)
        blocked = vanquish(self.campaign, weakness="w1")
        self.assertEqual(blocked.code, 1)
        self.assertIn("no kill without proof", blocked.err)
        self.assertIn("at w1", blocked.err)

    def test_double_vanquish_refused(self):
        hunt_cycle(self.campaign)
        vanquish(self.campaign)
        blocked = vanquish(self.campaign)
        self.assertEqual(blocked.code, 1)
        self.assertIn("not active", blocked.err)


class TestRespawn(CampaignCase):

    def test_respawn_alert_surfaces_prior_strategy(self):
        hunt_cycle(self.campaign)
        vanquish(self.campaign)
        result = run("new", "--title", "Gift card balance race",
                     "--severity", "3", "--components", "payments",
                     "--symptoms", "Two concurrent redemptions race",
                     campaign=self.campaign)
        self.assertTrue(result.ok, result.err)
        self.assertIn("RESPAWN ALERT", result.out)
        self.assertIn("has been slain before", result.out)
        self.assertIn("Read-then-write race", result.out)
        self.assertIn("Lock where the data lives", result.out)

    def test_active_duplicate_warns(self):
        summon(self.campaign)
        result = run("new", "--title", "Another checkout race",
                     "--severity", "2", "--components", "payments",
                     "--symptoms", "Race under load",
                     campaign=self.campaign)
        self.assertIn("already be on the field", result.out)
        self.assertIn("bb-0001", result.out)

    def test_respawn_check_without_creating(self):
        hunt_cycle(self.campaign)
        vanquish(self.campaign)
        payload = ('{"title": "Balance race again", "components":'
                   ' ["payments"], "symptoms": "concurrent redemptions race"}')
        result = run("codex", "--respawn-check", "-", campaign=self.campaign,
                     stdin=payload)
        self.assertTrue(result.ok, result.err)
        self.assertIn("Signature: doppelganger|payments", result.out)
        self.assertIn("RESPAWN ALERT", result.out)
        # nothing was created
        self.assertFalse(
            (self.campaign / "bosses" / "bb-0002.json").exists())

    def test_fresh_signature_gets_no_alert(self):
        summon(self.campaign)
        result = run("new", "--title", "Null crash on empty cart",
                     "--severity", "1", "--components", "cart",
                     campaign=self.campaign)
        self.assertNotIn("RESPAWN ALERT", result.out)


class TestFleeAndListing(CampaignCase):

    def test_flee_is_honest(self):
        summon(self.campaign)
        result = run("flee", "bb-0001",
                    "--why", "Reproduction needs prod data we lack today",
                    campaign=self.campaign)
        self.assertTrue(result.ok, result.err)
        self.assertIn("No XP awarded", result.out)
        self.assertIn("Honesty over heroics", result.out)
        boss = self.read_json("bosses/bb-0001.json")
        self.assertEqual(boss["status"], "fled")
        codex = self.read_json("codex.json")
        self.assertEqual(codex["party_xp"], 0)
        self.assertEqual(codex["kills"], 0)

    def test_codex_listing_and_filters(self):
        hunt_cycle(self.campaign)
        vanquish(self.campaign)
        run("new", "--title", "Null crash on empty cart", "--severity", "1",
            "--components", "cart", campaign=self.campaign)
        result = run("codex", campaign=self.campaign)
        self.assertTrue(result.ok, result.err)
        self.assertIn("bb-0001", result.out)
        self.assertIn("bb-0002", result.out)
        self.assertIn("2 boss(es)", result.out)
        slain = run("codex", "--slain", campaign=self.campaign)
        self.assertIn("bb-0001", slain.out)
        self.assertNotIn("bb-0002", slain.out)
        active = run("codex", "--active", campaign=self.campaign)
        self.assertIn("bb-0002", active.out)
        self.assertNotIn("bb-0001", active.out)
        species = run("codex", "--species", "void", campaign=self.campaign)
        self.assertIn("bb-0002", species.out)

    def test_rank_card(self):
        result = run("rank", campaign=self.campaign)
        self.assertIn("Intern Adventurer", result.out)
        self.assertIn("Bosses slain: 0", result.out)
        hunt_cycle(self.campaign)
        vanquish(self.campaign)
        result = run("rank", campaign=self.campaign)
        self.assertIn("Debug Scout", result.out)
        self.assertIn("Party XP: 255", result.out)
        self.assertIn("The Doppelganger", result.out)

    def test_stat_and_log(self):
        hunt_cycle(self.campaign)
        vanquish(self.campaign)
        result = run("stat", "bb-0001", campaign=self.campaign)
        self.assertIn("BOSS CARD - bb-0001", result.out)
        log = run("log", "bb-0001", campaign=self.campaign)
        for event in ("SUMMON", "WEAKEN", "STRIKE", "VANQUISH"):
            self.assertIn(event, log.out)

    def test_validate_passes_after_full_cycle(self):
        hunt_cycle(self.campaign)
        vanquish(self.campaign)
        result = run("validate", campaign=self.campaign)
        self.assertEqual(result.code, 0)
        self.assertIn("intact", result.out)


if __name__ == "__main__":
    import unittest
    unittest.main()
