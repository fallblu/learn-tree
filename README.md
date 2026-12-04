# learn-tree

Tooling for keeping a personal record of what you have learned, are learning
and plan to learn, as one tree of topics. It runs inside Claude Code: three
skills plan a curriculum, run tutoring sessions and report progress, and a
small script queries the tree.

The data lives in a separate repository checked out at `tree/`, which this
repository ignores. That keeps the tooling public and the progress and session
logs private.

## Setup

Requires Claude Code, and Python 3 with PyYAML.

```bash
git clone https://github.com/fallblu/learn-tree.git
cd learn-tree
git clone <your data repository> tree
```

To start from nothing instead, create an empty `tree/` and run `git init` in
it. `/learn` teaches through a separate `socratic-tutor` skill, which must be
installed.

## Use

| Command | What it does |
| --- | --- |
| `/learn-plan <subject>` | Splits a subject into a tree of topics, each sized for one session |
| `/learn [topic]` | Runs one tutoring session on the next topic, or the named one, and records the result |
| `/learn-status [topic]` | Shows progress, the next session and what is due for review |

The same information is available without Claude:

```bash
python3 tools/tree.py status
```

`tools/tree.py` also has `list`, `next`, `show <id>`, `due` and `check`.

## How the tree works

- Every topic is a directory with a `node.md`. A topic with child topics is a
  branch; one without is a leaf, scoped to a single session.
- A leaf lists 4 to 10 subskills, each with a level from 0 to 5. Branch
  progress is derived from the leaves.
- Each session writes an append-only log under the leaf's `sessions/`.
- `notes.md` files are rebuilt from those logs by the `scribe` agent.

The full format and the rules for recording progress are in
[CLAUDE.md](CLAUDE.md).
