import tempfile
import unittest
from pathlib import Path

from core import connect_database
import price_lookup as pl


CURRENCY_PAYLOAD = {
    "lines": [
        {"currencyTypeName": "Chaos Orb", "chaosEquivalent": 1.0},
        {"currencyTypeName": "Divine Orb", "chaosEquivalent": 150.0},
    ],
    "currencyDetails": [],
}

UNIQUE_WEAPON_PAYLOAD = {
    "lines": [
        {
            "name": "Headhunter", "baseType": "Leather Belt", "chaosValue": 15000.0,
            "divineValue": 100.0, "exaltedValue": 2000, "variant": None, "links": None,
            "listingCount": 50,
        },
    ],
}

# Two entries sharing a name (different variants) -- exercises the
# "most commonly traded variant" tie-break.
MULTI_VARIANT_PAYLOAD = {
    "lines": [
        {
            "name": "Headhunter", "baseType": "Leather Belt", "chaosValue": 15000.0,
            "divineValue": 100.0, "exaltedValue": 2000, "variant": "6 Mods", "links": None,
            "listingCount": 3,
        },
        {
            "name": "Headhunter", "baseType": "Leather Belt", "chaosValue": 14000.0,
            "divineValue": 93.0, "exaltedValue": 1800, "variant": None, "links": None,
            "listingCount": 50,
        },
    ],
}


def _fake_fetch_factory(payload_by_url_fragment: dict[str, dict], calls: list):
    def fetch(url: str) -> dict:
        calls.append(url)
        for fragment, payload in payload_by_url_fragment.items():
            if fragment in url:
                return payload
        raise AssertionError(f"unexpected URL in test: {url}")
    return fetch


class ClassifySourceAndTypeTests(unittest.TestCase):
    def test_currency_by_item_class(self):
        self.assertEqual(pl.classify_source_and_type("Currency", "Stackable Currency"), ("currency", "Currency"))

    def test_currency_by_rarity_fallback(self):
        self.assertEqual(pl.classify_source_and_type("Currency", "Some Unrecognized Class"), ("currency", "Currency"))

    def test_fragment(self):
        self.assertEqual(pl.classify_source_and_type("Normal", "Map Fragments"), ("currency", "Fragment"))

    def test_unique_weapon(self):
        self.assertEqual(pl.classify_source_and_type("Unique", "Bows"), ("item", "UniqueWeapon"))

    def test_weapon_class_without_unique_rarity_is_unmapped(self):
        # A Rare bow isn't priced by poe.ninja's catalog overview at all.
        self.assertIsNone(pl.classify_source_and_type("Rare", "Bows"))

    def test_map_any_rarity(self):
        self.assertEqual(pl.classify_source_and_type("Normal", "Maps"), ("item", "Map"))
        self.assertEqual(pl.classify_source_and_type("Unique", "Maps"), ("item", "UniqueMap"))

    def test_gem_not_rarity_gated(self):
        self.assertEqual(pl.classify_source_and_type("Gem", "Active Skill Gems"), ("item", "SkillGem"))

    def test_unrecognized_item_class_is_unmapped(self):
        self.assertIsNone(pl.classify_source_and_type("Rare", "Some Totally Unknown Class"))


class SuggestPriceTests(unittest.TestCase):
    def test_no_item_name(self):
        with tempfile.TemporaryDirectory() as tmp:
            conn = connect_database(Path(tmp) / "db.sqlite3")
            result = pl.suggest_price(conn, rarity="Unique", item_name=None, item_class="Bows")
            self.assertEqual(result["status"], "sem_nome")
            conn.close()

    def test_unmapped_type(self):
        with tempfile.TemporaryDirectory() as tmp:
            conn = connect_database(Path(tmp) / "db.sqlite3")
            result = pl.suggest_price(conn, rarity="Rare", item_name="Doom Cry", item_class="Gloves")
            self.assertEqual(result["status"], "tipo_nao_mapeado")
            conn.close()

    def test_currency_match(self):
        with tempfile.TemporaryDirectory() as tmp:
            conn = connect_database(Path(tmp) / "db.sqlite3")
            calls: list[str] = []
            fetch = _fake_fetch_factory({"currency/overview": CURRENCY_PAYLOAD}, calls)
            result = pl.suggest_price(
                conn, rarity="Currency", item_name="Divine Orb", item_class="Stackable Currency", fetch_fn=fetch,
            )
            self.assertEqual(result["status"], "ok")
            self.assertEqual(result["chaos_value"], 150.0)
            self.assertEqual(len(calls), 1)
            conn.close()

    def test_item_match(self):
        with tempfile.TemporaryDirectory() as tmp:
            conn = connect_database(Path(tmp) / "db.sqlite3")
            calls: list[str] = []
            fetch = _fake_fetch_factory({"item/overview": UNIQUE_WEAPON_PAYLOAD}, calls)
            result = pl.suggest_price(conn, rarity="Unique", item_name="Headhunter", item_class="Bows", fetch_fn=fetch)
            self.assertEqual(result["status"], "ok")
            self.assertEqual(result["chaos_value"], 15000.0)
            self.assertEqual(result["divine_value"], 100.0)
            conn.close()

    def test_not_found(self):
        with tempfile.TemporaryDirectory() as tmp:
            conn = connect_database(Path(tmp) / "db.sqlite3")
            calls: list[str] = []
            fetch = _fake_fetch_factory({"item/overview": UNIQUE_WEAPON_PAYLOAD}, calls)
            result = pl.suggest_price(
                conn, rarity="Unique", item_name="Not A Real Unique", item_class="Bows", fetch_fn=fetch,
            )
            self.assertEqual(result["status"], "nao_encontrado")
            conn.close()

    def test_multiple_variants_picks_highest_listing_count_and_reports_variant_count(self):
        with tempfile.TemporaryDirectory() as tmp:
            conn = connect_database(Path(tmp) / "db.sqlite3")
            calls: list[str] = []
            fetch = _fake_fetch_factory({"item/overview": MULTI_VARIANT_PAYLOAD}, calls)
            result = pl.suggest_price(conn, rarity="Unique", item_name="Headhunter", item_class="Bows", fetch_fn=fetch)
            self.assertEqual(result["status"], "ok")
            self.assertEqual(result["chaos_value"], 14000.0)  # the listingCount=50 entry
            self.assertEqual(result["variant_count"], 2)
            conn.close()

    def test_second_lookup_uses_cache_not_a_second_fetch(self):
        with tempfile.TemporaryDirectory() as tmp:
            conn = connect_database(Path(tmp) / "db.sqlite3")
            calls: list[str] = []
            fetch = _fake_fetch_factory({"currency/overview": CURRENCY_PAYLOAD}, calls)
            pl.suggest_price(conn, rarity="Currency", item_name="Chaos Orb", item_class="Currency", fetch_fn=fetch)
            pl.suggest_price(conn, rarity="Currency", item_name="Divine Orb", item_class="Currency", fetch_fn=fetch)
            self.assertEqual(len(calls), 1, "second lookup of the same (league, source, type) should hit the cache")
            conn.close()

    def test_force_refresh_bypasses_cache(self):
        with tempfile.TemporaryDirectory() as tmp:
            conn = connect_database(Path(tmp) / "db.sqlite3")
            calls: list[str] = []
            fetch = _fake_fetch_factory({"currency/overview": CURRENCY_PAYLOAD}, calls)
            pl.get_overview(conn, "Standard", "currency", "Currency", fetch_fn=fetch)
            pl.get_overview(conn, "Standard", "currency", "Currency", fetch_fn=fetch, force_refresh=True)
            self.assertEqual(len(calls), 2)
            conn.close()

    def test_cache_expires_after_the_configured_window(self):
        with tempfile.TemporaryDirectory() as tmp:
            from datetime import datetime, timedelta, timezone

            conn = connect_database(Path(tmp) / "db.sqlite3")
            pl.ensure_price_cache_table(conn)
            stale_time = (datetime.now(timezone.utc) - timedelta(minutes=pl.CACHE_MINUTES + 5)).isoformat()
            conn.execute(
                "INSERT INTO price_cache (league, source, type, fetched_at, payload) VALUES (?,?,?,?,?)",
                ("Standard", "currency", "Currency", stale_time, "{}"),
            )
            conn.commit()
            calls: list[str] = []
            fetch = _fake_fetch_factory({"currency/overview": CURRENCY_PAYLOAD}, calls)
            result = pl.get_overview(conn, "Standard", "currency", "Currency", fetch_fn=fetch)
            self.assertEqual(len(calls), 1)
            self.assertEqual(result, CURRENCY_PAYLOAD)
            conn.close()


if __name__ == "__main__":
    unittest.main()
