---
name: prelaunch-next
description: Run the next pre-launch fix prompt from tasks/prelaunch, or the one whose order number is given.
argument-hint: "[order]"
disable-model-invocation: true
---

Read `tasks/prelaunch/RUNNER.md` and follow it exactly, for one prompt.

Order requested: $ARGUMENTS

If no order number appears above, choose the next prompt the way RUNNER.md describes. The owner is present in this session, so where the prompt says to ask, ask and wait for the answer.
