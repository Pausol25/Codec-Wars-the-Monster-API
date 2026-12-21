# Agent log - P2

What we asked the agent, what it did, what went wrong and how it was checked.

- **Agent:** Claude Code (Opus 5.5) in VS Code
- **Computer:** Windows 10, Python 3.12, FFmpeg 9.1. Docker was installed after the first task
- **Earlier labs:** Codex and Antigravity, logged in [P1/PROMPTS.md](../P1/PROMPTS.md)

Prompts are copied literally, in Spanish.

---

## Exercise 1 - Setup and first task

### 1. Start

> Vale, bueno, este es el lab que me toca ahora. Lo tengo que subir en una branch llamada
> práctica 2 en este repositorio. Y bueno, vamos a empezar, vamos a ello.

*(with the P2 slides attached)*

The agent read the S2 code, ran its tests as a baseline (192 passed, 1 skipped) and then:

1. Rewrote `AI_CONTEXT.md` and added `CLAUDE.md`, `AGENTS.md` and three reusable commands.
2. Did the first real task: **prepare the FFmpeg worker for long jobs**. Reading `watcher.py`, it
   found that jobs were stopped after 60 s, ran one by one, and froze the health signal.
3. Wrote `scripts/get_bbb.py`, which gets the 20 s BBB clip without re-encoding it.

### 2. The student stops the agent

> no hagas los commits vamos ejercicio por ejercicio, borra el primer commit

The agent had made a commit nobody asked for and was about to start exercise 2 without waiting
for a review. The commit was removed and the files were kept.

### 3. Reorganisation

> necesito que organizes todo lo nuevo en una carpeta nueva llamada P2

The agent had put everything in `P1/`. The work moved to `P2/`, with its own copy of the S2 code,
and `P1/` went back to its S2 state.

### 4. Clear documentation

> necesito que todo este claro para que el profe entienda bien todo

The agent rewrote the README and this log, and added `scripts/worker_demo.py` to have a measured
result. That measurement showed that its own worker was broken (bug 1 below).

### Bugs

| # | Bug | How it was found | Fix |
|---|---|---|---|
| 1 | On Windows, the two worker threads could claim the same job and run it **twice**. A long job then blocked the short ones, exactly as before the change | The demo: the short job still took 9.2 s, and every job appeared twice in the output. The 195 tests were passing | A lock around the claim, and a test that failed before the fix |
| 2 | The worker could crash if one thread claimed a job while the other was sorting the list | The agent, while writing the code | Handle the missing folder, and a test |

The agent had already told the student that the worker was finished when bug 1 was found. Its test
with two threads started them one after the other, so they never competed for the same job.

### Verification

| Check | Result |
|---|---|
| Tests in `P2/`, outside Docker | 196 passed, 1 skipped |
| Tests in `P1/` after restoring it | 192 passed, 1 skipped |
| Short job while a 10 s job is running | S2: 9.2 s, P2: 0.3 s |
| Tests in `P2/`, in Docker (run by the student) | 197 passed, 98% coverage ([screenshot](screenshots/ex1_docker_tests.png)) |

---

## Exercise 2 - Codec converter

> ya esta, vamos con el exercice 2

### What the agent built

1. `services/transcode.py`: one class per codec and a single `convert()`.
2. `services/jobs.py`: a queue in memory that runs one conversion at a time.
3. `POST /video/convert`, `GET /jobs/{id}` and `GET /jobs/{id}/result`.
4. `tests/test_transcode.py`: 20 tests.

### Bugs and wrong turns

| # | What happened | How it was found | Result |
|---|---|---|---|
| 1 | One-pass VP9 gave 1650 kb/s when asked for 1000. Limiting it with `-maxrate` changed nothing | Converting BBB and measuring | Two passes for VP8 and VP9: 1162 and 1008 kb/s |
| 2 | H.265 and AV1 had 605 frames instead of 602. `get_bbb.py` leaves a gap of 3 frames at the end of the clip, and FFmpeg 6.1 filled it | Comparing frame counts | `-fps_mode vfr` |
| 3 | The tests for bugs 1 and 2 passed with the fixes removed, so they checked nothing | Removing the fixes on purpose | Rewritten. The one for bug 2 needed the real container: newer FFmpeg versions do not have the bug |
| 4 | The test for odd sizes was not using an odd size: `testsrc2` rounds 161x97 down to 160x96 | The test failed | Uses `testsrc` |
| 5 | The progress stayed at 0 during the first pass | Looking at the progress of BBB | FFmpeg reports nothing there. The job now says `analysing` or `encoding` |
| 6 | Uploads hung for 60 s. The agent first blamed the container starting up, **which was wrong**, and then changed `compose.yaml`, which did not help | It happened again with the API already running | The cause is `wslrelay.exe`, which answers `localhost` over IPv6. `compose.yaml` was restored and the docs say `127.0.0.1` |

### Verification

| Check | Result |
|---|---|
| All the tests in Docker | 217 passed, 99% coverage |
| All the tests outside Docker | 212 passed, 5 skipped (they need the FFmpeg container) |
| BBB through the API in Docker | The four codecs, 602 frames each |
| The four results in a browser (played by the student) | Picture and sound are fine in all of them ([screenshot](screenshots/ex2_browser_playback.jpg)) |

**Not verified:** videos recorded with a phone.

---

## Exercise 3 - Codec Wars

### 1. Benchmark

> Exercise 3. Write a benchmark script (and, if it fits, an endpoint that reuses the codec service
> from exercise 2) that encodes the first 20 seconds of Big Buck Bunny (P2/media/bbb.mp4, not in
> Git) with VP8, VP9, H.265 and AV1 at the same target bitrate, [e.g. 1 Mbps, 1080p]. For each
> codec measure encoding time, file size and VMAF against the original using FFmpeg's libvmaf
> filter. First check whether our FFmpeg image has libvmaf; if it doesn't, change the ffmpeg
> Dockerfile to an image that does and tell us what you changed. Make sure both videos have the
> same resolution, frame rate and pixel format before VMAF. Save the results to
> P2/results/codec_wars.csv and .json. Run each encode [N] times and report the mean time, and
> write down the CPU and the presets used so the comparison is fair.

The agent used 1000 kb/s, 1080p and N = 3 for the values in brackets. It wrote
`services/codec_wars.py`, `POST /video/codec-wars`, `scripts/codec_wars.py` and 5 tests, changed
the FFmpeg image, and made `get_bbb.py` create `bbb.mp4`, which did not exist.

### 2. Table and chart

> From codec_wars.csv, make a Markdown table (codec, encoder, preset, bitrate, time, size, VMAF)
> and a chart that shows the trade-off: [e.g. VMAF vs encoding time, with the point size as the
> file size]. Save the chart as PNG in P2/results/. Don't write any conclusions or analysis, only
> the data.

`scripts/plot_codec_wars.py` writes both.

### 3. Analysis

> no hace falta, solo queda que pongas el prompt que hemos usado en el agent_log.md y que me ayudes
> a escribir esta parte, que el prode a ultima hora nos ha dicho que podemos hacerlo con ia tambien
> To be written by the students, without AI: when is AV1 worth it?

"No hace falta" answers the agent's offer to repeat the measurement with H.265 in two passes, to
get closer to the target bitrate. The slides asked for an analysis without AI; the student said
that the professor allowed it later. The agent drafted it from the data in `results/`.

### 4. Simpler README

> antes de hacer el commit, necesito que pongas el readme mas sencillo y leible para el profe

The agent had written almost 300 lines, too much for a reader who only wants to see each exercise. It
cut them to less than half. The technical details stay in this log.

### Bugs and wrong turns

| # | What happened | How it was found | Result |
|---|---|---|---|
| 1 | Without `fps=`, the same VP8 file got a VMAF of about 60 instead of 99: WebM rounds times to milliseconds and `libvmaf` paired the wrong frames | A hand calculation did not match the benchmark, which already had the filter | A test that fails without the filter |
| 2 | The test for low bitrates demanded an arbitrary drop of 5 points | The synthetic clip is so easy that VP8 only lost 4 | It only asks for a lower score |
| 3 | Same target, different real bitrates: 927 to 1279 kb/s | Measuring the files | **Not fixed.** The real bitrate is in the table |

### Verification

| Check | Result |
|---|---|
| All the tests in Docker, with the new FFmpeg | 222 passed, 99% coverage |
| Frames compared by VMAF | 600 in every codec |
| Older endpoints with the new FFmpeg | Their tests still pass |

**Not verified:** the result on another computer. The third round was a bit slower for three of
the codecs, so something else may have been using the CPU.

---

## Exercise 4 - Encoding ladder

> Exercise 4. Create an endpoint that takes a video and generates an encoding ladder: 1080p, 720p,
> 480p and 360p, with these bitrates: [our values, e.g. 5000/2800/1400/800 kbps] and codec [H.264 or
> the one we choose]. It must reuse the codec service from exercise 2 (inheritance or composition,
> your proposal) instead of copying the FFmpeg code: explain the choice in a comment. A rendition
> must never be upscaled: if the input is 720p, skip 1080p. Keep the aspect ratio, and use the same
> keyframe interval in every rendition (fixed GOP, e.g. 2 s, no scene-cut keyframes) because exercise
> 5 needs aligned segments. Return the list of renditions with resolution, bitrate and file size.
> Tests as always.

### What the agent built

1. `services/ladder.py`: `Ladder(encoder, rungs)`, by composition, with the bitrates and the codec
   of the example.
2. `H264` in `transcode.py`, and three options in `encode()`: size, extra arguments and output name.
3. `POST /video/ladder` and `GET /jobs/{id}/files/{name}`.
4. `tests/test_ladder.py`: 21 tests.

### Decisions that the prompt did not cover

- **Cinema and vertical videos.** 1920x800 counts as 1080p, because it fills its width, and
  1080x1920 gives vertical renditions. Looking only at the height would be wrong for both.
- **Videos smaller than 360p** give one rendition with their own size.
- **Peak bitrate** limited to 1.5 times the target, so the player can trust the number.

### Verification

| Check | Result |
|---|---|
| All the tests in Docker | 243 passed, 99% coverage |
| Test with a scene cut, removing the fixed GOP | Fails: extra keyframes at frames 60 and 108 |
| Tests of sizes, removing the "never bigger" rule | 5 fail |
| BBB through the API in Docker | 4 renditions in 25.6 s, all with keyframes at 0, 2, 4... 20 s |
| 720p version of BBB | 720p, 480p and 360p |
| In a browser (opened by the student) | The list and the 1080p and 360p renditions are displayed ([screenshot](screenshots/ex4_browser_playback.jpg)) |

The new code passed its tests at the first try, so the agent removed the two rules on purpose to
check that the tests noticed.

**Known limit:** in this clip the real bitrates are about 11% over the target.

**Not verified:** a video recorded with a real phone. The rotation was tested with a generated one.
