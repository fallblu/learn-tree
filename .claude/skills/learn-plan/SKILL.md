---
name: learn-plan
description: Plan a curriculum for a subject too broad for one tutoring session by splitting it into a tree of session-sized topics under tree/. Use when the user wants to plan, map out, or add a subject or topic to the learn tree, e.g. "plan C++ core language", "add Rust to my learn tree".
argument-hint: <subject or topic>
---

# Learn plan

Turn the subject in `$ARGUMENTS` into nodes in the learn tree. The node format
and layout are in `CLAUDE.md`; follow them exactly. If no subject was given, ask
for one.

## 1. Find where it belongs

Run `python3 tools/tree.py list`. If the subject, or part of it, already exists,
extend that subtree and leave existing nodes, ids and recorded levels untouched.
If it belongs under an existing branch (e.g. "templates" under C++), put it
there. Otherwise it becomes a new root under `tree/`.

## 2. Ask what the plan depends on

Ask the user, in one message, only what you cannot infer:

- What they want to be able to do at the end, and how deep (target level 4,
  "can do independently", or 5, "can teach it").
- What they already know in or near the subject.
- Anything to leave out or prioritize.

Do not run a diagnostic quiz. Placement happens inside each tutoring session.

## 3. Draft the tree

Split the subject top-down until every leaf is one session:

- A leaf has 4-10 concrete subskills, each something a tutor can test with a
  question or a small exercise ("explain when a copy constructor is called"),
  not a chapter heading ("copying").
- If a leaf needs more than 10 subskills, split it. If it has fewer than 4,
  merge it with a sibling.
- Keep the tree shallow: add a level only when a branch would otherwise have
  more than about 8 children.
- Order siblings so each builds on the ones before it; that order is the
  default path through the tree. Record a real dependency in `prerequisites`
  as well, whether it is on an earlier sibling or on a node elsewhere in the
  tree, because that is what warns the user when they jump to a node out of
  order. Do not list a sibling merely because it comes first. Order the tree
  so that prerequisites come earlier wherever that is possible. Where two
  branches need each other, a prerequisite may point at a later node, and
  `next` skips the leaf until that node is done. A prerequisite may not be
  the node itself, an ancestor or a descendant, and prerequisites may not
  form a cycle; `check` rejects those.
- Material the user already knows well still gets a leaf; the tutor's diagnostic
  will place them quickly. Do not pre-fill levels above 0.

## 4. Get approval before writing

Show the draft as an indented outline: every branch, every leaf with its
subskills listed, and the session count. Ask for changes. Write nothing until
the user approves.

## 5. Write it

For each node create `tree/<path>/node.md`:

- Directory names are short kebab-case slugs of the title.
- `id` is the slug path at the time of creation, joined with hyphens
  (`cpp-core-language-classes`). It must be unique across the whole tree and
  is never changed afterwards, even if the directory is later moved, so an
  existing node's id may not match its path. Leave those alone.
- Leaves: `status: planned`, every subskill `level: 0`, `last_tested: null`,
  and a two or three sentence scope in the body saying what is in and what is
  deliberately left to another node.
- Branches: a short summary in the body, no `status` or `subskills`.

Then run `python3 tools/tree.py check`, fix anything it reports, and show the
result of `python3 tools/tree.py list <root id>`. Tell the user they can start
with `/learn`.
