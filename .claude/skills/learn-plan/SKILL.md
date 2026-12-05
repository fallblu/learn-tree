---
name: learn-plan
description: Plan a curriculum for a subject too broad for one tutoring session by splitting it into a tree of session-sized topics under tree/, or revise a plan that already exists. Use when the user wants to plan, map out, add or restructure a subject or topic in the learn tree, e.g. "plan C++ core language", "add Rust to my learn tree", "split the hash tables leaf".
argument-hint: "[subject or topic]"
---

# Learn plan

Turn the subject in `$ARGUMENTS` into nodes in the learn tree, or change nodes
that are already there. The node format and layout are in `CLAUDE.md`; follow
them exactly. If no subject was given, ask for one.

Run every command from the repository root. Use `git -C tree ...` for the data
repository instead of changing directory.

## 1. Find where it belongs

Run `python3 tools/tree.py list`. If the subject, or part of it, already exists,
this is a revision: go to "Revising a plan". If it belongs under an existing
branch (e.g. "templates" under C++), put it there. Otherwise it becomes a new
root under `tree/`.

## 2. Ask what the plan depends on

Ask the user, in one message, only what you cannot infer:

- What they want to be able to do at the end, and how deep (target level 4,
  "can do independently", or 5, "can teach it").
- What they already know in or near the subject.
- Anything to leave out or prioritize.
- For a subject learned from a text: which text and edition, and whether the
  plan should follow it section by section.

Do not run a diagnostic quiz. Placement happens inside each tutoring session.

## 3. Draft the tree

Split the subject top-down until every leaf is the right size.

**Size.** A leaf is the unit that is assessed and marked done. Count what it
costs: each subskill takes a diagnostic question, two unaided checks and a
question in the final assessment, and a target of 5 adds an edge case and a
teach-back.

- Short-answer and small-exercise subskills ("explain when a copy constructor
  is called", "write a class with a member initializer list") take about ten
  minutes each over all of that. A leaf of 4 to 8 of them is one session of
  about ninety minutes. That is the default.
- A proof ("prove Lagrange's theorem") takes thirty to forty-five minutes
  over all of that, and a formal proof in a proof assistant an hour or more.
  A leaf of these follows one section of the source, has 5 to 8 subskills and
  takes several sessions. Say so in the root's scope.
- A leaf has 4-10 subskills. If it needs more than 10, split it; fewer than
  4, merge it with a sibling. `check --lint` points at leaves above 8.

**Subskills.** Each is one thing a tutor can test with a question or an
exercise, not a chapter heading ("copying") and not several things glued
together ("explain X, Y and Z"). If a theorem is too large for one subskill,
split its proof into the steps that are tested separately.

**Shape.**

- Keep the tree shallow: add a level only when a branch would otherwise have
  more than about 8 children.
- Order siblings so each builds on the ones before it; that order is the
  default path through the tree.
- Titles: title case for a root ("Proof Assistants"), sentence case for every
  branch and leaf ("Core language").
- Directory names are short kebab-case slugs. `work`, `sessions` and names
  that start with a dot are reserved and never hold nodes.
- Material the user already knows well still gets a leaf; the tutor's
  diagnostic will place them quickly. Do not pre-fill levels above 0.

**Prerequisites.** List every node whose material the leaf uses, on an
earlier sibling or anywhere else in the tree, unless it is already implied by
a prerequisite of an ancestor or by another prerequisite you listed
(prerequisites are transitive). A prerequisite on a branch applies to every
leaf under it, so put it on the branch only when every leaf needs it.

- Do not list a sibling merely because it comes first.
- Order the tree so that prerequisites come earlier wherever that is
  possible. Where two branches need each other, a prerequisite may point at a
  later node, and `next` skips the leaf until that node is done.
- A prerequisite may not be the node itself, an ancestor or a descendant, and
  prerequisites may not form a cycle; `check` rejects those.
- When the draft is written, `python3 tools/tree.py check --lint` lists
  prerequisites that are already implied and those that point later. Remove
  the first kind; keep the second only where it is deliberate.

**Sources.** When a node follows a text, give it a `source:` field: the text
and edition on the root or branch ("Dummit & Foote, Abstract Algebra, 3rd
ed."), the chapter or sections on each node below ("§3.2"). The body then says
what is in scope, not where it comes from.

**Formal verification.** When a subject pairs mathematics with a proof
assistant:

- Formal-proof subskills start with the assistant's name, `Lean: prove ...`.
  Put them in formalization leaves of their own, one or two per branch, each
  with a prerequisite on the leaves whose results it formalizes and on the
  node that teaches the assistant. The paper leaves then need no toolchain.
- A prerequisite on a branch covers every leaf under it, its formalization
  leaves included. A paper node that needs the branch's mathematics names its
  paper leaves instead (the last ones are enough when they imply the rest),
  or the paper leaves end up waiting for the proof assistant.
- A subskill that forbids the library's proof lists what is off limits in
  its `off_limits` key, not in its name:
  `off_limits: [Subgroup.card_subgroup_dvd_card, Subgroup.card_mul_index]`.
  Before writing the list, try the statement against the pinned library
  (`exact?`, `simp`, `aesop`, `grind`) and list whatever closes it, including
  the neighbours: the primed variant, the instance, the more general lemma.
  The `lean-lsp` server runs these: `lean_run_code` on the statement with its
  imports, or `lean_multi_attempt` at a `sorry` in a file of the shared
  project, and `lean_local_search` to confirm that each name on the list
  exists. If the server is not running, say so and leave the list for the
  user to check; do not write names from memory.
  The tutor treats a one-lemma proof as no proof whatever the list says, so
  the list is a help to the learner, not the only defence.
- A result too long to formalize from nothing in one sitting is a skeleton
  subskill, `Lean (skeleton): complete a given proof outline of ...`, or, when
  it deserves a leaf to itself, a capstone leaf whose subskills are the steps.
- A result out of reach is stated, not proved: "state ... precisely, with the
  library's definitions", paired with one supporting lemma that is proved.
- The root's scope names the shared project, the pinned library version and
  the command that checks a file.

**Environment.** Every root's scope names what its exercises run in (a
compiler and its flags, a uv project, an opam switch, a database, a proof
assistant's project, with versions) and the command that runs or checks a
file from the repository root. The tutor judges answers by running them, so
a command that does not work stops the first session.

## 4. Get approval before writing

Show the draft as an indented outline: every branch, every leaf with its
subskills listed, the number of leaves, and your estimate of the sessions it
will take. Ask for changes. Write nothing until the user approves.

## 5. Write it

For each node create `tree/<path>/node.md`:

- `id` is the slug path, joined with hyphens
  (`cpp-core-language-classes-and-ownership-classes`). It must be unique
  across the whole tree. It is frozen by the first log or recorded level of
  the node or of any leaf under it; an existing node's id may therefore not
  match its path. Leave those alone.
- Leaves: `status: planned`, every subskill `level: 0`, `last_tested: null`,
  and a two or three sentence scope in the body saying what is in and what is
  deliberately left to another node.
- Branches: a short summary in the body, no `status` or `subskills`.

Then:

1. Run `python3 tools/tree.py check --lint`. Fix every problem, and every
   lint line that is not deliberate.
2. If the root's environment is new, or its scope's commands changed, run
   them before going on: create the environment or confirm that it exists,
   then run every command the scope gives, from the repository root, in a
   fresh shell, on a one-line file in a scratch directory. A variable
   exported in one shell command is gone in the next, so a command that
   needs one carries it. Correct the scope from what happened and record the
   versions found. A step you cannot run here (one that needs `sudo`, or a
   large download the user has not agreed to) stays in the scope marked as
   not yet run, and you tell the user.
3. Run the `plan-reviewer` agent on the ids of the nodes written or changed
   (the root, for a new plan). Fix what it found, or tell the user which
   findings you are leaving and why; then run the check again.
4. Show the result of `python3 tools/tree.py list <root id>`.
5. Commit the data. Run `git -C tree status --short` and add only the nodes
   this plan wrote or changed, and `focus.yaml` if it changed:
   `git -C tree add <paths>`. If anything else is changed or untracked (a
   session's work, a review file), leave it out and say so. Then
   `git -C tree commit -m "feat: add <subject> plan"` (for a revision,
   `fix: revise <subject> plan`). One commit, a title and no body. Do not
   push; say that the commit is local.
6. Tell the user they can start with `/learn <root id>`. A bare `/learn`
   follows tree order, or the focus list if one is set; offer
   `python3 tools/tree.py focus <root id> ...` if they want this subject in
   the rotation.

## Revising a plan

What may change depends on whether sessions have happened. `python3
tools/tree.py show <id>` reports a leaf's logs.

**A leaf with no logs** may be changed freely: subskills reworded, added,
removed or reordered, the leaf split, merged, moved or deleted.

**A leaf with logs** keeps its evidence meaningful:

- Subskills stay in place. Logs and notes refer to them by number, and each
  log records the names as they stood. Reword a subskill to correct or
  sharpen it; never repurpose its slot for something else. Add new subskills
  at the end. `check` rejects a leaf with fewer subskills than its logs
  recorded, and `check --lint` lists subskills reworded since the latest log.
- Never write `level`, `last_tested`, `interval`, `unaided` or `status` by
  hand, and never edit a log.
- To retire the leaf, `python3 tools/tree.py mark <id> dropped`. It keeps its
  logs and leaves `next`, `due` and progress. To replace it, drop it and
  write new leaves.
- To split it, keep the leaf with the subskills that stay and put the others,
  as new subskills, in a new leaf. Their levels start again at 0; the tutor's
  diagnostic will place them. Say this to the user before doing it.

**Always:**

- An id is never reused, even after its node is deleted, and never changes
  once the node or a leaf under it has a log or a recorded level. Until then,
  a node that is moved, or retitled so that its id says the wrong thing, gets
  the id of its new path: `python3 tools/tree.py reid <old id> <new id>`
  renames it and the nodes under it, rewrites every prerequisite and the
  focus list, and renames the directory. The tool refuses when the id is
  frozen; then moving or renaming a directory, or retitling, keeps the id.
  `check --lint` lists ids that do not match their paths.
- When a node is deleted or dropped, find what names it:
  `grep -rn "<id>" tree --include=node.md`, and the focus list.
- Extend a subtree without touching the ids, levels and logs of the nodes
  already in it.
- Show the user the change as a before-and-after outline and get approval
  before writing, then finish with steps 1 to 5 of "Write it".
