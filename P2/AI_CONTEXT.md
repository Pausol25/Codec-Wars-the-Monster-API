# AI Context

Instructions for the AI agents that work on this project. Read them before touching the code:
they cover what the code does not show by itself.

## Project

FastAPI "monster API", built over four labs: JPEG (S1, P1), MPEG-4 video (S2) and transcoding +
streaming (P2). Python backend, FFmpeg for the media work, pytest.

This `P2/` folder is self-contained: it started as a copy of the S2 code. `../P1/` keeps the
delivered P1 and S2 work and must not be modified.

| Path | Role |
|---|---|
| `app/main.py` | HTTP only: validate input, call a service, map errors to status codes |
| `app/schemas.py` | Pydantic models of the JSON answers |
| `app/static/player.html` | HLS player at `/player`. hls.js from a CDN, checked with `integrity` |
| `frontend/` | Web page (nginx, port 8080). `/api/` goes to the API. No framework |
| `services/` | All the logic. Never imports FastAPI |
| `services/ffmpeg.py` | `run_job()`: the only way the API runs FFmpeg |
| `services/transcode.py` | One class per codec, and `convert()` |
| `services/ladder.py` | `Ladder(encoder, rungs)`: several sizes with aligned keyframes |
| `services/streaming.py` | HLS: cuts the ladder into segments of 2 s, without encoding again |
| `services/codec_wars.py` | Benchmark of the codecs: time, size and VMAF |
| `services/quality.py` | `compare()`: VMAF, PSNR and SSIM of two videos. Codec Wars uses it too |
| `services/jobs.py` | Queue for long jobs: `create()`, then `start(job, task, *args)` |
| `ffmpeg/watcher.py` | The worker that executes the jobs. Standard library only |
| `scripts/` | Experiments run by hand on the host, not part of the API |
| `scripts/ai_review.py` | AI review of pull requests, run by `../.github/workflows/ai-review.yml` |
| `tests/` | pytest; `real_worker` runs the real watcher in a thread |

## How FFmpeg runs

The API image has **no FFmpeg**. `run_job()` writes a folder in `$DATA_DIR/jobs`, the watcher
claims it by renaming it to `running/`, runs `ffmpeg` inside it and moves it to `done/`.

- `run_job()` waits up to 30 s (`FFMPEG_TIMEOUT`); the worker kills a job after 60 s. Anything
  that can take longer must pass `timeout=` and must not run inside the HTTP request.
- The worker runs 2 jobs at once, so one long encode does not block the short endpoints.
  Claims need `CLAIM_LOCK`: on Windows two threads can both rename the same folder.
- Long jobs go through `job_queue`. Their files stay in `$DATA_DIR/transcodes/<id>/` and FFmpeg
  reaches them with `shared_path()`: do not send big videos through `run_job(files=...)`.
- The worker image has FFmpeg **9.1 with `libvmaf`**, copied from `mwader/static-ffmpeg`. The tests
  image has Debian's 7.1, without `libvmaf`. Test in Docker: defaults change between versions.
- Before VMAF both videos need the same size, `fps`, pixel format and start time. WebM rounds
  times to milliseconds, and without `fps=` the score is wrong by tens of points.
- Read ffprobe as JSON, not CSV: with a `.ts` file, FFmpeg 7.1 writes each value twice in CSV.

## Rules

1. Arguments are lists of strings, never shell strings. User input never becomes a file name
   or a raw FFmpeg option: validate it with a type, a range or a `Literal`.
2. Reuse before writing: look in `services/ffmpeg.py` for a probe or helper first.
3. `-protocol_whitelist file` before every uploaded input, so a playlist cannot open URLs.
4. 4:2:0 needs even dimensions. Audio is optional: map it with `0:a:0?`.
5. Errors: `InvalidVideo` -> 400, too large -> 413, `FFmpegError` -> 502, `FFmpegTimeout` -> 504.
6. No videos in git. Test clips are generated with `lavfi`; BBB comes from `scripts/get_bbb.py`.
7. PEP 8, lines up to 100 characters, comments that say why and not what.
8. Do not touch unrelated code. Do not add dependencies without asking.

## Definition of done

- A test with the real FFmpeg that checks the **output** (ffprobe), not only the status code.
- Tests for invalid input, and the whole suite passes.
- `AGENT_LOG.md` has an entry that includes the mistakes, and says what was NOT verified.
- Never invent a measurement. Every number in the docs comes from a command that was run.
- A new test must fail when the code it protects is removed. Try it.

## Commands (from `P2/`)

```bash
docker compose run --build --rm tests   # full suite in Docker
python -m pytest -q                     # full suite on the host (needs ffmpeg in PATH)
```

On Windows call the API at `127.0.0.1`: big uploads to `localhost` get stuck in WSL.

## Written by the students, not by an agent

The final reflection (P2 ex 10) is **no-AI** by the rules of the course. Do not draft, complete or
"improve" it. The same rule covered the Codec Wars analysis (ex 3) until the professor lifted it.
