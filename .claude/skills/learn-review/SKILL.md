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
  come first; keep that order for them, then shuffle the rest so that
  consecutive questions come from different leaves where possible.
- If nothing is due, say so, name the next session
  (`python3 tools/tree.py next`) and stop.

Tell the user how many questions are coming and that they can stop at any time.

## 2. Ask

Invoke the `tutor` skill and use only its "Levels" section, step 1 of its
"Opening", and the question rules of its "Teaching loop".

- One question per item, unaided, one at a time. Before the first question on
  a leaf, read the "To re-test" section of its `notes.md` if it has one and
  prefer a question that hits what is listed there.
- Pass: the level holds. A pass never raises a level here, except that a
  level-3 subskill passing unaided has its second, delayed check and goes
  to 4.
- Fail: lower the level by the tutor's rule, give the correct answer in a
  sentence or two, and move on. Do not start teaching. If one leaf fails two
  or more items, suggest `/learn <id>` for it afterwards.

## 3. Record as you go

After each answer:

- `python3 tools/tree.py record <leaf id> <subskill number> [new level]`,
  omitting the level when it held.
- The first time a leaf comes up, `python3 tools/tree.py log <leaf id> --kind
  review`. Append each exchange under `## Covered`: the question, the user's
  answer in their own words, pass or fail, and any level change with the
  evidence.

## 4. Close

Close when the items run out or the user stops. Then:

1. `python3 tools/tree.py close <leaf id>` for every leaf reviewed.
2. `python3 tools/tree.py check`.
3. Run the `scribe` agent once with the ids of every leaf reviewed.
4. `git -C tree add -A`, then `git -C tree commit -m "feat: log review"`. Do
   not push; say that the commit is local.
5. Report in a few lines: how many passed, which levels moved, which leaves
   have slipped, and how many items are still due.

The recording rules of `/learn` apply: only what the user demonstrated, with
their own words as the evidence.
