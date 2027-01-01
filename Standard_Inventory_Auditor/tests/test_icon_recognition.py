import random
import tempfile
import unittest
from pathlib import Path

from core import connect_database

try:
    from PIL import Image, ImageDraw
    HAS_PIL = True
except ImportError:
    HAS_PIL = False

if HAS_PIL:
    import icon_recognition as ir


CELL = 48


def _make_grid_image(path: Path, rows: int, cols: int, patterns: dict[tuple[int, int], int]):
    """Build a synthetic "stash screenshot": a rows x cols grid where each
    cell is filled with a shape whose width is proportional to its
    pattern id (0..9), so different ids hash differently (a plain solid
    fill would hash identically regardless of color -- aHash is relative
    to each crop's own mean brightness) and identical ids hash the same.
    Cells with no entry in ``patterns`` are left blank (pattern 0).
    """
    width, height = cols * CELL, rows * CELL
    image = Image.new("RGB", (width, height), color=(20, 20, 20))
    draw = ImageDraw.Draw(image)
    for row in range(rows):
        for col in range(cols):
            pattern_id = patterns.get((row, col), 0)
            x0, y0 = col * CELL, row * CELL
            bar_width = int(CELL * (pattern_id + 1) / 11)
            draw.rectangle([x0, y0, x0 + bar_width, y0 + CELL - 1], fill=(220, 220, 220))
    image.save(path)


@unittest.skipUnless(HAS_PIL, "Pillow not available")
class SplitGridTests(unittest.TestCase):
    def test_splits_into_the_requested_number_of_cells(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "tab.png"
            _make_grid_image(path, rows=3, cols=4, patterns={})
            with Image.open(path) as image:
                cells = ir.split_grid(image, rows=3, cols=4)
            self.assertEqual(len(cells), 12)
            positions = {(c.grid_row, c.grid_col) for c in cells}
            self.assertEqual(positions, {(r, c) for r in range(3) for c in range(4)})

    def test_different_patterns_hash_differently_and_same_pattern_hashes_the_same(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "tab.png"
            # (0,0) and (1,1) share pattern 7 -- simulates the same item
            # appearing twice; (0,1) is a visibly different pattern.
            _make_grid_image(path, rows=2, cols=2, patterns={(0, 0): 7, (1, 1): 7, (0, 1): 2})
            with Image.open(path) as image:
                cells = ir.split_grid(image, rows=2, cols=2)
            by_pos = {(c.grid_row, c.grid_col): c.phash for c in cells}
            self.assertEqual(by_pos[(0, 0)], by_pos[(1, 1)])
            self.assertNotEqual(by_pos[(0, 0)], by_pos[(0, 1)])


@unittest.skipUnless(HAS_PIL, "Pillow not available")
class CatalogAndDetectionTests(unittest.TestCase):
    def test_labeled_icon_is_recognized_in_a_different_screenshot(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            conn = connect_database(root / "db.sqlite3")

            reference = root / "reference.png"
            _make_grid_image(reference, rows=1, cols=1, patterns={(0, 0): 5})
            with Image.open(reference) as image:
                [cell] = ir.split_grid(image, rows=1, cols=1)
            catalog_id = ir.add_catalog_entry(
                conn, phash=cell.phash, item_name="Headhunter", base_name="Leather Belt", rarity="Unique",
            )

            tab = root / "tab.png"
            _make_grid_image(tab, rows=2, cols=2, patterns={(0, 0): 5, (1, 1): 9})
            cursor = conn.execute(
                "INSERT INTO records (imported_at, kind, path, filename, sha256) VALUES (datetime('now'), 'image', ?, ?, ?)",
                (str(tab), tab.name, "deadbeef"),
            )
            conn.commit()
            record_id = cursor.lastrowid

            index = ir.build_icon_catalog_index(conn)
            results = ir.detect_icons_in_image(
                conn, record_id=record_id, image_path=tab, rows=2, cols=2, catalog_index=index,
            )

            by_pos = {(r["grid_row"], r["grid_col"]): r for r in results}
            self.assertEqual(by_pos[(0, 0)]["matched_catalog_id"], catalog_id)
            self.assertEqual(by_pos[(0, 0)]["match_distance"], 0)
            self.assertIsNone(by_pos[(1, 1)]["matched_catalog_id"])

            stored = conn.execute(
                "SELECT grid_row, grid_col, matched_catalog_id FROM detected_icons WHERE record_id=?", (record_id,)
            ).fetchall()
            self.assertEqual(len(stored), 4)
            conn.close()

    def test_unmatched_icons_helper_lists_only_unlabeled_cells(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            conn = connect_database(root / "db.sqlite3")
            tab = root / "tab.png"
            _make_grid_image(tab, rows=1, cols=2, patterns={(0, 0): 3, (0, 1): 8})
            cursor = conn.execute(
                "INSERT INTO records (imported_at, kind, path, filename, sha256) VALUES (datetime('now'), 'image', ?, ?, ?)",
                (str(tab), tab.name, "cafef00d"),
            )
            conn.commit()
            record_id = cursor.lastrowid

            ir.detect_icons_in_image(conn, record_id=record_id, image_path=tab, rows=1, cols=2, catalog_index=None)
            unmatched = ir.unmatched_icons_for_record(conn, record_id)
            self.assertEqual(len(unmatched), 2)
            conn.close()

    def test_rerunning_detection_replaces_rather_than_duplicates(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            conn = connect_database(root / "db.sqlite3")
            tab = root / "tab.png"
            _make_grid_image(tab, rows=1, cols=2, patterns={(0, 0): 3, (0, 1): 8})
            cursor = conn.execute(
                "INSERT INTO records (imported_at, kind, path, filename, sha256) VALUES (datetime('now'), 'image', ?, ?, ?)",
                (str(tab), tab.name, "0ff1ce"),
            )
            conn.commit()
            record_id = cursor.lastrowid

            ir.detect_icons_in_image(conn, record_id=record_id, image_path=tab, rows=1, cols=2)
            ir.detect_icons_in_image(conn, record_id=record_id, image_path=tab, rows=1, cols=2)
            count = conn.execute(
                "SELECT COUNT(*) AS n FROM detected_icons WHERE record_id=?", (record_id,)
            ).fetchone()["n"]
            self.assertEqual(count, 2)
            conn.close()

    def test_crop_cell_returns_the_expected_region_size(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "tab.png"
            _make_grid_image(path, rows=2, cols=3, patterns={})
            crop = ir.crop_cell(path, rows=2, cols=3, grid_row=0, grid_col=0, inset_ratio=0.0)
            self.assertEqual(crop.size, (CELL, CELL))

    def test_ensure_icon_tables_is_idempotent(self):
        with tempfile.TemporaryDirectory() as tmp:
            conn = connect_database(Path(tmp) / "db.sqlite3")
            ir.ensure_icon_tables(conn)
            ir.ensure_icon_tables(conn)  # must not raise
            conn.close()

    def test_split_grid_honours_explicit_bounds_on_a_larger_image(self):
        # bounds lets split_grid treat only a sub-region of a bigger image
        # as the grid -- the other behaviour detect_stash_panel_bounds
        # exists to locate automatically, but also usable with a manual
        # selection.
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "tab.png"
            _make_grid_image(path, rows=2, cols=2, patterns={(0, 0): 5})
            with Image.open(path) as grid_only:
                reference_cells = ir.split_grid(grid_only, rows=2, cols=2)

            canvas = Image.new("RGB", (2 * CELL + 40, 2 * CELL + 40), color=(0, 0, 0))
            with Image.open(path) as grid_image:
                canvas.paste(grid_image, (20, 20))
            bounded_cells = ir.split_grid(canvas, rows=2, cols=2, bounds=(20, 20, 20 + 2 * CELL, 20 + 2 * CELL))

            ref_by_pos = {(c.grid_row, c.grid_col): c.phash for c in reference_cells}
            bounded_by_pos = {(c.grid_row, c.grid_col): c.phash for c in bounded_cells}
            self.assertEqual(ref_by_pos, bounded_by_pos)

    def test_crop_cell_honours_explicit_bounds(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "tab.png"
            _make_grid_image(path, rows=2, cols=2, patterns={})
            canvas = Image.new("RGB", (2 * CELL + 40, 2 * CELL + 40), color=(0, 0, 0))
            with Image.open(path) as grid_image:
                canvas.paste(grid_image, (20, 20))
            canvas_path = Path(tmp) / "canvas.png"
            canvas.save(canvas_path)
            crop = ir.crop_cell(
                canvas_path, rows=2, cols=2, grid_row=0, grid_col=0,
                inset_ratio=0.0, bounds=(20, 20, 20 + 2 * CELL, 20 + 2 * CELL),
            )
            self.assertEqual(crop.size, (CELL, CELL))


def _make_panel_screenshot(path, *, canvas_size, panel_left, panel_top, rows, cols, cell_size, line_width=2):
    """Build a synthetic "full screenshot": a noisy, non-periodic background
    (standing in for the game world/other UI chrome) with an embedded
    panel at a known position, ruled into ``rows`` x ``cols`` cells by
    thin gridlines over a darker fill -- the one structural property
    ``detect_stash_panel_bounds`` actually relies on (a periodic grid of
    borders), without using any real game assets.
    """
    width, height = canvas_size
    image = Image.new("RGB", (width, height), color=(40, 90, 60))
    draw = ImageDraw.Draw(image)
    rng = random.Random(1234)
    for _ in range(400):
        x, y = rng.randrange(width), rng.randrange(height)
        draw.point((x, y), fill=(rng.randrange(256), rng.randrange(256), rng.randrange(256)))

    panel_w, panel_h = cols * cell_size, rows * cell_size
    draw.rectangle(
        [panel_left, panel_top, panel_left + panel_w - 1, panel_top + panel_h - 1], fill=(25, 22, 18),
    )
    for r in range(rows + 1):
        y = panel_top + r * cell_size
        draw.line([(panel_left, y), (panel_left + panel_w - 1, y)], fill=(200, 200, 190), width=line_width)
    for c in range(cols + 1):
        x = panel_left + c * cell_size
        draw.line([(x, panel_top), (x, panel_top + panel_h - 1)], fill=(200, 200, 190), width=line_width)
    image.save(path)


@unittest.skipUnless(HAS_PIL, "Pillow not available")
class EstimateGridPeriodTests(unittest.TestCase):
    def test_recovers_known_period_from_a_clean_comb_profile(self):
        period = 12
        profile = [10.0 if x % period == 0 else 0.0 for x in range(200)]
        found_period, score = ir.estimate_grid_period(profile, min_period=3, max_period=40)
        self.assertEqual(found_period, period)
        self.assertGreater(score, 0.5)

    def test_flat_profile_has_no_period(self):
        found_period, score = ir.estimate_grid_period([5.0] * 100, min_period=3, max_period=40)
        self.assertIsNone(found_period)
        self.assertEqual(score, 0.0)

    def test_random_noise_scores_far_lower_than_a_clean_comb(self):
        rng = random.Random(42)
        noise_profile = [rng.random() for _ in range(200)]
        _, noise_score = ir.estimate_grid_period(noise_profile, min_period=3, max_period=40)
        comb_profile = [10.0 if x % 12 == 0 else 0.0 for x in range(200)]
        _, comb_score = ir.estimate_grid_period(comb_profile, min_period=3, max_period=40)
        self.assertLess(noise_score, comb_score)
        self.assertLess(noise_score, ir._MIN_PERIOD_SCORE)

    def test_empty_profile_is_handled_without_raising(self):
        found_period, score = ir.estimate_grid_period([], min_period=3, max_period=40)
        self.assertIsNone(found_period)
        self.assertEqual(score, 0.0)


@unittest.skipUnless(HAS_PIL, "Pillow not available")
class EstimateGridOffsetTests(unittest.TestCase):
    def test_recovers_known_offset(self):
        period, offset, count, n = 10, 4, 15, 200
        profile = [0.0] * n
        for k in range(count + 1):
            pos = offset + k * period
            if pos < n:
                profile[pos] = 1.0
        found_offset, score = ir.estimate_grid_offset(profile, period=period, count=count)
        self.assertEqual(found_offset, offset)
        self.assertAlmostEqual(score, 1.0)

    def test_zero_period_is_handled_without_raising(self):
        found_offset, score = ir.estimate_grid_offset([1.0, 2.0, 3.0], period=0, count=3)
        self.assertEqual(found_offset, 0)
        self.assertEqual(score, 0.0)


@unittest.skipUnless(HAS_PIL, "Pillow not available")
class DetectStashPanelBoundsTests(unittest.TestCase):
    def test_detects_panel_bounds_in_a_larger_screenshot(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "screenshot.png"
            rows, cols, cell = 12, 12, 30
            left, top = 100, 60
            _make_panel_screenshot(
                path, canvas_size=(960, 540), panel_left=left, panel_top=top,
                rows=rows, cols=cols, cell_size=cell,
            )
            with Image.open(path) as image:
                result = ir.detect_stash_panel_bounds(image, rows=rows, cols=cols)

            self.assertTrue(result["confident"], result)
            b_left, b_top, b_right, b_bottom = result["bounds"]
            self.assertLess(abs(b_left - left), 8)
            self.assertLess(abs(b_top - top), 8)
            self.assertLess(abs(b_right - (left + cols * cell)), 8)
            self.assertLess(abs(b_bottom - (top + rows * cell)), 8)

    def test_quad_tab_layout_is_also_detected(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "screenshot.png"
            rows, cols, cell = 24, 24, 16
            left, top = 50, 40
            _make_panel_screenshot(
                path, canvas_size=(960, 540), panel_left=left, panel_top=top,
                rows=rows, cols=cols, cell_size=cell, line_width=1,
            )
            with Image.open(path) as image:
                result = ir.detect_stash_panel_bounds(image, rows=rows, cols=cols)

            self.assertTrue(result["confident"], result)
            b_left, b_top, b_right, b_bottom = result["bounds"]
            self.assertLess(abs(b_left - left), 10)
            self.assertLess(abs(b_top - top), 10)
            self.assertLess(abs(b_right - (left + cols * cell)), 10)
            self.assertLess(abs(b_bottom - (top + rows * cell)), 10)

    def test_unstructured_screenshot_is_reported_as_not_confident(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "screenshot.png"
            rng = random.Random(7)
            image = Image.new("RGB", (640, 480), color=(30, 30, 30))
            draw = ImageDraw.Draw(image)
            for _ in range(2000):
                x, y = rng.randrange(640), rng.randrange(480)
                draw.point((x, y), fill=(rng.randrange(256), rng.randrange(256), rng.randrange(256)))
            image.save(path)

            with Image.open(path) as loaded:
                result = ir.detect_stash_panel_bounds(loaded, rows=12, cols=12)
            self.assertFalse(result["confident"])

    def test_detected_bounds_can_be_fed_straight_into_detect_icons_in_image(self):
        # The whole point of auto-detection is to skip the manual-crop
        # step -- confirm the result plugs directly into the existing
        # detection entry point via ``bounds=``.
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            conn = connect_database(root / "db.sqlite3")
            path = root / "screenshot.png"
            rows, cols, cell = 2, 2, 60
            left, top = 70, 50
            _make_panel_screenshot(
                path, canvas_size=(400, 300), panel_left=left, panel_top=top,
                rows=rows, cols=cols, cell_size=cell,
            )
            cursor = conn.execute(
                "INSERT INTO records (imported_at, kind, path, filename, sha256) VALUES (datetime('now'), 'image', ?, ?, ?)",
                (str(path), path.name, "decafbad"),
            )
            conn.commit()
            record_id = cursor.lastrowid

            with Image.open(path) as image:
                result = ir.detect_stash_panel_bounds(image, rows=rows, cols=cols)
            self.assertTrue(result["confident"], result)

            results = ir.detect_icons_in_image(
                conn, record_id=record_id, image_path=path, rows=rows, cols=cols, bounds=result["bounds"],
            )
            self.assertEqual(len(results), rows * cols)
            conn.close()


if __name__ == "__main__":
    unittest.main()
