# Agent log - P2

What we asked the agent, what it did, what went wrong and how it was checked.

- **Agent:** Claude Code (Opus 5.5) in VS Code
- **Computer:** Windows 10, Python 3.12, FFmpeg 9.1. Docker was installed after the first task
- **Earlier labs:** Codex and Antigravity, logged in [P1/PROMPTS.md](../P1/PROMPTS.md)

Prompts are copied literally, in Spanish.

---

## Exercise 1 - Setup and first task

We're starting P2, the last practice of the course: we keep building the FastAPI "monster API" from P1 (folder P1/: an api container and an ffmpeg container that runs jobs through a shared /data volume with watcher.py). The P2 work goes in a new P2/ folder on the practica-2 branch. Read the P1 code, the P1 README and the P2 slides summary below, and then write an AI_CONTEXT.md at the root of P2/ that any agent can read at the start of a session. It should include: what the project is, the folder structure, how to run it (docker compose up --build) and how to run the tests, the architecture (API -> job folder -> watcher -> ffmpeg), and our project rules: Python only for the backend, PEP8, comments explaining the code, reuse existing classes instead of copying code, no videos ever committed to Git (they go in .gitignore), every new endpoint gets a test, and small commits with clear messages. Also add a "don't" list: don't change P1, don't add dependencies without saying why, don't say something works unless you ran it. Don't write any feature code yet.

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

> Exercise 2. We need an endpoint that converts any uploaded video into VP8, VP9, H.265 or AV1. Before coding, propose a design: endpoint name and parameters (codec, bitrate or CRF, maybe preset), the container for each codec (WebM for VP8/VP9, MP4 for H.265/AV1?), which FFmpeg encoder you'd use for each one (libvpx, libvpx-vp9, libx265, libaom-av1 or libsvtav1) and why, and how it fits the existing job system. Note that watcher.py kills jobs after 60 s and AV1 is slow: propose how to deal with that (longer timeout, async job with a job id and a status endpoint...). Also check that the FFmpeg in our container actually has those encoders. Don't write code yet.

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

---

## Exercise 5 - HLS streaming

> Exercise 5. Package the ladder from exercise 4 as [HLS / DASH] with FFmpeg: one playlist per
> rendition plus the master playlist (master.m3u8 / MPD), segments of [2-4] s. Add it to the ladder
> endpoint (an option) or as a new endpoint that reuses it, and serve the output folder from FastAPI
> with the right MIME types and CORS so a browser player can load it.

### What the agent built

1. `services/streaming.py`: one FFmpeg command with `-c copy` that writes `master.m3u8` and one
   playlist with its segments per rendition. It uses the ladder of exercise 4 without changing it.
2. `hls=true` in `POST /video/ladder`, and `stream_url` in the status of the job.
3. `GET /streams/{id}/{path}`, with the MIME type of each file, and CORS for the whole API.
4. `tests/test_streaming.py`: 7 tests.

### Decisions that the prompt left to us

- **HLS**, because it is the only one that iPhones play without a library.
- **Segments of 2 s,** the same as the GOP of the ladder, so every segment starts with a keyframe.
- **An option of the ladder endpoint** and not a new endpoint: the same upload gives both.
- **Videos without audio:** FFmpeg needs to know it before it starts, so the agent added
  `ffmpeg.has_audio()`.

### Bugs and wrong turns

- The first test expected `EXT-X-INDEPENDENT-SEGMENTS` in the master playlist. FFmpeg writes it in
  the playlist of each rendition, which is also valid, so the test was changed.
- In Docker one test failed: FFmpeg 7.1 writes the number of frames of a `.ts` file twice in CSV
  (`48\n\n48`). The host has FFmpeg 9.1 and did not show it. Now the test reads JSON.
- Removing the check that keeps the paths inside `hls/` did not make any test fail, because no file
  outside it had the right extension. The test now creates one and checks that it gets a 404.
- The agent thought the BBB job was slow, but its wait loop in Git Bash was not waiting: `sleep`
  returned at once. The job took 27.7 s.

### Verification

| Check | Result |
|---|---|
| All the tests in Docker | 250 passed, 99% coverage |
| New tests with FFmpeg 9.1 (host) and 7.1 (Docker) | 7 passed in both |
| Removing each part (detecting audio, 2 s, keyframe flag, folder check, MIME types, CORS, Range) | Each one makes a test fail |
| BBB with `hls=true` through the API | 27.7 s; 4 renditions of 10 segments of 2.000 s, plus 0.07 s at the end |
| hls.js 1.7.5 in Brave (headless), page on another port | Plays the 20 s (602 frames), and when it is told to, changes quality at the start of a segment: 720p, 1080p, 360p, 480p, 720p, 1080p |

**Known details:** in the master playlist the bitrate is about 5% higher than in the ladder, because
it includes the audio and the TS container. hls.js reports a hole of 21 ms at the start (the audio
starts a little before the video) and jumps over it. It is not an error that stops the video.

### The player and the GIF

The agent explained that the GIF needed a player first, and proposed two ways to record it: by
the agent, limiting the network of the browser, or by the student, with DevTools and ScreenToGif.

> sí, haz el reproductor y graba tú el gif

1. `app/static/player.html` at `GET /player?job={id}`: hls.js 1.7.5 from jsDelivr with `integrity`,
   the rendition that is playing, the measured speed, the buffer, a list of changes and a selector.
2. `scripts/record_player.py`: opens the player in headless Brave with the DevTools protocol,
   limits its network depending on the second of the video, and joins the frames into a GIF.
3. One more test: the page and the version of hls.js.

**Wrong turns while recording:**

| Try | What happened | Change |
|---|---|---|
| 20 s clip, 30 -> 1.5 -> 30 Mb/s, buffer of 10 s | It went down only at 0:18, and the clip ended before it went up | 30 s clip and a buffer of 4-6 s |
| 30 s clip, same network | Down at 0:14, but it never went up again | 15 Mb/s instead of 30 |
| 15 -> 1.5 -> 15 Mb/s | Still never up. The agent logged the estimate every second: it rose 0.2 Mb/s every 2 s, and 480p needs more than 3.3 | Only two phases, and the GIF ends at second 20. The algorithm of hls.js was not changed to make the GIF look better |
| First GIFs | 6-10 MB, and a scroll bar | 5 frames/s, 720 px wide, no scroll bar: 4.7 MB |

**Verification:**

| Check | Result |
|---|---|
| All the tests in Docker | 255 passed |
| Final recording | 720p at 0:00, 1080p at 0:06 (13 Mb/s measured), 360p at 0:14 after limiting the network at 0:08 |
| Choosing 360p by hand in the selector (Brave, headless) | 360p from the next segment, marked "chosen" |

**Not verified:** Safari and a real iPhone (we have none): the page has a branch for Safari, which
plays HLS by itself, but nobody has opened it. Nor going up again after a slow network in a longer
video.

---

## Exercise 6 - Frontend

> Exercise 6. Build a frontend for the monster API with HTML. It must: upload a video, choose
> between a single codec (exercise 2) or the ladder (exercise 4), show the progress of the job while
> it runs, and play the result (the converted file, or the HLS/DASH stream with the player from
> exercise 5). Style:"Codec Wars" arcade look]. Add it to compose.yaml so it starts with everything
> else.

### What the agent built

1. `frontend/`: `index.html`, `style.css` and `app.js` without a framework, `nginx.conf` and a
   `Dockerfile` with nginx 1.29.
2. A `frontend` service in `compose.yaml`, at port 8080. nginx passes `/api/` to the API.
3. `?embed=1` in the player of exercise 5, so the page can show it in an iframe.
4. `tests/test_frontend.py`: 6 tests that compare the page with the API (routes, form fields,
   codecs, bitrate limits) and check nginx and compose.
5. `scripts/frontend_demo.py`: uses the page in headless Brave and takes the screenshots.

### Decisions that the prompt left to us

- **nginx as a proxy** instead of opening the API to other origins: one address, no CORS.
- **The upload with `XMLHttpRequest`**, because `fetch` cannot report its progress.
- **The codec cards show real numbers** from exercise 3 (VMAF and time), not invented "power" bars.
- **The ladder always uses `hls=true`**, because the page has to play it.

### Bugs and wrong turns

- In the first screenshots the player did not fit in the iframe: its panel went below the video and
  was cut. The embedded player now puts them side by side at any width, with dark colours.
- The scan lines of the arcade look made the white player grey; they are lighter now.
- The demo script failed the first time because it declared the same JavaScript variable twice.
  It was a bug of the script, not of the page.
- The first version of a test looked for a route written with the wrong quotes.

### Verification

| Check | Result |
|---|---|
| All the tests in Docker | 261 passed |
| Changing the API (a route, a codec, the bitrate limit, a field) or nginx or compose | Each change makes a test of `test_frontend.py` fail |
| AV1 through the page (Brave, headless) | Progress shown, 3.0 MB in 10.7 s, plays at 1920x1080 |
| Ladder through the page | 4 renditions in 28.8 s; the embedded player plays 1080p |
| A text file | "K.O. - Cannot read video file" |
| H.265 | Brave on this computer plays it, so no message. Pretending that it cannot (`canPlayType` returns "") shows the message |

**Not verified:** Firefox and Safari, a phone, a video of 200 MiB, and a person using the page
(only the script did).

---

## Exercise 7 - AI pipeline

### 1. Automatic review of pull requests

> Set up a GitHub Actions workflow in this repository that runs an AI code review automatically on
> every Pull Request and posts it as a PR comment. The API key goes in GitHub Secrets, never in the
> code. Tell us exactly which secret to create and where. The reviewer should check the PR against
> P2/AI_CONTEXT.md.

**What the agent built:**

1. `.github/workflows/ai-review.yml` at the root of the repository (GitHub reads workflows only
   from there). Permissions: read the code, write comments on pull requests.
2. `scripts/ai_review.py`: takes the diff with `git diff base...head`, sends it with the rules to
   Claude Opus 5.5 (official `anthropic` SDK 2.24.0, streaming, effort `high`, server-side fallback
   if a safety classifier declines) and posts the answer as a comment.
3. `tests/test_ai_review.py`: 8 tests with a fake Claude client and a fake GitHub, so they cost
   nothing.

**Decisions that the prompt left to us:**

- **The rules come from the base branch**, not from the pull request: otherwise a pull request could
  relax them before being judged.
- **The pull request is data:** the model is told not to follow instructions written in it.
- **Without the secret the job does not fail**, it leaves a notice: pull requests from forks never
  get secrets.
- **A new comment on every push**, so the history of the reviews stays in the pull request.
- `anthropic` is installed only in the workflow, not added to `requirements.txt`: the API does not
  use it.

**Bugs and wrong turns:**

- One test passed even when the script read the rules from the pull request instead of from the
  base: in the test, the files on disk were still those of the base. Now the test checks out the
  pull request first, as GitHub Actions does.
- Docker Desktop was closed, so the agent started it. On the host 7 tests failed meanwhile: all of
  them need the FFmpeg container (504, VMAF, frame count), as in exercise 2.

**Verification:**

| Check | Result |
|---|---|
| `test_ai_review.py` on the host (with git) | 8 passed |
| All the tests in Docker | 267 passed, 2 skipped (the tests image has no git) |
| Removing each part (rules from the base, `...` diff, "do not follow instructions", cutting a long diff, refusal, missing secret, fallback) | Each one makes a test fail |
| `anthropic` 2.24.0 installed apart, checking the parameters of `beta.messages.stream` | All the ones the script uses exist |
| The workflow file | Valid YAML; trigger, permissions and steps as expected |
| `--dry-run` on the last commit of this repository | Prints the request; no API called |

**Not verified:** a real run on GitHub. It needs the secret, which only the students can create,
and a pull request. Nothing was sent to the Claude API from this computer.

### 2. Security check of the workflow

The students asked the agent to check four things:

> comprueba tres cosas: Que el workflow se dispare con pull_request y no con pull_request_target.
> [...] Que tenga permissions: pull-requests: write [...] y nada más que eso. Que la clave solo se
> lea con ${{ secrets.ANTHROPIC_API_KEY }} y no se imprima en ningún log. Comprueba también lo de
> fallbacks: "default". No te puedo confirmar que esa opción exista en la API de Anthropic, así que
> búscala en https://docs.claude.com. Si no existe, el agente se la ha inventado [...]

| Check | Result |
|---|---|
| `pull_request`, not `pull_request_target` | Yes |
| Permissions | `pull-requests: write` and also `contents: read`, which `actions/checkout` uses. Kept on purpose |
| The key only through `secrets`, never printed | Yes. But the agent found a hole: the workflow ran `ai_review.py` from the pull request, which could change it to send the key away |
| `fallbacks: "default"` | **It exists**, so it was not invented: the [server-side fallback](https://platform.claude.com/docs/en/build-with-claude/refusals-and-fallback/server-side-fallback) page documents it, and the type of the parameter in the SDK 2.24.0 is `Literal["default"]` or a list of models |

### 3. Closing the hole

> Yes, change the workflow so it runs ai_review.py from the target branch, with its test. But that
> alone doesn't close the risk: with pull_request, a PR from a branch in this repo can also edit
> ai-review.yml itself and read the secret from a new step. So also move the job to a GitHub
> Environment called ai-review with required reviewers, and tell me step by step how to create it
> and move the ANTHROPIC_API_KEY secret there (as an environment secret, not a repository secret).
> Keep contents: read. Add a short comment in the workflow explaining both protections.

The student saw a second hole that the agent had missed: protecting the script is not enough when
the pull request can change the workflow too.

1. The workflow takes `ai_review.py` from the target branch (`git show $BASE_SHA:...`) and runs that
   copy.
2. The job uses the environment `ai-review`. Its secret only reaches a run after a reviewer approves
   it, and a job without the environment gets no key at all.
3. Two tests: one reads the workflow (trigger, the two permissions, the environment, the key in one
   step only), and one runs the two lines of the workflow in a git repository where the pull request
   changes the script: the script of the target branch is the one that runs.

**Wrong turn:** on Windows, Python found `System32\bash.exe` (WSL) before Git's bash, and the test
failed. It now looks for Git's bash.

| Check | Result |
|---|---|
| `test_ai_review.py` on the host | 10 passed |
| All the tests in Docker | 267 passed, 4 skipped (the tests image has no git, bash or `.github`) |
| Running the script of the pull request, taking it from `HEAD`, removing the environment, `pull_request_target`, one more permission, the key in another step | Each one makes a test fail |
| The workflow file | Valid YAML; 5 steps, environment `ai-review` |

**Not verified:** a real run on GitHub: the environment and its secret must be created by a person
with admin rights in the repository.

### 4. The whole pipeline: issue #5 → pull request → AI review

> Exercise 7, the full pipeline. Our target branch is `P2`. [...] Step 1 - Create the issue: We
> reviewed and approved the issue below (the first draft was AI-assisted; we decided its content).
> Create it in marmorato/build-your-own-jpeg with exactly this title and body, without rewriting
> anything [...] Step 2 - Implement it: Create a branch from the latest `origin/P2` called
> `feature/issue-<number>`. Follow `P2/AI_CONTEXT.md` and its Definition of done. Reuse
> `services/jobs.py`, the upload checks and the VMAF code of `services/codec_wars.py` instead of
> copying. Cover every acceptance criterion with a test, including the error cases. Run the whole
> suite in Docker (`docker compose run --build --rm tests`) and on the host, and paste the real
> output. Small commits with clear messages. Do not touch `.github/` or `P2/scripts/ai_review.py`:
> the PR must not change the reviewer. Step 3 - Open the Pull Request [...] against `P2` [...]
> Do not merge it, do not approve anything, and do not enable auto-merge. Step 4 - Stop and report
> [...]

The issue is [#5](https://github.com/marmorato/build-your-own-jpeg/issues/5): `POST /video/vmaf`,
compare two videos with VMAF, PSNR and SSIM. It was published with `gh issue create --body-file`,
word for word.

**What the agent built** (branch `feature/issue-5`):

1. `services/quality.py`: `compare()` runs libvmaf once and returns VMAF (mean and worst frame),
   PSNR and SSIM (`feature=name=psnr|name=float_ssim`). `measure()` is the job of the endpoint.
2. `services/codec_wars.py` now calls `compare()`: the libvmaf command exists only once.
3. `app/main.py`: `POST /video/vmaf`. `start_job()` saves and probes several uploads (the old
   `start_transcode()` now calls it with one), so the size limit, the 413 and the 400 are the same
   code as in `/video/convert`. With two uploads the 400 says which field is wrong.
4. `tests/test_quality.py`: 18 tests, one or more for each acceptance criterion.

**Decisions that the issue did not cover:**

- `psnr` and `ssim` are of the luma (Y) only. libvmaf also gives PSNR of the colour planes.
- Identical videos give `psnr` 60: it is libvmaf's ceiling for 8-bit, not infinity.
- The result file is `quality.json`; libvmaf's frame-by-frame log (`vmaf.json`) stays in the folder
  of the job, as in Codec Wars, but is not part of the result.
- A reference without frame rate, or two videos without duration and without `seconds`, make the
  job end in error (not a 400), as Codec Wars does with an unknown frame rate.
- The frame rate is ffprobe's `avg_frame_rate`, as everywhere in the project. In a video with
  missing frames it is the average (a test clip with 51 frames in 3 s gives 17 fps).

**Bugs and wrong turns:**

- **The real video found a bug that the generated clips did not.** With Big Buck Bunny and its
  720p rung the job failed: `VMAF compared 604 frames instead of 602`. Our clip has a gap before its
  last frame, and `fps=` filled it up to the last timestamp it had seen, after `-t`. Fix:
  `trim=duration=` after `fps=`. A new test reproduces it with `testsrc` and 21 frames removed; it
  fails without the fix (`29 frames instead of 17`).
- Three tests were wrong at first, not the code: the agent expected `vmaf_min` >= 99 for a video
  against itself (it is 97.43: libvmaf gives the first frame no motion score; the issue only asks
  `vmaf` >= 99), a folder that does not exist after a 422, and a wrong list index.
- The first version of the 413 test was convoluted; it was rewritten.

**Verification:**

| Check | Result |
|---|---|
| Codec Wars `vmaf()` on the same 3 encoded files, before and after (twice: after the move and after `trim`) | Identical: VP9 99.84 / 95.18, H.265 99.17 / 87.46, AV1 99.56 / 89.07, 30 frames |
| A clip against itself | `vmaf` 99.89, `ssim` 1.0, `psnr` 60 |
| H.264 at 100 kb/s and at 3000 kb/s (testsrc2, 640x360) | `vmaf` 63.47 and 99.87 |
| 640x360 for 1 s against 1280x720 for 2 s | `scaled: true`, 24 frames, `vmaf` 85.72 |
| 30 fps against a 24 fps reference | 24 frames, `vmaf` 83.24 (paired one to one, by hand: 73.83 and 30 frames) |
| `curl` with BBB (20 s, 1080p) and its 720p rung, API in Docker | `vmaf` 94.63, 602 frames, 15 s |
| `curl` with `README.md` as `reference`, and without `distorted` | 400 `reference: Cannot read video file`, and 422 |
| Removing each part (scaling, `-t` of the reference, shortest instead of longest, `scaled`, luma PSNR, frame check, `seconds`, the field name, deleting the uploads twice, `trim`) | Each one makes a test fail |
| `test_quality.py` and `test_codec_wars.py` on the host | 23 passed |
| All the tests on the host | 284 passed, 5 skipped (they need the FFmpeg container) |
| All the tests in Docker | 285 passed, 4 skipped; 99% coverage, `quality.py` and `main.py` 100% |

**Not verified:** a file of more than 200 MiB was never uploaded: the test lowers the limit to
4 bytes, as the test of `/video/convert` does. The AI review itself only
runs after a person approves the `ai-review` environment.
