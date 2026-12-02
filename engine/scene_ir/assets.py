"""
VideoForge Scene IR - Assets Module

Asset references, management, and resolution.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Set
from enum import Enum
from pathlib import Path
import hashlib
import json

from .models import (
    AssetType,
    AssetReference,
    generate_id,
    StrictModel,
)


class AssetSource(str, Enum):
    """Asset source types."""
    LOCAL = "local"
    BUNDLED = "bundled"
    POLY_HAVEN = "poly_haven"
    BLENDERKIT = "blenderkit"
    SKETCHFAB = "sketchfab"
    TURBOSQUID = "turbosquid"
    CG_TRADER = "cgtrader"
    GITHUB = "github"
    CUSTOM_URL = "custom_url"


class AssetStatus(str, Enum):
    """Asset availability status."""
    AVAILABLE = "available"
    DOWNLOADING = "downloading"
    DOWNLOADED = "downloaded"
    FAILED = "failed"
    MISSING = "missing"
    LICENSE_RESTRICTED = "license_restricted"


@dataclass
class AssetMetadata:
    """Extended asset metadata."""
    asset_id: str
    name: str
    description: str = ""
    category: str = ""
    tags: List[str] = field(default_factory=list)
    author: str = ""
    license: str = ""
    license_url: str = ""
    attribution: str = ""
    version: str = "1.0"
    source: AssetSource = AssetSource.LOCAL
    source_url: str = ""
    file_path: str = ""
    file_size: int = 0
    checksum: str = ""
    format: str = ""
    blender_version_min: str = ""
    blender_version_max: str = ""
    dependencies: List[str] = field(default_factory=list)
    preview_image: str = ""
    dimensions: Dict[str, float] = field(default_factory=dict)  # x, y, z in meters
    polygon_count: int = 0
    vertex_count: int = 0
    texture_count: int = 0
    material_count: int = 0
    has_animation: bool = False
    has_rig: bool = False
    custom_properties: Dict[str, Any] = field(default_factory=dict)


@dataclass
class AssetVariant:
    """Asset variant (LOD, quality level, etc.)."""
    variant_id: str
    name: str
    description: str = ""
    file_path: str = ""
    quality_level: str = "medium"  # low, medium, high, ultra
    lod_level: int = 0
    file_size: int = 0
    polygon_count: int = 0
    custom_properties: Dict[str, Any] = field(default_factory=dict)


@dataclass
class AssetCollection:
    """Collection of related assets."""
    collection_id: str
    name: str
    description: str = ""
    asset_ids: List[str] = field(default_factory=list)
    tags: List[str] = field(default_factory=list)
    author: str = ""
    version: str = "1.0"
    metadata: Dict[str, Any] = field(default_factory=dict)


class AssetRegistry:
    """Central asset registry with search and resolution."""

    def __init__(self, assets_root: Path = Path("assets")):
        self.assets_root = assets_root
        self._assets: Dict[str, AssetMetadata] = {}
        self._variants: Dict[str, List[AssetVariant]] = {}
        self._collections: Dict[str, AssetCollection] = {}
        self._by_category: Dict[str, Set[str]] = {}
        self._by_tag: Dict[str, Set[str]] = {}
        self._by_source: Dict[AssetSource, Set[str]] = {}
        self._status: Dict[str, AssetStatus] = {}
        self._load_manifests()

    def _load_manifests(self) -> None:
        """Load asset manifests from disk."""
        manifests_dir = self.assets_root / "manifests"
        if not manifests_dir.exists():
            return

        for manifest_file in manifests_dir.glob("*.json"):
            try:
                data = json.loads(manifest_file.read_text(encoding="utf-8"))
                for entry in data.get("entries", []):
                    metadata = AssetMetadata(
                        asset_id=entry["id"],
                        name=entry.get("name", entry["id"]),
                        description=entry.get("description", ""),
                        category=entry.get("category", ""),
                        tags=entry.get("tags", []),
                        author=entry.get("author", ""),
                        license=entry.get("license_spdx", ""),
                        license_url=entry.get("license_url", ""),
                        attribution=entry.get("attribution_text", ""),
                        version=entry.get("version", "1.0"),
                        source=AssetSource(entry.get("source", "local")),
                        source_url=entry.get("source_url", ""),
                        file_path=entry.get("file", ""),
                        file_size=entry.get("file_size", 0),
                        checksum=entry.get("sha256", ""),
                        format=entry.get("format", ""),
                        blender_version_min=entry.get("blender_version_min", ""),
                        blender_version_max=entry.get("blender_version_max", ""),
                        dependencies=entry.get("dependencies", []),
                        preview_image=entry.get("preview", ""),
                        dimensions=entry.get("dimensions", {}),
                        polygon_count=entry.get("polygon_count", 0),
                        vertex_count=entry.get("vertex_count", 0),
                        texture_count=entry.get("texture_count", 0),
                        material_count=entry.get("material_count", 0),
                        has_animation=entry.get("has_animation", False),
                        has_rig=entry.get("has_rig", False),
                    )
                    self.register(metadata)

                    # Load variants
                    for variant_data in entry.get("variants", []):
                        variant = AssetVariant(
                            variant_id=variant_data["id"],
                            name=variant_data.get("name", variant_data["id"]),
                            description=variant_data.get("description", ""),
                            file_path=variant_data.get("file", ""),
                            quality_level=variant_data.get("quality", "medium"),
                            lod_level=variant_data.get("lod", 0),
                            file_size=variant_data.get("file_size", 0),
                            polygon_count=variant_data.get("polygon_count", 0),
                        )
                        self.add_variant(metadata.asset_id, variant)

            except Exception as e:
                print(f"Warning: Failed to load manifest {manifest_file}: {e}")

    def register(self, metadata: AssetMetadata) -> None:
        """Register an asset."""
        self._assets[metadata.asset_id] = metadata

        # Index by category
        if metadata.category:
            if metadata.category not in self._by_category:
                self._by_category[metadata.category] = set()
            self._by_category[metadata.category].add(metadata.asset_id)

        # Index by tags
        for tag in metadata.tags:
            if tag not in self._by_tag:
                self._by_tag[tag] = set()
            self._by_tag[tag].add(metadata.asset_id)

        # Index by source
        if metadata.source not in self._by_source:
            self._by_source[metadata.source] = set()
        self._by_source[metadata.source].add(metadata.asset_id)

        # Default status
        self._status[metadata.asset_id] = AssetStatus.AVAILABLE

    def add_variant(self, asset_id: str, variant: AssetVariant) -> None:
        """Add variant to asset."""
        if asset_id not in self._variants:
            self._variants[asset_id] = []
        self._variants[asset_id].append(variant)

    def add_collection(self, collection: AssetCollection) -> None:
        """Add asset collection."""
        self._collections[collection.collection_id] = collection

    def get(self, asset_id: str) -> Optional[AssetMetadata]:
        """Get asset by ID."""
        return self._assets.get(asset_id)

    def get_variants(self, asset_id: str) -> List[AssetVariant]:
        """Get asset variants."""
        return self._variants.get(asset_id, [])

    def get_best_variant(self, asset_id: str, quality: str = "medium") -> Optional[AssetVariant]:
        """Get best matching variant for quality level."""
        variants = self.get_variants(asset_id)
        if not variants:
            return None

        quality_order = {"low": 0, "medium": 1, "high": 2, "ultra": 3}
        target_q = quality_order.get(quality, 1)

        # Find exact match first
        for v in variants:
            if quality_order.get(v.quality_level, 1) == target_q:
                return v

        # Find closest
        best = None
        best_diff = float('inf')
        for v in variants:
            diff = abs(quality_order.get(v.quality_level, 1) - target_q)
            if diff < best_diff:
                best_diff = diff
                best = v
        return best

    def get_collection(self, collection_id: str) -> Optional[AssetCollection]:
        """Get collection by ID."""
        return self._collections.get(collection_id)

    def search(self, query: str = "", category: str = "", tags: List[str] = None,
               source: AssetSource = None, status: AssetStatus = None) -> List[AssetMetadata]:
        """Search assets."""
        candidates = set(self._assets.keys())

        if category:
            candidates &= self._by_category.get(category, set())

        if tags:
            for tag in tags:
                candidates &= self._by_tag.get(tag, set())

        if source:
            candidates &= self._by_source.get(source, set())

        if status:
            candidates = {aid for aid in candidates if self._status.get(aid) == status}

        if query:
            query = query.lower()
            filtered = set()
            for aid in candidates:
                asset = self._assets[aid]
                if (query in asset.asset_id.lower() or
                    query in asset.name.lower() or
                    query in asset.description.lower() or
                    any(query in tag.lower() for tag in asset.tags)):
                    filtered.add(aid)
            candidates = filtered

        return [self._assets[aid] for aid in sorted(candidates)]

    def get_by_category(self, category: str) -> List[AssetMetadata]:
        """Get all assets in category."""
        return [self._assets[aid] for aid in sorted(self._by_category.get(category, set()))]

    def get_by_tag(self, tag: str) -> List[AssetMetadata]:
        """Get all assets with tag."""
        return [self._assets[aid] for aid in sorted(self._by_tag.get(tag, set()))]

    def get_by_source(self, source: AssetSource) -> List[AssetMetadata]:
        """Get all assets from source."""
        return [self._assets[aid] for aid in sorted(self._by_source.get(source, set()))]

    def set_status(self, asset_id: str, status: AssetStatus) -> None:
        """Set asset status."""
        self._status[asset_id] = status

    def get_status(self, asset_id: str) -> AssetStatus:
        """Get asset status."""
        return self._status.get(asset_id, AssetStatus.MISSING)

    def resolve_path(self, asset_id: str, variant: str = "medium") -> Optional[Path]:
        """Resolve asset to local file path."""
        asset = self.get(asset_id)
        if not asset:
            return None

        # Try variant first
        var = self.get_best_variant(asset_id, variant)
        if var and var.file_path:
            path = self.assets_root / var.file_path
            if path.exists():
                return path

        # Fall back to main file
        if asset.file_path:
            path = self.assets_root / asset.file_path
            if path.exists():
                return path

        return None

    def verify_checksum(self, asset_id: str) -> bool:
        """Verify asset file checksum."""
        asset = self.get(asset_id)
        if not asset or not asset.checksum:
            return True  # No checksum to verify

        path = self.resolve_path(asset_id)
        if not path or not path.exists():
            return False

        sha256 = hashlib.sha256()
        with path.open("rb") as f:
            for chunk in iter(lambda: f.read(8192), b""):
                sha256.update(chunk)
        return sha256.hexdigest() == asset.checksum

    def stats(self) -> Dict[str, Any]:
        """Get registry statistics."""
        return {
            "total_assets": len(self._assets),
            "by_category": {cat: len(ids) for cat, ids in self._by_category.items()},
            "by_tag": {tag: len(ids) for tag, ids in self._by_tag.items()},
            "by_source": {src.value: len(ids) for src, ids in self._by_source.items()},
            "by_status": {status.value: sum(1 for s in self._status.values() if s == status)
                          for status in AssetStatus},
            "total_collections": len(self._collections),
        }


class AssetResolver:
    """Resolves asset references to concrete assets."""

    def __init__(self, registry: AssetRegistry):
        self.registry = registry
        self._cache: Dict[str, AssetMetadata] = {}

    def resolve(self, reference: AssetReference, quality: str = "medium") -> Optional[AssetMetadata]:
        """Resolve asset reference."""
        cache_key = f"{reference.id}:{quality}"
        if cache_key in self._cache:
            return self._cache[cache_key]

        asset = self.registry.get(reference.id)
        if not asset:
            return None

        # Verify type matches
        if reference.type != asset.category and reference.type.value != asset.category:
            # Allow some flexibility in type matching
            pass

        # Check version compatibility
        if reference.version and reference.version != asset.version:
            print(f"Warning: Asset version mismatch for {reference.id}: "
                  f"requested {reference.version}, found {asset.version}")

        self._cache[cache_key] = asset
        return asset

    def resolve_path(self, reference: AssetReference, quality: str = "medium") -> Optional[Path]:
        """Resolve reference to file path."""
        asset = self.resolve(reference, quality)
        if not asset:
            return None
        return self.registry.resolve_path(asset.asset_id, quality)

    def resolve_all(self, references: List[AssetReference], quality: str = "medium") -> Dict[str, AssetMetadata]:
        """Resolve multiple references."""
        return {ref.id: self.resolve(ref, quality) for ref in references if self.resolve(ref, quality)}


class AssetDownloader:
    """Downloads assets from external sources."""

    def __init__(self, registry: AssetRegistry, cache_dir: Path = Path("data/cache/assets")):
        self.registry = registry
        self.cache_dir = cache_dir
        self.cache_dir.mkdir(parents=True, exist_ok=True)

    def download(self, asset_id: str, url: str, expected_checksum: str = "",
                 progress_callback: callable = None) -> bool:
        """Download asset from URL."""
        import urllib.request

        self.registry.set_status(asset_id, AssetStatus.DOWNLOADING)

        try:
            dest_path = self.cache_dir / asset_id
            dest_path.parent.mkdir(parents=True, exist_ok=True)

            def report_hook(block_num, block_size, total_size):
                if progress_callback and total_size > 0:
                    progress_callback(min(block_num * block_size, total_size), total_size)

            urllib.request.urlretrieve(url, dest_path, reporthook=report_hook)

            # Verify checksum
            if expected_checksum:
                sha256 = hashlib.sha256()
                with dest_path.open("rb") as f:
                    for chunk in iter(lambda: f.read(8192), b""):
                        sha256.update(chunk)
                if sha256.hexdigest() != expected_checksum:
                    dest_path.unlink(missing_ok=True)
                    self.registry.set_status(asset_id, AssetStatus.FAILED)
                    return False

            # Update registry
            asset = self.registry.get(asset_id)
            if asset:
                asset.file_path = str(dest_path.relative_to(self.registry.assets_root))
                asset.checksum = expected_checksum or sha256.hexdigest()
                asset.file_size = dest_path.stat().st_size

            self.registry.set_status(asset_id, AssetStatus.DOWNLOADED)
            return True

        except Exception as e:
            print(f"Download failed for {asset_id}: {e}")
            self.registry.set_status(asset_id, AssetStatus.FAILED)
            return False

    def download_poly_haven(self, asset_id: str, asset_type: str,
                             resolution: str = "2k", progress_callback: callable = None) -> bool:
        """Download from Poly Haven."""
        # Poly Haven API integration would go here
        # This is a placeholder
        return False

    def download_blenderkit(self, asset_id: str, api_key: str,
                             progress_callback: callable = None) -> bool:
        """Download from BlenderKit."""
        # BlenderKit API integration would go here
        # This is a placeholder
        return False


# Educational asset collections
EDUCATIONAL_ASSET_COLLECTIONS = {
    "basic_shapes": {
        "name": "Basic Geometric Shapes",
        "description": "Primitive shapes for geometry education",
        "assets": [
            "cube", "sphere", "cylinder", "cone", "torus", "plane",
            "pyramid", "prism", "tetrahedron", "octahedron",
        ],
    },
    "math_visualization": {
        "name": "Mathematical Visualization Assets",
        "description": "Surfaces, curves, and coordinate systems for calculus",
        "assets": [
            "coordinate_system_3d", "function_surface", "vector_field",
            "gradient_visualization", "tangent_plane", "normal_vectors",
        ],
    },
    "physics_simulation": {
        "name": "Physics Simulation Assets",
        "description": "Rigid bodies, springs, pendulums, projectiles",
        "assets": [
            "rigid_body_cube", "rigid_body_sphere", "spring", "pendulum",
            "projectile_marker", "force_arrow", "velocity_arrow",
            "collision_effect", "incline_plane", "pulley_system",
        ],
    },
    "chemistry_molecules": {
        "name": "Chemistry Molecular Models",
        "description": "Atoms, bonds, molecular geometries",
        "assets": [
            "atom_hydrogen", "atom_carbon", "atom_nitrogen", "atom_oxygen",
            "single_bond", "double_bond", "triple_bond", "hydrogen_bond",
            "molecule_water", "molecule_methane", "molecule_glucose",
            "dna_base_pair", "amino_acid", "protein_helix", "protein_sheet",
        ],
    },
    "cs_data_structures": {
        "name": "Computer Science Data Structures",
        "description": "Visual representations of data structures",
        "assets": [
            "array_cell", "linked_list_node", "tree_node", "graph_node",
            "stack_frame", "queue_cell", "hash_bucket", "heap_node",
            "trie_node", "bst_node", "avl_node", "rb_tree_node",
        ],
    },
    "network_topology": {
        "name": "Network Topology Assets",
        "description": "Network devices and connections",
        "assets": [
            "router", "switch", "firewall", "load_balancer", "server",
            "client", "database", "cache", "cdn_node", "api_gateway",
            "ethernet_cable", "fiber_cable", "wifi_signal", "packet",
        ],
    },
    "computer_architecture": {
        "name": "Computer Architecture Components",
        "description": "CPU, memory, bus, and peripheral components",
        "assets": [
            "cpu_core", "alu", "register_file", "cache_l1", "cache_l2",
            "ram_module", "rom_chip", "bus_controller", "interrupt_controller",
            "gpu_core", "tensor_core", "memory_controller", "northbridge",
            "southbridge", "pcie_slot", "usb_controller", "network_card",
        ],
    },
    "scientific_instruments": {
        "name": "Scientific Laboratory Equipment",
        "description": "Microscopes, spectrometers, and lab equipment",
        "assets": [
            "microscope_optical", "microscope_electron", "spectrometer",
            "centrifuge", "pcr_machine", "gel_electrophoresis", "pipette",
            "petri_dish", "test_tube", "beaker", "flask_erlenmeyer",
            "flask_volumetric", "burette", "balance_analytical", "ph_meter",
        ],
    },
}


def create_educational_collections(registry: AssetRegistry) -> None:
    """Create educational asset collections in registry."""
    for coll_id, coll_data in EDUCATIONAL_ASSET_COLLECTIONS.items():
        collection = AssetCollection(
            collection_id=coll_id,
            name=coll_data["name"],
            description=coll_data["description"],
            asset_ids=coll_data["assets"],
            tags=["educational", coll_id],
        )
        registry.add_collection(collection)


__all__ = [
    "AssetSource",
    "AssetStatus",
    "AssetMetadata",
    "AssetVariant",
    "AssetCollection",
    "AssetRegistry",
    "AssetResolver",
    "AssetDownloader",
    "EDUCATIONAL_ASSET_COLLECTIONS",
    "create_educational_collections",
]