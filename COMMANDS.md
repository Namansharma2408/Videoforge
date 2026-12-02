# VideoForge — every command in one place

Run everything from the project folder: `cd ~/CodeFiles/videoforge`.
Any command can show its options with `--help`, e.g. `python main.py render --help`.

---

## 1. Environment (pip venv)

```bash
source .venv/bin/activate        # once per terminal; prompt shows (videoforge)
deactivate                       # leave the venv

pip install NAME                 # add a package, then save the list:
pip freeze --exclude-editable > requirements.txt
pip list                         # what's installed
pip check                        # check for broken dependencies

./setup_venv.sh                  # rebuild .venv from requirements.txt (old one kept as .venv-old)
rm -rf .venv-old                 # delete the backup once the new venv works

python main.py doctor                        # check tools (ffmpeg, blender, voices...) are OK
python main.py init                          # first-time setup of data folders
```

> The shell scripts below (`./upload_*.sh`, `scripts/*.sh`) work without activating the venv.

---

## 2. Making a video (specs → render)

All videos are JSON specs in `specs/`. Every spec needs an `analytics` block (see section 6).

```bash
python main.py validate specs/path/video.json            # check the spec for errors
python main.py validate specs/path/video.json --strict
python main.py fetch    specs/path/video.json            # download logos / photos the spec uses
python main.py verify   specs/path/video.json            # LeetCode specs: run the C++/Java/Python code shown

# Quick checks (cheap, OK any time)
python main.py render specs/path/video.json --stills     # sample frames instead of a video
python main.py render specs/path/video.json --smoke      # fast end-to-end pipeline check
python main.py preview specs/path/video.json             # low-res preview -> data/preview/

# Real renders — always wrap in safe_run.sh so the laptop never hits 100% CPU
scripts/safe_run.sh python main.py render specs/path/video.json --quality preview   # 360p review
scripts/safe_run.sh python main.py render specs/path/video.json --quality final     # full quality
scripts/safe_run.sh python main.py render specs/path/video.json --quality ultra
#   other render options: --only video,thumbnail,metadata,story   --scene NAME
#                         --resolution 1920x1080   --fps 30   --no-cache   --out DIR

python main.py rerender JOB_ID                           # re-render an earlier job
python main.py pack specs/path/video.json                # build the upload folder for a finished v1 render
python main.py pack specs/path/video.json --thumbs-only  # only redraw the cover
python main.py story data/output/long_form_youtube/006_slug         # build the Instagram Story
python main.py story data/output/long_form_youtube/006_slug --stills
python main.py thumbnail --config thumbnail.json --out thumbnail.png
```

### Big / overnight renders (run in background, safe to close the terminal)

```bash
scripts/render_4k.sh SPEC [OUT_DIR]          # one 4K render with live progress (rerun to reattach)
scripts/render_4k_all.sh SPEC1 SPEC2 ...     # several 4K renders one after another
tail -f data/output/render_4k_all.log

scripts/render_720p_all.sh SPEC1 SPEC2 ...   # batch at 720p ultra
scripts/render_720p_all.sh --stop
tail -f data/output/render_720p_all.log

scripts/render_ideas_overnight.sh            # render every "scripted" idea in ideas/queue.json
scripts/render_ideas_overnight.sh --status
scripts/render_ideas_overnight.sh --stop
tail -f data/output/render_ideas_overnight.log

VF_GPU_DUTY=0.6 scripts/render_4k.sh SPEC    # lower GPU load (default 0.75)
SAFE_CPU_PCT=70 scripts/safe_run.sh CMD      # lower CPU cap (default 85%)
```

### 3D explainers

```bash
python scripts/viz3d_preview.py ...          # preview the native 3D templates (see --help)
python main.py create --prompt "how a GPU works"         # build a 3D project from a prompt
python main.py production-render PROJECT_DIR             # render it to final_video.mp4
python main.py production-qa PROJECT_DIR                 # QA report
```

---

## 3. Ideas queue (long-form videos)

```bash
python scripts/ideas_queue.py list                      # all ideas
python scripts/ideas_queue.py list --status scripted
python scripts/ideas_queue.py show 9
python scripts/ideas_queue.py next                      # what to work on next
python scripts/ideas_queue.py add --series cs_history --slug y2k_bug --title "The Y2K Bug" --hook "..."
python scripts/ideas_queue.py set 9 --status scripted --spec specs/...json
python scripts/ideas_queue.py render 9 --preview        # build one idea
python scripts/ideas_queue.py render --next [--all]
```

---

## 4. Uploading

Order is strict: if reel N fails, don't upload N+1. Re-running a command resumes where it stopped.

```bash
# Short reels (data/output/uploading/)
./upload_reel.sh 211 --platform both --privacy public
./upload_reel.sh 211 --platform youtube --privacy unlisted
./upload_reels.sh 363 370 --platform both --privacy public     # a range, in order

# 3D explainers (data/output/3d_videos/)
./upload_3d.sh --list
./upload_3d.sh 004 --platform both --privacy public

# Long-form 16:9, YouTube only (also posts the IG Story + writes the community post)
./upload_long_youtube.sh --list
./upload_long_youtube.sh 006
./upload_long_youtube.sh 006 --privacy unlisted --no-promote

# Instagram Story for a long-form video
./upload_story.sh 006
./upload_story.sh 006 --force

# Striver 150 (full lesson on YT, then the reel on YT + IG)
./upload_striver.sh --list
./upload_striver.sh --check 001 010          # check packages, no upload
./upload_striver.sh 001                      # one episode
./upload_striver.sh 001 010                  # a range, in order
./upload_striver.sh 001 150 --only full

# Low-level (used by the scripts above)
python main.py upload VIDEO.mp4 --metadata meta.json --caption-file caption.txt --platform youtube --privacy public
python main.py upload-story VIDEO.mp4
python main.py set-thumbnail YOUTUBE_VIDEO_ID image.png
```

---

## 5. Upload dashboard (web page on http://127.0.0.1:8000)

```bash
setsid nohup .venv/bin/python -u manage.py upload_dashboard > data/upload_dashboard.log 2>&1 &   # start
tail -f data/upload_dashboard.log                                                                 # watch
pkill -f "manage.py upload_dashboard"                                                             # stop

systemctl --user status  videoforge-documentary-intake.service   # render-queue watcher
systemctl --user restart videoforge-documentary-intake.service
```

---

## 6. Analytics (views, tags, report)

```bash
python main.py analytics sync                        # pull fresh YouTube + Instagram numbers, rebuild report
python main.py analytics sync --platform instagram   # just one platform
python main.py analytics report                      # rebuild data/analytics/report.html from saved data
python main.py analytics check                       # fail if any spec or published video has no tags
xdg-open data/analytics/report.html      # open the report locally
```

Tag block every spec must have (allowed values are in `engine/spec/analytics.py`):

```json
"analytics": {"series": "top5", "format": "short", "style": "ranking",
              "topic": "programming_languages", "level": "general", "visual": "cards"}
```

---

## 7. Library, voices, templates, info

```bash
python main.py capabilities                  # everything a video can use: voices, 3D, colours, templates
python main.py templates list
python main.py templates show NAME
python main.py voices list
python main.py voices sample af_heart --play
python main.py assets index                  # list local assets
python main.py assets search QUERY
python main.py blendkit search "chair"       # online 3D assets
python main.py blendkit download 1
python main.py blendswap ...                 # see python main.py blendswap --help
python main.py jobs                          # recent render jobs
python main.py status JOB_ID --events        # one job's details
python main.py open JOB_ID                   # open a job's output
python main.py cache stats
python main.py cache clean --days 30
python main.py timeline SPEC                 # print a spec's scene timeline
python main.py audio SPEC                    # build only the voice-over audio
```

---

## 8. Tests and docs

```bash
pytest                           # run the whole test suite
pytest tests/test_render3d.py    # one file
python main.py test                          # project test command (add --golden for golden-frame tests)
python main.py docs generate                 # regenerate docs/SPEC_REFERENCE.md, TEMPLATE_CATALOG.md, schema.json
python main.py spec schema --out schema.json
```
