# Exercise 8 - Refactoring: before and after

The code was measured at three points, with the same commands each time (cloc, pytest with coverage
in Docker, radon cc, radon mi). The raw output is in:

| State | Commit | Raw output |
|---|---|---|
| Before | `before-refactor` (`92661b8`) | [refactor_before.txt](refactor_before.txt) |
| After the refactor, before deleting unused code | `ebe6100` | [refactor_after_without_deletions.txt](refactor_after_without_deletions.txt) |
| After deleting unused code | `e1dbdc5` | [refactor_after.txt](refactor_after.txt) |

The middle measurement is there so that the deletions do not inflate the refactor: the column
"Refactor" is what changed between the first two points, and "Deletions" what changed between the
last two.

## Summary

| Metric | Before | Refactor | After refactor | Deletions | After all |
|---|---|---|---|---|---|
| Code lines, `app` + `services`, Python (cloc) | 1359 | -16 | 1343 | -16 | 1327 |
| Code lines, `app` + `services`, all (cloc, with `player.html`) | 1507 | -16 | 1491 | -16 | 1475 |
| Python files in `app` + `services` | 20 | 0 | 20 | -1 | 19 |
| Code lines in `tests` (cloc) | 1926 | +51 | 1977 | -51 | 1926 |
| Tests passed (4 skipped every time) | 267 | +13 | 280 | -9 | 271 |
| Statements measured by coverage | 1031 | +13 | 1044 | -16 | 1028 |
| Coverage | 99% (13 lines missed) | | 100% | | 100% |
| Blocks analysed by radon | 157 | +15 | 172 | -5 | 167 |
| Average cyclomatic complexity | A (2.24) | | A (2.09) | | A (2.10) |
| Blocks graded C | 2 | -2 | 0 | 0 | 0 |
| Blocks graded B | 11 | -1 | 10 | 0 | 10 |
| Highest complexity | C (14) | | B (7) | | B (7) |

### What the deletions were

| Deleted | Code lines | Tests |
|---|---|---|
| `services/dwt.py` (S1 Haar DWT; no endpoint used it) | 14 | the 9 tests of `tests/test_dwt.py` (47 code lines) |
| `MiniJPEG.load_image` (opened a file path; the API passes Pillow images) | 2 | none: its 2 tests checked `to_grayscale` through it, so they now call `to_grayscale` directly (4 lines shorter) |
| `PyWavelets` in `requirements.txt` | | only `dwt.py` used it |

So of the 32 Python code lines that `app` and `services` lost, 16 come from the refactor and 16 from
deleting unused code. All 9 tests that disappeared are DWT tests.

### Why the refactor alone saves only 16 lines

Removing duplicated code took out more than 16 lines (for example, the five MP4 responses of
`main.py`: 22 lines in, 35 out). But splitting the most complex functions added new function
headers, docstrings and returns. The goal of the splits was smaller functions, not fewer lines.

## The functions that radon flagged

| Function | Before | After | How |
|---|---|---|---|
| `ffmpeg.run_job` | C (14) | A (3) | `_publish`, `_wait`, `_read_result`, `_check` |
| `ffmpeg.video_gop` | C (13) | A (3) | `_gop_records` (shape of the report), `_gop_frame` (one frame) |
| `ffmpeg.multitrack_video` | B (10) | A (1) | `_multitrack_sources` B (7), `_mp3_rate` A (4) |
| `codec_wars.benchmark` | B (9) | A (5) | `encode_rounds`, `codec_result` |
| `battle.compress_to_target` | B (6) | A (4) | a `CODECS` table instead of if/else |

No new function is above B (7). The B functions that remain outside these splits
(`Ladder.generate`, `ZigZag._zigzag_order`, `choose_rungs`, `transcode.encode`,
`transcode.encoded_seconds`) were not touched.

## Duplication removed

- `main.py`: the five MP4 endpoints shared one `responses` dict and one `mp4_response()`; image and
  video uploads share one size check, `read_limited()`.
- `ffmpeg.py`: five functions built the same ffprobe arguments by hand and four parsed the JSON with
  the same `try`: now `_probe()` and `_probe_json()`. The still-image check (`image2`, `*_pipe`) was
  written three times: now `_is_still_image()`.
- `battle.py`: the `jpg`/`jp2` choice was written twice.
- Imports of `main.py` and `metrics.py` grouped at the top.

## Maintainability index

Every file was grade A before and is still A. The numbers moved little, and two went down:

| File | Before | After all |
|---|---|---|
| `services/ffmpeg.py` | 38.10 | 37.51 |
| `services/codec_wars.py` | 63.31 | 62.31 |
| `app/main.py` | 50.44 | 51.90 |
| `services/battle.py` | 62.48 | 66.94 |
| `services/mini_jpeg.py` | 63.72 | 64.41 |

radon computes the index per file, from the size (Halstead volume), the total complexity of the
file and its lines. Splitting one function into four in the same file does not lower the total
complexity of the file, and the new names add volume. So the index does not show the benefit of
the splits; the per-function complexity above does.

## How the API was kept the same

- No endpoint, parameter, status code or message was changed on purpose.
- The OpenAPI schema (`app.openapi()`) is identical before and after: same routes, parameters,
  response models and documented responses.
- A new test checks the exact text of both 413 messages, which the tests did not check before
  (they only looked for "too large").
- The whole suite ran in Docker, with the FFmpeg worker and VMAF, after each of the 13 commits.
