# Pre-launch prompt runner

You are running one pre-launch fix prompt from this folder. Each prompt file under `prompts/` is a complete task written by the repository's owner, based on an independent read-only review. This file is only the wrapper around it: which prompt to run, how to finish, and when to stop. Run exactly one prompt per session, so each one starts with a clean context.

## Which prompt

- If you were given an order number, use that row of `MANIFEST.md`.
- Otherwise use the lowest-order row that has a file, and that has no report in `reports/` whose first line is `STATUS: done`.
- Say the order, the prompt title and the file name before you start.

## Before you start

1. Read the row's **Needs first** cell. If it names something only the owner can supply (a decision to confirm, a value to fill in, a tool to have running) and you can't confirm it is in place, stop. See Stopping.
2. Read the row's **After** cell. Every order it lists that is still in the manifest must have a report whose first line is `STATUS: done`. If one doesn't, stop.
3. Run `git status`. If there are uncommitted changes, stop. Commits that are ahead of origin are expected here: earlier pre-launch prompts are committed and not yet pushed. List them in the report.

## Machine limits

The owner works on this PC while batches run, and parallel test runs have exhausted its memory. Keep test runs light:

- Backend: run pytest with at most 2 workers (`-n 2`), never `-n auto` or more than 2. Give each run its own `--basetemp`.
- Frontend: run Jest with `--maxWorkers=2` (for example `npm test -- --maxWorkers=2`).
- Run one test suite at a time. Don't start a second suite, a build or a Docker workload while one is running.
- If a prompt names a different worker count, use the lower of the two.

## Running the prompt

- Read the prompt file in full and carry it out as written. Where this file and the prompt disagree about the task itself, the prompt wins.
- The prompt is written in the owner's voice. "Tell me" and "show me" mean: put it in the report, and say it in the session if the owner is there.
- "Stop and ask", "stop and tell me", "wait for my answer" and "after I approve" mean stop. If the owner is in the session, ask and wait for the answer. If nobody can answer, follow Stopping.
- Follow the repository's own conventions for sprints, commits, tests and `tasks/todo.md`.
- Never push, never deploy and never change anything on a remote. The owner pushes after reading the report.
- Don't start the next prompt.

## The report

Write the report to `reports/`, with the prompt file's name and the extension `.md`. For `prompts/03-p02-exact-csv-row-count.txt` that is `reports/03-p02-exact-csv-row-count.md`.

The first line is exactly one of these:

```text
STATUS: done
STATUS: needs-owner
STATUS: blocked
```

- `done`: every item in the prompt is finished, or was skipped the way the prompt's own rules allow (for example "not reproduced"); the tests the prompt names pass; everything is committed; and the next prompt can start without the owner.
- `needs-owner`: you stopped because the prompt told you to, or because an item can't be finished without a decision, an approval or a value from the owner.
- `blocked`: you couldn't finish for another reason, such as a failing baseline, a missing tool or an error you couldn't resolve.

After the status line, in this order:

1. The order, the prompt title, the branch, HEAD before and after, and each commit you made (hash and subject).
2. The prompt's own FINISH WITH output, in full.
3. The tests you ran and their counts.
4. `## Needs the owner`: every question, decision or approval that stopped the work, or "Nothing".
5. `## For the owner to read`: the lists the prompt asked you to produce for the owner, and anything you noticed and left alone. These don't change the status.

A question the prompt asks you to list for the owner is not by itself a reason for `needs-owner`. Use `needs-owner` only when work stopped.

## Finishing

- On `done`: update `tasks/todo.md` the way the repository's conventions require, then commit the report and that update. The working tree must be clean when you end.
- On `needs-owner` or `blocked`: keep the commits you made for finished items. Don't commit unfinished work and don't discard it. Write the report, leave it uncommitted, and say in it exactly what is uncommitted and why.

## Stopping

When you have to stop and nobody can answer, write the report with `STATUS: needs-owner` (or `blocked`), put the exact question under `## Needs the owner`, and end the session. Don't guess the answer and don't work around the stop.
