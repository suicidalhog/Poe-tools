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

Grid extraction normally assumes the input image is already cropped
tightly to the stash grid itself (edge-to-edge, no extra window
chrome). ``detect_stash_panel_bounds`` below is an optional, explicit
*suggestion* of where that crop might be in a larger screenshot -- it
is signal processing over pixels that are actually there (a periodic
grid has a measurably different edge structure than the surrounding
UI/game world), never an invented guess, and it always reports how
confident it is so the caller can decide whether to trust it. It is
never applied silently: ``split_grid``/``detect_icons_in_image``/
``crop_cell`` still default to treating the whole image as the grid
unless a caller explicitly passes ``bounds=``, and the tagging window
always shows the detected box for the user to confirm before using
it, exactly like it would a manual crop.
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


def split_grid(
    image, rows: int, cols: int, inset_ratio: float = 0.06,
    bounds: tuple[float, float, float, float] | None = None,
) -> list[IconCell]:
    """Split a stash-grid image into ``rows`` x ``cols`` cells.

    By default ``image`` is assumed to already be cropped tightly to the
    grid (the historical behaviour). Pass ``bounds`` as
    ``(left, top, right, bottom)`` -- e.g. from
    :func:`detect_stash_panel_bounds` or a manual selection -- to treat
    only that sub-region of a larger screenshot as the grid instead.

    ``inset_ratio`` trims a small margin off each cell before hashing, so
    the rarity-colored border shared with a neighbouring cell (PoE draws
    a border per slot, and adjacent borders can touch or be clipped by a
    pixel of misalignment) contributes less noise to the hash than the
    icon artwork itself does. 0.06 means trimming roughly 6% off each
    side; this is a reasonable default, not a measured-optimal one --
    tune it if real screenshots show it is over- or under-trimming.
    """
    if bounds is not None:
        image = image.crop(tuple(bounds))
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
    bounds: tuple[float, float, float, float] | None = None,
) -> list[dict]:
    """Split ``image_path`` into a grid, hash each cell, match against the
    catalog when one is given, and store the results in ``detected_icons``.

    ``bounds`` is forwarded to :func:`split_grid` -- pass it when
    ``image_path`` is a larger screenshot and only a sub-region of it is
    the stash grid (see :func:`detect_stash_panel_bounds`).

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
        cells = split_grid(image, rows, cols, inset_ratio=inset_ratio, bounds=bounds)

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


def crop_cell(
    image_path: str | Path, *, rows: int, cols: int, grid_row: int, grid_col: int,
    inset_ratio: float = 0.06, bounds: tuple[float, float, float, float] | None = None,
):
    """Return the cropped PIL image for one specific cell, for display in a tagging UI."""
    from PIL import Image

    with Image.open(image_path) as image:
        if bounds is not None:
            image = image.crop(tuple(bounds))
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


# --- Auto-detecting the stash panel's bounds in a larger screenshot -------
#
# Method, in plain terms: PoE's stash grid draws a border line between
# every cell, at an exact, fixed spacing, over the whole panel. That is a
# *periodic* signal -- it repeats at a constant interval -- unlike the
# icon artwork inside each cell, or whatever is in the screenshot outside
# the panel (game world, other UI chrome), which has no such regularity.
# Autocorrelation is the standard, well-understood way to pull a period out
# of a noisy 1-D signal: it multiplies a signal against a shifted copy of
# itself and sums the result, which peaks exactly when the shift equals
# the signal's true period (the repeating gridlines line up with each
# other) and stays low for shifts that don't correspond to a real period
# (everything else just averages out). Applying this independently to a
# column-wise and a row-wise edge profile, then cross-checking that the
# two give roughly the same spacing (stash cells are square in screen
# pixels at a given UI scale), is the whole heuristic -- no part of it
# invents a number that isn't a measurement of the actual pixels.
#
# This is explicitly a *suggestion*, never an auto-applied crop: every
# caller gets back a confidence signal and is expected to let the user
# confirm or correct it, the same as it would a manual crop.

_DEFAULT_MAX_DETECTION_DIMENSION = 480
# Chosen empirically against the synthetic grid images in this project's
# own test suite: low enough that the O(width * height) edge-profile pass
# and the O(period_range * width) autocorrelation pass both finish in a
# fraction of a second in pure Python, high enough that a grid of up to
# 24 columns still leaves several pixels per cell to measure.
_MIN_PERIOD_SCORE = 0.15
# Also empirically chosen (see tests/test_icon_recognition.py): a clean
# synthetic grid scores close to 1.0 here, and unstructured/noisy input
# scores near 0, so this is a conservative cutoff, not a precise
# probability -- "confident" should be read as "a real periodic pattern
# was found", not "N% likely to be the stash panel".
_MAX_PERIOD_MISMATCH_RATIO = 0.2


def _column_edge_profile(pixels, width: int, height: int) -> list[float]:
    """Average absolute horizontal gradient at each column, ``x in [1, width)``."""
    profile = [0.0] * width
    for x in range(1, width):
        total = 0
        for y in range(height):
            total += abs(pixels[x, y] - pixels[x - 1, y])
        profile[x] = total / height if height else 0.0
    return profile


def _row_edge_profile(pixels, width: int, height: int) -> list[float]:
    """Average absolute vertical gradient at each row, ``y in [1, height)``."""
    profile = [0.0] * height
    for y in range(1, height):
        total = 0
        for x in range(width):
            total += abs(pixels[x, y] - pixels[x, y - 1])
        profile[y] = total / width if width else 0.0
    return profile


def estimate_grid_period(
    profile: list[float], *, min_period: int, max_period: int,
) -> tuple[int | None, float]:
    """Find the dominant repeat spacing in a 1-D edge profile via autocorrelation.

    Returns ``(period, score)``. ``period`` is ``None`` when the profile is
    too flat to say anything (no variation at all -- nothing to correlate).
    ``score`` is a relative strength measure (roughly comparable across
    calls on similarly-sized profiles, but not a probability); higher means
    the profile repeats more cleanly at that spacing.
    """
    n = len(profile)
    max_period = min(max_period, n - 1)
    if min_period > max_period or min_period < 1:
        return None, 0.0
    mean = sum(profile) / n if n else 0.0
    centered = [v - mean for v in profile]
    energy = sum(v * v for v in centered) / n if n else 0.0
    if energy <= 0:
        return None, 0.0

    scores: dict[int, float] = {}
    best_score = 0.0
    for period in range(min_period, max_period + 1):
        count = n - period
        if count <= 0:
            continue
        total = 0.0
        for x in range(count):
            total += centered[x] * centered[x + period]
        score = (total / count) / energy
        scores[period] = score
        if score > best_score:
            best_score = score
    if best_score <= 0.0:
        return None, 0.0

    # A true period's integer multiples ("harmonics") also score highly
    # under autocorrelation -- a comb with period 12 realigns with itself
    # just as well at 24, 36, and so on -- and real gridlines (which are
    # a few pixels wide, not infinitely thin) can even make a harmonic
    # score a good deal *higher* than the true period, so comparing
    # every period against the single global best isn't reliable enough.
    # What does hold up: the true period still shows up as its own
    # clean local peak in the score-vs-period curve (higher than both
    # its immediate neighbours), the same as each of its harmonics does
    # -- so picking the *smallest* period that both clears a noise floor
    # and is a local peak recovers the fundamental spacing instead of
    # whichever harmonic happens to score highest.
    floor = max(best_score * 0.3, _MIN_PERIOD_SCORE)
    periods_sorted = sorted(scores)
    local_maxima = []
    for idx, period in enumerate(periods_sorted):
        score = scores[period]
        if score < floor:
            continue
        prev_score = scores[periods_sorted[idx - 1]] if idx > 0 else float("-inf")
        next_score = scores[periods_sorted[idx + 1]] if idx + 1 < len(periods_sorted) else float("-inf")
        if score >= prev_score and score >= next_score:
            local_maxima.append(period)
    if not local_maxima:
        # No period had a clean, noise-clearing peak shape -- fall back
        # to the literal best rather than reporting nothing at all.
        best_period = max(scores, key=lambda p: scores[p])
        return best_period, scores[best_period]
    candidate_period = min(local_maxima)
    return candidate_period, scores[candidate_period]


def estimate_grid_offset(
    profile: list[float], *, period: int, count: int,
) -> tuple[int, float]:
    """Find where a uniform comb of ``count`` lines spaced ``period`` apart
    best lines up with peaks in ``profile``, by trying every possible
    starting position. Returns ``(offset, score)`` where ``score`` is the
    average profile value at the predicted line positions (higher is a
    better-aligned, more confident guess).

    The search covers every offset in ``[0, n)``, not just ``[0, period)``:
    the panel can start anywhere in the screenshot, not necessarily within
    the first period's width of its edge, so only the phase (offset mod
    period) is not enough -- trying every absolute starting position is
    what actually distinguishes "the real left edge of the panel" from
    any other position that merely shares its phase. This is still cheap
    (at most ``n`` candidates, each summing ``count + 1`` terms).
    """
    n = len(profile)
    if period <= 0:
        return 0, 0.0
    span = count * period
    max_full_offset = n - 1 - span
    # When the whole comb fits in the profile (the usual case -- the
    # panel is smaller than the screenshot), only compare offsets where
    # every one of the count+1 lines is actually checked. Without this,
    # an offset near the far end of the profile might only have one or
    # two positions left to check, and if those happen to land on a
    # bright pixel by chance, its "average" would look deceptively
    # strong against a true match averaging over many more points.
    search_range = range(max_full_offset + 1) if max_full_offset >= 0 else range(n)
    best_offset, best_score = 0, -1.0
    for offset in search_range:
        total = 0.0
        hits = 0
        for k in range(count + 1):  # count cells have count+1 boundary lines
            pos = offset + k * period
            if pos >= n:
                break
            total += profile[pos]
            hits += 1
        if hits == 0:
            continue
        score = total / hits
        if score > best_score:
            best_score = score
            best_offset = offset
    return best_offset, best_score


def detect_stash_panel_bounds(image, *, rows: int, cols: int) -> dict:
    """Best-effort guess at the stash grid's bounding box within a larger
    (uncropped) screenshot, using the gridline periodicity described above.

    Returns a dict always containing ``"confident"`` (bool) and
    ``"bounds"`` (``(left, top, right, bottom)`` in ``image``'s own pixel
    coordinates, or ``None`` when nothing usable was found). When
    ``confident`` is false, ``bounds`` may still be filled in as a rough
    guess, but the caller should treat it as unreliable -- this function
    never claims confidence it doesn't have, but it also doesn't withhold
    its best attempt, since a clearly-labeled rough guess is still useful
    as a starting point for the user to adjust.

    This never touches the database and never raises for an image that
    just doesn't look like a clean grid -- it only measures what is
    actually in the pixels and reports how sure it is.
    """
    original_width, original_height = image.size
    scale = min(1.0, _DEFAULT_MAX_DETECTION_DIMENSION / max(original_width, original_height, 1))
    if scale < 1.0:
        small = image.resize((
            max(1, round(original_width * scale)),
            max(1, round(original_height * scale)),
        ))
    else:
        small = image
        scale = 1.0

    gray = small.convert("L")
    width, height = gray.size
    if width < 2 or height < 2 or rows < 1 or cols < 1:
        return {"confident": False, "bounds": None, "reason": "image_or_grid_too_small"}
    pixels = gray.load()

    col_profile = _column_edge_profile(pixels, width, height)
    row_profile = _row_edge_profile(pixels, width, height)

    min_period = max(3, min(width, height) // 80)
    max_col_period = max(min_period + 1, width // cols)
    max_row_period = max(min_period + 1, height // rows)

    col_period, col_score = estimate_grid_period(col_profile, min_period=min_period, max_period=max_col_period)
    row_period, row_score = estimate_grid_period(row_profile, min_period=min_period, max_period=max_row_period)

    if not col_period or not row_period:
        return {"confident": False, "bounds": None, "reason": "no_periodic_signal"}

    # Stash cells are square in screen pixels at a given UI scale -- if the
    # independently-measured column and row spacing disagree by more than
    # this, whatever was detected probably isn't the real grid, so this is
    # reported as unreliable rather than silently averaged into a number
    # that would look precise without being trustworthy.
    mismatch_ratio = abs(col_period - row_period) / max(col_period, row_period)
    if mismatch_ratio > _MAX_PERIOD_MISMATCH_RATIO:
        return {
            "confident": False, "bounds": None, "reason": "row_col_period_mismatch",
            "col_period": col_period, "row_period": row_period,
        }

    x_offset, x_score = estimate_grid_offset(col_profile, period=col_period, count=cols)
    y_offset, y_score = estimate_grid_offset(row_profile, period=row_period, count=rows)

    left = x_offset
    top = y_offset
    right = min(x_offset + cols * col_period, width)
    bottom = min(y_offset + rows * row_period, height)

    inv_scale = 1.0 / scale
    bounds = (
        round(left * inv_scale), round(top * inv_scale),
        round(right * inv_scale), round(bottom * inv_scale),
    )
    confident = (
        col_score >= _MIN_PERIOD_SCORE and row_score >= _MIN_PERIOD_SCORE
        and right > left and bottom > top
    )
    return {
        "confident": confident,
        "bounds": bounds,
        "col_period": col_period, "row_period": row_period,
        "col_period_score": col_score, "row_period_score": row_score,
        "x_offset_score": x_score, "y_offset_score": y_score,
    }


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
