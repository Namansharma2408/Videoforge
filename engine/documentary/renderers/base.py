from __future__ import annotations

from abc import ABC, abstractmethod
from pathlib import Path
from typing import Any


class ShotRenderer(ABC):
    engine: str

    @abstractmethod
    def validate(self, shot: dict[str, Any]) -> list[str]: ...

    @abstractmethod
    def prepare(self, shot: dict[str, Any], work: Path, width: int, height: int, fps: int) -> dict[str, Any]: ...

    @abstractmethod
    def render(self, job: dict[str, Any]) -> Path: ...

    def probe(self, output: Path) -> dict[str, Any]:
        import json
        import subprocess
        result = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
                                 "stream=width,height,r_frame_rate,nb_frames,duration", "-of", "json", str(output)],
                                check=True, capture_output=True, text=True)
        stream = json.loads(result.stdout)["streams"][0]
        return {"path": str(output), "width": int(stream["width"]), "height": int(stream["height"]),
                "fps": stream["r_frame_rate"], "frame_count": int(stream.get("nb_frames") or 0),
                "duration": float(stream.get("duration") or 0)}

    def collect_events(self, job: dict[str, Any]) -> list[dict[str, Any]]:
        return job.get("events", [])
