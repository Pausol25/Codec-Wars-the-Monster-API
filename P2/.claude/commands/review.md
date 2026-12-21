---
description: Review the current branch as a sceptical engineer, without editing
argument-hint: "[base branch]"
---
Review the diff between this branch and $ARGUMENTS (default: `origin/main`). Do not edit files.

Look for, in this order: wrong output, unsafe input reaching FFmpeg or the file system, races
between API and worker, files never deleted, rules of `AI_CONTEXT.md` that are broken, tests
that would pass with the feature broken.

For each finding give file:line, an input that triggers it, and how sure you are. Run the code
to confirm it when you can. If something is fine, do not pad the review with it.
