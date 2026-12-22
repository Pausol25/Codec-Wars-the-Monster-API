# AI prompt log

Every prompt used with AI in this practice, per exercise.

## Exercise 1 - FastAPI `/health` + Docker

**Tool:** Claude Code (Claude Opus 5.5)

**Prompt:**
> We're doing exercise 1 of our practice. We need to create an API with FastAPI that has a GET /health endpoint that returns {"status": "ok"}, and then run it inside a Docker container. Can you help us create the main.py, the requirements.txt and the Dockerfile? We're using Python 3.12. Please add comments so we understand what each part does, and tell us the commands to build and run the container so we can see /docs in the browser.

**What the AI produced:**
- `app/main.py`: FastAPI app with `GET /health` returning `{"status": "ok"}`.
- `requirements.txt`: `fastapi[standard]` pinned (includes Uvicorn and the `fastapi` CLI).
- `Dockerfile`: `python:3.12-slim`, dependencies installed before the code is copied (layer cache), `CMD ["fastapi", "run", ...]` on port 8000.
- `.dockerignore` and the build/run commands.
- Follow-up prompt: *"Move it to the S1 repo: use a `practice1` branch and put the API in `app/main.py`, then rebuild to check it still works."* -> files moved into this repo, Dockerfile updated to `COPY app/` and `fastapi run app/main.py`, `.dockerignore` extended so the S1 files are not sent to the build.

**What we changed by hand:**
- Installed Docker Desktop and enabled Virtual Machine Platform / WSL so Docker could run; nothing changed in the code.

**How it was verified:**
- Tested locally with FastAPI's `TestClient`: `GET /health` -> `200 {"status": "ok"}`, `GET /docs` -> `200`.
- `docker build` + `docker run`, opened http://localhost:8000/docs served from the container, used "Try it out" on `/health` -> `200 {"status": "ok"}`.
- After the move to `app/main.py`: rebuilt the image, ran it, `GET /health` -> `200 {"status": "ok"}`, `GET /docs` -> `200`.
- Screenshot: [`screenshots/ex1.png`](screenshots/ex1.png).

## Exercise 2 - FFmpeg in its own Docker container

**Tool:** Claude Code (Claude Opus 5.5)

**Prompt:**
> Now exercise 2. We need a separate Docker container whose only job is running FFmpeg. It can use the official image or our own Dockerfile. Can you create an ffmpeg/Dockerfile for it? Please keep it small and add comments explaining each line. The idea is that we can run something like "docker run <image> -version" and it prints the FFmpeg version. Also tell us the commands to build and test it.

**What the AI produced:**
- `ffmpeg/Dockerfile`: `alpine:3.22` base, `apk add --no-cache ffmpeg`, `WORKDIR /data`, `ENTRYPOINT ["ffmpeg"]` so the container acts as the `ffmpeg` command, and `CMD ["-version"]` as the default arguments.
- The build/run commands.

**How it was verified:**
- `docker build -t ffmpeg-p1 ffmpeg` -> built successfully (52.3 MB compressed image).
- `docker run --rm ffmpeg-p1 -version` -> `ffmpeg version 6.1.2`.
- `docker run --rm ffmpeg-p1` (no arguments) -> also prints the version, through the default `CMD`.
- Screenshot: [`screenshots/ex2_ffmpeg_version.png`](screenshots/ex2_ffmpeg_version.png).
- `docker run --rm ffmpeg-p1 -hide_banner -encoders | findstr /i "jpeg"` -> the JPEG-related encoders are available (`mjpeg`, `jpeg2000`, `jpegls`, `ljpeg`, `libjxl`, ...). Screenshot: [`screenshots/ex2_encoders.png`](screenshots/ex2_encoders.png).

## Exercise 3 - S1 code split into `app/`, `services/` and `tests/`

**Tool:** Claude Code (Claude Opus 5.5)

**Prompt 1 (proposal only):**
> Now exercise 3. We need to move our S1 code (first_seminar.py and the tests) into a clean structure inside P1: app/ for the API, services/ for our classes, and tests/ for the tests. It shouldn't be one big file copied over, but split into modules that make sense. Before moving anything, can you look at our S1 code and propose a folder structure? Tell us which file each class or function would go into and why. Don't change anything yet, we want to review it first.

**Prompt 2 (our decisions on the proposal):**
> For 1, we prefer to move the files with git mv instead of copying them, so the code isn't duplicated. We'll create a tag s1-final first so the S1 version stays saved. For 2, OK, leave the plot out, but keep the function that calculates the subbands in services/ and leave only the matplotlib part out. For 3, agreed, the menu stays out.

**What the AI produced:**
- `services/`: one module per step. `color.py` (`ColorTranslator`, RGB<->YUV), `dct.py` (`EncoderDecoder`, DCT + quantization), `zigzag.py` (`ZigZag`), `rle.py` (`RLE`), `mini_jpeg.py` (`MiniJPEG`, uses the three previous steps), `dwt.py` (`DWT`), `ffmpeg.py` (`resize`, the only code that calls ffmpeg), `metrics.py` (`psnr_value`, moved from the S1 menu).
- `ColorTranslator` was split because it mixed color conversion, FFmpeg resizing and zigzag; RLE was taken out of `EncoderDecoder`. Class and method names were kept from S1.
- `DWT.show_subbands` (matplotlib plot) removed; new `DWT.subbands(image)` returns the four bands (LL, LH, HL, HH), and `encode` uses it.
- `tests/`: the S1 tests split one file per module, plus `test_api.py` for `/health`. `pytest.ini` moved into P1.
- `first_seminar.py`, the S1 tests and `pytest.ini` were moved with `git mv`; the S1 menu `main.py` stays at the repo root.

**How it was verified:**
- `pytest` from `P1/` -> 61 passed, 2 skipped (the two real-FFmpeg resize tests skip when ffmpeg is not installed on the host). Screenshot: [`screenshots/ex3_pytest.png`](screenshots/ex3_pytest.png).
- Final folder structure (`tree /f`, without `__pycache__`): [`screenshots/ex3_structure.png`](screenshots/ex3_structure.png).

## Exercise 4 - API endpoints using `services/`

**Tool:** Claude Code (Claude Opus 5.5)

**Prompt:**
> Now exercise 4. We need to add four endpoints to the API, using the code we already have in services/ (we don't want the logic inside the routes): 1. POST /color/rgb-to-yuv → receives JSON with r, g, b (0-255) and returns JSON with y, u, v. 2. POST /image/resize → we upload an image with the new width and height, and it returns the resized image. 3. POST /image/chroma → we upload an image and choose 4:4:4, 4:2:2 or 4:2:0, and it returns the image with that chroma subsampling applied. 4. POST /jpeg/encode → we upload an image and a quality value, it runs our mini-JPEG and returns the size and the PSNR. Please add a short description to each endpoint so it looks clear in /docs, and validate the inputs (for example r, g, b between 0 and 255). Also update the Dockerfile and requirements.txt so it works inside the container, since now it needs services/ and libraries like numpy and pillow. Tell us how to test each one in /docs.

**Decision asked by the AI:** the API container has no FFmpeg (it lives in the separate container from exercise 2). Options: Python libraries, FFmpeg inside the API image, or calling the FFmpeg container. **We chose Python libraries** (Pillow for resize, numpy for chroma); the FFmpeg container stays for a later exercise.

**What the AI produced:**
- `app/main.py`: the four routes, which only read the inputs, call `services/` and build the response. `app/schemas.py`: Pydantic models (`RGB` with `r`, `g`, `b` limited to 0-255, `YUV`, `ChromaMode` dropdown, `JPEGResult`).
- `services/images.py` (new): open uploaded bytes as an image (400 error if it is not one), save as PNG, convert to RGB with transparent pixels as white, bicubic resize.
- `services/chroma.py` (new): `ChromaSubsampler` converts to YUV with the existing `ColorTranslator`, averages U and V over 1x2 (4:2:2) or 2x2 (4:2:0) pixel groups, and converts back to RGB.
- `services/mini_jpeg.py`: new `to_grayscale(image)` (taken out of `load_image`) and `evaluate(image, quality)` (encode + decode, returns RLE pairs, MSE and PSNR, like S1 exercise 8).
- Validation: out-of-range values, a wrong mode or a missing field -> 422; a file that is not an image -> 400; resize limited to 8000 px per side; an infinite PSNR (identical image) is returned as `null`, since JSON has no infinity.
- `requirements.txt`: numpy, scipy, pillow, PyWavelets added, same versions as the local venv. `Dockerfile`: also copies `services/`.

**What the AI fixed during testing:**
- Two chroma tests were too strict: with full-range random colours, clipping to 0-255 moves U/V slightly. Replaced with exact tests of the averaging step and a mid-range colour test.
- The chroma route dropped transparency to the hidden pixel colour (often black); changed to composite on white, like Mini-JPEG.

**How it was verified:**
- `pytest` -> 109 passed, 2 skipped (new tests for `images`, `chroma`, `MiniJPEG.evaluate` and every endpoint, including invalid inputs).
- Built and ran the Docker image and called each endpoint with `curl` and `images/original.png`: `/color/rgb-to-yuv` red -> `y=76.245`, `r=300` -> 422; `/image/resize` -> 200x100 PNG; `/image/chroma` 4:2:0 and 4:2:2 -> PNG of the same size; `/jpeg/encode` quality 50 -> 107,690 RLE pairs and PSNR 37.31 dB, the same values as the S1 README (exercise 8).
- `/docs`, `POST /color/rgb-to-yuv` with `{"r": 255, "g": 0, "b": 0}` -> 200, `y=76.245, u=-37.518, v=156.825`. Screenshots: [`screenshots/ex4_rgb_to_yuv_request.png`](screenshots/ex4_rgb_to_yuv_request.png), [`screenshots/ex4_rgb_to_yuv_response.png`](screenshots/ex4_rgb_to_yuv_response.png).
- `/docs`, `POST /image/resize` with `original.png`, `width=200`, `height=100` -> 200, `image/png` shown in the response. Screenshots: [`screenshots/ex4_resize_request.png`](screenshots/ex4_resize_request.png), [`screenshots/ex4_resize_response.png`](screenshots/ex4_resize_response.png).
- `/docs`, `POST /image/chroma` with `original.png` -> 200, `image/png` of the same size. Screenshots: [`screenshots/ex4_chroma_444.png`](screenshots/ex4_chroma_444.png) (mode 4:4:4), [`screenshots/ex4_chroma_420.png`](screenshots/ex4_chroma_420.png) (mode 4:2:0).
- `/docs`, `POST /jpeg/encode` with `original.png`, `quality=50` -> 200, 18,750 blocks, 107,690 RLE pairs (vs 1,200,000 pixels), MSE 12.08, PSNR 37.31 dB. Screenshot: [`screenshots/ex4_jpeg_encode_q50.png`](screenshots/ex4_jpeg_encode_q50.png).
- Same with `quality=90` -> 178,369 RLE pairs, MSE 0.96, PSNR 48.29 dB: higher quality gives a bigger output (+66% RLE pairs) and +11 dB PSNR. Screenshot: [`screenshots/ex4_jpeg_encode_q90.png`](screenshots/ex4_jpeg_encode_q90.png).

## Exercise 5 - API and FFmpeg containers working together

**Tool:** Claude Code (Claude Opus 5.5)

**Prompt:**
> ex 5 we've decided to use a shared volume mounted at /data: the API writes a job file into /data/jobs, and a small script in the FFmpeg container watches that folder, runs ffmpeg and writes the result. The API waits for the result (with a timeout so it doesn't wait forever).

**Decisions asked by the AI:**
- Which endpoints use the FFmpeg container -> **new endpoints** `/ffmpeg/resize` and `/ffmpeg/jpeg`; the ex4 endpoints stay in Python, so both versions can be compared.
- Watcher language -> **Python** (`python3` added to the FFmpeg image).

**What the AI produced:**
- Job protocol: each job is a folder that moves `/data/tmp` -> `/data/jobs` -> `/data/running` -> `/data/done` with `os.rename`, which is atomic, so neither container ever sees a half-written job. `job.json` holds the ffmpeg arguments as a list, run without a shell.
- `ffmpeg/watcher.py`: polls `/data/jobs` every 0.2 s, claims a job, runs `ffmpeg` inside its folder (60 s limit), writes `result.json` and moves the job to `done/`; deletes results nobody collected after 10 min.
- `ffmpeg/Dockerfile`: adds `python3` and `watcher.py`; the entrypoint is still `ffmpeg`, so exercise 2 (`docker run ffmpeg-p1 -version`) still works.
- `services/ffmpeg.py`: `run_job` (write job, publish, wait with timeout, read result, clean up; takes the job back if it was never started), the ffmpeg commands, `resize` and `jpeg_report` (file size + PSNR, like S1 exercise 8).
- Endpoints: `POST /ffmpeg/resize` (PNG) and `POST /ffmpeg/jpeg` (`quality` 2-31 = `-q:v`, optional `gray`; returns size in bytes and PSNR). FFmpeg failure -> 502, no answer in time -> 504.
- `compose.yaml`: services `api` and `ffmpeg`, named volume `shared` mounted at `/data` in both, `FFMPEG_TIMEOUT=30`.
- Tests: `conftest.py` runs the real watcher code in a thread on a temp folder with a Pillow-based fake ffmpeg, so the whole queue is tested without Docker; `test_watcher.py`, new `test_ffmpeg.py`, and API tests for 400/422/502/504.

**How it was verified:**
- `pytest` -> 138 passed, 2 skipped (the two real-ffmpeg tests skip on a host without ffmpeg).
- `docker compose up --build` -> both images built, network and both containers created; `ffmpeg-1` logs `watching /data/jobs` and `api-1` starts Uvicorn on port 8000. Screenshot: [`screenshots/ex5_compose_up.png`](screenshots/ex5_compose_up.png).
- In `/docs`, `POST /ffmpeg/resize` and `POST /ffmpeg/jpeg` -> each request appears in the logs as a job in `ffmpeg-1` (`returncode=0 error=None`) followed by `200 OK` in `api-1`. Screenshot: [`screenshots/ex5_logs.png`](screenshots/ex5_logs.png).
- `docker compose up --build`: `/ffmpeg/resize` 250x300 -> 200 PNG in 0.47 s; `/ffmpeg/jpeg` with `gray=true` on `original.png`: q=2 -> 121,723 B, 50.10 dB; q=10 -> 60,044 B, 37.63 dB; q=31 -> 35,195 B, 31.48 dB (S1 README: 50.50 / 37.68 / 31.45 dB). Watcher log shows each job with `returncode=0`, and `/data/{tmp,jobs,running,done}` are empty afterwards.
- `docker compose stop ffmpeg` -> the request answers 504 after 30 s and leaves nothing in `/data`; after `docker compose start ffmpeg` -> 200 again.
- `docker run --rm ffmpeg-p1 -version` still prints `ffmpeg version 6.1.2`.

## Exercise 6 - POST /battle

## Exercise 6 - JPEG vs JPEG2000 battle (`POST /battle`)

**Tool:** ChatGPT (GPT-6)

**Prompt 1 (initial request):**
> We need to implement exercise 6: a POST endpoint that receives an image and a target file size and returns a JSON response with the PSNR and SSIM of JPEG and JPEG2000. We were considering reusing our existing `dwt.py` implementation from S1. Can you help us understand whether it is suitable for this exercise?

**Prompt 2 (clarifying the connection with S1):**
> Before implementing the endpoint we want to fully understand how the DWT implementation from S1 exercise 9 relates to JPEG2000 compression. Could you explain which parts of the compression process are covered by `dwt.py`, which parts are missing and how this connects to the JPEG vs JPEG2000 comparison required in P1?

**Prompt 3 (reviewing existing code):**
> We'll share our current `services/dwt.py` and `services/ffmpeg.py` implementations. Can you review them and explain whether we should reuse the DWT class or use FFmpeg for the JPEG vs JPEG2000 comparison? We prefer to keep the existing project structure and avoid unnecessary complexity.

**Decision asked by the AI:** whether to compare JPEG with the educational DWT implementation or use FFmpeg's complete JPEG and JPEG2000 codecs. **We chose FFmpeg for both codecs**, since the exercise requires comparing actual compressed files at a similar target size. The existing `dwt.py` remains unchanged.

**Prompt 4 (implementation):**
> Let's implement the endpoint using FFmpeg. Please keep the code simple and consistent with the existing project following the same structure as the previous exercises.

We also provided `services/metrics.py` and `app/schemas.py` so the implementation could follow the existing code style.

**What the AI produced:**
- `services/ffmpeg.py`: added `jpeg2000_args()` to generate FFmpeg commands for JPEG2000 compression, reusing the existing `run_job()` mechanism.
- `services/metrics.py`: added `ssim_value()` using `skimage.metrics.structural_similarity`, alongside the existing PSNR calculation.
- `services/battle.py` (new): implemented the comparison logic. It tries different quality values between 2 and 31, selects the compressed file closest to the requested target size, decodes the result, and calculates PSNR and SSIM.
- `app/schemas.py`: added `BattleCodecResult` and `BattleResult` to define the JSON response.
- `app/main.py`: added `POST /battle`, receiving an image and a target file size.
- `requirements.txt`: added `scikit-image` for SSIM calculation.
- The API reuses the existing FFmpeg container and shared-volume job mechanism without modifying `dwt.py`.

**Prompt 5 (input validation):**
> Would it make sense to define minimum and maximum values for `target_size`? We want to avoid invalid or unreasonable inputs and make sure the endpoint behaves correctly.

**Decision:** added a minimum target size of 1,000 bytes and a maximum of 10,000,000 bytes using FastAPI's `Form(ge=1000, le=10_000_000)`. Values outside this range are rejected automatically with HTTP 422.

**Prompt 6 (debugging the endpoint):**
> After rebuilding the Docker containers we can't see `/battle`  in the FastAPI documentation. Can you help us check if the endpoint was correctly added and if the container is running the updated code?

**What the AI helped diagnose and fix:**
- The endpoint was initially missing from `app/main.py` and was added manually.
- An AI-generated `Form()` declaration caused a Python syntax error and was corrected.
- Checked the endpoint inside the API container using `docker compose exec`.
- Checked FastAPI's `/openapi.json`, which confirmed that `/battle` was registered.
- The endpoint was eventually located in Swagger; no further changes to Docker were required.

**Prompt 7 (testing the target size):**
> The endpoint returns HTTP 200 so it must be working but when we try target sizes of 7,000, 9,000, 15,000 and 150,000 bytes both codecs always produce the same file sizes. Is this normal? Can we investigate if the quality search is working correctly?

**Decision and investigation:** ChatGPT suggested testing the existing `/ffmpeg/jpeg` endpoint at quality values 2 and 31, then trying a larger target size in `/battle`. The results showed that FFmpeg changes the compressed file size correctly and that the smaller targets were below the sizes achievable with the tested quality range for this image.

**Prompt 8 (documentation):**
> The endpoint works with a larger target size. Can you help us document that the requested file size is approximate and explain the limitations of the compression settings?

**What we changed by hand:**
- Added the proposed code to the corresponding project files.
- Corrected the `Form()` syntax error in `app/main.py`.
- Added the minimum and maximum validation values for `target_size`.
- Rebuilt and restarted Docker Compose to apply the changes.
- Tested the endpoints manually through FastAPI's `/docs`.
- Reviewed the AI-generated implementation through manual testing, identified a syntax error in the endpoint definition, and investigated why several target sizes produced identical results instead of assuming the AI-generated code was correct.

**How it was verified:**
- `docker compose up --build` -> the API and FFmpeg containers started successfully.
- Verified that `/battle` was present inside the API container and registered in `/openapi.json`.
- Executed `POST /battle` through `/docs` -> HTTP 200, returning JPEG and JPEG2000 file sizes, PSNR, and SSIM.
- Added API tests for `/battle`, covering the JSON response, invalid target sizes, missing files, invalid images, and images smaller than 3x3 pixels.
- `python -m pytest tests/test_api.py -q` -> 42 passed.
- `python -m pytest -q` -> 148 passed.

- Tested the same image with several target sizes:

| Target size | JPEG size | JPEG2000 size |
|---|---:|---:|
| 7,000 B | 161,628 B | 155,656 B |
| 9,000 B | 161,628 B | 155,656 B |
| 15,000 B | 161,628 B | 155,656 B |
| 150,000 B | 161,628 B | 155,656 B |
| 500,000 B | 464,734 B | 502,289 B |

- Checked `/ffmpeg/jpeg` separately: quality 2 -> 944,920 B, PSNR 46.52 dB; quality 31 -> 161,628 B, PSNR 39.31 dB.
- At a target of 500,000 bytes, JPEG returned 464,734 B, PSNR 43.37 dB, and SSIM 0.9604. JPEG2000 returned 502,289 B, PSNR 41.64 dB, and SSIM 0.9440.
- The larger target produced different output sizes, confirming that the quality search responds to the requested target.
- The target size is approximate: very small targets could not be reached with the tested quality range for this image.
- Automated tests for the new endpoint and HTTP 422 validation cases have not yet been executed or verified.


## Exercise 7 - Automated testing and code coverage

**Tool:** ChatGPT (GPT-6)

**Prompt 1 (reviewing the existing tests):**
> We already have automated tests using pytest and FastAPI's TestClient. Can you help us review what is already implemented, identify what is missing to have a good testing for every endpoint and that the tests can also run inside Docker? We want to keep the existing project structure and avoid unnecessary changes.

**Decision asked by the AI:** whether to install testing dependencies in the production API image or create a separate testing environment. **We chose a separate `Dockerfile.test`**, so the production API image remains unchanged.

**Prompt 2 (testing with real FFmpeg):**
> The existing tests pass locally but some tests simulate FFmpeg instead of running the actual program. We would like to add an integration test for `/battle` that uses the real FFmpeg container so we can verify JPEG and JPEG2000 compression and not just the mocked responses. Could you also make the tests reproducible through Docker?

We provided the existing `Dockerfile`, `requirements.txt`, `pytest.ini`, `.dockerignore`, and `tests/conftest.py` as context.

**What the AI produced:**
- `Dockerfile.test` (new): a separate Python 3.12 testing image with the project dependencies, pytest, pytest-cov, and the test files.
- `compose.yaml`: added a `tests` service sharing the `/data` volume with the FFmpeg service.
- `tests/test_battle_integration.py` (new): an integration test using a small generated image and the real FFmpeg container to exercise `POST /battle`.
- Coverage configuration using `pytest-cov` for the `app` and `services` modules.
- Instructions for running the complete suite inside Docker.

**Prompt 3 (investigating skipped tests):**
> The Docker test run completed with 147 passed, 2 skipped, and 99% coverage. Can we check why the two tests were skipped and whether they should also be executed?

**Decision:** We investigated the skipped tests using pytest's `-rs` option. Both were skipped because FFmpeg was not installed directly in the testing container, although the separate FFmpeg service was running.

We decided to install FFmpeg in `Dockerfile.test` so the existing tests that invoke the executable directly could run as well. This does not change the production API or its use of the separate FFmpeg container.

**Prompt 4 (reviewing AI-generated tests):**
> The full test suite now passes, but we want to make sure the tests are actually useful and not just checking that the code runs. Could you review the existing FFmpeg tests and the AI-generated `/battle` integration test, and identify any weak or incomplete assertions?

We provided `tests/test_ffmpeg.py` and `tests/test_battle_integration.py` for review.

**Issue identified:** the initial AI-generated `/battle` API test used a mock returning predefined results. It verified the HTTP response but did not check whether `compress_to_target()` selected the output closest to the requested file size.

The integration test verified that real FFmpeg returned results, but it did not directly test the target-size selection algorithm.

**Prompt 5 (improving the tests):**
> We noticed that the original tests don't verify the target-size selection logic. Could you help us add a test with controlled file sizes to check that `compress_to_target()` chooses the closest result for both JPEG and JPEG2000? We would also like to keep the tests simple and consistent with the existing code.

**What the AI produced:**
- `tests/test_battle.py` (new): two parameterized tests, one for JPEG and one for JPEG2000.
- The tests simulate different compressed file sizes and verify that the closest result is selected.
- They also verify the sequence of quality values tested by the binary search.

**What we changed by hand:**
- Created `Dockerfile.test` and added the `tests` service to `compose.yaml`.
- Added `tests/test_battle_integration.py` to test `/battle` with real FFmpeg.
- Installed FFmpeg in the testing image after identifying why two tests were skipped.
- Added `tests/test_battle.py` to verify the target-size selection logic.
- Executed the tests locally and inside Docker, reviewed the results, and checked the coverage.

**How it was verified:**
- Before exercise 7, the existing local suite completed with 148 passed.
- First Docker execution: 147 passed, 2 skipped, 99% coverage.
- `pytest -q -rs` identified two skipped tests in `tests/test_ffmpeg.py` because FFmpeg was not installed in the testing container.
- After installing FFmpeg in `Dockerfile.test`: 149 passed, 0 skipped, 99% coverage.
- `python -m pytest tests/test_battle.py -v` -> 2 passed.
- Final command: `docker compose run --build --rm tests` -> 151 passed, 0 skipped, 99% coverage, exceeding the required 70%.
- The final suite includes a real FFmpeg integration test for `/battle` and tests of the target-size selection algorithm.

**AI test review:**
- The initial mocked API test was valid for the HTTP layer, but insufficient to verify the compression algorithm.
- This limitation was identified during review and addressed by adding focused tests and a real integration test.
- No failing AI-generated test was observed during this review; the issue was incomplete verification rather than a failed assertion.

**Screenshots:**
- Initial Docker execution: [`screenshots/ex7_initial_tests.png`](screenshots/ex7_initial_tests.png).
- Final Docker execution and coverage: [`screenshots/ex7_final_coverage.png`](screenshots/ex7_final_coverage.png).


## Exercise 8 - README and architecture documentation

**Tool:** ChatGPT (GPT-6)

**Prompt 1 (README review and improvements):**

> Review our existing README.md for the JPEG as a Service project. We have completed the previous exercises, including the `/battle` endpoint and the automated testing setup using Docker. Check whether the documentation is consistent with the current implementation, identify missing or outdated information, and suggest improvements without unnecessarily rewriting sections that are already correct. Pay particular attention to the project structure, Docker instructions, endpoints and testing results.

**What the AI produced:**

ChatGPT reviewed the README and suggested updating the endpoint table, project structure and test instructions. It also proposed adding an architecture diagram and practical `curl` examples for the API endpoints.

**Prompt 2 (API usage examples):**

> Create a complete `API examples` section in Markdown, with executable `curl` commands for all eight endpoints. Assume the commands are executed from the `P1/` directory and the API is available at `http://localhost:8000`. Use the existing test image from the previous seminar, located at `../seminarOldContent/images/original.png`. Make the section ready to copy directly into README.md.

**What the AI produced:**

The AI generated a Markdown section containing `curl` examples for all eight endpoints, including image uploads, resizing parameters, JPEG compression settings and the target file size for `/battle`.

**What we changed by hand:**

The initial examples assumed the image was inside `P1/images/`. We pointed out that it was actually stored in the previous seminar directory and requested updated commands using the correct relative path.

**Prompt 3 (architecture diagram):**

> Create a Mermaid diagram that represents our Docker architecture. The project has an API container running FastAPI and the Python services, an FFmpeg container running `watcher.py` and FFmpeg, and a temporary tests container running pytest. All three containers can access the shared Docker volume mounted at `/data`. Show how the API submits jobs, how FFmpeg processes them, and how the results are returned. The diagram should be suitable for inclusion in the README.

**What the AI produced:**

The AI initially generated a diagram showing the main components and their communication through the shared Docker volume.

**Prompt 4 (architecture review and corrections):**

> Help us review and understand the Mermaid diagram before including it in the README. We think the initial version does not clearly distinguish the three Docker containers from the programs running inside them. Please group FastAPI and the Python services inside the API container, `watcher.py` and FFmpeg inside the FFmpeg container, and pytest inside the temporary tests container. Represent the shared Docker volume as an independent element outside the containers. Also explain where Docker stores this volume and how the containers access it, so we can verify that the diagram is accurate.

**What the AI produced:**

ChatGPT explained the difference between containers and Docker-managed volumes and generated a revised Mermaid diagram with separate groups for the three containers.

**Prompt 5 (clarifying the test integration):**

> In the revised diagram, the arrow from the tests container to the shared volume is labelled `Integration jobs`. We do not think this label clearly explains what happens. Can you explain the relationship between the tests container and the shared volume, and suggest a more understandable label that accurately describes how the FFmpeg integration tests work?

**Decisions and changes:**

After reviewing the explanation, we chose to replace `Integration jobs` with `Uses during integration tests`.

This correction makes clear that the tests use the shared volume when exercising the FFmpeg integration, rather than suggesting that pytest directly manages all compression jobs.

We also requested the separation of the three containers in the diagram because the first AI-generated version did not make their boundaries clear enough.

**Prompt 6 (README verification):**

> Help us verify the `curl` examples in the README against the running application. We have started the API and FFmpeg containers using Docker Compose. Guide us through testing each endpoint, check the actual responses and generated files, and identify any differences between the documented behaviour and the implementation. Do not claim that a test has passed until we provide its result.

**How it was verified:**

The Mermaid diagram was successfully rendered in Mermaid Live Editor after correcting a copying mistake.

We manually executed the eight `curl` commands from the `P1/` directory with the API and FFmpeg containers running.

- `GET /health`: successful status.
- `POST /color/rgb-to-yuv`: converted RGB (255, 0, 0) to YUV.
- `POST /image/resize`: generated a 200 x 100 PNG.
- `POST /image/chroma`: generated a 1000 x 1200 PNG.
- `POST /jpeg/encode`: returned compression statistics and PSNR.
- `POST /ffmpeg/resize`: generated a 200 x 100 PNG.
- `POST /ffmpeg/jpeg`: returned file size, MSE and PSNR.
- `POST /battle`: returned JPEG and JPEG2000 file sizes, PSNR and SSIM.

For `/battle`, using a target size of 500,000 bytes:

- JPEG: 188,865 bytes, PSNR 48.30 dB, SSIM 0.9972.
- JPEG2000: 266,596 bytes, PSNR 45.48 dB, SSIM 0.9930.

All eight requests succeeded. However, the `/battle` results also showed that the algorithm does not guarantee a compressed file size close to the requested target.

The final README has not yet been verified on GitHub after committing and pushing the changes.


## Exercise 9 - AI infrastructure review

**Tool:** ChatGPT (GPT-6)

**Prompt 1 (initial infrastructure review):**

> Review the Docker infrastructure of our JPEG as a Service project. We will provide the API Dockerfile, testing Dockerfile, FFmpeg Dockerfile, Docker Compose configuration and `.dockerignore`. Identify possible improvements related to image size, security, root permissions, build caching, secrets and service reliability. Do not modify the files yet. We want to understand the suggestions and decide which ones are actually useful for our project.

**What the AI produced:**

ChatGPT reviewed the Docker configuration and identified several possible improvements:
- Running containers as non-root users.
- Reducing the testing image size.
- Adding healthchecks for service readiness.
- Restricting the exposed API port.
- Reviewing Docker base images and build caching.

It also identified existing good practices, including lightweight base images and a `.dockerignore`.

**Prompt 2 (testing image size evaluation):**

> The testing image is relatively large, but it includes FFmpeg and all the dependencies needed to run our automated tests. We do not think reducing its size is worth removing components that allow us to test the application properly. Considering that all 151 tests currently pass, would it make sense to reject this optimization and prioritize testing coverage instead?

**Decision:**

We decided to reject this suggestion.

The testing image is used locally and contains dependencies required by the complete test suite. We considered preserving testing functionality more important than reducing disk usage.

**Prompt 3 (understanding non-root execution):**

> We are not very familiar with the difference between running Docker containers as root and non-root. Explain what root permissions mean inside a container, why they may introduce security risks and what changing to a non-root user would imply for our API, FFmpeg worker and tests. Pay particular attention to the shared `/data` volume, because all three containers need to access it.

**What the AI produced:**

ChatGPT explained container user permissions and the security benefits of running processes without root privileges.

It identified the shared Docker volume as a possible source of permission problems.

**Prompt 4 (investigating shared volume permissions):**

> Before deciding whether to implement non-root execution, help us check the current users and permissions of our three Docker containers and the shared `/data` volume. We want to understand whether this improvement is feasible without introducing unnecessary complexity or breaking the communication between the API and FFmpeg.

**How it was investigated:**

We checked the user identity inside each container using `docker compose exec` and `docker compose run`.

All three initially ran as `root`.

We also inspected `/data` and confirmed that the shared volume was owned by `root:root`.

**Prompt 5 (deciding to implement non-root):**

> We initially considered rejecting non-root execution because changing the permissions of the shared volume could affect the application. However, if this can be implemented with simple changes and without breaking existing functionality, we would prefer to improve the security of the project. Help us apply it to the three Dockerfiles, keeping the implementation simple and consistent with the existing architecture. Do not delete the shared volume, and explain how to verify the changes.

**What the AI produced:**

ChatGPT proposed creating a non-root user with UID 10001 in the three Docker images and configuring the required directory permissions.

It also explained how to adjust ownership of the existing shared volume without deleting it.

**What we changed by hand:**

We applied the suggested Dockerfile changes, rebuilt the images and adjusted the shared volume permissions.

We then manually checked the user identity in all three containers.

**How it was verified:**

All three containers returned `uid=10001(appuser)`.

The `/battle` endpoint continued to work with the same JPEG and JPEG2000 metrics.

The automated test suite completed successfully: 151 passed, 0 skipped, 99% coverage.

**Prompt 6 (reviewing API port exposure):**

> The AI suggested restricting the API port to `127.0.0.1`, but we are concerned that this could prevent other people from accessing the running service. Explain the difference between running the project locally on another computer and connecting to an API running on someone else's machine. We want to decide whether restricting the port makes sense for our project.

**Decision:**

We decided to reject this suggestion.

Restricting the API to localhost would reduce network exposure, but it would also prevent other devices from accessing the running API.

We kept the existing `8000:8000` port mapping to preserve the possibility of remote testing and demonstrations.

**Prompt 7 (FFmpeg worker readiness):**

> We would like to investigate the suggestion of adding a healthcheck to the FFmpeg container. At the moment, Docker Compose starts the FFmpeg service before the API, but this does not necessarily mean that the watcher is working correctly. Review our `watcher.py` implementation and suggest a simple way to detect whether it is still running and processing its loop, without changing how jobs are handled.

**What the AI produced:**

After reviewing `watcher.py`, ChatGPT suggested using a heartbeat file to track whether the watcher continues completing its processing loop.

The proposed implementation updates `/tmp/watcher-heartbeat` during each loop iteration and uses a Docker healthcheck to check that the file has been updated recently.

**Prompt 8 (healthcheck integration and verification):**

> Help us add the proposed healthcheck to Docker Compose and update `depends_on` so that the API and tests wait until the FFmpeg service is healthy. Keep the implementation simple and avoid unnecessary dependencies. Then explain how to verify the health status and check that `/battle` and the existing automated tests still work.

**What the AI produced:**

ChatGPT proposed:
- Adding a heartbeat update to the main watcher loop.
- Adding an FFmpeg healthcheck to `compose.yaml`.
- Using `condition: service_healthy` for the API and testing services.
- Rebuilding the containers and verifying the reported health state.

**What we changed by hand:**

We updated `ffmpeg/watcher.py` and `compose.yaml` using the proposed changes.

We rebuilt and restarted the Docker services and manually executed the verification commands.

**How it was verified:**

Docker Compose displayed the FFmpeg container as `healthy`.

The command below also returned `healthy`:

```bash
docker inspect --format='{{.State.Health.Status}}' p1-ffmpeg-1
```

The `/battle` endpoint continued to return the same JPEG and JPEG2000 metrics as before.

The complete automated test suite passed again with 151 passed, 0 skipped and 99% coverage.

We did not perform a controlled failure test of the heartbeat mechanism. Therefore, the verification confirms normal healthy operation, but not every possible failure scenario.

**Prompt 9 (image size comparison and final review):**

> We have completed the non-root and FFmpeg healthcheck improvements. Help us compare the Docker image sizes before and after the changes and prepare an AI_REVIEW.md document. For each suggestion, clearly state whether it was accepted, rejected or already implemented, and explain the reasons. Include only changes and verification results that we actually performed.

**How it was verified:**

Docker image sizes were measured before and after the changes.

| Image | Before | After |
|---|---:|---:|
| `p1-api` | 536 MB | 536 MB |
| `p1-ffmpeg` | 157 MB | 157 MB |
| `p1-tests` | 952 MB | 953 MB |

The changes had almost no impact on image size.

**Final result:**

The review resulted in two main accepted improvements:
- Non-root execution in all three containers.
- A healthcheck for the FFmpeg watcher, integrated with Docker Compose service dependencies.

Other suggestions were rejected or kept unchanged after evaluating their benefits, risks and relevance to the project.


## Exercise 10 — AI as attacker

### Security attack brainstorming and execution

- **Tool:** ChatGPT
- **Prompt:** "Help us attack our own local JPEG-as-a-Service API for Exercise 10. Suggest practical requests that could break it, including huge or corrupted images, malicious filenames and concurrent requests. We want to actually run the attacks, inspect their responses and avoid unnecessary risk to our low-memory Mac."
- **Decisions:** Test only the local API, use controlled requests where possible, distinguish expected HTTP errors from genuine vulnerabilities, and avoid treating HTTP 200 as proof of output correctness.
- **What AI produced:** Suggested curl commands and image-input experiments covering invalid uploads, path-like filenames, invalid dimensions, small and unusual images, and concurrent requests.
- **Hand changes:** Executed the requests locally, inspected the HTTP statuses and shared the results for interpretation. The 100-request batch used a maximum concurrency of five (`xargs -P 5`).
- **Verification:** Invalid images returned HTTP 400, excessive dimensions returned HTTP 422, the path-like filename caused no observed path traversal, and all 100 requests in the repeated FFmpeg test returned HTTP 200. Results are documented in `AI_ATTACKS.md`.

### Implementing and testing an upload-size limit

- **Tool:** ChatGPT
- **Prompt (paraphrased):** "The assignment specifically mentions upload-size limits, file-type validation, filename sanitisation and FFmpeg timeouts. Which protection are we missing? Help us test an oversized upload, implement a simple fix consistent with our code and verify it."
- **Decisions:** Add a 20 MiB upload limit in the shared `read_upload()` function instead of implementing separate checks in each endpoint. Reject oversized files with HTTP 413 before image decoding.
- **What AI produced:** A small change to `app/main.py` using `MAX_UPLOAD_BYTES + 1` bytes to detect oversized uploads, a curl reproduction with a 21 MiB file, and a pytest regression test.
- **Hand changes:** Applied the size check and test, rebuilt the Docker images, corrected the test placement from `TestBattle` to `TestResize`, and executed the verification commands. Also investigated a transient connection reset by inspecting the container status, health endpoint and logs.
- **Verification:** The 21 MiB file returned HTTP 400 before the fix and HTTP 413 after the fix. A normal image returned HTTP 200. The new regression test passed individually, and the complete automated test suite passed.

### FFmpeg timeout attack

- **Tool:** ChatGPT
- **Prompt (paraphrased):** "We have finished the upload-size fix and the tests pass. Should we attack anything else from the assignment? Help us inspect our FFmpeg timeout implementation and test it safely using a real request."
- **Decisions:** Keep the normal API configuration unchanged and force a timeout only in a temporary test container using `FFMPEG_TIMEOUT=0`.
- **What AI produced:** Instructions to inspect `services/ffmpeg.py` and a short Python TestClient command exercising `/ffmpeg/resize` under a zero-second timeout.
- **Hand changes:** Inspected the timeout implementation and executed the suggested test locally.
- **Verification:** The request returned HTTP 504 with the message `No answer from the FFmpeg container after 0 s`. This verifies the API timeout response, but not termination of an FFmpeg process already running.


## Video metadata endpoint

- Codex was asked to implement and test a FastAPI video upload endpoint returning at least five properties from ffprobe JSON.
- Added `POST /video/info` using the existing worker queue. Verified all eight fields with a generated MP4 and local FFmpeg and ffprobe.
- Local pytest run passed 157 tests. The container-only battle test was skipped.

### S2 Exercise 1 — AI context experiment

- **Tool:** Codex (OpenAI).
- **Prompt:** "In the existing P1 project, implement a new FastAPI endpoint that accepts a video file and uses ffprobe with JSON output to return at least five relevant video properties (for example: codec, profile, bitrate, fps, pixel format and duration). Add appropriate tests and verify that the endpoint works. Do not modify unrelated functionality. Explain the changes made and report the test results."
- **Decisions:** We used the same task twice, first without context and then in a new conversation with `AI_CONTEXT.md`. We saved both implementations in separate Git branches so we could compare them.
- **What AI produced:** Both implementations created `/video/info` using the existing FFmpeg worker, with different approaches to metadata parsing, error handling and testing.
- **Hand changes:** We compared the Git differences and ran the tests for both versions using Docker.
- **Verification:** The version without context passed 155 tests, while the version with context passed 158 tests. Both had zero failures. The full comparison is documented in `AI_CONTEXT_COMPARISON.md`.

### S2 MPEG-4 Lab — Exercise 2

**Prompt given to Codex**

> Implement Exercise 2 of the S2 MPEG-4 Lab in our existing FastAPI project.
>
> Create an endpoint that accepts an uploaded video and changes its resolution using FFmpeg through our existing worker.
>
> The endpoint should receive the desired width and height and return the resized video as an MP4 file.
>
> Add input validation and appropriate tests. Use the existing project architecture and avoid modifying unrelated functionality.
>
> We have a test video at `videos/bbb_20s.mp4`. Verify that the output video has the requested resolution.
>
> Document the prompt, implementation and verification in `PROMPTS.md`.

**Implementation**

Added `POST /video/resize` in `app/main.py` with multipart fields `file`, `width` and `height`. Dimensions must be integers from 1 to 8000 (422). Both video routes share the 20 MiB upload limit (413) and reject empty or invalid videos (400). In `services/ffmpeg.py`, the worker probes the input, then scales the first video stream to the exact requested dimensions with square pixels. This can stretch the picture if the aspect ratio changes. The downloadable MP4 uses H.264 and optional AAC audio. Odd dimensions use yuv444p because yuv420p requires even dimensions with libx264.

**Verification**

- Local `.venv/bin/python -m pytest -q` finished with 165 passed and 1 skipped. Tests in `tests/test_video.py` cover invalid dimensions, empty, oversized and unreadable uploads, MP4 responses, duration and exact even and odd dimensions through the real worker.
- Submitted `videos/bbb_20s.mp4` (640×359) via FastAPI TestClient with the local watcher and requested 320×180. The endpoint returned HTTP 200 and `video/mp4`. Independent ffprobe inspection of the response confirmed 320×180 H.264 video, AAC audio and a duration of 20.016 seconds.

To repeat with the API running, run these commands from P1.

```sh
curl -f -F file=@videos/bbb_20s.mp4 -F width=320 -F height=180 http://localhost:8000/video/resize -o resized.mp4
ffprobe -v error -show_entries stream=codec_name,width,height:format=duration resized.mp4
```

### S2 MPEG-4 Lab — Exercise 3

**Prompt given to Codex**

> Implement Exercise 3 of the S2 MPEG-4 Lab in our existing FastAPI project.
>
> Create an endpoint that accepts an uploaded video and converts its chroma subsampling to one of these formats: 4:4:4, 4:2:2 or 4:2:0, using FFmpeg through the existing worker.
>
> Use the same video codec and encoding settings for all three formats so we can compare their file sizes fairly. The endpoint should return the converted video.
>
> Add input validation and appropriate tests. Use `videos/bbb_20s.mp4` to verify the output pixel formats with ffprobe and compare the file sizes.
>
> Follow the existing architecture and do not modify unrelated functionality.
>
> Document the prompt, implementation, results and file-size comparison in PROMPTS.md.

**Implementation**

Added `POST /video/chroma` in `app/main.py`. Send multipart fields `file` and `subsampling` to download `chroma.mp4`. Missing fields or unsupported modes return 422, empty or unreadable videos return 400, and uploads over 20 MiB return 413.

In `services/ffmpeg.py`, the existing worker probes the input and encodes the first video stream with libx264 (H.264), medium preset and CRF 23. The first audio stream, if present, uses AAC at 128 kb/s. Only the requested pixel format changes between runs. All modes pad odd dimensions to even values for 4:2:0 compatibility. This added one black row at the bottom of the 640×359 sample without stretching it.

**Verification and file sizes**

Submitted `videos/bbb_20s.mp4` through FastAPI TestClient and the local worker three times. All returned HTTP 200. Independent ffprobe inspection confirmed 640×360 H.264 video, 480 frames, AAC audio and 20.016 seconds in every MP4.

| Subsampling | ffprobe pixel format | MP4 size (bytes) | Relative to 4:2:0 |
|---|---|---:|---:|
| 4:4:4 | yuv444p | 1,659,620 | −1.32% |
| 4:2:2 | yuv422p | 1,834,944 | +9.11% |
| 4:2:0 | yuv420p | 1,681,765 | baseline |

For this clip, 4:4:4 was 22,145 bytes smaller than 4:2:0 and 4:2:2 was the largest. The source already uses yuv420p, so upsampling cannot recover missing color detail. CRF encoding varies the bitrate with the content and encoder decisions. Raw chroma sample counts alone do not predict compressed file sizes. These figures include audio and MP4 overhead.

Local `.venv/bin/python -m pytest -q -rs` passed 167 tests. The container-only battle test was skipped. New tests cover input validation, all three pixel formats, H.264, MP4 responses, duration and padding of odd dimensions.

To reproduce from P1 with the API running, use the following loop.

```sh
for mode in 4:4:4 4:2:2 4:2:0; do
    output="chroma-${mode//:/}.mp4"
    curl -fsS -F file=@videos/bbb_20s.mp4 -F "subsampling=$mode" http://localhost:8000/video/chroma -o "$output" &&
    ffprobe -v error -show_entries stream=codec_name,pix_fmt,width,height,nb_frames:format=size,duration "$output"
done
```


### Exercise 4 — Video info verification

The `/video/info` endpoint was implemented during Exercise 1 using Codex.

We tested it with `videos/bbb_20s.mp4` using:

```bash
curl -sS -X POST http://localhost:8000/video/info \
  -F 'file=@videos/bbb_20s.mp4' \
  | python3 -m json.tool
```

**Example JSON response:**

```json
{
  "codec": "h264",
  "profile": "Constrained Baseline",
  "width": 640,
  "height": 359,
  "pixel_format": "yuv420p",
  "bitrate": 1511661,
  "duration": 20.0,
  "fps": 24.0
}
```

The endpoint successfully returned eight video properties using ffprobe.

The complete test suite also passed with Docker: 158 tests passed after implementing the endpoint.

### S2 MPEG-4 Lab — Exercise 5

**Our prompt to Codex**

> Implement Exercise 5 of the S2 MPEG-4 Lab in our existing FastAPI project.
>
> We need an endpoint that takes a Big Buck Bunny video and produces a single MP4 containing four tracks:
>
> - One video track (20 seconds).
> - One AAC mono audio track.
> - One MP3 stereo audio track with a lower bitrate than the original audio.
> - One AC3 audio track.
>
> Use FFmpeg through our existing worker architecture. We already have `videos/bbb_20s.mp4` as a test input.
>
> Add appropriate input validation and tests. Verify the resulting MP4 with ffprobe, showing that it contains exactly four streams with the expected codecs and channel configurations.
>
> Follow the existing architecture and avoid modifying unrelated functionality.
>
> Document the prompt, implementation, FFmpeg commands, test results and an example of the final ffprobe output in PROMPTS.md. Use first-person plural ("we") throughout the documentation.

**Our implementation**

We added `POST /video/multitrack` in `app/main.py`. We accept a multipart `file` and return a downloadable `multitrack.mp4`. We use the existing worker queue in `services/ffmpeg.py` for both ffprobe and FFmpeg.

We reject missing files (422), uploads over 20 MiB (413), and empty or unreadable files (400). We also return 400 if we cannot find both video and audio, verify at least 20 seconds of video or choose a lower MP3 bitrate from the original audio metadata.

We select the first video stream excluding cover art and map the first audio stream three times. We encode 20 seconds at 24 fps and pad odd dimensions for H.264 with 4:2:0 sampling. For our 640×359 sample we add one bottom row. We use 48 kHz audio and choose stereo for AC-3. We select the highest supported MP3 rate from 32, 40, 48, 56, 64, 80 and 96 kb/s that leaves over 1% of the target rate as headroom for frame padding.

**Our commands**

We can reproduce the API request from P1 with the service running.

```sh
curl -fsS -F file=@videos/bbb_20s.mp4 http://localhost:8000/video/multitrack -o multitrack.mp4
```

We used the following equivalent worker commands for our sample, substituting the source path for the worker's temporary input name. We measured 128,383 bit/s on the original AAC stream and selected 96 kb/s for MP3.

```sh
ffprobe -v error -protocol_whitelist file \
  -show_entries stream=index,codec_type,duration,bit_rate:stream_disposition=attached_pic \
  -of json -o probe.json videos/bbb_20s.mp4

ffmpeg -hide_banner -nostdin -y -protocol_whitelist file -i videos/bbb_20s.mp4 \
  -map 0:0 -map 0:1 -map 0:1 -map 0:1 -map_chapters -1 -t 20 \
  -vf 'fps=24,pad=ceil(iw/2)*2:ceil(ih/2)*2:0:0' -c:v libx264 -pix_fmt yuv420p \
  -c:a:0 aac -ac:a:0 1 -b:a:0 64k \
  -c:a:1 libmp3lame -ac:a:1 2 -b:a:1 96k \
  -c:a:2 ac3 -ac:a:2 2 -b:a:2 192k -ar:a 48000 multitrack.mp4
```

**Our verification and results**

We uploaded `videos/bbb_20s.mp4` through FastAPI TestClient with the real local watcher. We received HTTP 200 and a 2,207,164-byte MP4. We inspected every stream in the response with the following command.

```sh
ffprobe -v error -show_entries stream=index,codec_name,codec_type,channels,channel_layout,duration,bit_rate -of compact=p=0 multitrack.mp4
```

```text
index=0|codec_name=h264|codec_type=video|duration=20.000000|bit_rate=520254
index=1|codec_name=aac|codec_type=audio|channels=1|channel_layout=mono|duration=20.000000|bit_rate=64877
index=2|codec_name=mp3|codec_type=audio|channels=2|channel_layout=stereo|duration=20.000000|bit_rate=96081
index=3|codec_name=ac3|codec_type=audio|channels=2|channel_layout=stereo|duration=19.994667|bit_rate=192000|
```

We confirmed exactly four streams and a 20-second video track. We measured 96,081 bit/s for MP3, about 25% below the original audio bitrate. We measured 19.994667 seconds for AC-3, about 5.3 ms shorter than the video.

We ran `.venv/bin/python -m pytest -q -rs` locally. We recorded 173 passes and one skip for the Docker-only battle test. In `tests/test_video.py` we checked validation failures and converted a generated 21-second clip with 80 kb/s target AAC audio. We verified trimming, stream count, codecs, channel layouts and the lower measured MP3 bitrate with ffprobe.

### S2 MPEG-4 Lab — Exercise 6 — Track Counter

**Our prompt to Codex**

> Implement Exercise 6 — Track Counter in our existing S2 FastAPI project.
>
> Create a new endpoint `POST /video/tracks` that accepts an uploaded video and uses ffprobe through our existing FFmpeg worker architecture.
>
> The endpoint should return JSON containing:
>
> - The total number of tracks.
> - The number of video, audio and subtitle tracks.
> - A list of tracks with their index, type and codec.
>
> Reuse existing functionality where appropriate. Add input validation and automated tests without modifying unrelated functionality.
>
> Verify the endpoint with `videos/bbb_multitrack.mp4`, generated in Exercise 5. The expected result is 4 tracks: 1 video (H.264) and 3 audio (AAC, MP3 and AC-3).
>
> Document the prompt, implementation, tests and a real example JSON response in `PROMPTS.md`. Use first-person plural ("we") throughout the documentation.
>
> Do not commit or push changes.

**Our implementation**

We added `POST /video/tracks` in `app/main.py` and defined the response models in `app/schemas.py`. We reused the upload handler and shared the ffprobe job and video selection logic with Exercise 5 in `services/ffmpeg.py`. We inspect all streams in one worker job without re-encoding the file.

We preserve ffprobe's stream indices and include every stream in the total and list. We count video, audio and subtitle streams separately. We return `null` for an unavailable codec. We reject missing files (422), uploads over 20 MiB (413), and empty, unreadable or non-video uploads (400). We require a video stream beyond any attached cover art.

**Our tests and verification**

We ran `.venv/bin/python -m pytest -q -rs` from P1 and recorded 181 passes and one skip for the Docker-only battle test. We tested the generated Exercise 5 output with the real local worker. We also tested subtitles, data streams, nonconsecutive indices, missing codec metadata, invalid uploads and malformed probe responses.

We uploaded `videos/bbb_multitrack.mp4` using FastAPI TestClient and the local watcher. We checked each index, type and codec against a separate ffprobe run. We can repeat both checks with the API running from P1.

```sh
curl -fsS -F file=@videos/bbb_multitrack.mp4 http://localhost:8000/video/tracks
ffprobe -v error -show_entries stream=index,codec_type,codec_name -of json videos/bbb_multitrack.mp4
```

We received HTTP 200 with the following JSON.

```json
{
  "total_tracks": 4,
  "video_tracks": 1,
  "audio_tracks": 3,
  "subtitle_tracks": 0,
  "tracks": [
    {"index": 0, "type": "video", "codec": "h264"},
    {"index": 1, "type": "audio", "codec": "aac"},
    {"index": 2, "type": "audio", "codec": "mp3"},
    {"index": 3, "type": "audio", "codec": "ac3"}
  ]
}
```

### S2 MPEG-4 Lab — Exercise 7 — Motion Vectors Visualization

**Our exact initial prompt**

```text
Implement Exercise 7 — Motion Vectors Visualization in our existing S2 FastAPI project.



Create an endpoint `POST /video/motion-vectors` that accepts an uploaded video and returns an MP4 with motion vectors visually overlaid on the frames.



Use FFmpeg and our existing FastAPI + FFmpeg worker architecture. Reuse existing functionality where appropriate.



The visualization must display actual motion vectors from the video codec, not simulated or randomly generated arrows.



Use `videos/bbb_20s.mp4` as our test input.



Add appropriate validation and automated tests without modifying unrelated functionality.



IMPORTANT FOR OUR LAB REPORT:

- Record this exact initial prompt in `PROMPTS.md`.
- Record any errors encountered during the first implementation or test, including the actual error message.
- If the first attempt works, explicitly state that no error occurred. Do not invent an error.
- Document any subsequent fixes, commands and verification results.
- Use first-person plural ("we") throughout the documentation.

Do not commit or push changes.
```

**Our first attempt**

We checked the available filters with `ffmpeg -hide_banner -h filter=codecview` and inspected the input with ffprobe. We used local FFmpeg 9.0.2. We submitted `videos/bbb_20s.mp4` through FastAPI TestClient with the real local watcher. We received HTTP 200 on our first attempt. **We encountered no error during the first implementation or test.** We needed no subsequent fixes.

**Our implementation**

We added `POST /video/motion-vectors` in `app/main.py` and reused the video upload handler and worker queue. In `services/ffmpeg.py` we first ask ffprobe to check the first video stream for decoder-exported motion vectors. We reject missing files (422), uploads over 20 MiB (413), and empty, unreadable or vector-free inputs (400). We check the frame metadata because codecview can pass frames through unchanged when the decoder supplies no vectors.

We enable `-flags2 +export_mvs` before the input so the decoder exposes the original codec's prediction vectors. We draw forward P-frame vectors (`pf`) and forward and backward B-frame vectors (`bf`, `bb`) with `codecview`. We leave frames without vectors unmarked. We then pad odd dimensions for H.264 with 4:2:0 sampling and encode the first audio stream as AAC when present.

**Our commands**

We can repeat the request from P1 with the API running.

```sh
curl -fsS -F file=@videos/bbb_20s.mp4 http://localhost:8000/video/motion-vectors -o motion-vectors.mp4
```

We used the equivalent commands below for the worker steps. We show the sample path in place of the temporary input name and print the probe data to the terminal for inspection.

```sh
ffprobe -v error -protocol_whitelist file -flags2 +export_mvs -select_streams V:0 \
  -show_entries frame_side_data=side_data_type -of csv=p=0 videos/bbb_20s.mp4 | sort | uniq -c

ffmpeg -hide_banner -nostdin -protocol_whitelist file -flags2 +export_mvs \
  -i videos/bbb_20s.mp4 -map 0:V:0 -map '0:a:0?' \
  -vf 'codecview=mv=pf+bf+bb,pad=ceil(iw/2)*2:ceil(ih/2)*2:0:0' \
  -c:v libx264 -crf 18 -pix_fmt yuv420p -c:a aac reference.mp4
```

**Our verification**

We saved the API response as `videos/bbb_motion_vectors.mp4` and checked its streams and a frame with visible arrows.

```sh
ffprobe -v error -show_entries stream=codec_name,width,height,duration,nb_frames videos/bbb_motion_vectors.mp4
ffmpeg -v error -i videos/bbb_motion_vectors.mp4 -vf 'select=eq(n\,108)' -frames:v 1 frame108.png
.venv/bin/python -m pytest -q -rs
```

We found motion-vector metadata on 475 of 480 input frames. We received a 4,353,158-byte MP4 with 480 H.264 frames at 640×360 over 20 seconds and AAC audio. We added one bottom row to the 640×359 input. We inspected frame 108 (4.5 seconds) and saw arrows across the sky and trees. We compared its grayscale pixels with two decoded references using the same padding. We measured a mean absolute difference of 1.48 intensity levels against the codecview reference and 5.36 against the plain frame.

We recorded 184 passing tests and one skipped Docker-only battle test. In `tests/test_video.py` we compared pixels at vector locations against codecview and the unfiltered source. We also verified rejection of missing, empty, oversized and unreadable uploads and an all-intra H.264 clip. We expected those validation responses and observed no test failures.

### S2 MPEG-4 Lab — Exercise 8 — YUV Histogram

**Our exact prompt**

```text
Implement Exercise 8 — YUV Histogram in our existing S2 FastAPI project.



Create an endpoint `POST /video/yuv-histogram` that accepts an uploaded video and returns a video with a visualization of the Y, U and V histograms using FFmpeg.



Reuse our existing FastAPI + FFmpeg worker architecture and follow the project's current conventions.



Use `videos/bbb_20s.mp4` as the test input.



Requirements:

- Show the Y, U and V components clearly, preferably with labels.
- Generate a valid MP4 output.
- Add appropriate input validation and automated tests.
- Avoid modifying unrelated functionality.
- Verify the result with ffprobe and visually inspect the histogram.

Document the exact prompt, implementation, FFmpeg commands, tests and verification results in `PROMPTS.md`. Use first-person plural ("we") throughout.



For the lab evidence, save a screenshot or representative frame of the actual histogram visualization in a suitable location, for example `evidence/ex8_yuv_histogram.png`, and reference it from `PROMPTS.md`. Do not create a separate report.



Do not commit or push changes.
```

**Our implementation**

We added the multipart route in `app/main.py` and reused `call_video_job` for upload limits and error handling. In `services/ffmpeg.py` we call `video_info` to reject unreadable files, still images and inputs without video. We submit the upload and a 64×720 Pillow label strip through `run_job`. We use Pillow because our local FFmpeg lacks `drawtext`.

We convert each frame to 8-bit YUV 4:4:4 and plot 256 bins per plane with logarithmic heights to keep small counts visible. We scale each bin to three pixels and reserve the left margin for labels. We overlay the labels on the plots so we retain the video timing. We encode the first audio stream as AAC when present.

**Our commands**

We can reproduce the request from `P1` with the API running.

```sh
curl -fsS -F file=@videos/bbb_20s.mp4 http://localhost:8000/video/yuv-histogram -o /tmp/ex8.mp4
```

We use these equivalent commands inside the worker job directory, where we store the upload as `input` and our generated strip as `labels.png`.

```sh
ffprobe -v error -protocol_whitelist file -select_streams V:0 \
  -show_entries stream=codec_name,profile,width,height,pix_fmt,avg_frame_rate,bit_rate,duration:format=format_name,duration \
  -of json -o probe.json input

ffmpeg -hide_banner -nostdin -protocol_whitelist file -i input -i labels.png \
  -filter_complex '[0:V:0]format=yuv444p,histogram=display_mode=stack:components=7:levels_mode=logarithmic:level_height=108:scale_height=12,scale=768:720:flags=neighbor,setsar=1,format=yuv420p,pad=832:720:64:0[plots];[1:v]format=yuv420p[key];[plots][key]overlay[out]' \
  -map '[out]' -map '0:a:0?' -c:v libx264 -crf 18 -pix_fmt yuv420p -c:a aac yuv-histogram.mp4
```

**Our tests and verification**

We posted `videos/bbb_20s.mp4` through FastAPI TestClient with the real watcher running locally because Docker was offline. We saved the HTTP 200 response (801,713 bytes) as `/tmp/ex8.mp4`.

```sh
.venv/bin/python -m pytest -q -rs
ffprobe -v error -show_entries stream=codec_name,width,height,pix_fmt,duration,nb_frames,avg_frame_rate /tmp/ex8.mp4
ffmpeg -y -v error -ss 4.5 -i /tmp/ex8.mp4 -frames:v 1 evidence/ex8_yuv_histogram.png
```

We recorded 186 passes and one skip for the Docker-only battle test. In `tests/test_video.py` we checked missing (422), empty (400), oversized (413) and unreadable (400) uploads. We decoded all five frames of a solid red test clip and verified single peaks at Y=81, U=90 and V=240.

We confirmed 480 H.264 frames at 832×720, 24 fps and 20.000 seconds in yuv420p, plus 20.016 seconds of AAC audio. At 4.5 seconds we saw a broad Y distribution extending into the highlights and narrower U and V peaks near the center. We could read all three labels and distinguish the grayscale and chroma ramps below the plots.

![We extracted this frame from the returned MP4 at 4.5 seconds.](evidence/ex8_yuv_histogram.png)

### S2 MPEG-4 Lab — Exercise 9 — GOP Explorer

**Our exact prompt**

```text
Implement Exercise 9 — GOP Explorer in our existing S2 FastAPI project.



Create an endpoint `POST /video/gop` that accepts an uploaded video and returns JSON information about its frame structure using FFmpeg/ffprobe.



Requirements:

- Extract the frame sequence, including I, P and B frame types.
- Include the size of each frame in bytes.
- Provide frame counts by type.
- Support comparing videos encoded with different GOP configurations using FFmpeg options `-g` and `-bf`.
- Use `videos/bbb_20s.mp4` as our test input.
- Reuse the existing FastAPI and FFmpeg worker architecture.
- Add input validation and automated tests.
- Avoid modifying unrelated functionality.

Generate and verify at least two GOP configurations with different `-g` and `-bf` values. Record the actual commands and numerical results.



Update `PROMPTS.md` with the exact prompt, implementation, tests, commands and objective results. Use first-person plural ("we").



IMPORTANT: The assignment requires us to write part of the GOP explanation without AI assistance. Do NOT write, generate, paraphrase or suggest text for that personal explanation. Leave a clearly marked placeholder in `PROMPTS.md` for us to complete independently.



Do not commit or push changes.
```

**Our implementation**

We added `POST /video/gop` in `app/main.py` and the `VideoGOP` and `GOPFrame` response models in `app/schemas.py`. We accept one multipart `file` per request. We reuse `call_video_job` and submit one probe through `run_job(..., probe=True)` in `services/ffmpeg.py`. We select the first video stream excluding cover art.

We return `total_frames`, `counts` and a `frames` array in presentation order. We record a zero-based `index`, `type` from `pict_type` and integer `size_bytes` from `pkt_size`. We measure encoded packet bytes associated with each frame. We include zero counts for absent I, P or B types.

**Our commands**

We ran both encodes from `P1`. We padded the 640×359 source to 640×360 and selected video only.

```sh
ffmpeg -v error -i videos/bbb_20s.mp4 -map 0:V:0 -vf 'pad=ceil(iw/2)*2:ceil(ih/2)*2' -c:v libx264 -pix_fmt yuv420p -crf 18 -sc_threshold 0 -g 12 -bf 0 /tmp/bbb_g12_bf0.mp4
ffmpeg -v error -i videos/bbb_20s.mp4 -map 0:V:0 -vf 'pad=ceil(iw/2)*2:ceil(ih/2)*2' -c:v libx264 -pix_fmt yuv420p -crf 18 -sc_threshold 0 -g 48 -bf 3 /tmp/bbb_g48_bf3.mp4
```

We ran this probe in each worker job directory.

```sh
ffprobe -v error -protocol_whitelist file -select_streams V:0 \
  -show_entries frame=pict_type,pkt_size:format=format_name -of json -o probe.json input
```

We used FastAPI TestClient with the local watcher and real FFmpeg tools. We checked every returned frame against a separate full probe. We can repeat the comparison with the following commands.

```sh
PYTHONPATH=.:tests .venv/bin/python - <<'PY'
from conftest import load_watcher, Worker
import tempfile, os
from pathlib import Path
from fastapi.testclient import TestClient
from app.main import app
with tempfile.TemporaryDirectory() as d:
    os.environ['DATA_DIR']=d
    w=Worker(load_watcher(),d)
    for p in w.watcher.folders(d).values(): os.makedirs(p,exist_ok=True)
    w.thread.start()
    import subprocess,json
    try:
        for path in map(Path,['videos/bbb_20s.mp4','/tmp/bbb_g12_bf0.mp4','/tmp/bbb_g48_bf3.mp4']):
            r=TestClient(app).post('/video/gop',files={'file':(path.name,path.read_bytes())})
            r.raise_for_status()
            report=r.json()
            frames=report['frames']
            ref=json.loads(subprocess.check_output(['ffprobe','-v','error','-select_streams','V:0','-show_frames','-of','json',str(path)]))['frames']
            assert frames==[dict(index=i,type=f['pict_type'],size_bytes=int(f['pkt_size'])) for i,f in enumerate(ref)]
            print(path,len(frames),report['counts'],sum(f['size_bytes'] for f in frames),[f['index'] for f in frames if f['type']=='I'],frames[:3])
    finally: w.stop.set();w.thread.join()
PY
.venv/bin/python -m pytest -q -rs
```

**Our measurements**

| Input | Frames | I | P | B | Sum of packet bytes | First three frames (type, bytes) |
|---|---:|---:|---:|---:|---:|---|
| Original | 480 | 5 | 475 | 0 | 3,779,154 | I 794, P 74, P 52 |
| `-g 12 -bf 0` | 480 | 40 | 440 | 0 | 4,161,655 | I 738, P 20, P 25 |
| `-g 48 -bf 3` | 480 | 10 | 138 | 332 | 2,869,250 | I 804, B 19, B 96 |

We observed I frames at indices 0, 120, 240, 285 and 378 in the original. We recorded indices 0 through 468 in steps of 12 for the first encode and 0 through 432 in steps of 48 for the second. We matched all 1,440 frame records against the full probes.

**Our automated tests**

We added tests in `tests/test_video.py` for two 96-frame clips, checking the sequence, byte sizes, I-frame positions, totals and type counts. We checked missing uploads (422), oversized uploads (413), and empty, unreadable or audio-only files (400). We also tested empty frame lists and unavailable packet sizes (400). We recorded 192 passes and one skip for the container-only battle test.

**Our personal GOP explanation**
If we take a look at the results, we can observe some differences in the final sizes depending on their configuration. To begin with, if we compare the first configuration with the second one, we can see that their final sizes differ, and that the original uses fewer independent frames than the second one. This is related because using more predicted frames can result in smaller data sizes because we have to store the prediction and the residual, which doesn't guarantee a reduction in data size, but it makes it more likely that we end up storing less. For the last configuration, we get an even smaller data size, and we can see that most of the frames were B-frames. For the same reasoning as before, it makes sense that the final size is smaller than the first personalized one, and compared with the original one, it also makes sense that it's smaller because both use frames that are based on prediction, but this time most of them can get the prediction based on previous and future frames since we are using B-frames, which makes it more likely that the prediction is better and the residual is smaller, resulting in a final data size that is more compressed.

## Exercise 10 — Prompt Battle

### Objective

We compared two AI coding agents, OpenAI Codex and Google Antigravity (Gemini), by asking them to implement the same endpoint using exactly the same prompt.

We created two independent Git branches from the same starting point:

- `s2-battle-codex`
- `s2-battle-antigravity`

This allowed us to compare their implementations without mixing their changes.

### Original prompt

> Implement a new endpoint `POST /video/audio-info` in our existing FastAPI project.
>
> The endpoint must accept an uploaded MP4 video and return JSON containing:
> - The total number of audio tracks.
> - For each audio track: stream index, codec name, number of channels, sample rate (Hz), and bitrate (bits per second).
>
> Use ffprobe and follow the existing FastAPI + FFmpeg worker architecture and project conventions.
>
> Requirements:
> - Validate invalid or unsupported uploads.
> - Return an empty track list if the uploaded video has no audio.
> - Add automated tests.
> - Do not modify unrelated functionality.
> - Do not commit or push changes.
> - Do not update PROMPTS.md or create documentation files. We will document and compare both implementations separately.

### Results comparison

| Criterion | Codex | Antigravity |
|---|---|---|
| Endpoint implemented | Yes | Yes |
| Docker tests passed | 196 | 207 |
| Implementation lines added | 55 | 58 |
| Test lines added | 59 | 136 |
| Total lines removed | 4 | 1 |
| Manual fixes required | None reported | None reported |
| Agent errors | None reported | Temporary HTTP 503 |
| Multiple audio tracks | Supported | Supported |
| Videos without audio | Supported | Supported |
| Input validation | Implemented | Implemented |
| Error handling tests | Basic coverage | More extensive coverage |

The line counts represent additions in the Git diff, not the total size of the final source files.

### Verification

We executed the complete test suite using Docker for both implementations:

```bash
docker compose run --build --rm tests python -m pytest -q --no-cov
```

Codex passed 196 tests, while Antigravity passed 207 tests.

We also verified Antigravity's endpoint manually using `bbb_multitrack.mp4`. The response correctly identified three audio streams:

| Codec | Channels | Sample rate | Bitrate |
|---|---|---|---|
| AAC | 1 | 48000 Hz | 64850 bps |
| MP3 | 2 | 48000 Hz | 96081 bps |
| AC3 | 2 | 48000 Hz | 192000 bps |

The output matched the information previously obtained using ffprobe.

### Agent errors and corrections

Codex completed the implementation without reporting errors requiring manual corrections.

Antigravity encountered a temporary HTTP 503 error because the selected AI model had no available server capacity. The agent subsequently continued and completed the implementation.

Neither implementation required manual code corrections during our verification. We did not record precise elapsed fixing times.

### Verdict

Both AI agents successfully implemented the requested endpoint and passed the automated tests.

Codex produced a slightly more compact implementation, with fewer lines of code and tests.

Antigravity added more extensive test coverage, including invalid file formats, missing metadata, malformed ffprobe responses and worker errors.

We considered Antigravity the better implementation for this exercise because it covered more edge cases and error situations, while maintaining the expected functionality. However, Codex also produced a valid and more concise solution.