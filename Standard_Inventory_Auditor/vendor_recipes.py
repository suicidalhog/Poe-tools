"""Vendor-recipe progress and low-value-item flagging.

Scope (deliberately conservative -- see each function's docstring for
exact verification sources/dates):

- **Chaos Orb / Regal Orb "full rare set" recipe** -- verified live
  while building this (2026), not assumed from memory, since vendor
  recipes have changed across PoE's history and training data can be
  stale for anything patch-dependent. Sources cross-checked:
  https://pathofexile.fandom.com/wiki/Vendor_recipe_system (exact
  slot list quoted in ``find_full_rare_set_progress``'s docstring) and
  poedb.tw's vendor recipe page (confirms a quiver is explicitly
  excluded from the set, and that the alternate weapon set/flasks
  don't count either). A 2026-current guide (timesaver.gg, checked
  against a named, dated patch -- 3.29 "Curse of the Allflame", live
  since 2026-07-24) confirms the recipe itself is unchanged by that
  patch's socket overhaul: full set, ilvl 60-74 -> Chaos Orb(s),
  ilvl 75-100 -> Regal Orb(s) (2x the reward if the whole set is
  unidentified; this module doesn't currently factor in the quality
  bonus tiers, which need a quality% field this project doesn't parse
  anywhere yet -- see the module's README section for that gap).
- **Quality-currency recipe** (``find_quality_currency_candidates``):
  gems, flasks (tinctures included), weapons and armour with enough
  quality vendor for a matching currency item -- a single item at
  >=20% quality, or several items of the same category whose quality
  adds up to >=40%. Verified live against poedb.tw's Vendor recipe page
  and a 2026-dated timesaver.gg guide for the current patch (the same
  kind of dated-patch source this module already relies on for the
  rare-set recipe below) -- both describe this with no rarity
  restriction. One older (pre-2026, forum-sourced) recipe list claimed
  the single-item version requires "Only white items" (Normal rarity);
  that conflicts with the two more recent sources, so it's treated as
  outdated and this doesn't filter by rarity. Tinctures take quality
  the same way flasks do (confirmed on poewiki.net: Glassblower's
  Bauble "improves the quality of a flask or tincture") and vendor for
  the same currency, so they're grouped into the flask bucket rather
  than left out. Maps have the same shape of recipe (Cartographer's
  Chisel) but are out of this task's scope and not implemented here.
  Unblocked by ``core.py`` now parsing an item's quality percentage off
  clipboard text / the synthesized API text (see that module's
  docstring).
- **Flask tier-upgrade recipe** (``find_flask_tier_upgrades``): 3 of the
  exact same flask base name (e.g. "Small Life Flask") -> 1 flask of
  the next base type in that family (e.g. "Medium Life Flask").
  Despite what an earlier revision of this docstring claimed, this
  turns out to need NO quality data at all -- caught while actually
  researching the recipe for this task, not assumed. It also doesn't
  require the 3 inputs to share a rarity: a guide specifically flags
  this as a common misconception ("the flasks do not need to be of the
  same rarity... the resulting flask will always be normal (white)").
  That specific claim rests on one non-wiki guide rather than several
  cross-confirmed sources, unlike the rest of this module, so treat it
  with a little more caution and verify in-game if it matters to you.
  The tier order within each family and the documented cap (Life/Mana
  flasks combine up to producing a Sanctified flask; Divine and
  Eternal can never be produced this way, per poedb.tw and poewiki.net)
  were verified against RePoE's own ``base_items.min.json``
  ``drop_level`` field, sorted, not assumed from memory -- see
  ``_FLASK_TIER_CHAINS``'s comment for the exact verified chains.
- **Low-value flagging** only ever looks at a price this app already
  suggested (``price_status == 'ok'``) -- it never triggers a new
  poe.ninja lookup itself, and never flags a Rare item this way (see
  ``flag_low_value_items``'s docstring for why).

Nothing here tells you to vendor/discard anything on its own -- it
only reports what the documented rules say is possible today, so you
can decide. Recipes can change between patches/leagues; verify in-game
before acting on anything you're unsure about.
"""
from __future__ import annotations

import sqlite3

# One-handed / two-handed weapon item_class display names, exactly as
# RePoE's item_classes.min.json names them (verified live while
# building this -- see ggg_item_convert.py / craft_lookup.py for the
# same dataset used elsewhere in this project).
_ONE_HAND_WEAPON_CLASSES = {
    "Claws", "Daggers", "One Hand Axes", "One Hand Maces", "One Hand Swords",
    "Rune Daggers", "Sceptres", "Thrusting One Hand Swords", "Wands",
}
_TWO_HAND_WEAPON_CLASSES = {
    "Bows", "Staves", "Warstaves", "Two Hand Axes", "Two Hand Maces",
    "Two Hand Swords", "Fishing Rods",
}
_SHIELD_CLASS = "Shields"

_SIMPLE_SLOT_CLASSES = {
    "Helmets": "helmet",
    "Body Armours": "body_armour",
    "Gloves": "gloves",
    "Boots": "boots",
    "Belts": "belt",
    "Amulets": "amulet",
    "Rings": "ring",
}

CHAOS_ILVL_RANGE = (60, 74)
REGAL_ILVL_RANGE = (75, 100)


def _classify_slot(item_class: str | None) -> str | None:
    if item_class in _SIMPLE_SLOT_CLASSES:
        return _SIMPLE_SLOT_CLASSES[item_class]
    if item_class in _ONE_HAND_WEAPON_CLASSES:
        return "one_hand_weapon"
    if item_class in _TWO_HAND_WEAPON_CLASSES:
        return "two_hand_weapon"
    if item_class == _SHIELD_CLASS:
        return "shield"
    return None


def _estimate_weapon_sets(*, one_hand: int, two_hand: int, shield: int) -> int:
    """How many weapon-slot fulfillments (of the 3 documented ways) can be assembled.

    The three documented ways to fill the set's weapon slot are: one
    two-handed weapon; one one-handed weapon plus a shield; or two
    one-handed weapons (dual wield) -- verified against
    pathofexile.fandom.com's own recipe listing, which is quoted in
    ``find_full_rare_set_progress``'s docstring.

    This is a greedy estimate, not a guaranteed-optimal packing: it
    pairs one-handers with shields first (a shield can *only* be used
    this way), then pairs any remaining one-handers together, then adds
    two-handers. In an unusual mix this can under-count the true
    optimum by a little, never over-count it -- treat the result as
    "at least this many assemblable", not an exact maximum.
    """
    paired_with_shield = min(one_hand, shield)
    remaining_one_hand = one_hand - paired_with_shield
    dual_wielded = remaining_one_hand // 2
    return two_hand + paired_with_shield + dual_wielded


def find_full_rare_set_progress(
    conn: sqlite3.Connection, *, ilvl_min: int, ilvl_max: int,
) -> dict:
    """How close the catalog is to a complete Chaos/Regal "full rare set".

    Verified recipe requirement (pathofexile.fandom.com/wiki/Vendor_recipe_system,
    quoted verbatim): "All must be rare: two-handed weapon x1 or
    one-handed weapon x1 and shield x1 or one-handed weapon x2 / helmet
    x1 / chest armour x1 / gloves x1 / boots x1 / belt x1 / amulet x1 /
    ring x2". A quiver is explicitly NOT part of the set (confirmed on
    poedb.tw's vendor recipe page too).

    Only considers records with ``rarity == "Rare"``, not corrupted
    (corrupted items are excluded from virtually every vendor recipe --
    an established, long-standing rule, not something that changes per
    patch) and ``ilvl_min <= item_level <= ilvl_max``. Looks across the
    *whole* catalog regardless of where an item currently is (a stash
    tab or any character) since a vendor recipe can combine items from
    anywhere into one sell window.
    """
    rows = conn.execute(
        """
        SELECT id, item_class FROM records
        WHERE rarity='Rare' AND (corrupted IS NULL OR corrupted=0)
          AND item_level BETWEEN ? AND ?
        """,
        (ilvl_min, ilvl_max),
    ).fetchall()

    slot_ids: dict[str, list[int]] = {}
    for row in rows:
        slot = _classify_slot(row["item_class"])
        if slot is None:
            continue
        slot_ids.setdefault(slot, []).append(row["id"])

    raw_counts = {
        "helmet": len(slot_ids.get("helmet", [])),
        "body_armour": len(slot_ids.get("body_armour", [])),
        "gloves": len(slot_ids.get("gloves", [])),
        "boots": len(slot_ids.get("boots", [])),
        "belt": len(slot_ids.get("belt", [])),
        "amulet": len(slot_ids.get("amulet", [])),
        "rings": len(slot_ids.get("ring", [])),
        "one_hand_weapons": len(slot_ids.get("one_hand_weapon", [])),
        "two_hand_weapons": len(slot_ids.get("two_hand_weapon", [])),
        "shields": len(slot_ids.get("shield", [])),
    }

    weapon_sets = _estimate_weapon_sets(
        one_hand=raw_counts["one_hand_weapons"], two_hand=raw_counts["two_hand_weapons"],
        shield=raw_counts["shields"],
    )
    slot_counts = {
        "helmet": raw_counts["helmet"], "body_armour": raw_counts["body_armour"],
        "gloves": raw_counts["gloves"], "boots": raw_counts["boots"],
        "belt": raw_counts["belt"], "amulet": raw_counts["amulet"],
        "ring_pairs": raw_counts["rings"] // 2, "weapon": weapon_sets,
    }
    complete_sets = min(slot_counts.values())
    bottleneck_slots = [slot for slot, count in slot_counts.items() if count == complete_sets]

    return {
        "ilvl_range": [ilvl_min, ilvl_max],
        "slot_counts": slot_counts,
        "complete_sets_assemblable": complete_sets,
        "bottleneck_slots": bottleneck_slots,
        "raw_counts": raw_counts,
    }


def flag_low_value_items(
    conn: sqlite3.Connection, *, league: str | None = None, threshold_chaos: float = 1.0,
) -> list[dict]:
    """Items with an already-suggested poe.ninja price below ``threshold_chaos``.

    Only looks at records that already have a successful price
    suggestion (``price_status == 'ok'``) from "Consultar preço" -- this
    never triggers a new lookup itself, to keep this a pure local-data
    query. Rares are never flagged this way: poe.ninja doesn't price
    rares at all (see ``price_lookup.py``), so a Rare never reaches
    ``price_status == 'ok'`` in the first place, and even if it
    somehow did, a Chaos/Regal-recipe-eligible Rare is worth more as
    part of a full set than priced individually -- that's
    ``find_full_rare_set_progress``'s job, not this one's.

    When ``league`` is given, matches records tagged with that league
    OR with no league at all (older screenshot/text imports never have
    a ``league`` recorded, and excluding them would silently hide
    perfectly good candidates).
    """
    query = (
        "SELECT id, item_name, base_name, category, price_chaos, league FROM records "
        "WHERE price_status='ok' AND price_chaos IS NOT NULL AND price_chaos < ? AND rarity != 'Rare'"
    )
    params: list = [threshold_chaos]
    if league:
        query += " AND (league = ? OR league IS NULL)"
        params.append(league)
    query += " ORDER BY price_chaos ASC"
    rows = conn.execute(query, params).fetchall()
    return [dict(row) for row in rows]


# Item classes for the quality-currency recipe's three simple categories
# (weapon reuses _ONE_HAND_WEAPON_CLASSES / _TWO_HAND_WEAPON_CLASSES
# above). Verified live against RePoE's item_classes.min.json the same
# way the weapon/slot classes above were -- see module docstring for
# the recipe itself and its sourcing.
_GEM_CLASSES_FOR_QUALITY = {"Active Skill Gems", "Support Skill Gems"}
_FLASK_CLASSES_FOR_QUALITY = {
    "Life Flasks", "Mana Flasks", "Hybrid Flasks", "Utility Flasks",
    "Critical Utility Flasks", "Tinctures",
}
_ARMOUR_CLASSES_FOR_QUALITY = {"Body Armours", "Helmets", "Gloves", "Boots", "Shields"}

QUALITY_SINGLE_THRESHOLD = 20
QUALITY_COMBINED_THRESHOLD = 40

# category -> (currency it produces, item_class set that belongs to it).
_QUALITY_CURRENCY_CATEGORIES: dict[str, tuple[str, set]] = {
    "gem": ("Gemcutter's Prism", _GEM_CLASSES_FOR_QUALITY),
    "flask": ("Glassblower's Bauble", _FLASK_CLASSES_FOR_QUALITY),
    "weapon": ("Blacksmith's Whetstone", _ONE_HAND_WEAPON_CLASSES | _TWO_HAND_WEAPON_CLASSES),
    "armour": ("Armourer's Scrap", _ARMOUR_CLASSES_FOR_QUALITY),
}


def _greedy_quality_batches(items: list[dict], *, threshold: int) -> list[list[dict]]:
    """Group items (each with a ``quality`` key) into batches whose combined quality is >= threshold.

    Greedy, largest-quality-first: repeatedly adds the largest remaining
    item to the current batch until the running total crosses
    ``threshold``, then starts a new batch. This is a **lower-bound
    estimate** of how many batches are assemblable, not a
    guaranteed-optimal packing -- a different grouping could sometimes
    fit one more batch out of the same pool. Same honesty as
    ``_estimate_weapon_sets`` above: "at least this many", never an
    overclaim. Items left over once no more full batch can be formed
    are simply not included in any batch.
    """
    remaining = sorted(items, key=lambda item: item["quality"], reverse=True)
    batches: list[list[dict]] = []
    current: list[dict] = []
    current_total = 0
    for item in remaining:
        current.append(item)
        current_total += item["quality"]
        if current_total >= threshold:
            batches.append(current)
            current = []
            current_total = 0
    return batches


def find_quality_currency_candidates(conn: sqlite3.Connection) -> dict:
    """Items eligible for the quality-currency vendor recipe, grouped by category.

    For each of gem / flask (tinctures included) / weapon / armour:
    items already at >=``QUALITY_SINGLE_THRESHOLD`` are reported
    individually (each already vendors alone for the matching
    currency); items below that are pooled and greedily grouped into
    batches whose combined quality reaches >=``QUALITY_COMBINED_THRESHOLD``
    (see ``_greedy_quality_batches`` for why this is a lower-bound
    estimate, not a guaranteed-optimal packing).

    Only considers not-corrupted records with a parsed, positive
    ``quality`` value -- corrupted items are excluded from virtually
    every vendor recipe, same established rule already documented on
    ``find_full_rare_set_progress``.

    Returns ``{category: {"currency", "individually_eligible",
    "combinable_pool_size", "combinable_batches"}}`` for each of the 4
    categories (always present, even when empty).
    """
    result: dict[str, dict] = {}
    for category, (currency, item_classes) in _QUALITY_CURRENCY_CATEGORIES.items():
        placeholders = ",".join("?" for _ in item_classes)
        rows = conn.execute(
            f"""
            SELECT id, item_name, base_name, item_class, quality FROM records
            WHERE quality IS NOT NULL AND quality > 0
              AND (corrupted IS NULL OR corrupted=0)
              AND item_class IN ({placeholders})
            """,
            tuple(item_classes),
        ).fetchall()
        individually_eligible = [dict(row) for row in rows if row["quality"] >= QUALITY_SINGLE_THRESHOLD]
        pool = [dict(row) for row in rows if row["quality"] < QUALITY_SINGLE_THRESHOLD]
        result[category] = {
            "currency": currency,
            "individually_eligible": individually_eligible,
            "combinable_pool_size": len(pool),
            "combinable_batches": _greedy_quality_batches(pool, threshold=QUALITY_COMBINED_THRESHOLD),
        }
    return result


# Flask base-name tier chains within each family, ordered lowest tier to
# highest, verified against RePoE's base_items.min.json `drop_level`
# field (fetched live and sorted ascending per family) while building
# this -- not assumed from memory. Life/Mana chains are deliberately
# truncated right after "Sanctified": Divine and Eternal exist in the
# game but are documented (poedb.tw / poewiki.net's vendor-recipe
# pages/notes) as NOT producible via this combination recipe, so
# they're left out of the chain entirely rather than included and
# silently wrong. No equivalent exclusion is documented for Hybrid
# Flask -- its own highest known base in RePoE's data is already
# "Hallowed Hybrid Flask" with nothing above it, so that chain simply
# runs out there on its own, without needing a separate cap.
_FLASK_TIER_CHAINS: tuple[tuple[str, ...], ...] = (
    (
        "Small Life Flask", "Medium Life Flask", "Large Life Flask", "Greater Life Flask",
        "Grand Life Flask", "Giant Life Flask", "Colossal Life Flask", "Sacred Life Flask",
        "Hallowed Life Flask", "Sanctified Life Flask",
    ),
    (
        "Small Mana Flask", "Medium Mana Flask", "Large Mana Flask", "Greater Mana Flask",
        "Grand Mana Flask", "Giant Mana Flask", "Colossal Mana Flask", "Sacred Mana Flask",
        "Hallowed Mana Flask", "Sanctified Mana Flask",
    ),
    (
        "Small Hybrid Flask", "Medium Hybrid Flask", "Large Hybrid Flask",
        "Colossal Hybrid Flask", "Sacred Hybrid Flask", "Hallowed Hybrid Flask",
    ),
)

FLASK_TIER_UPGRADE_COUNT = 3

# Lowercased base name -> the exact-cased next-tier base name, flattened
# from _FLASK_TIER_CHAINS for a single dict lookup per record.
_FLASK_NEXT_TIER: dict[str, str] = {
    chain[i].lower(): chain[i + 1] for chain in _FLASK_TIER_CHAINS for i in range(len(chain) - 1)
}


def find_flask_tier_upgrades(conn: sqlite3.Connection) -> list[dict]:
    """Flask base types with enough copies on hand for the tier-upgrade recipe.

    3 flasks of the exact same base name (e.g. "Small Life Flask") -> 1
    flask of the next base type in that family (e.g. "Medium Life
    Flask") -- verified against poedb.tw's Vendor recipe page and
    poewiki.net's more detailed recipe notes (both agree on the tier
    chain and the Divine/Eternal exclusion -- see
    ``_FLASK_TIER_CHAINS``). Doesn't require the 3 inputs to share a
    rarity, and isn't gated by quality at all -- see the module
    docstring for why an earlier revision of this module wrongly
    assumed it needed quality data, and for the one claim here (no
    rarity requirement) that rests on lighter sourcing than the rest.

    Only considers not-corrupted records (matching ``base_name``
    case-insensitively, since OCR/manual text can vary in case).
    Matches on ``base_name`` alone -- already an unambiguous, exact
    flask base name, so no rarity/item_class filter is applied on top.

    **Known gap:** a Magic-rarity flask with rolled affixes will never
    be counted here. ``core.parse_item_text`` has no way to split a
    Magic item's single display line (e.g. "Chemist's Small Life Flask
    of Staunching") back into its base type -- it falls back to the
    bare ``item_class`` ("Life Flasks") instead, for every Magic item,
    not just flasks. An unmodified Magic flask (no affixes, single line
    equal to the bare base name) or a Normal/Rare/Unique flask is
    unaffected and counted correctly.

    Returns one entry per known flask tier that has at least one
    matching record on hand, even when fewer than 3 (so partial
    progress -- "you have 2 of 3" -- is visible, same spirit as
    ``find_full_rare_set_progress``), each with ``base_name``,
    ``next_tier``, ``count``, ``upgrades_possible`` and ``record_ids``.
    """
    rows = conn.execute(
        "SELECT id, base_name FROM records WHERE base_name IS NOT NULL AND (corrupted IS NULL OR corrupted=0)"
    ).fetchall()

    ids_by_base: dict[str, list[int]] = {}
    for row in rows:
        base_lower = row["base_name"].strip().lower()
        if base_lower in _FLASK_NEXT_TIER:
            ids_by_base.setdefault(base_lower, []).append(row["id"])

    results = []
    for chain in _FLASK_TIER_CHAINS:
        for i, name in enumerate(chain[:-1]):
            ids = ids_by_base.get(name.lower(), [])
            if not ids:
                continue
            results.append({
                "base_name": name,
                "next_tier": chain[i + 1],
                "count": len(ids),
                "upgrades_possible": len(ids) // FLASK_TIER_UPGRADE_COUNT,
                "record_ids": ids,
            })
    return results
