"""Crafting-affix suggestions for existing item bases, backed by RePoE.

Scope (phase 1 -- deliberately conservative, see README "Categorização e
sugestão de preço / craft" section for the full rationale):

- Only regular open-crafting affixes (``generation_type`` "prefix" or
  "suffix") on the normal item domain (``domain == "item"``) are
  considered. Uniques, corrupted-only mods, enchantments, cluster jewel
  notables, etc. are out of scope.
- Essence-only mods (``is_essence_only``) are excluded: this module
  never suggests "craft this essence mod" because essences replace the
  whole affix pool, which this module doesn't model.
- No fossils, metacrafts, or Crafting Bench options -- those change the
  eligible mod pool in ways this module doesn't attempt to reason about.
- Stats are shown as their raw RePoE stat id plus numeric min/max range,
  *not* as human-readable PoE text. Turning a stat id into the exact
  in-game wording requires RePoE's ``stat_translations.json``, which has
  real conditional/multi-argument logic (different wording for
  "increased" vs "reduced", singular vs plural, etc.) -- getting that
  wrong would be worse than a slightly technical stat id, so phase 1
  does not attempt it.
- This never reports a probability or a guarantee. A mod showing up
  here means "this mod's spawn weight is non-zero for at least one of
  this base's tags today", i.e. it is possible. It says nothing about
  how *likely* it is relative to every other eligible mod, how the
  current league's mod pool restricts things, or about fossils/essences
  that could change the pool entirely.
- When the item's level is known (``Item Level: N`` parsed from the
  clipboard text -- see ``core.parse_item_text``), mods whose
  ``required_level`` exceeds it are dropped entirely rather than just
  noted. This is *not* the same kind of "possible, but who knows how
  likely" judgment call as spawn weight: a mod's ``required_level`` is
  a hard, deterministic item-level gate in PoE's own crafting system
  (not a character level, despite the field's name reading that way at
  a glance) -- an item below that level genuinely cannot roll the mod,
  full stop, so excluding it is removing something that is not in the
  distribution at all, not hiding something uncertain. When the item
  level isn't known (parsing failed, or the pasted text was
  incomplete), no such filtering happens and every technically-possible
  mod is shown instead, same as before.

Data source -- RePoE (https://github.com/brather1ng/RePoE): data mined
from the game's own files via PyPoE, **never vendored into this repo**.
Every dataset is fetched live from RePoE's GitHub raw content and cached
locally (``craft_data_cache`` table) for ``CACHE_HOURS`` hours, because
this is reference data tied to game patches, not live market data -- it
does not need poe.ninja's ~15-minute freshness, and the minified
datasets this module fetches (``mods.min.json`` is ~15 MB,
``base_items.min.json`` ~2 MB) are too large to re-download on every
click.
"""
from __future__ import annotations

import json
import sqlite3
import urllib.request
from datetime import datetime, timedelta, timezone
from typing import Callable

REPOE_RAW_BASE = "https://raw.githubusercontent.com/brather1ng/RePoE/master/RePoE/data"
DATASET_FILES = {
    "mods": "mods.min.json",
    "base_items": "base_items.min.json",
    "item_classes": "item_classes.min.json",
}
CACHE_HOURS = 24
USER_AGENT = (
    "Standard-Inventory-Auditor/0.3 (+https://github.com/suicidalhog/Poe-tools; "
    "contact: repo issues) fetching RePoE reference data (https://github.com/brather1ng/RePoE)"
)

# Only these generate via the normal open-crafting affix pool. Unique,
# corrupted, enchantment, etc. mods are out of scope for phase 1.
_ELIGIBLE_GENERATION_TYPES = {"prefix", "suffix"}
_ITEM_DOMAIN = "item"

# In-process memo so a single GUI session doesn't re-parse a 15 MB JSON
# payload on every button click; keyed by (dataset, fetched_at) so a
# fresh fetch (different fetched_at) always invalidates it.
_parsed_cache: dict[str, tuple[str, dict]] = {}


def ensure_craft_cache_table(conn: sqlite3.Connection) -> None:
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS craft_data_cache (
            dataset TEXT PRIMARY KEY,
            fetched_at TEXT NOT NULL,
            payload TEXT NOT NULL
        )
        """
    )
    conn.commit()


def _http_get_json(url: str) -> dict:
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(request, timeout=30) as response:
        return json.loads(response.read().decode("utf-8"))


def _cached_payload(conn: sqlite3.Connection, dataset: str) -> dict | None:
    row = conn.execute(
        "SELECT fetched_at, payload FROM craft_data_cache WHERE dataset=?", (dataset,)
    ).fetchone()
    if row is None:
        return None
    fetched_at = datetime.fromisoformat(row["fetched_at"])
    if fetched_at.tzinfo is None:
        fetched_at = fetched_at.replace(tzinfo=timezone.utc)
    if datetime.now(timezone.utc) - fetched_at > timedelta(hours=CACHE_HOURS):
        return None
    memo = _parsed_cache.get(dataset)
    if memo is not None and memo[0] == row["fetched_at"]:
        return memo[1]
    parsed = json.loads(row["payload"])
    _parsed_cache[dataset] = (row["fetched_at"], parsed)
    return parsed


def _store_payload(conn: sqlite3.Connection, dataset: str, payload: dict) -> None:
    fetched_at = datetime.now(timezone.utc).isoformat()
    conn.execute(
        """
        INSERT INTO craft_data_cache (dataset, fetched_at, payload) VALUES (?, ?, ?)
        ON CONFLICT(dataset) DO UPDATE SET fetched_at=excluded.fetched_at, payload=excluded.payload
        """,
        (dataset, fetched_at, json.dumps(payload)),
    )
    conn.commit()
    _parsed_cache[dataset] = (fetched_at, payload)


def get_dataset(
    conn: sqlite3.Connection, dataset: str, *,
    force_refresh: bool = False, fetch_fn: Callable[[str], dict] | None = None,
) -> dict:
    """Return the cached or freshly-fetched RePoE dataset (``"mods"`` or ``"base_items"``).

    ``fetch_fn`` defaults to ``None`` and is resolved to the module-level
    ``_http_get_json`` inside the function body (not as a default
    argument value) so tests/callers can monkeypatch
    ``craft_lookup._http_get_json`` even when they don't explicitly pass
    ``fetch_fn`` -- see the equivalent note in ``price_lookup.get_overview``.
    """
    if fetch_fn is None:
        fetch_fn = _http_get_json
    if dataset not in DATASET_FILES:
        raise ValueError(f"unknown RePoE dataset {dataset!r}")
    ensure_craft_cache_table(conn)
    if not force_refresh:
        cached = _cached_payload(conn, dataset)
        if cached is not None:
            return cached
    url = f"{REPOE_RAW_BASE}/{DATASET_FILES[dataset]}"
    payload = fetch_fn(url)
    _store_payload(conn, dataset, payload)
    return payload


def _is_real_base_entry(entry: dict) -> bool:
    """Filter out RePoE's internal/placeholder base-item rows.

    Roughly 1 in 10 entries in ``base_items.json`` have an empty
    ``name`` (internal-only rows never shown as a real base type) --
    these can never match a name a player would actually see, so they're
    excluded up front rather than silently "matching" nothing later.
    """
    return bool((entry.get("name") or "").strip())


def find_base_entries(base_items: dict, base_name: str) -> dict:
    """Find the RePoE base-item entry/entries matching ``base_name``.

    Returns a dict with:
    - ``"candidates"``: list of matching entries (after filtering out
      placeholder rows).
    - ``"ambiguous"``: True when more than one *distinct* base survives
      filtering (RePoE has ~340 duplicate base names, mostly talismans
      and watchstones with several near-identical tiers sharing a
      display name) -- callers should union tags across candidates and
      say so, rather than silently picking one.

    Prefers entries that are ``release_state == "released"`` and don't
    carry the ``not_for_sale`` tag (which resolves the common case --
    e.g. the "Leather Belt" name is shared by the normal base and an
    unplayable Synthesis/league-only "Royale" variant) without
    guessing when that heuristic doesn't narrow it down to exactly one.
    """
    target = base_name.strip().lower()
    all_matches = [
        entry for entry in base_items.values()
        if _is_real_base_entry(entry) and (entry.get("name") or "").strip().lower() == target
    ]
    if len(all_matches) <= 1:
        return {"candidates": all_matches, "ambiguous": False}
    preferred = [
        entry for entry in all_matches
        if entry.get("release_state") == "released" and "not_for_sale" not in (entry.get("tags") or [])
    ]
    if len(preferred) == 1:
        return {"candidates": preferred, "ambiguous": False}
    # Either several candidates survive the preference filter, or none
    # do (e.g. every match happens to be tagged not_for_sale) -- in both
    # cases we can't silently pick one, so fall back to the full match
    # set and flag it as ambiguous.
    return {"candidates": all_matches, "ambiguous": True}


def resolve_item_class_name(
    conn: sqlite3.Connection, base_type_name: str, *,
    fetch_fn: Callable[[str], dict] | None = None, force_refresh: bool = False,
) -> str | None:
    """Look up the human-readable "Item Class:" string for a base type name.

    Some item sources (notably the official GGG API -- see
    ``ggg_item_convert.py``) give an exact base type name (``baseType``)
    but no item-class string the way PoE's own clipboard export does
    (there is no "Item Class:" line to parse). RePoE's ``base_items``
    dataset has an ``item_class`` key per entry (e.g. ``"Belt"``), and
    its separate ``item_classes`` dataset maps that internal key to the
    exact display name PoE's clipboard text uses (e.g. ``"Belts"``) --
    verified against real RePoE data while building this function:
    ``base_items["Metadata/.../BeltStr1"]["item_class"] == "Belt"`` and
    ``item_classes["Belt"]["name"] == "Belts"``.

    Returns ``None`` (never a guess) when the base type isn't found at
    all, or is found but its ``item_class`` key isn't in the
    ``item_classes`` dataset.
    """
    base_items = get_dataset(conn, "base_items", fetch_fn=fetch_fn, force_refresh=force_refresh)
    found = find_base_entries(base_items, base_type_name)
    if not found["candidates"]:
        return None
    class_key = found["candidates"][0].get("item_class")
    if not class_key:
        return None
    item_classes = get_dataset(conn, "item_classes", fetch_fn=fetch_fn, force_refresh=force_refresh)
    entry = item_classes.get(class_key)
    if not entry:
        return None
    return entry.get("name")


def _is_mod_eligible(mod: dict, base_tags: set[str]) -> int | None:
    """Return the matched spawn weight if ``mod`` can spawn on a base with ``base_tags``, else None.

    Crucially, a mod's ``spawn_weights`` list enumerates *every* tag it
    knows about, including ones where it explicitly does **not**
    spawn (``weight: 0``) -- e.g. a str-armour-only suffix still lists
    ``{"tag": "belt", "weight": 0}``. So a tag merely *appearing* in
    spawn_weights is not eligibility; the matched tag's weight must be
    greater than zero. (Verified against RePoE's real mods.min.json
    while building this module -- e.g. "AdditionalPhysicalDamageReduction1"
    lists "belt" at weight 0 and only str_armour tags above 0.)
    """
    best = None
    for entry in mod.get("spawn_weights", []):
        if entry.get("tag") in base_tags:
            weight = entry.get("weight", 0)
            if weight > 0 and (best is None or weight > best):
                best = weight
    return best


def eligible_mods(mods: dict, base_tags: set[str], *, item_level: int | None = None) -> list[dict]:
    """Return every prefix/suffix mod eligible on a base with ``base_tags``.

    When ``item_level`` is given, mods whose ``required_level`` exceeds
    it are excluded -- this is a hard item-level gate in PoE's crafting
    system, not a "maybe" (see the module docstring). When
    ``item_level`` is ``None``, no such filtering happens.

    Each result dict: ``mod_id``, ``name``, ``generation_type``
    ("prefix"/"suffix"), ``required_level``, ``spawn_weight`` (the
    matched tag's raw weight -- a relative figure, not a probability),
    ``groups`` (mods sharing a group can't roll together, but phase 1
    doesn't dedupe by this -- it's shown for reference), and ``stats``
    (list of ``{"stat_id", "min", "max"}`` -- raw RePoE stat ids, not
    translated game text; see the module docstring).
    """
    results = []
    for mod_id, mod in mods.items():
        if mod.get("domain") != _ITEM_DOMAIN:
            continue
        if mod.get("generation_type") not in _ELIGIBLE_GENERATION_TYPES:
            continue
        if mod.get("is_essence_only"):
            continue
        weight = _is_mod_eligible(mod, base_tags)
        if weight is None:
            continue
        required_level = mod.get("required_level", 0)
        if item_level is not None and required_level > item_level:
            continue
        results.append({
            "mod_id": mod_id,
            "name": mod.get("name") or "",
            "generation_type": mod["generation_type"],
            "required_level": required_level,
            "spawn_weight": weight,
            "groups": mod.get("groups", []),
            "stats": [
                {"stat_id": s.get("id"), "min": s.get("min"), "max": s.get("max")}
                for s in mod.get("stats", [])
            ],
        })
    results.sort(key=lambda m: (m["required_level"], m["name"]))
    return results


def suggest_crafts(
    conn: sqlite3.Connection, *, base_name: str | None, item_level: int | None = None,
    fetch_fn: Callable[[str], dict] | None = None, force_refresh: bool = False,
) -> dict:
    """Suggest possible prefix/suffix affixes for an item base.

    ``item_level``, when given, excludes mods whose ``required_level``
    exceeds it (a hard gate, not a "maybe" -- see ``eligible_mods``).
    Leave it ``None`` when the item's level isn't known; the result
    says whether the filter was applied so callers never have to guess
    from the mod counts alone.

    Always returns a dict with a ``status`` key:

    - ``"sem_base"``: no base name to look up (parsing failed/incomplete).
    - ``"base_nao_encontrada"``: no RePoE base-item entry has this exact
      name -- could be a unique-only base, a name typo from OCR, or a
      very new/renamed base RePoE hasn't picked up yet.
    - ``"ok"``: ``prefixes`` and ``suffixes`` (lists from
      ``eligible_mods``) are populated. ``ambiguous`` is True when more
      than one distinct RePoE base shares this name -- in that case the
      lists are the *union* of mods eligible on any matching variant,
      which can overstate what's possible on the specific item you
      have. ``candidate_count`` says how many base entries were unioned.
      ``item_level`` echoes the value passed in and
      ``item_level_filter_applied`` is ``True`` only when it was not
      ``None`` (i.e. the lists above have already been narrowed by it).
    """
    if not base_name:
        return {"status": "sem_base"}
    base_items = get_dataset(conn, "base_items", fetch_fn=fetch_fn, force_refresh=force_refresh)
    found = find_base_entries(base_items, base_name)
    if not found["candidates"]:
        return {"status": "base_nao_encontrada"}
    base_tags: set[str] = set()
    for entry in found["candidates"]:
        base_tags.update(entry.get("tags", []))
    mods = get_dataset(conn, "mods", fetch_fn=fetch_fn, force_refresh=force_refresh)
    all_mods = eligible_mods(mods, base_tags, item_level=item_level)
    return {
        "status": "ok",
        "ambiguous": found["ambiguous"],
        "candidate_count": len(found["candidates"]),
        "item_level": item_level,
        "item_level_filter_applied": item_level is not None,
        "prefixes": [m for m in all_mods if m["generation_type"] == "prefix"],
        "suffixes": [m for m in all_mods if m["generation_type"] == "suffix"],
    }
