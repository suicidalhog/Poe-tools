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


if __name__ == "__main__":
    unittest.main()
