"""Import a Path of Building build (raw code or pobb.in/pastebin URL) and
cross-reference its gear against the catalog.

**Decode format** -- verified live against a real, working open-source
library (ppoelzl/PathOfBuildingAPI's ``_fetch_xml_from_import_code``,
fetched while building this feature, not assumed from memory, since
this is Path of Building's own internal format and isn't officially
documented by GGG): URL-safe base64 (``base64.urlsafe_b64decode`` --
alphabet using ``-``/``_`` in place of ``+``/``/``) followed by
``zlib.decompress`` with the standard zlib header (no raw-deflate
override).

**XML structure** -- also verified live against the same library's
source, not guessed: ``<Items>`` holds a flat list of ``<Item>``
elements (each holding the item's real PoE clipboard-style text as its
element text) in document order, plus one or more ``<ItemSet>``
elements, each holding ``<Slot name="..." itemId="N">`` children.
``itemId`` is a **1-based position into the ``<Item>`` list**
(``itemId="0"`` means the slot is empty) -- it is *not* matched against
any ``id`` attribute on ``<Item>`` (no such attribute exists).
``<Items activeItemSet="N">`` (1-based) selects which ``ItemSet`` is
currently active.

Each ``<Item>``'s text is genuine PoE clipboard-style text, so it's run
through the existing, already-tested ``core.parse_item_text`` rather
than a second, parallel parser -- the same principle used for
official-API items in ``ggg_item_convert.py``.

**Paste-host raw endpoints** -- pobb.in's ``/<id>/raw`` and
``/u/<username>/<id>/raw`` were confirmed live against its own project
docs (Dav1dde/pasteofexile) while building this, including its request
to send a descriptive ``User-Agent`` with contact info (the same
expectation GGG's own API has). pastebin.com's long-standing
``/raw/<id>`` convention is treated as stable, well-established
knowledge, not something that changes per PoE patch.
"""
from __future__ import annotations

import base64
import re
import sqlite3
import urllib.request
import xml.etree.ElementTree as ET
import zlib
from typing import Callable

from core import parse_item_text

_ABYSSAL_SOCKET_MARKER = "Abyssal Socket"

_RAW_URL_TRANSFORMS = [
    (re.compile(r"^https?://pobb\.in/u/([^/?#]+)/([^/?#]+)/?$"), lambda m: f"https://pobb.in/u/{m.group(1)}/{m.group(2)}/raw"),
    (re.compile(r"^https?://pobb\.in/([^/?#]+)/?$"), lambda m: f"https://pobb.in/{m.group(1)}/raw"),
    (re.compile(r"^https?://pastebin\.com/([A-Za-z0-9]+)/?$"), lambda m: f"https://pastebin.com/raw/{m.group(1)}"),
]


def resolve_raw_url(url: str) -> str | None:
    """If ``url`` is a known build-paste host's page, return its raw-text URL.

    Returns ``None`` for anything else (an already-raw URL, an
    unrecognized host, or a direct import code), so the caller knows to
    use ``url`` (or the code) as-is instead.
    """
    stripped = url.strip()
    for pattern, build in _RAW_URL_TRANSFORMS:
        match = pattern.match(stripped)
        if match:
            return build(match)
    return None


def decode_import_code(code: str) -> str:
    """Decode a raw PoB import/export code string into build XML.

    Strips incidental whitespace/newlines a user might paste along with
    the code, then repairs missing ``=`` padding (codes circulating on
    forums/Discord are often copied without it, and
    ``base64.urlsafe_b64decode`` refuses to decode without it) before
    the same two decode steps a real PoB client uses.
    """
    cleaned = "".join(code.split())
    cleaned += "=" * ((-len(cleaned)) % 4)
    raw = base64.urlsafe_b64decode(cleaned)
    return zlib.decompress(raw).decode("utf-8")


def _http_get_text(url: str, user_agent: str) -> str:
    request = urllib.request.Request(url, headers={"User-Agent": user_agent})
    with urllib.request.urlopen(request, timeout=30) as response:
        return response.read().decode("utf-8")


def fetch_build_xml(
    source: str, *, user_agent: str, fetch_fn: Callable[[str, str], str] | None = None,
) -> str:
    """Resolve ``source`` (a raw import code, or a pobb.in/pastebin URL) to build XML.

    ``fetch_fn(url, user_agent) -> str`` is only called for a URL
    source -- a raw code never touches the network. The real
    implementation (``_http_get_text``) sends ``user_agent`` on every
    request, per the paste hosts' own stated expectations (see this
    module's docstring).
    """
    source = source.strip()
    fetch_fn = fetch_fn or _http_get_text
    if source.lower().startswith(("http://", "https://")):
        raw_url = resolve_raw_url(source) or source
        code = fetch_fn(raw_url, user_agent)
    else:
        code = source
    return decode_import_code(code)


def parse_build_items(xml_text: str) -> dict:
    """Extract every ItemSet's slot -> item-text mapping from build XML.

    See this module's docstring for the verified ``<Items>``/``<Item>``/
    ``<ItemSet>``/``<Slot>`` structure. Returns::

        {
            "item_sets": [{"title": str, "slots": {slot_name: item_text}}, ...],
            "active_index": int,  # already bounds-checked into item_sets
        }

    Abyssal-socket sub-slots are dropped: each one holds a single jewel,
    not a piece of gear, and isn't useful for a "what does this build
    want" report. Malformed/unparseable XML raises
    ``xml.etree.ElementTree.ParseError`` -- callers should surface that
    plainly rather than guess at a broken build.
    """
    root = ET.fromstring(xml_text)
    items_el = root.find("Items")
    if items_el is None:
        return {"item_sets": [], "active_index": 0}

    item_texts = [(item_el.text or "").strip() for item_el in items_el.findall("Item")]

    item_sets = []
    for position, item_set_el in enumerate(items_el.findall("ItemSet")):
        slots = {}
        for slot_el in item_set_el.findall("Slot"):
            name = slot_el.get("name")
            if not name or _ABYSSAL_SOCKET_MARKER in name:
                continue
            try:
                item_id = int(slot_el.get("itemId", "0"))
            except ValueError:
                item_id = 0
            if item_id <= 0 or item_id > len(item_texts):
                continue
            slots[name] = item_texts[item_id - 1]
        title = item_set_el.get("title") or f"Conjunto {position + 1}"
        item_sets.append({"title": title, "slots": slots})

    try:
        active_index = int(items_el.get("activeItemSet", "1")) - 1
    except ValueError:
        active_index = 0
    if not (0 <= active_index < len(item_sets)):
        active_index = 0

    return {"item_sets": item_sets, "active_index": active_index}


def cross_reference_slots(conn: sqlite3.Connection, slots: dict[str, str]) -> list[dict]:
    """For each build slot, say whether the catalog already has a matching item.

    Uniques are matched by exact item name (case-insensitive) against
    the catalog -- a real, actionable "you already have this" check.
    Rares/Magics/Normals are deliberately **not** matched this way: any
    two rare items sharing a base type can carry completely different
    rolled mods, so an exact-name match would never fire and a
    base-type-only match would overclaim "you have this" when really
    only the base is similar. For those, this only reports the wanted
    base type as informational, clearly labeled as unverifiable, and
    never claims ownership.
    """
    results = []
    for slot_name, item_text in slots.items():
        parsed = parse_item_text(item_text)
        rarity = (parsed["rarity"] or "").lower()
        entry = {
            "slot": slot_name, "rarity": parsed["rarity"],
            "item_name": parsed["item_name"], "base_name": parsed["base_name"],
        }
        if rarity == "unique" and parsed["item_name"]:
            row = conn.execute(
                "SELECT id FROM records WHERE rarity='Unique' AND item_name=? COLLATE NOCASE LIMIT 1",
                (parsed["item_name"],),
            ).fetchone()
            entry["status"] = "tem" if row else "falta"
            entry["match_kind"] = "nome exato (único)"
        else:
            entry["status"] = "nao_verificavel"
            entry["match_kind"] = (
                "base informativa -- raros/mágicos têm mods próprios, não dá pra confirmar posse só pelo nome"
            )
        results.append(entry)
    return sorted(results, key=lambda e: e["slot"])
