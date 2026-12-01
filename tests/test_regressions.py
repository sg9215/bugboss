"""Spec pins: every formula, the classifier priority order, and the rank
ladder are frozen here so no future change can silently alter the game's
honesty guarantees."""

try:
    from .util import CampaignCase, run
    import bugboss
except ImportError:
    from util import CampaignCase, run
    import bugboss


class TestClassifierPins(CampaignCase):

    def test_priority_order_pins(self):
        pins = [
            # regressions outrank everything: a returning bug is a Revenant
            ("regression: race condition is back", "revenant"),
            ("used to work before the deploy", "revenant"),
            # deadlocks before generic race wording
            ("deadlock between payment and ledger threads", "iron-maiden"),
            ("mutex deadlock in worker pool", "iron-maiden"),
            ("data race between two handlers", "doppelganger"),
            ("concurrent requests interleave badly", "doppelganger"),
            ("memory leak after nightly run; rss grows", "devourer"),
            ("heap keeps growing, oom kill at 3am", "devourer"),
            # flakiness before the void (tests often mention NoneType)
            ("flaky test fails sometimes, returns none", "mimic"),
            ("intermittent crash, passes on retry", "mimic"),
            ("disappears when we add logging", "phantom"),
            ("heisenbug: never visible under the debugger", "phantom"),
            ("dependency version conflict on install", "hydra"),
            ("module not found after upgrade", "hydra"),
            ("mojibake in exported csv, charset utf-8", "babel-serpent"),
            ("unicode normalization mismatch in names", "babel-serpent"),
            ("off by one at the end of the loop", "trickster"),
            ("indexerror at boundary, inclusive range", "trickster"),
            ("timezone utc vs local, off by an hour", "timekeeper"),
            ("daylight saving midnight bug", "timekeeper"),
            ("permission denied 403 for admin", "gatekeeper"),
            ("token expired, 401 unauthorized", "gatekeeper"),
            ("connection reset by upstream, 502", "banshee"),
            ("cors blocks the api from the browser", "banshee"),
            ("data loss: rows silently dropped", "corruptor"),
            ("partial write corrupted the index", "corruptor"),
            ("attributeerror on none in checkout", "void"),
            ("null pointer in legacy payment code", "void"),
            ("slow endpoint under load, latency spike", "colossus"),
            ("n+1 query grinds the page to a halt", "colossus"),
            ("works on my machine, fails in staging", "shapeshifter"),
            ("env var default value differs per realm", "shapeshifter"),
            ("something completely unclassifiable", "nameless"),
        ]
        for text, expected in pins:
            species, source = bugboss.species_for(text, "")
            self.assertEqual(species, expected, text)
            self.assertEqual(source, "classifier")

    def test_operator_override_is_recorded(self):
        species, source = bugboss.species_for("anything", "",
                                              forced="colossus")
        self.assertEqual((species, source), ("colossus", "operator"))

    def test_symptoms_contribute_to_classification(self):
        species, _ = bugboss.species_for("Strange checkout behavior",
                                         "latency doubles every night")
        self.assertEqual(species, "colossus")


class TestFormulaPins(CampaignCase):

    def test_max_hp_formula(self):
        cases = [
            ((1, ["a"]), 20), ((1, ["a", "b"]), 30),
            ((1, ["a", "b", "c", "d", "e"]), 50),
            ((3, ["a"]), 60), ((4, ["a", "b"]), 90),
            ((5, ["a", "b", "c", "d"]), 130), ((5, ["a"]), 100),
        ]
        for (severity, components), expected in cases:
            self.assertEqual(
                bugboss.max_hp_for(severity, components), expected,
                (severity, components))

    def test_level_formula(self):
        cases = [
            ((1, ["a"]), 1), ((2, ["a"]), 2),
            ((4, ["a"]), 5), ((5, ["a", "b"]), 7),
            ((5, ["a", "b", "c", "d", "e"]), 9),
            ((3, ["a", "b", "c"]), 5),
        ]
        for (severity, components), expected in cases:
            self.assertEqual(
                bugboss.level_for(severity, components), expected,
                (severity, components))

    def test_rarity_ladder(self):
        self.assertEqual(bugboss.rarity_for(1, 1), "common")
        self.assertEqual(bugboss.rarity_for(2, 6), "common")
        self.assertEqual(bugboss.rarity_for(3, 3), "rare")
        self.assertEqual(bugboss.rarity_for(4, 5), "epic")
        self.assertEqual(bugboss.rarity_for(5, 5), "legendary")
        self.assertEqual(bugboss.rarity_for(2, 8), "legendary")

    def test_strike_damage_table(self):
        self.assertEqual(bugboss.STRIKE_DAMAGE,
                         {"disproved": 10, "inconclusive": 15,
                          "confirmed": 40})

    def test_xp_formula_pins(self):
        # base: severity*30 + level*10, +50 first of species, +25 <=3 strikes
        self.assertEqual(bugboss.xp_award(4, 6, 2, True), 255)
        self.assertEqual(bugboss.xp_award(4, 6, 2, False), 205)
        self.assertEqual(bugboss.xp_award(4, 6, 4, False), 180)
        self.assertEqual(bugboss.xp_award(1, 1, 1, True), 115)
        self.assertEqual(bugboss.xp_award(5, 10, 60, False), 250)

    def test_rank_ladder_pins(self):
        self.assertEqual(bugboss.rank_for(0), (1, "Intern Adventurer"))
        self.assertEqual(bugboss.rank_for(99), (1, "Intern Adventurer"))
        self.assertEqual(bugboss.rank_for(100), (2, "Bug Squire"))
        self.assertEqual(bugboss.rank_for(250), (3, "Debug Scout"))
        self.assertEqual(bugboss.rank_for(450), (4, "Crash Knight"))
        self.assertEqual(bugboss.rank_for(700), (5, "Root-Cause Ranger"))
        self.assertEqual(bugboss.rank_for(1000), (6, "Regression Reaper"))
        self.assertEqual(bugboss.rank_for(1400), (7, "Production Slayer"))
        self.assertEqual(bugboss.rank_for(2000), (8, "Tenfold Wizard"))
        self.assertEqual(bugboss.rank_for(3000), (9, "Grandmaster of the Void"))

    def test_next_rank_progress_pins(self):
        self.assertEqual(bugboss.next_rank_progress(0), (100, "Bug Squire"))
        self.assertEqual(bugboss.next_rank_progress(255),
                         (195, "Crash Knight"))
        self.assertEqual(bugboss.next_rank_progress(3000), (None, None))

    def test_display_truncation_pin(self):
        self.assertEqual(bugboss.display("short", 10), "short")
        self.assertEqual(bugboss.display("a" * 20, 10), "a" * 9 + "\u2026")
        self.assertEqual(bugboss.display("one\ntwo  three", 30),
                         "one two three")

    def test_quote_block_pins(self):
        self.assertEqual(bugboss.quote_block("hello"), "> hello")
        self.assertEqual(bugboss.quote_block("a\n\nb"), "> a\n>\n> b")
        long_line = "x" * 101
        quoted = bugboss.quote_block(long_line, width=100)
        self.assertTrue(quoted.startswith("> " + "x" * 99))
        self.assertTrue(quoted.endswith("\u2026"))

    def test_signature_format(self):
        self.assertEqual(
            bugboss.signature_of("doppelganger", ["Payments", "Checkout"]),
            "doppelganger|payments")

    def test_selfcheck_passes(self):
        result = run("selfcheck", campaign=self.campaign)
        self.assertEqual(result.code, 0, result.out + result.err)
        self.assertIn("selfcheck invariants hold", result.out)


class TestExitCodeContract(CampaignCase):

    def test_exit_1_for_usage_errors(self):
        result = run("new", "--title", "Bug", "--severity", "9",
                     "--components", "api", campaign=self.campaign)
        self.assertEqual(result.code, 1)

    def test_exit_2_reserved_for_validate(self):
        run("new", "--title", "Bug", "--severity", "2",
            "--components", "api", campaign=self.campaign)
        boss = self.read_json("bosses/bb-0001.json")
        boss["status"] = "banana"
        (self.campaign / "bosses" / "bb-0001.json").write_text(
            __import__("json").dumps(boss), encoding="utf-8")
        result = run("validate", campaign=self.campaign)
        self.assertEqual(result.code, 2)

    def test_argparse_errors_also_exit_1(self):
        result = run("strike", campaign=self.campaign)
        self.assertEqual(result.code, 1)
        self.assertNotIn("Traceback", result.err)

    def test_version_runs(self):
        result = run("--version", campaign=self.campaign)
        self.assertEqual(result.code, 0)
        self.assertIn(bugboss.VERSION, result.out)


if __name__ == "__main__":
    import unittest
    unittest.main()
