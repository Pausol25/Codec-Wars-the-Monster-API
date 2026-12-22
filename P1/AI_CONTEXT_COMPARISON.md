# Exercise 1 — AI Context Comparison

## Objective

The goal was to check whether giving an AI coding agent information about the project helps it implement a new feature.

We used Codex for both tests and asked it to implement the same endpoint, which returns video metadata using ffprobe.

## Tests

**Test A — Without context**

We asked Codex to implement the endpoint without providing `AI_CONTEXT.md`.

Codex created `POST /video/info`, added tests and used the existing FFmpeg worker.

Docker verification: 155 tests passed.

**Test B — With context**

We created `AI_CONTEXT.md` explaining the project structure, coding conventions, FFmpeg communication and testing.

We started a new Codex conversation and gave it the same task, this time providing the context file.

Codex implemented the endpoint again, using the existing FFmpeg worker.

Docker verification: 158 tests passed.

## Comparison

| Aspect | Without context | With context |
|---|---|---|
| Endpoint works | Yes | Yes |
| Video properties returned | 8 | 8 |
| Tests passed | 155 | 158 |
| Failed tests | 0 | 0 |
| FFmpeg worker reused | Yes | Yes |
| Error handling | General ValueError | Specific InvalidVideo exception |
| PROMPTS.md updated by Codex | No | Yes |

Both implementations worked and followed the existing project architecture.

The version with context used a more specific exception for invalid videos and added more tests for missing metadata and errors. It also updated `PROMPTS.md`.

However, the version without context had some advantages, such as checking alternative fields when FPS or bitrate information was missing.

The number of passing tests is different because the two implementations created different tests, not because one version failed tests from the other.

## Conclusion

Providing context helped Codex follow some of the project conventions, especially regarding documentation and error handling.

However, both versions produced working implementations, and the version with context was not better in every aspect.

We decided to keep the version with context as the starting point for the final endpoint, while reviewing the differences before integrating it into the S2 branch.