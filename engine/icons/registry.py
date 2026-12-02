"""
VideoForge Icon Registry

Centralized icon registry with semantic mapping, categories, and metadata.
"""

from __future__ import annotations
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Optional, Set, Any
from enum import Enum
import json
import hashlib


class IconCategory(str, Enum):
    TECHNOLOGY = "technology"
    NETWORKING = "networking"
    SCIENCE = "science"
    MATHEMATICS = "mathematics"
    EDUCATION = "education"
    BIOLOGY = "biology"
    PHYSICS = "physics"
    CHEMISTRY = "chemistry"
    COMPUTER_SCIENCE = "computer_science"
    BUSINESS = "business"
    FINANCE = "finance"
    GEOGRAPHY = "geography"
    HISTORY = "history"
    GENERAL = "general"
    UI = "ui"
    ARROWS = "arrows"
    SHAPES = "shapes"


class IconSource(str, Enum):
    LUCIDE = "lucide"
    MATERIAL_SYMBOLS = "material_symbols"
    CUSTOM = "custom"
    PROGRAMMATIC = "programmatic"


@dataclass(frozen=True)
class IconMetadata:
    """Metadata for an icon."""
    name: str
    category: IconCategory
    source: IconSource
    license: str
    source_url: str
    author: str = ""
    attribution_required: bool = False
    attribution_text: str = ""
    tags: List[str] = field(default_factory=list)
    synonyms: List[str] = field(default_factory=list)
    viewbox: str = "0 0 24 24"
    colorable: bool = True
    stroke_width: float = 2.0
    sha256: str = ""


@dataclass
class IconEntry:
    """Runtime icon entry with loaded SVG content."""
    metadata: IconMetadata
    svg_content: str = ""
    file_path: Optional[Path] = None
    _raster_cache: Dict[tuple, Any] = field(default_factory=dict, repr=False)

    def get_svg(self) -> str:
        """Get SVG content, loading if needed."""
        if not self.svg_content and self.file_path:
            self.svg_content = self.file_path.read_text(encoding="utf-8")
        return self.svg_content

    def get_hash(self) -> str:
        """Get content hash for caching."""
        content = self.get_svg()
        return hashlib.sha256(content.encode()).hexdigest()[:16]


class IconRegistry:
    """Central icon registry with semantic search and mapping."""

    def __init__(self, assets_root: Path = Path("assets")):
        self.assets_root = assets_root
        self._icons: Dict[str, IconEntry] = {}
        self._by_category: Dict[IconCategory, Set[str]] = {}
        self._by_tag: Dict[str, Set[str]] = {}
        self._by_synonym: Dict[str, str] = {}
        self._semantic_map: Dict[str, str] = {}  # concept -> icon_id
        self._loaded = False

    def register(self, entry: IconEntry) -> None:
        """Register an icon."""
        icon_id = entry.metadata.name
        self._icons[icon_id] = entry

        # Index by category
        cat = entry.metadata.category
        if cat not in self._by_category:
            self._by_category[cat] = set()
        self._by_category[cat].add(icon_id)

        # Index by tags
        for tag in entry.metadata.tags:
            if tag not in self._by_tag:
                self._by_tag[tag] = set()
            self._by_tag[tag].add(icon_id)

        # Index by synonyms
        for syn in entry.metadata.synonyms:
            self._by_synonym[syn.lower()] = icon_id

    def get(self, icon_id: str) -> Optional[IconEntry]:
        """Get an icon by typed or legacy Lucide ID.

        Asset manifests use the public ``icon:lucide/name`` notation while
        earlier rendering and QA paths still request ``lucide/name``.  Keep
        both forms resolvable so a valid, on-disk icon cannot turn a render
        into a false QA failure.
        """
        if icon_id in self._icons:
            return self._icons[icon_id]
        if icon_id.startswith("icon:"):
            return self._icons.get(icon_id.removeprefix("icon:"))
        return self._icons.get(f"icon:{icon_id}")

    def get_by_synonym(self, synonym: str) -> Optional[IconEntry]:
        """Get icon by synonym."""
        icon_id = self._by_synonym.get(synonym.lower())
        if icon_id:
            return self._icons.get(icon_id)
        return None

    def search(self, query: str, category: Optional[IconCategory] = None) -> List[IconEntry]:
        """Search icons by query."""
        query = query.lower()
        results = []

        # Exact ID match
        if query in self._icons:
            return [self._icons[query]]

        # Synonym match
        syn_match = self.get_by_synonym(query)
        if syn_match:
            return [syn_match]

        # Tag/category search
        candidate_ids = set()
        if category:
            candidate_ids = self._by_category.get(category, set()).copy()
        else:
            for ids in self._by_category.values():
                candidate_ids.update(ids)

        # Filter by tag match
        for tag, ids in self._by_tag.items():
            if query in tag.lower():
                candidate_ids.update(ids)

        # Filter by name match
        for icon_id in list(candidate_ids):
            if query in icon_id.lower():
                candidate_ids.add(icon_id)

        # Return entries
        for icon_id in candidate_ids:
            entry = self._icons.get(icon_id)
            if entry:
                results.append(entry)

        # Sort by relevance (exact tag matches first)
        def relevance(entry):
            score = 0
            if query in entry.metadata.name.lower():
                score += 10
            for tag in entry.metadata.tags:
                if query == tag.lower():
                    score += 5
                elif query in tag.lower():
                    score += 2
            for syn in entry.metadata.synonyms:
                if query == syn.lower():
                    score += 5
            return -score

        results.sort(key=relevance)
        return results

    def get_category(self, category: IconCategory) -> List[IconEntry]:
        """Get all icons in a category."""
        return [self._icons[icon_id] for icon_id in self._by_category.get(category, set())]

    def map_semantic(self, concept: str, icon_id: str) -> None:
        """Map a semantic concept to an icon."""
        self._semantic_map[concept.lower()] = icon_id

    def get_semantic(self, concept: str) -> Optional[IconEntry]:
        """Get icon for a semantic concept."""
        icon_id = self._semantic_map.get(concept.lower())
        if icon_id:
            return self._icons.get(icon_id)
        # Fallback to search
        results = self.search(concept)
        return results[0] if results else None

    def load_manifest(self, manifest_path: Path) -> int:
        """Load icons from a manifest file."""
        data = json.loads(manifest_path.read_text(encoding="utf-8"))
        count = 0
        for entry_data in data.get("entries", []):
            metadata = IconMetadata(
                name=entry_data["id"],
                category=IconCategory(entry_data.get("category", "general")),
                source=IconSource(entry_data.get("source", "custom")),
                license=entry_data.get("license_spdx", ""),
                source_url=entry_data.get("source_url", ""),
                author=entry_data.get("author", ""),
                attribution_required=entry_data.get("attribution_required", False),
                attribution_text=entry_data.get("attribution_text", ""),
                tags=entry_data.get("tags", []),
                synonyms=entry_data.get("synonyms", []),
                viewbox=entry_data.get("viewbox", "0 0 24 24"),
                colorable=entry_data.get("colorable", True),
                stroke_width=entry_data.get("stroke_width", 2.0),
                sha256=entry_data.get("sha256", ""),
            )
            file_path = self.assets_root / entry_data["file"]
            entry = IconEntry(metadata=metadata, file_path=file_path)
            self.register(entry)
            count += 1
        return count

    def load_all_manifests(self) -> int:
        """Load all manifests from assets/manifests."""
        total = 0
        for manifest in (self.assets_root / "manifests").glob("*.json"):
            total += self.load_manifest(manifest)
        self._loaded = True
        return total

    def ensure_loaded(self) -> None:
        """Ensure manifests are loaded."""
        if not self._loaded:
            self.load_all_manifests()

    def stats(self) -> Dict[str, Any]:
        """Get registry statistics."""
        return {
            "total_icons": len(self._icons),
            "by_category": {cat.value: len(ids) for cat, ids in self._by_category.items()},
            "semantic_mappings": len(self._semantic_map),
        }


# Global registry instance
_registry: Optional[IconRegistry] = None


def get_icon_registry() -> IconRegistry:
    """Get the global icon registry."""
    global _registry
    if _registry is None:
        _registry = IconRegistry()
        _registry.ensure_loaded()
    return _registry


def register_icon(icon_id: str, **metadata) -> None:
    """Register a programmatic icon."""
    registry = get_icon_registry()
    meta = IconMetadata(
        name=icon_id,
        category=metadata.get("category", IconCategory.GENERAL),
        source=IconSource.PROGRAMMATIC,
        license=metadata.get("license", "MIT"),
        source_url=metadata.get("source_url", ""),
        tags=metadata.get("tags", []),
        synonyms=metadata.get("synonyms", []),
        viewbox=metadata.get("viewbox", "0 0 24 24"),
        colorable=metadata.get("colorable", True),
        stroke_width=metadata.get("stroke_width", 2.0),
    )
    entry = IconEntry(metadata=meta)
    registry.register(entry)


# ============================================================
# DEFAULT SEMANTIC MAPPINGS
# ============================================================

DEFAULT_SEMANTIC_MAP = {
    # Internet/Networking
    "internet": "icon:lucide/globe",
    "world": "icon:lucide/globe",
    "globe": "icon:lucide/globe",
    "network": "icon:lucide/network",
    "router": "icon:lucide/router",
    "server": "icon:lucide/server",
    "database": "icon:lucide/database",
    "cloud": "icon:lucide/cloud",
    "wifi": "icon:lucide/wifi",
    "signal": "icon:lucide/wifi",
    "cable": "icon:lucide/cable",
    "fiber": "icon:lucide/cable",
    "packet": "icon:lucide/package",
    "data_packet": "icon:lucide/package",
    "dns": "icon:lucide/search",
    "domain": "icon:lucide/globe",
    "ip_address": "icon:lucide/hash",
    "firewall": "icon:lucide/shield",
    "security": "icon:lucide/shield",
    "encryption": "icon:lucide/lock",
    "ssl": "icon:lucide/lock",
    "certificate": "icon:lucide/badge-check",

    # Devices
    "computer": "icon:lucide/monitor",
    "laptop": "icon:lucide/laptop",
    "phone": "icon:lucide/smartphone",
    "smartphone": "icon:lucide/smartphone",
    "tablet": "icon:lucide/tablet",
    "mobile": "icon:lucide/smartphone",
    "desktop": "icon:lucide/monitor",
    "device": "icon:lucide/cpu",

    # Programming
    "code": "icon:lucide/code",
    "terminal": "icon:lucide/terminal",
    "function": "icon:lucide/square-function",
    "variable": "icon:lucide/box",
    "api": "icon:lucide/link",
    "github": "icon:lucide/github",
    "git": "icon:lucide/git-branch",
    "bug": "icon:lucide/bug",
    "debug": "icon:lucide/bug",

    # Mathematics
    "graph": "icon:lucide/bar-chart",
    "chart": "icon:lucide/bar-chart",
    "plot": "icon:lucide/bar-chart",
    "equation": "icon:lucide/calculator",
    "geometry": "icon:lucide/triangle",
    "angle": "icon:lucide/triangle-right",
    "circle": "icon:lucide/circle",
    "square": "icon:lucide/square",
    "triangle": "icon:lucide/triangle",
    "vector": "icon:lucide/arrow-right",
    "matrix": "icon:lucide/layout-grid",
    "integral": "icon:lucide/square-sigma",
    "derivative": "icon:lucide/line-chart",
    "sum": "icon:lucide/sigma",
    "pi": "icon:lucide/pi",

    # Science
    "atom": "icon:lucide/atom",
    "molecule": "icon:lucide/flask-conical",
    "dna": "icon:lucide/dna",
    "cell": "icon:lucide/circle",
    "microscope": "icon:lucide/microscope",
    "telescope": "icon:lucide/telescope",
    "flask": "icon:lucide/flask-conical",
    "test_tube": "icon:lucide/test-tube",
    "periodic_table": "icon:lucide/table",
    "element": "icon:lucide/box",
    "reaction": "icon:lucide/refresh-cw",
    "catalyst": "icon:lucide/zap",
    "energy": "icon:lucide/zap",
    "wave": "icon:lucide/wave",
    "particle": "icon:lucide/circle",

    # Education
    "book": "icon:lucide/book",
    "graduation": "icon:lucide/graduation-cap",
    "school": "icon:lucide/school",
    "lesson": "icon:lucide/book-open",
    "quiz": "icon:lucide/circle-help",
    "question": "icon:lucide/circle-help",
    "answer": "icon:lucide/circle-check-big",
    "lightbulb": "icon:lucide/lightbulb",
    "idea": "icon:lucide/lightbulb",
    "brain": "icon:lucide/brain",
    "knowledge": "icon:lucide/book",

    # Business/Finance
    "money": "icon:lucide/dollar-sign",
    "currency": "icon:lucide/dollar-sign",
    "chart_up": "icon:lucide/trending-up",
    "chart_down": "icon:lucide/trending-down",
    "pie_chart": "icon:lucide/pie-chart",
    "bar_chart": "icon:lucide/bar-chart",
    "line_chart": "icon:lucide/activity",
    "report": "icon:lucide/file-text",
    "presentation": "icon:lucide/presentation",
    "briefcase": "icon:lucide/briefcase",
    "factory": "icon:lucide/factory",
    "warehouse": "icon:lucide/warehouse",

    # General/UI
    "home": "icon:lucide/house",
    "settings": "icon:lucide/settings",
    "menu": "icon:lucide/menu",
    "search": "icon:lucide/search",
    "filter": "icon:lucide/filter",
    "sort": "icon:lucide/arrow-up-down",
    "download": "icon:lucide/download",
    "upload": "icon:lucide/upload",
    "share": "icon:lucide/share-2",
    "link": "icon:lucide/link",
    "unlink": "icon:lucide/unlink",
    "copy": "icon:lucide/copy",
    "paste": "icon:lucide/clipboard",
    "delete": "icon:lucide/trash-2",
    "edit": "icon:lucide/square-pen",
    "save": "icon:lucide/save",
    "refresh": "icon:lucide/refresh-cw",
    "loading": "icon:lucide/loader",
    "check": "icon:lucide/check",
    "close": "icon:lucide/x",
    "plus": "icon:lucide/plus",
    "minus": "icon:lucide/minus",
    "arrow_up": "icon:lucide/arrow-up",
    "arrow_down": "icon:lucide/arrow-down",
    "arrow_left": "icon:lucide/arrow-left",
    "arrow_right": "icon:lucide/arrow-right",
    "expand": "icon:lucide/maximize",
    "collapse": "icon:lucide/minimize",
    "fullscreen": "icon:lucide/maximize",
    "zoom_in": "icon:lucide/zoom-in",
    "zoom_out": "icon:lucide/zoom-out",
}


def initialize_default_mappings(registry: IconRegistry) -> None:
    """Initialize default semantic mappings."""
    for concept, icon_id in DEFAULT_SEMANTIC_MAP.items():
        registry.map_semantic(concept, icon_id)


__all__ = [
    "IconCategory", "IconSource", "IconMetadata", "IconEntry",
    "IconRegistry", "get_icon_registry", "register_icon",
    "DEFAULT_SEMANTIC_MAP", "initialize_default_mappings",
]
