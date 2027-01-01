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
- It does not cover every item class yet. ``ITEM_CLASS_TO_TYPE`` below
  is deliberately short: divination cards, cluster jewels, relics,
  tinctures, essences, fossils, scarabs and oils are priced through a
  *different* poe.ninja endpoint (the exchange overview, not the stash
  item overview used here) with a different value unit, and are not
  wired up yet -- looking one of those up returns "tipo_nao_mapeado",
  not a guess.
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
    # jewels
    "jewel": "UniqueJewel", "abyss jewel": "UniqueJewel",
    # gems -- not rarity-gated
    "active skill gems": "SkillGem", "support skill gems": "SkillGem",
}
UNIQUE_ONLY_TYPES = {"UniqueWeapon", "UniqueArmour", "UniqueAccessory", "UniqueFlask", "UniqueJewel"}

_CURRENCY_ITEM_CLASSES = {"currency", "stackable currency"}
_FRAGMENT_ITEM_CLASSES = {"map fragments"}
_MAP_ITEM_CLASSES = {"maps"}


def classify_source_and_type(rarity: str | None, item_class: str | None) -> tuple[str, str] | None:
    """Return ``(source, type)`` for poe.ninja, or ``None`` if unmapped.

    ``source`` is ``"currency"`` (stash/current/currency/overview) or
    ``"item"`` (stash/current/item/overview). Never guesses: an
    unrecognized item_class/rarity combination returns ``None`` rather
    than picking the closest-looking type.
    """
    rarity_lower = (rarity or "").strip().lower()
    class_lower = (item_class or "").strip().lower()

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
      lookups) or ``chaos_value`` (currency lookups) are populated.
    """
    if not item_name:
        return {"status": "sem_nome"}
    classification = classify_source_and_type(rarity, item_class)
    if classification is None:
        return {"status": "tipo_nao_mapeado"}
    source, type_ = classification
    payload = get_overview(conn, league, source, type_, fetch_fn=fetch_fn)
    match = _find_currency_price(payload, item_name) if source == "currency" else _find_item_price(payload, item_name)
    if match is None:
        return {"status": "nao_encontrado", "league": league, "poe_ninja_type": type_}
    return {"status": "ok", "league": league, "poe_ninja_type": type_, **match}
