---
name: learn-status
description: Show where the learn tree stands - the whole tree or one subtree with rolled-up progress, the next session, subskills due for review, and notes that are out of date. Use when the user asks for learning status, progress, an overview of the tree, or what is next or due, e.g. "/learn-status", "/learn-status cpp", "how far am I through C++?". It only reports; /learn starts a session.
argument-hint: "[node id or topic name; omit for the whole tree]"
---

# Learn status

Read-only. Do not change any file under `tree/`.

1. Resolve the scope. No argument means the whole tree. Otherwise treat
   `$ARGUMENTS` as a node id; if that fails, run `python3 tools/tree.py list`
   and match it against titles, asking only if it is ambiguous. If nothing
   matches, say so and show the roots from `list`; do not guess.

2. Run `python3 tools/tree.py status [id]`, adding `--depth 2` when the scope
   is the whole tree, and `git -C tree status -sb`. The first line of the git
   output says whether commits are waiting to be pushed (`ahead N`); every
   further line is an uncommitted file. A first line that names no upstream
   means the branch has none, so nothing has been pushed from it.

3. Show the user the tree section of the output verbatim in a code block. The
   user does not see command output, so it must be in your reply. Drop the id
   column if lines would wrap.

4. Below it, in a few short lines:
   - leaves done / active / planned, and sessions logged;
   - the next session, by title, and that `/learn` starts it. If `status`
     shows a focus list, name the focus nodes; if it shows the first blocked
     leaf instead of a next session, say what that leaf is waiting for;
   - reviews due: how many, and the most overdue few by title. `/learn` opens
     with three of them; if more than about ten are due, point to
     `/learn-review`. Do not quiz them here;
   - slipped leaves: done leaves where a review dropped a subskill below
     target. They stay done; `/learn-review` asks them first;
   - open logs: sessions that ended without closing. `/learn` on that leaf
     closes them;
   - leaves whose notes are out of date, if any, with an offer to run the
     scribe on them;
   - if `tree/` has uncommitted changes, say how many files, and say if
     commits are waiting to be pushed, or the branch has no upstream:
     sessions commit locally and never push, so the backup is the user's
     `/learn-push`;
   - if `tree/` is on a branch other than `main`, name it: sessions commit to
     the branch that is checked out.

   Leave out any line that has nothing to report.

5. When the user asks how long things are taking, how far the plan reaches,
   or whether leaves are the right size, run `python3 tools/tree.py pace
   [id]` and show its table in a code block. It reports minutes per subskill
   only over finished leaves, so say how many that is before drawing a
   conclusion from it, and compare the figure with the budgets `/learn-plan`
   sizes leaves by: about ten minutes for a short answer, thirty to forty-five
   for a paper proof, an hour or more for a formal proof.

If the user asked about one topic in particular ("how am I doing on classes?"),
also run `python3 tools/tree.py show <id>` and, if that node has a `notes.md`,
read its "Where things stand" and "To re-test" sections and summarize them.
Report what the files say; do not estimate progress yourself.
