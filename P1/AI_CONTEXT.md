# AI Context

## Project overview

This project is a FastAPI application developed for the JPEG lab (P1). We are now extending it for the MPEG-4 lab (S2), adding new endpoints to process videos using FFmpeg.

The project is written in Python and uses Docker Compose.

## Project structure

- `app/main.py`: contains the API endpoints.
- `app/schemas.py`: contains the data models.
- `services/`: contains the functions used by the endpoints.
- `services/ffmpeg.py`: handles communication with FFmpeg.
- `ffmpeg/watcher.py`: processes FFmpeg jobs.
- `tests/`: contains the automated tests.

## How FFmpeg works

The API and FFmpeg run in separate Docker containers.

They communicate through a shared volume (`/data`). When an endpoint needs FFmpeg, the API creates a job in `/data/jobs`. The FFmpeg watcher processes it and writes the result in `/data/done`, where the API can retrieve it.

The default timeout is 30 seconds.

## Coding conventions

- Keep the existing project structure.
- Add new endpoints in `app/main.py`.
- Put processing functions in `services/`.
- Reuse existing functions when possible.
- Follow the same style as the existing code.
- Add comments when necessary.
- Do not modify unrelated parts of the project.

## Testing

We use pytest to test the application.

The tests are in the `tests/` folder. API tests are mainly in `tests/test_api.py`.

To run all tests from the `P1` directory:

```bash
docker compose run --build --rm tests
```

New endpoints should have tests to check that they work and handle invalid inputs.

## Other considerations

- Use Python for the implementation.
- Use the existing FFmpeg container for video processing.
- Do not upload video files to GitHub.
- Document AI prompts and results in `PROMPTS.md`.