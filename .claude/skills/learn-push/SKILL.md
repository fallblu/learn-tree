---
name: learn-push
description: Push the learning data in tree/ to its private remote, after checking that the tree is valid and everything is committed. Only the user starts it, with "/learn-push".
disable-model-invocation: true
---

# Learn push

Back up `tree/`. The other learn skills commit there and never push; this is
the one that does. It pushes the data repository only, never the outer one,
and never forces.

Run every command from the repository root.

1. Run `python3 tools/tree.py check`. If it reports problems, show them and
   stop: a broken tree is fixed before it is backed up.

2. Run `git -C tree status -sb`.
   - Uncommitted files: list them and stop. Do not commit them here. An open
     log means a session did not finish (`python3 tools/tree.py status` names
     it); `/learn` or `/learn-review` on that leaf closes and commits it.
     Anything else, ask the user what it is.
   - No upstream for the branch: say so, and ask before
     `git -C tree push -u origin <branch>`.
   - Nothing ahead of the upstream: say the data is already backed up, and
     stop.

3. Show what will go: `git -C tree log --oneline @{u}..HEAD`.

4. Run `git -C tree push`. If it is rejected because the remote has commits
   this copy lacks, stop and show the message; do not pull, rebase or force
   without the user saying which.

5. Run `git -C tree status -sb` again and report in one or two lines: how many
   commits went, and that the branch is level with its upstream.
