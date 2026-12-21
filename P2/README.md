# P2 - Codec Wars & the Monster API

Final chapter of the monster API: a FastAPI backend that processes images and video with FFmpeg.
It started with JPEG (S1, P1), continued with MPEG-4 video (S2) and now adds transcoding and
streaming.

## Where to find each exercise

| Exercise | Status | Deliverables |
|---|---|---|
| [1. Level up your agent](#exercise-1---level-up-your-agent) | Done | [Improved setup](AI_CONTEXT.md) + [log of its first task](AGENT_LOG.md) |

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
| `services/ffmpeg.py` | Sends jobs to the worker | Changed (`run_job` only) |
| `tests/conftest.py`, `tests/test_watcher.py` | Tests of the worker | Changed |
| Rest of `app/`, `services/`, `tests/` and Docker files | The API of P1 and S2 | Same |

## How to run it

From this `P2/` folder:

```bash
docker compose up --build               # API at http://localhost:8000/docs
docker compose run --build --rm tests   # all the tests
```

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
