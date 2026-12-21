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
