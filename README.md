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
whatever you are learning (a C++ compiler, OCaml, Lean, NumPy and so on). The
tutor checks at the start of a session and offers to work on paper if it is
missing.

## Use

| Command | What it does |
| --- | --- |
| `/learn-plan <subject>` | Splits a subject into a tree of topics, each sized for one session |
| `/learn [topic]` | Runs one tutoring session on the next topic, or the named one, and records the result |
| `/learn-review [topic]` | Re-tests subskills that are due for review, with no new material |
| `/learn-status [topic]` | Shows progress, the next session and what is due for review |

`/learn` and `/learn-review` commit to the data repository when they close.
They never push; run `git -C tree push` to back the data up.

The same information is available without Claude:

```bash
python3 tools/tree.py status
```

`tools/tree.py` also has `list`, `next`, `show <id>`, `due` and `check`, and
the commands the skills use to write progress: `record`, `mark`, `log` and
`close`. Its tests run with `python3 -m unittest discover tests`.

## How the tree works

- Every topic is a directory with a `node.md`. A topic with child topics is a
  branch; one without is a leaf, scoped to a single session.
- A leaf lists 4 to 10 subskills, each with a level from 0 to 5. Branch
  progress is derived from the leaves.
- A level is raised only on evidence: level 4 takes two unaided checks, one of
  them delayed. The scale and the teaching method are in the `tutor` skill.
- A subskill comes up for review on a schedule set by its level. If a review
  drops a finished leaf below its target, the leaf has slipped and is reviewed
  first.
- Each session writes a log under the leaf's `sessions/` as it goes; a closed
  log is never edited.
- `notes.md` files are rebuilt from those logs by the `scribe` agent.

The full format and the rules for recording progress are in
[CLAUDE.md](CLAUDE.md).

## License

MIT; see [LICENSE](LICENSE). The tutor skill is adapted from Jane Street's
[socratic-tutor](https://github.com/janestreet/agent_skills) skill, also MIT.
