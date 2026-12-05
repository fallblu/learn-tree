# Learn tree

This repository is a personal record of everything learned, being learned, or
planned, organized as one tree of topics under `tree/`. Four project skills
work on it: `/learn-plan` (lay out or revise a curriculum), `/learn` (run one
tutoring session and record the result), `/learn-review` (re-test what is due)
and `/learn-status` (show progress). The teaching method itself is the `tutor`
skill, which `/learn` and `/learn-review` invoke.

## Two repositories

This repository holds the tooling and is public. `tree/` is ignored here and is
its own git repository with a private remote, because it holds personal
progress and session logs. Commit learning data with `git -C tree ...`; never
add anything under `tree/` to this repository. `/learn`, `/learn-review` and
`/learn-plan` make one local commit in `tree/` when they finish and never push.

Run commands from the repository root; do not `cd` into `tree/`.

## Layout

Every topic is a directory containing a `node.md`. Nesting directories nests
topics. A node with child nodes is a **branch**; a node without is a **leaf**.
A leaf is the unit that is assessed and marked done. A leaf of short-answer
subskills is sized for one session of about ninety minutes; a leaf of proofs
or formal proofs follows one section of its source and takes several.

```
tree/cpp/node.md                                                    branch
tree/cpp/core-language/node.md                                      branch
tree/cpp/core-language/classes-and-ownership/classes/node.md        leaf
tree/cpp/core-language/classes-and-ownership/classes/sessions/2026-12-04.md   log
tree/cpp/core-language/classes-and-ownership/classes/work/          exercise files
tree/cpp/core-language/classes-and-ownership/classes/notes.md       written by the scribe
tree/focus.yaml                                                     optional focus list
tree/lean/                                                          shared Lean project
```

Directories named `work` or `sessions`, and hidden directories, never hold
nodes; the tool does not look inside them. A directory without a `node.md`
directly under `tree/` (such as a shared project for a proof assistant) is not
part of the tree.

## node.md

Frontmatter, then a short prose body (scope for a leaf, summary for a branch).

```yaml
---
id: cpp-core-language-classes-and-ownership-classes   # unique, kebab-case, never changed once written
title: Classes
order: 1                        # position among siblings
prerequisites: [cpp-core-language-foundations]   # node ids; optional
source: "§9.1-9.4"              # the text, chapter or sections followed; optional
# leaves only:
status: planned                 # planned | active | done | dropped
target_level: 4                 # 4 by default, 5 for full mastery
subskills:                      # 4-10 per leaf
  - name: Constructors and member initialization
    level: 0                    # 0-5, defined in the tutor skill
    last_tested: null           # YYYY-MM-DD of the last time it was actually tested
    unaided: 1                  # unaided checks in a row, while below level 4
    interval: 42                # days to the next review, once reviews have stretched it
    off_limits: [Subgroup.card_subgroup_dvd_card]   # formal proofs only; optional
---
```

- Refer to nodes by `id`, never by path, so directories can be moved freely.
  An id is never reused. It is frozen by the first log or recorded level of
  the node or of any leaf under it; until then `tools/tree.py reid <old>
  <new>` changes it, with every prerequisite and the focus list, and renames
  the directory to match. After that the id stays whatever happens to the
  path or the title. Commands accept a node's title, or a
  unique ending or fragment of its id, in its place; an ending or fragment
  that also appears in an unrelated node's id or title is reported as
  ambiguous rather than guessed.
- Titles are title case for a root and sentence case below it.
- Branches store no status, levels or progress; `tools/tree.py` derives them
  from the leaves.
- A prerequisite on a branch applies to every leaf under it. List every node
  whose material is used, unless an ancestor's prerequisite or another listed
  one already implies it. A prerequisite normally comes earlier in tree order
  than the node that names it; it may come later when two branches need each
  other, and `next` then skips the leaf until the prerequisite is done.
  Prerequisites may not form a cycle, and a node may not name itself, an
  ancestor or a descendant.
- `level`, `last_tested`, `unaided`, `interval` and `status` are written with
  `tools/tree.py record` and `mark`, never by hand. `unaided` and `interval`
  appear only when they carry information.
- `off_limits` lists the library declarations a formal proof of the subskill
  may not use. It is written by hand, kept out of the subskill's name, and
  may be extended at any time.
- Level 4 and above take two unaided checks in a row; `record` refuses them
  otherwise.
- A done leaf stays done if a later review drops a subskill below target. It
  has **slipped**: `due` lists it first, `status` reports it, and `next`
  offers it before any new leaf, for a session on the slipped subskills only.
- A **dropped** leaf is retired. It keeps its logs and is left out of `next`,
  `due`, progress and its branches' status. A dropped prerequisite counts as
  met.
- Once a leaf has logs its subskills stay in place: reword one to correct it,
  add new ones at the end, never remove, reorder or repurpose one. `check`
  rejects a removal; `check --lint` lists rewordings.

## Reviews

A subskill at level 3 or above, or in a done leaf, comes up for review. The
first wait is set by its level: 7 days at 3, 21 at 4, 60 at 5. Each review it
passes unaided doubles the wait it has just survived, up to a year, and the result is
stored as `interval`. A review that lowers the level, or that needed help,
starts again from the first wait for the level. Time spent below level 3, while the subskill is
still being learned, is not a wait survived: reaching level 3 starts at the
first wait whatever the gap.

## Focus

`tree/focus.yaml` is an optional list of node ids. With it, a bare `next` (and
so a bare `/learn`) rotates through those nodes, taking the one studied least
recently; without it, `next` follows tree order from the first root. Set it
with `tools/tree.py focus <id>...`.

## Session logs

`sessions/YYYY-MM-DD.md` inside a leaf (`-2`, `-3` for more on one day),
created by `tools/tree.py log <id>`, which picks the name and writes this
frontmatter:

```yaml
---
node: cpp-core-language-classes-and-ownership-classes
date: 2026-12-04
kind: session      # session | review
state: open        # open | closed
started: "2026-12-04 14:05"
subskills:         # the leaf's subskill names as they stood; "#3" in the log is the third
- Constructors and member initialization
ended: "2026-12-04 15:40"      # written by close
---
```

- A `session` log records a tutoring session on the leaf. A `review` log
  records a re-test of the leaf made from somewhere else: the opening of a
  session on another leaf, or `/learn-review`. Evidence about a leaf always
  lives in that leaf's own `sessions/`.
- A log is appended to while it is `open`, as the session goes, and closed
  with `tools/tree.py close <id>`. A closed log is never edited; correct it
  with a new log.
- `log --kind review` prints the leaf's review log again if one was opened
  earlier the same day, and closes one left open on an earlier day.
- The body's sections are defined in the `/learn` skill.

## work/

Exercise files the learner wrote during sessions on a leaf: programs, formal
proofs, and written proofs as Markdown, LaTeX or photographs. Source only;
build output goes to a temporary directory or to a shared project outside the
leaf, and `tree/.gitignore` keeps the usual build directories out.

When a root needs a shared project (a proof assistant with a large library),
its scope names the project directory, the pinned library version and the
command that checks a file.

## notes.md

Synthesized notes, one per node, written only by the `scribe` agent and rebuilt
from the session logs each time. Do not edit them by hand in a session; fix the
source (a new session log) and re-run the scribe. To refresh one manually, ask
for the scribe agent to be run on a leaf id. The scribe refreshes the notes of
the leaf's parent branch as well; a branch further up is refreshed when the
scribe is given its id.

Leaf format:

```markdown
---
node: cpp-core-language-classes-and-ownership-classes
updated: 2026-12-04
sessions: [2026-12-01, 2026-12-04]
---
# Classes

## Where things stand
One short paragraph, then one line per subskill: level, and the evidence for it.

## <Subskill name>            (one section per subskill that has been worked on)
### What it is
The subject matter as covered in the sessions, with the examples and code used.
### Demonstrated
What the learner showed they can do, each item dated.
### Explained
What the tutor had to tell them, each item dated. Not yet the learner's own.
### Misconceptions
What they believed / what is true / open or resolved, with dates.

## Not covered yet
Subskills and parts of subskills no session has reached.

## To re-test
Open misconceptions and shaky items the next session should start with.

## Session history
One line per session: date, link to the log, what moved.

## Disagreements                (only when there are any)
Where a log and node.md disagree, or a log contradicts itself.
```

Branch format:

```markdown
---
node: cpp-core-language
updated: 2026-12-04
---
# Core language

## Where things stand
Progress across the branch in a few sentences.

## Children
One line per child with notes: status, progress, link to its notes.md, and the
one thing most worth knowing about it.

## Patterns
Strengths and misconceptions that show up in more than one child.
```

## Rules for recording progress

- Record only what the learner demonstrated in the session. A level changes only
  when the tutor changed it under its own evaluation rules; never round up when
  writing to disk.
- Set `last_tested` only for subskills that were actually questioned that day.
- Say whether each check was unaided (`record --unaided`); a check that failed
  or needed help is recorded without it.
- After any write under `tree/`, run `python3 tools/tree.py check` and fix what
  it reports. A hook in `.claude/settings.json` also runs it after every
  write there and reports problems back.

## tools/tree.py

Read: `list [id] [--depth n]`, `next [id]`, `show <id>`,
`due [--under id] [--exclude id] [--prefer id] [--limit n]`,
`status [id] [--depth n]`, `pace [id]`, `check [--lint]`, `focus`.
Write: `record <id> <n> [level] [--unaided] [--date d]`, `mark <id> <status>`,
`log <id> [--kind session|review]`, `close <id>`, `focus <id>...`,
`focus --clear`, `reid <old id> <new id>`.
Use it instead of reading or editing the tree by hand. `pace` reads the
`started` and `ended` times of closed logs: time per session, minutes per
subskill over the finished leaves, by root, and what is left at that rate. `check --lint` adds
advice that is not an error: prerequisites already implied or pointing later,
leaves above eight subskills, subskill names over 200 characters, subskills
that read alike, subskills reworded since a log, and ids that do not match
their paths. Tests: `python3 -m unittest discover tests`.
