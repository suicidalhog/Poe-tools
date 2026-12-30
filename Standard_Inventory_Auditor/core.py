"""Core functions for the local PoE Standard Inventory Auditor."""
from __future__ import annotations

import csv
import hashlib
import os
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterable

IMAGE_EXTENSIONS = {".png", ".jpg", ".jpeg", ".webp", ".bmp", ".tif", ".tiff"}


def default_database_path() -> Path:
    if os.name == "nt":
        root = Path(os.environ.get("LOCALAPPDATA", Path.home() / "AppData/Local"))
        folder = root / "PoEStandardAuditor"
    else:
        folder = Path(os.environ.get("XDG_DATA_HOME", Path.home() / ".local/share")) / "poe-standard-auditor"
    folder.mkdir(parents=True, exist_ok=True)
    return folder / "auditor.sqlite3"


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
            FOREIGN KEY(duplicate_of) REFERENCES records(id)
        )
    """)
    conn.execute("CREATE INDEX IF NOT EXISTS idx_records_sha256 ON records(sha256)")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_records_kind ON records(kind)")
    conn.commit()
    return conn


def sha256_file(path: str | Path, chunk_size: int = 1024 * 1024) -> str:
    digest = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for chunk in iter(lambda: stream.read(chunk_size), b""):
            digest.update(chunk)
    return digest.hexdigest()


def parse_item_text(text: str) -> dict[str, str | None]:
    lines = [line.strip() for line in text.replace("\r", "").split("\n")]
    lines = [line for line in lines if line and not set(line) <= {"-", "="}]
    rarity = None
    item_class = None
    for line in lines:
        lower = line.lower()
        if lower.startswith("rarity:"):
            rarity = line.split(":", 1)[1].strip()
        elif lower.startswith("item class:"):
            item_class = line.split(":", 1)[1].strip()

    # Clipboard item text normally places the item name immediately after Rarity.
    title = None
    base = None
    if rarity and len(lines) >= 2:
        try:
            rarity_index = next(i for i, line in enumerate(lines) if line.lower().startswith("rarity:"))
            if rarity_index + 1 < len(lines):
                title = lines[rarity_index + 1]
            if rarity_index + 2 < len(lines):
                candidate = lines[rarity_index + 2]
                if not candidate.lower().startswith(("item level:", "item class:", "requirements:", "sockets:")):
                    base = candidate
        except StopIteration:
            pass
    return {"rarity": rarity, "item_name": title, "base_name": base or item_class}


def _insert_record(conn: sqlite3.Connection, *, kind: str, path: Path, digest: str,
                   item_text: str = "", ocr_status: str = "not_attempted") -> tuple[int, bool]:
    resolved = str(path.expanduser().resolve())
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
    cursor = conn.execute("""
        INSERT INTO records (
            imported_at, kind, path, filename, sha256, duplicate_of,
            rarity, item_name, base_name, item_text, ocr_status
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, (
        datetime.now(timezone.utc).isoformat(timespec="seconds"),
        kind, resolved, path.name, digest,
        int(duplicate["id"]) if duplicate else None,
        parsed["rarity"], parsed["item_name"], parsed["base_name"],
        item_text, ocr_status,
    ))
    conn.commit()
    return int(cursor.lastrowid), bool(duplicate)


def ingest_text_file(conn: sqlite3.Connection, path: str | Path) -> dict:
    source = Path(path)
    content = source.read_text(encoding="utf-8-sig", errors="replace")
    record_id, duplicate = _insert_record(
        conn, kind="item_text", path=source, digest=sha256_file(source),
        item_text=content, ocr_status="not_applicable",
    )
    return {"id": record_id, "duplicate": duplicate, "kind": "item_text", "path": str(source)}


def _ocr_image(path: Path) -> tuple[str, str]:
    try:
        from PIL import Image
        import pytesseract
        with Image.open(path) as image:
            return pytesseract.image_to_string(image), "ok"
    except ImportError:
        return "", "ocr_dependencies_missing"
    except Exception as exc:  # OCR is optional; preserve the image record on failure.
        return "", f"ocr_error: {type(exc).__name__}: {exc}"


def ingest_image(conn: sqlite3.Connection, path: str | Path, use_ocr: bool = True) -> dict:
    source = Path(path)
    if source.suffix.lower() not in IMAGE_EXTENSIONS:
        raise ValueError(f"Formato de imagem não suportado: {source.suffix}")
    text, status = _ocr_image(source) if use_ocr else ("", "disabled")
    record_id, duplicate = _insert_record(
        conn, kind="image", path=source, digest=sha256_file(source),
        item_text=text, ocr_status=status,
    )
    return {"id": record_id, "duplicate": duplicate, "kind": "image",
            "path": str(source), "ocr_status": status}


def ingest_paths(conn: sqlite3.Connection, paths: Iterable[str | Path],
                 use_ocr: bool = True) -> list[dict]:
    results = []
    for raw_path in paths:
        path = Path(raw_path)
        if path.is_dir():
            candidates = sorted(p for p in path.rglob("*") if p.is_file())
        else:
            candidates = [path]
        for candidate in candidates:
            suffix = candidate.suffix.lower()
            if suffix in IMAGE_EXTENSIONS:
                results.append(ingest_image(conn, candidate, use_ocr=use_ocr))
            elif suffix == ".txt":
                results.append(ingest_text_file(conn, candidate))
    return results


def export_csv(conn: sqlite3.Connection, destination: str | Path) -> int:
    rows = conn.execute("""
        SELECT id, imported_at, kind, filename, path, sha256, duplicate_of,
               rarity, item_name, base_name, ocr_status, item_text
        FROM records ORDER BY id
    """).fetchall()
    columns = list(rows[0].keys()) if rows else [
        "id", "imported_at", "kind", "filename", "path", "sha256",
        "duplicate_of", "rarity", "item_name", "base_name", "ocr_status", "item_text"
    ]
    with Path(destination).open("w", newline="", encoding="utf-8-sig") as stream:
        writer = csv.writer(stream)
        writer.writerow(columns)
        for row in rows:
            writer.writerow([row[column] for column in columns])
    return len(rows)
