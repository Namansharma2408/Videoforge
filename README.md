# VideoForge 1.0 — local-first educational video builder

VideoForge turns strict JSON lesson specifications into narrated MP4 videos and companion assets. Rendering runs from the CLI, and a local browser dashboard handles publishing.

This repository includes a tested end-to-end local rendering path. The current visual backend is a deterministic Pillow frame renderer feeding FFmpeg FFV1 scene intermediates; it is not the Manim `TimelineScene`/custom FFV1 pipe writer described in TD-09. Several template families have dedicated layouts, with a generic card fallback for the rest. The full bespoke Manim compositions and animation semantics remain future work. See `docs/IMPLEMENTATION_STATUS.md` for the exact boundary.

## Features implemented

- Strict Pydantic v2 video specification, JSON Schema export, semantic/template validation, and 32 template examples.
- Terminal CLI (`python main.py`) built with Typer and Rich.
- Local SQLite/Django ORM models and WAL connection setup.
- Audio-first per-scene rendering with local Kokoro ONNX when model files are installed; eSpeak is an explicit/automatic offline fallback for development.
- Optional faster-whisper word timestamp alignment when its local model is present; otherwise timing is proportionally estimated and labelled as such.
- Sample-accurate 48 kHz stereo narration placement, lead-in/tail silence, music ducking, SFX placement, and equal-power audio crossfades.
- Frame-counted deterministic Pillow frame generation in a local `ProcessPoolExecutor`, FFV1 scene intermediates and content-addressed cache, cue highlight events, H.264 MP4 assembly, crossfade/slide/wipe/zoom transitions, SRT/VTT subtitles, thumbnail, chapters, and report.
- Fifteen QA result slots covering frame counts, A/V duration, CFR, cue visibility, loudness, silence, black/frozen frames, safe area, encoding, subtitles, thumbnail, chapters, and integrity. Chapter QA is intentionally skipped for short sandbox clips.
- Local asset manifests with path/hash/licence checks, search, index, and preview.
- Repeatable tests including full sandbox render and crossfade sync proof.

## Requirements

- Python **3.12.x** (pinned by the project; Python 3.13 is intentionally unsupported by the dependency baseline)
- FFmpeg + ffprobe 7.1.x with `libx264`, `ffv1`, `xfade`, `loudnorm`, `sidechaincompress`, and subtitle support
- 16 GB RAM and 40 GB free disk recommended; final/4K renders need more
- For the default voice: Kokoro ONNX model and voice file (see `docs/MODELS.md`)
- For the no-model sandbox fallback: eSpeak NG (`espeak-ng`)
- LaTeX + dvisvgm are required for the planned Manim maths renderer; the current Pillow backend does not invoke them.

## Install — Arch Linux / Hyprland

```bash
sudo pacman -S --needed base-devel ffmpeg cairo pango pkgconf \
  texlive-binextra texlive-latexextra dvisvgm espeak-ng
```

Then, from the project directory:

```bash
./setup_venv.sh                 # builds .venv with pip from requirements.txt (needs a Python 3.12)
source .venv/bin/activate       # once per terminal; the prompt shows (videoforge)
python main.py init
python main.py init --download-models       # optional: local Kokoro and Whisper weights (~800 MB)
python main.py doctor
```

## Working in the environment

The project is a plain pip virtualenv in `.venv`. Activate it and every command works by name:

```bash
source .venv/bin/activate       # start of each terminal session
python main.py --help                       # all project commands (render, upload, analytics, ...)
python manage.py upload_dashboard
pytest -q
pip install NAME                # add a package, then add it to pyproject.toml and run:
pip freeze --exclude-editable > requirements.txt
deactivate                      # leave the venv
```

The shell scripts (`upload_reel.sh`, `render_4k.sh`, ...) call `.venv/bin/vf` themselves, so they work with or without activating.
`requirements.txt` pins the exact version of every package. `pyproject.toml` lists the direct dependencies.
`./setup_venv.sh` rebuilds `.venv` from scratch and keeps the previous copy as `.venv-old`.

## Quick start

```bash
# Check the included sample
python main.py validate specs/basics/intro_variables.json
python main.py timeline specs/basics/intro_variables.json

# Fast preview. auto prefers Kokoro when its files exist, otherwise eSpeak.
python main.py preview specs/basics/intro_variables.json

# Final output (all renders receive a numbered folder under testing/)
python main.py render specs/basics/intro_variables.json --quality final --out data/output/testing

# Inspect outputs
python main.py jobs
python main.py status JOB_ID --events
python main.py open JOB_ID
```

## Run the sandbox

The `sandbox/tiny_video.json` example is a deliberately small two-scene test that exercises speech, SFX, music ducking, cue visibility, frame-accurate audio placement, and a cut transition.

```bash
python main.py validate sandbox/tiny_video.json
python main.py render sandbox/tiny_video.json --quality preview \
  --out data/output/testing --tts-provider espeak
```

The generated files are grouped under `data/output/testing/` and `data/output/uploading/`. Each clip has a numbered folder containing its video and companion assets. Upload-ready clips are listed in `data/output/uploading/index.csv`; collection notes and original indexes are in `data/output/uploading/catalog/`.

The sandbox reference render is stored in `data/output/testing/005_sandbox_reference_render/`:

- `sandbox_variables.mp4`
- `narration.wav` and `mix.wav`
- `audio_clips/` with one synthesized narration clip per scene
- `sandbox_variables.srt` and `.vtt`
- `thumbnail.png` and `.jpg`
- `timeline.json`, `events.jsonl`, `chapters.txt`, `report.json`

To run the tests:

```bash
pytest -q
python main.py test
```

## Cinematic component library

Search the local registry, open Component Studio on loopback, or render a scene from reusable component IDs.

```bash
.venv/bin/python main.py components search "cinematic gpu"
.venv/bin/python main.py studio
.venv/bin/python main.py scene render specs/components/inside_a_gpu.json
```

See the [component development guide](docs/components/COMPONENT_DEVELOPMENT_GUIDE.md) and [implementation progress](docs/components/IMPLEMENTATION_PROGRESS.md).

The [programming video roadmap](docs/components/PROGRAMMING_VIDEO_ROADMAP.md) describes the proposed creator workflow, visual presets, and phased inventory for the next library release.

## CLI reference

```text
python main.py init [--download-models]
python main.py doctor [--fix] [--json]
python main.py validate SPEC.json [--strict] [--json]
python main.py preview SPEC.json [--out DIR]
python main.py render SPEC.json [--quality preview|draft|final|ultra] [--scene ID] [--no-cache] [--keep-intermediates] [--out DIR] [--tts-provider auto|kokoro|espeak]
python main.py timeline SPEC.json [--format table|json]
python main.py audio SPEC.json [--tts-provider auto|kokoro|espeak] [--play]
python main.py jobs [--limit N]
python main.py status JOB_ID [--events]
python main.py open JOB_ID
python main.py rerender JOB_ID [--scene ID] [--out DIR]
python main.py templates list|show NAME|schema NAME
python main.py spec schema [--out FILE]
python main.py spec example NAME
python main.py docs generate
python main.py assets ingest MANIFEST|PACK|--all
python main.py assets search QUERY [--kind icon]
python main.py assets index [--kinds icon,emoji,mascot] [--compact] [--out FILE]
python main.py assets show ASSET_ID
python main.py assets licenses
python main.py blendkit setup|status|search|download|list|stop
python main.py blendswap status|search|show|download|list
python main.py voices list|sample VOICE [--play]
python main.py cache stats|clean [--days N]
python main.py upload VIDEO.mp4 [--platform youtube|instagram] [--privacy private|unlisted|public]
python main.py test [--golden]
```

`python main.py rerender --scene ID` rebuilds the complete timeline, forces the selected scene IDs to render again, and reuses unchanged FFV1 scene-cache files. `python main.py init` does not silently download large model weights. Use `python main.py init --download-models` once if you want Kokoro TTS and faster-whisper alignment fully offline; see `docs/MODELS.md`.

### Uploading to YouTube and Instagram

Start the local dashboard and both upload workers with:

```bash
python manage.py upload_dashboard
```

Open [the upload dashboard](http://127.0.0.1:8000/). It lists rendered MP4s under `data/output/` and lets you add an MP4 from your computer. Select **Upload to YouTube** or **Upload to Instagram** on a video to queue it. Each platform processes its own queue in order, one upload at a time. A failure pauses that queue at the failed video. Check the error and retry that item to resume. The other queue keeps running.

The dashboard loads publishing credentials from `.env` and keeps queue state in SQLite. It uses adjacent `youtube_metadata.json` and `instagram_caption.txt` when available and recognizes previous uploads recorded in `*_upload_results.json`. Set `VF_YOUTUBE_PRIVACY` to `private` (the default), `unlisted`, or `public` before starting the dashboard. Instagram uploads are published as Reels.

Open **Published videos** to browse videos from the connected YouTube channel and Instagram account, including uploads made outside VideoForge. The dashboard checks each platform directly every 24 hours while its server is running and catches up on startup. It displays the last successful check and marks older counts as stale if a check fails. Instagram reports organic views and requires Insights access (`instagram_manage_insights` with Facebook Login).

The **Playlists** sidebar groups rendered videos by series and shows numbered episodes in order. Each playlist links to its verified YouTube and Instagram posts. Run `python manage.py organize_video_playlists` after adding new renders to update the corresponding folders under `data/output/playlists/`. The folders link to each original video package, including its sidecars, so the render and upload scripts can keep using their original paths.

To check immediately, run `python manage.py sync_video_stats`. If the saved YouTube authorization has expired, run `python manage.py sync_video_stats youtube --authorize-youtube` and complete the browser consent flow.

For an AI prompt template, numbered test/final render commands, metadata sidecars, and single or looped uploads, see [docs/AI_VIDEO_WORKFLOW.md](docs/AI_VIDEO_WORKFLOW.md).

Publishing support is optional. Install it with `pip install -e ".[publishing]"`, then configure a YouTube OAuth Desktop client JSON from Google Cloud (YouTube Data API v3 enabled) as `client_secrets.json` or set `YOUTUBE_CLIENT_SECRETS`. You can instead set both `YOUTUBE_CLIENT_ID` and `YOUTUBE_CLIENT_SECRET` to the matching OAuth Desktop client values. These are distinct values; an API key or client ID alone cannot authorize uploads. The first YouTube upload opens a browser for the `youtube.upload` permission and saves a refresh token to `data/youtube_token.json` (ignored by Git). Instagram requires a Professional account, a Meta access token with content publishing permission, and its numeric Instagram user ID. The uploader accepts `INSTAGRAM_TOKEN`/`ACCOUNT_ID` or `INSTAGRAM_ACCESS_TOKEN`/`INSTAGRAM_USER_ID`. Set `INSTAGRAM_GRAPH_API_VERSION` if you need a different Graph API version.

For Instagram Reels, the uploader sends the local MP4 directly through Meta's resumable upload flow. You may instead set `INSTAGRAM_VIDEO_URL` to a publicly reachable URL. For example, using the matching ready-to-upload files:

```bash
python main.py upload "data/output/uploading/110_type_vs_isinstance/Type vs Isinstance.mp4" \
  --privacy private \
  --instagram-video-url "$INSTAGRAM_VIDEO_URL"
```

The command reads adjacent `youtube_metadata.json` and `instagram_caption.txt` automatically. YouTube defaults to private visibility to support a safe test upload; use `--privacy public` to publish it publicly. Instagram Reels are published when the command runs. Upload IDs and the YouTube link are written beside the MP4 in an `_upload_results.json` file.

## Project layout

```text
videoforge/
├── pyproject.toml, videoforge.toml, README.md
├── videoforge/       # Typer CLI, Django settings and ORM models
├── engine/           # spec, validation, audio, timeline, render, assemble, QA, assets
├── assets/           # local assets, manifests, licences
├── data/             # SQLite, models, caches and jobs (generated; not source-controlled)
├── specs/            # every video as JSON: v1 lessons/templates/3D + compose (spec_version 2.0) series
├── sandbox/          # small test spec and generated reference output
├── tests/            # unit, template, manifest, end-to-end and transition tests
└── docs/             # decisions, status and model setup
```

Online 3D asset sources (Blendkit, BlendSwap) are documented in
[docs/BLENDER_ASSETS.md](docs/BLENDER_ASSETS.md).

## Design rules

- `engine/` does not import Django.
- JSON specs are data, never executable code; unknown top-level/model keys are rejected.
- Audio and video boundaries use integer frames and 48 kHz samples. Supported frame rates (15, 24, 30, 60) divide 48 kHz evenly.
- Model weights, cache files, and generated jobs belong under `data/` and are not committed; `data/jargon_terms.txt` and `data/pronunciations.toml` are small source-controlled vocabulary/configuration files used by readability and TTS pronunciation handling.
- Asset manifests retain source, SPDX licence, attribution metadata, file hashes, and relative paths. Only local curated assets are used at render time.
- No remote service or LLM is called during rendering.

## Known gaps versus the full TD-00…TD-13 brief

This is a functional, test-backed end-to-end build, but it is not a claim that every acceptance criterion in the supplied design is complete. In particular, the Manim Cairo backend and its custom frame writer, richer template-specific animations, a verified Kokoro/faster-whisper run using downloaded production weights, large curated asset packs (2,000+ icons), complete stage-level Django job history and crash recovery, golden-frame SSIM suite, and five-minute reference-video sign-off remain outstanding. `docs/IMPLEMENTATION_STATUS.md` lists these precisely.
