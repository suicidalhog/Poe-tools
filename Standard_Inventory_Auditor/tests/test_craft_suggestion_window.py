import unittest

from craft_suggestion_window import _format_mod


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


if __name__ == "__main__":
    unittest.main()
