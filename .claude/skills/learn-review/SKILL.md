---
name: learn-review
description: Run a short review-only session over subskills that are due for spaced review, with no new material, and record the results. Use when the user wants to review, do their reviews, clear what is due, or be quizzed on what they have already learned, e.g. "/learn-review", "/learn-review cpp", "quiz me on what's due".
argument-hint: "[node id or topic name to review within; omit for the whole tree]"
---

# Review session

Retrieval practice on material already learned. `/learn` opens each session
with at most three reviews, which is not enough once many leaves are done; this
skill works through the rest. It teaches nothing new.

Run every command from the repository root.

## 1. Pick the items

- Resolve the scope. No argument means the whole tree. Otherwise treat
  `$ARGUMENTS` as a node id; if that fails, run `python3 tools/tree.py list`
  and match it against titles.
- `python3 tools/tree.py due --limit 12 [--under <id>]`. Slipped subskills
  come first; keep that order for them, then interleave the rest: take the
  next item from each leaf in turn, in the order `due` gave, so that
  consecutive questions come from different leaves where possible.
- If nothing is due, say so, name the next session
  (`python3 tools/tree.py next`) and stop.

Tell the user how many questions are coming and that they can stop at any time.

## 2. Ask

Write the brief out first, under the label "Session brief": that this is a
review session, and the items with their leaves and levels. Then invoke the
`tutor` skill and use only its "Levels" and "Reviews" sections and
the question rules of its "Teaching loop". "Reviews" says what a review
question looks like for each kind of subskill, including proofs and formal
proofs, and what a pass and a fail do to the level; the same rule applies to
the reviews that open a `/learn` session.

- One question per item, unaided, one at a time. Before the first question on
  a leaf, run `python3 tools/tree.py show <leaf id>` for the subskill's
  unaided checks so far, and read the "To re-test" section of the leaf's
  `notes.md` if it has one; prefer a question that hits what is listed there.
- After a fail, move on. Do not start teaching. If one leaf fails two or more
  items, or a done leaf has slipped, suggest `/learn <id>` for it afterwards;
  a bare `/learn` offers a slipped leaf first.

## 3. Record as you go

After each answer:

- Pass: `python3 tools/tree.py record <leaf id> <subskill number> --unaided`.
  For a slipped subskill below 3, record `3 --unaided` instead: the pass is
  one unaided check. For a subskill at 3, read the output: when it reports two unaided checks in
  a row, run it again with level 4. A pass lengthens the wait before the
  subskill is due again.
- Fail: `python3 tools/tree.py record <leaf id> <subskill number> <lower
  level>`, without `--unaided`. The lower level is the one the tutor's
  "Levels" section gives for a failed check.
- The first time a leaf comes up, `python3 tools/tree.py log <leaf id> --kind
  review`. It prints the log's path; a review log left open on that leaf by
  an interrupted session is closed first, and one opened earlier today is
  used again. Append each exchange under `## Covered`, the heading a `/learn`
  log uses: the question, the
  user's answer in their own words, pass or fail, and any level change with
  the evidence.

## 4. Close

Close when the items run out or the user stops. Then:

1. `python3 tools/tree.py close <leaf id>` for every leaf reviewed.
2. `python3 tools/tree.py check`.
3. Run the `scribe` agent once with the ids of every leaf reviewed.
4. Run `git -C tree status --short` and add only what the review wrote: the
   directory of each leaf reviewed and each `notes.md` the scribe rewrote,
   with `git -C tree add <paths>`. If anything else is changed or untracked,
   leave it out and say so. Then `git -C tree commit -m "feat: log review"`.
   Do not push; say that the commit is local.
5. Report in a few lines: how many passed, which levels moved, which leaves
   have slipped, and how many items are still due.

The recording rules of `/learn` apply: only what the user demonstrated, with
their own words as the evidence.
