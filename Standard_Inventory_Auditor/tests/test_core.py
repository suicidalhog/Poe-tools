import json
import random
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from core import (
    PerceptualHashIndex,
    build_phash_index,
    classify_item,
    clear_ocr_region,
    connect_database,
    delete_record,
    export_csv,
    find_item_duplicate_groups,
    hamming_distance,
    ingest_api_item,
    ingest_image,
    ingest_paths,
    ingest_text_file,
    load_known_uniques,
    load_legacy_signatures,
    load_ocr_region,
    ocr_region_to_box,
    parse_item_text,
    preview_ocr,
    save_ocr_region,
    set_legacy_status,
    sha256_file,
)

try:
    from PIL import Image
    HAS_PIL = True
except ImportError:
    HAS_PIL = False

try:
    import pytesseract as _pytesseract  # noqa: F401
    HAS_OCR = HAS_PIL and shutil.which("tesseract") is not None
except ImportError:
    HAS_OCR = False


def _make_png(path: Path, fill=(10, 10, 10), size=(32, 32)):
    Image.new("RGB", size, color=fill).save(path)


def _make_text_png(path: Path, *lines: str):
    """A plain white image with large, high-contrast black text — easy
    for Tesseract to read reliably in CI, used to exercise real OCR
    instead of only mocking it."""
    from PIL import ImageDraw, ImageFont

    font = None
    for candidate in (
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    ):
        if Path(candidate).exists():
            font = ImageFont.truetype(candidate, 28)
            break
    if font is None:
        font = ImageFont.load_default()

    width = max(80 * max(len(line) for line in lines), 300)
    height = 50 * len(lines) + 20
    image = Image.new("RGB", (width, height), color=(255, 255, 255))
    draw = ImageDraw.Draw(image)
    for i, line in enumerate(lines):
        draw.text((10, 10 + i * 50), line, fill=(0, 0, 0), font=font)
    image.save(path)


def _ocr_test_font(size: int = 28):
    from PIL import ImageFont

    for candidate in (
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    ):
        if Path(candidate).exists():
            return ImageFont.truetype(candidate, size)
    return ImageFont.load_default()


def _make_two_region_png(path: Path, *, size, inside_text: str, inside_xy, outside_text: str, outside_xy):
    """An image with ``inside_text`` drawn at ``inside_xy`` and
    ``outside_text`` drawn at ``outside_xy`` -- simulates a screenshot
    where a tooltip (``inside_text``) sits in one part of the image and
    something else Tesseract would also try to read (``outside_text``,
    standing in for whatever a whole-tab screenshot shows elsewhere) sits
    in another, so a test can assert that cropping to a region excludes
    one but not the other.
    """
    from PIL import ImageDraw

    font = _ocr_test_font()
    image = Image.new("RGB", size, color=(255, 255, 255))
    draw = ImageDraw.Draw(image)
    draw.text(inside_xy, inside_text, fill=(0, 0, 0), font=font)
    draw.text(outside_xy, outside_text, fill=(0, 0, 0), font=font)
    image.save(path)


class ParseItemTextTests(unittest.TestCase):
    def test_unique_has_separate_name_and_base(self):
        parsed = parse_item_text("Rarity: Unique\nHeadhunter\nLeather Belt\n--------\nItem Level: 40")
        self.assertEqual(parsed["rarity"], "Unique")
        self.assertEqual(parsed["item_name"], "Headhunter")
        self.assertEqual(parsed["base_name"], "Leather Belt")
        self.assertEqual(parsed["item_level"], 40)

    def test_rare_has_separate_name_and_base(self):
        parsed = parse_item_text(
            "Rarity: Rare\nDoom Cry\nSamite Gloves\n--------\nItem Class: Gloves\n--------\nQuality: +20%"
        )
        self.assertEqual(parsed["rarity"], "Rare")
        self.assertEqual(parsed["item_name"], "Doom Cry")
        self.assertEqual(parsed["base_name"], "Samite Gloves")
        self.assertEqual(parsed["item_class"], "Gloves")

    def test_normal_item_name_is_the_base_itself(self):
        parsed = parse_item_text("Rarity: Normal\nLeather Belt\n--------\nItem Class: Belts")
        self.assertEqual(parsed["rarity"], "Normal")
        self.assertEqual(parsed["item_name"], "Leather Belt")
        self.assertEqual(parsed["base_name"], "Leather Belt")

    def test_magic_item_full_display_name_has_no_separate_base_line(self):
        parsed = parse_item_text(
            "Rarity: Magic\nHeavy Belt of the Fox\n--------\nItem Class: Belts\n--------\n+20 to Strength"
        )
        self.assertEqual(parsed["rarity"], "Magic")
        self.assertEqual(parsed["item_name"], "Heavy Belt of the Fox")
        # No separate base line for Magic items: fall back to Item Class.
        self.assertEqual(parsed["base_name"], "Belts")

    def test_gem_has_no_base_type(self):
        parsed = parse_item_text("Rarity: Gem\nAnomalous Berserk\n--------\nItem Class: Skill Gems")
        self.assertEqual(parsed["rarity"], "Gem")
        self.assertEqual(parsed["item_name"], "Anomalous Berserk")
        self.assertEqual(parsed["base_name"], "Skill Gems")

    def test_currency_has_no_base_type(self):
        parsed = parse_item_text("Rarity: Currency\nChaos Orb\n--------\nStack Size: 4/10")
        self.assertEqual(parsed["rarity"], "Currency")
        self.assertEqual(parsed["item_name"], "Chaos Orb")
        self.assertIsNone(parsed["base_name"])

    def test_unique_flask_without_separate_base_line_falls_back_to_item_class(self):
        # Some unique flasks only show one line before the metadata block.
        parsed = parse_item_text(
            "Rarity: Unique\nProgenesis\n--------\nItem Class: Flasks\n--------\nRight click to drink"
        )
        self.assertEqual(parsed["item_name"], "Progenesis")
        self.assertEqual(parsed["base_name"], "Flasks")

    def test_no_rarity_line_returns_all_none_instead_of_guessing(self):
        parsed = parse_item_text("some garbled OCR output\nwith no recognizable fields")
        self.assertIsNone(parsed["rarity"])
        self.assertIsNone(parsed["item_name"])
        self.assertIsNone(parsed["base_name"])
        self.assertIsNone(parsed["item_class"])
        self.assertIsNone(parsed["item_level"])

    def test_item_class_is_captured_independently_of_rarity_layout(self):
        parsed = parse_item_text(
            "Rarity: Currency\nChaos Orb\n--------\nItem Class: Stackable Currency\n--------\nStack Size: 4/10"
        )
        self.assertEqual(parsed["item_class"], "Stackable Currency")

    def test_item_level_is_captured_independently_of_rarity_layout(self):
        parsed = parse_item_text(
            "Rarity: Rare\nDoom Cry\nSamite Gloves\n--------\nItem Level: 84\n--------\nQuality: +20%"
        )
        self.assertEqual(parsed["item_level"], 84)

    def test_item_level_absent_is_none_not_zero(self):
        parsed = parse_item_text("Rarity: Currency\nChaos Orb\n--------\nStack Size: 4/10")
        self.assertIsNone(parsed["item_level"])

    def test_item_level_missing_even_without_rarity_line(self):
        parsed = parse_item_text("some garbled OCR output\nItem Level: 12\nwith no recognizable fields")
        self.assertEqual(parsed["item_level"], 12)

    def test_quality_is_captured(self):
        parsed = parse_item_text(
            "Rarity: Rare\nDoom Cry\nSamite Gloves\n--------\nItem Class: Gloves\n--------\nQuality: +20% (augmented)"
        )
        self.assertEqual(parsed["quality"], 20)

    def test_quality_without_augmented_suffix(self):
        parsed = parse_item_text("Rarity: Gem\nAnomalous Berserk\n--------\nQuality: +21%")
        self.assertEqual(parsed["quality"], 21)

    def test_split_quality_variant_is_captured(self):
        # Certain rings/amulets show quality split across named buckets
        # (e.g. "Quality (Attack Modifiers): +20% (augmented)") instead of
        # a single plain "Quality:" line -- real clipboard text, not a
        # guess (verified on a live forum post while adding this).
        parsed = parse_item_text(
            "Rarity: Rare\nCorruption Band\nManifold Ring\n--------\n"
            "Quality (Attack Modifiers): +20% (augmented)\n--------\nItem Level: 85"
        )
        self.assertEqual(parsed["quality"], 20)
        # And the split-quality line must not be mistaken for the base-type
        # line when a real base line is present right before it.
        self.assertEqual(parsed["base_name"], "Manifold Ring")

    def test_quality_absent_is_none_not_zero(self):
        parsed = parse_item_text("Rarity: Currency\nChaos Orb\n--------\nStack Size: 4/10")
        self.assertIsNone(parsed["quality"])

    def test_quality_missing_even_without_rarity_line(self):
        parsed = parse_item_text("some garbled OCR output\nQuality: +15%\nwith no recognizable fields")
        self.assertEqual(parsed["quality"], 15)

    def test_split_quality_line_is_never_mistaken_for_a_missing_base_line(self):
        # When there's no separate base-type line at all (base-less layout,
        # same case _is_metadata_line already handles for "Quality:"), a
        # split-quality line must be recognised as metadata too, not
        # swallowed as the base name.
        parsed = parse_item_text(
            "Rarity: Unique\nSome Unique Ring\n--------\n"
            "Quality (Attack Modifiers): +20% (augmented)\n--------\nItem Class: Rings"
        )
        self.assertEqual(parsed["base_name"], "Rings")

    def test_negative_quality_is_kept_as_is(self):
        # Never assumed impossible -- corruption can push some items'
        # quality negative; this project doesn't guess at the mechanic,
        # it just reports what the text says.
        parsed = parse_item_text("Rarity: Rare\nTest Item\nTest Base\n--------\nQuality: -5% (augmented)")
        self.assertEqual(parsed["quality"], -5)


class ClassifyItemTests(unittest.TestCase):
    def test_currency_by_item_class(self):
        self.assertEqual(classify_item("Currency", "Stackable Currency"), "currency")

    def test_currency_by_rarity_even_without_recognized_item_class(self):
        self.assertEqual(classify_item("Currency", None), "currency")

    def test_fragment_item_class(self):
        self.assertEqual(classify_item("Normal", "Map Fragments"), "fragment")

    def test_divination_card(self):
        self.assertEqual(classify_item("Divination Card", "Divination Card"), "divination_card")

    def test_map(self):
        self.assertEqual(classify_item("Normal", "Maps"), "map")

    def test_gem(self):
        self.assertEqual(classify_item("Gem", "Active Skill Gems"), "gem")

    def test_quest_item(self):
        self.assertEqual(classify_item("Quest Item", None), "quest_item")

    def test_unique_known_requires_a_catalog_match(self):
        self.assertEqual(classify_item("Unique", "Belts", known_unique_match="Headhunter"), "unique_known")

    def test_unique_unknown_without_a_catalog_match(self):
        self.assertEqual(classify_item("Unique", "Belts", known_unique_match=None), "unique_unknown")

    def test_rare_magic_normal(self):
        self.assertEqual(classify_item("Rare", "Gloves"), "rare")
        self.assertEqual(classify_item("Magic", "Belts"), "magic")
        self.assertEqual(classify_item("Normal", "Belts"), "normal")

    def test_uncategorized_when_nothing_is_recognized(self):
        self.assertEqual(classify_item(None, None), "uncategorized")


class HashingTests(unittest.TestCase):
    def test_hash_is_stable(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "sample.txt"
            path.write_text("hello", encoding="utf-8")
            self.assertEqual(sha256_file(path), sha256_file(path))

    def test_hamming_distance_identical_hashes_is_zero(self):
        self.assertEqual(hamming_distance("ff00", "ff00"), 0)

    def test_hamming_distance_counts_differing_bits(self):
        # 0xf0 = 11110000, 0x0f = 00001111 -> 8 differing bits
        self.assertEqual(hamming_distance("f0", "0f"), 8)


class PerceptualHashIndexTests(unittest.TestCase):
    """The BK-tree that replaced the O(n)-per-insert linear scan.

    These tests check the index on its own, against brute force, so a
    pruning bug (returning the wrong neighbour, or missing one that's
    within range) would show up here directly rather than only as a
    flaky difference in ingest behaviour.
    """

    def test_empty_index_finds_nothing(self):
        index = PerceptualHashIndex()
        self.assertEqual(index.query_within("ff00ff00ff00ff00", 10), (None, None))

    def test_finds_exact_match(self):
        index = PerceptualHashIndex()
        index.add(1, "aaaaaaaaaaaaaaaa")
        record_id, distance = index.query_within("aaaaaaaaaaaaaaaa", 5)
        self.assertEqual((record_id, distance), (1, 0))

    def test_respects_threshold(self):
        index = PerceptualHashIndex()
        index.add(1, "0000000000000000")
        # 0xf...f vs 0x0...0 across 16 hex digits = 64 differing bits.
        record_id, distance = index.query_within("ffffffffffffffff", 10)
        self.assertEqual((record_id, distance), (None, None))

    def test_picks_closest_of_several_candidates(self):
        index = PerceptualHashIndex()
        index.add(1, "0000000000000000")  # distance 0 from query
        index.add(2, "0000000000000003")  # distance 2 from query
        index.add(3, "00000000000000ff")  # distance 8 from query
        record_id, distance = index.query_within("0000000000000000", 10)
        self.assertEqual((record_id, distance), (1, 0))

    def test_matches_brute_force_search_on_random_data(self):
        rng = random.Random(1234)
        hashes = [f"{rng.getrandbits(64):016x}" for _ in range(200)]
        index = PerceptualHashIndex()
        for record_id, phash in enumerate(hashes):
            index.add(record_id, phash)

        threshold = 8
        for _ in range(25):
            query = f"{rng.getrandbits(64):016x}"
            brute_force_best = min(
                (hamming_distance(query, h) for h in hashes), default=None
            )
            _, index_distance = index.query_within(query, threshold)
            if brute_force_best is not None and brute_force_best <= threshold:
                self.assertEqual(index_distance, brute_force_best)
            else:
                self.assertIsNone(index_distance)

    @unittest.skipUnless(HAS_PIL, "Pillow not installed")
    def test_build_phash_index_loads_existing_images_from_database(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            a = root / "a.png"
            _make_png(a, fill=(12, 34, 56))
            conn = connect_database(root / "db.sqlite3")
            ingest_image(conn, a, use_ocr=False)
            index = build_phash_index(conn)
            self.assertEqual(len(index), 1)
            conn.close()


class TextIngestTests(unittest.TestCase):
    def test_text_import_and_exact_duplicate_detection(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / "item.txt"
            source.write_text("Rarity: Unique\nHeadhunter\nLeather Belt", encoding="utf-8")
            conn = connect_database(root / "db.sqlite3")
            first = ingest_text_file(conn, source)
            second = ingest_text_file(conn, source)
            self.assertFalse(first["duplicate"])
            self.assertTrue(second["duplicate"])
            self.assertEqual(conn.execute("SELECT COUNT(*) FROM records").fetchone()[0], 1)
            conn.close()

    def test_duplicate_content_on_different_paths(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            a, b = root / "a.txt", root / "b.txt"
            a.write_text("same", encoding="utf-8")
            b.write_text("same", encoding="utf-8")
            conn = connect_database(root / "db.sqlite3")
            ingest_text_file(conn, a)
            second = ingest_text_file(conn, b)
            self.assertTrue(second["duplicate"])
            self.assertEqual(conn.execute("SELECT COUNT(*) FROM records").fetchone()[0], 2)
            conn.close()

    def test_source_tab_tagging_on_folder_import(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            tab_folder = root / "Tab01_Uniques"
            tab_folder.mkdir()
            (tab_folder / "item.txt").write_text("Rarity: Unique\nMageblood\nHeavy Belt", encoding="utf-8")
            conn = connect_database(root / "db.sqlite3")
            results = ingest_paths(conn, [tab_folder], use_ocr=False)
            self.assertEqual(len(results), 1)
            row = conn.execute("SELECT source_tab FROM records WHERE id=?", (results[0]["id"],)).fetchone()
            self.assertEqual(row["source_tab"], "Tab01_Uniques")
            conn.close()

    def test_ingest_paths_forwards_legacy_signatures_to_every_record(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            signatures = load_legacy_signatures(self._write_legacy_catalog(
                root, {"Mageblood": [{"pattern": "Allies in your Presence"}]}
            ))
            tab = root / "Tab01"
            tab.mkdir()
            (tab / "item.txt").write_text(
                "Rarity: Unique\nMageblood\nHeavy Belt\nAllies in your Presence deal more damage",
                encoding="utf-8",
            )
            conn = connect_database(root / "db.sqlite3")
            results = ingest_paths(conn, [tab], use_ocr=False, legacy_signatures=signatures)
            row = conn.execute(
                "SELECT legacy_signature_match FROM records WHERE id=?", (results[0]["id"],)
            ).fetchone()
            self.assertEqual(row["legacy_signature_match"], "Allies in your Presence")
            conn.close()

    def test_known_uniques_match_is_optional_and_opt_in(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            catalog_path = root / "known_uniques.json"
            catalog_path.write_text(json.dumps({"Mageblood": "Heavy Belt"}), encoding="utf-8")
            catalog = load_known_uniques(catalog_path)

            source = root / "item.txt"
            source.write_text("Rarity: Unique\nMageblood\nHeavy Belt", encoding="utf-8")
            conn = connect_database(root / "db.sqlite3")

            # Without a catalog: no match is ever asserted.
            without = ingest_text_file(conn, source)
            row = conn.execute("SELECT known_unique_match FROM records WHERE id=?", (without["id"],)).fetchone()
            self.assertIsNone(row["known_unique_match"])

            # With a catalog explicitly supplied: the match is recorded.
            other = root / "item2.txt"
            other.write_text("Rarity: Unique\nMageblood\nHeavy Belt", encoding="utf-8")
            with_catalog = ingest_text_file(conn, other, known_uniques=catalog)
            row2 = conn.execute(
                "SELECT known_unique_match FROM records WHERE id=?", (with_catalog["id"],)
            ).fetchone()
            self.assertEqual(row2["known_unique_match"], "Mageblood")
            conn.close()

    def test_known_unique_match_requires_unique_rarity(self):
        # A Rare (or any non-Unique) item that happens to share a name
        # with a cataloged Unique must not be flagged as "known" -- item
        # names aren't guaranteed unique across rarities in PoE.
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            catalog = load_known_uniques(
                self._write_catalog(root, {"Mageblood": "Heavy Belt"})
            )
            source = root / "item.txt"
            source.write_text("Rarity: Rare\nMageblood\nHeavy Belt", encoding="utf-8")
            conn = connect_database(root / "db.sqlite3")
            result = ingest_text_file(conn, source, known_uniques=catalog)
            row = conn.execute(
                "SELECT known_unique_match FROM records WHERE id=?", (result["id"],)
            ).fetchone()
            self.assertIsNone(row["known_unique_match"])
            conn.close()

    def test_known_unique_match_requires_base_to_agree_with_catalog(self):
        # A misparsed/mis-OCR'd item with the right name but a base that
        # doesn't match what the catalog says that unique actually is
        # must not be flagged as confirmed.
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            catalog = load_known_uniques(
                self._write_catalog(root, {"Mageblood": "Heavy Belt"})
            )
            source = root / "item.txt"
            source.write_text("Rarity: Unique\nMageblood\nCrystal Belt", encoding="utf-8")
            conn = connect_database(root / "db.sqlite3")
            result = ingest_text_file(conn, source, known_uniques=catalog)
            row = conn.execute(
                "SELECT known_unique_match FROM records WHERE id=?", (result["id"],)
            ).fetchone()
            self.assertIsNone(row["known_unique_match"])
            conn.close()

    def test_known_unique_match_allowed_when_catalog_has_no_base_recorded(self):
        # A catalog entry with no base recorded (None) should still
        # confirm the name for a Unique item, since there's nothing to
        # compare the base against.
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            catalog = load_known_uniques(
                self._write_catalog(root, {"Mageblood": None})
            )
            source = root / "item.txt"
            source.write_text("Rarity: Unique\nMageblood\nHeavy Belt", encoding="utf-8")
            conn = connect_database(root / "db.sqlite3")
            result = ingest_text_file(conn, source, known_uniques=catalog)
            row = conn.execute(
                "SELECT known_unique_match FROM records WHERE id=?", (result["id"],)
            ).fetchone()
            self.assertEqual(row["known_unique_match"], "Mageblood")
            conn.close()

    @staticmethod
    def _write_catalog(root: Path, contents: dict) -> Path:
        path = root / "known_uniques.json"
        path.write_text(json.dumps(contents), encoding="utf-8")
        return path

    def test_legacy_status_always_defaults_to_not_evaluated(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / "item.txt"
            source.write_text("Rarity: Unique\nHeadhunter\nLeather Belt", encoding="utf-8")
            conn = connect_database(root / "db.sqlite3")
            result = ingest_text_file(conn, source)
            row = conn.execute("SELECT legacy_status FROM records WHERE id=?", (result["id"],)).fetchone()
            self.assertEqual(row["legacy_status"], "not_evaluated")
            conn.close()

    def test_legacy_signature_match_is_optional_and_opt_in(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            catalog_path = root / "legacy_signatures.json"
            catalog_path.write_text(json.dumps({
                "Headhunter": [{"pattern": "40% increased Rarity of Items found", "note": "exemplo fictício"}]
            }), encoding="utf-8")
            signatures = load_legacy_signatures(catalog_path)

            source = root / "item.txt"
            source.write_text(
                "Rarity: Unique\nHeadhunter\nLeather Belt\n40% increased Rarity of Items found",
                encoding="utf-8",
            )
            conn = connect_database(root / "db.sqlite3")

            # Without a catalog: no match is ever asserted, and legacy_status
            # stays untouched -- this is a hint, never a verdict.
            without = ingest_text_file(conn, source)
            row = conn.execute(
                "SELECT legacy_signature_match, legacy_status FROM records WHERE id=?", (without["id"],)
            ).fetchone()
            self.assertIsNone(row["legacy_signature_match"])
            self.assertEqual(row["legacy_status"], "not_evaluated")

            # With a catalog explicitly supplied: the pattern match is
            # recorded, but legacy_status is still left for a human to set.
            other = root / "item2.txt"
            other.write_text(
                "Rarity: Unique\nHeadhunter\nLeather Belt\n40% increased Rarity of Items found",
                encoding="utf-8",
            )
            with_catalog = ingest_text_file(conn, other, legacy_signatures=signatures)
            row2 = conn.execute(
                "SELECT legacy_signature_match, legacy_status FROM records WHERE id=?", (with_catalog["id"],)
            ).fetchone()
            self.assertEqual(row2["legacy_signature_match"], "40% increased Rarity of Items found")
            self.assertEqual(row2["legacy_status"], "not_evaluated")
            conn.close()

    def test_legacy_signature_match_requires_unique_rarity(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            signatures = load_legacy_signatures(self._write_legacy_catalog(
                root, {"Headhunter": [{"pattern": "40% increased Rarity"}]}
            ))
            source = root / "item.txt"
            source.write_text("Rarity: Rare\nHeadhunter\nLeather Belt\n40% increased Rarity", encoding="utf-8")
            conn = connect_database(root / "db.sqlite3")
            result = ingest_text_file(conn, source, legacy_signatures=signatures)
            row = conn.execute(
                "SELECT legacy_signature_match FROM records WHERE id=?", (result["id"],)
            ).fetchone()
            self.assertIsNone(row["legacy_signature_match"])
            conn.close()

    def test_legacy_signature_match_is_case_insensitive_and_requires_the_pattern(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            signatures = load_legacy_signatures(self._write_legacy_catalog(
                root, {"headhunter": [{"pattern": "SOME DISTINCT LINE"}]}
            ))
            source = root / "item.txt"
            source.write_text("Rarity: Unique\nHeadhunter\nLeather Belt\nsome distinct line", encoding="utf-8")
            conn = connect_database(root / "db.sqlite3")
            result = ingest_text_file(conn, source, legacy_signatures=signatures)
            row = conn.execute(
                "SELECT legacy_signature_match FROM records WHERE id=?", (result["id"],)
            ).fetchone()
            self.assertEqual(row["legacy_signature_match"], "SOME DISTINCT LINE")

            other = root / "item2.txt"
            other.write_text("Rarity: Unique\nHeadhunter\nLeather Belt\nunrelated line", encoding="utf-8")
            result2 = ingest_text_file(conn, other, legacy_signatures=signatures)
            row2 = conn.execute(
                "SELECT legacy_signature_match FROM records WHERE id=?", (result2["id"],)
            ).fetchone()
            self.assertIsNone(row2["legacy_signature_match"])
            conn.close()

    def test_set_legacy_status_is_always_a_manual_action(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / "item.txt"
            source.write_text("Rarity: Unique\nHeadhunter\nLeather Belt", encoding="utf-8")
            conn = connect_database(root / "db.sqlite3")
            result = ingest_text_file(conn, source)
            record_id = result["id"]

            set_legacy_status(conn, record_id, "legacy")
            row = conn.execute("SELECT legacy_status FROM records WHERE id=?", (record_id,)).fetchone()
            self.assertEqual(row["legacy_status"], "legacy")

            set_legacy_status(conn, record_id, "confirmed_current")
            row = conn.execute("SELECT legacy_status FROM records WHERE id=?", (record_id,)).fetchone()
            self.assertEqual(row["legacy_status"], "confirmed_current")

            with self.assertRaises(ValueError):
                set_legacy_status(conn, record_id, "definitely_legacy_trust_me")
            # An invalid status must not have changed anything.
            row = conn.execute("SELECT legacy_status FROM records WHERE id=?", (record_id,)).fetchone()
            self.assertEqual(row["legacy_status"], "confirmed_current")
            conn.close()

    @staticmethod
    def _write_legacy_catalog(root: Path, contents: dict) -> Path:
        path = root / "legacy_signatures.json"
        path.write_text(json.dumps(contents), encoding="utf-8")
        return path

    def test_csv_export_includes_new_columns(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / "item.txt"
            source.write_text("Rarity: Rare\nTest Item\nTwo-Stone Ring", encoding="utf-8")
            conn = connect_database(root / "db.sqlite3")
            ingest_text_file(conn, source)
            output = root / "out.csv"
            self.assertEqual(export_csv(conn, output), 1)
            exported = output.read_text(encoding="utf-8-sig")
            self.assertIn("Test Item", exported)
            self.assertIn("legacy_status", exported)
            self.assertIn("legacy_signature_match", exported)
            self.assertIn("source_tab", exported)
            self.assertIn("item_class", exported)
            self.assertIn("item_level", exported)
            self.assertIn("category", exported)
            self.assertIn("price_status", exported)
            self.assertIn("quality", exported)
            conn.close()

    def test_item_class_and_category_are_stored_on_ingest(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / "item.txt"
            source.write_text("Rarity: Currency\nChaos Orb\n--------\nItem Class: Stackable Currency", encoding="utf-8")
            conn = connect_database(root / "db.sqlite3")
            result = ingest_text_file(conn, source)
            row = conn.execute(
                "SELECT item_class, category FROM records WHERE id=?", (result["id"],)
            ).fetchone()
            self.assertEqual(row["item_class"], "Stackable Currency")
            self.assertEqual(row["category"], "currency")
            conn.close()

    def test_item_level_is_stored_on_ingest(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / "item.txt"
            source.write_text(
                "Rarity: Rare\nTest Item\nTwo-Stone Ring\n--------\nItem Level: 84", encoding="utf-8",
            )
            conn = connect_database(root / "db.sqlite3")
            result = ingest_text_file(conn, source)
            row = conn.execute("SELECT item_level FROM records WHERE id=?", (result["id"],)).fetchone()
            self.assertEqual(row["item_level"], 84)
            conn.close()

    def test_item_level_absent_is_stored_as_null(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / "item.txt"
            source.write_text("Rarity: Currency\nChaos Orb", encoding="utf-8")
            conn = connect_database(root / "db.sqlite3")
            result = ingest_text_file(conn, source)
            row = conn.execute("SELECT item_level FROM records WHERE id=?", (result["id"],)).fetchone()
            self.assertIsNone(row["item_level"])
            conn.close()

    def test_quality_is_stored_on_ingest(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / "item.txt"
            source.write_text(
                "Rarity: Rare\nTest Item\nTwo-Stone Ring\n--------\nQuality: +23% (augmented)", encoding="utf-8",
            )
            conn = connect_database(root / "db.sqlite3")
            result = ingest_text_file(conn, source)
            row = conn.execute("SELECT quality FROM records WHERE id=?", (result["id"],)).fetchone()
            self.assertEqual(row["quality"], 23)
            conn.close()

    def test_quality_absent_is_stored_as_null(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / "item.txt"
            source.write_text("Rarity: Currency\nChaos Orb", encoding="utf-8")
            conn = connect_database(root / "db.sqlite3")
            result = ingest_text_file(conn, source)
            row = conn.execute("SELECT quality FROM records WHERE id=?", (result["id"],)).fetchone()
            self.assertIsNone(row["quality"])
            conn.close()

    def test_category_reflects_known_unique_match(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            catalog = load_known_uniques(self._write_catalog(root, {"Headhunter": "Leather Belt"}))
            source = root / "item.txt"
            source.write_text("Rarity: Unique\nHeadhunter\nLeather Belt", encoding="utf-8")
            conn = connect_database(root / "db.sqlite3")
            result = ingest_text_file(conn, source, known_uniques=catalog)
            row = conn.execute("SELECT category FROM records WHERE id=?", (result["id"],)).fetchone()
            self.assertEqual(row["category"], "unique_known")
            conn.close()


class LoadLegacySignaturesTests(unittest.TestCase):
    """Validation for ``load_legacy_signatures``'s user-supplied file shape."""

    def test_rejects_a_non_object_top_level(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "legacy_signatures.json"
            path.write_text(json.dumps(["not", "an", "object"]), encoding="utf-8")
            with self.assertRaises(ValueError):
                load_legacy_signatures(path)

    def test_rejects_an_entry_that_is_not_a_list(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "legacy_signatures.json"
            path.write_text(json.dumps({"Headhunter": {"pattern": "x"}}), encoding="utf-8")
            with self.assertRaises(ValueError):
                load_legacy_signatures(path)

    def test_rejects_an_empty_pattern_list(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "legacy_signatures.json"
            path.write_text(json.dumps({"Headhunter": []}), encoding="utf-8")
            with self.assertRaises(ValueError):
                load_legacy_signatures(path)

    def test_rejects_a_pattern_entry_missing_the_pattern_key(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "legacy_signatures.json"
            path.write_text(json.dumps({"Headhunter": [{"note": "sem padrão"}]}), encoding="utf-8")
            with self.assertRaises(ValueError):
                load_legacy_signatures(path)

    def test_loads_a_well_formed_catalog_with_lowercased_keys(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "legacy_signatures.json"
            path.write_text(json.dumps({
                "Headhunter": [{"pattern": "40% increased Rarity", "note": "exemplo"}],
            }), encoding="utf-8")
            loaded = load_legacy_signatures(path)
            self.assertIn("headhunter", loaded)
            self.assertEqual(loaded["headhunter"], [{"pattern": "40% increased Rarity", "note": "exemplo"}])

    def test_note_defaults_to_empty_string_when_omitted(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "legacy_signatures.json"
            path.write_text(json.dumps({"Headhunter": [{"pattern": "x"}]}), encoding="utf-8")
            loaded = load_legacy_signatures(path)
            self.assertEqual(loaded["headhunter"][0]["note"], "")


class ApiItemIngestTests(unittest.TestCase):
    """``ingest_api_item`` -- items that came from the official GGG API,
    not a file on disk (see ggg_sync.py / ggg_item_convert.py)."""

    def test_basic_insert_sets_api_only_columns(self):
        with tempfile.TemporaryDirectory() as tmp:
            conn = connect_database(Path(tmp) / "db.sqlite3")
            result = ingest_api_item(
                conn,
                item_text="Rarity: Currency\nChaos Orb",
                record_path="ggg-api://Standard/stash/tab1",
                digest="a" * 64,
                source_tab="Stash: tab1",
                identified=True, corrupted=False, stack_size=12,
                league="Standard", ggg_item_id="a" * 64,
            )
            self.assertFalse(result["duplicate"])
            row = conn.execute(
                "SELECT identified, corrupted, stack_size, league, ggg_item_id, kind, rarity "
                "FROM records WHERE id=?", (result["id"],),
            ).fetchone()
            self.assertEqual(row["identified"], 1)
            self.assertEqual(row["corrupted"], 0)
            self.assertEqual(row["stack_size"], 12)
            self.assertEqual(row["league"], "Standard")
            self.assertEqual(row["ggg_item_id"], "a" * 64)
            self.assertEqual(row["kind"], "ggg_api")
            self.assertEqual(row["rarity"], "Currency")
            conn.close()

    def test_resyncing_same_item_same_location_is_recognised_as_duplicate(self):
        with tempfile.TemporaryDirectory() as tmp:
            conn = connect_database(Path(tmp) / "db.sqlite3")
            kwargs = dict(
                item_text="Rarity: Normal\nLeather Belt",
                record_path="ggg-api://Standard/stash/tab1",
                digest="b" * 64, ggg_item_id="b" * 64,
            )
            first = ingest_api_item(conn, **kwargs)
            second = ingest_api_item(conn, **kwargs)
            self.assertFalse(first["duplicate"])
            self.assertTrue(second["duplicate"])
            self.assertEqual(conn.execute("SELECT COUNT(*) FROM records").fetchone()[0], 1)
            conn.close()

    def test_same_item_id_in_a_new_location_flags_possible_duplicate_not_a_resync(self):
        """Same GGG item id (the digest) seen under a different stash/character
        path -- e.g. the user moved it -- should surface as duplicate_of the
        original row, not silently collapse into "already imported"."""
        with tempfile.TemporaryDirectory() as tmp:
            conn = connect_database(Path(tmp) / "db.sqlite3")
            first = ingest_api_item(
                conn, item_text="Rarity: Normal\nLeather Belt",
                record_path="ggg-api://Standard/stash/tab1", digest="c" * 64, ggg_item_id="c" * 64,
            )
            second = ingest_api_item(
                conn, item_text="Rarity: Normal\nLeather Belt",
                record_path="ggg-api://Standard/stash/tab2", digest="c" * 64, ggg_item_id="c" * 64,
            )
            # "duplicate": True here means "this digest was already seen
            # under some path" (same semantics as a re-scanned image) -- a
            # brand-new row is still inserted, which the count below checks.
            self.assertTrue(second["duplicate"])
            row = conn.execute(
                "SELECT duplicate_of FROM records WHERE id=?", (second["id"],),
            ).fetchone()
            self.assertEqual(row["duplicate_of"], first["id"])
            self.assertEqual(conn.execute("SELECT COUNT(*) FROM records").fetchone()[0], 2)
            conn.close()

    def test_unknown_identified_or_corrupted_is_stored_as_null_not_false(self):
        with tempfile.TemporaryDirectory() as tmp:
            conn = connect_database(Path(tmp) / "db.sqlite3")
            result = ingest_api_item(
                conn, item_text="Rarity: Normal\nLeather Belt",
                record_path="ggg-api://Standard/stash/tab1", digest="d" * 64,
            )
            row = conn.execute(
                "SELECT identified, corrupted FROM records WHERE id=?", (result["id"],),
            ).fetchone()
            self.assertIsNone(row["identified"])
            self.assertIsNone(row["corrupted"])
            conn.close()


@unittest.skipUnless(HAS_PIL, "Pillow not installed")
class ImageIngestTests(unittest.TestCase):
    def test_exact_duplicate_images_are_flagged_by_sha256(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            a, b = root / "a.png", root / "b.png"
            _make_png(a, fill=(50, 60, 70))
            _make_png(b, fill=(50, 60, 70))
            conn = connect_database(root / "db.sqlite3")
            ingest_image(conn, a, use_ocr=False)
            second = ingest_image(conn, b, use_ocr=False)
            self.assertTrue(second["duplicate"])
            conn.close()

    def test_near_identical_images_are_flagged_as_visual_duplicate_candidates(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            a, b = root / "a.png", root / "b.png"
            _make_png(a, fill=(40, 40, 40))
            # One pixel different: different SHA-256, but the average hash
            # should still consider these near-identical.
            img = Image.new("RGB", (32, 32), color=(40, 40, 40))
            img.putpixel((0, 0), (41, 40, 40))
            img.save(b)
            conn = connect_database(root / "db.sqlite3")
            ingest_image(conn, a, use_ocr=False)
            second = ingest_image(conn, b, use_ocr=False)
            self.assertFalse(second["duplicate"])  # not an exact duplicate
            row = conn.execute(
                "SELECT visual_duplicate_of, visual_duplicate_distance FROM records WHERE id=?",
                (second["id"],),
            ).fetchone()
            self.assertIsNotNone(row["visual_duplicate_of"])
            self.assertEqual(row["visual_duplicate_distance"], 0)
            conn.close()

    def test_visual_duplicate_detected_within_a_single_batch_import(self):
        # ingest_paths() builds one shared PerceptualHashIndex for the
        # whole call; this exercises that the second image in the *same*
        # batch finds the first one through that shared, incrementally
        # updated index (not just via a fresh per-call table scan).
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            tab = root / "Tab01"
            tab.mkdir()
            _make_png(tab / "a.png", fill=(40, 40, 40))
            img = Image.new("RGB", (32, 32), color=(40, 40, 40))
            img.putpixel((0, 0), (41, 40, 40))
            img.save(tab / "b.png")

            conn = connect_database(root / "db.sqlite3")
            results = ingest_paths(conn, [tab], use_ocr=False)
            self.assertEqual(len(results), 2)
            second = results[1]
            self.assertFalse(second["duplicate"])
            row = conn.execute(
                "SELECT visual_duplicate_of FROM records WHERE id=?", (second["id"],)
            ).fetchone()
            self.assertEqual(row["visual_duplicate_of"], results[0]["id"])
            conn.close()

    def test_visibly_different_images_are_not_flagged(self):
        # A uniform solid-color image hashes the same regardless of which
        # color it is (aHash is relative to each image's own average), so
        # use a genuinely different spatial pattern instead: a half-dark/
        # half-light split versus its mirror image.
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            a, b = root / "a.png", root / "b.png"
            img_a = Image.new("RGB", (32, 32), color=(230, 230, 230))
            for x in range(16):
                for y in range(32):
                    img_a.putpixel((x, y), (20, 20, 20))
            img_a.save(a)
            img_b = img_a.transpose(Image.FLIP_LEFT_RIGHT)
            img_b.save(b)
            conn = connect_database(root / "db.sqlite3")
            ingest_image(conn, a, use_ocr=False)
            second = ingest_image(conn, b, use_ocr=False)
            row = conn.execute(
                "SELECT visual_duplicate_of FROM records WHERE id=?", (second["id"],)
            ).fetchone()
            self.assertIsNone(row["visual_duplicate_of"])
            conn.close()

    def test_ocr_disabled_sets_status_without_touching_phash(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            a = root / "a.png"
            _make_png(a)
            conn = connect_database(root / "db.sqlite3")
            result = ingest_image(conn, a, use_ocr=False)
            self.assertEqual(result["ocr_status"], "disabled")
            row = conn.execute("SELECT phash FROM records WHERE id=?", (result["id"],)).fetchone()
            self.assertIsNotNone(row["phash"])
            conn.close()

    @unittest.skipUnless(HAS_OCR, "pytesseract/Tesseract not available")
    def test_ocr_runs_tesseract_exactly_once_per_image(self):
        # Regression test for running recognition twice per image (once
        # for the text, once for confidence): image_to_string must never
        # be called now that confidence and text both come from a single
        # image_to_data() call.
        import pytesseract

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            a = root / "a.png"
            _make_text_png(a, "Rarity: Unique", "Headhunter")
            conn = connect_database(root / "db.sqlite3")
            with mock.patch.object(
                pytesseract, "image_to_string",
                side_effect=AssertionError("image_to_string should not be called"),
            ):
                result = ingest_image(conn, a, use_ocr=True)
            self.assertEqual(result["ocr_status"], "ok")
            conn.close()

    @unittest.skipUnless(HAS_OCR, "pytesseract/Tesseract not available")
    def test_ocr_recognizes_clean_text_with_real_confidence(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            a = root / "a.png"
            _make_text_png(a, "Rarity: Unique", "Headhunter")
            conn = connect_database(root / "db.sqlite3")
            result = ingest_image(conn, a, use_ocr=True)
            self.assertEqual(result["ocr_status"], "ok")
            # Clean, large, high-contrast text should be read with real
            # (not "unknown"/"empty") confidence.
            self.assertIn(result["ocr_confidence"], ("high", "medium", "low"))
            row = conn.execute("SELECT item_text FROM records WHERE id=?", (result["id"],)).fetchone()
            self.assertIn("Rarity", row["item_text"])
            self.assertIn("Headhunter", row["item_text"])
            conn.close()

    @unittest.skipUnless(HAS_OCR, "pytesseract/Tesseract not available")
    def test_ocr_confidence_handles_decimal_scores(self):
        # Some Tesseract builds report confidence as a decimal string
        # ("95.123596"). int() rejects that; float() must accept it so a
        # successful read isn't mislabeled "unknown".
        import pytesseract

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            a = root / "a.png"
            _make_text_png(a, "Rarity: Unique", "Headhunter")
            conn = connect_database(root / "db.sqlite3")
            real_image_to_data = pytesseract.image_to_data

            def fake_image_to_data(*args, **kwargs):
                data = real_image_to_data(*args, **kwargs)
                data["conf"] = [
                    (f"{float(c):.6f}" if float(c) >= 0 else c) for c in data["conf"]
                ]
                return data

            with mock.patch.object(pytesseract, "image_to_data", side_effect=fake_image_to_data):
                result = ingest_image(conn, a, use_ocr=True)
            self.assertEqual(result["ocr_status"], "ok")
            self.assertIn(result["ocr_confidence"], ("high", "medium", "low"))
            conn.close()

    def test_ocr_region_to_box_converts_fractions_to_pixels(self):
        box = ocr_region_to_box((0.25, 0.5, 0.75, 1.0), width=400, height=200)
        self.assertEqual(box, (100, 100, 300, 200))

    @unittest.skipUnless(HAS_OCR, "pytesseract/Tesseract not available")
    def test_ocr_region_excludes_text_outside_the_cropped_area(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            a = root / "a.png"
            _make_two_region_png(
                a, size=(600, 250),
                inside_text="Headhunter", inside_xy=(320, 170),
                outside_text="Rarity: Unique", outside_xy=(10, 10),
            )
            conn = connect_database(root / "db.sqlite3")

            whole_image = ingest_image(conn, a, use_ocr=True)
            whole_text = conn.execute(
                "SELECT item_text FROM records WHERE id=?", (whole_image["id"],)
            ).fetchone()["item_text"]
            self.assertIn("Headhunter", whole_text)
            self.assertIn("Unique", whole_text)

            # A second, byte-identical file (not the same path) so this
            # isn't short-circuited by _insert_record's own-path/sha256
            # dedup and actually re-runs OCR. Region covers only the
            # bottom-right quarter, where "Headhunter" was drawn --
            # "Rarity: Unique" (top-left) must not survive the crop.
            b = root / "b.png"
            shutil.copy(a, b)
            cropped = ingest_image(conn, b, use_ocr=True, ocr_region=(0.5, 0.6, 1.0, 1.0))
            cropped_text = conn.execute(
                "SELECT item_text FROM records WHERE id=?", (cropped["id"],)
            ).fetchone()["item_text"]
            self.assertIn("Headhunter", cropped_text)
            self.assertNotIn("Unique", cropped_text)
            conn.close()

    @unittest.skipUnless(HAS_OCR, "pytesseract/Tesseract not available")
    def test_ingest_paths_forwards_ocr_region_to_every_image(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            tab = root / "Tab01"
            tab.mkdir()
            _make_two_region_png(
                tab / "a.png", size=(600, 250),
                inside_text="Headhunter", inside_xy=(320, 170),
                outside_text="Rarity: Unique", outside_xy=(10, 10),
            )
            conn = connect_database(root / "db.sqlite3")
            results = ingest_paths(conn, [tab], use_ocr=True, ocr_region=(0.5, 0.6, 1.0, 1.0))
            text = conn.execute(
                "SELECT item_text FROM records WHERE id=?", (results[0]["id"],)
            ).fetchone()["item_text"]
            self.assertIn("Headhunter", text)
            self.assertNotIn("Unique", text)
            conn.close()

    @unittest.skipUnless(HAS_OCR, "pytesseract/Tesseract not available")
    def test_preview_ocr_does_not_touch_the_database(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            a = root / "a.png"
            _make_text_png(a, "Headhunter")
            result = preview_ocr(a, region=None)
            self.assertIn("Headhunter", result["text"])
            self.assertEqual(result["status"], "ok")


@unittest.skipUnless(HAS_PIL, "Pillow not installed")
class OcrRegionConfigTests(unittest.TestCase):
    def test_save_then_load_round_trips(self):
        with tempfile.TemporaryDirectory() as tmp:
            conn = connect_database(Path(tmp) / "db.sqlite3")
            self.assertIsNone(load_ocr_region(conn))
            save_ocr_region(conn, left_frac=0.1, top_frac=0.2, right_frac=0.9, bottom_frac=0.8)
            self.assertEqual(load_ocr_region(conn), (0.1, 0.2, 0.9, 0.8))
            conn.close()

    def test_saving_again_replaces_rather_than_duplicates(self):
        with tempfile.TemporaryDirectory() as tmp:
            conn = connect_database(Path(tmp) / "db.sqlite3")
            save_ocr_region(conn, left_frac=0.1, top_frac=0.1, right_frac=0.5, bottom_frac=0.5)
            save_ocr_region(conn, left_frac=0.2, top_frac=0.2, right_frac=0.6, bottom_frac=0.6)
            self.assertEqual(load_ocr_region(conn), (0.2, 0.2, 0.6, 0.6))
            count = conn.execute("SELECT COUNT(*) AS n FROM ocr_region_config").fetchone()["n"]
            self.assertEqual(count, 1)
            conn.close()

    def test_clear_removes_the_saved_region(self):
        with tempfile.TemporaryDirectory() as tmp:
            conn = connect_database(Path(tmp) / "db.sqlite3")
            save_ocr_region(conn, left_frac=0.1, top_frac=0.1, right_frac=0.5, bottom_frac=0.5)
            clear_ocr_region(conn)
            self.assertIsNone(load_ocr_region(conn))
            conn.close()

    def test_invalid_region_is_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            conn = connect_database(Path(tmp) / "db.sqlite3")
            with self.assertRaises(ValueError):
                save_ocr_region(conn, left_frac=0.6, top_frac=0.1, right_frac=0.5, bottom_frac=0.9)
            with self.assertRaises(ValueError):
                save_ocr_region(conn, left_frac=0.1, top_frac=0.9, right_frac=0.5, bottom_frac=0.2)
            with self.assertRaises(ValueError):
                save_ocr_region(conn, left_frac=-0.1, top_frac=0.1, right_frac=0.5, bottom_frac=0.9)
            self.assertIsNone(load_ocr_region(conn))
            conn.close()


class SchemaMigrationTests(unittest.TestCase):
    def test_old_schema_database_is_migrated_in_place(self):
        import sqlite3

        with tempfile.TemporaryDirectory() as tmp:
            db_path = Path(tmp) / "legacy.sqlite3"
            # Recreate the original MVP 0.1 schema (pre-migration), as if a
            # user already had this database on disk before this update.
            old_conn = sqlite3.connect(str(db_path))
            old_conn.execute("""
                CREATE TABLE records (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    imported_at TEXT NOT NULL,
                    kind TEXT NOT NULL,
                    path TEXT NOT NULL,
                    filename TEXT NOT NULL,
                    sha256 TEXT NOT NULL,
                    duplicate_of INTEGER,
                    rarity TEXT,
                    item_name TEXT,
                    base_name TEXT,
                    item_text TEXT,
                    ocr_status TEXT
                )
            """)
            old_conn.execute(
                "INSERT INTO records (imported_at, kind, path, filename, sha256) "
                "VALUES ('2026-01-01T00:00:00', 'item_text', '/tmp/x.txt', 'x.txt', 'abc')"
            )
            old_conn.commit()
            old_conn.close()

            # Opening with the current code must not lose the existing row
            # and must add the new columns.
            conn = connect_database(db_path)
            columns = {row["name"] for row in conn.execute("PRAGMA table_info(records)").fetchall()}
            for expected in ("source_tab", "phash", "visual_duplicate_of", "ocr_confidence",
                              "known_unique_match", "legacy_status"):
                self.assertIn(expected, columns)
            row = conn.execute("SELECT * FROM records WHERE sha256='abc'").fetchone()
            self.assertIsNotNone(row)
            self.assertEqual(row["legacy_status"], "not_evaluated")
            conn.close()


class FindItemDuplicateGroupsTests(unittest.TestCase):
    def test_same_unique_name_twice_is_grouped(self):
        with tempfile.TemporaryDirectory() as tmp:
            conn = connect_database(Path(tmp) / "db.sqlite3")
            ingest_api_item(
                conn, item_text="Rarity: Unique\nHeadhunter\nLeather Belt\n--------\nItem Level: 78",
                record_path="shot1.png", digest="u1",
            )
            ingest_api_item(
                conn, item_text="Rarity: Unique\nHeadhunter\nLeather Belt\n--------\nItem Level: 78",
                record_path="shot2.png", digest="u2",
            )
            groups = find_item_duplicate_groups(conn)
            self.assertEqual(len(groups), 1)
            self.assertEqual(groups[0]["item_name"], "Headhunter")
            self.assertEqual(len(groups[0]["members"]), 2)
            conn.close()

    def test_unique_match_is_case_insensitive(self):
        with tempfile.TemporaryDirectory() as tmp:
            conn = connect_database(Path(tmp) / "db.sqlite3")
            ingest_api_item(
                conn, item_text="Rarity: Unique\nHeadhunter\nLeather Belt\n--------\nItem Level: 78",
                record_path="shot1.png", digest="u1",
            )
            ingest_api_item(
                conn, item_text="Rarity: Unique\nHEADHUNTER\nLeather Belt\n--------\nItem Level: 78",
                record_path="shot2.png", digest="u2",
            )
            groups = find_item_duplicate_groups(conn)
            self.assertEqual(len(groups), 1)
            conn.close()

    def test_different_item_level_is_not_grouped(self):
        # Safe-by-design under-match: different (or missing) item level
        # means "can't confirm it's the same physical item," not "it
        # definitely isn't" -- see the function's own docstring.
        with tempfile.TemporaryDirectory() as tmp:
            conn = connect_database(Path(tmp) / "db.sqlite3")
            ingest_api_item(
                conn, item_text="Rarity: Unique\nHeadhunter\nLeather Belt\n--------\nItem Level: 78",
                record_path="shot1.png", digest="u1",
            )
            ingest_api_item(
                conn, item_text="Rarity: Unique\nHeadhunter\nLeather Belt\n--------\nItem Level: 79",
                record_path="shot2.png", digest="u2",
            )
            self.assertEqual(find_item_duplicate_groups(conn), [])
            conn.close()

    def test_single_occurrence_is_not_a_group(self):
        with tempfile.TemporaryDirectory() as tmp:
            conn = connect_database(Path(tmp) / "db.sqlite3")
            ingest_api_item(
                conn, item_text="Rarity: Unique\nHeadhunter\nLeather Belt\n--------\nItem Level: 78",
                record_path="shot1.png", digest="u1",
            )
            self.assertEqual(find_item_duplicate_groups(conn), [])
            conn.close()

    def test_normal_rarity_items_are_never_grouped(self):
        # Owning many of the same common base is completely normal and
        # must never be reported as a "possible duplicate."
        with tempfile.TemporaryDirectory() as tmp:
            conn = connect_database(Path(tmp) / "db.sqlite3")
            for i in range(5):
                ingest_api_item(
                    conn, item_text="Rarity: Normal\nLeather Belt",
                    record_path=f"shot{i}.png", digest=f"n{i}",
                )
            self.assertEqual(find_item_duplicate_groups(conn), [])
            conn.close()

    def test_rare_items_grouped_by_name_base_and_level(self):
        with tempfile.TemporaryDirectory() as tmp:
            conn = connect_database(Path(tmp) / "db.sqlite3")
            ingest_api_item(
                conn, item_text="Rarity: Rare\nDoom Grip\nCoral Ring\n--------\nItem Level: 50",
                record_path="shot1.png", digest="r1",
            )
            ingest_api_item(
                conn, item_text="Rarity: Rare\nDoom Grip\nCoral Ring\n--------\nItem Level: 50",
                record_path="shot2.png", digest="r2",
            )
            groups = find_item_duplicate_groups(conn)
            self.assertEqual(len(groups), 1)
            self.assertEqual(groups[0]["base_name"], "Coral Ring")
            conn.close()

    def test_records_missing_both_name_and_base_are_never_grouped(self):
        with tempfile.TemporaryDirectory() as tmp:
            conn = connect_database(Path(tmp) / "db.sqlite3")
            conn.execute(
                "INSERT INTO records (imported_at, kind, path, filename, sha256, rarity) "
                "VALUES ('2026-01-01T00:00:00+00:00', 'image', 'a.png', 'a.png', 'x1', 'Unique')"
            )
            conn.execute(
                "INSERT INTO records (imported_at, kind, path, filename, sha256, rarity) "
                "VALUES ('2026-01-01T00:00:00+00:00', 'image', 'b.png', 'b.png', 'x2', 'Unique')"
            )
            conn.commit()
            self.assertEqual(find_item_duplicate_groups(conn), [])
            conn.close()

    def test_members_sorted_oldest_first_and_groups_largest_first(self):
        with tempfile.TemporaryDirectory() as tmp:
            conn = connect_database(Path(tmp) / "db.sqlite3")
            # Two occurrences of one unique, three of another -- the
            # larger group should sort first.
            for digest in ("a1", "a2"):
                ingest_api_item(
                    conn, item_text="Rarity: Unique\nAbyssus\nNightmare Bascinet\n--------\nItem Level: 80",
                    record_path=f"{digest}.png", digest=digest,
                )
            for digest in ("b1", "b2", "b3"):
                ingest_api_item(
                    conn, item_text="Rarity: Unique\nHeadhunter\nLeather Belt\n--------\nItem Level: 78",
                    record_path=f"{digest}.png", digest=digest,
                )
            groups = find_item_duplicate_groups(conn)
            self.assertEqual(groups[0]["item_name"], "Headhunter")
            self.assertEqual(len(groups[0]["members"]), 3)
            ids = [m["id"] for m in groups[0]["members"]]
            self.assertEqual(ids, sorted(ids))  # inserted in order -> oldest (lowest id) first
            conn.close()


class DeleteRecordTests(unittest.TestCase):
    def test_deletes_the_row(self):
        with tempfile.TemporaryDirectory() as tmp:
            conn = connect_database(Path(tmp) / "db.sqlite3")
            result = ingest_api_item(
                conn, item_text="Rarity: Normal\nLeather Belt", record_path="a.png", digest="d1",
            )
            self.assertTrue(delete_record(conn, result["id"]))
            self.assertIsNone(
                conn.execute("SELECT id FROM records WHERE id=?", (result["id"],)).fetchone()
            )
            conn.close()

    def test_unknown_id_returns_false(self):
        with tempfile.TemporaryDirectory() as tmp:
            conn = connect_database(Path(tmp) / "db.sqlite3")
            self.assertFalse(delete_record(conn, 99999))
            conn.close()

    def test_dangling_duplicate_of_pointers_are_cleared(self):
        with tempfile.TemporaryDirectory() as tmp:
            conn = connect_database(Path(tmp) / "db.sqlite3")
            # Same ggg_item_id (digest) under two different paths -- a
            # genuine second row flagged duplicate_of the first, not a
            # same-path resync collapsing into one row (see
            # test_same_item_id_in_a_new_location_flags_possible_duplicate_not_a_resync
            # in ApiItemIngestTests above for that distinction).
            first = ingest_api_item(
                conn, item_text="Rarity: Normal\nLeather Belt",
                record_path="ggg-api://Standard/stash/tab1", digest="d2", ggg_item_id="d2",
            )
            second = ingest_api_item(
                conn, item_text="Rarity: Normal\nLeather Belt",
                record_path="ggg-api://Standard/stash/tab2", digest="d2", ggg_item_id="d2",
            )
            self.assertTrue(delete_record(conn, first["id"]))
            row = conn.execute(
                "SELECT duplicate_of FROM records WHERE id=?", (second["id"],),
            ).fetchone()
            self.assertIsNone(row["duplicate_of"])
            conn.close()

    def test_missing_detected_icons_table_does_not_raise(self):
        # A database that never used the icon-recognition feature has no
        # detected_icons table at all -- deleting a record must not blow
        # up just because that optional feature was never touched.
        with tempfile.TemporaryDirectory() as tmp:
            conn = connect_database(Path(tmp) / "db.sqlite3")
            tables = {row["name"] for row in conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table'"
            ).fetchall()}
            self.assertNotIn("detected_icons", tables)
            result = ingest_api_item(conn, item_text="Rarity: Normal\nLeather Belt", record_path="a.png", digest="d3")
            self.assertTrue(delete_record(conn, result["id"]))
            conn.close()


if __name__ == "__main__":
    unittest.main()
