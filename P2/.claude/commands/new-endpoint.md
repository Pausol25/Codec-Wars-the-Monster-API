---
description: Add an endpoint to the monster API following the project rules
argument-hint: <what the endpoint must do>
---
Add this endpoint: $ARGUMENTS

1. Read `AI_CONTEXT.md` and find what can be reused in `services/`.
2. Try the FFmpeg command by hand on a small `lavfi` clip and check the result with ffprobe.
3. Write the logic in `services/`, the route in `app/main.py`, the model in `app/schemas.py`.
4. Test the real output, a clip without audio, odd dimensions and invalid input.
5. Run the whole suite, then add the entry to `AGENT_LOG.md`.

Stop and ask if the request contradicts a project rule.
