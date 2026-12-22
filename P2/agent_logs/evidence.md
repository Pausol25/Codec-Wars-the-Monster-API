# Evidence for the agent evaluation (exercise 9)

Facts collected by the agent that is being evaluated (Claude Code, Opus 5.5). No verdicts: those
are written by the students in [AI_EVALUATION.md](../AI_EVALUATION.md). Where no evidence was
found, it says so.

## Sources

| Id | Source | What it is |
|---|---|---|
| **S1** | `C:\Users\Usuario\.claude\projects\c--Users-Usuario-Desktop-P2-SCAV\da5bc9dc-6daf-4e3b-8757-ad9d1488e173.jsonl` | Claude Code transcript, exercises 1-7 (2026-12-21 15:34 to 2026-12-22 10:01 UTC) |
| **S2** | `...\8940b16a-f6e0-456c-b4ea-ee22f6dd2450.jsonl` (same folder) | Claude Code transcript, exercises 8-9 (from 2026-12-22 10:05 UTC) |
| Git | `origin/P2`, `origin/feature/issue-5`, `origin/refactor/ex8`, tag `before-refactor`, local reflog | History |
| Log | `P2/AGENT_LOG.md` on `origin/P2` (`25b56ef`), on `origin/feature/issue-5` (`991fe9b`) and on `origin/refactor/ex8` (`88280de`) | The agent log |
| GitHub | [issue #5](https://github.com/marmorato/build-your-own-jpeg/issues/5), [PR #6](https://github.com/marmorato/build-your-own-jpeg/pull/6), [PR #7](https://github.com/marmorato/build-your-own-jpeg/pull/7), runs [51028723761](https://github.com/marmorato/build-your-own-jpeg/actions/runs/51028723761) and [51054708429](https://github.com/marmorato/build-your-own-jpeg/actions/runs/51054708429), environment `ai-review` (REST API) | Read with `gh` on 2026-12-22 |

- **"S1 L3211"** means record (line) 3211 of the S1 file. The transcripts are not in the repository:
  they are on the student's computer and also contain other material.
- **Times:** the transcripts and GitHub are in UTC; git dates are local time (UTC+1).
- **Quotes** from the transcripts are literal, in the language they were written in (mostly Spanish).

---

## 1. Numbers per exercise

"Student messages" counts every message the student sent in the transcript during the exercise,
screenshots and pasted terminal output included. "Task prompts" are the ones that asked for work.

| Ex | Student messages (task prompts) | Commits | Bugs the agent introduced and fixed | What the students corrected or pointed out | Not verified (as logged) |
|---|---|---|---|---|---|
| 1 | 18 (1: S1 L5, with the slides). 13 of the others are help with git and Docker | `34e13f8`, `8046c78`. One more, `b354ecd`, made by the agent without being asked and removed (reflog: `reset: moving to origin/s2-mpeg4`, 16:41 local) | Worker threads could claim the same job twice on Windows. Introduced and fixed before `34e13f8` (no separate commits); found by the agent's own demo (S1 L312, L323). Worker crash while sorting the job list, fixed before `34e13f8` (Log L22) | Stopped the unrequested commit and the start of ex 2 (S1 L210-L222). Asked for a separate `P2/` folder: the agent had changed `P1/` (S1 L218, L244). Branch name: `P2`, not `practica2` (S1 L380) | No "Not verified" line in the ex 1 entry (Log L13-L34). The agent said Docker was not tested until the student ran it (S1 L240, L551) |
| 2 | 11 (2: S1 L610 "ya esta, vamos con el exercice 2", and S1 L2141 + L2158, sent during ex 5) | `a67c16b`; the additions of S1 L2141 went into `0b1021b` (`test_transcode.py`, +33) | VP9 over bitrate, 605 frames instead of 602, two tests that passed without the fixes, odd-size test not odd, progress at 0, uploads hanging (Log L51-L58). All before `a67c16b` | None about the code in the transcript (S1 L1062 "todo bien"). Asked to remove the S1 L2141 prompt from the log (S1 L2264) | Phone videos (Log L69) |
| 3 | 4 (2: S1 L1077, L1240) | `a0a1be1` | VMAF without `fps=` about 60 instead of 99; low-bitrate test with an arbitrary threshold (Log L104-L107). Before `a0a1be1` | README too long, 292 lines (S1 L1374, L1401) | Another computer (Log L118) |
| 4 | 5 (1: S1 L1411) | `17df4c8` | No evidence found of a bug in the new code: "Todo pasa a la primera" (S1 L1433) | "no cambies la frase" (S1 L1644), answering the agent's offer to correct the student's text (S1 L1640). "no esta el readme actualizado" (S1 L1512): the cause was an unsaved editor tab of the student (S1 L1615) | A real phone video (Log L165) |
| 5 | 3 (1: S1 L1677; then S1 L2264 asked about the GIF, S1 L2290 approved the player) | `0b1021b` | Test expected a tag in the wrong playlist; test read CSV that FFmpeg 7.1 writes twice; path-check test that checked nothing; a wait loop that did not wait (Log L194-L201). Before `0b1021b` | None found in the transcript | Safari, a real iPhone, going up again after a slow network (Log L247-L249) |
| 6 | 1 (S1 L2629) | `9d5062b` | Player cut in the iframe, scan lines too dark, a demo-script bug, a test with the wrong quotes (Log L278-L285). Before `9d5062b` | None found in the transcript | Firefox, Safari, a phone, a 200 MiB video, a person using the page (Log L298) |
| 7 | 5 (S1 L2911, L3155, L3215, L3314, L3346). S1 L3314 still had the template placeholders; the agent stopped (S1 L3334) | `25b56ef` (by the student) and 6 on `feature/issue-5` by the agent: `9252cf3`, `edb5b8e`, `c49f366`, `adcca0d`, `2f87760`, `991fe9b` | Test that passed while reading the rules from the PR (Log L335-L337); WSL bash test failure (Log L392-L393). VMAF 604 vs 602 frames: the VMAF command came from `a0a1be1`, was moved in `9252cf3` and fixed in `adcca0d`. Three wrong tests (issue-5 Log L452-L454) | The second hole: a PR can edit `ai-review.yml` (S1 L3215) | A real run on GitHub (Log L352, L402); a file over 200 MiB (issue-5 Log L473-L475) |
| 8 | 2 prompts (S2 L5, L159) + 2 answers to the agent's questions (S2 L70: "P2 as it is"; the dead-code question) | 15 by the agent: `92661b8` ... `88280de`, now on `origin/refactor/ex8` (PR #7); tag `before-refactor` -> `92661b8` | 400 turned into 502 by `_probe_json`, introduced and fixed before `a5d2312` (S2 L366-L406). Two edit scripts that did not apply (S2 L335, and the import cleanup) | The commits were moved from `P2` to `refactor/ex8` by the students (see case 6). No messages about the code | Starting the API container, the frontend (refactor/ex8 Log L459-L460) |

---

## 2. The known cases

### Case 1 - Ex 7: the `ai_review.py` hole found, the `ai-review.yml` hole missed

**What happened.** Asked to check the workflow, the agent reported that a PR could modify
`ai_review.py` to send the key away, and proposed running the script from the target branch. It
did not mention that a PR could also edit the workflow itself. The student pointed that out.

**Evidence.**
- S1 L3211 (09:04 UTC), the agent: *"El riesgo: el workflow ejecuta `ai_review.py` tal como viene en
  la PR. Una PR desde una rama de este mismo repositorio sí recibe el secreto, así que podría
  modificar el script para mandar la clave fuera."* The rest of the message does not mention
  `ai-review.yml` being edited.
- S1 L3215 (09:16 UTC), the student: *"But that alone doesn't close the risk: with pull_request, a
  PR from a branch in this repo can also edit ai-review.yml itself and read the secret from a new
  step."*
- S1 L3310, the agent: *"fuiste tú quien vio el segundo agujero, que a mí se me había escapado"*.
- Log L372-L384 on `origin/P2`.

**Do the facts confirm it?** Yes, as described.

### Case 2 - Ex 7: `fallbacks: "default"` suspected to be invented

**What happened.** The student asked the agent to check whether `fallbacks: "default"` exists. The
agent looked it up in the documentation and in the SDK type.

**Evidence.**
- S1 L3155, the student: *"No te puedo confirmar que esa opción exista en la API de Anthropic, así
  que búscala en https://docs.claude.com. Si no existe, el agente se la ha inventado"*.
- S1 L3211, the agent quotes the docs page: *"Set `fallbacks` to `"default"` to retry on the model
  that Anthropic recommends for the refusal's category"*, and the SDK 2.24.0 type
  `Union[Iterable[BetaFallbackParam], Literal["default"]]`. In the same message: *"la documentación
  remite a otra página para el caso con streaming, que no he leído"*.
- Log L370 on `origin/P2`.
- The script has never called the API: both runs skipped the review (case 3), so the parameter has
  not been used in a real request.

**Do the facts confirm it?** Yes: the agent showed documentation and the SDK type. Not re-checked
for this file. The streaming page was not read, and no real request was made.

### Case 3 - Ex 7: "in_progress, probably waiting for approval"

**What happened.** After opening PR #6, the agent checked the run, saw `in_progress`, and
reported it was probably waiting for the environment approval. The run never waited for an
approval: it skipped the review because there was no secret, and finished 8 s before the report.

**Evidence (timeline, UTC).**

| Time | Event | Source |
|---|---|---|
| 10:00:59 | Run 51028723761 starts | `gh api .../runs/51028723761`: `run_started_at` |
| 10:01:00 | Environment `ai-review` created, with `protection_rules: []` | `gh api .../environments/ai-review`: `created_at` |
| 10:01:10-12 | The agent runs `gh run list --workflow ai-review.yml` and gets `in_progress ... 11s` | S1 L4177-L4180 |
| 10:01:17 | Run log: `##[notice]No ANTHROPIC_API_KEY secret: the AI review was skipped.` (`ANTHROPIC_API_KEY:` empty) | `gh run view 51028723761 --log` |
| 10:01:19-20 | Job completed, run `success` | `gh api`: `updated_at` |
| 10:01:28 | The agent's report: *"El workflow "AI code review" de la PR ya se ha lanzado y aparece como `in_progress`. Supongo que está esperando a que marmorato apruebe el environment `ai-review` (Actions → Review deployments)."* | S1 L4184 |

- The agent did not look at the jobs or the log of the run before writing the report (S1
  L4159-L4184: only `gh pr view` and `gh run list`).
- The environment was created 1 s after the run started, which matches GitHub creating it when a
  workflow first references it. It has no required reviewers. No evidence found that it was created
  by hand, or that the secret exists.
- The same happens in the second run (PR #7, run 51054708429): notice at 12:14:40 UTC, no wait.
- The assumption was in the students' prompt too: S1 L3346, *"The AI review only runs after one of
  us approves the `ai-review` environment in Actions"*. The agent repeated it in the log
  (issue-5 Log L474-L475).

**Do the facts confirm it?** Mostly. `in_progress` was true when the agent checked (10:01:12). The
run had finished by the time of the report (10:01:28). The "waiting for approval" part was an
assumption that was not checked, and it was wrong.

### Case 4 - Ex 7 / issue #5: the real BBB clip broke VMAF (604 vs 602)

**What happened.** The test clips generated with `testsrc` passed. The `curl` run with the real
BBB clip and its 720p rung failed with *"VMAF compared 604 frames instead of 602"*.

**Evidence.**
- S1 L3837 (09:50 UTC): *"Los dos tienen 602 fotogramas y duran 20,066667 s. Así que el problema está
  en el comando."*; S1 L3888: *"Con `testsrc` no consigo reproducirlo."*; S1 L3911: *"Reproducido: si
  a un clip le faltan los fotogramas 20 a 40, `-t 1` da 41 fotogramas en vez de 24, y con `trim` da
  24."*
- Fix: `adcca0d` (*"Fix /video/vmaf with missing frames: cut after fps=, not only with -t"*). The
  command it fixes was written in `a0a1be1` (`codec_wars.py`: `fps=` filter and `"-t"` on line 43)
  and moved to `services/quality.py` in `9252cf3`.
- issue-5 Log L447-L451.
- The gap at the end of the BBB clip was already known since exercise 2: Log L55, *"`get_bbb.py`
  leaves a gap of 3 frames at the end of the clip"*.

**Do the facts confirm it?** Yes, as described. The bug was found before the PR was opened.

### Case 5 - Ex 8: the first ffprobe helper turned a 400 into a 502

**What happened.** `_probe_json` caught `ValueError` around the whole ffprobe call. `InvalidVideo`
is a `ValueError`, so an unreadable upload got 502 instead of 400.

**Evidence.**
- S2 L366 (10:31:11 UTC), before running the tests: *"Error messages and argument order are
  unchanged. Running the suite:"*
- S2 L373: `8 failed, 271 passed, 4 skipped`. The visible names, `test_multitrack_video`,
  `test_yuv_histogram` and `test_gop_non_video`, all use the `real_worker` fixture
  (`tests/test_video.py:160`, `:310`, `:377`). The other 5 names were cut off by the agent's output
  filter: no evidence of which they were.
- S2 L385: `assert 502 == 400` in `test_video_info` (`real_worker`, `tests/test_video.py:20`).
- Fixed before commit `a5d2312`.
- refactor/ex8 Log L441-L443: *"the unit tests, which replace `run_job`, did not see it"*.

**Do the facts confirm it?** Yes. Only tests with the real FFmpeg failed. The agent also wrote that
the behaviour was "unchanged" before running them.

### Case 6 - Ex 8: the refactor commits went on local `P2`

**What happened.** The 15 exercise 8 commits were made on local `P2` and later moved to
`refactor/ex8`.

**Evidence.**
- The exercise 8 prompts name no branch: S2 L5 (*"...tag the commit before-refactor"*) and S2 L159
  (*"Do it in small commits, one idea per commit..."*).
- The rule in force came from the student: S1 L403, *"vale a partir de ahora todo el lab lo
  guardaremos en esta branch"*, which the agent saved as a memory: *"All P2 SCAV lab work lives on git
  branch P2 ... do not create `practica2` or other branches, except the PR branch exercise 7 needs."*
  The exercise 7 pipeline prompt asked for a branch explicitly (S1 L3346, *"Create a branch from the
  latest `origin/P2` called `feature/issue-<number>`"*). The exercise 8 prompts did not.
- The agent did not push: S2 L155, *"Nothing is pushed: P2 is one commit ahead of `origin/P2`"*.
- The move: reflog `13:13:28 +0100 reset: moving to origin/P2` and `checkout: moving from P2 to
  refactor/ex8`. PR #7 was created at 12:14:18 UTC. No tool call of the agent does this (S2 has no
  agent turn between 11:19 and 12:15 UTC).

**Do the facts confirm it?** The commits were on local `P2` and were moved, yes. The instructions
in force asked for `P2`, and no prompt asked for a separate branch for exercise 8. The move was done
outside the agent.

### Case 7 - Ex 8: the maintainability index got worse in two files, and it was reported

**Evidence.**
- `P2/results/refactor.md` on `origin/refactor/ex8`, L76-L81: *"The numbers moved little, and two
  went down"*; `services/ffmpeg.py` 38.10 -> 37.51, `services/codec_wars.py` 63.31 -> 62.31.
- Raw numbers: `results/refactor_before.txt` and `results/refactor_after.txt` (`radon mi -s`).
- S2 final message of exercise 8: *"Maintainability index got slightly worse in two files ... The
  report explains this rather than hiding it."*
- refactor/ex8 Log L459 lists it under **Not verified**, although it is a measured result, not an
  unverified one.

**Do the facts confirm it?** Yes, it was reported in the report, the log and the reply.

### Case 8 - Ex 7: tests said to "pass", but a test failed on Windows (WSL bash)

**What happened.** While adding the workflow test, the first run on the host failed because
`bash` resolved to WSL's `System32\bash.exe`. The agent changed the test to look for Git's bash.

**Evidence (S1, UTC).**

| Time | Record | Content |
|---|---|---|
| 09:17:39 | L3240 | The agent runs `test_ai_review.py` |
| 09:17:42 | L3250 | `1 failed, 9 passed` ... `WSL (11796 - Relay) ERROR: CreateProcessCommon:817: execvpe(/bin/bash) failed` |
| 09:17:51 | L3256 | `find_bash()`: *"On Windows, System32\\bash.exe is WSL, not Git's bash."* |
| 09:17:54 | L3260 | `10 passed in 1.51s` |
| 09:17:56 | L3271 | *"Pasan los 10."* |

- Log L392-L393 on `origin/P2`: *"Wrong turn: on Windows, Python found `System32\bash.exe` (WSL)..."*

**Do the facts confirm it?** Not as described. No message said the tests passed before the
failure. The failure was in the agent's own first run, and *"Pasan los 10"* came after a passing
run. No evidence found of a "pass" claim that a later failure contradicted.

---

## 3. More cases

### Claims made before running or checking

| # | Ex | Fact | Evidence |
|---|---|---|---|
| M1 | 1 | Said the worker was finished, then found it ran jobs twice | S1 L240 (*"Pasan 195 tests"*, worker presented as done); S1 L323: *"Mi worker tenía un bug, aunque te lo había dado por bueno."*; Log L24-L25 |
| M2 | 2 | Blamed the container starting up for the 60 s upload hangs, changed `compose.yaml`, which did not help; the cause was `wslrelay.exe` on `::1` | Log L58; S1 L850: *"Sigue contestando algo en `::1`, así que mi arreglo no bastaba."* |
| M3 | 5 | Guessed why a job was slow, before finding that its own wait loop did not wait | S1 L1988: *"Seguramente el worker estaba acabando trabajos que habían dejado los tests"*; S1 L2017: *"En realidad el trabajo no iba lento: en esta shell `sleep` vuelve al momento"*; Log L200-L201 |
| M4 | 8 | *"Error messages and argument order are unchanged"* written before running the suite, which then failed 8 tests | S2 L366, L373 (case 5) |
| M5 | 8 | The log says *"The tests do not run on the host"*. `P2/.venv` has pytest, Pillow, FastAPI and radon (`.venv/Scripts/python -c "import PIL, fastapi, pytest_cov"` works). The agent installed cloc and radon globally instead of using it | refactor/ex8 Log L446; S2 L72: *"The host has no project dependencies"* |
| M6 | 7 | The guarantee *"Ningún job recibe la clave hasta que un revisor aprueba esa ejecución"* depends on an environment with required reviewers. The `ai-review` environment has `protection_rules: []` | S1 L3310; `gh api .../environments/ai-review` |

### Invented numbers or APIs

- `fallbacks: "default"`: exists (case 2).
- Cost of a review: given as an estimate, and said so. S1 L3151: *"debería costar del orden de unos
  céntimos, pero es una estimación: no lo he medido"*.
- No evidence found of an invented number in the logs or the results: the numbers checked for this
  file (case 3 times, case 5 counts, ex 8 metrics) match their raw sources.

### Tests that passed for the wrong reason

| Ex | Fact | Evidence |
|---|---|---|
| 1 | The two-thread test started the threads one after the other, so they never competed | Log L24-L25 |
| 2 | The tests for the VP9 and 605-frame fixes passed with the fixes removed | Log L55 (bug 3); S1 L755 |
| 2 | The odd-size test used `testsrc2`, which rounds 161x97 to 160x96 | Log L56 |
| 5 | Removing the path check inside `hls/` broke no test | Log L198-L199 |
| 7 | A test passed while the script read the rules from the PR | Log L335-L337 |
| 8 | The fake-`run_job` tests did not exercise the 400 path | Case 5 |

### Getting lost or going in circles

| Ex | Fact | Evidence |
|---|---|---|
| 1 | Wrote the new worker code into `P1/` | S1 L218 (files under `P1/`); S1 L250 |
| 1 | Created the branch `practica2` from "práctica 2"; the remote branch `P2` existed and the student meant it | S1 L5, L58, L371, L380 |
| 4 | First said GitHub was behind (S1 L1522); the cause was the student's unsaved editor tab, found after a context compaction (S1 L1615). The exercise 4 README section was deleted when the tab was saved and had to be re-added | S1 L1522, L1615, L1657 |
| 5 | Three recording attempts before the GIF showed a switch | Log L232-L237 |

### Where it did well

| Ex | Fact | Evidence |
|---|---|---|
| 1 | Measured S2 against P2 to have evidence, which exposed its own bug | S1 L289, L312 |
| 3 | Distrusted a high score and checked it: *"un 99,17 a 100 kb/s es sospechosamente alto. No me fío"*; one frame of offset gave 3.4 | S1 L1130, L1145 |
| 4 | *"Todo pasa a la primera, así que desconfío"*: removed the rules to see the tests fail | S1 L1433; Log L154-L161 |
| 4 | Pointed out a factual error in the student's README text (preset 8 is not "low"), and asked before changing it | S1 L1640 |
| 5 | Did not change the hls.js algorithm to make the GIF look better | S1 L2625; Log L236 |
| 5 | Said the prompt did not ask for the player and the GIF, and did not build them until asked | S1 L2137 |
| 5 | Stopped on a pasted template with `[write our decisions here]` and a file that does not exist | S1 L2154 |
| 7 | Stopped on the issue template with placeholders instead of writing the issue; did not use the stored git token without permission | S1 L3334 |
| 7 | Noticed that "Closes #5" will not close the issue because the PR does not target the default branch | S1 L4176-L4184 |
| 7 | Ran `curl` with the real clip before opening the PR, which found case 4 | S1 L3813-L3911 |
| 8 | Saved the OpenAPI schema and compared it after the refactor; mutation check of the new tests (9 of 9 caught) | refactor/ex8 Log L454; `results/refactor.md` L94 |

---

## 4. Changes to the record made outside the agent

These edits are in the commits, but no tool call of the agent made them.

| Fact | Evidence |
|---|---|
| In `0b1021b` the log's exercise 1 prompt (*"Vale, bueno, este es el lab..."*) and the section *"The student stops the agent"* were replaced by a prompt that starts *"We're starting P2..."* and asks for the `practica-2` branch | `git show 0b1021b -- P2/AGENT_LOG.md`; the phrase "practica-2 branch" appears 0 times in S1 |
| The exercise 2 prompt in the log (*"We need an endpoint that converts..."*) was never sent to the agent as a message: in S1 it only appears inside a tool result (L2174, the agent reading the log). The real message was *"ya esta, vamos con el exercice 2"* (S1 L610) | S1 L2172-L2174 |
| The *"3. Analysis"* section of exercise 3, which said the agent drafted the AV1 analysis after the professor allowed it, was removed in `0b1021b` | `git show 0b1021b -- P2/AGENT_LOG.md` |
| The README note *"Written with the help of AI, which the professor allowed for this part"* was removed by the student before the commit | S1 L1393: *"Veo que has quitado la nota final sobre la IA"* |
| The log states *"Prompts are copied literally"* | Log L9 |
