"""
VideoForge Math Formula Cache

Persistent caching for rendered formulas and derivations.
"""

from __future__ import annotations
from dataclasses import dataclass, asdict
from pathlib import Path
from typing import Dict, Optional, Any, List
import hashlib
import json
import time
import sqlite3
import threading


@dataclass
class CacheEntry:
    """A cached formula entry."""
    key: str
    formula_latex: str
    style: str
    color: str
    background: str
    font_size: int
    alignment: str
    svg_content: str
    width: int
    height: int
    baseline: int
    created_at: float
    access_count: int = 0
    last_accessed: float = 0
    file_hash: str = ""


class FormulaCache:
    """Persistent formula cache with SQLite index."""

    def __init__(self, cache_dir: Path = Path("data/cache/math")):
        self.cache_dir = cache_dir
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        self.db_path = cache_dir / "formula_cache.db"
        self._lock = threading.RLock()
        self._init_db()

    def _init_db(self) -> None:
        """Initialize SQLite database."""
        with sqlite3.connect(self.db_path) as conn:
            conn.execute("""
                CREATE TABLE IF NOT EXISTS formulas (
                    key TEXT PRIMARY KEY,
                    formula_latex TEXT NOT NULL,
                    style TEXT NOT NULL,
                    color TEXT NOT NULL,
                    background TEXT NOT NULL,
                    font_size INTEGER NOT NULL,
                    alignment TEXT NOT NULL,
                    svg_content TEXT NOT NULL,
                    width INTEGER NOT NULL,
                    height INTEGER NOT NULL,
                    baseline INTEGER NOT NULL,
                    created_at REAL NOT NULL,
                    access_count INTEGER DEFAULT 0,
                    last_accessed REAL DEFAULT 0,
                    file_hash TEXT NOT NULL
                )
            """)
            conn.execute("""
                CREATE INDEX IF NOT EXISTS idx_formula_latex ON formulas(formula_latex)
            """)
            conn.execute("""
                CREATE INDEX IF NOT EXISTS idx_last_accessed ON formulas(last_accessed)
            """)

    def _compute_key(self, formula_latex: str, style: str, color: str,
                     background: str, font_size: int, alignment: str) -> str:
        """Compute cache key."""
        data = f"{formula_latex}:{style}:{color}:{background}:{font_size}:{alignment}"
        return hashlib.sha256(data.encode()).hexdigest()[:32]

    def get(self, formula_latex: str, style: str = "inline", color: str = "text_primary",
            background: str = "transparent", font_size: int = 24,
            alignment: str = "center") -> Optional[CacheEntry]:
        """Get cached formula."""
        key = self._compute_key(formula_latex, style, color, background, font_size, alignment)

        with self._lock:
            with sqlite3.connect(self.db_path) as conn:
                conn.row_factory = sqlite3.Row
                cursor = conn.execute(
                    "SELECT * FROM formulas WHERE key = ?", (key,)
                )
                row = cursor.fetchone()

                if row:
                    # Update access stats
                    conn.execute(
                        "UPDATE formulas SET access_count = access_count + 1, last_accessed = ? WHERE key = ?",
                        (time.time(), key)
                    )
                    conn.commit()

                    # Verify file exists
                    svg_file = self.cache_dir / f"{key}.svg"
                    png_file = self.cache_dir / f"{key}.png"
                    if svg_file.exists() and png_file.exists():
                        return CacheEntry(
                            key=row["key"],
                            formula_latex=row["formula_latex"],
                            style=row["style"],
                            color=row["color"],
                            background=row["background"],
                            font_size=row["font_size"],
                            alignment=row["alignment"],
                            svg_content=row["svg_content"],
                            width=row["width"],
                            height=row["height"],
                            baseline=row["baseline"],
                            created_at=row["created_at"],
                            access_count=row["access_count"],
                            last_accessed=row["last_accessed"],
                            file_hash=row["file_hash"],
                        )
        return None

    def put(self, entry: CacheEntry) -> None:
        """Store formula in cache."""
        with self._lock:
            # Save SVG file
            svg_file = self.cache_dir / f"{entry.key}.svg"
            svg_file.write_text(entry.svg_content, encoding="utf-8")

            # Note: PNG should be saved separately by caller

            with sqlite3.connect(self.db_path) as conn:
                conn.execute("""
                    INSERT OR REPLACE INTO formulas
                    (key, formula_latex, style, color, background, font_size, alignment,
                     svg_content, width, height, baseline, created_at, access_count,
                     last_accessed, file_hash)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """, (
                    entry.key, entry.formula_latex, entry.style, entry.color,
                    entry.background, entry.font_size, entry.alignment,
                    entry.svg_content, entry.width, entry.height, entry.baseline,
                    entry.created_at, entry.access_count, entry.last_accessed,
                    entry.file_hash,
                ))
                conn.commit()

    def put_rendered(self, formula_latex: str, style: str, color: str,
                     background: str, font_size: int, alignment: str,
                     svg_content: str, width: int, height: int, baseline: int,
                     png_data: bytes) -> CacheEntry:
        """Store a fully rendered formula."""
        key = self._compute_key(formula_latex, style, color, background, font_size, alignment)
        file_hash = hashlib.sha256(png_data).hexdigest()[:16]

        # Save PNG
        png_file = self.cache_dir / f"{key}.png"
        png_file.write_bytes(png_data)

        entry = CacheEntry(
            key=key,
            formula_latex=formula_latex,
            style=style,
            color=color,
            background=background,
            font_size=font_size,
            alignment=alignment,
            svg_content=svg_content,
            width=width,
            height=height,
            baseline=baseline,
            created_at=time.time(),
            file_hash=file_hash,
        )

        self.put(entry)
        return entry

    def has_png(self, key: str) -> bool:
        """Check if PNG exists for key."""
        return (self.cache_dir / f"{key}.png").exists()

    def load_png(self, key: str) -> Optional[bytes]:
        """Load PNG data for key."""
        png_file = self.cache_dir / f"{key}.png"
        if png_file.exists():
            return png_file.read_bytes()
        return None

    def remove(self, key: str) -> bool:
        """Remove entry from cache."""
        with self._lock:
            svg_file = self.cache_dir / f"{key}.svg"
            png_file = self.cache_dir / f"{key}.png"
            svg_file.unlink(missing_ok=True)
            png_file.unlink(missing_ok=True)

            with sqlite3.connect(self.db_path) as conn:
                cursor = conn.execute("DELETE FROM formulas WHERE key = ?", (key,))
                conn.commit()
                return cursor.rowcount > 0

    def clear(self, older_than_days: Optional[int] = None) -> int:
        """Clear cache entries."""
        with self._lock:
            with sqlite3.connect(self.db_path) as conn:
                if older_than_days:
                    cutoff = time.time() - older_than_days * 86400
                    cursor = conn.execute(
                        "SELECT key FROM formulas WHERE created_at < ?", (cutoff,)
                    )
                    keys = [row[0] for row in cursor.fetchall()]
                    for key in keys:
                        self.remove(key)
                    return len(keys)
                else:
                    # Clear all
                    for f in self.cache_dir.glob("*.svg"):
                        f.unlink(missing_ok=True)
                    for f in self.cache_dir.glob("*.png"):
                        f.unlink(missing_ok=True)
                    conn.execute("DELETE FROM formulas")
                    conn.commit()
                    cursor = conn.execute("SELECT COUNT(*) FROM formulas")
                    return cursor.fetchone()[0]

    def stats(self) -> Dict[str, Any]:
        """Get cache statistics."""
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.execute("SELECT COUNT(*) FROM formulas")
            count = cursor.fetchone()[0]

            cursor = conn.execute("SELECT SUM(access_count) FROM formulas")
            total_access = cursor.fetchone()[0] or 0

            cursor = conn.execute("SELECT COUNT(*) FROM formulas WHERE access_count = 0")
            never_used = cursor.fetchone()[0]

            # Disk usage
            total_size = sum(f.stat().st_size for f in self.cache_dir.glob("*") if f.is_file())

            return {
                "entries": count,
                "total_access": total_access,
                "never_used": never_used,
                "disk_size_bytes": total_size,
                "disk_size_mb": round(total_size / 1024 / 1024, 2),
            }

    def vacuum(self) -> None:
        """Vacuum database to reclaim space."""
        with sqlite3.connect(self.db_path) as conn:
            conn.execute("VACUUM")


# Global cache instance
_formula_cache: Optional[FormulaCache] = None


def get_formula_cache() -> FormulaCache:
    """Get global formula cache."""
    global _formula_cache
    if _formula_cache is None:
        _formula_cache = FormulaCache()
    return _formula_cache


__all__ = [
    "CacheEntry", "FormulaCache", "get_formula_cache",
]