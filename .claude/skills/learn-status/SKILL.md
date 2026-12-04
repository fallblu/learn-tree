---
name: learn-status
description: Show where the learn tree stands - the whole tree or one subtree with rolled-up progress, the next session, subskills due for review, and notes that are out of date. Use when the user asks for learning status, progress, an overview of the tree, or what to learn next, e.g. "/learn-status", "/learn-status cpp", "how far am I through C++?".
argument-hint: "[node id or topic name; omit for the whole tree]"
---

# Learn status

Read-only. Do not change any file under `tree/`.

1. Resolve the scope. No argument means the whole tree. Otherwise treat
   `$ARGUMENTS` as a node id; if that fails, run `python3 tools/tree.py list`
   and match it against titles, asking only if it is ambiguous.

2. Run `python3 tools/tree.py status [id]` and
   `git -C tree status --short | wc -l`.

3. Show the user the tree section of the output verbatim in a code block. The
   user does not see command output, so it must be in your reply. Drop the id
   column if lines would wrap.

4. Below it, in a few short lines:
   - leaves done / active / planned, and sessions logged;
   - the next session, by title, and that `/learn` starts it;
   - reviews due: how many, and the most overdue few by title. `/learn` works
     these in automatically, so do not offer to quiz them here;
   - leaves whose notes are out of date, if any, with an offer to run the
     scribe on them;
   - if `tree/` has uncommitted changes, say how many files, since learning data
     is only backed up once committed and pushed from inside `tree/`.

   Leave out any line that has nothing to report.

If the user asked about one topic in particular ("how am I doing on classes?"),
also run `python3 tools/tree.py show <id>` and, if that node has a `notes.md`,
read its "Where things stand" and "To re-test" sections and summarize them.
Report what the files say; do not estimate progress yourself.
