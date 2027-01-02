import tempfile
import unittest
from pathlib import Path

from core import connect_database
import ggg_sync


def _repoe_fetch(url: str) -> dict:
    if "item_classes" in url:
        return {"StackableCurrency": {"name": "Stackable Currency"}}
    if "base_items" in url:
        return {
            "Metadata/Currency/ChaosOrb": {
                "domain": "item", "item_class": "StackableCurrency", "name": "Chaos Orb",
                "release_state": "released", "tags": ["currency", "default"],
            },
        }
    raise AssertionError(f"unexpected RePoE fetch: {url}")


class FetchEndpointUrlTests(unittest.TestCase):
    """Confirms the exact endpoint paths match GGG's documented reference."""

    def test_stash_tab_list_url_and_unwrap(self):
        calls = []

        def fetch(url, *, access_token, user_agent):
            calls.append((url, access_token, user_agent))
            return {"stashes": [{"id": "t1"}]}

        result = ggg_sync.fetch_stash_tab_list(
            "Standard", access_token="tok", user_agent="ua", fetch_fn=fetch,
        )
        self.assertEqual(result, [{"id": "t1"}])
        self.assertEqual(calls[0][0], "https://api.pathofexile.com/stash/Standard")
        self.assertEqual(calls[0][1], "tok")
        self.assertEqual(calls[0][2], "ua")

    def test_stash_tab_list_with_realm(self):
        def fetch(url, *, access_token, user_agent):
            return {"stashes": []}

        # just confirm no exception and that realm is inserted into the path
        captured = {}

        def fetch2(url, *, access_token, user_agent):
            captured["url"] = url
            return {"stashes": []}

        ggg_sync.fetch_stash_tab_list("Standard", access_token="t", user_agent="u", realm="xbox", fetch_fn=fetch2)
        self.assertEqual(captured["url"], "https://api.pathofexile.com/stash/xbox/Standard")

    def test_get_one_stash_tab_url_and_unwrap(self):
        captured = {}

        def fetch(url, *, access_token, user_agent):
            captured["url"] = url
            return {"stash": {"id": "t1", "items": []}}

        result = ggg_sync.fetch_stash_tab(
            "Standard", "t1", access_token="tok", user_agent="ua", fetch_fn=fetch,
        )
        self.assertEqual(captured["url"], "https://api.pathofexile.com/stash/Standard/t1")
        self.assertEqual(result, {"id": "t1", "items": []})

    def test_get_one_stash_tab_with_substash(self):
        captured = {}

        def fetch(url, *, access_token, user_agent):
            captured["url"] = url
            return {"stash": {}}

        ggg_sync.fetch_stash_tab(
            "Standard", "t1", substash_id="sub1", access_token="tok", user_agent="ua", fetch_fn=fetch,
        )
        self.assertEqual(captured["url"], "https://api.pathofexile.com/stash/Standard/t1/sub1")

    def test_characters_list_url_and_unwrap(self):
        captured = {}

        def fetch(url, *, access_token, user_agent):
            captured["url"] = url
            return {"characters": [{"name": "Xyz"}]}

        result = ggg_sync.fetch_characters(access_token="tok", user_agent="ua", fetch_fn=fetch)
        self.assertEqual(captured["url"], "https://api.pathofexile.com/character")
        self.assertEqual(result, [{"name": "Xyz"}])

    def test_one_character_url_and_unwrap(self):
        captured = {}

        def fetch(url, *, access_token, user_agent):
            captured["url"] = url
            return {"character": {"name": "Xyz", "equipment": []}}

        result = ggg_sync.fetch_character("Xyz", access_token="tok", user_agent="ua", fetch_fn=fetch)
        self.assertEqual(captured["url"], "https://api.pathofexile.com/character/Xyz")
        self.assertEqual(result["name"], "Xyz")


class IterTabItemsTests(unittest.TestCase):
    def test_flat_tab_yields_its_own_items(self):
        tab = {"name": "Tab1", "items": [{"id": "a"}, {"id": "b"}]}
        results = list(ggg_sync._iter_tab_items(tab, path_prefix=[]))
        self.assertEqual([item["id"] for item, _ in results], ["a", "b"])
        self.assertEqual(results[0][1], "Tab1")

    def test_nested_folder_children_are_walked_recursively(self):
        tab = {
            "name": "Folder1",
            "items": [],
            "children": [
                {"name": "Sub1", "items": [{"id": "x"}]},
                {"name": "Sub2", "items": [{"id": "y"}], "children": [
                    {"name": "SubSub", "items": [{"id": "z"}]},
                ]},
            ],
        }
        results = list(ggg_sync._iter_tab_items(tab, path_prefix=[]))
        by_id = {item["id"]: label for item, label in results}
        self.assertEqual(by_id["x"], "Folder1 / Sub1")
        self.assertEqual(by_id["y"], "Folder1 / Sub2")
        self.assertEqual(by_id["z"], "Folder1 / Sub2 / SubSub")


class SyncStashTests(unittest.TestCase):
    def test_only_top_level_tabs_are_fetched_individually(self):
        """Entries with a 'parent' are sub-tabs already reachable through their
        parent's own fetch -- fetching them again separately would double-count."""
        with tempfile.TemporaryDirectory() as tmp:
            conn = connect_database(Path(tmp) / "db.sqlite3")
            list_calls = []
            tab_fetch_calls = []

            def fetch(url, *, access_token, user_agent):
                if url.endswith("/Standard"):
                    list_calls.append(url)
                    return {"stashes": [
                        {"id": "top1", "name": "Top"},
                        {"id": "child1", "name": "Child", "parent": "top1"},
                    ]}
                tab_fetch_calls.append(url)
                return {"stash": {"id": "top1", "name": "Top", "items": []}}

            result = ggg_sync.sync_stash(
                conn, league="Standard", access_token="tok", user_agent="ua", fetch_fn=fetch,
            )
            self.assertEqual(result["tabs_processed"], 1)
            self.assertEqual(len(tab_fetch_calls), 1)
            conn.close()

    def test_items_are_ingested_with_stash_source_label(self):
        with tempfile.TemporaryDirectory() as tmp:
            conn = connect_database(Path(tmp) / "db.sqlite3")

            def fetch(url, *, access_token, user_agent):
                if url.endswith("/Standard"):
                    return {"stashes": [{"id": "top1", "name": "Currency Tab"}]}
                return {"stash": {
                    "id": "top1", "name": "Currency Tab",
                    "items": [{"id": "a" * 64, "typeLine": "Chaos Orb", "baseType": "Chaos Orb", "frameType": 5}],
                }}

            result = ggg_sync.sync_stash(
                conn, league="Standard", access_token="tok", user_agent="ua",
                fetch_fn=fetch, repoe_fetch_fn=_repoe_fetch,
            )
            self.assertEqual(result["inserted"], 1)
            self.assertEqual(result["already_known"], 0)
            row = conn.execute("SELECT source_tab, rarity, league, ggg_item_id FROM records").fetchone()
            self.assertEqual(row["source_tab"], "Stash: Currency Tab")
            self.assertEqual(row["rarity"], "Currency")
            self.assertEqual(row["league"], "Standard")
            self.assertEqual(row["ggg_item_id"], "a" * 64)
            conn.close()

    def test_resyncing_is_recognised_as_already_known(self):
        with tempfile.TemporaryDirectory() as tmp:
            conn = connect_database(Path(tmp) / "db.sqlite3")

            def fetch(url, *, access_token, user_agent):
                if url.endswith("/Standard"):
                    return {"stashes": [{"id": "top1", "name": "Tab"}]}
                return {"stash": {
                    "id": "top1", "name": "Tab",
                    "items": [{"id": "b" * 64, "typeLine": "Chaos Orb", "baseType": "Chaos Orb", "frameType": 5}],
                }}

            ggg_sync.sync_stash(conn, league="Standard", access_token="t", user_agent="u", fetch_fn=fetch, repoe_fetch_fn=_repoe_fetch)
            second = ggg_sync.sync_stash(conn, league="Standard", access_token="t", user_agent="u", fetch_fn=fetch, repoe_fetch_fn=_repoe_fetch)
            self.assertEqual(second["inserted"], 0)
            self.assertEqual(second["already_known"], 1)
            self.assertEqual(conn.execute("SELECT COUNT(*) FROM records").fetchone()[0], 1)
            conn.close()

    def test_one_failed_tab_is_recorded_but_others_still_sync(self):
        with tempfile.TemporaryDirectory() as tmp:
            conn = connect_database(Path(tmp) / "db.sqlite3")

            def fetch(url, *, access_token, user_agent):
                if url.endswith("/Standard"):
                    return {"stashes": [{"id": "bad", "name": "Broken"}, {"id": "good", "name": "Fine"}]}
                if "/bad" in url:
                    raise RuntimeError("503 Service Unavailable")
                return {"stash": {
                    "id": "good", "name": "Fine",
                    "items": [{"id": "c" * 64, "typeLine": "Chaos Orb", "baseType": "Chaos Orb", "frameType": 5}],
                }}

            result = ggg_sync.sync_stash(conn, league="Standard", access_token="t", user_agent="u", fetch_fn=fetch, repoe_fetch_fn=_repoe_fetch)
            self.assertEqual(result["tabs_processed"], 2)
            self.assertEqual(result["inserted"], 1)
            self.assertEqual(len(result["errors"]), 1)
            self.assertIn("Broken", result["errors"][0])
            conn.close()

    def test_progress_callback_is_invoked_per_tab(self):
        with tempfile.TemporaryDirectory() as tmp:
            conn = connect_database(Path(tmp) / "db.sqlite3")
            progress_calls = []

            def fetch(url, *, access_token, user_agent):
                if url.endswith("/Standard"):
                    return {"stashes": [{"id": "t1", "name": "A"}, {"id": "t2", "name": "B"}]}
                return {"stash": {"id": "x", "items": []}}

            ggg_sync.sync_stash(
                conn, league="Standard", access_token="t", user_agent="u", fetch_fn=fetch,
                progress_cb=lambda done, total, label: progress_calls.append((done, total, label)),
            )
            self.assertEqual(progress_calls, [(1, 2, "A"), (2, 2, "B")])
            conn.close()


class SyncCharactersTests(unittest.TestCase):
    def test_lists_characters_when_none_given_and_walks_all_item_slots(self):
        with tempfile.TemporaryDirectory() as tmp:
            conn = connect_database(Path(tmp) / "db.sqlite3")

            def fetch(url, *, access_token, user_agent):
                if url.endswith("/character"):
                    return {"characters": [{"name": "Hero"}]}
                return {"character": {
                    "name": "Hero", "league": "Standard",
                    "equipment": [{"id": "d" * 64, "typeLine": "Chaos Orb", "baseType": "Chaos Orb", "frameType": 5}],
                    "inventory": [{"id": "e" * 64, "typeLine": "Chaos Orb", "baseType": "Chaos Orb", "frameType": 5}],
                    "rucksack": [],
                    "jewels": [],
                }}

            result = ggg_sync.sync_characters(conn, access_token="t", user_agent="u", fetch_fn=fetch, repoe_fetch_fn=_repoe_fetch)
            self.assertEqual(result["characters_processed"], 1)
            self.assertEqual(result["inserted"], 2)
            rows = conn.execute("SELECT source_tab FROM records ORDER BY id").fetchall()
            self.assertEqual(rows[0]["source_tab"], "Personagem: Hero (equipment)")
            self.assertEqual(rows[1]["source_tab"], "Personagem: Hero (inventory)")
            conn.close()

    def test_explicit_character_names_skips_the_listing_call(self):
        with tempfile.TemporaryDirectory() as tmp:
            conn = connect_database(Path(tmp) / "db.sqlite3")
            calls = []

            def fetch(url, *, access_token, user_agent):
                calls.append(url)
                if url.endswith("/character"):
                    raise AssertionError("should not list when names are given explicitly")
                return {"character": {"name": "Hero", "equipment": [], "inventory": [], "rucksack": [], "jewels": []}}

            ggg_sync.sync_characters(
                conn, access_token="t", user_agent="u", fetch_fn=fetch, character_names=["Hero"],
            )
            self.assertEqual(calls, ["https://api.pathofexile.com/character/Hero"])
            conn.close()

    def test_one_failed_character_is_recorded_but_others_still_sync(self):
        with tempfile.TemporaryDirectory() as tmp:
            conn = connect_database(Path(tmp) / "db.sqlite3")

            def fetch(url, *, access_token, user_agent):
                if "/Broken" in url:
                    raise RuntimeError("not found")
                return {"character": {"name": "Fine", "equipment": [], "inventory": [], "rucksack": [], "jewels": []}}

            result = ggg_sync.sync_characters(
                conn, access_token="t", user_agent="u", fetch_fn=fetch,
                character_names=["Broken", "Fine"],
            )
            self.assertEqual(result["characters_processed"], 2)
            self.assertEqual(len(result["errors"]), 1)
            self.assertIn("Broken", result["errors"][0])
            conn.close()


if __name__ == "__main__":
    unittest.main()
