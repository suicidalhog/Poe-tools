import unittest

from craft_suggestion_window import _format_bench_option, _format_essence_option, _format_mod


class FormatModTests(unittest.TestCase):
    """``_format_mod`` is a pure function (no Tkinter widgets touched),
    so it's safely unit-testable without a display -- see
    craft_lookup.translate_mod_stats for the data it consumes."""

    def test_uses_translated_text_when_available(self):
        mod = {
            "name": "of the Bear",
            "required_level": 1,
            "stats": [{"stat_id": "local_minimum_added_fire_damage", "min": 1, "max": 10}],
            "translated_lines": [{"stat_ids": ["local_minimum_added_fire_damage"], "text": "Adds 1-10 Fire Damage"}],
        }
        self.assertIn("Adds 1-10 Fire Damage", _format_mod(mod))

    def test_falls_back_to_raw_stat_id_for_untranslated_line(self):
        mod = {
            "name": "of the Bear",
            "required_level": 1,
            "stats": [{"stat_id": "some_unmapped_stat", "min": 1, "max": 10}],
            "translated_lines": [{"stat_ids": ["some_unmapped_stat"], "text": None}],
        }
        self.assertIn("some_unmapped_stat 1-10", _format_mod(mod))

    def test_hidden_stat_translating_to_empty_string_is_skipped_not_shown_blank(self):
        # Real RePoE case: AttackerTakesDamage1 has a visible "Reflects"
        # stat plus a second, engine-internal "dummy_stat_display_nothing"
        # stat whose own translation entry is a confident-but-empty
        # string ("hidden": true in RePoE). That must not leave a stray
        # " | " with nothing after it in the displayed text.
        mod = {
            "name": "of Retribution",
            "required_level": 1,
            "stats": [
                {"stat_id": "physical_damage_to_return_to_melee_attacker", "min": 1, "max": 4},
                {"stat_id": "dummy_stat_display_nothing", "min": 0, "max": 0},
            ],
            "translated_lines": [
                {"stat_ids": ["physical_damage_to_return_to_melee_attacker"], "text": "Reflects 1-4 Physical Damage to Melee Attackers"},
                {"stat_ids": ["dummy_stat_display_nothing"], "text": ""},
            ],
        }
        formatted = _format_mod(mod)
        self.assertIn("Reflects 1-4 Physical Damage to Melee Attackers", formatted)
        self.assertNotIn("|", formatted)
        self.assertNotIn("dummy_stat_display_nothing", formatted)

    def test_no_translated_lines_falls_back_to_fully_raw_display(self):
        mod = {
            "name": None,
            "required_level": 1,
            "stats": [{"stat_id": "some_stat", "min": 1, "max": 2}],
            "translated_lines": [],
        }
        formatted = _format_mod(mod)
        self.assertIn("some_stat 1-2", formatted)
        self.assertIn("(sem nome de afixo)", formatted)


class FormatEssenceOptionTests(unittest.TestCase):
    def test_includes_tier_and_essence_name_and_mod(self):
        option = {
            "essence_name": "Muttering Essence of Anger", "tier": 2, "is_corruption_only": False,
            "forced_mod": {
                "name": "Restoring", "required_level": 5,
                "stats": [{"stat_id": "flask_life_recovery_rate_+%", "min": 5, "max": 10}],
                "translated_lines": [],
            },
        }
        formatted = _format_essence_option(option)
        self.assertIn("Tier 2", formatted)
        self.assertIn("Muttering Essence of Anger", formatted)
        self.assertIn("Restoring", formatted)
        self.assertNotIn("só via corrupção", formatted)

    def test_corruption_only_essence_is_flagged(self):
        option = {
            "essence_name": "Essence of Hysteria", "tier": 7, "is_corruption_only": True,
            "forced_mod": {
                "name": "of the Whale", "required_level": 10,
                "stats": [{"stat_id": "additional_maximum_life", "min": 10, "max": 20}],
                "translated_lines": [],
            },
        }
        self.assertIn("só via corrupção", _format_essence_option(option))


class FormatBenchOptionTests(unittest.TestCase):
    def test_includes_master_tier_cost_and_mod(self):
        option = {
            "master": "Niko, Master of the Depths", "bench_tier": 1,
            "cost": [{"name": "Orb of Alteration", "amount": 1}],
            "mod": {
                "name": "Upgraded", "required_level": 15,
                "stats": [{"stat_id": "base_maximum_life", "min": 15, "max": 25}],
                "translated_lines": [],
            },
        }
        formatted = _format_bench_option(option)
        self.assertIn("Niko, Master of the Depths", formatted)
        self.assertIn("tier 1", formatted)
        self.assertIn("1x Orb of Alteration", formatted)
        self.assertIn("Upgraded", formatted)

    def test_unresolved_cost_has_a_fallback_label(self):
        option = {
            "master": "Jun, Veiled Master", "bench_tier": 0, "cost": [],
            "mod": {
                "name": "of the Order", "required_level": 1,
                "stats": [{"stat_id": "additional_strength_and_dexterity", "min": 10, "max": 15}],
                "translated_lines": [],
            },
        }
        self.assertIn("custo não resolvido", _format_bench_option(option))


if __name__ == "__main__":
    unittest.main()
