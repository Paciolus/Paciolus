# Pre-launch prompt queue

The pre-launch fix prompts, one file each, with the order to run them in. They come from the doc "Paciolus: pre-launch fix prompts for Claude Code" as it stood on 22 December 2026. `tasks/todo.md` lists the queue; the prompt text lives only here.

| File or folder | What it is |
| --- | --- |
| `MANIFEST.md` | The run order, and what each prompt needs before it runs |
| `prompts/` | One prompt per file, exactly as written in the doc |
| `RUNNER.md` | The rules every run follows: one prompt per session, a report at the end, no push |
| `reports/` | One report per finished prompt. The first line is its status |
| `run_batch.py` | Runs a range of prompts unattended, one fresh session each |
| `logs/` | Raw output of batch runs. Git ignores it |

## Set up, once

1. Unzip into the repository root. It adds `tasks/prelaunch/` and two folders under `.claude/skills/`.
2. In Claude Code, run `/prelaunch-setup`. It adds the queue to `tasks/todo.md` in that file's format and commits the new files.

## Run one prompt

Start a fresh Claude Code session and type:

```text
/prelaunch-next
```

It picks the next unfinished prompt, runs it, writes the report and commits. `/prelaunch-next 15` runs a particular order. Read the report, then push.

## Run several unattended

```text
python tasks/prelaunch/run_batch.py --check
python tasks/prelaunch/run_batch.py --from 1 --to 12 --dry-run
python tasks/prelaunch/run_batch.py --from 1 --to 12
```

Each prompt gets its own Claude Code session. The batch stops at the first prompt that doesn't end with `STATUS: done`, and before any row whose Run cell is `you`. Run the same command again to carry on from where it stopped. `python tasks/prelaunch/run_batch.py 15 16 18` runs exactly those orders.

When a prompt stops with a question, the script prints a `claude --resume` command. Use it to answer in the same session; that session then finishes the prompt and commits.

### What a batch run is allowed to do

- It runs Claude Code in auto permission mode with nobody to ask: anything that would have needed your approval is refused, and the run carries on.
- `git push` is denied for the session, and the script stops if the remote branch moves. That is a guard, not a guarantee, so look at the remote if a run reports it.
- It needs Claude Code 2.1.259 or later. `--check` tells you.
- Nothing is pushed or deployed. You push after reading the reports.

## Rows that need you

`MANIFEST.md` marks these `you` and says why: a decision to confirm, a value to fill in, Docker to start, or a planned pause for your approval. Run them with `/prelaunch-next`, or change the Run cell to `batch` once you've supplied what the row needs.

## Changing the queue

- A new prompt: save it under `prompts/`, put the file name in its row and change Run from `waiting`.
- A prompt you move to post-launch: delete its row. The clean-up rows wait for every earlier row still listed.
- A prompt changed in the doc: replace its file here. The doc and these files are separate copies.
