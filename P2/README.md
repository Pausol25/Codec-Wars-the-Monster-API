# P2 - Codec Wars & the Monster API

An API that converts, compares and streams video. It is made with Python (FastAPI) and FFmpeg, and
it continues our S2 project, which is in [`../P1/`](../P1/).

| Exercise | What to look at |
|---|---|
| [1. Level up your agent](#1-level-up-your-agent) | [Agent setup](AI_CONTEXT.md) and [log](AGENT_LOG.md) |
| [2. Codec converter](#2-codec-converter) | `POST /video/convert` |
| [3. Codec Wars](#3-codec-wars) | [Table, chart](results/) and analysis |
| [4. Encoding ladder](#4-encoding-ladder) | `POST /video/ladder` and its justification |
| [5. HLS streaming](#5-hls-streaming) | `hls=true` in `POST /video/ladder`, `/player` and [GIF](screenshots/ex5_quality_switching.gif) |
| [6. Frontend](#6-frontend) | http://127.0.0.1:8080 and [screenshots](#6-frontend) |
| [7. AI pipeline](#7-ai-pipeline) | [Workflow](../.github/workflows/ai-review.yml) that reviews every pull request, and [issue #5](https://github.com/marmorato/build-your-own-jpeg/issues/5) → `POST /video/vmaf` |

## How to run it

With Docker open, from this folder:

```bash
docker compose up --build               # web: http://127.0.0.1:8080, API: http://127.0.0.1:8000/docs
docker compose run --build --rm tests   # 285 tests, 99% coverage
```

On Windows use `127.0.0.1`, because `localhost` gets stuck with big files.

The videos are not in GitHub. To download the Big Buck Bunny clips: `python scripts/get_bbb.py`
(needs FFmpeg).

---

## 1. Level up your agent

We improved the setup of S2 in three ways:

- **Better context:** [AI_CONTEXT.md](AI_CONTEXT.md) now has the limits of the project, its rules and
  when a task is finished.
- **It loads by itself:** [CLAUDE.md](CLAUDE.md) and [AGENTS.md](AGENTS.md) lead the agent to it.
- **Reusable commands:** `/new-endpoint`, `/review` and `/log-task`, in
  [.claude/commands/](.claude/commands/).

**First task:** prepare the program that runs FFmpeg for long videos. Before, a long job blocked all
the others. Now two can run at once:

| While a 10 s job is running | A short job takes |
|---|---|
| S2 | 9.2 s |
| P2 | **0.3 s** |

The log of the task, with its mistakes, is in [AGENT_LOG.md](AGENT_LOG.md).

---

## 2. Codec converter

Converts any video to VP8, VP9, H.265 or AV1. It can take minutes, so it works in the background:

1. `POST /video/convert` receives the video, the codec and the bitrate, and returns an `id`.
2. `GET /jobs/{id}` shows the progress.
3. `GET /jobs/{id}/result` returns the converted video.

The four results open in the browser:

![The four codecs in the browser](screenshots/ex2_browser_playback.jpg)

**What the agent did:** the endpoint, the job queue and the tests. When it checked its own work, it
found and fixed these problems:

| Problem | Solution |
|---|---|
| VP9 ignored the bitrate: 1650 kb/s instead of 1000 | Encode in two passes: 1008 kb/s |
| H.265 and AV1 repeated 3 frames | Tell FFmpeg not to fill gaps (`-fps_mode vfr`) |
| Two tests passed even without the fixes | Write them again |

**What we had to fix:** nothing else. We converted a clip to the four codecs and played the results:
picture and sound were fine.

Code: [services/transcode.py](services/transcode.py) (one class per codec) and
[services/jobs.py](services/jobs.py) (the queue).

---

## 3. Codec Wars

The first 20 s of Big Buck Bunny, 1080p, with a target of 1000 kb/s:

| Codec | Encoder | Preset | Real bitrate | Time | Size | VMAF |
|---|---|---|---|---|---|---|
| VP8 | libvpx | good, cpu-used 4 | 1080 kb/s | 29.89 s | 2.70 MB | 72.00 |
| VP9 | libvpx-vp9 | good, cpu-used 4 | 927 kb/s | 62.23 s | 2.32 MB | 89.61 |
| H.265 | libx265 | medium | 1279 kb/s | 16.83 s | 3.20 MB | 89.39 |
| AV1 | libsvtav1 | 8 | 1012 kb/s | 10.87 s | 2.53 MB | 91.49 |

![Quality against encoding time](results/codec_wars.png)

**How we measured it**

- Time is the mean of 3 runs on an Intel Core i5-8400. VP8 and VP9 use two passes, and both count.
- Before VMAF, both videos get the same resolution, frame rate and pixel format.
- Our FFmpeg image did not have `libvmaf`, so we changed it in [ffmpeg/Dockerfile](ffmpeg/Dockerfile)
  to one that does: `mwader/static-ffmpeg:9.1-1`.
- The target bitrate is the same, but the encoders do not hit it exactly.

To repeat it, with the API running: `python scripts/codec_wars.py` and then
`python scripts/plot_codec_wars.py` (needs matplotlib).

### When is AV1 worth it?

In our test, almost always. AV1 had the best quality, was the fastest and made the second smallest
file.

AV1 is known for being slow, but not with SVT-AV1 and a low preset, because SVT-AV1 with a preset of 8 is meant to be quick - the results would differ with lower preset levels.

AV1's issue is not about encoding - playback was not part of our evaluation and that would require another study - older phones and TVs cannot hardware decode AV1 which affects battery usage, performance, etc.

So, we would use AV1 if the video has lots of views or poor Internet speeds. If we want to be compatible with everything, we would make a H.264 version.

---

## 4. Encoding ladder

`POST /video/ladder` encodes a video in several sizes, so that a player can change between them
(exercise 5). It works like the converter: it returns an `id`, and the result of the job is the list
of renditions. Each one can be downloaded from `GET /jobs/{id}/files/{name}`.

The result with our 20 s clip of Big Buck Bunny (`media/bbb_20s.mp4`):

| Rendition | Resolution | Target bitrate | Real bitrate | Size | VMAF |
|---|---|---|---|---|---|
| 1080p | 1920x1080 | 5000 kb/s | 5550 kb/s | 14.27 MB | 97.8 |
| 720p | 1280x720 | 2800 kb/s | 3096 kb/s | 8.11 MB | 94.5 |
| 480p | 854x480 | 1400 kb/s | 1559 kb/s | 4.26 MB | 88.0 |
| 360p | 640x360 | 800 kb/s | 891 kb/s | 2.58 MB | 78.9 |

VMAF is measured at 1080p, as if every rendition was watched on a full screen.

The biggest and the smallest rendition in the browser ([list returned by the
API](screenshots/ex4_ladder_json.png)):

![1080p and 360p in the browser](screenshots/ex4_browser_playback.jpg)

### Why this ladder?

- **Resolutions:** they are the usual sizes of screens and players, from a TV to a phone.
- **Bitrates:** each step needs about half of the one above (between 1.75 and 2 times less). If the
  steps were closer, changing would hardly help a slow network. If they were further apart, the
  change would be too visible.
- **Quality:** VMAF goes down little by little, from 97.8 to 78.9, so every step is useful.
- **H.264:** it is not the best codec of exercise 3, but it is the one that plays everywhere.

The bitrates are fixed for any video. For an easy one they can be too high: here the 1080p rendition
is bigger than the original, which only has 1900 kb/s.

### Rules

- **Never bigger than the original:** a 720p video gives 720p, 480p and 360p.
- **Same aspect ratio,** also in vertical and cinema videos.
- **One keyframe every 2 s,** at the same moments in all the renditions and none at scene cuts.
  Exercise 5 needs it to cut them into equal segments.

**Reuse:** the ladder uses composition. A ladder is not a type of encoder, it is a list of sizes that
uses one, so it receives the encoder and calls the same function as the converter. There is no copied
FFmpeg command. Code: [services/ladder.py](services/ladder.py).

---

## 5. HLS streaming

`POST /video/ladder` has a new option, `hls=true`. It makes the same ladder as exercise 4 and then
cuts every rendition into segments of 2 s. The status of the job gives the `stream_url` to open in a
player: `/streams/{id}/master.m3u8`.

```text
hls/
├── master.m3u8          the list of renditions, with resolution, bitrate and codecs
├── 1080p/
│   ├── index.m3u8       the list of segments of this rendition
│   ├── segment_000.ts   2 s of video and audio
│   └── ...
├── 720p/ ...
```

FastAPI serves this folder at `/streams/{id}/` with the type that players expect for each file
(`application/vnd.apple.mpegurl` for the playlists and `video/mp2t` for the segments) and with CORS,
so a player on another website can read it.

With our 20 s clip of Big Buck Bunny the job took 27.7 s, and each rendition has 10 segments of
exactly 2 s (plus 0.07 s at the end).

### Decisions

- **HLS and not DASH:** Safari on iPhone plays HLS by itself, and the other browsers with
  [hls.js](https://github.com/video-dev/hls.js). DASH does not work on iPhone.
- **Segments of 2 s:** one segment is one GOP of the ladder, so all of them start with a keyframe at
  the same moment in every rendition. The player can change quality at any segment, and with short
  segments it reacts sooner. The cost is more requests.
- **Nothing is encoded again:** FFmpeg only copies the renditions into segments (`-c copy`), which
  takes about one second.
- **CORS for any website, only to read:** the API has no logins or cookies that another site could
  use.
- **Only files inside the `hls` folder:** a path like `../input` gets a 404.

Code: [services/streaming.py](services/streaming.py).

### The player

Open `http://127.0.0.1:8000/player?job={id}`. It uses hls.js and shows the rendition that is playing,
the speed that the player measures and every change of quality. The quality can be `Auto` or chosen
by hand. Code: [app/static/player.html](app/static/player.html).

In this GIF nobody touches the player. The browser limits its own network to 15 Mb/s and, at second
8 of the video, to 1.5 Mb/s (the box at the top right):

![The player changes from 720p to 1080p, and then to 360p when the network gets slow](screenshots/ex5_quality_switching.gif)

1. **0:00, 720p:** at the start the player does not know the speed yet.
2. **0:06, 1080p:** it has measured about 13 Mb/s, enough for the best rendition.
3. **0:14, 360p:** with 1.5 Mb/s it goes down to the only rendition that fits. It takes 6 s
   because it still had video in the buffer, and that is why the video never stops.

The player keeps only 4-6 s of buffer, so that the change shows up in a short clip (hls.js keeps
30 s by default).

When the network got fast again, hls.js took too long to go up: its estimate rose only 0.2 Mb/s
every 2 s, because the segments of 360p are small and download very fast. So the GIF ends at
second 20.

It was recorded with [scripts/record_player.py](scripts/record_player.py), which opens the player
in Brave without a window and changes the network.

---

## 6. Frontend

A web page in the "Codec Wars" arcade style, at **http://127.0.0.1:8080**. It starts with
`docker compose up`, in its own container (nginx).

1. **Insert video:** choose or drop a video, up to 200 MiB.
2. **Choose your fighter:** one of the four codecs of exercise 2, with its bitrate, or the ladder of
   exercise 4. Each card shows the result of the codec in exercise 3.
3. **Fight:** a bar shows the upload and then the progress of the job, with the step it is in
   (for the ladder, like `720p (2/4): encoding`) and the time.
4. **You win:** the converted video plays in the page. For the ladder, the HLS player of exercise 5
   plays the stream, and there is a table with the renditions to download. If something fails, the
   page says "K.O." and the reason that the API gave.

| Choose | Progress |
|---|---|
| ![Video and codec chosen](screenshots/ex6_setup.png) | ![AV1 encoding at 41%](screenshots/ex6_progress.png) |
| **Result: AV1** | **Result: ladder** |
| ![The AV1 video playing](screenshots/ex6_result_av1.png) | ![The HLS player and the renditions](screenshots/ex6_result_ladder.png) |

### Decisions

- **nginx in front of the API:** the page calls `/api/...` and nginx passes it to the API. The
  browser sees only one address, so the upload needs no CORS and the page does not need to know the
  API's port.
- **No framework:** HTML, CSS and JavaScript in three files: [index.html](frontend/index.html),
  [style.css](frontend/style.css) and [app.js](frontend/app.js).
- **The player of exercise 5 is reused** inside the page (`/player?embed=1`), not copied.
- **H.265:** many browsers cannot play it. The page asks the browser first and, if it cannot, says so
  and offers the download.

Screenshots made with [scripts/frontend_demo.py](scripts/frontend_demo.py), which uses the page in
Brave like a person: AV1, the ladder, a file that is not a video, and H.265.

---

## 7. AI pipeline

### Automatic review of every pull request

[`.github/workflows/ai-review.yml`](../.github/workflows/ai-review.yml) runs on every pull request
(when it is opened and on every new push). Claude (`claude-opus-5-5`) reads the diff and the rules of
[AI_CONTEXT.md](AI_CONTEXT.md), and posts a comment with:

- **Summary** of the change.
- **Problems**, each with its file and line, how serious it is, and the rule it breaks.
- **Definition of done**, item by item: ✅, ❌ or ❓.
- **Verdict:** ready to merge, merge after fixes, or do not merge. It is only advice: we decide.

Details:

- The rules are read from the **base branch**, so a pull request cannot change the rules it is
  judged by. The pull request is given to the model as data, with the instruction not to follow
  what is written inside it.
- The API key is the secret `ANTHROPIC_API_KEY` of the GitHub environment `ai-review`, never in the
  code. Without it (or in a pull request from a fork, which gets no secrets) the review is skipped
  with a notice.
- **Protecting the key.** A pull request from a branch of this repository gets secrets, and its code
  runs in the workflow. So the review script is taken from the target branch, not from the pull
  request; and, because a pull request could also change the workflow itself, the key lives in the
  `ai-review` environment, which waits for a reviewer to approve each run before giving it the key.
- The workflow is in `.github/` at the root of the repository, not in `P2/`, because GitHub only
  reads workflows from there. The script is [scripts/ai_review.py](scripts/ai_review.py).

To see what it would send, without calling any API: `python scripts/ai_review.py --dry-run BASE HEAD`
(from the root of the repository).

### The whole pipeline: issue → pull request → AI review

We wrote [issue #5](https://github.com/marmorato/build-your-own-jpeg/issues/5) (a new endpoint).
The agent implemented it in the branch `feature/issue-5` and opened a pull request against `P2`;
the workflow above reviews it, and we decide whether to merge.

### `POST /video/vmaf`: compare two videos

Gives VMAF, PSNR and SSIM of a `distorted` video against a `reference`, for example a rung of the
ladder against the original. Like `/video/convert`, it is a job: it answers `202` at once.

```bash
curl -F reference=@media/bbb_20s.mp4 -F distorted=@720p.mp4 http://127.0.0.1:8000/video/vmaf
curl http://127.0.0.1:8000/jobs/{id}           # progress
curl http://127.0.0.1:8000/jobs/{id}/result    # the result
```

With `720p.mp4` taken from the ladder of exercise 4 (`GET /jobs/{id}/files/720p.mp4`), the result
was (15 s in Docker):

```json
{"vmaf": 94.63, "vmaf_min": 78.19, "psnr": 45.11, "ssim": 0.9986, "frames": 602,
 "reference": {"width": 1920, "height": 1080, "fps": 30.0},
 "distorted": {"width": 1280, "height": 720, "fps": 30.0},
 "scaled": true, "model": "vmaf_v0.6.1"}
```

- `vmaf` is the mean over the frames and `vmaf_min` the worst frame. `psnr` and `ssim` are of the
  luma (brightness).
- A smaller `distorted` is scaled up to the size of the reference (bicubic), and `scaled` is true.
- Both are compared at the frame rate of the reference, up to the end of the shorter one. The
  optional `seconds` (1-60) compares only the start.
- Codec Wars measures with the same function ([services/quality.py](services/quality.py)).
