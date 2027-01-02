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


# Mirrors the real poe.ninja shape verified live while building
# convert_currency: Chaos Orb itself is never a line (everything else is
# already priced in chaos), and real lines also carry pay/receive
# fields -- included here to make sure convert_currency ignores them
# rather than accidentally depending on their presence.
REALISTIC_CURRENCY_PAYLOAD = {
    "lines": [
        {
            "currencyTypeName": "Divine Orb", "chaosEquivalent": 556.8,
            "pay": {"value": 0.001796}, "receive": {"value": 750.0},
        },
        {
            "currencyTypeName": "Exalted Orb", "chaosEquivalent": 17.77,
            "pay": {"value": 0.02453}, "receive": {"value": 17.77},
        },
    ],
    "currencyDetails": [],
}

FRAGMENT_PAYLOAD = {
    "lines": [
        {"currencyTypeName": "Sacrifice Fragment", "chaosEquivalent": 2.5},
    ],
}

EMPTY_PAYLOAD = {"lines": []}

# Mirrors the real poe.ninja "exchange/current/overview" shape (verified
# live against league=Standard while wiring up essence/fossil/oil/scarab/
# divination-card pricing): values live in "lines" keyed by an opaque id,
# resolved to a display name through the separate "items" list, with
# "core.primary" naming which currency "primaryValue" is expressed in.
EXCHANGE_ESSENCE_PAYLOAD = {
    "core": {"primary": "chaos", "secondary": "divine", "rates": {"divine": 0.0013}},
    "items": [{"id": "deafening-essence-of-greed", "name": "Deafening Essence of Greed", "category": "Essence"}],
    "lines": [{"id": "deafening-essence-of-greed", "primaryValue": 19.57}],
}

EXCHANGE_FOSSIL_PAYLOAD = {
    "core": {"primary": "chaos"},
    "items": [{"id": "bound-fossil", "name": "Bound Fossil"}],
    "lines": [{"id": "bound-fossil", "primaryValue": 10}],
}

EXCHANGE_OIL_PAYLOAD = {
    "core": {"primary": "chaos"},
    "items": [{"id": "golden-oil", "name": "Golden Oil"}],
    "lines": [{"id": "golden-oil", "primaryValue": 3.5}],
}

EXCHANGE_SCARAB_PAYLOAD = {
    "core": {"primary": "chaos"},
    "items": [{"id": "rusted-abyss-scarab", "name": "Rusted Abyss Scarab"}],
    "lines": [{"id": "rusted-abyss-scarab", "primaryValue": 1.2}],
}

EXCHANGE_DIVINATION_PAYLOAD = {
    "core": {"primary": "chaos"},
    "items": [{"id": "the-doctor", "name": "The Doctor"}],
    "lines": [{"id": "the-doctor", "primaryValue": 3000}],
}

EXCHANGE_EMPTY_PAYLOAD = {"core": {"primary": "chaos"}, "items": [], "lines": []}

EXCHANGE_OMEN_PAYLOAD = {
    "core": {"primary": "chaos"},
    "items": [{"id": "omen-of-whittling", "name": "Omen of Whittling"}],
    "lines": [{"id": "omen-of-whittling", "primaryValue": 74.5}],
}

EXCHANGE_TATTOO_PAYLOAD = {
    "core": {"primary": "chaos"},
    "items": [{"id": "tattoo-of-the-tawhoa-shaman", "name": "Tattoo of the Tawhoa Shaman"}],
    "lines": [{"id": "tattoo-of-the-tawhoa-shaman", "primaryValue": 4.68}],
}

# Mirrors a real poe.ninja UniqueRelic/UniqueTincture stash-item overview
# entry -- same shape as UNIQUE_WEAPON_PAYLOAD above.
UNIQUE_RELIC_PAYLOAD = {
    "lines": [
        {
            "name": "Maven's Writ", "baseType": "Large Relic", "chaosValue": 5.0,
            "divineValue": None, "exaltedValue": None, "variant": None, "links": None,
            "listingCount": 12,
        },
    ],
}

UNIQUE_TINCTURE_PAYLOAD = {
    "lines": [
        {
            "name": "Mightblood Ire", "baseType": "Ironwood Tincture", "chaosValue": 1.0,
            "divineValue": None, "exaltedValue": None, "variant": None, "links": None,
            "listingCount": 8,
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

    def test_divination_card_routes_to_exchange_by_rarity(self):
        # Divination Card is its own Rarity; item_class isn't a reliable
        # signal for it, so this must not depend on it being passed.
        self.assertEqual(pl.classify_source_and_type("Divination Card", None), ("exchange", "DivinationCard"))

    def test_unique_jewel_matches_the_real_plural_item_class(self):
        # Regression test for a real bug: the dict used to key this as
        # singular "jewel", which never matched PoE's real (plural)
        # "Item Class: Jewels" clipboard line.
        self.assertEqual(pl.classify_source_and_type("Unique", "Jewels"), ("item", "UniqueJewel"))
        self.assertEqual(pl.classify_source_and_type("Unique", "Abyss Jewels"), ("item", "UniqueJewel"))

    def test_rare_cluster_jewel_is_unmapped_despite_sharing_jewels_class(self):
        # Cluster Jewels share "Item Class: Jewels" with ordinary jewels
        # but are (in practice) always Rare rarity -- the UNIQUE_ONLY
        # gate must keep them from accidentally matching UniqueJewel.
        self.assertIsNone(pl.classify_source_and_type("Rare", "Jewels"))

    def test_unique_relic_any_size_tier(self):
        self.assertEqual(pl.classify_source_and_type("Unique", "Small Relics"), ("item", "UniqueRelic"))
        self.assertEqual(pl.classify_source_and_type("Unique", "Medium Relics"), ("item", "UniqueRelic"))
        self.assertEqual(pl.classify_source_and_type("Unique", "Large Relics"), ("item", "UniqueRelic"))

    def test_non_unique_relic_is_unmapped(self):
        self.assertIsNone(pl.classify_source_and_type("Rare", "Large Relics"))

    def test_unique_tincture(self):
        self.assertEqual(pl.classify_source_and_type("Unique", "Tinctures"), ("item", "UniqueTincture"))

    def test_non_unique_tincture_is_unmapped(self):
        # Normal/Magic tinctures aren't catalog-priced by poe.ninja at all.
        self.assertIsNone(pl.classify_source_and_type("Magic", "Tinctures"))

    def test_omen_and_tattoo_are_not_directly_mapped(self):
        # Both share PoE1's generic "Stackable Currency" item class (see
        # module docstring) -- they're only reachable through
        # _EXCHANGE_ITEM_CLASS_FALLBACKS, exercised in SuggestPriceTests.
        self.assertEqual(
            pl.classify_source_and_type("Currency", "Stackable Currency"), ("currency", "Currency"),
        )


class FindExchangePriceTests(unittest.TestCase):
    def test_matches_by_name_through_the_items_indirection(self):
        match = pl._find_exchange_price(EXCHANGE_FOSSIL_PAYLOAD, "bound fossil")
        self.assertEqual(match["chaos_value"], 10)
        self.assertEqual(match["matched_name"], "Bound Fossil")

    def test_no_matching_item_name(self):
        self.assertIsNone(pl._find_exchange_price(EXCHANGE_EMPTY_PAYLOAD, "Anything"))

    def test_wrong_primary_currency_is_treated_as_not_found(self):
        # If poe.ninja ever quoted this in a currency other than chaos,
        # treating primaryValue as a chaos value would be silently wrong
        # -- must report "not found" instead of mislabeling it.
        payload = {
            "core": {"primary": "divine"},
            "items": [{"id": "x", "name": "Some Item"}],
            "lines": [{"id": "x", "primaryValue": 5}],
        }
        self.assertIsNone(pl._find_exchange_price(payload, "Some Item"))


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

    def test_divination_card_routes_directly_to_exchange(self):
        with tempfile.TemporaryDirectory() as tmp:
            conn = connect_database(Path(tmp) / "db.sqlite3")
            calls: list[str] = []
            fetch = _fake_fetch_factory({"type=DivinationCard": EXCHANGE_DIVINATION_PAYLOAD}, calls)
            result = pl.suggest_price(
                conn, rarity="Divination Card", item_name="The Doctor", item_class=None, fetch_fn=fetch,
            )
            self.assertEqual(result["status"], "ok")
            self.assertEqual(result["chaos_value"], 3000)
            self.assertEqual(result["poe_ninja_source"], "exchange")
            self.assertEqual(result["poe_ninja_type"], "DivinationCard")
            self.assertEqual(len(calls), 1)
            conn.close()

    def test_essence_found_via_exchange_fallback_after_currency_miss(self):
        with tempfile.TemporaryDirectory() as tmp:
            conn = connect_database(Path(tmp) / "db.sqlite3")
            calls: list[str] = []
            fetch = _fake_fetch_factory({
                "currency/overview": CURRENCY_PAYLOAD,  # only has Chaos/Divine Orb -- a miss
                "type=Essence": EXCHANGE_ESSENCE_PAYLOAD,
            }, calls)
            result = pl.suggest_price(
                conn, rarity="Currency", item_name="Deafening Essence of Greed",
                item_class="Stackable Currency", fetch_fn=fetch,
            )
            self.assertEqual(result["status"], "ok")
            self.assertEqual(result["chaos_value"], 19.57)
            self.assertEqual(result["poe_ninja_source"], "exchange")
            self.assertEqual(result["poe_ninja_type"], "Essence")
            self.assertEqual(len(calls), 2)  # Currency (miss), then Essence (hit) -- Fossil/Oil never tried
            conn.close()

    def test_fossil_found_via_exchange_fallback_when_essence_also_misses(self):
        with tempfile.TemporaryDirectory() as tmp:
            conn = connect_database(Path(tmp) / "db.sqlite3")
            calls: list[str] = []
            fetch = _fake_fetch_factory({
                "currency/overview": CURRENCY_PAYLOAD,
                "type=Essence": EXCHANGE_EMPTY_PAYLOAD,
                "type=Fossil": EXCHANGE_FOSSIL_PAYLOAD,
            }, calls)
            result = pl.suggest_price(
                conn, rarity="Currency", item_name="Bound Fossil",
                item_class="Stackable Currency", fetch_fn=fetch,
            )
            self.assertEqual(result["status"], "ok")
            self.assertEqual(result["poe_ninja_type"], "Fossil")
            self.assertEqual(result["chaos_value"], 10)
            self.assertEqual(len(calls), 3)  # Currency, Essence (miss), Fossil (hit) -- Oil never tried
            conn.close()

    def test_oil_found_via_exchange_fallback_as_last_resort(self):
        with tempfile.TemporaryDirectory() as tmp:
            conn = connect_database(Path(tmp) / "db.sqlite3")
            calls: list[str] = []
            fetch = _fake_fetch_factory({
                "currency/overview": CURRENCY_PAYLOAD,
                "type=Essence": EXCHANGE_EMPTY_PAYLOAD,
                "type=Fossil": EXCHANGE_EMPTY_PAYLOAD,
                "type=Oil": EXCHANGE_OIL_PAYLOAD,
            }, calls)
            result = pl.suggest_price(
                conn, rarity="Currency", item_name="Golden Oil",
                item_class="Stackable Currency", fetch_fn=fetch,
            )
            self.assertEqual(result["status"], "ok")
            self.assertEqual(result["poe_ninja_type"], "Oil")
            self.assertEqual(len(calls), 4)
            conn.close()

    def test_omen_found_via_exchange_fallback_after_essence_fossil_oil_miss(self):
        with tempfile.TemporaryDirectory() as tmp:
            conn = connect_database(Path(tmp) / "db.sqlite3")
            calls: list[str] = []
            fetch = _fake_fetch_factory({
                "currency/overview": CURRENCY_PAYLOAD,
                "type=Essence": EXCHANGE_EMPTY_PAYLOAD,
                "type=Fossil": EXCHANGE_EMPTY_PAYLOAD,
                "type=Oil": EXCHANGE_EMPTY_PAYLOAD,
                "type=Omen": EXCHANGE_OMEN_PAYLOAD,
            }, calls)
            result = pl.suggest_price(
                conn, rarity="Currency", item_name="Omen of Whittling",
                item_class="Stackable Currency", fetch_fn=fetch,
            )
            self.assertEqual(result["status"], "ok")
            self.assertEqual(result["poe_ninja_type"], "Omen")
            self.assertEqual(result["chaos_value"], 74.5)
            self.assertEqual(len(calls), 5)  # Currency, Essence, Fossil, Oil (all miss), then Omen (hit)
            conn.close()

    def test_tattoo_found_via_exchange_fallback_as_last_resort(self):
        with tempfile.TemporaryDirectory() as tmp:
            conn = connect_database(Path(tmp) / "db.sqlite3")
            calls: list[str] = []
            fetch = _fake_fetch_factory({
                "currency/overview": CURRENCY_PAYLOAD,
                "type=Essence": EXCHANGE_EMPTY_PAYLOAD,
                "type=Fossil": EXCHANGE_EMPTY_PAYLOAD,
                "type=Oil": EXCHANGE_EMPTY_PAYLOAD,
                "type=Omen": EXCHANGE_EMPTY_PAYLOAD,
                "type=Tattoo": EXCHANGE_TATTOO_PAYLOAD,
            }, calls)
            result = pl.suggest_price(
                conn, rarity="Currency", item_name="Tattoo of the Tawhoa Shaman",
                item_class="Stackable Currency", fetch_fn=fetch,
            )
            self.assertEqual(result["status"], "ok")
            self.assertEqual(result["poe_ninja_type"], "Tattoo")
            self.assertEqual(result["chaos_value"], 4.68)
            self.assertEqual(len(calls), 6)
            conn.close()

    def test_stackable_currency_not_found_anywhere_tries_every_fallback_then_gives_up(self):
        with tempfile.TemporaryDirectory() as tmp:
            conn = connect_database(Path(tmp) / "db.sqlite3")
            calls: list[str] = []
            fetch = _fake_fetch_factory({
                "currency/overview": CURRENCY_PAYLOAD,
                "type=Essence": EXCHANGE_EMPTY_PAYLOAD,
                "type=Fossil": EXCHANGE_EMPTY_PAYLOAD,
                "type=Oil": EXCHANGE_EMPTY_PAYLOAD,
                "type=Omen": EXCHANGE_EMPTY_PAYLOAD,
                "type=Tattoo": EXCHANGE_EMPTY_PAYLOAD,
            }, calls)
            result = pl.suggest_price(
                conn, rarity="Currency", item_name="Not A Real Currency Item",
                item_class="Stackable Currency", fetch_fn=fetch,
            )
            self.assertEqual(result["status"], "nao_encontrado")
            self.assertEqual(len(calls), 6)
            conn.close()

    def test_unique_relic_match(self):
        with tempfile.TemporaryDirectory() as tmp:
            conn = connect_database(Path(tmp) / "db.sqlite3")
            calls: list[str] = []
            fetch = _fake_fetch_factory({"item/overview": UNIQUE_RELIC_PAYLOAD}, calls)
            result = pl.suggest_price(
                conn, rarity="Unique", item_name="Maven's Writ", item_class="Large Relics", fetch_fn=fetch,
            )
            self.assertEqual(result["status"], "ok")
            self.assertEqual(result["poe_ninja_type"], "UniqueRelic")
            self.assertEqual(result["chaos_value"], 5.0)
            conn.close()

    def test_unique_tincture_match(self):
        with tempfile.TemporaryDirectory() as tmp:
            conn = connect_database(Path(tmp) / "db.sqlite3")
            calls: list[str] = []
            fetch = _fake_fetch_factory({"item/overview": UNIQUE_TINCTURE_PAYLOAD}, calls)
            result = pl.suggest_price(
                conn, rarity="Unique", item_name="Mightblood Ire", item_class="Tinctures", fetch_fn=fetch,
            )
            self.assertEqual(result["status"], "ok")
            self.assertEqual(result["poe_ninja_type"], "UniqueTincture")
            self.assertEqual(result["chaos_value"], 1.0)
            conn.close()

    def test_magic_tincture_is_not_priced(self):
        with tempfile.TemporaryDirectory() as tmp:
            conn = connect_database(Path(tmp) / "db.sqlite3")
            result = pl.suggest_price(
                conn, rarity="Magic", item_name="Ironwood Tincture", item_class="Tinctures",
            )
            self.assertEqual(result["status"], "tipo_nao_mapeado")
            conn.close()

    def test_cluster_jewel_is_not_priced_even_though_item_class_is_shared_with_jewels(self):
        # See module docstring: poe.ninja keys ClusterJewel lines by
        # notable text + passive count, not by the item's own (randomized,
        # Rare-rarity) flavor name -- so this deliberately stays unmapped
        # rather than being wired to a lookup that could never match.
        with tempfile.TemporaryDirectory() as tmp:
            conn = connect_database(Path(tmp) / "db.sqlite3")
            result = pl.suggest_price(
                conn, rarity="Rare", item_name="Voll's Devotion", item_class="Jewels",
            )
            self.assertEqual(result["status"], "tipo_nao_mapeado")
            conn.close()

    def test_scarab_found_via_exchange_fallback_after_fragment_miss(self):
        with tempfile.TemporaryDirectory() as tmp:
            conn = connect_database(Path(tmp) / "db.sqlite3")
            calls: list[str] = []
            fetch = _fake_fetch_factory({
                "currency/overview": FRAGMENT_PAYLOAD,  # real map fragments, no scarabs
                "type=Scarab": EXCHANGE_SCARAB_PAYLOAD,
            }, calls)
            result = pl.suggest_price(
                conn, rarity="Currency", item_name="Rusted Abyss Scarab",
                item_class="Map Fragments", fetch_fn=fetch,
            )
            self.assertEqual(result["status"], "ok")
            self.assertEqual(result["poe_ninja_type"], "Scarab")
            self.assertEqual(result["chaos_value"], 1.2)
            self.assertEqual(len(calls), 2)
            conn.close()

    def test_genuine_fragment_never_triggers_scarab_fallback(self):
        with tempfile.TemporaryDirectory() as tmp:
            conn = connect_database(Path(tmp) / "db.sqlite3")
            calls: list[str] = []
            fetch = _fake_fetch_factory({"currency/overview": FRAGMENT_PAYLOAD}, calls)
            result = pl.suggest_price(
                conn, rarity="Currency", item_name="Sacrifice Fragment",
                item_class="Map Fragments", fetch_fn=fetch,
            )
            self.assertEqual(result["status"], "ok")
            self.assertEqual(result["poe_ninja_source"], "currency")
            self.assertEqual(len(calls), 1)  # matched immediately -- Scarab exchange catalog never tried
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


def _convert_fetch_factory(calls: list):
    def fetch(url: str) -> dict:
        calls.append(url)
        if "type=Fragment" in url:
            return FRAGMENT_PAYLOAD
        if "type=Currency" in url:
            return REALISTIC_CURRENCY_PAYLOAD
        raise AssertionError(f"unexpected URL: {url}")
    return fetch


class ConvertCurrencyTests(unittest.TestCase):
    def test_missing_names(self):
        with tempfile.TemporaryDirectory() as tmp:
            conn = connect_database(Path(tmp) / "db.sqlite3")
            result = pl.convert_currency(conn, from_name="", to_name="Divine Orb")
            self.assertEqual(result["status"], "sem_dado")
            conn.close()

    def test_chaos_orb_is_special_cased_since_it_has_no_line_of_its_own(self):
        with tempfile.TemporaryDirectory() as tmp:
            conn = connect_database(Path(tmp) / "db.sqlite3")
            calls: list[str] = []
            result = pl.convert_currency(
                conn, from_name="Chaos Orb", to_name="Divine Orb", amount=556.8,
                fetch_fn=_convert_fetch_factory(calls),
            )
            self.assertEqual(result["status"], "ok")
            self.assertAlmostEqual(result["amount_out"], 1.0, places=6)
            conn.close()

    def test_two_currencies_cross_rate(self):
        with tempfile.TemporaryDirectory() as tmp:
            conn = connect_database(Path(tmp) / "db.sqlite3")
            calls: list[str] = []
            result = pl.convert_currency(
                conn, from_name="Divine Orb", to_name="Exalted Orb", amount=2,
                fetch_fn=_convert_fetch_factory(calls),
            )
            self.assertEqual(result["status"], "ok")
            # 2 divine * (556.8 chaos/divine) / (17.77 chaos/exalted)
            expected = 2 * 556.8 / 17.77
            self.assertAlmostEqual(result["amount_out"], expected, places=4)
            self.assertEqual(result["from"]["matched_name"], "Divine Orb")
            self.assertEqual(result["to"]["matched_name"], "Exalted Orb")
            conn.close()

    def test_result_never_uses_pay_or_receive_fields(self):
        # Sanity check against the known-inconsistent pay/receive data:
        # the cross-rate must come only from chaosEquivalent.
        with tempfile.TemporaryDirectory() as tmp:
            conn = connect_database(Path(tmp) / "db.sqlite3")
            result = pl.convert_currency(
                conn, from_name="Exalted Orb", to_name="Divine Orb",
                fetch_fn=_convert_fetch_factory([]),
            )
            self.assertEqual(result["status"], "ok")
            expected = 17.77 / 556.8  # chaosEquivalent ratio only
            self.assertAlmostEqual(result["amount_out"], expected, places=6)
            conn.close()

    def test_falls_back_to_fragment_type_when_not_in_currency(self):
        with tempfile.TemporaryDirectory() as tmp:
            conn = connect_database(Path(tmp) / "db.sqlite3")
            calls: list[str] = []
            result = pl.convert_currency(
                conn, from_name="Sacrifice Fragment", to_name="Divine Orb",
                fetch_fn=_convert_fetch_factory(calls),
            )
            self.assertEqual(result["status"], "ok")
            self.assertEqual(result["from"]["matched_name"], "Sacrifice Fragment")
            conn.close()

    def test_not_found(self):
        with tempfile.TemporaryDirectory() as tmp:
            conn = connect_database(Path(tmp) / "db.sqlite3")
            result = pl.convert_currency(
                conn, from_name="Not A Real Currency", to_name="Divine Orb",
                fetch_fn=_convert_fetch_factory([]),
            )
            self.assertEqual(result["status"], "nao_encontrado")
            self.assertEqual(result["missing"], ["from"])
            conn.close()

    def test_both_not_found(self):
        with tempfile.TemporaryDirectory() as tmp:
            conn = connect_database(Path(tmp) / "db.sqlite3")
            result = pl.convert_currency(
                conn, from_name="Nope A", to_name="Nope B",
                fetch_fn=_convert_fetch_factory([]),
            )
            self.assertEqual(result["status"], "nao_encontrado")
            self.assertEqual(set(result["missing"]), {"from", "to"})
            conn.close()


if __name__ == "__main__":
    unittest.main()
