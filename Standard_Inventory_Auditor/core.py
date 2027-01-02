"""Core functions for the local PoE Standard Inventory Auditor.

Design notes for this revision
-------------------------------
This module stays offline-first and read-only with respect to the game:
no account credentials, no POESESSID, no memory reads, no input automation.
It only reads screenshots/text the user already exported manually and
writes to its own local SQLite database.

What changed in this revision (see Standard_Inventory_Auditor/README.md for
the full rationale and the backlog this maps to):

- ``parse_item_text`` now understands the different clipboard layouts PoE
  produces for Normal/Magic/Rare/Unique/Gem/Currency/Divination Card/Map
  items instead of assuming every item has a separate "name" line and a
  separate "base" line (that layout is Unique-only).
- Duplicate detection gets a second, *soft* signal: a perceptual hash
  ("average hash") for images, used only to flag candidates for manual
  review (``visual_duplicate_of`` / ``visual_duplicate_distance``). It
  never merges or discards a record by itself, and it is a coarse,
  whole-image heuristic — it will under- and over-match, especially
  across screenshots that share the same dark inventory background.
  Real per-item visual recognition (matching individual item icons
  against a reference catalog) is NOT implemented here: it needs a
  licensed/sourced set of reference icon images, which this project does
  not ship or fetch on its own. See the README "Próximas etapas".
- That visual-duplicate lookup uses an in-memory BK-tree
  (``PerceptualHashIndex``, built once per ``ingest_paths`` call by
  ``build_phash_index``) instead of scanning the whole table for every
  single image, which is what made a big batch import O(n^2). See
  ``PerceptualHashIndex``'s own docstring for honestly-measured numbers
  instead of asymptotic claims — the win is real for this app's actual
  (clustered) screenshots, not a universal guarantee.
- OCR confidence is read from Tesseract's own per-word confidence scores
  (``image_to_data``) instead of guessed from the output text, so a
  record is never silently marked "ok" when Tesseract itself had low
  confidence in what it read.
- Records can be tagged with the stash-tab/source folder they came from
  (``source_tab``), enabling the "group screenshots by tab" step from the
  original roadmap.
- An optional, user-supplied "known uniques" name index can be loaded to
  flag a recognized name on a record (``known_unique_match``). No name
  list ships with this project: populating it with verified data (e.g.
  from the official wiki) is left to the user, so nothing here invents
  or guesses item data.
- A ``legacy_status`` column exists as schema groundwork for the
  legacy-mod comparison phase. This revision adds the mechanism around
  it (``load_legacy_signatures``/``set_legacy_status``), but the data it
  runs on is still entirely the user's own responsibility to supply and
  verify: nothing here ships, fetches or fabricates a historical-value
  database (that was investigated and found genuinely not automatable —
  see the README "Região de OCR"-adjacent legacy-items section for why).
  A matched signature (``legacy_signature_match``) is only ever a hint
  surfaced for human review; ``legacy_status`` itself is only ever
  changed by an explicit, manual action.
- ``parse_item_text`` now also extracts an item's quality percentage
  (the "Quality: +20% (augmented)" line, or the split-quality variant
  "Quality (Attack Modifiers): +20% (augmented)") into a new ``quality``
  column, independently of rarity/layout, the same way ``item_level``
  already is. This is what unblocks ``vendor_recipes.py``'s
  quality-currency recipe (previously a documented, deliberate gap —
  see that module's docstring for exactly what it does with it).
"""
from __future__ import annotations

import csv
import hashlib
import os
import re
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable, Iterable

IMAGE_EXTENSIONS = {".png", ".jpg", ".jpeg", ".webp", ".bmp", ".tif", ".tiff"}

# Columns added after the original MVP 0.1 schema. Kept separate from the
# CREATE TABLE statement so existing databases (already in use on a real
# machine) can be migrated in place instead of losing data.
_NEW_COLUMNS: dict[str, str] = {
    "source_tab": "TEXT",
    "phash": "TEXT",
    "visual_duplicate_of": "INTEGER",
    "visual_duplicate_distance": "INTEGER",
    "ocr_confidence": "TEXT",
    "known_unique_match": "TEXT",
    "legacy_status": "TEXT",
    "legacy_signature_match": "TEXT",
    "item_class": "TEXT",
    "category": "TEXT",
    "price_chaos": "REAL",
    "price_divine": "REAL",
    "price_status": "TEXT",
    "price_checked_at": "TEXT",
    "item_level": "INTEGER",
    "identified": "INTEGER",
    "corrupted": "INTEGER",
    "stack_size": "INTEGER",
    "league": "TEXT",
    "ggg_item_id": "TEXT",
    "quality": "INTEGER",
}

# Rarities whose clipboard text does not have a distinct "base type" line
# directly below the name (Unique is the one that reliably does).
_RARITIES_WITHOUT_SEPARATE_BASE_LINE = {"normal", "magic", "gem", "currency", "divination card", "quest item"}


def default_database_path() -> Path:
    if os.name == "nt":
        root = Path(os.environ.get("LOCALAPPDATA", Path.home() / "AppData/Local"))
        folder = root / "PoEStandardAuditor"
    else:
        folder = Path(os.environ.get("XDG_DATA_HOME", Path.home() / ".local/share")) / "poe-standard-auditor"
    folder.mkdir(parents=True, exist_ok=True)
    return folder / "auditor.sqlite3"


def _migrate_schema(conn: sqlite3.Connection) -> None:
    existing = {row["name"] for row in conn.execute("PRAGMA table_info(records)").fetchall()}
    for column, decl in _NEW_COLUMNS.items():
        if column not in existing:
            default_clause = " DEFAULT 'not_evaluated'" if column == "legacy_status" else ""
            conn.execute(f"ALTER TABLE records ADD COLUMN {column} {decl}{default_clause}")
    conn.commit()


def connect_database(path: str | Path) -> sqlite3.Connection:
    db_path = Path(path)
    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(db_path))
    conn.row_factory = sqlite3.Row
    conn.execute("""
        CREATE TABLE IF NOT EXISTS records (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            imported_at TEXT NOT NULL,
            kind TEXT NOT NULL,
            path TEXT NOT NULL,
            filename TEXT NOT NULL,
            sha256 TEXT NOT NULL,
            duplicate_of INTEGER,
            rarity TEXT,
            item_name TEXT,
            base_name TEXT,
            item_text TEXT,
            ocr_status TEXT,
            source_tab TEXT,
            phash TEXT,
            visual_duplicate_of INTEGER,
            visual_duplicate_distance INTEGER,
            ocr_confidence TEXT,
            known_unique_match TEXT,
            legacy_status TEXT DEFAULT 'not_evaluated',
            FOREIGN KEY(duplicate_of) REFERENCES records(id),
            FOREIGN KEY(visual_duplicate_of) REFERENCES records(id)
        )
    """)
    conn.execute("CREATE INDEX IF NOT EXISTS idx_records_sha256 ON records(sha256)")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_records_kind ON records(kind)")
    conn.commit()
    _migrate_schema(conn)
    return conn


def sha256_file(path: str | Path, chunk_size: int = 1024 * 1024) -> str:
    digest = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for chunk in iter(lambda: stream.read(chunk_size), b""):
            digest.update(chunk)
    return digest.hexdigest()


def parse_item_text(text: str) -> dict[str, str | int | None]:
    """Parse PoE's Ctrl+C clipboard export for a single item.

    The layout right after the ``Rarity:`` line depends on the rarity:

    - Unique: name line, then a separate base-type line.
    - Normal/Magic/Gem/Currency/Divination Card/Quest Item: a single line
      that *is* the full display name (for Magic items this already
      includes the rolled prefix/suffix, e.g. "Heavy Belt of the Fox").
    - Rare: PoE always shows a separate flavour name and base line, same
      shape as Unique.

    When the layout can't be determined (no recognizable ``Rarity:`` line
    at all — can happen with a cropped screenshot or an OCR mis-read),
    this returns ``None`` for every field rather than guessing.
    """
    lines = [line.strip() for line in text.replace("\r", "").split("\n")]
    lines = [line for line in lines if line and not set(line) <= {"-", "="}]

    # "Item Level: 84" is its own metadata line regardless of rarity/layout,
    # and is what gates which crafting mods can actually roll on an item (see
    # craft_lookup.py) -- extracted independently of the rarity-based parsing
    # below so it's never lost even when the rest of the layout can't be
    # determined.
    item_level = None
    for line in lines:
        if line.lower().startswith("item level:"):
            match = re.search(r"\d+", line)
            if match:
                item_level = int(match.group())
            break

    # "Quality: +20% (augmented)" (or, for an item with split quality such
    # as certain rings/amulets, "Quality (Attack Modifiers): +20%
    # (augmented)" -- verified against real pasted item text while adding
    # this) is likewise its own metadata line independent of rarity/layout.
    # Used by vendor_recipes.py's quality-currency recipe (gems, flasks,
    # weapons, armour with enough quality vendor for a matching currency
    # item). A negative sign is kept as-is rather than assumed impossible --
    # this project doesn't guess at game mechanics it hasn't verified, and
    # corruption can push quality in either direction on some items.
    quality = None
    for line in lines:
        if line.lower().startswith("quality"):
            match = re.search(r"([+-]?\d+)\s*%", line)
            if match:
                quality = int(match.group(1))
            break

    rarity = None
    item_class = None
    rarity_index = None
    for index, line in enumerate(lines):
        lower = line.lower()
        if lower.startswith("rarity:") and rarity_index is None:
            rarity = line.split(":", 1)[1].strip()
            rarity_index = index
        elif lower.startswith("item class:"):
            item_class = line.split(":", 1)[1].strip()

    if rarity is None or rarity_index is None:
        return {
            "rarity": None, "item_name": None, "base_name": None,
            "item_class": item_class, "item_level": item_level, "quality": quality,
        }

    rarity_lower = rarity.lower()

    def _is_metadata_line(candidate: str) -> bool:
        # "quality" (not "quality:") so the split-quality variant
        # ("Quality (Attack Modifiers): ...") is recognised too.
        return candidate.lower().startswith((
            "item level:", "item class:", "requirements:", "sockets:",
            "quality", "radius:", "limited to:", "unidentified",
        ))

    title = None
    if rarity_index + 1 < len(lines):
        title = lines[rarity_index + 1]

    base = None
    if rarity_lower not in _RARITIES_WITHOUT_SEPARATE_BASE_LINE:
        # Unique / Rare: a second line usually follows with the base type,
        # unless the next line is already metadata (base-less items such
        # as flasks sometimes only show one line before the stats block).
        if rarity_index + 2 < len(lines):
            candidate = lines[rarity_index + 2]
            if not _is_metadata_line(candidate):
                base = candidate

    if base is None:
        # Normal items: the single line *is* the base type. Gems,
        # Currency, Divination Cards and Quest Items have no separate
        # base type at all; fall back to the Item Class if present so the
        # record isn't left completely without a category.
        if rarity_lower == "normal":
            base = title
        else:
            base = item_class

    return {
        "rarity": rarity, "item_name": title, "base_name": base,
        "item_class": item_class, "item_level": item_level, "quality": quality,
    }


def _is_valid_tesseract_conf(value) -> bool:
    # Some Tesseract builds/engine modes report confidence as a decimal
    # string ("95.123596") rather than a plain integer; int() raises on
    # those and used to make a successful read look like "unknown"
    # confidence instead of the real score. float() parses both forms.
    try:
        return float(value) >= 0
    except (TypeError, ValueError):
        return False


def _reconstruct_text_from_ocr_data(data: dict) -> str:
    """Rebuild line-structured text from ``image_to_data``'s per-word output.

    Groups words by (block, paragraph, line) in the order Tesseract
    returns them (top-to-bottom, left-to-right) and joins words on a line
    with spaces, lines with newlines — the same shape ``image_to_string``
    produces, confirmed by comparing the two on real OCR output. Doing it
    this way means a single Tesseract pass can supply both the text and
    the per-word confidence used below, instead of running recognition on
    the same image twice.
    """
    words = data.get("text", [])
    blocks = data.get("block_num", [])
    pars = data.get("par_num", [])
    line_nums = data.get("line_num", [])
    lines: dict[tuple, list[str]] = {}
    order: list[tuple] = []
    for i, word in enumerate(words):
        if not word or not word.strip():
            continue
        key = (blocks[i], pars[i], line_nums[i])
        if key not in lines:
            lines[key] = []
            order.append(key)
        lines[key].append(word)
    return "\n".join(" ".join(lines[key]) for key in order)


def ocr_region_to_box(region: tuple[float, float, float, float], width: int, height: int) -> tuple[int, int, int, int]:
    """Convert a region given as fractions of the image (``left_frac``,
    ``top_frac``, ``right_frac``, ``bottom_frac``, each in ``[0, 1]``) into
    an absolute pixel box for ``Image.crop``.

    Fractions, not pixels, are what gets saved (see ``save_ocr_region``)
    precisely so the same configured region still makes sense if a later
    screenshot has different pixel dimensions (a different monitor
    resolution, a resized window) as long as the tooltip still appears in
    roughly the same relative place -- which is a real assumption this
    doesn't verify, not a guarantee; it is what the feature is for.
    """
    left_frac, top_frac, right_frac, bottom_frac = region
    return (
        round(left_frac * width), round(top_frac * height),
        round(right_frac * width), round(bottom_frac * height),
    )


def _ocr_image(path: Path, *, region: tuple[float, float, float, float] | None = None) -> tuple[str, str, str | None]:
    """Run OCR once and report Tesseract's own confidence, not a guessed one.

    ``region``, when given, is a ``(left_frac, top_frac, right_frac,
    bottom_frac)`` tuple (fractions of the image's own width/height, each
    in ``[0, 1]``) -- the image is cropped to that sub-region before OCR
    runs, instead of always reading the whole screenshot. This exists
    because a whole-tab screenshot mostly shows item icons with no real
    text at all, and whatever tooltip text *is* visible competes with that
    surrounding noise for Tesseract's attention; restricting the read to
    just the tooltip's own area both speeds up OCR and measurably improves
    its accuracy and reported confidence on the text that actually matters.

    Returns ``(text, ocr_status, confidence_label)`` where confidence_label
    is one of ``"high"``, ``"medium"``, ``"low"``, ``"empty"`` (no
    recognizable text/words at all) or ``None`` when it could not be
    computed (dependencies missing or OCR failed).
    """
    try:
        from PIL import Image
        import pytesseract
        from pytesseract import Output
    except ImportError:
        return "", "ocr_dependencies_missing", None

    try:
        with Image.open(path) as image:
            if region is not None:
                width, height = image.size
                box = ocr_region_to_box(region, width, height)
                image = image.crop(box)
            data = pytesseract.image_to_data(image, output_type=Output.DICT)
    except Exception as exc:  # OCR is optional; preserve the image record on failure.
        return "", f"ocr_error: {type(exc).__name__}: {exc}", None

    text = _reconstruct_text_from_ocr_data(data)
    confidences = [float(c) for c in data.get("conf", []) if _is_valid_tesseract_conf(c)]
    if not confidences:
        return text, "ok", ("empty" if not text.strip() else "unknown")
    mean_conf = sum(confidences) / len(confidences)
    if mean_conf >= 70:
        label = "high"
    elif mean_conf >= 40:
        label = "medium"
    else:
        label = "low"
    return text, "ok", label


def preview_ocr(path: str | Path, *, region: tuple[float, float, float, float] | None = None) -> dict:
    """Run OCR on ``path`` without touching the database -- for a "test this
    region before saving it" button in the OCR-region configuration window.
    Plain public wrapper around :func:`_ocr_image`, returned as a dict
    instead of a bare tuple so the caller doesn't need to know the
    positional order.
    """
    text, status, confidence = _ocr_image(Path(path), region=region)
    return {"text": text, "status": status, "confidence": confidence}


# --- Saved OCR region (fraction-of-image tooltip crop) --------------------

def ensure_ocr_region_table(conn: sqlite3.Connection) -> None:
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS ocr_region_config (
            id INTEGER PRIMARY KEY CHECK (id = 1),
            left_frac REAL NOT NULL,
            top_frac REAL NOT NULL,
            right_frac REAL NOT NULL,
            bottom_frac REAL NOT NULL,
            updated_at TEXT NOT NULL
        )
        """
    )
    conn.commit()


def save_ocr_region(
    conn: sqlite3.Connection, *, left_frac: float, top_frac: float, right_frac: float, bottom_frac: float,
) -> None:
    """Remember a tooltip crop region (as fractions of the image) to apply
    to every image imported from now on, until changed or cleared.

    Single row by design (``ggg_app_config`` in ``ggg_auth.py`` uses the
    same pattern) -- one saved region at a time, matching one consistent
    screenshot-taking habit. Validated here rather than left to the
    caller, since a malformed region saved silently would then quietly
    crop every future import to something nonsensical.
    """
    if not (0.0 <= left_frac < right_frac <= 1.0 and 0.0 <= top_frac < bottom_frac <= 1.0):
        raise ValueError(
            "Região de OCR inválida: é preciso 0 <= esquerda < direita <= 1 "
            "e 0 <= topo < baixo <= 1 (frações da imagem)."
        )
    ensure_ocr_region_table(conn)
    conn.execute(
        """
        INSERT INTO ocr_region_config (id, left_frac, top_frac, right_frac, bottom_frac, updated_at)
        VALUES (1, ?, ?, ?, ?, ?)
        ON CONFLICT(id) DO UPDATE SET
            left_frac=excluded.left_frac, top_frac=excluded.top_frac,
            right_frac=excluded.right_frac, bottom_frac=excluded.bottom_frac,
            updated_at=excluded.updated_at
        """,
        (left_frac, top_frac, right_frac, bottom_frac, datetime.now(timezone.utc).isoformat()),
    )
    conn.commit()


def load_ocr_region(conn: sqlite3.Connection) -> tuple[float, float, float, float] | None:
    """Return the saved ``(left_frac, top_frac, right_frac, bottom_frac)``
    region, or ``None`` when none is configured -- the default, meaning
    OCR keeps reading the whole image exactly as before this feature.
    """
    ensure_ocr_region_table(conn)
    row = conn.execute(
        "SELECT left_frac, top_frac, right_frac, bottom_frac FROM ocr_region_config WHERE id=1"
    ).fetchone()
    if row is None:
        return None
    return (row["left_frac"], row["top_frac"], row["right_frac"], row["bottom_frac"])


def clear_ocr_region(conn: sqlite3.Connection) -> None:
    ensure_ocr_region_table(conn)
    conn.execute("DELETE FROM ocr_region_config WHERE id=1")
    conn.commit()


def _ahash_from_image(image, hash_size: int = 8) -> str | None:
    """aHash of an already-opened/in-memory image (a PIL ``Image``).

    Shared by the whole-screenshot hash below and by per-icon hashing in
    ``icon_recognition.py``, so both use the exact same heuristic instead
    of two slightly different reimplementations.
    """
    try:
        from PIL import Image as _Image
    except ImportError:
        return None
    try:
        small = image.convert("L").resize((hash_size, hash_size), _Image.LANCZOS)
        # Pillow >=13 deprecates getdata() in favor of get_flattened_data();
        # requirements-ocr.txt only pins Pillow>=10, so support both.
        if hasattr(small, "get_flattened_data"):
            pixels = list(small.get_flattened_data())
        else:
            pixels = list(small.getdata())
    except Exception:
        return None
    if not pixels:
        return None
    average = sum(pixels) / len(pixels)
    bits = "".join("1" if pixel >= average else "0" for pixel in pixels)
    return f"{int(bits, 2):0{len(pixels) // 4}x}"


def _average_hash(path: Path, hash_size: int = 8) -> str | None:
    """Whole-image perceptual hash (aHash), used only as a soft hint.

    This is a coarse, well-known heuristic: resize to a tiny grayscale
    grid and record which pixels are above/below the average brightness.
    It is cheap and dependency-light (Pillow only, already an optional
    dependency for OCR) but it hashes the *entire* screenshot, background
    included — two different stash tabs photographed the same way can
    come out "similar" by this measure. Treat matches as a prompt to look
    closer, never as proof of a duplicate.
    """
    try:
        from PIL import Image
    except ImportError:
        return None
    try:
        with Image.open(path) as image:
            return _ahash_from_image(image, hash_size=hash_size)
    except Exception:
        return None


def hamming_distance(hash_a: str, hash_b: str) -> int:
    return bin(int(hash_a, 16) ^ int(hash_b, 16)).count("1")


class _BKNode:
    __slots__ = ("record_id", "phash", "children")

    def __init__(self, record_id: int, phash: str):
        self.record_id = record_id
        self.phash = phash
        self.children: dict[int, "_BKNode"] = {}


class PerceptualHashIndex:
    """BK-tree over perceptual hashes, keyed by Hamming distance.

    A plain linear scan against every previously-imported image (what this
    project did before) is O(n) *per inserted image*, i.e. O(n^2) across a
    big batch. A BK-tree exploits the fact that Hamming distance is a
    proper metric (it satisfies the triangle inequality) to prune part of
    the tree on each lookup.

    Measured honestly (see the benchmark notes in the PR this was added
    in, not asymptotic theory): on a realistic, *clustered* set of hashes
    — which is what stash screenshots actually look like, since many
    share the same inventory background/UI chrome — this is noticeably
    faster than the linear scan at a few thousand images (roughly 1.5-2x
    in local measurements), though nowhere near a clean O(log n); pruning
    quality depends on how tight the threshold is relative to how
    clustered the data is, and Python's per-node overhead (dict lookups,
    function calls) eats into the win. On *literally uniform random*
    hashes — not what this app produces, but worth knowing — there's
    little to no benefit, because almost every node ends up within the
    threshold's pruning window anyway, and it can even be marginally
    slower than the plain scan. In short: a real, tested improvement for
    this app's actual workload, not a universal fix.

    It is rebuilt from the database once per :func:`ingest_paths` call
    (see :func:`build_phash_index`) rather than persisted, which keeps
    this simple and always consistent with what's on disk; the one-time
    O(n) build is unavoidable without a persistent index and is cheap
    compared to the O(n) *per image* cost it replaces.
    """

    def __init__(self):
        self._root: _BKNode | None = None
        self._size = 0

    def __len__(self) -> int:
        return self._size

    def add(self, record_id: int, phash: str) -> None:
        node = _BKNode(record_id, phash)
        self._size += 1
        if self._root is None:
            self._root = node
            return
        current = self._root
        while True:
            distance = hamming_distance(phash, current.phash)
            if distance == 0:
                # Exact phash collision with an existing node: still index
                # it (chained under a synthetic distance) so it's findable,
                # though in practice this only matters for pathological
                # inputs — normal images essentially never hash identically
                # unless they already look the same.
                distance = -1
            child = current.children.get(distance)
            if child is None:
                current.children[distance] = node
                return
            current = child

    def query_within(self, phash: str, threshold: int) -> tuple[int | None, int | None]:
        """Closest (record_id, distance) within ``threshold``, or ``(None, None)``."""
        if self._root is None:
            return None, None
        best_id, best_distance = None, None
        stack = [self._root]
        while stack:
            node = stack.pop()
            distance = hamming_distance(phash, node.phash)
            if distance <= threshold and (best_distance is None or distance < best_distance):
                best_id, best_distance = node.record_id, distance
            low, high = distance - threshold, distance + threshold
            for edge, child in node.children.items():
                # Triangle-inequality pruning: only descend where a match
                # within `threshold` is still arithmetically possible.
                if edge == -1 or low <= edge <= high:
                    stack.append(child)
        return best_id, best_distance


def build_phash_index(conn: sqlite3.Connection) -> PerceptualHashIndex:
    """Load every stored image hash into a fresh :class:`PerceptualHashIndex`."""
    index = PerceptualHashIndex()
    rows = conn.execute(
        "SELECT id, phash FROM records WHERE kind='image' AND phash IS NOT NULL"
    ).fetchall()
    for row in rows:
        index.add(int(row["id"]), row["phash"])
    return index


def _find_visual_duplicate(
    conn: sqlite3.Connection, phash: str, threshold: int,
    phash_index: PerceptualHashIndex | None = None,
) -> tuple[int | None, int | None]:
    """Closest visual-duplicate candidate, via the index when given.

    Only called when no exact (SHA-256) duplicate exists for this file, so
    every candidate returned here is necessarily a *different* file by
    content — no need to separately exclude the file's own hash/sha256.
    """
    if phash_index is not None:
        return phash_index.query_within(phash, threshold)
    best_id, best_distance = None, None
    rows = conn.execute(
        "SELECT id, phash FROM records WHERE kind='image' AND phash IS NOT NULL"
    ).fetchall()
    for row in rows:
        distance = hamming_distance(phash, row["phash"])
        if distance <= threshold and (best_distance is None or distance < best_distance):
            best_id, best_distance = int(row["id"]), distance
    return best_id, best_distance


def load_known_uniques(path: str | Path) -> dict[str, str | None]:
    """Load a user-supplied name index: ``{"item name": "base type or None"}``.

    The file is a simple JSON object the user maintains and verifies
    themselves (e.g. against the official wiki). This project does not
    ship or fetch one, so that no unverified item data ends up in
    anyone's catalog. Matching is case-insensitive on the item name.
    """
    import json

    raw = json.loads(Path(path).read_text(encoding="utf-8"))
    if not isinstance(raw, dict):
        raise ValueError("O catálogo de únicos deve ser um objeto JSON {nome: base}.")
    return {str(name).strip().lower(): base for name, base in raw.items()}


def _match_known_unique(
    item_name: str | None, rarity: str | None, base_name: str | None,
    catalog: dict[str, str | None] | None,
) -> str | None:
    """Return ``item_name`` when it's a confirmed match, else ``None``.

    Matching on the name alone would flag a Rare/Magic/Normal item that
    happens to share a name with a cataloged Unique (names aren't
    actually guaranteed unique across rarities), and would ignore the
    base type the catalog may supply — a real item wrongly parsed with
    the right name but the wrong base would still show up as "known"
    otherwise. So this requires Unique rarity, and when the catalog
    entry has a base recorded, requires it to match too; an entry with
    no base recorded (``None``) only confirms the name.
    """
    if not item_name or not catalog:
        return None
    if (rarity or "").strip().lower() != "unique":
        return None
    key = item_name.strip().lower()
    if key not in catalog:
        return None
    catalog_base = catalog[key]
    if catalog_base is not None:
        if not base_name or base_name.strip().lower() != catalog_base.strip().lower():
            return None
    return item_name


def load_legacy_signatures(path: str | Path) -> dict[str, list[dict[str, str]]]:
    """Load a user-supplied legacy-item reference index.

    File shape: ``{"item name": [{"pattern": "...", "note": "..."}]}``.
    Exactly like :func:`load_known_uniques`, this file is maintained and
    verified by the user themselves -- e.g. against the official wiki's
    "Legacy variants" section for that item, or their own firsthand
    knowledge of when/how they obtained it. This project does not ship
    or fetch one, so that no unverified or invented historical item data
    ends up in anyone's catalog (see the module docstring). A real,
    automatable data source was looked for and genuinely doesn't exist
    from here: the one site with clean old-vs-new stat tables blocks
    automated access, and every alternative either has no stat data at
    all or only prose-style version history, not a safe basis for a
    "verified" dataset.

    Each ``pattern`` is matched as a case-insensitive literal substring
    against the record's raw item text, not a numeric range comparison
    -- this project has no verified "current possible range" to compare
    against either, so the user is expected to supply the exact
    distinguishing wording/value they have already confirmed is
    legacy-only (e.g. a stat line whose value or phrasing doesn't match
    what the item can currently roll).
    """
    import json

    raw = json.loads(Path(path).read_text(encoding="utf-8"))
    if not isinstance(raw, dict):
        raise ValueError("O catálogo de itens legacy deve ser um objeto JSON {nome do item: [padrões]}.")
    result: dict[str, list[dict[str, str]]] = {}
    for name, entries in raw.items():
        if not isinstance(entries, list) or not entries:
            raise ValueError(f"'{name}' deve listar ao menos um padrão (objeto com a chave 'pattern').")
        cleaned: list[dict[str, str]] = []
        for entry in entries:
            if not isinstance(entry, dict) or not str(entry.get("pattern", "")).strip():
                raise ValueError(f"Cada padrão de '{name}' precisa da chave 'pattern' (texto não vazio).")
            cleaned.append({"pattern": str(entry["pattern"]), "note": str(entry.get("note", ""))})
        result[str(name).strip().lower()] = cleaned
    return result


def _match_legacy_signature(
    item_name: str | None, rarity: str | None, item_text: str | None,
    signatures: dict[str, list[dict[str, str]]] | None,
) -> str | None:
    """Return which user-supplied legacy pattern(s) matched, or ``None``.

    This is a hint only (stored in ``legacy_signature_match``), never a
    verdict: a matching pattern doesn't set ``legacy_status`` by itself
    -- see :func:`set_legacy_status`. Scoped to Unique rarity, same
    reasoning as :func:`_match_known_unique`: legacy variants as tracked
    here are a unique-item concept, and name alone is too weak a signal
    for anything broader.
    """
    if not item_name or not item_text or not signatures:
        return None
    if (rarity or "").strip().lower() != "unique":
        return None
    entries = signatures.get(item_name.strip().lower())
    if not entries:
        return None
    haystack = item_text.lower()
    matched = [entry["pattern"] for entry in entries if entry["pattern"].lower() in haystack]
    if not matched:
        return None
    return "; ".join(matched)


_LEGACY_STATUSES = {"not_evaluated", "legacy", "confirmed_current"}


def set_legacy_status(conn: sqlite3.Connection, record_id: int, status: str) -> None:
    """Manually set one record's ``legacy_status`` -- always a human decision.

    ``status`` must be one of ``"not_evaluated"``, ``"legacy"`` or
    ``"confirmed_current"``. Nothing in this module calls this
    automatically: ``legacy_signature_match`` only surfaces a candidate
    for review (see :func:`_match_legacy_signature`); it never sets this
    by itself, because a matched pattern is a hint, not proof -- ranges
    can coincide, and the user-supplied catalog itself might be wrong.
    """
    if status not in _LEGACY_STATUSES:
        raise ValueError(f"legacy_status inválido: {status!r} (use um de {sorted(_LEGACY_STATUSES)}).")
    conn.execute("UPDATE records SET legacy_status=? WHERE id=?", (status, record_id))
    conn.commit()


# Item-class strings as PoE's clipboard export actually writes them on the
# "Item Class:" line, lowercased for matching. This list is deliberately
# short: anything not recognized here falls through to a rarity-only
# category instead of being guessed at.
_CURRENCY_ITEM_CLASSES = {"currency", "stackable currency"}
_FRAGMENT_ITEM_CLASSES = {"map fragments"}
_MAP_ITEM_CLASSES = {"maps"}
_GEM_ITEM_CLASSES = {"active skill gems", "support skill gems"}
_DIVINATION_CARD_ITEM_CLASSES = {"divination card"}


def classify_item(rarity: str | None, item_class: str | None, known_unique_match: str | None = None) -> str:
    """A coarse, descriptive category — never a value judgement.

    This only groups a record by *what kind of thing it is* (currency,
    map, gem, a cataloged unique, ...), using signals already parsed onto
    the record. It says nothing about whether an item is valuable or
    junk — that needs real market data, which is what price_lookup.py is
    for, not a guess from rarity alone.
    """
    rarity_lower = (rarity or "").strip().lower()
    class_lower = (item_class or "").strip().lower()

    if class_lower in _FRAGMENT_ITEM_CLASSES:
        return "fragment"
    if class_lower in _CURRENCY_ITEM_CLASSES or rarity_lower == "currency":
        return "currency"
    if class_lower in _DIVINATION_CARD_ITEM_CLASSES or rarity_lower == "divination card":
        return "divination_card"
    if class_lower in _MAP_ITEM_CLASSES:
        return "map"
    if class_lower in _GEM_ITEM_CLASSES:
        return "gem"
    if rarity_lower == "quest item":
        return "quest_item"
    if rarity_lower == "unique":
        return "unique_known" if known_unique_match else "unique_unknown"
    if rarity_lower == "rare":
        return "rare"
    if rarity_lower == "magic":
        return "magic"
    if rarity_lower == "normal":
        return "normal"
    return "uncategorized"


def _insert_record(
    conn: sqlite3.Connection, *, kind: str, path: Path, digest: str,
    item_text: str = "", ocr_status: str = "not_attempted",
    source_tab: str | None = None, phash: str | None = None,
    ocr_confidence: str | None = None,
    known_uniques: dict[str, str | None] | None = None,
    legacy_signatures: dict[str, list[dict[str, str]]] | None = None,
    visual_duplicate_threshold: int = 10,
    phash_index: PerceptualHashIndex | None = None,
    identified: bool | None = None,
    corrupted: bool | None = None,
    stack_size: int | None = None,
    league: str | None = None,
    ggg_item_id: str | None = None,
) -> tuple[int, bool]:
    # "ggg_api" records have no real file on disk -- their "path" is a
    # synthetic, already-stable logical location (see ingest_api_item), so
    # it must be kept verbatim rather than resolved against the cwd.
    resolved = str(path) if kind == "ggg_api" else str(path.expanduser().resolve())
    existing_same = conn.execute(
        "SELECT id FROM records WHERE path=? AND sha256=? ORDER BY id LIMIT 1",
        (resolved, digest),
    ).fetchone()
    if existing_same:
        return int(existing_same["id"]), True

    duplicate = conn.execute(
        "SELECT id FROM records WHERE sha256=? ORDER BY id LIMIT 1", (digest,)
    ).fetchone()
    parsed = parse_item_text(item_text)
    known_unique_match = _match_known_unique(
        parsed["item_name"], parsed["rarity"], parsed["base_name"], known_uniques
    )
    legacy_signature_match = _match_legacy_signature(
        parsed["item_name"], parsed["rarity"], item_text, legacy_signatures
    )
    category = classify_item(parsed["rarity"], parsed["item_class"], known_unique_match)

    visual_duplicate_of, visual_duplicate_distance = (None, None)
    if kind == "image" and not duplicate and phash:
        visual_duplicate_of, visual_duplicate_distance = _find_visual_duplicate(
            conn, phash, threshold=visual_duplicate_threshold, phash_index=phash_index,
        )

    cursor = conn.execute("""
        INSERT INTO records (
            imported_at, kind, path, filename, sha256, duplicate_of,
            rarity, item_name, base_name, item_text, ocr_status,
            source_tab, phash, visual_duplicate_of, visual_duplicate_distance,
            ocr_confidence, known_unique_match, legacy_status, legacy_signature_match,
            item_class, category,
            item_level, identified, corrupted, stack_size, league, ggg_item_id, quality
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'not_evaluated', ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, (
        datetime.now(timezone.utc).isoformat(timespec="seconds"),
        kind, resolved, path.name, digest,
        int(duplicate["id"]) if duplicate else None,
        parsed["rarity"], parsed["item_name"], parsed["base_name"],
        item_text, ocr_status,
        source_tab, phash, visual_duplicate_of, visual_duplicate_distance,
        ocr_confidence, known_unique_match, legacy_signature_match, parsed["item_class"], category,
        parsed["item_level"],
        None if identified is None else int(identified),
        None if corrupted is None else int(corrupted),
        stack_size, league, ggg_item_id, parsed["quality"],
    ))
    conn.commit()
    new_id = int(cursor.lastrowid)
    if phash_index is not None and kind == "image" and phash:
        # So a later image in the same ingest_paths() batch can also be
        # compared against this one, without re-querying the database.
        phash_index.add(new_id, phash)
    return new_id, bool(duplicate)


def ingest_text_file(
    conn: sqlite3.Connection, path: str | Path, *,
    source_tab: str | None = None,
    known_uniques: dict[str, str | None] | None = None,
    legacy_signatures: dict[str, list[dict[str, str]]] | None = None,
) -> dict:
    source = Path(path)
    content = source.read_text(encoding="utf-8-sig", errors="replace")
    record_id, duplicate = _insert_record(
        conn, kind="item_text", path=source, digest=sha256_file(source),
        item_text=content, ocr_status="not_applicable",
        source_tab=source_tab, known_uniques=known_uniques, legacy_signatures=legacy_signatures,
    )
    return {"id": record_id, "duplicate": duplicate, "kind": "item_text", "path": str(source)}


def ingest_api_item(
    conn: sqlite3.Connection, *,
    item_text: str,
    record_path: str,
    digest: str,
    source_tab: str | None = None,
    identified: bool | None = None,
    corrupted: bool | None = None,
    stack_size: int | None = None,
    league: str | None = None,
    ggg_item_id: str | None = None,
    known_uniques: dict[str, str | None] | None = None,
    legacy_signatures: dict[str, list[dict[str, str]]] | None = None,
) -> dict:
    """Ingest one item that came from the official GGG API, not a file.

    There is no real file on disk for these records, so the caller
    supplies a synthesized clipboard-style ``item_text`` (see
    ``ggg_item_convert.synthesize_item_text``) plus a *stable* logical
    ``record_path`` (e.g. ``ggg-api://Standard/stash/<tab id>``) and a
    content ``digest`` (the item's own GGG-provided ``id`` works well —
    it is already a stable per-item identifier). Re-syncing the same,
    unchanged item is then recognised as "already imported" exactly the
    same way ``_insert_record`` already recognises an unchanged file by
    ``(path, sha256)``; an item that *moved* (same id, different tab or
    character) is flagged as a possible duplicate of the original row,
    which is the correct signal for "seen this exact item before, just
    somewhere else now".
    """
    record_id, duplicate = _insert_record(
        conn, kind="ggg_api", path=Path(record_path), digest=digest,
        item_text=item_text, ocr_status="not_applicable",
        source_tab=source_tab, known_uniques=known_uniques, legacy_signatures=legacy_signatures,
        identified=identified, corrupted=corrupted,
        stack_size=stack_size, league=league, ggg_item_id=ggg_item_id,
    )
    return {"id": record_id, "duplicate": duplicate, "kind": "ggg_api", "path": record_path}


def ingest_image(
    conn: sqlite3.Connection, path: str | Path, use_ocr: bool = True, *,
    source_tab: str | None = None,
    known_uniques: dict[str, str | None] | None = None,
    legacy_signatures: dict[str, list[dict[str, str]]] | None = None,
    visual_duplicate_threshold: int = 10,
    phash_index: PerceptualHashIndex | None = None,
    ocr_region: tuple[float, float, float, float] | None = None,
) -> dict:
    """Ingest one image.

    ``phash_index``, when given, is used (and updated) for the
    visual-duplicate lookup instead of scanning the whole table — see
    :class:`PerceptualHashIndex`. :func:`ingest_paths` always supplies
    one; called directly (as in standalone use or a single-file import)
    it falls back to the previous per-call table scan, which is fine for
    the occasional one-off image.

    ``ocr_region``, when given, is forwarded to :func:`_ocr_image` to crop
    the image to that sub-region before running OCR (see
    ``save_ocr_region``/``load_ocr_region``). ``None`` (the default) keeps
    the previous behaviour of reading the whole image.
    """
    source = Path(path)
    if source.suffix.lower() not in IMAGE_EXTENSIONS:
        raise ValueError(f"Formato de imagem não suportado: {source.suffix}")
    if use_ocr:
        text, status, confidence = _ocr_image(source, region=ocr_region)
    else:
        text, status, confidence = "", "disabled", None
    phash = _average_hash(source)
    record_id, duplicate = _insert_record(
        conn, kind="image", path=source, digest=sha256_file(source),
        item_text=text, ocr_status=status,
        source_tab=source_tab, phash=phash, ocr_confidence=confidence,
        known_uniques=known_uniques, legacy_signatures=legacy_signatures,
        visual_duplicate_threshold=visual_duplicate_threshold,
        phash_index=phash_index,
    )
    return {"id": record_id, "duplicate": duplicate, "kind": "image",
            "path": str(source), "ocr_status": status, "ocr_confidence": confidence}


def ingest_paths(
    conn: sqlite3.Connection, paths: Iterable[str | Path],
    use_ocr: bool = True, *,
    known_uniques: dict[str, str | None] | None = None,
    legacy_signatures: dict[str, list[dict[str, str]]] | None = None,
    progress_callback: Callable[[int, int, Path], None] | None = None,
    ocr_region: tuple[float, float, float, float] | None = None,
) -> list[dict]:
    """Ingest files and/or folders.

    When an entry in ``paths`` is a folder, every file found inside it
    (recursively) is tagged with that folder's name as ``source_tab`` —
    the intended usage is one folder per stash tab, e.g. a "Tab12_MF"
    folder holding that tab's screenshots. A bare file is tagged with its
    immediate parent folder's name as a best-effort fallback.

    ``progress_callback``, when given, is called after each file as
    ``callback(done, total, current_path)`` so a caller (e.g. the GUI) can
    show progress instead of appearing frozen on a large batch.

    ``ocr_region``, when given, is forwarded to every image's
    :func:`ingest_image` call (see ``load_ocr_region``) -- the caller is
    expected to load the saved region once and pass it here, rather than
    this function reaching into the database for it itself.

    Visual-duplicate lookups for every image in this call share one
    in-memory :class:`PerceptualHashIndex`, built once from the database
    up front, instead of each image re-scanning the whole table — see
    that class's docstring for why. It is only held for the duration of
    this call.
    """
    queued: list[tuple[Path, str]] = []
    for raw_path in paths:
        path = Path(raw_path)
        if path.is_dir():
            tab_label = path.name
            for candidate in sorted(p for p in path.rglob("*") if p.is_file()):
                queued.append((candidate, tab_label))
        else:
            queued.append((path, path.parent.name))

    phash_index = build_phash_index(conn)
    total = len(queued)
    results = []
    for done, (candidate, tab_label) in enumerate(queued, start=1):
        suffix = candidate.suffix.lower()
        if suffix in IMAGE_EXTENSIONS:
            results.append(ingest_image(
                conn, candidate, use_ocr=use_ocr, source_tab=tab_label, known_uniques=known_uniques,
                legacy_signatures=legacy_signatures,
                phash_index=phash_index, ocr_region=ocr_region,
            ))
        elif suffix == ".txt":
            results.append(ingest_text_file(
                conn, candidate, source_tab=tab_label, known_uniques=known_uniques,
                legacy_signatures=legacy_signatures,
            ))
        else:
            continue
        if progress_callback:
            progress_callback(done, total, candidate)
    return results


def export_csv(conn: sqlite3.Connection, destination: str | Path) -> int:
    rows = conn.execute("""
        SELECT id, imported_at, kind, filename, path, sha256, duplicate_of,
               rarity, item_name, base_name, item_class, item_level, category, ocr_status, ocr_confidence,
               source_tab, phash, visual_duplicate_of, visual_duplicate_distance,
               known_unique_match, legacy_status, legacy_signature_match, price_chaos, price_divine,
               price_status, price_checked_at,
               identified, corrupted, stack_size, league, ggg_item_id, quality, item_text
        FROM records ORDER BY id
    """).fetchall()
    columns = list(rows[0].keys()) if rows else [
        "id", "imported_at", "kind", "filename", "path", "sha256",
        "duplicate_of", "rarity", "item_name", "base_name", "ocr_status",
        "ocr_confidence", "source_tab", "phash", "visual_duplicate_of",
        "visual_duplicate_distance", "known_unique_match", "legacy_status",
        "legacy_signature_match", "item_text",
    ]
    with Path(destination).open("w", newline="", encoding="utf-8-sig") as stream:
        writer = csv.writer(stream)
        writer.writerow(columns)
        for row in rows:
            writer.writerow([row[column] for column in columns])
    return len(rows)


# Rarities where a name/base match across two different screenshots is a
# real, comparatively rare signal that they're the same physical item seen
# twice. Deliberately excludes Normal/Magic/Currency/Gem/Divination
# Card/Map: owning several of the exact same common item (many Leather
# Belts, many Portal Scrolls, many copies of the same gem) is completely
# normal, and including those rarities here would flood this report with
# items that are genuinely *not* duplicates of each other.
_DUPLICATE_SCAN_RARITIES = {"unique", "rare"}


def find_item_duplicate_groups(conn: sqlite3.Connection) -> list[dict]:
    """Group existing records that look like the same physical item,
    seen in more than one screenshot/import.

    This is a **review aid, never an automatic merge or delete** -- same
    spirit as the whole-image perceptual-hash hint computed during
    ingestion (``visual_duplicate_of``/``visual_duplicate_distance``).
    It only reads the ``records`` table; nothing here changes the
    database. The caller (the GUI) decides what, if anything, to do
    with a group -- typically deleting the extra copy via
    :func:`delete_record` once the user has looked at it.

    The grouping signature is ``(rarity, item_name, base_name,
    item_level, corrupted, identified)``, all case-insensitive on the
    text fields. See ``_DUPLICATE_SCAN_RARITIES`` above for why this
    only scans Unique and Rare records. Records missing *both*
    ``item_name`` and ``base_name`` (OCR failed, or the layout couldn't
    be determined) are never grouped -- there's nothing reliable to key
    on. ``identified``/``corrupted`` are only ever populated for
    GGG-API-sourced records today (OCR'd clipboard text doesn't carry
    them), so for a pure-OCR catalog this narrows nothing extra, but it
    avoids merging, say, an API-known corrupted copy with an OCR'd
    uncorrupted one that otherwise matches.

    **Known limitation, by design rather than oversight:** if
    ``item_level`` wasn't extracted for one of two screenshots of the
    truly same item (a crop that missed the "Item Level:" line, or an
    older import), the two won't match -- this function only ever
    under-reports candidates, never invents a match it can't support.

    Returns a list of groups (only those with 2+ members), each::

        {
            "rarity": str, "item_name": str | None, "base_name": str | None,
            "item_level": int | None,
            "members": [{"id", "path", "source_tab", "imported_at", "kind"}, ...],
        }

    ``members`` is sorted by import time (oldest first); groups are
    sorted largest-first, then by name, for a stable, useful default
    order.
    """
    placeholders = ",".join("?" for _ in _DUPLICATE_SCAN_RARITIES)
    rows = conn.execute(
        f"""
        SELECT id, path, source_tab, imported_at, kind, rarity, item_name, base_name,
               item_level, corrupted, identified
        FROM records
        WHERE LOWER(rarity) IN ({placeholders})
        """,
        tuple(_DUPLICATE_SCAN_RARITIES),
    ).fetchall()

    groups: dict[tuple, list[sqlite3.Row]] = {}
    for row in rows:
        name = (row["item_name"] or "").strip().lower()
        base = (row["base_name"] or "").strip().lower()
        if not name and not base:
            continue
        key = (
            (row["rarity"] or "").strip().lower(), name, base, row["item_level"],
            bool(row["corrupted"]), bool(row["identified"]),
        )
        groups.setdefault(key, []).append(row)

    result = []
    for members in groups.values():
        if len(members) < 2:
            continue
        ordered = sorted(members, key=lambda m: m["imported_at"] or "")
        result.append({
            "rarity": ordered[0]["rarity"],
            "item_name": ordered[0]["item_name"],
            "base_name": ordered[0]["base_name"],
            "item_level": ordered[0]["item_level"],
            "members": [
                {
                    "id": m["id"], "path": m["path"], "source_tab": m["source_tab"],
                    "imported_at": m["imported_at"], "kind": m["kind"],
                }
                for m in ordered
            ],
        })

    result.sort(key=lambda g: (-len(g["members"]), (g["item_name"] or g["base_name"] or "").lower()))
    return result


def delete_record(conn: sqlite3.Connection, record_id: int) -> bool:
    """Delete one catalog record by id.

    Only removes the database row (and bookkeeping that refers to it);
    it never touches the original image/text file on disk -- the user's
    own screenshots/exports are never modified or removed by this tool.

    Other records' ``duplicate_of``/``visual_duplicate_of`` pointers to
    this id are cleared (set to ``NULL``) rather than left dangling, so
    the main list doesn't go on reporting "duplicate of #<id>" for an id
    that no longer exists. Detected-icon rows from the optional,
    separately-created icon-recognition feature are cleaned up too, when
    that feature's table exists on this database (a database that never
    used that feature simply has nothing to clean up there).

    Returns ``True`` if a row was actually deleted, ``False`` if
    ``record_id`` didn't exist (nothing to do -- not an error).
    """
    conn.execute("UPDATE records SET duplicate_of=NULL WHERE duplicate_of=?", (record_id,))
    conn.execute("UPDATE records SET visual_duplicate_of=NULL WHERE visual_duplicate_of=?", (record_id,))
    try:
        conn.execute("DELETE FROM detected_icons WHERE record_id=?", (record_id,))
    except sqlite3.OperationalError:
        pass  # icon-recognition feature's tables were never created on this database
    cursor = conn.execute("DELETE FROM records WHERE id=?", (record_id,))
    conn.commit()
    return cursor.rowcount > 0
