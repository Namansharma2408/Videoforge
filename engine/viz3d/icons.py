"""Icon resolution for 3D scenes.

``resolve_icon`` turns whatever a prompt wrote ("db", "Database server",
"icon:lucide/cloud", "lucide/brain", "AI model", a path to an .svg) into an
SVG file. Lookup order: explicit path -> curated ``assets/icons/lucide`` ->
full Lucide set ``assets/icons/lucide_full`` -> concept keywords -> per-word
match. ``guess_icon`` picks an icon from a label alone, which is how
templates add tasteful icons when the prompt gave none.
"""

from __future__ import annotations

import re
from functools import lru_cache
from pathlib import Path
from typing import Dict, List, Optional

ROOT = Path(__file__).resolve().parents[2]
ICON_DIRS = [ROOT / "assets" / "icons" / "lucide", ROOT / "assets" / "icons" / "lucide_full"]

# Concept -> Lucide icon name. Keys are matched as whole words or phrases.
CONCEPTS: Dict[str, str] = {
    # computing
    "database": "database", "db": "database", "sql": "database", "postgres": "database", "mysql": "database",
    "table": "table", "server": "server", "backend": "server", "api": "webhook", "endpoint": "plug",
    "rest": "arrow-left-right", "http": "globe", "request": "send", "response": "reply",
    "client": "monitor-smartphone", "browser": "app-window", "frontend": "layout-dashboard", "web": "globe",
    "website": "globe", "internet": "globe", "network": "network", "router": "router", "wifi": "wifi",
    "cloud": "cloud", "aws": "cloud", "storage": "hard-drive", "disk": "hard-drive", "file": "file",
    "files": "files", "folder": "folder", "directory": "folder", "code": "code", "function": "square-function",
    "variable": "variable", "loop": "repeat", "bug": "bug", "debug": "bug", "error": "circle-x",
    "warning": "triangle-alert", "success": "circle-check", "ok": "circle-check", "check": "check",
    "test": "flask-conical", "terminal": "terminal", "cli": "terminal", "shell": "terminal", "git": "git-branch",
    "branch": "git-branch", "merge": "git-merge", "commit": "git-commit-horizontal", "deploy": "rocket",
    "release": "rocket", "build": "hammer", "docker": "container", "container": "container",
    "kubernetes": "ship-wheel", "cache": "zap", "memory": "memory-stick", "ram": "memory-stick", "cpu": "cpu",
    "processor": "cpu", "gpu": "microchip", "chip": "microchip", "queue": "list-ordered", "stack": "layers",
    "layer": "layers", "layers": "layers", "list": "list", "array": "brackets", "json": "braces",
    "object": "box", "class": "box", "package": "package", "module": "package", "library": "library",
    "search": "search", "find": "search", "sort": "arrow-down-wide-narrow", "filter": "filter",
    "hash": "hash", "key": "key", "lock": "lock", "secure": "shield-check", "security": "shield",
    "auth": "key-round", "login": "log-in", "logout": "log-out", "password": "key-round", "token": "ticket",
    "user": "user", "users": "users", "person": "user", "people": "users", "team": "users", "admin": "user-cog",
    "settings": "settings", "config": "settings", "email": "mail", "mail": "mail", "message": "message-square",
    "chat": "messages-square", "notification": "bell", "event": "calendar", "time": "clock", "clock": "clock",
    "timer": "timer", "speed": "gauge", "fast": "zap", "slow": "turtle", "performance": "gauge",
    "latency": "timer", "monitor": "monitor", "log": "scroll-text", "logs": "scroll-text", "metrics": "chart-line",
    "analytics": "chart-column", "chart": "chart-column", "graph": "chart-network", "tree": "network",
    "data": "database", "dataset": "sheet", "spreadsheet": "sheet", "csv": "sheet", "pipeline": "workflow",
    "workflow": "workflow", "flow": "workflow", "stream": "waves-horizontal", "load balancer": "split", "balancer": "split", "proxy": "shield-half", "gateway": "door-open", "event loop": "refresh-cw",
    "thread": "spline", "async": "refresh-cw", "sync": "refresh-cw", "mobile": "smartphone",
    "phone": "smartphone", "laptop": "laptop", "desktop": "monitor", "keyboard": "keyboard",
    "python": "code-xml", "javascript": "braces", "html": "code-xml", "css": "palette",
    # AI / science
    "ai": "brain-circuit", "ml": "brain-circuit", "model": "brain-circuit", "neural": "brain-circuit",
    "llm": "bot", "agent": "bot", "bot": "bot", "robot": "bot", "gpt": "sparkles", "prompt": "message-square-text",
    "brain": "brain", "pattern": "chart-scatter", "patterns": "chart-scatter", "prediction": "target", "predictions": "target", "predict": "target", "token": "puzzle", "tokens": "puzzle", "training": "dumbbell", "network": "network", "idea": "lightbulb", "learn": "graduation-cap", "learning": "graduation-cap",
    "training": "dumbbell", "embedding": "chart-scatter", "vector": "move-3d", "atom": "atom",
    "science": "flask-conical", "experiment": "flask-conical", "math": "sigma", "formula": "sigma",
    "calculator": "calculator", "dna": "dna", "planet": "earth", "earth": "earth", "space": "rocket",
    "star": "star", "energy": "zap", "power": "power", "battery": "battery-charging", "light": "lightbulb",
    # business / general
    "money": "banknote", "cost": "dollar-sign", "price": "tag", "revenue": "trending-up", "profit": "trending-up",
    "growth": "trending-up", "decline": "trending-down", "loss": "trending-down", "sales": "shopping-cart",
    "cart": "shopping-cart", "order": "shopping-bag", "orders": "shopping-bag", "checkout": "shopping-cart",
    "invoice": "receipt", "product": "package", "products": "package", "inventory": "warehouse",
    "customer": "user", "customers": "users", "account": "circle-user", "profile": "circle-user",
    "service": "server-cog", "services": "server-cog", "microservice": "boxes", "worker": "cog",
    "scheduler": "calendar-clock", "dns": "globe", "cdn": "globe", "load": "gauge", "index": "list-tree", "shop": "store", "store": "store", "bank": "landmark", "payment": "credit-card",
    "card": "credit-card", "wallet": "wallet", "goal": "target", "target": "target", "win": "trophy",
    "winner": "trophy", "award": "award", "rank": "medal", "home": "house", "house": "house",
    "building": "building-2", "company": "building-2", "factory": "factory", "map": "map", "location": "map-pin",
    "world": "globe", "global": "globe", "book": "book-open", "read": "book-open", "write": "pen-line",
    "edit": "pencil", "document": "file-text", "docs": "file-text", "note": "sticky-note", "image": "image",
    "photo": "image", "video": "video", "camera": "camera", "music": "music", "audio": "audio-lines",
    "sound": "volume-2", "heart": "heart", "health": "heart-pulse", "food": "utensils", "car": "car",
    "truck": "truck", "delivery": "truck", "plane": "plane", "travel": "plane", "school": "school",
    "question": "circle-help", "help": "circle-help", "info": "info", "tip": "lightbulb", "start": "play",
    "play": "play", "stop": "square", "pause": "pause", "end": "flag", "finish": "flag-triangle-right",
    "step": "footprints", "input": "log-in", "output": "log-out", "upload": "upload", "download": "download",
    "share": "share-2", "link": "link", "connect": "plug", "connection": "cable", "plugin": "puzzle",
    "puzzle": "puzzle", "tool": "wrench", "tools": "wrench", "fix": "wrench", "magic": "wand-sparkles",
    "new": "sparkles", "fire": "flame", "hot": "flame", "cold": "snowflake", "eye": "eye", "view": "eye",
    "hidden": "eye-off", "trash": "trash-2", "delete": "trash-2", "add": "plus", "remove": "minus",
    "compare": "git-compare", "versus": "swords", "balance": "scale", "law": "scale", "time travel": "rotate-ccw-clock",
    "history": "rotate-ccw-clock", "calendar": "calendar", "schedule": "calendar-clock",
}

STOPWORDS = {"the", "a", "an", "of", "and", "or", "to", "in", "on", "for", "with", "is", "are", "by"}


@lru_cache(maxsize=1)
def _index() -> Dict[str, Path]:
    found: Dict[str, Path] = {}
    for folder in reversed(ICON_DIRS):  # curated set wins on name clashes
        if folder.exists():
            for path in folder.glob("*.svg"):
                found[path.stem.lower()] = path
    return found


def available_icons() -> List[str]:
    return sorted(_index())


def _clean(text: str) -> str:
    text = str(text).strip().lower()
    text = re.sub(r"^(icon|illus|img):", "", text)
    text = re.sub(r"^(lucide|lucide_full|material|mdi)/", "", text)
    return text


def resolve_icon(name: Optional[str]) -> Optional[Path]:
    """Best SVG for ``name``; ``None`` when nothing sensible matches."""
    if not name or not isinstance(name, str):
        return None
    raw = name.strip()
    path = Path(raw)
    if path.suffix.lower() == ".svg":
        for candidate in (path, ROOT / path):
            if candidate.exists():
                return candidate.resolve()
    index = _index()
    key = _clean(raw)
    slugged = re.sub(r"[^a-z0-9]+", "-", key).strip("-")
    for candidate in (key, slugged):
        if candidate in index:
            return index[candidate]
    if key in CONCEPTS and CONCEPTS[key] in index:
        return index[CONCEPTS[key]]
    return guess_icon(key)


def guess_icon(label: str) -> Optional[Path]:
    """Pick an icon for free text by concept phrases, then single words."""
    index = _index()
    text = _clean(label)
    words = [w for w in re.findall(r"[a-z0-9+#]+", text) if w not in STOPWORDS]
    # Multi-word concepts first ("event loop"), then single words.
    for phrase, icon in CONCEPTS.items():
        if " " in phrase and phrase in text and icon in index:
            return index[icon]
    for word in words:
        icon = CONCEPTS.get(word) or CONCEPTS.get(word.rstrip("s"))
        if icon and icon in index:
            return index[icon]
    for word in words:
        if len(word) >= 3 and word in index:
            return index[word]
    return None


__all__ = ["resolve_icon", "guess_icon", "available_icons", "CONCEPTS"]
