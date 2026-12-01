"""Malformed-input tests: the engine rejects bad data loudly and safely."""

try:
    from .util import CampaignCase, run
except ImportError:
    from util import CampaignCase, run


class TestSummonValidation(CampaignCase):

    def test_missing_title_rejected(self):
        result = run("new", "--severity", "2", "--components", "api",
                     campaign=self.campaign)
        self.assertEqual(result.code, 1)
        self.assertIn("a title is required", result.err)

    def test_missing_components_rejected(self):
        result = run("new", "--title", "Bug", "--severity", "2",
                     campaign=self.campaign)
        self.assertEqual(result.code, 1)
        self.assertIn("at least one component", result.err)

    def test_severity_bounds(self):
        for bad in ("0", "6", "-1", "11"):
            result = run("new", "--title", "Bug", "--severity", bad,
                         "--components", "api", campaign=self.campaign)
            self.assertEqual(result.code, 1, bad)
        for bad in ("high", "true", "3.5"):
            result = run("new", "--title", "Bug", "--severity", bad,
                         "--components", "api", campaign=self.campaign)
            self.assertEqual(result.code, 1, bad)

    def test_severity_bool_from_json_is_rejected(self):
        payload = '{"title": "Bug", "severity": true, "components": ["api"]}'
        result = run("new", "--json", "-", campaign=self.campaign,
                     stdin=payload)
        self.assertEqual(result.code, 1)
        self.assertIn("severity must be an integer", result.err)

    def test_empty_and_oversized_fields_rejected(self):
        result = run("new", "--title", "   ", "--severity", "1",
                     "--components", "api", campaign=self.campaign)
        self.assertEqual(result.code, 1)
        self.assertIn("must not be empty", result.err)

        result = run("new", "--title", "x" * 201, "--severity", "1",
                     "--components", "api", campaign=self.campaign)
        self.assertEqual(result.code, 1)
        self.assertIn("title must be at most 200 characters", result.err)

        result = run("new", "--title", "Bug", "--severity", "1",
                     "--components", "api",
                     "--symptoms", "y" * 4001, campaign=self.campaign)
        self.assertEqual(result.code, 1)
        self.assertIn("symptoms must be at most 4000", result.err)

    def test_component_count_and_length_bounds(self):
        result = run("new", "--title", "Bug", "--severity", "1",
                     "--components", "a,b,c,d,e,f", campaign=self.campaign)
        self.assertEqual(result.code, 1)
        self.assertIn("at most 5", result.err)

        result = run("new", "--title", "Bug", "--severity", "1",
                     "--components", "x" * 81, campaign=self.campaign)
        self.assertEqual(result.code, 1)
        self.assertIn("component must be at most 80", result.err)

    def test_repro_step_count_and_bounds(self):
        too_many = " ".join(f"--repro step{i}" for i in range(21))
        result = run("new", "--title", "Bug", "--severity", "1",
                     "--components", "api", *too_many.split(),
                     campaign=self.campaign)
        self.assertEqual(result.code, 1)
        self.assertIn("repro must contain at most 20", result.err)

        result = run("new", "--title", "Bug", "--severity", "1",
                     "--components", "api", "--repro", "s" * 501,
                     campaign=self.campaign)
        self.assertEqual(result.code, 1)
        self.assertIn("repro_step must be at most 500", result.err)

    def test_json_unknown_keys_rejected(self):
        payload = ('{"title": "Bug", "severity": 1, "components": ["api"],'
                   ' "bonus_xp": 99999}')
        result = run("new", "--json", "-", campaign=self.campaign,
                     stdin=payload)
        self.assertEqual(result.code, 1)
        self.assertIn("unknown keys", result.err)

    def test_json_non_object_rejected(self):
        result = run("new", "--json", "-", campaign=self.campaign,
                     stdin='["title", "severity"]')
        self.assertEqual(result.code, 1)
        self.assertIn("must be an object", result.err)

    def test_json_missing_file_rejected(self):
        result = run("new", "--json", "/nonexistent/nope.json",
                     campaign=self.campaign)
        self.assertEqual(result.code, 1)
        self.assertIn("could not read JSON input", result.err)

    def test_unknown_species_override_rejected(self):
        payload = ('{"title": "Bug", "severity": 1, "components": ["api"],'
                   ' "species": "dragon"}')
        result = run("new", "--json", "-", campaign=self.campaign,
                     stdin=payload)
        self.assertEqual(result.code, 1)
        self.assertIn("unknown species override", result.err)

    def test_rejected_summons_create_no_files(self):
        run("new", "--title", "Bug", "--severity", "9",
            "--components", "api", campaign=self.campaign)
        self.assertFalse(self.campaign.exists())


class TestHuntValidation(CampaignCase):

    def setUp(self):
        super().setUp()
        run("new", "--title", "Checkout total differs between refreshes",
            "--severity", "4", "--components", "payments, checkout",
            "--symptoms", "Race under concurrent load",
            campaign=self.campaign)

    def test_weaken_requires_both_fields(self):
        result = run("weaken", "bb-0001", "--hypothesis", "h",
                     campaign=self.campaign)
        self.assertEqual(result.code, 1)

    def test_strike_bad_verdict_rejected(self):
        run("weaken", "bb-0001", "--hypothesis", "h", "--attack", "a",
            campaign=self.campaign)
        result = run("strike", "bb-0001", "--weakness", "w1",
                     "--verdict", "maybe", campaign=self.campaign)
        self.assertEqual(result.code, 1)

    def test_strike_requires_evidence_for_real_verdicts(self):
        run("weaken", "bb-0001", "--hypothesis", "h", "--attack", "a",
            campaign=self.campaign)
        for verdict in ("confirmed", "disproved"):
            result = run("strike", "bb-0001", "--weakness", "w1",
                         "--verdict", verdict, campaign=self.campaign)
            self.assertEqual(result.code, 1, verdict)
            self.assertIn("require evidence", result.err)

    def test_strike_unknown_weakness_rejected(self):
        result = run("strike", "bb-0001", "--weakness", "w99",
                     "--verdict", "confirmed", "--evidence", "e",
                     campaign=self.campaign)
        self.assertEqual(result.code, 1)
        self.assertIn("no such weakness", result.err)

    def test_strike_unknown_boss_rejected(self):
        result = run("strike", "bb-9999", "--weakness", "w1",
                     "--verdict", "confirmed", "--evidence", "e",
                     campaign=self.campaign)
        self.assertEqual(result.code, 1)
        self.assertIn("no such boss", result.err)

    def test_vanquish_requires_all_evidence(self):
        run("weaken", "bb-0001", "--hypothesis", "h", "--attack", "a",
            campaign=self.campaign)
        run("strike", "bb-0001", "--weakness", "w1",
            "--verdict", "confirmed", "--evidence", "e",
            campaign=self.campaign)
        result = run("vanquish", "bb-0001",
                     "--fix", "f", "--loot", "l",
                     "--evidence-before", "b",
                     campaign=self.campaign)
        self.assertEqual(result.code, 1)  # missing --evidence-after

        result = run("vanquish", "bb-0001",
                     "--fix", "f", "--loot", "l",
                     "--evidence-before", "b", "--evidence-after", "",
                     campaign=self.campaign)
        self.assertEqual(result.code, 1)

    def test_vanquish_unconfirmed_weakness_pointed_at(self):
        run("weaken", "bb-0001", "--hypothesis", "h", "--attack", "a",
            campaign=self.campaign)
        run("strike", "bb-0001", "--weakness", "w1",
            "--verdict", "disproved", "--evidence", "e",
            campaign=self.campaign)
        result = run("vanquish", "bb-0001",
                     "--fix", "f", "--loot", "l",
                     "--evidence-before", "b", "--evidence-after", "a",
                     "--weakness", "w1", campaign=self.campaign)
        self.assertEqual(result.code, 1)
        self.assertIn("no kill without proof", result.err)

    def test_weaken_on_fled_boss_rejected(self):
        run("flee", "bb-0001", "--why", "no time today",
            campaign=self.campaign)
        result = run("weaken", "bb-0001", "--hypothesis", "h",
                     "--attack", "a", campaign=self.campaign)
        self.assertEqual(result.code, 1)
        self.assertIn("not active", result.err)

    def test_double_flee_rejected(self):
        run("flee", "bb-0001", "--why", "no time today",
            campaign=self.campaign)
        result = run("flee", "bb-0001", "--why", "again",
                     campaign=self.campaign)
        self.assertEqual(result.code, 1)
        self.assertIn("not active", result.err)


class TestCorruptedCampaign(CampaignCase):

    def test_corrupted_codex_is_rejected_cleanly(self):
        self.campaign.mkdir(parents=True)
        (self.campaign / "codex.json").write_text(
            "{not json", encoding="utf-8")
        result = run("rank", campaign=self.campaign)
        self.assertEqual(result.code, 1)
        self.assertIn("not valid JSON", result.err)

    def test_corrupted_codex_schema_rejected(self):
        self.campaign.mkdir(parents=True)
        (self.campaign / "codex.json").write_text(
            '{"schema": 99, "party_xp": 0}', encoding="utf-8")
        result = run("rank", campaign=self.campaign)
        self.assertEqual(result.code, 1)
        self.assertIn("unsupported schema", result.err)

    def test_tampered_stats_fail_validate(self):
        run("new", "--title", "Checkout race", "--severity", "4",
            "--components", "payments", "--symptoms", "race",
            campaign=self.campaign)
        boss = self.read_json("bosses/bb-0001.json")
        boss["level"] = 10  # tamper: inconsistent with formula
        (self.campaign / "bosses" / "bb-0001.json").write_text(
            __import__("json").dumps(boss), encoding="utf-8")
        result = run("validate", campaign=self.campaign)
        self.assertEqual(result.code, 2)
        self.assertIn("level does not match", result.out)

    def test_validate_catches_fake_victory(self):
        run("new", "--title", "Checkout race", "--severity", "4",
            "--components", "payments", "--symptoms", "race",
            campaign=self.campaign)
        run("weaken", "bb-0001", "--hypothesis", "h", "--attack", "a",
            campaign=self.campaign)
        boss = self.read_json("bosses/bb-0001.json")
        boss["status"] = "slain"  # tamper: no strikes, no victory record
        (self.campaign / "bosses" / "bb-0001.json").write_text(
            __import__("json").dumps(boss), encoding="utf-8")
        result = run("validate", campaign=self.campaign)
        self.assertEqual(result.code, 2)
        self.assertIn("slain boss without a victory record", result.out)

    def test_validate_catches_xp_ledger_drift(self):
        run("new", "--title", "Checkout race", "--severity", "4",
            "--components", "payments", "--symptoms", "race",
            campaign=self.campaign)
        run("weaken", "bb-0001", "--hypothesis", "h", "--attack", "a",
            campaign=self.campaign)
        run("strike", "bb-0001", "--weakness", "w1",
            "--verdict", "confirmed", "--evidence", "e",
            campaign=self.campaign)
        run("vanquish", "bb-0001", "--fix", "f", "--loot", "l",
            "--evidence-before", "b", "--evidence-after", "a",
            campaign=self.campaign)
        codex = self.read_json("codex.json")
        codex["party_xp"] += 500  # tamper with the XP ledger
        (self.campaign / "codex.json").write_text(
            __import__("json").dumps(codex), encoding="utf-8")
        result = run("validate", campaign=self.campaign)
        self.assertEqual(result.code, 2)
        self.assertIn("party_xp does not equal", result.out)

    def test_validate_empty_campaign_directory(self):
        self.campaign.mkdir(parents=True)
        result = run("validate", campaign=self.campaign)
        self.assertEqual(result.code, 2)
        self.assertIn("codex.json missing", result.out)

    def test_tampered_boss_crash_is_caught_as_corruption(self):
        run("new", "--title", "Checkout race", "--severity", "4",
            "--components", "payments", "--symptoms", "race",
            campaign=self.campaign)
        boss = self.read_json("bosses/bb-0001.json")
        del boss["strikes"]  # tamper: missing key must not traceback
        (self.campaign / "bosses" / "bb-0001.json").write_text(
            __import__("json").dumps(boss), encoding="utf-8")
        result = run("vanquish", "bb-0001", "--fix", "f", "--loot", "l",
                     "--evidence-before", "b", "--evidence-after", "a",
                     campaign=self.campaign)
        self.assertEqual(result.code, 1)
        self.assertIn("corrupted", result.err)

    def test_missing_boss_files_in_signature_index_fail(self):
        run("new", "--title", "Checkout race", "--severity", "4",
            "--components", "payments", "--symptoms", "race",
            campaign=self.campaign)
        codex = self.read_json("codex.json")
        codex["signature_index"] = {}  # tamper: index no longer references bb-0001
        (self.campaign / "codex.json").write_text(
            __import__("json").dumps(codex), encoding="utf-8")
        result = run("validate", campaign=self.campaign)
        self.assertEqual(result.code, 2)
        self.assertIn("missing from signature index", result.out)


if __name__ == "__main__":
    import unittest
    unittest.main()
