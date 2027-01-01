import base64
import tempfile
import unittest
import zlib
from pathlib import Path

from core import connect_database, ingest_api_item
import pob_import as pob

_SAMPLE_XML = """<?xml version="1.0" encoding="UTF-8"?>
<PathOfBuilding>
<Items activeItemSet="2">
<Item id="1">
Rarity: UNIQUE
Headhunter
Leather Belt
--------
Item Level: 78
</Item>
<Item id="2">
Rarity: RARE
Doom Grip
Coral Ring
--------
Item Level: 50
</Item>
<Item id="3">
Rarity: UNIQUE
Abyssus
Nightmare Bascinet
--------
Item Level: 80
</Item>
<ItemSet id="1" title="Leveling">
<Slot name="Belt" itemId="0"/>
<Slot name="Ring 1" itemId="2"/>
</ItemSet>
<ItemSet id="2" title="Endgame">
<Slot name="Belt" itemId="1"/>
<Slot name="Helmet" itemId="3"/>
<Slot name="Helmet Abyssal Socket 1" itemId="0"/>
</ItemSet>
</Items>
</PathOfBuilding>
"""


_SKILLS_SAMPLE_XML = """<?xml version="1.0" encoding="UTF-8"?>
<PathOfBuilding>
<Skills activeSkillSet="2">
<SkillSet id="1" title="Leveling">
<Skill enabled="true" mainActiveSkill="1">
<Gem nameSpec="Molten Strike" skillId="MoltenStrike" gemId="Metadata/Items/Gems/SkillGemMoltenStrike" level="1" quality="0" enabled="true"/>
</Skill>
</SkillSet>
<SkillSet id="2" title="Endgame">
<Skill enabled="true" mainActiveSkill="1">
<Gem nameSpec="Fireball" skillId="Fireball" gemId="Metadata/Items/Gems/SkillGemFireball" level="20" quality="20" enabled="true"/>
<Gem nameSpec="Controlled Destruction" skillId="SupportControlledDestruction" gemId="Metadata/Items/Gems/SupportGemControlledDestruction" level="20" quality="20" enabled="true"/>
<Gem nameSpec="" skillId="" level="1" quality="0" enabled="true"/>
</Skill>
<Skill enabled="true" source="Item" mainActiveSkill="1">
<Gem nameSpec="Arctic Armour" skillId="ArcticArmour" level="20" quality="0" enabled="true"/>
</Skill>
<Skill enabled="true" mainActiveSkill="1">
<Gem nameSpec="Controlled Destruction" skillId="SupportControlledDestruction" gemId="Metadata/Items/Gems/SupportGemControlledDestruction" level="20" quality="20" enabled="true"/>
</Skill>
</SkillSet>
</Skills>
</PathOfBuilding>
"""

_SKILLS_LEGACY_XML = """<?xml version="1.0" encoding="UTF-8"?>
<PathOfBuilding>
<Skills>
<Skill enabled="true" mainActiveSkill="1">
<Gem nameSpec="Cyclone" skillId="Cyclone" gemId="Metadata/Items/Gems/SkillGemCyclone" level="20" quality="20" enabled="true"/>
</Skill>
</Skills>
</PathOfBuilding>
"""

_SKILLS_UNKNOWN_ACTIVE_ID_XML = """<?xml version="1.0" encoding="UTF-8"?>
<PathOfBuilding>
<Skills activeSkillSet="99">
<SkillSet id="1" title="Only Set">
<Skill enabled="true" mainActiveSkill="1">
<Gem nameSpec="Cyclone" skillId="Cyclone" gemId="Metadata/Items/Gems/SkillGemCyclone" level="20" quality="20" enabled="true"/>
</Skill>
</SkillSet>
</Skills>
</PathOfBuilding>
"""


def _encode(xml_text: str, *, pad: bool = True) -> str:
    compressed = zlib.compress(xml_text.encode("utf-8"))
    code = base64.urlsafe_b64encode(compressed).decode("ascii")
    if not pad:
        code = code.rstrip("=")
    return code


class DecodeImportCodeTests(unittest.TestCase):
    def test_roundtrip_with_padding(self):
        code = _encode(_SAMPLE_XML, pad=True)
        self.assertEqual(pob.decode_import_code(code), _SAMPLE_XML)

    def test_roundtrip_without_padding(self):
        code = _encode(_SAMPLE_XML, pad=False)
        self.assertEqual(pob.decode_import_code(code), _SAMPLE_XML)

    def test_strips_incidental_whitespace(self):
        code = _encode(_SAMPLE_XML, pad=True)
        spaced = f"  {code[:10]}\n{code[10:]}  \n"
        self.assertEqual(pob.decode_import_code(spaced), _SAMPLE_XML)


class ResolveRawUrlTests(unittest.TestCase):
    def test_pobbin_plain(self):
        self.assertEqual(pob.resolve_raw_url("https://pobb.in/AbC123"), "https://pobb.in/AbC123/raw")

    def test_pobbin_user_scoped(self):
        self.assertEqual(
            pob.resolve_raw_url("https://pobb.in/u/someuser/AbC123"),
            "https://pobb.in/u/someuser/AbC123/raw",
        )

    def test_pastebin(self):
        self.assertEqual(pob.resolve_raw_url("https://pastebin.com/bQRjfedq"), "https://pastebin.com/raw/bQRjfedq")

    def test_unrecognized_host_returns_none(self):
        self.assertIsNone(pob.resolve_raw_url("https://example.com/foo"))

    def test_already_raw_url_returns_none(self):
        self.assertIsNone(pob.resolve_raw_url("https://pobb.in/AbC123/raw"))


class FetchBuildXmlTests(unittest.TestCase):
    def test_raw_code_never_touches_network(self):
        code = _encode(_SAMPLE_XML)

        def _should_not_be_called(url, user_agent):
            raise AssertionError("fetch_fn should not be called for a raw code")

        result = pob.fetch_build_xml(code, user_agent="test/1.0", fetch_fn=_should_not_be_called)
        self.assertEqual(result, _SAMPLE_XML)

    def test_url_resolves_to_raw_endpoint_and_fetches(self):
        code = _encode(_SAMPLE_XML)
        calls = []

        def _fake_fetch(url, user_agent):
            calls.append((url, user_agent))
            return code

        result = pob.fetch_build_xml(
            "https://pobb.in/AbC123", user_agent="myapp/1.0 (contact: x@y.com)", fetch_fn=_fake_fetch,
        )
        self.assertEqual(result, _SAMPLE_XML)
        self.assertEqual(calls, [("https://pobb.in/AbC123/raw", "myapp/1.0 (contact: x@y.com)")])


class ParseBuildItemsTests(unittest.TestCase):
    def test_extracts_both_item_sets(self):
        result = pob.parse_build_items(_SAMPLE_XML)
        self.assertEqual(len(result["item_sets"]), 2)
        self.assertEqual(result["item_sets"][0]["title"], "Leveling")
        self.assertEqual(result["item_sets"][1]["title"], "Endgame")

    def test_active_index_from_activeItemSet_attribute(self):
        result = pob.parse_build_items(_SAMPLE_XML)
        self.assertEqual(result["active_index"], 1)  # activeItemSet="2" -> 0-based index 1

    def test_item_id_zero_is_an_empty_slot(self):
        result = pob.parse_build_items(_SAMPLE_XML)
        leveling_slots = result["item_sets"][0]["slots"]
        self.assertNotIn("Belt", leveling_slots)  # itemId="0" in the Leveling set

    def test_item_id_resolves_to_correct_item_by_position(self):
        result = pob.parse_build_items(_SAMPLE_XML)
        leveling_slots = result["item_sets"][0]["slots"]
        self.assertIn("Doom Grip", leveling_slots["Ring 1"])  # itemId="2" -> 2nd <Item>

        endgame_slots = result["item_sets"][1]["slots"]
        self.assertIn("Headhunter", endgame_slots["Belt"])  # itemId="1" -> 1st <Item>
        self.assertIn("Abyssus", endgame_slots["Helmet"])  # itemId="3" -> 3rd <Item>

    def test_abyssal_socket_slots_are_dropped(self):
        result = pob.parse_build_items(_SAMPLE_XML)
        endgame_slots = result["item_sets"][1]["slots"]
        self.assertNotIn("Helmet Abyssal Socket 1", endgame_slots)

    def test_missing_items_element_returns_empty(self):
        result = pob.parse_build_items("<PathOfBuilding></PathOfBuilding>")
        self.assertEqual(result, {"item_sets": [], "active_index": 0})

    def test_out_of_range_active_item_set_falls_back_to_zero(self):
        xml_text = _SAMPLE_XML.replace('activeItemSet="2"', 'activeItemSet="99"')
        result = pob.parse_build_items(xml_text)
        self.assertEqual(result["active_index"], 0)


class CrossReferenceSlotsTests(unittest.TestCase):
    def test_owned_unique_is_flagged_tem(self):
        with tempfile.TemporaryDirectory() as tmp:
            conn = connect_database(Path(tmp) / "db.sqlite3")
            ingest_api_item(
                conn, item_text="Rarity: Unique\nHeadhunter\nLeather Belt\n--------\nItem Level: 78",
                record_path="ggg-api://x/hh", digest="hh1",
            )
            slots = {"Belt": "Rarity: UNIQUE\nHeadhunter\nLeather Belt\n--------\nItem Level: 78"}
            results = pob.cross_reference_slots(conn, slots)
            self.assertEqual(results[0]["status"], "tem")
            conn.close()

    def test_missing_unique_is_flagged_falta(self):
        with tempfile.TemporaryDirectory() as tmp:
            conn = connect_database(Path(tmp) / "db.sqlite3")
            slots = {"Belt": "Rarity: UNIQUE\nHeadhunter\nLeather Belt\n--------\nItem Level: 78"}
            results = pob.cross_reference_slots(conn, slots)
            self.assertEqual(results[0]["status"], "falta")
            conn.close()

    def test_unique_match_is_case_insensitive(self):
        with tempfile.TemporaryDirectory() as tmp:
            conn = connect_database(Path(tmp) / "db.sqlite3")
            ingest_api_item(
                conn, item_text="Rarity: Unique\nheadhunter\nLeather Belt\n--------\nItem Level: 78",
                record_path="ggg-api://x/hh2", digest="hh2",
            )
            slots = {"Belt": "Rarity: UNIQUE\nHEADHUNTER\nLeather Belt\n--------\nItem Level: 78"}
            results = pob.cross_reference_slots(conn, slots)
            self.assertEqual(results[0]["status"], "tem")
            conn.close()

    def test_rare_item_is_never_verified(self):
        with tempfile.TemporaryDirectory() as tmp:
            conn = connect_database(Path(tmp) / "db.sqlite3")
            slots = {"Ring 1": "Rarity: RARE\nDoom Grip\nCoral Ring\n--------\nItem Level: 50"}
            results = pob.cross_reference_slots(conn, slots)
            self.assertEqual(results[0]["status"], "nao_verificavel")
            conn.close()

    def test_results_sorted_by_slot_name(self):
        with tempfile.TemporaryDirectory() as tmp:
            conn = connect_database(Path(tmp) / "db.sqlite3")
            slots = {
                "Ring 1": "Rarity: RARE\nDoom Grip\nCoral Ring\n--------\nItem Level: 50",
                "Belt": "Rarity: UNIQUE\nHeadhunter\nLeather Belt\n--------\nItem Level: 78",
            }
            results = pob.cross_reference_slots(conn, slots)
            self.assertEqual([r["slot"] for r in results], ["Belt", "Ring 1"])
            conn.close()


class ParseBuildSkillsTests(unittest.TestCase):
    def test_missing_skills_element_returns_empty(self):
        result = pob.parse_build_skills(_SAMPLE_XML)  # has no <Skills> at all
        self.assertEqual(result, {"gems": [], "skill_set_count": 0})

    def test_uses_active_skill_set_by_id_not_position(self):
        # activeSkillSet="2" must select the SkillSet whose id="2"
        # ("Endgame"), not the 2nd SkillSet by document position (they
        # happen to coincide here, so this alone wouldn't prove it --
        # see test_active_skill_set_matches_by_id_even_out_of_order).
        result = pob.parse_build_skills(_SKILLS_SAMPLE_XML)
        names = {g["name"] for g in result["gems"]}
        self.assertIn("Fireball", names)
        self.assertNotIn("Molten Strike", names)  # that's in SkillSet id="1"

    def test_active_skill_set_matches_by_id_even_out_of_order(self):
        # Put id="2" first in document order; activeSkillSet="2" must
        # still select it by id, not by "2nd position" (which would now
        # wrongly be id="1").
        xml_text = _SKILLS_SAMPLE_XML.replace(
            '<SkillSet id="1" title="Leveling">\n<Skill enabled="true" mainActiveSkill="1">\n<Gem nameSpec="Molten Strike" skillId="MoltenStrike" gemId="Metadata/Items/Gems/SkillGemMoltenStrike" level="1" quality="0" enabled="true"/>\n</Skill>\n</SkillSet>\n',
            "",
        ).replace(
            '<SkillSet id="2" title="Endgame">',
            '<SkillSet id="1" title="Leveling"><Skill enabled="true" mainActiveSkill="1">'
            '<Gem nameSpec="Molten Strike" skillId="MoltenStrike" gemId="Metadata/Items/Gems/SkillGemMoltenStrike" level="1" quality="0" enabled="true"/>'
            '</Skill></SkillSet><SkillSet id="2" title="Endgame">',
        )
        result = pob.parse_build_skills(xml_text)
        names = {g["name"] for g in result["gems"]}
        self.assertIn("Fireball", names)
        self.assertNotIn("Molten Strike", names)

    def test_unknown_active_id_falls_back_to_first_skill_set(self):
        result = pob.parse_build_skills(_SKILLS_UNKNOWN_ACTIVE_ID_XML)
        self.assertEqual([g["name"] for g in result["gems"]], ["Cyclone"])

    def test_legacy_bare_skill_with_no_skillset_wrapper(self):
        result = pob.parse_build_skills(_SKILLS_LEGACY_XML)
        self.assertEqual(result["skill_set_count"], 1)
        self.assertEqual([g["name"] for g in result["gems"]], ["Cyclone"])

    def test_item_sourced_skill_group_is_excluded_entirely(self):
        result = pob.parse_build_skills(_SKILLS_SAMPLE_XML)
        names = {g["name"] for g in result["gems"]}
        self.assertNotIn("Arctic Armour", names)  # that <Skill> has source="Item"

    def test_gem_with_no_namespec_is_skipped(self):
        result = pob.parse_build_skills(_SKILLS_SAMPLE_XML)
        self.assertTrue(all(g["name"] for g in result["gems"]))

    def test_duplicate_gem_name_across_groups_is_deduplicated(self):
        # "Controlled Destruction" appears in two different <Skill>
        # groups in the Endgame set.
        result = pob.parse_build_skills(_SKILLS_SAMPLE_XML)
        names = [g["name"] for g in result["gems"]]
        self.assertEqual(names.count("Controlled Destruction"), 1)

    def test_support_gem_flagged_is_support_true(self):
        result = pob.parse_build_skills(_SKILLS_SAMPLE_XML)
        by_name = {g["name"]: g["is_support"] for g in result["gems"]}
        self.assertTrue(by_name["Controlled Destruction"])
        self.assertFalse(by_name["Fireball"])

    def test_skill_set_count_reflects_all_sets_not_just_active(self):
        result = pob.parse_build_skills(_SKILLS_SAMPLE_XML)
        self.assertEqual(result["skill_set_count"], 2)


class CrossReferenceGemsTests(unittest.TestCase):
    def test_owned_gem_is_flagged_tem(self):
        with tempfile.TemporaryDirectory() as tmp:
            conn = connect_database(Path(tmp) / "db.sqlite3")
            ingest_api_item(
                conn,
                item_text="Item Class: Active Skill Gems\nRarity: Gem\nFireball\n--------\nLevel: 20 (Max)",
                record_path="ggg-api://x/fireball", digest="gem1",
            )
            results = pob.cross_reference_gems(conn, [{"name": "Fireball", "is_support": False}])
            self.assertEqual(results[0]["status"], "tem")
            conn.close()

    def test_missing_gem_is_flagged_falta(self):
        with tempfile.TemporaryDirectory() as tmp:
            conn = connect_database(Path(tmp) / "db.sqlite3")
            results = pob.cross_reference_gems(conn, [{"name": "Fireball", "is_support": False}])
            self.assertEqual(results[0]["status"], "falta")
            conn.close()

    def test_match_is_case_insensitive(self):
        with tempfile.TemporaryDirectory() as tmp:
            conn = connect_database(Path(tmp) / "db.sqlite3")
            ingest_api_item(
                conn,
                item_text="Item Class: Active Skill Gems\nRarity: Gem\nfireball\n--------\nLevel: 20 (Max)",
                record_path="ggg-api://x/fireball2", digest="gem2",
            )
            results = pob.cross_reference_gems(conn, [{"name": "FIREBALL", "is_support": False}])
            self.assertEqual(results[0]["status"], "tem")
            conn.close()

    def test_non_gem_record_with_same_name_never_matches(self):
        # A rare/unique item that happens to share its name with a gem
        # (flavour text, not a real PoE case, but the query must still
        # be category-scoped) must not satisfy the gem check.
        with tempfile.TemporaryDirectory() as tmp:
            conn = connect_database(Path(tmp) / "db.sqlite3")
            ingest_api_item(
                conn, item_text="Rarity: Unique\nFireball\nLeather Belt\n--------\nItem Level: 1",
                record_path="ggg-api://x/notagem", digest="notgem1",
            )
            results = pob.cross_reference_gems(conn, [{"name": "Fireball", "is_support": False}])
            self.assertEqual(results[0]["status"], "falta")
            conn.close()

    def test_is_support_is_passed_through_unchanged(self):
        with tempfile.TemporaryDirectory() as tmp:
            conn = connect_database(Path(tmp) / "db.sqlite3")
            results = pob.cross_reference_gems(conn, [{"name": "Controlled Destruction", "is_support": True}])
            self.assertTrue(results[0]["is_support"])
            conn.close()


if __name__ == "__main__":
    unittest.main()
