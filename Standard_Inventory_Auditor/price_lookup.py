"""Price suggestions from poe.ninja's public economy API.

This is deliberately opt-in and separate from the rest of the auditor,
which stays offline by design (see core.py's module docstring): nothing
here runs unless the user explicitly asks for a price lookup, and
nothing else in the app depends on network access.

poe.ninja publishes the economy-overview endpoints used here as its
documented public API (https://poe.ninja/docs/api, fetched and verified
against a live response on 2026-12-31/2027-01-01). They are read-only,
need no account or login, and are explicitly for third-party use --
unlike, say, a private game-client asset, this is aggregated market data
the site itself intends people to query. The site's own usage rules
are followed here: a descriptive User-Agent naming this project,
results cached locally (price_cache table) instead of re-fetched on
every lookup, and no attempt to replicate the whole site.

What this does NOT do:

- It never invents a price. A lookup only ever returns one of a few
  explicit statuses (see ``suggest_price``'s docstring) -- "not found"
  and "not priced by this project yet" are both reported as such, never
  silently treated as "worth nothing".
- It does not price Rare items. poe.ninja's economy overview is for
  uniques, currency, maps, gems and similar catalog-priced items --
  rares are valued case-by-case by players based on their specific
  rolled mods, which this project does not attempt to evaluate.
- It does not cover every item class. Relics (Small/Medium/Large) and
  Tinctures *are* covered as ordinary Unique-only catalog lookups (see
  ``UNIQUE_ONLY_TYPES`` below) -- their real in-game "Item Class:"
  strings ("Small Relics"/"Medium Relics"/"Large Relics", "Tinctures")
  were confirmed live against poedb.tw item pages and a real GGG API
  item payload while wiring this up, and poe.ninja's own docs
  (https://poe.ninja/docs/api, fetched live) confirm a matching
  ``UniqueRelic``/``UniqueTincture`` stash-item overview type for each.
  Non-unique (Normal/Magic) tinctures and non-unique relics aren't
  priced by poe.ninja at all -- same "tipo_nao_mapeado" outcome as a
  Rare item, not a guess.

  Omens and Tattoos *are* covered too, but through the exchange-fallback
  path below rather than a direct item_class mapping: PoE1's own
  clipboard text gives both of them "Item Class: Stackable Currency" --
  the exact same class as plain currency and essences/fossils/oils
  (confirmed live against several real Omen/Tattoo item pages on
  poedb.tw; note this differs from Path of Exile 2, where Omens do get
  their own distinct "Omen" item class -- confirmed this is a PoE1/PoE2
  difference, not a lookup mistake, by checking both poedb.tw and
  poe2db.tw/poe2wiki.net directly). poe.ninja prices both through its
  "exchange" overview (types ``"Omen"``/``"Tattoo"``, confirmed via its
  docs page), so they're added to ``_EXCHANGE_ITEM_CLASS_FALLBACKS``
  alongside Essence/Fossil/Oil rather than given their own entry in
  ``ITEM_CLASS_TO_TYPE``, which can't express an ambiguous item_class.

  Cluster Jewels remain deliberately unmapped -- not an oversight.
  They share the plain "Item Class: Jewels" with ordinary jewels (so
  item_class alone can't flag one), but the real blocker is poe.ninja
  itself: a live fetch of its real ClusterJewel stash-item overview
  (``stash/current/item/overview?type=ClusterJewel``) shows every
  line's ``"name"`` field holding the *notable's enchant text* (e.g.
  "3% increased effect of Non-Curse Auras from your Skills") paired
  with a ``"variant"`` like "6 passives" -- never the item's own
  (randomized, rare-rarity) flavor name. This project's existing
  ``_find_item_price`` matches purely by the item's own displayed name,
  which structurally can never match a real cluster jewel under this
  scheme -- wiring it up anyway would silently return "not found" for
  every real cluster jewel looked up, which is worse than reporting it
  honestly as unsupported. Supporting it for real would need the
  parser to extract the enchanted notable text and passive count as
  structured fields (which it doesn't do today), not just a new type
  mapping here.

  Divination cards, essences, fossils, oils and scarabs *are*
  covered (see ``_EXCHANGE_ITEM_CLASS_FALLBACKS`` and
  ``classify_source_and_type`` below), through poe.ninja's separate
  "exchange" overview endpoint -- which uses a different payload shape
  (``items``/``lines`` keyed by an opaque id, value in
  ``lines[].primaryValue``) than the stash overview used for
  currency/fragments/items above. That field is documented by
  poe.ninja itself as "the price, expressed in the primary reference
  currency (see core.primary)" -- confirmed against a live response
  that ``core.primary`` is ``"chaos"`` for these categories in the
  Standard league, which is what lets this module treat it the same
  way as ``chaosEquivalent`` elsewhere in this file. ``_find_exchange_price``
  double-checks ``core.primary == "chaos"`` on every lookup rather than
  assuming it, and reports "not found" instead of mislabeling a value
  in some other currency as chaos if that ever isn't true.

  Essences, fossils and oils all share the exact same in-game
  "Item Class: Stackable Currency" as plain currency (confirmed against
  RePoE's real base_items.min.json while wiring this up -- e.g. a
  Chaos Orb and a Glyphic Fossil report the identical item_class), and
  scarabs share "Item Class: Map Fragments" with genuine map fragments
  (Sirus', Maven's, etc.) the same way. The item_class alone can't
  distinguish them, so rather than guess from the item's name, this
  module tries the already-mapped catalog first (plain
  Currency/Fragment) and only falls back to the exchange-overview
  categories that can share that item_class when the first lookup
  comes back "not found" -- every step is a real, verifiable catalog
  lookup, never a name-pattern heuristic.
"""
from __future__ import annotations

import json
import sqlite3
import urllib.error
import urllib.request
from datetime import datetime, timedelta, timezone
from typing import Callable

USER_AGENT = "Standard-Inventory-Auditor/0.3 (+https://github.com/suicidalhog/Poe-tools; contact: repo issues)"
BASE_URL = "https://poe.ninja/poe1/api/economy"

# poe.ninja's PoE1 overviews refresh roughly every 15 minutes (per its own
# docs); re-fetching more often than that just repeats the same numbers.
CACHE_MINUTES = 20

DEFAULT_LEAGUE = "Standard"

# item_class (as PoE's own clipboard "Item Class:" line writes it) -> the
# poe.ninja stash/item overview `type` query parameter. Types marked in
# UNIQUE_ONLY_TYPES are only meaningful (and only looked up) for
# rarity == "Unique"; everything else (maps, gems) is priced regardless
# of rarity, since poe.ninja catalogs those independent of item rarity.
ITEM_CLASS_TO_TYPE: dict[str, str] = {
    # weapons
    "one hand swords": "UniqueWeapon", "two hand swords": "UniqueWeapon",
    "one hand axes": "UniqueWeapon", "two hand axes": "UniqueWeapon",
    "one hand maces": "UniqueWeapon", "two hand maces": "UniqueWeapon",
    "bows": "UniqueWeapon", "claws": "UniqueWeapon", "daggers": "UniqueWeapon",
    "rune daggers": "UniqueWeapon", "wands": "UniqueWeapon", "sceptres": "UniqueWeapon",
    "staves": "UniqueWeapon", "warstaves": "UniqueWeapon", "fishing rods": "UniqueWeapon",
    # armour
    "body armours": "UniqueArmour", "boots": "UniqueArmour", "gloves": "UniqueArmour",
    "helmets": "UniqueArmour", "shields": "UniqueArmour",
    # accessories
    "amulets": "UniqueAccessory", "rings": "UniqueAccessory", "belts": "UniqueAccessory",
    # flasks
    "life flasks": "UniqueFlask", "mana flasks": "UniqueFlask", "hybrid flasks": "UniqueFlask",
    "flasks": "UniqueFlask",
    # jewels -- the real in-game "Item Class:" line is plural ("Jewels",
    # "Abyss Jewels"; confirmed against RePoE's item_classes.min.json
    # "name" fields), not the singular form this dict used before fixing
    # it here -- the singular keys never matched any real item_class and
    # silently sent every jewel lookup to "tipo_nao_mapeado". Cluster
    # Jewels share the plain "Jewels" class too (see module docstring for
    # why they still can't be priced through this route even so), but
    # they're essentially always Rare rarity, so the UNIQUE_ONLY_TYPES
    # gate below already keeps them from matching UniqueJewel by accident.
    "jewels": "UniqueJewel", "abyss jewels": "UniqueJewel",
    # gems -- not rarity-gated
    "active skill gems": "SkillGem", "support skill gems": "SkillGem",
    # relics (Expedition) -- confirmed live (poedb.tw item pages, RePoE
    # item_classes.min.json) that Small/Medium/Large Relic are three
    # distinct item classes, all priced by poe.ninja under one
    # UniqueRelic type. "Sanctified Relics" (a separate Sanctum-specific
    # relic class RePoE also lists) is deliberately left out here -- it
    # wasn't verified against a real poe.ninja overview, so it's left
    # unmapped rather than guessed into the same bucket.
    "small relics": "UniqueRelic", "medium relics": "UniqueRelic", "large relics": "UniqueRelic",
    # tinctures -- own, unambiguous item class ("Tinctures", confirmed
    # against a real GGG API item payload); only Unique-rarity tinctures
    # are priced by poe.ninja (Normal/Magic tinctures aren't catalog-priced
    # at all, same as Rares elsewhere in this dict).
    "tinctures": "UniqueTincture",
}
UNIQUE_ONLY_TYPES = {
    "UniqueWeapon", "UniqueArmour", "UniqueAccessory", "UniqueFlask", "UniqueJewel",
    "UniqueRelic", "UniqueTincture",
}

_CURRENCY_ITEM_CLASSES = {"currency", "stackable currency"}
_FRAGMENT_ITEM_CLASSES = {"map fragments"}
_MAP_ITEM_CLASSES = {"maps"}
_DIVINATION_CARD_RARITY = "divination card"

# poe.ninja's separate "exchange" overview endpoint (see module docstring).
# Keyed by the *in-game* item_class that this module already routes
# elsewhere (plain currency / map fragments) -- these are only tried as a
# fallback when the primary lookup for that item_class comes back
# "not found", since essences/fossils/oils/scarabs/omens/tattoos share
# that exact item_class with ordinary currency/fragments and can't be
# told apart from item_class alone.
_EXCHANGE_ITEM_CLASS_FALLBACKS: dict[str, list[str]] = {
    "stackable currency": ["Essence", "Fossil", "Oil", "Omen", "Tattoo"],
    "map fragments": ["Scarab"],
}


def classify_source_and_type(rarity: str | None, item_class: str | None) -> tuple[str, str] | None:
    """Return ``(source, type)`` for poe.ninja, or ``None`` if unmapped.

    ``source`` is ``"currency"`` (stash/current/currency/overview),
    ``"item"`` (stash/current/item/overview), or ``"exchange"``
    (exchange/current/overview). Never guesses: an unrecognized
    item_class/rarity combination returns ``None`` rather than picking
    the closest-looking type.

    This is only the *primary* classification -- ``suggest_price`` also
    tries ``_EXCHANGE_ITEM_CLASS_FALLBACKS`` for item classes that are
    genuinely ambiguous in PoE's own clipboard text (see module
    docstring), which this function alone can't express as a single
    ``(source, type)`` pair.
    """
    rarity_lower = (rarity or "").strip().lower()
    class_lower = (item_class or "").strip().lower()

    if rarity_lower == _DIVINATION_CARD_RARITY:
        # Divination Card is its own Rarity (not just an item_class), and
        # is the one reliable signal for it -- PoE's clipboard text for a
        # card doesn't consistently carry a matching "Item Class:" line.
        return ("exchange", "DivinationCard")
    if class_lower in _FRAGMENT_ITEM_CLASSES:
        return ("currency", "Fragment")
    if class_lower in _CURRENCY_ITEM_CLASSES or rarity_lower == "currency":
        return ("currency", "Currency")
    if class_lower in _MAP_ITEM_CLASSES:
        return ("item", "UniqueMap" if rarity_lower == "unique" else "Map")

    mapped = ITEM_CLASS_TO_TYPE.get(class_lower)
    if mapped is None:
        return None
    if mapped in UNIQUE_ONLY_TYPES and rarity_lower != "unique":
        return None
    return ("item", mapped)


def _http_get_json(url: str) -> dict:
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(request, timeout=20) as response:
        return json.loads(response.read().decode("utf-8"))


def ensure_price_cache_table(conn: sqlite3.Connection) -> None:
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS price_cache (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            league TEXT NOT NULL,
            source TEXT NOT NULL,
            type TEXT NOT NULL,
            fetched_at TEXT NOT NULL,
            payload TEXT NOT NULL,
            UNIQUE(league, source, type)
        )
        """
    )
    conn.commit()


def _cached_payload(conn: sqlite3.Connection, league: str, source: str, type_: str) -> dict | None:
    row = conn.execute(
        "SELECT fetched_at, payload FROM price_cache WHERE league=? AND source=? AND type=?",
        (league, source, type_),
    ).fetchone()
    if row is None:
        return None
    fetched_at = datetime.fromisoformat(row["fetched_at"])
    if datetime.now(timezone.utc) - fetched_at > timedelta(minutes=CACHE_MINUTES):
        return None
    return json.loads(row["payload"])


def _store_cache(conn: sqlite3.Connection, league: str, source: str, type_: str, payload: dict) -> None:
    conn.execute(
        """
        INSERT INTO price_cache (league, source, type, fetched_at, payload)
        VALUES (?, ?, ?, ?, ?)
        ON CONFLICT(league, source, type) DO UPDATE SET
            fetched_at=excluded.fetched_at, payload=excluded.payload
        """,
        (league, source, type_, datetime.now(timezone.utc).isoformat(), json.dumps(payload)),
    )
    conn.commit()


def get_overview(
    conn: sqlite3.Connection, league: str, source: str, type_: str, *,
    force_refresh: bool = False, fetch_fn: Callable[[str], dict] | None = None,
) -> dict:
    """Return the cached or freshly-fetched overview payload for (league, source, type).

    ``fetch_fn`` defaults to ``None`` and is resolved to the module-level
    ``_http_get_json`` *inside* the function body rather than as a default
    argument value, so that tests (and any future caller) can
    ``mock.patch`` / monkeypatch ``price_lookup._http_get_json`` and have
    it take effect even when the caller doesn't explicitly pass
    ``fetch_fn`` -- a default bound at def-time would keep pointing at the
    original function forever.
    """
    if fetch_fn is None:
        fetch_fn = _http_get_json
    ensure_price_cache_table(conn)
    if not force_refresh:
        cached = _cached_payload(conn, league, source, type_)
        if cached is not None:
            return cached
    if source == "currency":
        url = f"{BASE_URL}/stash/current/currency/overview?league={league}&type={type_}"
    elif source == "item":
        url = f"{BASE_URL}/stash/current/item/overview?league={league}&type={type_}"
    elif source == "exchange":
        url = f"{BASE_URL}/exchange/current/overview?league={league}&type={type_}"
    else:
        raise ValueError(f"unknown price source {source!r}")
    payload = fetch_fn(url)
    _store_cache(conn, league, source, type_, payload)
    return payload


def _find_currency_price(payload: dict, name: str) -> dict | None:
    target = name.strip().lower()
    for line in payload.get("lines", []):
        if (line.get("currencyTypeName") or "").strip().lower() == target:
            return {"chaos_value": line.get("chaosEquivalent"), "matched_name": line.get("currencyTypeName")}
    return None


def _find_item_price(payload: dict, name: str) -> dict | None:
    target = name.strip().lower()
    candidates = [line for line in payload.get("lines", []) if (line.get("name") or "").strip().lower() == target]
    if not candidates:
        return None
    # Several entries can share a name (different variants/link counts);
    # surface the most commonly traded one, but report how many existed
    # so a caller can tell this was a simplification, not a unique match.
    best = max(candidates, key=lambda line: line.get("listingCount") or 0)
    return {
        "chaos_value": best.get("chaosValue"),
        "divine_value": best.get("divineValue"),
        "exalted_value": best.get("exaltedValue"),
        "matched_name": best.get("name"),
        "base_type": best.get("baseType"),
        "variant": best.get("variant"),
        "links": best.get("links"),
        "listing_count": best.get("listingCount"),
        "variant_count": len(candidates),
    }


def _find_exchange_price(payload: dict, name: str) -> dict | None:
    """Match ``name`` against poe.ninja's "exchange" overview shape.

    Unlike the stash overviews above, lines here don't carry a name
    directly -- they're keyed by an opaque ``id`` that has to be
    resolved through the payload's separate ``items`` list. See the
    module docstring for ``core.primary``/``primaryValue`` semantics.
    """
    core = payload.get("core") or {}
    if core.get("primary") != "chaos":
        return None
    target = name.strip().lower()
    id_to_name: dict[str, str] = {}
    name_to_id: dict[str, str] = {}
    for item in payload.get("items", []):
        item_id, item_name = item.get("id"), item.get("name")
        if item_id is None:
            continue
        id_to_name[item_id] = item_name
        if item_name and (item_name.strip().lower()) not in name_to_id:
            name_to_id[item_name.strip().lower()] = item_id
    item_id = name_to_id.get(target)
    if item_id is None:
        return None
    for line in payload.get("lines", []):
        if line.get("id") == item_id:
            value = line.get("primaryValue")
            if value is None:
                return None
            return {"chaos_value": value, "matched_name": id_to_name.get(item_id)}
    return None


def suggest_price(
    conn: sqlite3.Connection, *, rarity: str | None, item_name: str | None, item_class: str | None,
    league: str = DEFAULT_LEAGUE, fetch_fn: Callable[[str], dict] | None = None,
) -> dict:
    """Look up a market-price estimate for one item.

    Always returns a dict with a ``status`` key, so a caller can tell
    these cases apart instead of treating a missing price as zero:

    - ``"sem_nome"``: no item name to look up (parsing failed/incomplete).
    - ``"tipo_nao_mapeado"``: this item_class/rarity combination isn't
      wired to a poe.ninja category yet (see module docstring) --
      including Rare items, which poe.ninja doesn't catalog-price at all.
    - ``"nao_encontrado"``: looked up the right category, but no entry
      with that exact name exists in poe.ninja's current data for this
      league (could be too rare to have trade listings, a name mismatch,
      or simply not traded).
    - ``"ok"``: a match was found; ``chaos_value``/``divine_value`` (item
      lookups) or ``chaos_value`` (currency/exchange lookups) are
      populated.

    Essences, fossils, oils and scarabs need a second attempt: their
    item_class is indistinguishable from plain currency/fragments (see
    module docstring), so when the primary lookup doesn't find a
    match, this also tries the exchange-overview categories that can
    share that item_class (``_EXCHANGE_ITEM_CLASS_FALLBACKS``) before
    giving up -- ``poe_ninja_type``/``poe_ninja_source`` on an ``"ok"``
    result reflect whichever catalog actually matched, not necessarily
    the primary one.
    """
    if not item_name:
        return {"status": "sem_nome"}
    classification = classify_source_and_type(rarity, item_class)
    if classification is None:
        return {"status": "tipo_nao_mapeado"}
    source, type_ = classification
    payload = get_overview(conn, league, source, type_, fetch_fn=fetch_fn)
    if source == "currency":
        match = _find_currency_price(payload, item_name)
    elif source == "exchange":
        match = _find_exchange_price(payload, item_name)
    else:
        match = _find_item_price(payload, item_name)
    if match is None:
        class_lower = (item_class or "").strip().lower()
        for fallback_type in _EXCHANGE_ITEM_CLASS_FALLBACKS.get(class_lower, []):
            fallback_payload = get_overview(conn, league, "exchange", fallback_type, fetch_fn=fetch_fn)
            match = _find_exchange_price(fallback_payload, item_name)
            if match is not None:
                source, type_ = "exchange", fallback_type
                break
    if match is None:
        return {"status": "nao_encontrado", "league": league, "poe_ninja_type": type_}
    return {"status": "ok", "league": league, "poe_ninja_source": source, "poe_ninja_type": type_, **match}


_CHAOS_ORB_NAME = "chaos orb"


def _chaos_equivalent(conn: sqlite3.Connection, name: str, league: str, fetch_fn) -> dict | None:
    """Return ``{"chaos_value": ..., "matched_name": ...}`` for a currency/fragment name, or None.

    Chaos Orb itself is never listed as a line in poe.ninja's currency
    overview (everything else there is already priced *in* Chaos Orbs),
    so it's special-cased to a trivial 1:1 rather than looked up.
    """
    if name.strip().lower() == _CHAOS_ORB_NAME:
        return {"chaos_value": 1.0, "matched_name": "Chaos Orb"}
    for type_ in ("Currency", "Fragment"):
        payload = get_overview(conn, league, "currency", type_, fetch_fn=fetch_fn)
        match = _find_currency_price(payload, name)
        if match is not None:
            return match
    return None


def convert_currency(
    conn: sqlite3.Connection, *, from_name: str | None, to_name: str | None,
    amount: float = 1.0, league: str = DEFAULT_LEAGUE, fetch_fn: Callable[[str], dict] | None = None,
) -> dict:
    """Convert an amount of one currency/fragment into another, by current market reference price.

    This is deliberately **just a reference conversion**, not a flip/
    arbitrage finder. poe.ninja's currency overview also exposes
    per-currency ``pay``/``receive`` (bid/ask-like) fields, which a real
    arbitrage calculation would need -- but poe.ninja's own docs don't
    define their exact unit or relationship to ``chaosEquivalent``
    (confirmed by reading the docs page directly), and a live check
    against real data found a case where inverting ``pay.value`` did
    *not* reproduce ``chaosEquivalent`` for one currency even though it
    did for another. Rather than ship arbitrage math built on a
    relationship that doesn't hold consistently in the one documented
    source available, this only ever uses ``chaosEquivalent`` (which
    poe.ninja does document, as "Estimated value in Chaos Orbs") for
    both currencies and reports a simple cross-rate. It does not
    account for the bid/ask spread, trade fees (PoE trading itself has
    none), or listing liquidity -- never treat the result as a
    guaranteed or even a realistic flip profit.

    Always returns a dict with a ``status`` key:

    - ``"sem_dado"``: one or both currency names are empty.
    - ``"nao_encontrado"``: one or both names don't match any known
      currency/fragment for this league (``missing`` names which).
    - ``"ok"``: ``amount_out``, plus each side's matched name and
      ``chaos_equivalent``, are populated.
    """
    if not from_name or not to_name:
        return {"status": "sem_dado"}
    from_match = _chaos_equivalent(conn, from_name, league, fetch_fn)
    to_match = _chaos_equivalent(conn, to_name, league, fetch_fn)
    if from_match is None or to_match is None:
        missing = []
        if from_match is None:
            missing.append("from")
        if to_match is None:
            missing.append("to")
        return {"status": "nao_encontrado", "missing": missing}
    rate = from_match["chaos_value"] / to_match["chaos_value"]
    return {
        "status": "ok",
        "league": league,
        "amount_in": amount,
        "amount_out": amount * rate,
        "from": from_match,
        "to": to_match,
    }
