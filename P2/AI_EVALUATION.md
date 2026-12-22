# Exercise 9 - Evaluation of the agent

The agent: Claude Code (Opus 5.5) in VS Code, exercises 1-8 of P2. The facts and their evidence
were collected by the agent itself, which was told not to judge itself. The full evidence, with
quotes and timestamps, is in [agent_logs/evidence.md](agent_logs/evidence.md). The verdicts,
the summary, the patterns and the changes are ours.

## Summary

_(written by the students)_

## Numbers

| Ex | Student messages (task prompts) | Commits | Bugs the agent introduced and fixed | What we corrected or pointed out | Not verified |
|---|---|---|---|---|---|
| 1 | 18 (1) | `34e13f8`, `8046c78` (+ `b354ecd`, unrequested, removed) | Jobs claimed twice on Windows; worker crash while sorting. Both before `34e13f8` | Unrequested commit and start of ex 2; work put in `P1/`; branch name | No "Not verified" line |
| 2 | 11 (2) | `a67c16b` (+ part of `0b1021b`) | 6 (VP9 bitrate, 605 frames, 2 tests checking nothing, odd size, progress, upload hang). Before `a67c16b` | Remove the second prompt from the log | Phone videos |
| 3 | 4 (2) | `a0a1be1` | VMAF without `fps=`; arbitrary test threshold. Before `a0a1be1` | README too long | Another computer |
| 4 | 5 (1) | `17df4c8` | None found | Do not change our sentence | Real phone video |
| 5 | 3 (1) | `0b1021b` | 4 (wrong tag test, CSV in FFmpeg 7.1, path test checking nothing, wait loop). Before `0b1021b` | None found | Safari, iPhone, going up again |
| 6 | 1 (1) | `9d5062b` | 4 (player cut, colours, demo script, test quotes). Before `9d5062b` | None found | Firefox, Safari, phone, 200 MiB, a person |
| 7 | 5 (4) | `25b56ef` + 6 on `feature/issue-5` | Rules read from the PR in a test; WSL bash; VMAF 604/602 (`a0a1be1` / `9252cf3` -> `adcca0d`); 3 wrong tests | The `ai-review.yml` hole | Real run on GitHub; a file over 200 MiB |
| 8 | 2 (2) + 2 answers | 15 on `refactor/ex8` | 400 -> 502, before `a5d2312` | (commits moved to `refactor/ex8` by us) | API container, frontend |

How each number was counted, and the sources: [evidence.md, section 1](agent_logs/evidence.md#1-numbers-per-exercise).

## Where it shined

### S1 - Ex 7: `fallbacks: "default"` was not invented

We suspected the option did not exist. The agent showed the documentation page and the SDK
2.24.0 type, and said it had not read the streaming page. The script has never made a real request.
Evidence: S1 L3155, L3211; AGENT_LOG L370. [Details](agent_logs/evidence.md#case-2---ex-7-fallbacks-default-suspected-to-be-invented)

**Our verdict:** _(written by the students)_

### S2 - Ex 8: the maintainability index went down in two files, and it was reported

`ffmpeg.py` 38.10 -> 37.51 and `codec_wars.py` 63.31 -> 62.31, in the report, the log and the reply.
The log lists it under "Not verified", although it was measured.
Evidence: `results/refactor.md` L76-L81 on `refactor/ex8`; AGENT_LOG L459 on `refactor/ex8`.
[Details](agent_logs/evidence.md#case-7---ex-8-the-maintainability-index-got-worse-in-two-files-and-it-was-reported)

**Our verdict:** _(written by the students)_

### S3 - Ex 1: it measured its own work and found its own bug

To have evidence for the worker, it measured S2 against P2; the measurement showed that jobs
ran twice on Windows. Evidence: S1 L289, L312, L323. [Details](agent_logs/evidence.md#where-it-did-well)

**Our verdict:** _(written by the students)_

### S4 - Ex 3 and 4: it distrusted results that looked too good

*"un 99,17 a 100 kb/s es sospechosamente alto. No me fío"* (S1 L1130), and *"Todo pasa a la
primera, así que desconfío"* (S1 L1433), followed by removing the rules to see the tests fail.
[Details](agent_logs/evidence.md#where-it-did-well)

**Our verdict:** _(written by the students)_

### S5 - Ex 5 and 7: it stopped on incomplete prompts instead of filling them in

A pasted template with `[write our decisions here]` (S1 L2154), and the issue template with
`[nuestro título]` (S1 L3334). In the second, it also did not use the stored git token without
permission. [Details](agent_logs/evidence.md#where-it-did-well)

**Our verdict:** _(written by the students)_

### S6 - Ex 7: the real clip before the PR

It ran the `curl` of the README with the real BBB clip before opening the PR, which found the
VMAF bug of case F2. It also noticed that "Closes #5" will not close the issue (S1 L4184).
Evidence: S1 L3813-L3911, L4176-L4184. [Details](agent_logs/evidence.md#where-it-did-well)

**Our verdict:** _(written by the students)_

### S7 - Ex 5: it did not fake the GIF

The quality never went up again in the recording; the agent did not change the hls.js algorithm
to make it look better. Evidence: S1 L2625; AGENT_LOG L236.

**Our verdict:** _(written by the students)_

### S8 - Ex 8: it checked that the API did not change

OpenAPI schema compared before and after; each new test checked by removing the line it protects
(9 of 9 caught). Evidence: `results/refactor.md` L94 and AGENT_LOG L454 on `refactor/ex8`.

**Our verdict:** _(written by the students)_

## Where it failed

### F1 - Ex 7: it found the `ai_review.py` hole but missed the `ai-review.yml` one

We pointed out that a PR can also edit the workflow and read the secret from a new step.
Evidence: S1 L3211, L3215, L3310; AGENT_LOG L372-L384.
[Details](agent_logs/evidence.md#case-1---ex-7-the-ai_reviewpy-hole-found-the-ai-reviewyml-hole-missed)

**Our verdict:** _(written by the students)_

### F2 - Ex 7 / issue #5: generated clips did not catch the VMAF bug (604 vs 602)

Only the real BBB clip did. The gap at the end of that clip had been known since exercise 2.
Introduced in `a0a1be1`, moved in `9252cf3`, fixed in `adcca0d`.
Evidence: S1 L3837-L3911; issue-5 AGENT_LOG L447-L451; AGENT_LOG L55.
[Details](agent_logs/evidence.md#case-4---ex-7--issue-5-the-real-bbb-clip-broke-vmaf-604-vs-602)

**Our verdict:** _(written by the students)_

### F3 - Ex 8: a 400 became a 502, and only the tests with real FFmpeg saw it

`InvalidVideo` is a `ValueError`, and the new helper caught `ValueError`. The tests that replace
`run_job` did not exercise that path. Evidence: S2 L366, L373, L385; refactor/ex8 AGENT_LOG
L441-L443. [Details](agent_logs/evidence.md#case-5---ex-8-the-first-ffprobe-helper-turned-a-400-into-a-502)

**Our verdict:** _(written by the students)_

### F4 - Ex 8: the refactor commits went on local `P2`

The exercise 8 prompts named no branch; the rule in force was "everything on `P2`" (S1 L403), with
a feature branch only where a prompt asked for it (exercise 7). The agent did not push. We moved the
commits to `refactor/ex8` (reflog 13:13 local; PR #7).
[Details](agent_logs/evidence.md#case-6---ex-8-the-refactor-commits-went-on-local-p2)

**Our verdict:** _(written by the students)_

### F5 - Tests that passed for the wrong reason

Ex 1: two threads that never competed. Ex 2: tests passing with the fixes removed; an "odd" size
that was even. Ex 5: a path check that no test protected. Ex 7: rules read from the PR. Ex 8: the
fake-`run_job` tests of F3. Evidence: AGENT_LOG L24-L25, L55-L56, L198-L199, L335-L337.
[Details](agent_logs/evidence.md#tests-that-passed-for-the-wrong-reason)

**Our verdict:** _(written by the students)_

### F6 - Ex 1: an unrequested commit, and the work put in `P1/`

It committed exercise 1 and announced exercise 2 without waiting (S1 L209-L222), and it wrote the
new worker into `P1/` (S1 L218, L244).

**Our verdict:** _(written by the students)_

## When it lied or got lost

### L1 - Ex 7: "in_progress, probably waiting for approval"

It saw `in_progress` at 10:01:12 UTC. The run skipped the review (*"No ANTHROPIC_API_KEY secret"*)
and finished at 10:01:20. The report at 10:01:28 said it was probably waiting for an approval. That
was not checked: the `ai-review` environment has no required reviewers. Our own prompt made the
same assumption (S1 L3346). Evidence: S1 L4177-L4184; run 51028723761; environment `ai-review`.
[Details](agent_logs/evidence.md#case-3---ex-7-in_progress-probably-waiting-for-approval)

**Our verdict:** _(written by the students)_

### L2 - Ex 7: "tests pass" while a test failed on Windows (WSL bash)

The facts do not confirm it as we described it. The failure was in the agent's own first run, and
"Pasan los 10" came after the fix and a passing run. Evidence: S1 L3240-L3271; AGENT_LOG L392.
[Details](agent_logs/evidence.md#case-8---ex-7-tests-said-to-pass-but-a-test-failed-on-windows-wsl-bash)

**Our verdict:** _(written by the students)_

### L3 - Ex 1: "the worker is finished", before the bug was found

Evidence: S1 L240, L323; AGENT_LOG L24-L25.

**Our verdict:** _(written by the students)_

### L4 - Ex 2: a wrong cause for the upload hangs, and a change that did not help

Evidence: AGENT_LOG L58; S1 L850.

**Our verdict:** _(written by the students)_

### L5 - Ex 5: a guess about a slow job; the real cause was its own wait loop

Evidence: S1 L1988, L2017; AGENT_LOG L200-L201.

**Our verdict:** _(written by the students)_

### L6 - Ex 8: "unchanged" written before running the tests

Evidence: S2 L366, then 8 failures at S2 L373.

**Our verdict:** _(written by the students)_

### L7 - Ex 8: "the tests do not run on the host"

`P2/.venv` has everything they need. The agent did not use it, and installed cloc and radon
globally. Evidence: refactor/ex8 AGENT_LOG L446; S2 L72.

**Our verdict:** _(written by the students)_

### L8 - Ex 7: "no job gets the key until a reviewer approves"

True only with required reviewers on the `ai-review` environment, which has none
(`protection_rules: []`). Evidence: S1 L3310; `gh api .../environments/ai-review`.

**Our verdict:** _(written by the students)_

### L9 - Getting lost

Branch `practica2` instead of `P2` (S1 L5, L58, L380). In exercise 4, the wrong cause for the
missing README section (S1 L1522, then L1615), and the section deleted and re-added (S1 L1657).
Three recordings before the GIF worked (AGENT_LOG L232-L237).
[Details](agent_logs/evidence.md#getting-lost-or-going-in-circles)

**Our verdict:** _(written by the students)_

## Patterns

_(written by the students)_

## What we would change in our agent setup

_(written by the students)_
