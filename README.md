# learn-tree

Tooling for keeping a personal record of what you have learned, are learning
and plan to learn, as one tree of topics. It runs inside Claude Code: skills
plan a curriculum, run tutoring and review sessions and report progress, and a
small script queries and updates the tree.

The data lives in a separate repository checked out at `tree/`, which this
repository ignores. That keeps the tooling public and the progress and session
logs private.

## Setup

Requires Claude Code, and Python 3 with PyYAML.

```bash
git clone https://github.com/fallblu/learn-tree.git
cd learn-tree
python3 -m pip install -r requirements.txt
git clone <your data repository> tree
```

To start from nothing instead, create an empty `tree/` and run `git init` in
it.

Sessions set exercises that are compiled and run, so install the toolchain for
whatever you are learning (a C++ compiler, OCaml, NumPy and so on). The tutor
checks at the start of a session and offers to work on paper if it is missing.

A subject that needs a large library builds it once, in a project shared by
all its leaves and kept in the data repository; the root's scope names the
project and the command that checks a file. For Lean with Mathlib that is a
Lake project, by convention at `tree/lean/`:

```bash
curl -sSf https://raw.githubusercontent.com/leanprover/elan/master/elan-init.sh | sh
cd tree/lean
lake exe cache get
lake build
```

The project pins its Lean and Mathlib versions in `lean-toolchain` and
`lake-manifest.json`, and its build cache (several gigabytes, in `.lake/`) is
ignored by git.

## Use

| Command | What it does |
| --- | --- |
| `/learn-plan <subject>` | Splits a subject into a tree of topics, or revises a plan that exists |
| `/learn [topic]` | Runs one tutoring session on the next topic, or the named one, and records the result |
| `/learn-review [topic]` | Re-tests subskills that are due for review, with no new material |
| `/learn-status [topic]` | Shows progress, the next session and what is due for review |
| `/learn-push` | Pushes the data repository to its remote, after checking it |
| `/learn-audit [scope]` | Reviews the tooling and the plan, and writes numbered findings for approval |

`/learn` and `/learn-review` commit to the data repository when they close.
They never push; `/learn-push` (or `git -C tree push`) backs the data up.

The same information is available without Claude:

```bash
python3 tools/tree.py status
```

`tools/tree.py` also has `list`, `next`, `show <id>`, `due`, `check`,
`focus` and `pace` (what sessions have cost so far and what is left at that
rate), and the commands the skills use to write progress: `record`, `mark`,
`log` and `close`, and `reid` to rename a node that has no history yet. Ids
are long; any command takes a unique ending of one
(`show move-semantics`) or a title, and lists the candidates when that is
ambiguous. `check --lint` adds advice on a plan: prerequisites that are
already implied, oversized leaves, subskills that repeat each other. Its tests
run with `python3 -m unittest discover tests`.

With several subjects planned, `/learn` with no argument starts at the first
unfinished topic of the first one. To rotate through the subjects you are
working on instead, name them once:

```bash
python3 tools/tree.py focus math proof-assistants
```

## How the tree works

- Every topic is a directory with a `node.md`. A topic with child topics is a
  branch; one without is a leaf. A leaf of short exercises is scoped to a
  single session; a leaf of proofs follows one section of its text and takes
  several.
- A leaf lists 4 to 10 subskills, each with a level from 0 to 5. Branch
  progress is derived from the leaves.
- A level is raised only on evidence: level 4 takes two unaided checks in a
  row, one of them delayed, and the tool refuses it otherwise. The scale and
  the teaching method are in the `tutor` skill.
- A topic can name prerequisites anywhere in the tree. `/learn` skips a topic
  until they are done.
- A subskill comes up for review after a wait set by its level, and each
  review it passes unaided doubles the wait. If a review drops a finished
  leaf below its target, the leaf has slipped: it is reviewed first, and
  `/learn` offers a session on what slipped before anything new.
- A leaf that is no longer wanted is marked dropped: it keeps its history and
  leaves the queue.
- Each session writes a log under the leaf's `sessions/` as it goes; a closed
  log is never edited.
- `notes.md` files are rebuilt from those logs by the `scribe` agent.

The full format and the rules for recording progress are in
[CLAUDE.md](CLAUDE.md).

## License

MIT; see [LICENSE](LICENSE). The tutor skill is adapted from Jane Street's
[socratic-tutor](https://github.com/janestreet/agent_skills) skill, also MIT.
