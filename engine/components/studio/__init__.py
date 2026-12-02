"""Local web studio for browsing and assembling VideoForge components.

The server intentionally listens on loopback only. Its API accepts SceneSpec JSON,
never markup, file uploads, arbitrary paths, commands, or network destinations.
"""

from .server import serve

__all__ = ["serve"]
