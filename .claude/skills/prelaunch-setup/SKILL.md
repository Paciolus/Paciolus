---
name: prelaunch-setup
description: One-time setup of the pre-launch prompt queue in tasks/prelaunch. Registers the queue in tasks/todo.md and commits the new files.
disable-model-invocation: true
---

I've just unzipped a set of files into this repository: `tasks/prelaunch/`, `.claude/skills/prelaunch-next/` and `.claude/skills/prelaunch-setup/`. They hold the pre-launch fix prompts (one file each), a manifest with the run order, a runner protocol and a batch script. Set them up and change nothing else in the repository.

1. Run `git status` and confirm the only uncommitted changes are those new files. If there is anything else, stop and tell me.
2. Read `tasks/prelaunch/README.md`, `MANIFEST.md` and `RUNNER.md`.
3. Read `tasks/todo.md` and the conventions that govern it (CLAUDE.md, tasks/PROTOCOL.md). Add the queue to `tasks/todo.md` in that file's existing format: one entry per manifest row, in order, each naming its prompt file and what it needs first. Don't paste prompt text into `tasks/todo.md`; the files hold it. List rows marked `waiting` as waiting.
4. Check whether anything in the repository objects to the new files: commit hooks, lint and type-check scope, documentation guards, file inventories, coverage rules. Don't change application code. If a check needs the new folder registered or excluded, make that one change and tell me what it was.
5. Run `python tasks/prelaunch/run_batch.py --check` and `python tasks/prelaunch/run_batch.py --list`. Fix nothing; show me the output.
6. Commit, following the repository's conventions. Don't push.

Finish with: what you added to `tasks/todo.md`, any registration or exclusion you made in step 4, the commit hash, and the output from step 5.
