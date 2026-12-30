import tempfile
import unittest
from pathlib import Path

from core import connect_database, export_csv, ingest_image, ingest_text_file, parse_item_text, sha256_file


class CoreTests(unittest.TestCase):
    def test_parse_item_text(self):
        parsed = parse_item_text("Rarity: Unique\nHeadhunter\nLeather Belt\n--------\nItem Level: 40")
        self.assertEqual(parsed["rarity"], "Unique")
        self.assertEqual(parsed["item_name"], "Headhunter")
        self.assertEqual(parsed["base_name"], "Leather Belt")

    def test_hash_is_stable(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "sample.txt"
            path.write_text("hello", encoding="utf-8")
            self.assertEqual(sha256_file(path), sha256_file(path))

    def test_text_import_and_duplicate_detection(self):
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

    def test_csv_export(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / "item.txt"
            source.write_text("Rarity: Rare\nTest Item\nTwo-Stone Ring", encoding="utf-8")
            conn = connect_database(root / "db.sqlite3")
            ingest_text_file(conn, source)
            output = root / "out.csv"
            self.assertEqual(export_csv(conn, output), 1)
            self.assertIn("Test Item", output.read_text(encoding="utf-8-sig"))
            conn.close()


if __name__ == "__main__":
    unittest.main()
