---
name: learn-audit
description: Review the learn-tree tooling and the planned tree for defects, and write the findings to tree/REVIEW-<date>.md as numbered items for approval. Changes nothing else. Only the user starts it, with "/learn-audit".
argument-hint: "[tooling | a root or node id | omit for both repositories]"
disable-model-invocation: true
---

# Learn audit

A review for approval. It writes one file, `tree/REVIEW-<date>.md`, and
changes no other tracked file in either repository: no fix, no commit, no
`record`. Running the tests and `tree/lean/check` may leave ignored build
output (`__pycache__`, `.lake/`); everything else it creates goes in a scratch
directory outside both repositories. The user approves items by number
afterwards, and fixing them is separate work.

Run every command from the repository root.

## 1. Scope

The argument is `$ARGUMENTS`.

- `tooling`: this repository only (`tools/tree.py`, the tests, the skills,
  the agents, settings, CI, README, CLAUDE.md) and the scripts in
  `tree/lean/`.
- A node id or title: the data under that node only.
- No argument: both, except while the tree has fewer than ten closed session
  or review logs (`grep -rlx 'state: closed' tree --include='*.md' | grep -c
  /sessions/`). Until then a plan that has not been used is audited only on
  request: audit the tooling, say so in the file's first paragraph, and say
  that a root or node id as the argument audits its data.

## 2. Read the earlier reviews

List `tree/REVIEW-*.md` and read the latest in full; skim the ones before it
for items it says are still open.

- Each area has a letter series (T for `tools/tree.py`, U for the tutor skill,
  and so on; the latest review shows them all). Keep the series and continue
  the numbers, so that an approval such as "approve T32-T34, skip D13" is
  unambiguous across every review file. A new area gets a new prefix. With
  no earlier review, choose the prefixes, start each at 1 and list them in
  the file's first paragraph.
- Each review file has a **Status** paragraph under its title, updated
  whenever approved items are implemented: which items are done, which were
  skipped. Take those as stated. Every other earlier item in scope gets its
  state checked now: done, partly done, still open, or no longer applies,
  with how you know. Do not repeat its text.

## 3. Tooling

Read every file in full, not excerpts. For each suspected defect in
`tools/tree.py`, reproduce it on a throwaway tree:

```bash
LEARN_TREE=<scratch dir>/tree python3 tools/tree.py ...
```

The scratch directory is the session's scratchpad if it has one, otherwise
`mktemp -d`. Never test against the real `tree/`. Run `python3 -m unittest discover tests`
and say how many tests there are and whether they pass. For the skills and
agents, look for rules that contradict each other or CLAUDE.md, steps that
cannot be carried out as written, and cases the text does not cover.

## 4. Data

Run `python3 tools/tree.py check --lint` and `list --depth 1` first, and
build the table of leaves and subskills by root.

Every `node.md` in scope is read in full by someone. When the scope is more
than about sixty nodes, split it into areas (one root each; a large root by
its top-level branches) and give each area to one `plan-reviewer` agent, at
most three running at a time. Tell each one its node ids, the earlier items in
its area whose state it must check, its letter series with the next free
number, and how many Lean files it may check (six is enough when it puts many
probes in one file). Below that size, do the reading yourself against the
same rules.

Lean with Mathlib takes several gigabytes a process, and a machine that runs
out of memory kills the whole session. `tree/lean/check` and
`tree/lean/check-names` take a lock, so only one of them runs Lean at a time
whoever calls it. Run any other Lean command (`lake env lean`, `lake build`)
the same way, as `flock tree/lean/.lake/learn-check.lock <command>`, one at a
time and never in the background. Write each reviewer's report to the scratch
directory as soon as it arrives, so that a crash loses nothing that was
finished.

Before using what a reviewer returns, re-run its headline claims yourself:
the ones that would go in "What I would do first". Say which you re-ran and
that the rest is the reviewers' work.

## 5. Marks

Every item carries a priority and a confidence.

- Priority: **H** blocks or distorts normal use, **M** worth doing, **L**
  polish.
- Confidence: **V** verified, and the item says how (compiled with
  `tree/lean/check`, ran, reproduced on a throwaway tree, derived, confirmed
  by a script); **J** judgement; **U** from memory and unverified.

A toolchain that is not installed cannot give a V. Say at the top which were
available, with versions. Never mark V what was only read.

## 6. Write the file

`tree/REVIEW-<today>.md`, with the date from `date +%F`, or `-2`, `-3` if
today's exists. Sections, in this
order, leaving out any that the scope makes empty:

1. Title, then `Status: nothing approved yet.`, then a paragraph saying that
   this is a list for approval, that nothing was changed to write it, how
   the numbers continue the earlier files, and what the marks mean.
2. **How it was checked**: what was read, what was run, which toolchains,
   what was delegated and what was re-run.
3. **The tree in numbers**: leaves and subskills by root, logs so far, what
   `check` and `check --lint` print.
4. **What I would do first**: at most ten items or groups of items, by
   number, a sentence each.
5. **Part 1: tooling**, one section per series. Each has "State of the
   earlier items", then the new items under "Defects" and "Design".
6. **Part 2: data, cross-cutting**: what holds across roots.
7. **Part 3: data, area by area**. Each area has "State of the earlier
   items", "New findings" under headings that say what kind they are, and
   "Checked and found sound".

An item is its number, its marks, what is wrong with the node id or
`file:line`, the evidence, and the change proposed, in a few lines. One
defect is one item; the same defect in twenty leaves is one item with a list.
"Checked and found sound" matters: it tells the user what was looked at and
needs no decision.

Do not commit the file. Until it is committed, the session skills leave it
out of their commits, and `/learn-push` stops on it.

## 7. Report

In the reply: the path, the count of new items by priority, the list from
"What I would do first", how to approve ("approve T32-T34, skip D13"), and
how to commit the file once it has been read:
`git -C tree add REVIEW-<date>.md && git -C tree commit -m "docs: add the
review of <date>"`. Implement nothing until the user approves.

Whoever implements approved items updates the file's Status paragraph in the
same work ("Status: T46-T48, DL27 done (2026-12-05); D19 skipped.") and
commits it in `tree/`, so that the next audit need not rediscover what was
done.
