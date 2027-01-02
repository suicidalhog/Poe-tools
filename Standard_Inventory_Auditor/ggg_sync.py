"""Fetch stash tabs and characters via the official GGG API, and ingest them.

Endpoints and response shapes below were verified against GGG's own
developer reference (https://www.pathofexile.com/developer/docs/reference),
fetched live while building this -- not assumed from memory, since this
touches real account data and the exact JSON shape matters:

- ``GET /stash[/<realm>]/<league>`` -> ``{"stashes": [StashTab, ...]}``
  (scope ``account:stashes``). This is a *listing*: sub-tabs and folder
  tabs appear as separate entries with ``parent``/``children`` links,
  but the page documents getting *items* as a separate endpoint, so
  this module treats the list purely as "which top-level tabs exist"
  and always calls the per-tab endpoint below for actual contents.
- ``GET /stash[/<realm>]/<league>/<stash_id>[/<substash_id>]`` ->
  ``{"stash": StashTab}`` with the tab's own ``items`` and, for a
  folder, nested ``children`` (each itself a StashTab, possibly with
  its own ``items``) -- walked recursively by ``_iter_tab_items``
  rather than assumed to be one level deep.
- ``GET /character[/<realm>]`` -> ``{"characters": [Character, ...]}``
  (scope ``account:characters``), each with a ``name``.
- ``GET /character[/<realm>]/<name>`` -> ``{"character": Character}``
  with item arrays ``equipment``, ``inventory``, ``rucksack`` (PoE1)
  and ``jewels``.

This module never runs on a timer or in the background -- every call
here is meant to be triggered by one explicit user action (a button
press in the GUI), per GGG's terms of use (no automated/unattended
polling of the API).
"""
from __future__ import annotations

import hashlib
import json
import sqlite3
import urllib.parse
import urllib.request
from typing import Callable, Iterable

import core
import ggg_item_convert as conv

API_BASE = "https://api.pathofexile.com"

ProgressCallback = Callable[[int, int, str], None]


def _http_get_json(url: str, *, access_token: str, user_agent: str) -> dict:
    request = urllib.request.Request(
        url,
        headers={
            "Authorization": f"Bearer {access_token}",
            "User-Agent": user_agent,
            "Accept": "application/json",
        },
    )
    with urllib.request.urlopen(request, timeout=30) as response:
        return json.loads(response.read().decode("utf-8"))


def _realm_segment(realm: str | None) -> str:
    return f"/{urllib.parse.quote(realm)}" if realm else ""


def fetch_stash_tab_list(
    league: str, *, access_token: str, user_agent: str, realm: str | None = None,
    fetch_fn: Callable[..., dict] | None = None,
) -> list[dict]:
    fetch_fn = fetch_fn or _http_get_json
    url = f"{API_BASE}/stash{_realm_segment(realm)}/{urllib.parse.quote(league)}"
    payload = fetch_fn(url, access_token=access_token, user_agent=user_agent)
    return payload.get("stashes") or []


def fetch_stash_tab(
    league: str, stash_id: str, *, access_token: str, user_agent: str,
    substash_id: str | None = None, realm: str | None = None,
    fetch_fn: Callable[..., dict] | None = None,
) -> dict | None:
    fetch_fn = fetch_fn or _http_get_json
    url = f"{API_BASE}/stash{_realm_segment(realm)}/{urllib.parse.quote(league)}/{urllib.parse.quote(stash_id)}"
    if substash_id:
        url += f"/{urllib.parse.quote(substash_id)}"
    payload = fetch_fn(url, access_token=access_token, user_agent=user_agent)
    return payload.get("stash")


def fetch_characters(
    *, access_token: str, user_agent: str, realm: str | None = None,
    fetch_fn: Callable[..., dict] | None = None,
) -> list[dict]:
    fetch_fn = fetch_fn or _http_get_json
    url = f"{API_BASE}/character{_realm_segment(realm)}"
    payload = fetch_fn(url, access_token=access_token, user_agent=user_agent)
    return payload.get("characters") or []


def fetch_character(
    name: str, *, access_token: str, user_agent: str, realm: str | None = None,
    fetch_fn: Callable[..., dict] | None = None,
) -> dict | None:
    fetch_fn = fetch_fn or _http_get_json
    url = f"{API_BASE}/character{_realm_segment(realm)}/{urllib.parse.quote(name)}"
    payload = fetch_fn(url, access_token=access_token, user_agent=user_agent)
    return payload.get("character")


def _iter_tab_items(tab: dict, *, path_prefix: list[str]) -> Iterable[tuple[dict, str]]:
    """Yield ``(item, human_readable_path)`` for this tab and every nested child.

    Walks ``children`` recursively rather than assuming one level of
    nesting -- the reference docs don't bound folder depth.
    """
    label = tab.get("name") or tab.get("id") or "tab"
    here = path_prefix + [str(label)]
    for item in tab.get("items") or []:
        yield item, " / ".join(here)
    for child in tab.get("children") or []:
        if isinstance(child, dict):
            yield from _iter_tab_items(child, path_prefix=here)


def _ingest_one_item(
    conn: sqlite3.Connection, item: dict, *,
    league: str, source_label: str, location_key: str,
    repoe_fetch_fn: Callable[[str], dict] | None = None,
) -> dict:
    converted = conv.convert_item(conn, item, fetch_fn=repoe_fetch_fn)
    item_id = converted["ggg_item_id"]
    digest = item_id or hashlib.sha256(converted["item_text"].encode("utf-8")).hexdigest()
    record_path = f"ggg-api://{league}/{location_key}"
    return core.ingest_api_item(
        conn,
        item_text=converted["item_text"], record_path=record_path, digest=digest,
        source_tab=source_label, identified=converted["identified"],
        corrupted=converted["corrupted"], stack_size=converted["stack_size"],
        league=league, ggg_item_id=item_id,
    )


def sync_stash(
    conn: sqlite3.Connection, *, league: str, access_token: str, user_agent: str,
    realm: str | None = None, fetch_fn: Callable[..., dict] | None = None,
    repoe_fetch_fn: Callable[[str], dict] | None = None,
    progress_cb: ProgressCallback | None = None,
) -> dict:
    """Fetch every top-level stash tab in ``league`` and ingest its items.

    One API call per top-level tab (the list endpoint is only used to
    discover which tabs exist) -- a single bad/unreachable tab is
    recorded in ``"errors"`` and skipped rather than aborting the whole
    sync, since the user likely wants everything else imported anyway.
    """
    tab_list = fetch_stash_tab_list(
        league, access_token=access_token, user_agent=user_agent, realm=realm, fetch_fn=fetch_fn,
    )
    top_level = [tab for tab in tab_list if not tab.get("parent")]
    inserted = 0
    already_known = 0
    errors: list[str] = []
    total = len(top_level)
    for index, tab_meta in enumerate(top_level, start=1):
        tab_id = tab_meta.get("id")
        tab_name = tab_meta.get("name") or tab_id or f"tab-{index}"
        if tab_id is not None:
            try:
                full_tab = fetch_stash_tab(
                    league, tab_id, access_token=access_token, user_agent=user_agent,
                    realm=realm, fetch_fn=fetch_fn,
                )
            except Exception as exc:  # noqa: BLE001 -- recorded, never aborts the sync
                errors.append(f"{tab_name}: {exc}")
                full_tab = None
            if full_tab:
                for item, label in _iter_tab_items(full_tab, path_prefix=[]):
                    result = _ingest_one_item(
                        conn, item, league=league, source_label=f"Stash: {label}",
                        location_key=f"stash/{tab_id}", repoe_fetch_fn=repoe_fetch_fn,
                    )
                    if result["duplicate"]:
                        already_known += 1
                    else:
                        inserted += 1
        if progress_cb:
            progress_cb(index, total, tab_name)
    return {"tabs_processed": total, "inserted": inserted, "already_known": already_known, "errors": errors}


# Item-array fields actually documented on the Character object for PoE1.
_CHARACTER_ITEM_SLOTS = ("equipment", "inventory", "rucksack", "jewels")


def sync_characters(
    conn: sqlite3.Connection, *, access_token: str, user_agent: str,
    realm: str | None = None, fetch_fn: Callable[..., dict] | None = None,
    repoe_fetch_fn: Callable[[str], dict] | None = None,
    character_names: list[str] | None = None,
    progress_cb: ProgressCallback | None = None,
) -> dict:
    """Fetch every character (or just ``character_names``, if given) and ingest their items."""
    if character_names is None:
        listed = fetch_characters(access_token=access_token, user_agent=user_agent, realm=realm, fetch_fn=fetch_fn)
        character_names = [c["name"] for c in listed if c.get("name")]
    inserted = 0
    already_known = 0
    errors: list[str] = []
    total = len(character_names)
    for index, name in enumerate(character_names, start=1):
        try:
            full_character = fetch_character(
                name, access_token=access_token, user_agent=user_agent, realm=realm, fetch_fn=fetch_fn,
            )
        except Exception as exc:  # noqa: BLE001 -- recorded, never aborts the sync
            errors.append(f"{name}: {exc}")
            full_character = None
        if full_character:
            league = full_character.get("league") or ""
            for slot in _CHARACTER_ITEM_SLOTS:
                for item in full_character.get(slot) or []:
                    result = _ingest_one_item(
                        conn, item, league=league,
                        source_label=f"Personagem: {name} ({slot})",
                        location_key=f"character/{name}/{slot}", repoe_fetch_fn=repoe_fetch_fn,
                    )
                    if result["duplicate"]:
                        already_known += 1
                    else:
                        inserted += 1
        if progress_cb:
            progress_cb(index, total, name)
    return {"characters_processed": total, "inserted": inserted, "already_known": already_known, "errors": errors}
