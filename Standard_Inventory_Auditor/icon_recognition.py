"""Per-icon visual recognition for stash-tab screenshots.

Why this exists and how it is *not* the same thing the README used to
flag as blocked
--------------------------------------------------------------------
Priority 1 of the project ("reconhecimento visual de itens e únicos")
was previously marked as not implemented, because matching item icons
against reference images needs a library of reference icons, and this
project does not download, bundle, or otherwise redistribute Path of
Exile's copyrighted game art. That constraint has not changed.

What this module does instead is let the *user* build their own
reference catalog from screenshots they already own: it crops each
grid cell out of a stash-tab screenshot, computes a perceptual hash
for that crop (the same aHash heuristic already used for whole-image
duplicate hints), and lets the user attach a label (item name, base,
rarity) to a crop once. From then on, any other icon that hashes close
enough to an already-labeled entry is recognized automatically, purely
from pixels the user's own screenshots already contain -- no external
image ever enters the database, and no identification is invented:
an icon nobody has labeled yet is simply reported as unmatched.

This is deliberately a *recognition*, not a *classification*, system:
it can only tell you "this icon looks like the one you labeled X",
never "this icon is definitely X" from first principles. Accuracy
depends entirely on how much the user has tagged, and on screenshots
being captured at a consistent UI scale/zoom (PoE's stash grid is
fixed-size in screen space at a given UI scale, so icons of the same
item at a different zoom level will not hash identically).

Grid extraction assumes the input image is already cropped tightly to
the stash grid itself (edge-to-edge, no extra window chrome) -- this
module does not attempt to locate the grid within a larger screenshot,
since a heuristic guess at the panel's bounding box would be exactly
the kind of unverified guess this project avoids. Document that
cropping step for the user; do not silently assume it was done right.
"""
from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

from core import PerceptualHashIndex, _ahash_from_image

# Common PoE1 stash layouts. "custom" (any rows/cols) is always available
# too; these are just convenient, documented presets.
GRID_PRESETS: dict[str, tuple[int, int]] = {
    "normal_12x12": (12, 12),
    "quad_24x24": (24, 24),
}

DEFAULT_MATCH_THRESHOLD = 6  # out of 64 bits; same scale as the whole-image phash.


def ensure_icon_tables(conn: sqlite3.Connection) -> None:
    """Create the icon-recognition tables if they don't exist yet.

    Kept separate from :func:`core.connect_database`'s own schema so the
    feature is additive and optional: a database never touched by this
    module simply never gets these tables.
    """
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS icon_catalog (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            phash TEXT NOT NULL,
            rarity TEXT,
            item_name TEXT,
            base_name TEXT,
            note TEXT,
            created_at TEXT NOT NULL,
            source_record_id INTEGER REFERENCES records(id)
        )
        """
    )
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS detected_icons (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            record_id INTEGER NOT NULL REFERENCES records(id),
            grid_row INTEGER NOT NULL,
            grid_col INTEGER NOT NULL,
            phash TEXT,
            matched_catalog_id INTEGER REFERENCES icon_catalog(id),
            match_distance INTEGER,
            UNIQUE(record_id, grid_row, grid_col)
        )
        """
    )
    conn.execute(
        "CREATE INDEX IF NOT EXISTS idx_detected_icons_record ON detected_icons(record_id)"
    )
    conn.commit()


@dataclass
class IconCell:
    grid_row: int
    grid_col: int
    phash: str | None


def split_grid(image, rows: int, cols: int, inset_ratio: float = 0.06) -> list[IconCell]:
    """Split an already-cropped stash-grid image into ``rows`` x ``cols`` cells.

    ``inset_ratio`` trims a small margin off each cell before hashing, so
    the rarity-colored border shared with a neighbouring cell (PoE draws
    a border per slot, and adjacent borders can touch or be clipped by a
    pixel of misalignment) contributes less noise to the hash than the
    icon artwork itself does. 0.06 means trimming roughly 6% off each
    side; this is a reasonable default, not a measured-optimal one --
    tune it if real screenshots show it is over- or under-trimming.
    """
    width, height = image.size
    cell_w = width / cols
    cell_h = height / rows
    inset_w = cell_w * inset_ratio
    inset_h = cell_h * inset_ratio
    cells: list[IconCell] = []
    for row in range(rows):
        for col in range(cols):
            left = col * cell_w + inset_w
            top = row * cell_h + inset_h
            right = (col + 1) * cell_w - inset_w
            bottom = (row + 1) * cell_h - inset_h
            if right <= left or bottom <= top:
                cells.append(IconCell(row, col, None))
                continue
            crop = image.crop((left, top, right, bottom))
            cells.append(IconCell(row, col, _ahash_from_image(crop)))
    return cells


def build_icon_catalog_index(conn: sqlite3.Connection) -> PerceptualHashIndex:
    """Load every labeled catalog entry into a BK-tree for matching.

    Reuses :class:`core.PerceptualHashIndex` as-is: it is generic over
    integer ids and Hamming-distance hashes, and a catalog of a few
    hundred to low thousands of labeled items is exactly the regime it
    was built and measured for.
    """
    ensure_icon_tables(conn)
    index = PerceptualHashIndex()
    for row in conn.execute("SELECT id, phash FROM icon_catalog").fetchall():
        index.add(int(row["id"]), row["phash"])
    return index


def add_catalog_entry(
    conn: sqlite3.Connection, *, phash: str, item_name: str | None = None,
    base_name: str | None = None, rarity: str | None = None,
    note: str | None = None, source_record_id: int | None = None,
) -> int:
    """Label one icon crop's hash as a known item. Returns the new catalog id.

    Nothing here is looked up or guessed: every field is whatever the
    caller (ultimately, the user, via the tagging UI) provided.
    """
    ensure_icon_tables(conn)
    cursor = conn.execute(
        """
        INSERT INTO icon_catalog (phash, rarity, item_name, base_name, note, created_at, source_record_id)
        VALUES (?, ?, ?, ?, ?, ?, ?)
        """,
        (phash, rarity, item_name, base_name, note,
         datetime.now(timezone.utc).isoformat(), source_record_id),
    )
    conn.commit()
    return int(cursor.lastrowid)


def detect_icons_in_image(
    conn: sqlite3.Connection, *, record_id: int, image_path: str | Path,
    rows: int, cols: int, catalog_index: PerceptualHashIndex | None = None,
    threshold: int = DEFAULT_MATCH_THRESHOLD, inset_ratio: float = 0.06,
) -> list[dict]:
    """Split ``image_path`` into a grid, hash each cell, match against the
    catalog when one is given, and store the results in ``detected_icons``.

    Safe to call again for the same ``record_id`` (e.g. after changing
    ``rows``/``cols``): existing rows for that record are replaced, not
    duplicated.
    """
    try:
        from PIL import Image
    except ImportError:
        return []

    ensure_icon_tables(conn)
    with Image.open(image_path) as image:
        cells = split_grid(image, rows, cols, inset_ratio=inset_ratio)

    conn.execute("DELETE FROM detected_icons WHERE record_id=?", (record_id,))
    results: list[dict] = []
    for cell in cells:
        matched_id, distance = (None, None)
        if catalog_index is not None and cell.phash is not None:
            matched_id, distance = catalog_index.query_within(cell.phash, threshold)
        conn.execute(
            """
            INSERT INTO detected_icons (record_id, grid_row, grid_col, phash, matched_catalog_id, match_distance)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (record_id, cell.grid_row, cell.grid_col, cell.phash, matched_id, distance),
        )
        results.append({
            "grid_row": cell.grid_row, "grid_col": cell.grid_col,
            "phash": cell.phash, "matched_catalog_id": matched_id, "match_distance": distance,
        })
    conn.commit()
    return results


def crop_cell(image_path: str | Path, *, rows: int, cols: int, grid_row: int, grid_col: int, inset_ratio: float = 0.06):
    """Return the cropped PIL image for one specific cell, for display in a tagging UI."""
    from PIL import Image

    with Image.open(image_path) as image:
        width, height = image.size
        cell_w = width / cols
        cell_h = height / rows
        inset_w = cell_w * inset_ratio
        inset_h = cell_h * inset_ratio
        left = grid_col * cell_w + inset_w
        top = grid_row * cell_h + inset_h
        right = (grid_col + 1) * cell_w - inset_w
        bottom = (grid_row + 1) * cell_h - inset_h
        return image.crop((left, top, right, bottom)).copy()


def unmatched_icons_for_record(conn: sqlite3.Connection, record_id: int) -> list[sqlite3.Row]:
    ensure_icon_tables(conn)
    return conn.execute(
        "SELECT * FROM detected_icons WHERE record_id=? AND matched_catalog_id IS NULL ORDER BY grid_row, grid_col",
        (record_id,),
    ).fetchall()


def catalog_summary(conn: sqlite3.Connection) -> list[sqlite3.Row]:
    ensure_icon_tables(conn)
    return conn.execute(
        "SELECT id, item_name, base_name, rarity, note FROM icon_catalog ORDER BY item_name IS NULL, item_name"
    ).fetchall()
