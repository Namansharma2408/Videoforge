"""Loopback-only HTTP server and API for Component Studio."""

from __future__ import annotations

import gzip
import json
import math
import os
import queue
import re
import threading
from tempfile import TemporaryDirectory
import uuid
from dataclasses import dataclass
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlsplit

from . import ui

_CACHE = Path(__file__).resolve().parent / "cache"
_PROJECT_ROOT = Path(__file__).resolve().parents[3]
_MAX_BODY = 1_000_000
_SAFE_ID = re.compile(r"^[a-zA-Z0-9_.:-]{1,160}$")


def _contracts():
    """Import app contracts only when a Studio operation needs them."""
    from engine.components.registry import catalog, get, search
    from engine.components.scene import SceneSpec, browser_preview, render_scene
    return catalog, get, search, SceneSpec, browser_preview, render_scene


def component_json(component: Any) -> dict[str, Any]:
    if hasattr(component, "model_dump"):
        return component.model_dump(mode="json")
    raise TypeError("Component registry entries must be Pydantic models")


def _public_component(component: Any) -> dict[str, Any]:
    data = component_json(component)
    # Expose only the ID-based route, never the registry's local filesystem path.
    if data.get("preview"):
        data["preview"] = f"/api/components/{data['id']}/preview"
    return data


def list_components(query: str = "", category: str | None = None,
                    engine: str | None = None) -> list[dict[str, Any]]:
    catalog, _get, search, *_ = _contracts()
    entries = search(query=query, category=category, engine=engine) if query or category or engine else catalog()
    return [_public_component(entry) for entry in entries]


def read_component(component_id: str) -> dict[str, Any]:
    if not _SAFE_ID.fullmatch(component_id):
        raise ValueError("Invalid component id")
    _catalog, get, *_ = _contracts()
    return _public_component(get(component_id))


def approved_component_preview(component_id: str) -> tuple[Path, str] | None:
    """Resolve only catalog-declared files in the two approved preview galleries."""
    if not _SAFE_ID.fullmatch(component_id):
        raise ValueError("Invalid component id")
    _catalog, get, *_ = _contracts()
    entry = component_json(get(component_id))
    declared = entry.get("preview")
    if not declared:
        return None
    candidate = Path(declared)
    if not candidate.is_absolute():
        candidate = _PROJECT_ROOT / candidate
    candidate = candidate.resolve()
    relative_roots = (Path("data/output/components"), Path("data/output/component-benchmarks"))
    for relative_root in relative_roots:
        root = (_PROJECT_ROOT / relative_root).resolve()
        expected = _PROJECT_ROOT / relative_root / component_id / "preview.mp4"
        # Compare the resolved target to the literal approved location as well as the
        # resolved root, so symlinks cannot redirect an allowlisted name elsewhere.
        if candidate == expected and candidate.is_relative_to(root) and candidate.is_file():
            return candidate, "video/mp4"
    return None


def validate_scene(payload: Any):
    if not isinstance(payload, dict):
        raise ValueError("Scene payload must be a JSON object")
    *_, SceneSpec, _browser_preview, _render_scene = _contracts()
    return SceneSpec.model_validate(payload)


def preview_document(payload: Any) -> str:
    *_, SceneSpec, browser_preview, _render_scene = _contracts()
    scene = payload if isinstance(payload, SceneSpec) else SceneSpec.model_validate(payload)
    # Keep the scene clock but cap raster work for interactive playback.
    scale = min(1, 960 / max(scene.width, scene.height), math.sqrt(518400 / (scene.width * scene.height)))
    if scale < 1:
        scene = scene.model_copy(update={"width": max(2, round(scene.width * scale / 2) * 2),
                                         "height": max(2, round(scene.height * scale / 2) * 2)})
    result = None
    if len(scene.components) == 1 and hasattr(scene.components[0], "component"):
        from engine.components.scene import compile_layers

        layer = compile_layers(scene)[0]
        if layer["engine"] == "html":
            from engine.documentary.renderers.html import HTMLRenderer

            shot = {"id": layer["id"], "template": layer["template"], "params": layer["params"],
                    "target_seconds": layer["duration_frames"] / scene.fps}
            result = HTMLRenderer().preview_html(shot, size=(scene.width, scene.height))
            # Canvas simulations use their original timing and letterbox to the player.
            result = result.replace("</body>", f"""<script>
const visual=document.querySelector('canvas');
visual.id='stage';
visual.style.width='{scene.width}px';
visual.style.height='{scene.height}px';
window.vfRender=frame=>{{
 const local=frame-{layer["start_frame"]};
 visual.style.visibility=local>=0&&local<{layer["duration_frames"]}?'visible':'hidden';
 if(visual.style.visibility==='visible')window.simulation.renderFrame(local/{scene.fps});
}};
</script></body>""")
    if result is None:
        result = browser_preview(scene)
    if not isinstance(result, str):
        raise TypeError("browser_preview must return HTML text")
    controls = f'''<script>
(()=>{{const root=document.getElementById('stage'),w={scene.width},h={scene.height},fps={scene.fps},frames=Math.round({scene.duration}*fps);
function fit(){{if(!root)return;const scale=Math.min(innerWidth/w,innerHeight/h);root.style.transformOrigin='top left';root.style.transform=`scale(${{scale}})`;document.documentElement.style.width='100%';document.documentElement.style.height='100%';document.body.style.width='100%';document.body.style.height='100%'}}
fit();addEventListener('resize',fit);let raf=0,playing=false,currentFrame=0;
function seek(frame){{if(frame===currentFrame)return;currentFrame=frame;window.vfRender(frame)}}
window.vfRender?.(0);
addEventListener('message',e=>{{if(e.source!==parent||!e.data||!window.vfRender)return;if(e.data.type==='studio-seek'){{playing=false;cancelAnimationFrame(raf);seek(Math.max(0,Math.min(frames-1,Math.round(Number(e.data.time||0)*fps))))}}if(e.data.type==='studio-play'){{playing=!playing;cancelAnimationFrame(raf);let start=performance.now(),nextTick=start,base=currentFrame>=frames-1?0:currentFrame;const tick=now=>{{if(!playing)return;let frame=base+Math.floor((now-start)*fps/1000);if(frame>=frames){{playing=false;seek(frames-1);return}}if(now>=nextTick){{seek(frame);nextTick=Math.max(now,nextTick+1000/24)}}raf=requestAnimationFrame(tick)}};if(playing)raf=requestAnimationFrame(tick)}}}});
}})();</script>'''
    return result.replace("</body>", controls + "</body>")


def export_scene(payload: Any) -> bytes:
    scene = validate_scene(payload)
    return json.dumps(scene.model_dump(mode="json"), indent=2, ensure_ascii=False).encode("utf-8")


@dataclass
class RenderJob:
    id: str
    scene_data: dict[str, Any]
    status: str = "queued"
    output: str | None = None
    error: str | None = None


class RenderQueue:
    """Small in-process render queue; output paths are generated by this service."""

    def __init__(self, cache_dir: Path | None = None):
        self.cache_dir = cache_dir or _CACHE
        self.jobs: dict[str, RenderJob] = {}
        self._queue: queue.Queue[RenderJob | None] = queue.Queue()
        self._lock = threading.Lock()
        self._worker: threading.Thread | None = None

    def submit(self, scene_data: dict[str, Any]) -> RenderJob:
        scene = validate_scene(scene_data)
        job = RenderJob(uuid.uuid4().hex, scene.model_dump(mode="json"))
        with self._lock:
            self.jobs[job.id] = job
            self._queue.put(job)
            if self._worker is None or not self._worker.is_alive():
                self._worker = threading.Thread(target=self._work, daemon=True, name="component-studio-render")
                self._worker.start()
        return job

    def get(self, job_id: str) -> RenderJob | None:
        if not _SAFE_ID.fullmatch(job_id):
            return None
        with self._lock:
            return self.jobs.get(job_id)

    def _work(self) -> None:
        while True:
            job = self._queue.get()
            if job is None:
                self._queue.task_done()
                return
            try:
                *_, SceneSpec, _browser_preview, render_scene = _contracts()
                job.status = "running"
                scene = SceneSpec.model_validate(job.scene_data)
                self.cache_dir.mkdir(parents=True, exist_ok=True)
                output = self.cache_dir / job.id
                rendered = Path(render_scene(scene, output)).resolve()
                # Scene renderer accepts an output directory. Its file must remain in this
                # job's generated directory and use the validated scene slug as its name.
                root = self.cache_dir.resolve()
                expected = (output / f"{scene.id}.mp4").resolve()
                if rendered != expected or not rendered.is_file():
                    raise ValueError("Renderer returned an output outside the Studio cache")
                job.output = rendered.relative_to(root).as_posix()
                job.status = "done"
            except Exception as exc:  # surfaced as a plain message, never a traceback
                job.status = "error"
                job.error = str(exc)[:500]
            finally:
                self._queue.task_done()


_render_queue = RenderQueue()


def _safe_preview_html(markup: str) -> bytes:
    """Wrap renderer HTML with a restrictive policy before serving in sandboxed iframe."""
    # Preview output comes from the built-in browser renderer and validated scene data.
    # CSP blocks network connections/resources; the iframe is separately sandboxed in UI.
    csp = "default-src 'none'; connect-src 'none'; img-src data: blob:; media-src data: blob:; font-src data:; style-src 'unsafe-inline' data:; script-src 'unsafe-inline' blob:;"
    if re.search(r"<head(?:\s[^>]*)?>", markup, re.IGNORECASE):
        markup = re.sub(r"<head(\s[^>]*)?>", lambda m: m.group(0) + f'<meta http-equiv="Content-Security-Policy" content="{csp}">', markup, count=1, flags=re.IGNORECASE)
    else:
        markup = f'<meta http-equiv="Content-Security-Policy" content="{csp}">' + markup
    return markup.encode("utf-8")


class _Server(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = True

    def __init__(self, addr, handler):
        super().__init__(addr, handler)
        self.render_queue = _render_queue


class _Handler(BaseHTTPRequestHandler):
    server_version = "VideoForgeStudio/1.0"

    def log_message(self, fmt: str, *args: Any) -> None:
        # Avoid leaking prompts/component data into server logs.
        return

    def _send(self, status: int, body: bytes, content_type: str = "application/json; charset=utf-8",
              extra: dict[str, str] | None = None, *, compress: bool = False) -> None:
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Cache-Control", "no-store")
        if not extra or "Content-Security-Policy" not in extra:
            policy = ("default-src 'self'; script-src 'self' 'unsafe-inline'; style-src 'self' 'unsafe-inline'; "
                      "connect-src 'self'; media-src 'self' blob:; img-src 'self' blob: data:; frame-src blob:; object-src 'none'; base-uri 'none'; frame-ancestors 'self'") if content_type.startswith("text/html") else "default-src 'none'; object-src 'none'; base-uri 'none'"
            self.send_header("Content-Security-Policy", policy)
        if compress and len(body) >= 2048:
            self.send_header("Vary", "Accept-Encoding")
            encodings = self.headers.get("Accept-Encoding", "").lower()
            if re.search(r"(?:^|,)\s*gzip\s*(?:,|$)", encodings):
                body = gzip.compress(body, compresslevel=1, mtime=0)
                self.send_header("Content-Encoding", "gzip")
        self.send_header("Content-Length", str(len(body)))
        for name, value in (extra or {}).items():
            self.send_header(name, value)
        self.end_headers()
        self.wfile.write(body)

    def _json(self, status: int, data: Any) -> None:
        self._send(status, json.dumps(data, ensure_ascii=False).encode("utf-8"))

    def _send_video(self, path: Path) -> None:
        # Keep MP4s out of process memory and let the browser fetch seek ranges.
        with path.open("rb") as media:
            size = os.fstat(media.fileno()).st_size
            first, last = 0, size - 1
            requested = self.headers.get("Range")
            if requested:
                match = re.fullmatch(r"bytes=(\d{0,20})-(\d{0,20})", requested.strip())
                if match and any(match.groups()):
                    start, end = match.groups()
                    if start:
                        first, last = int(start), min(last, int(end)) if end else last
                    else:
                        first = max(0, size - int(end))
                else:
                    first = size
                if first > last:
                    return self._send(416, b"", "video/mp4", {"Content-Range": f"bytes */{size}"})
            self.send_response(206 if requested else 200)
            self.send_header("Content-Type", "video/mp4")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Cache-Control", "no-store")
            self.send_header("Accept-Ranges", "bytes")
            self.send_header("Content-Security-Policy", "default-src 'none'")
            if requested:
                self.send_header("Content-Range", f"bytes {first}-{last}/{size}")
            remaining = last - first + 1
            self.send_header("Content-Length", str(remaining))
            self.end_headers()
            media.seek(first)
            try:
                while remaining:
                    chunk = media.read(min(remaining, 128 * 1024))
                    if not chunk:
                        break
                    self.wfile.write(chunk)
                    remaining -= len(chunk)
            except (BrokenPipeError, ConnectionResetError):
                # Scrubbing may cancel the previous range request.
                pass

    def _read_json(self) -> Any:
        try:
            length = int(self.headers.get("Content-Length", "0"))
        except ValueError as exc:
            raise ValueError("Invalid content length") from exc
        if length < 1 or length > _MAX_BODY:
            raise ValueError("Request body must be between 1 byte and 1 MB")
        if "application/json" not in self.headers.get("Content-Type", "").lower():
            raise ValueError("Content-Type must be application/json")
        try:
            return json.loads(self.rfile.read(length))
        except (json.JSONDecodeError, UnicodeDecodeError) as exc:
            raise ValueError("Invalid JSON") from exc

    def do_GET(self) -> None:  # noqa: N802
        parsed = urlsplit(self.path)
        try:
            if parsed.path == "/":
                return self._send(200, ui.HTML.encode(), "text/html; charset=utf-8")
            if parsed.path == "/api/components":
                params = parse_qs(parsed.query)
                entries = list_components(
                    query=params.get("q", [""])[0][:200],
                    category=params.get("category", [None])[0],
                    engine=params.get("engine", [None])[0],
                )
                return self._send(200, json.dumps({"components": entries}, ensure_ascii=False, separators=(",", ":")).encode(), compress=True)
            if parsed.path.startswith("/api/components/") and parsed.path.endswith("/preview"):
                component_id = parsed.path.removeprefix("/api/components/").removesuffix("/preview").rstrip("/")
                preview = approved_component_preview(component_id)
                if not preview:
                    return self._json(404, {"error": "No approved local preview for this component"})
                path, _ = preview
                return self._send_video(path)
            if parsed.path.startswith("/api/components/"):
                component_id = parsed.path.removeprefix("/api/components/")
                return self._json(200, {"component": read_component(component_id)})
            if parsed.path == "/api/workspace":
                return self._json(200, {"scene": _empty_scene()})
            if parsed.path == "/api/themes":
                from engine.components.style import THEMES

                return self._json(200, {"themes": THEMES})
            if parsed.path.startswith("/api/jobs/"):
                job_path = parsed.path.removeprefix("/api/jobs/")
                job_id, _, suffix = job_path.partition("/")
                job = self.server.render_queue.get(job_id)
                if not job:
                    return self._json(404, {"error": "Render job not found"})
                data = {"id": job.id, "status": job.status, "error": job.error,
                        "url": f"/api/jobs/{job.id}/output" if job.status == "done" else None}
                if suffix == "output":
                    if job.status != "done" or not job.output:
                        return self._json(409, {"error": "Render is not ready"})
                    output = (_CACHE / job.output).resolve()
                    if not output.is_relative_to(_CACHE.resolve()) or not output.is_file():
                        return self._json(404, {"error": "Render output not found"})
                    return self._send_video(output)
                return self._json(200, data)
            return self._json(404, {"error": "Not found"})
        except (ValueError, KeyError) as exc:
            self._json(400, {"error": str(exc)})
        except Exception as exc:
            self._json(500, {"error": str(exc)[:500]})

    def do_POST(self) -> None:  # noqa: N802
        parsed = urlsplit(self.path)
        try:
            payload = self._read_json()
            if parsed.path == "/api/preview":
                scene = validate_scene(payload)
                markup = preview_document(scene)
                return self._send(200, _safe_preview_html(markup), "text/html; charset=utf-8",
                                  {"Content-Security-Policy": "default-src 'none'; connect-src 'none'; img-src data: blob:; media-src data: blob:; font-src data:; style-src 'unsafe-inline' data:; script-src 'unsafe-inline' blob:"}, compress=True)
            if parsed.path == "/api/still":
                from .still import blender_still

                if not isinstance(payload, dict):
                    raise ValueError("Expected a scene and timestamp.")
                time = float(payload.get("time", 0))
                if not math.isfinite(time):
                    raise ValueError("Preview time must be finite.")
                return self._send(200, blender_still(validate_scene(payload.get("scene")), time), "image/png")
            if parsed.path == "/api/audition":
                from engine.components.scene import _audio, compile_layers

                scene = validate_scene(payload)
                layers = compile_layers(scene)
                if (len(layers) != 1 or layers[0]["engine"] != "audio" or
                        scene.narration or scene.score or scene.duration > 15):
                    raise ValueError("Audition accepts one sound effect of up to 15 seconds.")
                with TemporaryDirectory(prefix="vf-audition-") as directory:
                    audio = _audio(scene, layers, [], Path(directory), write_stems=False)
                    return self._send(200, audio.read_bytes(), "audio/wav")
            if parsed.path == "/api/export":
                return self._send(200, export_scene(payload), "application/json; charset=utf-8",
                                  {"Content-Disposition": 'attachment; filename="scene.json"'})
            if parsed.path == "/api/render":
                job = self.server.render_queue.submit(payload)
                return self._json(202, {"id": job.id, "status": job.status})
            return self._json(404, {"error": "Not found"})
        except (ValueError, TypeError) as exc:
            self._json(400, {"error": str(exc)[:500]})
        except Exception as exc:
            self._json(500, {"error": str(exc)[:500]})


def _empty_scene() -> dict[str, Any]:
    # Begin with a valid browser layer so preview/export work on first launch.
    return {"version": "1.0", "id": "untitled", "width": 960, "height": 540,
            "fps": 30, "duration": 10, "seed": 1, "background": "#10131a",
            "components": [{"id": "backdrop", "component": "browser.gradient_backdrop",
                            "params": {"accent": "#7c3aed", "secondary": "#06b6d4",
                                       "base": "#0b1020", "glow_x": 72, "glow_y": 22},
                            "start": 0, "z": 0, "x": .5, "y": .5, "scale": 1, "opacity": 1}]}


def serve(host: str = "127.0.0.1", port: int = 8765) -> None:
    """Run the local Studio. Non-loopback binds are rejected by design."""
    if host not in {"127.0.0.1", "localhost", "::1"}:
        raise ValueError("Component Studio may only bind to loopback")
    server = _Server((host, int(port)), _Handler)
    _address, bound_port = server.server_address[:2]
    print(f"VideoForge Component Studio: http://127.0.0.1:{bound_port}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()

