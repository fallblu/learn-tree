# Learn tree

This repository is a personal record of everything learned, being learned, or
planned, organized as one tree of topics under `tree/`. Three project skills
work on it: `/learn-plan` (lay out a curriculum), `/learn` (run one tutoring
session and record the result) and `/learn-status` (show progress).

## Two repositories

This repository holds the tooling and is public. `tree/` is ignored here and is
its own git repository with a private remote, because it holds personal
progress and session logs. Commit learning data from inside `tree/`; never add
anything under `tree/` to this repository.

## Layout

Every topic is a directory containing a `node.md`. Nesting directories nests
topics. A node with child nodes is a **branch**; a node without is a **leaf**,
and a leaf is scoped to one tutoring session's worth of material.

```
tree/cpp/node.md                                   branch
tree/cpp/core-language/node.md                     branch
tree/cpp/core-language/classes/node.md             leaf
tree/cpp/core-language/classes/sessions/2026-12-04.md
```

## node.md

Frontmatter, then a short prose body (scope for a leaf, summary for a branch).

```yaml
---
id: cpp-core-language-classes   # unique, kebab-case, never changed once written
title: Classes
order: 3                        # position among siblings
prerequisites: [cpp-core-language-functions]   # node ids; optional
# leaves only:
status: planned                 # planned | active | done
target_level: 4                 # 4 by default, 5 for full mastery
subskills:                      # 4-10 per leaf
  - name: Constructors and member initialization
    level: 0                    # 0-5, the socratic-tutor scale
    last_tested: null           # YYYY-MM-DD of the last time it was actually tested
---
```

- Refer to nodes by `id`, never by path, so directories can be moved freely.
- Branches store no status, levels or progress; `tools/tree.py` derives them
  from the leaves.
- A prerequisite on a branch applies to every leaf under it.

## Session logs

`sessions/YYYY-MM-DD.md` inside a leaf (add `-2`, `-3` for more on one day).
Append-only: never edit an old log. Format is defined in the `/learn` skill.

## notes.md

Synthesized notes, one per node, written only by the `scribe` agent and rebuilt
from the session logs each time. Do not edit them by hand in a session; fix the
source (a new session log) and re-run the scribe. To refresh one manually, ask
for the scribe agent to be run on a leaf id.

Leaf format:

```markdown
---
node: cpp-core-language-classes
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
# Core Language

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
- After any write under `tree/`, run `python3 tools/tree.py check` and fix what
  it reports.

## tools/tree.py

`list [id]`, `next`, `show <id>`, `due [--exclude id] [--limit n]`,
`status [id]`, `check`.
Use it instead of reading the whole tree by hand.
