"""Crafting-affix suggestions for existing item bases, backed by RePoE.

Scope (phase 1 -- deliberately conservative, see README "Categorização e
sugestão de preço / craft" section for the full rationale):

- Only regular open-crafting affixes (``generation_type`` "prefix" or
  "suffix") on the normal item domain (``domain == "item"``) are
  considered. Uniques, corrupted-only mods, enchantments, cluster jewel
  notables, etc. are out of scope.
- Essence-only mods (``is_essence_only``) are excluded from
  ``eligible_mods``/``suggest_crafts`` -- an essence's guaranteed mod
  isn't part of the normal open-affix pool. They get their own
  deterministic lookup instead: ``suggest_essence_options`` reads
  RePoE's ``essences.min.json``, which maps each essence directly to
  the exact mod_id it forces per item class (e.g. using "Muttering
  Essence of Anger" on a Belt always forces mod_id "FireResist2" --
  verified against a live fetch of the real dataset). This is reported
  as a guaranteed fact, never a probability, because essence crafting
  genuinely is deterministic for that one slot. ``item_level_restriction``
  on each essence entry is reported as-is but **not used as a filter**:
  community sources disagree on whether it's a minimum or a maximum
  item-level gate (unlike ``required_level`` elsewhere, which is
  unambiguous), and this module would rather show an unfiltered number
  than silently apply a filter in the wrong direction.
- Crafting Bench options (Jun/Niko/etc.) that add a fixed, always-available
  explicit mod (RePoE's ``crafting_bench_options.min.json``,
  ``actions.add_explicit_mod``) are covered by
  ``suggest_bench_crafts`` -- these are a deterministic catalog filtered
  by item class, not a weighted roll, so "available" here really does
  mean guaranteed-obtainable (for the currency cost shown) rather than
  "possible". Bench options that aren't about adding an explicit mod
  (socket count/colour/links, enchantments, removing a crafted mod) are
  out of scope -- this module is about which *affix* you could get, not
  every bench action that exists.
- Fossils (``suggest_fossil_effects``) are modeled only as far as can be
  said without guessing at GGG's exact internal weight-combination
  formula: a fossil's ``forced_mods`` (guaranteed additions) and
  ``allowed_tags``/``forbidden_tags`` (a hard yes/no on whether the
  fossil can even be used on this base at all) are both deterministic
  facts from RePoE's real data and are reported as such. Its
  ``positive_mod_weights``/``negative_mod_weights`` only tag each
  otherwise-eligible mod as "boosted"/"suppressed"/"unaffected" based on
  whether the mod's own ``implicit_tags`` intersect them -- this is
  intentionally qualitative, never a recomputed spawn weight or
  probability, because the precise arithmetic poe.ninja/the game client
  uses to combine these into an actual chance isn't documented anywhere
  this module could verify live.
- Metacrafts beyond the above (multimod, "can't roll attack/caster
  modifiers" as a craft rather than a fossil tag, etc.) aren't modeled.
- Each stat's raw RePoE stat id plus numeric min/max range is always
  kept (``eligible_mods``'s ``stats`` field, unchanged). Separately,
  ``suggest_crafts`` also attaches a best-effort human-readable
  translation (``translated_lines``) using RePoE's own
  ``stat_translations.min.json`` -- the same data and condition/handler
  logic the game itself uses to turn a stat id + value into text (e.g.
  turning the two stats "minimum added fire damage" and "maximum added
  fire damage" into one line, "Adds 1-10 to 20-50 Fire Damage"). This
  module only recognizes a conservative subset of RePoE's
  ``index_handlers`` (see ``_SUPPORTED_INDEX_HANDLERS``); when a
  translation can't be confidently produced -- an unrecognized handler,
  no matching condition, or a value/format mismatch -- ``text`` is
  ``None`` for that group and callers must show the raw stat id(s) +
  range instead. Never guess at a translation: a wrong-but-authoritative-
  looking mod description is worse than a technical stat id.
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
    "stat_translations": "stat_translations.min.json",
    "essences": "essences.min.json",
    "fossils": "fossils.min.json",
    "crafting_bench_options": "crafting_bench_options.min.json",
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
    doesn't dedupe by this -- it's shown for reference), ``implicit_tags``
    (the mod's own semantic tags, e.g. "attack"/"caster"/"fire" -- kept
    mainly so ``suggest_fossil_effects`` can match them against a
    fossil's positive/negative_mod_weights; not used for eligibility
    here), and ``stats`` (list of ``{"stat_id", "min", "max"}`` -- raw
    RePoE stat ids, not translated game text; see the module docstring).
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
            "implicit_tags": mod.get("implicit_tags", []),
            "stats": [
                {"stat_id": s.get("id"), "min": s.get("min"), "max": s.get("max")}
                for s in mod.get("stats", [])
            ],
        })
    results.sort(key=lambda m: (m["required_level"], m["name"]))
    return results


# Only these RePoE index_handlers are recognized. Anything else makes a
# translation attempt return None rather than risk a silently wrong
# number (e.g. a handler added in a later game version this dataset
# snapshot doesn't yet reflect, or an obscure one never seen in
# practice). Verified live against a real stat_translations.min.json
# fetch while building this, not assumed from memory.
_SUPPORTED_INDEX_HANDLERS: dict[str, Callable[[float], float]] = {
    "negate": lambda v: -v,
    "double": lambda v: v * 2,
    "negate_and_double": lambda v: -v * 2,
    "multiply_by_four": lambda v: v * 4,
    "divide_by_one_hundred": lambda v: v / 100,
    "divide_by_ten_1dp_if_required": lambda v: v / 10,
    "milliseconds_to_seconds": lambda v: v / 1000,
    "milliseconds_to_seconds_2dp": lambda v: v / 1000,
    "per_minute_to_per_second": lambda v: v / 60,
    "per_minute_to_per_second_2dp_if_required": lambda v: v / 60,
}

_MAX_TRANSLATION_GROUP = 4  # the longest "ids" list observed in RePoE's own data


def build_stat_translation_index(stat_translations: list[dict]) -> dict[tuple[str, ...], dict]:
    """Index RePoE's ``stat_translations`` entries by their exact id tuple.

    When two entries share the same id tuple (rare), the first one
    encountered wins -- RePoE lists entries in the order the game's own
    data does, and silently overwriting an earlier match with a later,
    possibly-edge-case one is riskier than just keeping the first.
    """
    index: dict[tuple[str, ...], dict] = {}
    for entry in stat_translations:
        key = tuple(entry.get("ids", []))
        if key and key not in index:
            index[key] = entry
    return index


def _apply_index_handlers(value: float, handlers: list[str]) -> float | None:
    """Apply a chain of RePoE index handlers to a raw stat value.

    Returns ``None`` the moment an unrecognized handler is hit --
    callers must treat that as "can't confidently translate this",
    never substitute the untransformed value and pretend it's right.
    """
    result = value
    for handler in handlers:
        fn = _SUPPORTED_INDEX_HANDLERS.get(handler)
        if fn is None:
            return None
        result = fn(result)
    return result


def _format_translated_number(value: float) -> str:
    if float(value).is_integer():
        return str(int(value))
    return f"{value:.2f}".rstrip("0").rstrip(".")


def _translation_condition_matches(condition: dict, min_value: float, max_value: float) -> bool:
    if "min" in condition and min_value < condition["min"]:
        return False
    if "max" in condition and max_value > condition["max"]:
        return False
    return True


def _render_translation_variant(variant: dict, values: list[tuple[float, float]]) -> str | None:
    conditions = variant.get("condition", [])
    formats = variant.get("format", [])
    handlers_list = variant.get("index_handlers", [])
    if not (len(conditions) == len(formats) == len(handlers_list) == len(values)):
        return None
    if not all(_translation_condition_matches(c, v[0], v[1]) for c, v in zip(conditions, values)):
        return None

    placeholder_texts = []
    for (min_v, max_v), fmt, handlers in zip(values, formats, handlers_list):
        if fmt == "ignore":
            placeholder_texts.append("")
            continue
        transformed_min = _apply_index_handlers(min_v, handlers)
        transformed_max = _apply_index_handlers(max_v, handlers)
        if transformed_min is None or transformed_max is None:
            return None
        low, high = sorted((transformed_min, transformed_max))
        text = (
            _format_translated_number(low) if low == high
            else f"{_format_translated_number(low)}-{_format_translated_number(high)}"
        )
        if fmt == "+#" and low >= 0:
            text = f"+{text}"
        placeholder_texts.append(text)

    try:
        return variant["string"].format(*placeholder_texts)
    except (IndexError, KeyError):
        return None


def translate_stat_group(
    translation_index: dict[tuple[str, ...], dict], stat_ids: tuple[str, ...], values: list[tuple[float, float]],
) -> str | None:
    """Render one combined translated line for ``stat_ids`` taken together.

    Returns ``None`` when this exact id combination has no RePoE
    translation entry, or when no candidate English variant's
    condition/handler combination can be confidently rendered --
    callers must fall back to the raw stat id(s) + numeric range.
    """
    entry = translation_index.get(stat_ids)
    if entry is None:
        return None
    for variant in entry.get("English", []):
        rendered = _render_translation_variant(variant, values)
        if rendered is not None:
            return rendered
    return None


def translate_mod_stats(translation_index: dict[tuple[str, ...], dict], stats: list[dict]) -> list[dict]:
    """Group and translate a mod's ordered ``stats`` list into display lines.

    Some mods are only translatable as a *group* of consecutive stats,
    not stat-by-stat -- most commonly "Adds # to # <Damage Type>
    Damage", which RePoE represents as two separate stats (a minimum-
    and a maximum-added-damage id) combined into one line. This greedily
    tries the longest matching consecutive group first (RePoE's own
    data never combines more than a handful of ids), then shorter
    groups, then falls back to a single untranslated stat.

    Returns a list of ``{"stat_ids": [...], "text": str | None}`` --
    ``text`` is ``None`` when no translation could be confidently
    produced for that group, in which case the caller should show the
    raw stat id(s) and numeric range(s) instead, exactly as before this
    feature existed.
    """
    lines = []
    i = 0
    n = len(stats)
    while i < n:
        matched = False
        for length in range(min(_MAX_TRANSLATION_GROUP, n - i), 0, -1):
            group = stats[i:i + length]
            stat_ids = tuple(s["stat_id"] for s in group)
            values = [(s["min"], s["max"]) for s in group]
            text = translate_stat_group(translation_index, stat_ids, values)
            if text is not None:
                lines.append({"stat_ids": list(stat_ids), "text": text})
                i += length
                matched = True
                break
        if not matched:
            single = stats[i]
            lines.append({"stat_ids": [single["stat_id"]], "text": None})
            i += 1
    return lines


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
    stat_translations = get_dataset(conn, "stat_translations", fetch_fn=fetch_fn, force_refresh=force_refresh)
    translation_index = build_stat_translation_index(stat_translations)
    for mod in all_mods:
        mod["translated_lines"] = translate_mod_stats(translation_index, mod["stats"])
    return {
        "status": "ok",
        "ambiguous": found["ambiguous"],
        "candidate_count": len(found["candidates"]),
        "item_level": item_level,
        "item_level_filter_applied": item_level is not None,
        "prefixes": [m for m in all_mods if m["generation_type"] == "prefix"],
        "suffixes": [m for m in all_mods if m["generation_type"] == "suffix"],
    }


def _resolve_mod_details(mods: dict, mod_id: str, translation_index: dict[tuple[str, ...], dict]) -> dict | None:
    """Resolve a bare RePoE mod_id into the same shape ``eligible_mods`` produces.

    Used for mods that are *named directly* by something other than the
    normal spawn-weight pool (an essence's forced mod, a fossil's
    ``forced_mods``, a Crafting Bench option's ``add_explicit_mod``) --
    these still need the same name/stats/translation treatment, just
    without going through ``eligible_mods``'s spawn-weight matching.
    Returns ``None`` if ``mod_id`` isn't a real key in the mods dataset
    (never invents a name/range for an id that doesn't resolve).
    """
    mod = mods.get(mod_id)
    if mod is None:
        return None
    stats = [{"stat_id": s.get("id"), "min": s.get("min"), "max": s.get("max")} for s in mod.get("stats", [])]
    return {
        "mod_id": mod_id,
        "name": mod.get("name") or "",
        "generation_type": mod.get("generation_type"),
        "required_level": mod.get("required_level", 0),
        "groups": mod.get("groups", []),
        "implicit_tags": mod.get("implicit_tags", []),
        "stats": stats,
        "translated_lines": translate_mod_stats(translation_index, stats),
    }


def suggest_essence_options(
    conn: sqlite3.Connection, *, base_name: str | None,
    fetch_fn: Callable[[str], dict] | None = None, force_refresh: bool = False,
) -> dict:
    """List every essence that has a guaranteed mod for this item base.

    Unlike ``suggest_crafts``, this is not a "possible" list -- RePoE's
    ``essences.min.json`` maps each essence directly to the exact
    mod_id it forces per item class (verified live: using "Muttering
    Essence of Anger" on a Belt always forces mod_id "FireResist2"), so
    every entry here is a guaranteed outcome, not a spawn-weight maybe.

    Always returns a dict with a ``status`` key:

    - ``"sem_base"``: no base name to look up.
    - ``"base_nao_encontrada"``: no RePoE base-item entry has this name.
    - ``"ok"``: ``options`` is populated (see below). ``ambiguous``/
      ``candidate_count`` mirror ``suggest_crafts``.

    Each ``options`` entry: ``essence_name``, ``item_class`` (which of
    the base's item classes this guarantee applies to -- relevant when
    ``ambiguous`` is True and different candidate bases have different
    item classes), ``tier`` (RePoE's own essence tier number, higher is
    stronger), ``is_corruption_only`` (a handful of essences, e.g.
    "Essence of Hysteria", are only obtained by corrupting an item
    rather than found directly -- still a real, usable guarantee once
    you have one), ``item_level_restriction`` (reported as-is from
    RePoE, **not applied as a filter** -- see the module docstring for
    why), and ``forced_mod`` (the guaranteed mod, same shape as
    ``eligible_mods``'s entries via ``_resolve_mod_details``).

    "Remnant of Corruption" (the one essences.min.json entry with no
    ``mods`` at all -- it's not a real mod-granting essence) is skipped
    entirely rather than shown with an empty forced_mod.
    """
    if not base_name:
        return {"status": "sem_base"}
    base_items = get_dataset(conn, "base_items", fetch_fn=fetch_fn, force_refresh=force_refresh)
    found = find_base_entries(base_items, base_name)
    if not found["candidates"]:
        return {"status": "base_nao_encontrada"}
    item_classes = sorted({entry.get("item_class") for entry in found["candidates"] if entry.get("item_class")})
    essences = get_dataset(conn, "essences", fetch_fn=fetch_fn, force_refresh=force_refresh)
    mods = get_dataset(conn, "mods", fetch_fn=fetch_fn, force_refresh=force_refresh)
    stat_translations = get_dataset(conn, "stat_translations", fetch_fn=fetch_fn, force_refresh=force_refresh)
    translation_index = build_stat_translation_index(stat_translations)
    options = []
    for essence in essences.values():
        essence_mods = essence.get("mods") or {}
        if not essence_mods:
            continue
        for item_class in item_classes:
            mod_id = essence_mods.get(item_class)
            if mod_id is None:
                continue
            forced_mod = _resolve_mod_details(mods, mod_id, translation_index)
            if forced_mod is None:
                continue
            essence_type = essence.get("type") or {}
            options.append({
                "essence_name": essence.get("name") or "",
                "item_class": item_class,
                "tier": essence_type.get("tier", 0),
                "is_corruption_only": bool(essence_type.get("is_corruption_only")),
                "item_level_restriction": essence.get("item_level_restriction"),
                "forced_mod": forced_mod,
            })
    options.sort(key=lambda o: (o["tier"], o["essence_name"], o["item_class"]))
    return {
        "status": "ok",
        "ambiguous": found["ambiguous"],
        "candidate_count": len(found["candidates"]),
        "options": options,
    }


def suggest_bench_crafts(
    conn: sqlite3.Connection, *, base_name: str | None,
    fetch_fn: Callable[[str], dict] | None = None, force_refresh: bool = False,
) -> dict:
    """List every Crafting Bench option that adds a fixed explicit mod to this base.

    Unlike the open-affix pool, a Crafting Bench craft (Jun, Niko, etc.)
    isn't a weighted roll -- RePoE's ``crafting_bench_options.min.json``
    entries with an ``add_explicit_mod`` action are a fixed catalog,
    filtered only by item class and (in the real game) whether a
    matching affix slot is free and the cost is paid. So "available
    here" means guaranteed-obtainable for the cost shown, not "possible"
    -- same deterministic spirit as ``suggest_essence_options``.

    Bench entries for anything other than adding an explicit mod
    (socket count/colour/links, enchantments, removing a crafted mod)
    are out of scope and never appear here (see module docstring).

    Always returns a dict with a ``status`` key:

    - ``"sem_base"``: no base name to look up.
    - ``"base_nao_encontrada"``: no RePoE base-item entry has this name.
    - ``"ok"``: ``options`` populated. ``ambiguous``/``candidate_count``
      mirror ``suggest_crafts``.

    Each ``options`` entry: ``master`` (which NPC offers it),
    ``bench_tier`` (unlock tier at that NPC), ``cost`` (list of
    ``{"name", "amount"}`` -- currency names resolved via the
    ``base_items`` dataset, since RePoE's cost keys are internal
    metadata paths rather than display names; an entry whose currency
    doesn't resolve is skipped from ``cost`` rather than shown as a
    raw path), and ``mod`` (the crafted mod, same shape as
    ``eligible_mods``'s entries via ``_resolve_mod_details``).
    """
    if not base_name:
        return {"status": "sem_base"}
    base_items = get_dataset(conn, "base_items", fetch_fn=fetch_fn, force_refresh=force_refresh)
    found = find_base_entries(base_items, base_name)
    if not found["candidates"]:
        return {"status": "base_nao_encontrada"}
    item_classes = {entry.get("item_class") for entry in found["candidates"] if entry.get("item_class")}
    bench_options = get_dataset(
        conn, "crafting_bench_options", fetch_fn=fetch_fn, force_refresh=force_refresh,
    )
    mods = get_dataset(conn, "mods", fetch_fn=fetch_fn, force_refresh=force_refresh)
    stat_translations = get_dataset(conn, "stat_translations", fetch_fn=fetch_fn, force_refresh=force_refresh)
    translation_index = build_stat_translation_index(stat_translations)
    options = []
    for entry in bench_options:
        mod_id = (entry.get("actions") or {}).get("add_explicit_mod")
        if not mod_id:
            continue
        if not (item_classes & set(entry.get("item_classes") or [])):
            continue
        mod = _resolve_mod_details(mods, mod_id, translation_index)
        if mod is None:
            continue
        cost = []
        for currency_path, amount in (entry.get("cost") or {}).items():
            currency_name = base_items.get(currency_path, {}).get("name")
            if currency_name:
                cost.append({"name": currency_name, "amount": amount})
        options.append({
            "master": entry.get("master") or "",
            "bench_tier": entry.get("bench_tier", 0),
            "cost": cost,
            "mod": mod,
        })
    options.sort(key=lambda o: (o["mod"]["generation_type"] or "", o["bench_tier"], o["mod"]["name"]))
    return {
        "status": "ok",
        "ambiguous": found["ambiguous"],
        "candidate_count": len(found["candidates"]),
        "options": options,
    }


def suggest_fossil_effects(
    conn: sqlite3.Connection, *, base_name: str | None, fossil_name: str | None,
    item_level: int | None = None,
    fetch_fn: Callable[[str], dict] | None = None, force_refresh: bool = False,
) -> dict:
    """Show a fossil's deterministic effects plus a qualitative re-weighting hint.

    Always returns a dict with a ``status`` key:

    - ``"sem_base"``: no base name to look up.
    - ``"sem_fossil"``: no fossil name to look up.
    - ``"base_nao_encontrada"``: no RePoE base-item entry has this name.
    - ``"fossil_nao_encontrado"``: no RePoE fossil entry has this exact name.
    - ``"ok"``: see below.

    On ``"ok"``:

    - ``usable_on_this_base``: a hard yes/no from the fossil's
      ``allowed_tags``/``forbidden_tags`` against this base's tags --
      e.g. Hollow Fossil's ``allowed_tags`` restricts it to
      weapon/helmet/boots/gloves/body_armour bases, confirmed live
      against RePoE's real data. This is a real restriction, not a
      maybe: a fossil can't be used at all on a base outside it.
    - ``forced_mods``: mods the fossil always adds (e.g. Hollow
      Fossil's guaranteed abyssal socket) -- same shape as
      ``eligible_mods``'s entries, via ``_resolve_mod_details``.
    - ``boosted_tags`` / ``suppressed_tags``: the fossil's raw
      ``positive_mod_weights`` / ``negative_mod_weights`` tag names.
    - ``prefixes`` / ``suffixes``: this base's normal eligible mods
      (same as ``suggest_crafts``, including the same ``item_level``
      hard-gate semantics), each with an added ``fossil_effect`` key --
      ``"boosted"``/``"suppressed"``/``"unaffected"`` depending on
      whether the mod's own ``implicit_tags`` intersect
      ``boosted_tags``/``suppressed_tags``. This is deliberately
      qualitative, **never a recomputed weight or probability** -- see
      the module docstring for why.
    """
    if not base_name:
        return {"status": "sem_base"}
    if not fossil_name:
        return {"status": "sem_fossil"}
    base_items = get_dataset(conn, "base_items", fetch_fn=fetch_fn, force_refresh=force_refresh)
    found = find_base_entries(base_items, base_name)
    if not found["candidates"]:
        return {"status": "base_nao_encontrada"}
    base_tags: set[str] = set()
    for entry in found["candidates"]:
        base_tags.update(entry.get("tags", []))
    fossils = get_dataset(conn, "fossils", fetch_fn=fetch_fn, force_refresh=force_refresh)
    target = fossil_name.strip().lower()
    fossil = next((f for f in fossils.values() if (f.get("name") or "").strip().lower() == target), None)
    if fossil is None:
        return {"status": "fossil_nao_encontrado"}
    mods = get_dataset(conn, "mods", fetch_fn=fetch_fn, force_refresh=force_refresh)
    stat_translations = get_dataset(conn, "stat_translations", fetch_fn=fetch_fn, force_refresh=force_refresh)
    translation_index = build_stat_translation_index(stat_translations)

    allowed_tags = set(fossil.get("allowed_tags") or [])
    forbidden_tags = set(fossil.get("forbidden_tags") or [])
    usable = True
    if allowed_tags and not (base_tags & allowed_tags):
        usable = False
    if forbidden_tags and (base_tags & forbidden_tags):
        usable = False

    forced_mods = []
    for mod_id in fossil.get("forced_mods") or []:
        detail = _resolve_mod_details(mods, mod_id, translation_index)
        if detail is not None:
            forced_mods.append(detail)

    boosted_tags = sorted({w.get("tag") for w in (fossil.get("positive_mod_weights") or []) if w.get("tag")})
    suppressed_tags = sorted({w.get("tag") for w in (fossil.get("negative_mod_weights") or []) if w.get("tag")})
    boosted_set, suppressed_set = set(boosted_tags), set(suppressed_tags)

    all_mods = eligible_mods(mods, base_tags, item_level=item_level)
    for mod in all_mods:
        mod["translated_lines"] = translate_mod_stats(translation_index, mod["stats"])
        implicit_tags = set(mod.get("implicit_tags") or [])
        if implicit_tags & boosted_set:
            mod["fossil_effect"] = "boosted"
        elif implicit_tags & suppressed_set:
            mod["fossil_effect"] = "suppressed"
        else:
            mod["fossil_effect"] = "unaffected"

    return {
        "status": "ok",
        "usable_on_this_base": usable,
        "forced_mods": forced_mods,
        "boosted_tags": boosted_tags,
        "suppressed_tags": suppressed_tags,
        "prefixes": [m for m in all_mods if m["generation_type"] == "prefix"],
        "suffixes": [m for m in all_mods if m["generation_type"] == "suffix"],
    }
