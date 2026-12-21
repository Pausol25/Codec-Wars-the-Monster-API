# P2 - Codec Wars & the Monster API

An API that converts, compares and streams video. It is made with Python (FastAPI) and FFmpeg, and
it continues our S2 project, which is in [`../P1/`](../P1/).

| Exercise | What to look at |
|---|---|
| [1. Level up your agent](#1-level-up-your-agent) | [Agent setup](AI_CONTEXT.md) and [log](AGENT_LOG.md) |
| [2. Codec converter](#2-codec-converter) | `POST /video/convert` |
| [3. Codec Wars](#3-codec-wars) | [Table, chart](results/) and analysis |

## How to run it

With Docker open, from this folder:

```bash
docker compose up --build               # then open http://127.0.0.1:8000/docs
docker compose run --build --rm tests   # 222 tests, 99% coverage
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

- **Against H.265:** AV1 scored 2 points more with a file 21% smaller.
- **Against VP9:** VP9 made a file 8% smaller, but lost 2 points and took almost 6 times longer.
- **Against VP8:** AV1 won in everything.

AV1 has a reputation for being slow, but not here. We compared encoders and presets, not only
formats: SVT-AV1 with preset 8 is made to be fast. With a slower preset the result could change.

The cost of AV1 is in the playback, which we did not measure: old phones and TVs cannot decode it in
hardware, so they use more battery or cannot play it.

So we would use AV1 for videos with many views or for slow connections. If the video has to work on
any device, we would add an H.264 version too. For a video with few views, the saving is too small
and compatibility matters more.

This is only one animated clip at one bitrate. Real video could give a different order.
