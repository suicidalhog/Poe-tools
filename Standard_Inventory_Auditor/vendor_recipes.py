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
- **Quality-currency recipe** (gems/flasks/weapons/armour whose
  combined quality totals >=40% -> a matching currency item) and the
  **flask-upgrade recipe** (3 of the same flask base -> next tier) are
  NOT implemented here: both need a parsed quality percentage, which
  neither the OCR clipboard-text path nor the official-API conversion
  path in this project currently extracts. Documented as a known gap
  rather than guessed at.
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
