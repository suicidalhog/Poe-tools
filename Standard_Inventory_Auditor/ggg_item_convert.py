"""Convert one official-API item JSON object into this app's record fields.

Why this exists: the project already has a fully-tested pipeline that
turns PoE's own Ctrl+C clipboard text into a database record
(``core.parse_item_text`` -> ``core.classify_item`` -> everything in
``craft_lookup``/``price_lookup`` that reads ``rarity``/``item_class``/
``item_level`` off a record). Rather than writing a second, parallel
classification path for API-sourced items (and risking the two drifting
apart), this module *synthesizes* PoE-clipboard-style text from the
API's structured JSON and feeds it through that same pipeline via
``core.ingest_api_item``.

Field mapping, verified against GGG's own API reference
(https://www.pathofexile.com/developer/docs/reference, fetched live
while building this), not assumed from memory:

- ``rarity`` (string) only documented to cover Normal/Magic/Rare/Unique.
  Gems, Currency, Divination Cards and Quest items aren't "rare" or
  "unique" in the player sense and the docs don't say whether they even
  carry this field, so :func:`resolve_rarity` falls back to the
  deprecated-but-still-useful numeric ``frameType`` field for exactly
  those four additional, unambiguously-documented values. Anything else
  (Foil, Supporter Foil, Necropolis, Gold, Breach Skill, or any future
  frameType this project hasn't seen) is left as ``None`` rather than
  guessed -- the item still gets ingested and is visible in the
  catalog, just without a rarity/category.
- There is no "Item Class:" equivalent field on the API's Item object
  at all (confirmed on the same reference page). ``baseType`` (the
  exact, always-present base type name) is looked up against RePoE via
  ``craft_lookup.resolve_item_class_name`` instead, which is more
  reliable than the "Item Class:" line OCR sometimes mangles or a
  screenshot crops out.
- ``name`` is only populated for Rare/Unique items (the player-chosen
  or randomly-generated flavour name); for everything else the full
  display text is ``typeLine`` (already includes any rolled Magic
  prefix/suffix wording, e.g. "Heavy Belt of the Fox").
- Quality is a ``properties`` entry, not a top-level field -- confirmed
  against multiple real API/trade-API item payloads quoted by
  independent third-party API clients/tools while building this (the
  official reference page itself doesn't give a worked example): a
  property named exactly ``"Quality"`` with ``values`` shaped like
  ``[["+20%", 1]]`` (the percentage, as a signed string, in the first
  element of the first value pair). A split-quality item (e.g. "Quality
  (Attack Modifiers)") uses the same shape under a longer name, so
  :func:`extract_quality_percent` matches any property name starting
  with "Quality", not just the exact string, mirroring
  ``core.parse_item_text``'s own split-quality handling. Rather than
  threading this through as a separate structured field the way
  ``identified``/``corrupted``/``stack_size`` are, it's synthesized as a
  "Quality: +20% (augmented)" text line and left to the same
  ``core.parse_item_text`` regex that already reads quality off
  real clipboard text -- one parsing path for both sources, same as
  ``item_level`` already works.
"""
from __future__ import annotations

import re
import sqlite3
from typing import Callable

import craft_lookup as cl

# Numeric, GGG-deprecated FrameType values that unambiguously identify a
# rarity the "rarity" string field doesn't cover. Values not listed here
# (Prophecy/legacy, Foil, Supporter Foil, Necropolis, Gold, Breach Skill)
# are deliberately left unmapped -- see module docstring.
_FRAME_TYPE_FALLBACK_RARITY = {
    4: "Gem",
    5: "Currency",
    6: "Divination Card",
    7: "Quest Item",
}


def resolve_rarity(item: dict) -> str | None:
    """Return this item's rarity as one of PoE's own clipboard strings, or None."""
    rarity = item.get("rarity")
    if rarity:
        return str(rarity)
    frame_type = item.get("frameType")
    if isinstance(frame_type, int):
        return _FRAME_TYPE_FALLBACK_RARITY.get(frame_type)
    return None


def _mod_texts(value) -> list[str]:
    """Normalize a mods field that may be a list of strings or of ItemMod objects.

    GGG's reference lists ``implicitMods``/``explicitMods``/``veiledMods``
    as arrays of an ``ItemMod`` object (with a ``description`` field) but
    ``enchantMods``/``runeMods``/``scourgeMods``/``crucibleMods``/
    ``cosmeticMods``/``bondedMods``/``utilityMods`` as plain arrays of
    string -- this handles either shape without assuming one.
    """
    if not isinstance(value, list):
        return []
    texts = []
    for entry in value:
        if isinstance(entry, str) and entry.strip():
            texts.append(entry.strip())
        elif isinstance(entry, dict) and entry.get("description"):
            texts.append(str(entry["description"]).strip())
    return texts


def extract_quality_percent(item: dict) -> int | None:
    """Read an item's quality percentage off its ``properties`` array.

    Returns ``None`` (never ``0``) when there's no recognisable Quality
    property at all -- an item with no quality isn't the same as an item
    verified to have exactly 0% quality, and this never guesses the
    difference.
    """
    for prop in item.get("properties") or []:
        if not isinstance(prop, dict):
            continue
        name = prop.get("name")
        if not isinstance(name, str) or not name.lower().startswith("quality"):
            continue
        values = prop.get("values")
        if not isinstance(values, list) or not values:
            continue
        first_value = values[0]
        if not isinstance(first_value, (list, tuple)) or not first_value:
            continue
        match = re.search(r"([+-]?\d+)", str(first_value[0]))
        if match:
            return int(match.group(1))
    return None


def synthesize_item_text(item: dict, *, item_class_name: str | None, rarity: str | None) -> str:
    """Build PoE-clipboard-style text from a GGG API item JSON object.

    Not a byte-for-bit reproduction of the real in-game export (no
    attempt at exact property/requirement formatting) -- just enough of
    the real layout for ``core.parse_item_text`` to extract the same
    fields it would from a real paste: rarity, name, base, item class,
    item level, explicit/implicit mod text.
    """
    lines: list[str] = []
    if item_class_name:
        lines.append(f"Item Class: {item_class_name}")
    lines.append(f"Rarity: {rarity or 'Unknown'}")

    name = (item.get("name") or "").strip()
    type_line = (item.get("typeLine") or "").strip()
    base_type = (item.get("baseType") or "").strip()

    if name:
        lines.append(name)
        if base_type:
            lines.append(base_type)
    else:
        lines.append(type_line or base_type or "(sem nome)")

    lines.append("--------")
    ilvl = item.get("ilvl")
    if isinstance(ilvl, int):
        lines.append(f"Item Level: {ilvl}")

    quality = extract_quality_percent(item)
    if quality is not None:
        sign = "+" if quality >= 0 else ""
        lines.append(f"Quality: {sign}{quality}% (augmented)")

    if item.get("identified") is False:
        lines.append("Unidentified")

    stack_size = item.get("stackSize")
    if isinstance(stack_size, int):
        max_stack = item.get("maxStackSize")
        lines.append(
            f"Stack Size: {stack_size}/{max_stack}" if isinstance(max_stack, int)
            else f"Stack Size: {stack_size}"
        )

    enchant = _mod_texts(item.get("enchantMods"))
    implicit = _mod_texts(item.get("implicitMods"))
    explicit = _mod_texts(item.get("explicitMods"))

    if enchant:
        lines.append("--------")
        lines.extend(enchant)
    if implicit:
        lines.append("--------")
        lines.extend(implicit)
    if explicit:
        lines.append("--------")
        lines.extend(explicit)

    if item.get("corrupted"):
        lines.append("--------")
        lines.append("Corrupted")

    return "\n".join(lines)


def convert_item(
    conn: sqlite3.Connection, item: dict, *,
    fetch_fn: Callable[[str], dict] | None = None,
) -> dict:
    """Convert one API item JSON object into ``core.ingest_api_item`` kwargs.

    Returns ``item_text``, ``identified``, ``corrupted``, ``stack_size``
    and ``ggg_item_id`` -- everything ``ingest_api_item`` needs *except*
    ``record_path``/``source_tab``/``league``, which depend on *where*
    this item came from (which stash tab, which character/slot), not on
    the item itself, so the caller (``ggg_sync.py``) supplies those.
    """
    rarity = resolve_rarity(item)
    base_type = (item.get("baseType") or "").strip()
    item_class_name = (
        cl.resolve_item_class_name(conn, base_type, fetch_fn=fetch_fn) if base_type else None
    )
    item_text = synthesize_item_text(item, item_class_name=item_class_name, rarity=rarity)
    return {
        "item_text": item_text,
        "identified": item.get("identified") if isinstance(item.get("identified"), bool) else None,
        "corrupted": bool(item.get("corrupted")) if "corrupted" in item else None,
        "stack_size": item.get("stackSize") if isinstance(item.get("stackSize"), int) else None,
        "ggg_item_id": item.get("id"),
    }
