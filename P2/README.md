# P2 - Codec Wars & the Monster API

Final chapter of the monster API: a FastAPI backend that processes images and video with FFmpeg.
It started with JPEG (S1, P1), continued with MPEG-4 video (S2) and now adds transcoding and
streaming.

## Where to find each exercise

| Exercise | Status | Deliverables |
|---|---|---|
| [1. Level up your agent](#exercise-1---level-up-your-agent) | Done | [Improved setup](AI_CONTEXT.md) + [log of its first task](AGENT_LOG.md#exercise-1---setup-and-first-task) |
| [2. Codec converter](#exercise-2---codec-converter) | Done | `POST /video/convert` + [what the agent did and what had to be fixed](#what-the-agent-did-and-what-had-to-be-fixed) |

## What is new compared to S2

This folder is self-contained. It started as a copy of the S2 code, and
[`../P1/`](../P1/) stays as it was delivered (it holds both P1 and S2).

| Path | What it is | Compared to S2 |
|---|---|---|
| `AI_CONTEXT.md` | What an agent must know about the project | Rewritten |
| `CLAUDE.md`, `AGENTS.md` | Point Claude Code and Codex to `AI_CONTEXT.md` | New |
| `.claude/commands/` | Reusable prompts | New |
| `AGENT_LOG.md` | What the agent did, including its mistakes | New |
| `screenshots/` | Evidence of the exercises | New |
| `scripts/` | Programs run by hand: BBB download, worker comparison | New |
| `ffmpeg/watcher.py` | The worker that runs the FFmpeg jobs | Changed |
| `services/transcode.py` | The codecs and the conversion | New (ex 2) |
| `services/jobs.py` | Queue of long jobs that run in the background | New (ex 2) |
| `app/main.py`, `app/schemas.py` | Routes and JSON models | Added: conversion and jobs |
| `services/ffmpeg.py` | Sends jobs to the worker | Changed: `run_job`, `video_info` |
| `tests/test_transcode.py` | Tests of the converter | New (ex 2) |
| `tests/conftest.py`, `tests/test_watcher.py` | Tests of the worker | Changed |
| Rest of `app/`, `services/`, `tests/` and Docker files | The API of P1 and S2 | Same |

## How to run it

From this `P2/` folder:

```bash
docker compose up --build               # API at http://127.0.0.1:8000/docs
docker compose run --build --rm tests   # all the tests
```

On Windows use `127.0.0.1` and not `localhost`: WSL answers `localhost` over IPv6, and big uploads
get stuck there.

Without Docker, the tests need Python 3.12 and FFmpeg in the PATH:

```bash
pip install -r requirements.txt pytest-cov
python -m pytest -q
```

Videos are not in the repository. `python scripts/get_bbb.py` creates `media/bbb_20s.mp4`, the
20 second Big Buck Bunny clip for the experiments.

---

## Exercise 1 - Level up your agent

> Start from your agent setup in S2, improve it, and give it a first real task.
> **Deliver:** the improved setup + the log of its first task.

### The improved setup

| | In S2 | In P2 |
|---|---|---|
| **Context** | Project structure and general conventions | Also the limits of the system, known traps, security rules, error codes and a "definition of done" |
| **How the agent gets it** | We gave it the file | Loaded or pointed to automatically by `CLAUDE.md` and `AGENTS.md` |
| **Reusable prompts** | None | Three commands, below |

| Command | Use |
|---|---|
| [`/new-endpoint`](.claude/commands/new-endpoint.md) | Build an endpoint, with fixed steps from reading the context to testing the real output |
| [`/review`](.claude/commands/review.md) | Review a branch without editing it |
| [`/log-task`](.claude/commands/log-task.md) | Record a finished task, mistakes included |

To use them, open the `P2/` folder in Claude Code.

### The first task: prepare the worker for long jobs

The API does not run FFmpeg itself. It leaves a job in a shared folder, and a separate program,
the **worker** (`ffmpeg/watcher.py`), runs it and leaves the result there:

```mermaid
flowchart LR
    Client -->|request| API[API<br/>FastAPI]
    API -->|job| Shared[(Shared folder<br/>/data)]
    Shared -->|job| Worker[Worker<br/>2 jobs at once]
    Worker -->|runs| FFmpeg
    Worker -->|result| Shared
    Shared -->|result| API
    API -->|response| Client
```

The S2 worker was made for short jobs. Encoding AV1 can take minutes, so it had to change first:

| Problem in S2 | Solution in P2 |
|---|---|
| Every job was stopped after 60 s | Each job can ask for more time, up to 1 hour |
| One job at a time: a long one blocked the rest | Two jobs at once |
| No way to know how a long job is going | `run_job()` accepts a function to report progress |
| During a job over 2 minutes, Docker would see the worker as unhealthy | The health signal no longer depends on the jobs |

### Evidence

`python scripts/worker_demo.py` starts a 10 second job and, one second later, a tiny image
resize. This is how long the resize takes to answer:

| Worker | Short job answered in |
|---|---|
| S2 | 9.2 s |
| P2 | **0.3 s** |

Tests in Docker: **197 passed, 98% coverage** ([screenshot](screenshots/ex1_docker_tests.png)).
Outside Docker, 196 pass and 1 is skipped because it needs the FFmpeg container.

The full story, with the prompts and what went wrong, is in [AGENT_LOG.md](AGENT_LOG.md).

---

## Exercise 2 - Codec converter

> Create an endpoint to convert any input video into VP8, VP9, H.265 and AV1. Let your agent
> build it, and review it.
> **Deliver:** endpoint + what the agent did and what you had to fix.

### The endpoint

Encoding takes from seconds to minutes, so the request does not wait for it. It starts a job, and
the client asks how it is going:

| Endpoint | Does |
|---|---|
| `POST /video/convert` | Receives `file`, `codec` (`vp8`, `vp9`, `h265`, `av1`) and `bitrate_kbps` (100-20000, default 2000). Answers `202` with the job |
| `GET /jobs/{id}` | Status, current step, progress (0-100), encoding time and size |
| `GET /jobs/{id}/result` | The converted video, playable in the browser |

To try it, open http://127.0.0.1:8000/docs, or from this folder:

```bash
curl -F file=@media/bbb_20s.mp4 -F codec=av1 -F bitrate_kbps=1000 http://127.0.0.1:8000/video/convert
curl http://127.0.0.1:8000/jobs/<id>
curl -o result.mp4 http://127.0.0.1:8000/jobs/<id>/result
```

In PowerShell, write `curl.exe` instead of `curl`.

| Codec | FFmpeg encoder | File | Audio | Passes |
|---|---|---|---|---|
| VP8 | `libvpx` | WebM | Opus | 2 |
| VP9 | `libvpx-vp9` | WebM | Opus | 2 |
| H.265 | `libx265` | MP4 | AAC | 1 |
| AV1 | `libsvtav1` | MP4 | AAC | 1 |

### Design

- **One class per codec** ([services/transcode.py](services/transcode.py)). `VideoEncoder` is the
  base, and each subclass only says what is different. The FFmpeg command is written once.
- **"Any input video"**: odd sizes are padded to even, colour is converted to 8-bit 4:2:0,
  surround sound becomes stereo, and a video without audio also works. Up to 200 MiB.
- **A queue** ([services/jobs.py](services/jobs.py)) encodes one video at a time, because an
  encoder already uses every CPU core. It keeps the last 10 results.

### Evidence

`media/bbb_20s.mp4` (1080p, 602 frames) converted through the API in Docker, asking for 1000 kb/s:

| Codec | Real video bitrate | Frames | Size | Time |
|---|---|---|---|---|
| VP8 | 1162 kb/s | 602 | 3.27 MB | 31.5 s |
| VP9 | 1008 kb/s | 602 | 2.88 MB | 60.8 s |
| H.265 | 1159 kb/s | 602 | 3.27 MB | 17.5 s |
| AV1 | 1022 kb/s | 602 | 2.92 MB | 16.3 s |

This only shows that the converter works. The comparison between codecs, with quality, is
exercise 3.

We also converted the clip from `/docs` ([request](screenshots/ex2_convert_request.png)), at the
default 2000 kb/s, and opened the four results in the browser:

![The four results open in the browser](screenshots/ex2_browser_playback.jpg)

Tests in Docker: **217 passed, 99% coverage**. The new ones convert to the four codecs and check
the resulting file with ffprobe.

### What the agent did and what had to be fixed

The agent wrote the endpoint, the queue and the tests. Its first version converted the four codecs
and looked finished, but measuring the output showed problems:

| Problem | How it was found | Fix |
|---|---|---|
| VP9 ignored the bitrate: 1650 kb/s instead of 1000 | Measuring the converted files | Two passes: 1008 kb/s |
| H.265 and AV1 had 605 frames, the source has 602 | Counting frames | `-fps_mode vfr`. Only FFmpeg 6.1, the version in Docker, repeats frames |
| Two of its new tests also passed **without** the fixes | Removing the fixes on purpose | Tests rewritten until they failed without them |
| Uploads to `localhost` got stuck on Windows | The first upload hung for 60 s | It is WSL, not the API: use `127.0.0.1` |

All of these were found and fixed by the agent while checking its own work. The details are in
[AGENT_LOG.md](AGENT_LOG.md#exercise-2---codec-converter).

**What we had to fix:** nothing else. We converted the clip to the four codecs and played the
results in the browser: picture and sound were fine in all of them.
