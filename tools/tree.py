#!/usr/bin/env python3
"""Query and update the learn tree under tree/. See CLAUDE.md for the formats.

Read:
  list [id] [--depth n]  print the tree (or one subtree) with status and progress
  next [id]              print the next leaf to learn, optionally within a subtree;
                         with no id it rotates through the focus nodes if set.
                         A done leaf that has slipped comes before any new one
  show <id>              print one node's details and its ancestors
  due [--under id] [--exclude id] [--prefer id] [--limit n]
                         subskills due for spaced review; slipped ones first,
                         then those under the preferred node
  status [id] [--depth n]
                         dashboard: tree, totals, next session, reviews due,
                         slipped leaves, open logs, stale notes
  pace [id]              what sessions have cost so far: time per session and
                         per subskill of the finished leaves, by root (or by
                         child of one node), and what is left at that rate
  check [--lint]         validate the tree; exit 1 on problems. --lint adds
                         advice that is not an error: prerequisites already
                         implied or pointing later, large leaves, long names,
                         subskills that read alike or were reworded since a
                         log, ids that do not match their paths

Write:
  record <id> <n> [level] [--unaided] [--date YYYY-MM-DD]
                         subskill number n of a leaf was tested today; with a
                         level, set it. A planned leaf becomes active.
                         --unaided says the answer needed no help; level 4 and
                         above are refused without two such checks in a row.
                         The output shows the date it replaces; --date puts
                         one back or records a test made on another day.
  mark <id> <status>     set a leaf's status (planned | active | done | dropped)
  log <id> [--kind session|review]
                         create today's log for a leaf and print its path; a
                         review log already open today is printed again
  close <id>             mark the leaf's open logs as closed
  focus [id ...]         show the focus nodes, or set them; --clear removes them
  reid <old id> <new id> give a node, and the nodes under it whose ids begin
                         with the old one, a new id; refused once the node or
                         a leaf under it has a log or a recorded level

Hooks (run from .claude/settings.json, with the tool call on stdin):
  hook                   after a Write or Edit under the tree, run `check` and
                         report its problems back
  guard                  before a Write or Edit, refuse one that changes a
                         closed log, or a level, last_tested, unaided,
                         interval or status in a node.md

The tree is read from tree/ next to this script, or from $LEARN_TREE.
"""
import argparse
import datetime
import json
import os
import re
import subprocess
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
TREE = Path(os.environ["LEARN_TREE"]).resolve() if os.environ.get("LEARN_TREE") else ROOT / "tree"
BASE = TREE.parent
# Optional list of node ids that a bare `next` rotates through.
FOCUS = TREE / "focus.yaml"
# A dropped leaf is retired: kept with its logs, but out of `next`, `due`,
# progress and every branch's status.
STATUSES = ("planned", "active", "done", "dropped")
LOG_KINDS = ("session", "review")
LOG_STATES = ("open", "closed")
NODE_KEYS = {"id", "title", "order", "prerequisites", "source"}
LEAF_KEYS = {"status", "target_level", "subskills"}
# `off_limits`: declarations a formal proof of the subskill may not use.
SUBSKILL_KEYS = {"name", "level", "last_tested", "interval", "unaided", "off_limits"}
# Level 4 and above take this many unaided checks in a row.
UNAIDED_FOR_INDEPENDENT = 2
# Directory names that never hold nodes; hidden directories are skipped too.
NOT_NODES = ("work", "sessions")
# Days until a subskill at a given level is first due for review. Each review
# it passes after that doubles the wait, up to MAX_REVIEW_DAYS.
REVIEW_DAYS = {0: 1, 1: 2, 2: 3, 3: 7, 4: 21, 5: 60}
MAX_REVIEW_DAYS = 365
# Below this level a subskill is still being learned, not reviewed.
REVIEW_FROM_LEVEL = 3
FRONTMATTER = re.compile(r"\A---[ \t]*\n(.*?)\n---[ \t]*(?:\n|\Z)(.*)\Z", re.S)
LOG_NAME = re.compile(r"^(\d{4}-\d{2}-\d{2})(?:-(\d+))?$")
ID = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")


def rel(path):
    return path.relative_to(BASE)


def current_date():
    """The current date; $LEARN_TODAY (YYYY-MM-DD) replaces it, for the tests."""
    fixed = os.environ.get("LEARN_TODAY")
    return datetime.date.fromisoformat(fixed) if fixed else datetime.date.today()


class Node:
    def __init__(self, path, meta, body):
        self.path = path
        self.dir = path.parent
        self.meta = meta
        self.body = body.strip()
        self.children = []
        self.parent = None

    id = property(lambda s: s.meta.get("id"))
    title = property(lambda s: s.meta.get("title", s.dir.name))
    order = property(lambda s: s.meta.get("order", 0))
    target = property(lambda s: s.meta.get("target_level", 4))
    prereqs = property(lambda s: s.meta.get("prerequisites") or [])
    subskills = property(lambda s: s.meta.get("subskills") or [])
    is_leaf = property(lambda s: not s.children)

    def leaves(self):
        if self.is_leaf:
            return [self]
        return [leaf for c in self.children for leaf in c.leaves()]

    def status(self):
        if self.is_leaf:
            return self.meta.get("status", "planned")
        states = {leaf.status() for leaf in self.leaves()} - {"dropped"}
        if not states:
            return "dropped"
        if states == {"done"}:
            return "done"
        return "planned" if states == {"planned"} else "active"

    def live_leaves(self):
        return [leaf for leaf in self.leaves() if leaf.status() != "dropped"]

    def progress(self):
        """Fraction of the way to target, over all subskills below this node
        that are still being pursued."""
        earned = total = 0
        for leaf in self.live_leaves() or self.leaves():
            for s in leaf.subskills:
                earned += min(s.get("level", 0), leaf.target)
                total += leaf.target
        return earned / total if total else 0.0

    def slipped(self):
        """Subskills of a done leaf that a later review dropped below target."""
        if not self.is_leaf or self.status() != "done":
            return []
        return [s for s in self.subskills if s.get("level", 0) < self.target]

    def ancestors(self):
        out, n = [], self.parent
        while n:
            out.append(n)
            n = n.parent
        return out[::-1]


def parse(path):
    m = FRONTMATTER.match(path.read_text(encoding="utf-8"))
    if not m:
        raise ValueError("missing frontmatter")
    meta = yaml.safe_load(m.group(1)) or {}
    if not isinstance(meta, dict):
        raise ValueError("frontmatter is not a mapping")
    return Node(path, meta, m.group(2))


def node_files():
    """Every node.md under the tree, without descending into exercise files,
    logs or hidden directories such as a build cache."""
    for folder, dirs, files in os.walk(TREE):
        dirs[:] = sorted(d for d in dirs if not d.startswith(".") and d not in NOT_NODES)
        if "node.md" in files:
            yield Path(folder) / "node.md"


def load():
    """Return (roots, nodes_by_id, problems)."""
    by_dir, problems = {}, []
    for path in node_files():
        try:
            by_dir[path.parent] = parse(path)
        except (ValueError, yaml.YAMLError) as e:
            problems.append(f"{rel(path)}: {e}")
    roots, by_id = [], {}
    for d, node in by_dir.items():
        parent = by_dir.get(d.parent)
        if parent:
            node.parent = parent
            parent.children.append(node)
        elif d.parent == TREE:
            roots.append(node)
        else:
            problems.append(f"{rel(node.path)}: parent directory has no node.md")
        if not node.id:
            problems.append(f"{rel(node.path)}: missing id")
        elif node.id in by_id:
            problems.append(f"duplicate id {node.id!r}: {rel(node.path)}")
        else:
            by_id[node.id] = node
    key = lambda n: (n.order, n.title)
    roots.sort(key=key)
    for node in by_dir.values():
        node.children.sort(key=key)
    return roots, by_id, problems


def load_focus():
    """Return (ids, problem). No file means no focus."""
    if not FOCUS.exists():
        return [], None
    try:
        ids = yaml.safe_load(FOCUS.read_text(encoding="utf-8")) or []
    except yaml.YAMLError as e:
        return [], f"{rel(FOCUS)}: {e}"
    if not isinstance(ids, list) or not all(isinstance(i, str) for i in ids):
        return [], f"{rel(FOCUS)}: must be a list of node ids"
    return ids, None


def bar(frac, width=10):
    filled = round(frac * width)
    return "█" * filled + "░" * (width - filled)


def as_date(value):
    if isinstance(value, datetime.datetime):
        return value.date()
    if isinstance(value, datetime.date):
        return value
    if isinstance(value, str):
        try:
            return datetime.date.fromisoformat(value)
        except ValueError:
            return None
    return None


def review_days(sub):
    """Days after `last_tested` at which a subskill is due: its own interval
    once passed reviews have stretched it, else the first one for its level."""
    return sub.get("interval") or REVIEW_DAYS.get(sub.get("level", 0), 7)


def in_review(level, done):
    """Whether a subskill at this level is reviewed rather than still learned."""
    return done or level >= REVIEW_FROM_LEVEL


def next_interval(sub, new_level, tested, unaided=True):
    """The wait after a test on date `tested` that left the level at
    `new_level`. A level that held or rose on an unaided check, on a subskill
    that was already at level 3 or above, waits twice as long as the gap just
    survived, and never less than before. Otherwise the wait starts again from
    the first interval: a lowered level, a check that needed help, and time
    spent below level 3 earn nothing. That holds in a done leaf too: a slipped
    subskill that climbs back to 3 has not survived the gap it failed over."""
    first = REVIEW_DAYS[new_level]
    old = sub.get("level", 0)
    before = as_date(sub.get("last_tested"))
    if new_level < old or not before or old < REVIEW_FROM_LEVEL or not unaided:
        return first
    survived = (tested - before).days
    return max(first, sub.get("interval") or 0, min(MAX_REVIEW_DAYS, 2 * survived))


def find(by_id, node_id):
    """The node with this id. Failing that, the node whose title is this (any
    case) or whose id ends with it, provided every other node whose id or
    title contains it lies under that node; or the one node that contains it
    at all. So `groups-basics` finds the branch although its children's ids
    contain it too, while `attention`, in the ids of two sibling leaves, is
    reported as ambiguous instead of silently picking one."""
    if node_id in by_id:
        return by_id[node_id]
    wanted = node_id.lower().replace("-", " ")
    related = [i for i, n in by_id.items()
               if node_id in i or wanted in n.title.lower().replace("-", " ")]
    titled = [i for i in related if by_id[i].title.lower().replace("-", " ") == wanted]
    ending = [i for i in related if i.endswith("-" + node_id)]

    def covers(top):
        return all(i == top or by_id[top] in by_id[i].ancestors() for i in related)

    picks = [c for c in (titled if len(titled) == 1 else []) + (ending if len(ending) == 1 else [])
             if covers(c)]
    matches = picks[:1] or related
    if len(matches) == 1:
        print(f"({node_id} -> {matches[0]})", file=sys.stderr)
        return by_id[matches[0]]
    if not matches:
        sys.exit(f"no node with id {node_id!r}; run `tools/tree.py list`")
    sys.exit(f"{node_id!r} matches {len(matches)} nodes:\n"
             + "\n".join(f"  {i}  ({by_id[i].title})" for i in sorted(matches)[:15])
             + ("\n  ..." if len(matches) > 15 else ""))


def find_leaf(by_id, node_id):
    node = find(by_id, node_id)
    if not node.is_leaf:
        sys.exit(f"{node_id} is a branch; this command needs a leaf")
    return node


# --- session logs -----------------------------------------------------------

def log_key(path):
    """Sort key putting 2026-12-04 before 2026-12-04-2 before 2026-12-04-10."""
    m = LOG_NAME.match(path.stem)
    return (m.group(1), int(m.group(2) or 1)) if m else (path.stem, 0)


def session_logs(node):
    return sorted((node.dir / "sessions").glob("*.md"), key=log_key)


def log_meta(path):
    try:
        return parse(path).meta
    except (ValueError, yaml.YAMLError, OSError):
        return {}


def open_logs(node):
    return [p for p in session_logs(node) if log_meta(p).get("state") == "open"]


def notes_stale(node):
    """True if the leaf has a closed log its notes.md does not cover."""
    logs = [p for p in session_logs(node) if log_meta(p).get("state") != "open"]
    if not logs:
        return False
    notes = node.dir / "notes.md"
    if not notes.exists():
        return True
    try:
        covered = {str(s) for s in parse(notes).meta.get("sessions") or []}
    except (ValueError, yaml.YAMLError):
        return True
    return any(log.stem not in covered for log in logs)


# --- reading ----------------------------------------------------------------

def tree_rows(node, max_depth, depth=0):
    rows = [("  " * depth + node.title, node)]
    if max_depth is None or depth < max_depth:
        for c in node.children:
            rows += tree_rows(c, max_depth, depth + 1)
    return rows


def print_trees(tops, max_depth):
    rows = [r for n in tops for r in tree_rows(n, max_depth)]
    width = max(len(label) for label, _ in rows)
    for label, node in rows:
        print(f"{label:<{width}}  [{bar(node.progress())}] {node.progress():>4.0%}  "
              f"{node.status():<8} {node.id}")


def leaf_needs(by_id):
    """Leaf id -> ids of the leaves its own and inherited prerequisites cover."""
    return {node.id: {leaf.id for n in node.ancestors() + [node] for p in n.prereqs
                      if p in by_id for leaf in by_id[p].leaves()}
            for node in by_id.values() if node.is_leaf}


def find_cycle(needs):
    """One cycle among leaf prerequisites as a list of ids, or None."""
    state = {}
    for start in needs:
        if start in state:
            continue
        state[start], path = "open", [start]
        stack = [iter(sorted(needs[start]))]
        while stack:
            for nxt in stack[-1]:
                if state.get(nxt) == "open":
                    return path[path.index(nxt):] + [nxt]
                if nxt not in state:
                    state[nxt] = "open"
                    path.append(nxt)
                    stack.append(iter(sorted(needs.get(nxt, ()))))
                    break
            else:
                state[path.pop()] = "closed"
                stack.pop()
    return None


def unmet(node, by_id):
    """Ids of the prerequisites of a node that are not done yet. Prerequisites
    on a branch apply to everything under it."""
    return [p for n in node.ancestors() + [node] for p in n.prereqs
            if p in by_id and by_id[p].status() not in ("done", "dropped")]


def due_rows(leaves, today):
    """(slipped, overdue days, leaf, subskill number, subskill, last tested)."""
    rows = []
    for node in leaves:
        if node.status() == "dropped":
            continue
        done = node.status() == "done"
        for i, s in enumerate(node.subskills, 1):
            tested, level = as_date(s.get("last_tested")), s.get("level", 0)
            if not tested or (level < REVIEW_FROM_LEVEL and not done):
                continue
            overdue = (today - tested).days - review_days(s)
            if overdue >= 0:
                rows.append((done and level < node.target, overdue, node, i, s, tested))
    rows.sort(key=lambda r: (not r[0], -r[1]))
    return rows


def cmd_list(args, roots, by_id):
    tops = [find(by_id, args.id)] if args.id else roots
    if not tops:
        print("The tree is empty. Plan a topic with /learn-plan.")
        return
    print_trees(tops, args.depth)


def ready_leaf(leaves, by_id):
    """The leaf to study next among `leaves`, or None. An active leaf comes
    first: finish what is started before opening something new."""
    ready = [n for n in leaves
             if n.status() not in ("done", "dropped") and not unmet(n, by_id)]
    return next((n for n in ready if n.status() == "active"), ready[0] if ready else None)


def last_session(node):
    """When a session was last started under a node; '' if never."""
    metas = [log_meta(p) for leaf in node.leaves() for p in session_logs(leaf)]
    return max((str(m.get("started") or m.get("date") or "") for m in metas
                if m.get("kind") == "session"), default="")


def slipped_leaf(leaves):
    """The first done leaf with a subskill below target, or None. A review
    can hold a level but not teach, so such a leaf needs a session again."""
    return next((n for n in leaves if n.slipped()), None)


def cmd_next(args, roots, by_id):
    focus = [by_id[i] for i in load_focus()[0] if i in by_id]
    scope = ([find(by_id, args.id)] if args.id else focus or roots)
    back = slipped_leaf([leaf for n in scope for leaf in n.leaves()])
    if back:
        print(back.id)
        print(f"(slipped: {len(back.slipped())} subskill(s) below target on a done leaf; "
              "a session re-teaches those)", file=sys.stderr)
        return
    if focus and not args.id:
        # Rotate: the focus node studied least recently, in list order when
        # none has been studied.
        picks = [(last_session(n), i, leaf) for i, n in enumerate(focus)
                 if (leaf := ready_leaf(n.leaves(), by_id))]
        if picks:
            print(min(picks)[2].id)
            return
        print("Nothing is ready under the focus nodes; following tree order.",
              file=sys.stderr)
    tops = [find(by_id, args.id)] if args.id else roots
    leaves = [leaf for r in tops for leaf in r.leaves()]
    open_leaves = [n for n in leaves if n.status() not in ("done", "dropped")]
    ready = [n for n in open_leaves if not unmet(n, by_id)]
    if not open_leaves:
        print("Nothing left to learn: every leaf is done (or the tree is empty).")
    elif not ready:
        # One line per leaf would be hundreds under a blocked root; name the
        # first in order and what holds it back.
        first = open_leaves[0]
        print(f"No leaf has its prerequisites done ({len(open_leaves)} blocked). "
              "First in order:")
        print(f"  {first.id}")
        for p in dict.fromkeys(unmet(first, by_id)):
            print(f"  needs {p} ({by_id[p].status()}, {by_id[p].progress():.0%})")
    else:
        print(ready_leaf(leaves, by_id).id)


def cmd_focus(args, roots, by_id):
    if args.clear:
        FOCUS.unlink(missing_ok=True)
    elif args.ids:
        ids = list(dict.fromkeys(find(by_id, i).id for i in args.ids))
        write_text(FOCUS, "# Nodes a bare `tools/tree.py next` rotates through, least recently\n"
                          "# studied first. Set with `tools/tree.py focus <id>...`.\n"
                          + "".join(f"- {i}\n" for i in ids))
    ids = load_focus()[0]
    if ids:
        print("focus:", ", ".join(ids))
    else:
        print("No focus is set; `next` follows tree order.")


def cmd_show(args, roots, by_id):
    node = find(by_id, args.id)
    print("path:", rel(node.path))
    print("breadcrumb:", " > ".join(n.title for n in node.ancestors() + [node]))
    print(f"status: {node.status()}   progress: {node.progress():.0%}   "
          f"target level: {node.target}")
    for n in node.ancestors() + [node]:
        for p in n.prereqs:
            state = by_id[p].status() if p in by_id else "MISSING"
            via = "" if n is node else f" (from {n.id})"
            print(f"prerequisite: {p} ({state}){via}")
    for n in node.ancestors() + [node]:
        if n.meta.get("source"):
            print(f"source: {n.meta['source']}" + ("" if n is node else f" (from {n.id})"))
    if node.is_leaf:
        reviewed = node.status() == "done"
        for i, s in enumerate(node.subskills, 1):
            tested, note = as_date(s.get("last_tested")), ""
            if tested and (reviewed or s.get("level", 0) >= REVIEW_FROM_LEVEL):
                note = f"; review due {tested + datetime.timedelta(days=review_days(s))}"
            if s.get("unaided"):
                note += f"; unaided checks: {s['unaided']}"
            print(f"  {i:>2}. [{bar(s.get('level', 0) / 5)}] {s.get('level', 0)}/5  "
                  f"{s.get('name')}  (last tested: {s.get('last_tested') or 'never'}{note})")
            if isinstance(s.get("off_limits"), list):
                print("      off limits: " + ", ".join(map(str, s["off_limits"])))
        if node.slipped():
            print(f"slipped: {len(node.slipped())} subskill(s) below target on a done leaf")
        logs = session_logs(node)
        print("logs:", len(logs))
        if logs:
            print("latest log:", rel(logs[-1]))
        for p in open_logs(node):
            print("OPEN log (not closed):", rel(p))
    else:
        for c in node.children:
            print(f"  child: {c.id} ({c.status()}, {c.progress():.0%})")
    notes = node.dir / "notes.md"
    print("notes:", rel(notes) if notes.exists() else "none yet")
    for n in node.ancestors() + [node]:
        if n.body:
            print(f"\n--- {n.title} ---\n{n.body}")


def cmd_due(args, roots, by_id):
    tops = [find(by_id, args.under)] if args.under else roots
    leaves = [l for r in tops for l in r.leaves() if l.id != args.exclude]
    rows = due_rows(leaves, current_date())
    if args.prefer:
        near = {leaf.id for leaf in find(by_id, args.prefer).leaves()}
        rows.sort(key=lambda r: (not r[0], r[2].id not in near))  # stable: keeps overdue order
    if not rows:
        print("Nothing is due for review.")
    for slipped, overdue, node, i, s, tested in rows[: args.limit]:
        print(f"{node.id} | #{i} | {s.get('name')} | level {s.get('level', 0)} | "
              f"last tested {tested} | {overdue}d overdue" + (" | SLIPPED" if slipped else ""))
    if len(rows) > args.limit:
        print(f"... and {len(rows) - args.limit} more due")


def cmd_status(args, roots, by_id):
    tops = [find(by_id, args.id)] if args.id else roots
    if not tops:
        print("The tree is empty. Plan a topic with /learn-plan.")
        return
    print_trees(tops, args.depth)

    leaves = [leaf for n in tops for leaf in n.leaves()]
    counts = {s: sum(1 for n in leaves if n.status() == s) for s in STATUSES}
    owner = {log: n for n in leaves for log in session_logs(n)}
    logs = sorted(owner, key=log_key)
    reviews = sum(1 for p in logs if log_meta(p).get("kind") == "review")
    print(f"\nLeaves: {counts['done']} done, {counts['active']} active, "
          f"{counts['planned']} planned ({len(leaves)} total"
          + (f", {counts['dropped']} dropped)" if counts["dropped"] else ")"))
    print(f"Logs: {len(logs) - reviews} sessions, {reviews} reviews"
          + (f", latest {logs[-1].stem[:10]} ({owner[logs[-1]].id})" if logs else ""))

    focus = load_focus()[0]
    print("\nNext up" + (f" (focus: {', '.join(focus)}):" if focus and not args.id else ":"))
    cmd_next(args, roots, by_id)

    rows = due_rows(leaves, current_date())
    print(f"\nDue for review: {len(rows) or 'nothing'}")
    for slipped, overdue, node, i, s, _ in rows[:10]:
        print(f"  {overdue:>3}d overdue  level {s.get('level', 0)}  {s.get('name')}  "
              f"({node.id} #{i})" + ("  SLIPPED" if slipped else ""))
    if len(rows) > 10:
        print(f"  ... and {len(rows) - 10} more")

    slipped = [n for n in leaves if n.slipped()]
    if slipped:
        print("\nSlipped (done, but a review dropped a subskill below target):")
        for n in slipped:
            print(f"  {n.id}: {len(n.slipped())} subskill(s)")

    unclosed = [p for n in leaves for p in open_logs(n)]
    if unclosed:
        print("\nOpen logs (a session ended without closing; /learn on the leaf closes it):")
        for p in unclosed:
            print(f"  {rel(p)}")

    stale = [n.id for n in leaves if notes_stale(n)]
    if stale:
        print("\nNotes out of date (run the scribe on these):")
        for node_id in stale:
            print(f"  {node_id}")


# --- pace -------------------------------------------------------------------

def log_minutes(meta):
    """Length of a closed log in minutes; None when it cannot be told."""
    try:
        start, end = (datetime.datetime.strptime(str(meta[k]), "%Y-%m-%d %H:%M")
                      for k in ("started", "ended"))
    except (KeyError, ValueError):
        return None
    minutes = (end - start).total_seconds() / 60
    return minutes if 0 < minutes <= 12 * 60 else None


def formal(leaf):
    """A leaf of formal proofs, by the convention that its subskills say so."""
    return bool(leaf.subskills) and all(str(s.get("name", "")).startswith(("Lean", "Agda"))
                                        for s in leaf.subskills)


def below_target(leaf):
    return sum(1 for s in leaf.subskills if (s.get("level") or 0) < leaf.target)


def pace_of(leaves):
    """Session times, review times, and (minutes, subskills) over the done leaves."""
    sessions, reviews, untimed, spent, learned = [], [], 0, 0.0, 0
    for leaf in leaves:
        mine = []
        for path in session_logs(leaf):
            meta = log_meta(path)
            if meta.get("state") != "closed":
                continue
            minutes = log_minutes(meta)
            if minutes is None:
                untimed += 1
            elif meta.get("kind") == "review":
                reviews.append(minutes)
            else:
                mine.append(minutes)
        sessions += mine
        if leaf.status() == "done" and mine:
            spent += sum(mine)
            learned += len(leaf.subskills)
    return sessions, reviews, untimed, spent, learned


def median(values):
    values = sorted(values)
    mid = len(values) // 2
    return values[mid] if len(values) % 2 else (values[mid - 1] + values[mid]) / 2


def cmd_pace(args, roots, by_id):
    if args.id:
        top = find(by_id, args.id)
        groups = top.children or [top]
    else:
        groups = roots
    live = [leaf for g in groups for leaf in g.live_leaves()]
    sessions, reviews, untimed, spent, learned = pace_of(live)
    print(f"Closed logs with times: {len(sessions)} sessions, {len(reviews)} reviews"
          + (f" ({untimed} more without usable times)" if untimed else ""))
    if not sessions:
        print("No session has been timed yet, so there is no pace to report.")
        return
    print(f"Sessions: {sum(sessions) / 60:.1f} h in all, mean {sum(sessions) / len(sessions):.0f} min, "
          f"median {median(sessions):.0f} min")
    if reviews:
        print(f"Reviews:  {sum(reviews) / 60:.1f} h in all, mean {sum(reviews) / len(reviews):.0f} min")

    width = max([len(g.title) for g in groups] + [len("Everything else")]) + 2
    print(f"\n{'':{width}}sessions  hours  mean min  done leaves  min/subskill  below target")
    rows = [(g.title, g.live_leaves()) for g in groups]
    kinds = [("Formal proofs", [leaf for leaf in live if formal(leaf)]),
             ("Everything else", [leaf for leaf in live if not formal(leaf)])]
    overall = spent / learned if learned else None
    rates = {}
    for title, leaves in rows + [("", [])] + (kinds if any(k[1] for k in kinds[:1]) else []):
        if not title:
            print()
            continue
        times, _, _, minutes, count = pace_of(leaves)
        rates[title] = minutes / count if count else None
        done = sum(1 for leaf in leaves if leaf.status() == "done")
        print(f"{title:{width}}{len(times):>8}  {sum(times) / 60:>5.1f}  "
              f"{(f'{sum(times) / len(times):.0f}' if times else '-'):>8}  {done:>11}  "
              f"{(f'{rates[title]:.1f}' if rates[title] else '-'):>12}  "
              f"{sum(below_target(leaf) for leaf in leaves):>12}")

    if overall is None:
        print("\nNo leaf is done yet, so there is no rate per subskill and no projection.")
        return
    # Each group at its own rate where it has one, at the overall rate otherwise.
    left = sum(sum(below_target(leaf) for leaf in leaves) * (rates[title] or overall)
               for title, leaves in rows)
    mean = sum(sessions) / len(sessions)
    print(f"\nMinutes per subskill: {overall:.1f} over {learned} subskills in finished leaves "
          "(session time only; reviews are extra).")
    print(f"Left at that rate: about {left / 60:.0f} h, or {left / mean:.0f} sessions of {mean:.0f} min.")


# --- validation -------------------------------------------------------------

def shared_orders(siblings, where):
    seen, out = {}, []
    for n in siblings:
        if n.order in seen:
            out.append(f"{where} {seen[n.order].id} and {n.id} share order {n.order}")
        seen.setdefault(n.order, n)
    return out


def collect_problems(roots, by_id, problems):
    problems = list(problems) + shared_orders(roots, "roots")
    focus, bad = load_focus()
    problems += [bad] if bad else [f"{rel(FOCUS)}: unknown node {i!r}"
                                   for i in focus if i not in by_id]
    today = current_date()
    nested = False
    for node in by_id.values():
        where = str(rel(node.path))
        if not ID.match(str(node.id)):
            problems.append(f"{where}: id {node.id!r} is not kebab-case")
        problems += shared_orders(node.children, f"{where}: children")
        if not isinstance(node.meta.get("title"), str) or not node.meta["title"].strip():
            problems.append(f"{where}: missing title")
        if isinstance(node.meta.get("order"), bool) or not isinstance(node.meta.get("order"), int):
            problems.append(f"{where}: `order` must be a whole number")
        for p in node.prereqs:
            if p not in by_id:
                problems.append(f"{where}: unknown prerequisite {p!r}")
            elif (by_id[p] is node or by_id[p] in node.ancestors()
                  or node in by_id[p].ancestors()):
                nested = True
                problems.append(f"{where}: prerequisite {p!r} is the node itself, "
                                "one of its ancestors or one of its descendants")
        notes = node.dir / "notes.md"
        if notes.exists():
            try:
                if parse(notes).meta.get("node") != node.id:
                    problems.append(f"{rel(notes)}: `node` is not {node.id!r}")
            except (ValueError, yaml.YAMLError) as e:
                problems.append(f"{rel(notes)}: {e}")
        for key in node.meta:
            if key in LEAF_KEYS and not node.is_leaf:
                problems.append(f"{where}: `{key}` belongs on a leaf, not a branch")
            elif key not in NODE_KEYS | LEAF_KEYS:
                problems.append(f"{where}: unknown key `{key}`")
        logs = session_logs(node)
        if not node.is_leaf:
            if logs:
                problems.append(f"{where}: branch node has session logs")
            continue
        status = node.meta.get("status")
        if status not in STATUSES:
            problems.append(f"{where}: status must be one of {STATUSES}")
        if node.target not in (4, 5):
            problems.append(f"{where}: target_level must be 4 or 5")
        if not 4 <= len(node.subskills) <= 10:
            problems.append(f"{where}: leaf has {len(node.subskills)} subskills (want 4-10)")
        names = [s.get("name") for s in node.subskills if isinstance(s, dict)]
        for name in {n for n in names if n and names.count(n) > 1}:
            problems.append(f"{where}: two subskills are named {name!r}")
        for s in node.subskills:
            if not isinstance(s, dict) or not s.get("name"):
                problems.append(f"{where}: subskill without a name")
                continue
            for key in s.keys() - SUBSKILL_KEYS:
                problems.append(f"{where}: {s['name']!r} has unknown key `{key}`")
            level, tested = s.get("level", 0), s.get("last_tested")
            if isinstance(level, bool) or level not in range(6):
                problems.append(f"{where}: {s['name']!r} level must be 0-5")
                continue
            if tested and not as_date(tested):
                problems.append(f"{where}: {s['name']!r} last_tested is not a date")
            elif tested and as_date(tested) > today:
                problems.append(f"{where}: {s['name']!r} last_tested is in the future")
            if level > 0 and not tested:
                problems.append(f"{where}: {s['name']!r} has a level but was never tested")
            if level > 0 and status == "planned":
                problems.append(f"{where}: {s['name']!r} has a level but the leaf is planned")
            days = s.get("interval")
            if days is not None and (isinstance(days, bool) or not isinstance(days, int)
                                     or days < 1):
                problems.append(f"{where}: {s['name']!r} interval must be a number of days")
            banned = s.get("off_limits")
            if banned is not None and not (isinstance(banned, list) and banned and all(
                    isinstance(b, str) and b.strip() for b in banned)):
                problems.append(f"{where}: {s['name']!r} off_limits must be a list of names")
            run = s.get("unaided")
            if run is not None and (isinstance(run, bool) or not isinstance(run, int)
                                    or run < 1):
                problems.append(f"{where}: {s['name']!r} unaided must be a count")
        for log in logs:
            lwhere = str(rel(log))
            if not LOG_NAME.match(log.stem):
                problems.append(f"{lwhere}: log name must be YYYY-MM-DD[-n].md")
            meta = log_meta(log)
            if not meta:
                problems.append(f"{lwhere}: missing or unreadable frontmatter")
                continue
            if meta.get("node") != node.id:
                problems.append(f"{lwhere}: `node` is not {node.id!r}")
            if LOG_NAME.match(log.stem) and str(meta.get("date")) != log.stem[:10]:
                problems.append(f"{lwhere}: `date` does not match the file name")
            if meta.get("kind") not in LOG_KINDS:
                problems.append(f"{lwhere}: kind must be one of {LOG_KINDS}")
            if meta.get("state") not in LOG_STATES:
                problems.append(f"{lwhere}: state must be one of {LOG_STATES}")
            if len(meta.get("subskills") or []) > len(node.subskills):
                problems.append(f"{where}: has {len(node.subskills)} subskills but "
                                f"{log.name} recorded {len(meta['subskills'])}; a leaf with "
                                "logs keeps its subskills in place and adds new ones at the end")
    # A nested prerequisite is a cycle already reported above.
    cycle = None if nested else find_cycle(leaf_needs(by_id))
    if cycle:
        problems.append("prerequisites form a cycle: " + " -> ".join(cycle))
    return problems


# --- lint -------------------------------------------------------------------

LINT_SUBSKILLS = 8
LINT_NAME_LENGTH = 200
WORD = re.compile(r"\w+")
COMMON_WORDS = frozenset("a an and are as at be by for from how in is it its of on or "
                         "that the to two using when which why with without".split())


def closures(needs):
    """Leaf id -> every leaf it needs, directly or through other leaves."""
    full = {}

    def close(leaf):
        if leaf not in full:
            full[leaf] = set()  # cycles are reported by check; this just terminates
            full[leaf] = set(needs.get(leaf, ())).union(
                *(close(d) for d in needs.get(leaf, ())))
        return full[leaf]

    sys.setrecursionlimit(max(sys.getrecursionlimit(), 4 * len(needs) + 100))
    for leaf in needs:
        close(leaf)
    return full


def lint_prerequisites(roots, by_id):
    out = []
    order = {leaf.id: i for i, leaf in enumerate(l for r in roots for l in r.leaves())}
    own = {n.id: {leaf.id for p in n.prereqs if p in by_id for leaf in by_id[p].leaves()}
           for n in by_id.values()}
    full = closures({i: own[i].union(*(own[a.id] for a in by_id[i].ancestors()))
                     for i in own if by_id[i].is_leaf})

    def covers(p):
        leaves = {leaf.id for leaf in by_id[p].leaves()}
        return leaves.union(*(full.get(leaf, set()) for leaf in leaves))

    for node in by_id.values():
        where = str(rel(node.path))
        listed = [p for p in node.prereqs if p in by_id]
        inherited = [p for a in node.ancestors() for p in a.prereqs if p in by_id]
        for p in listed:
            wanted = {leaf.id for leaf in by_id[p].leaves()}
            by = next((q for q in inherited + [q for q in listed if q != p]
                       if wanted <= covers(q) and (q in inherited or wanted != covers(q)
                                                   or listed.index(q) < listed.index(p))),
                      None)
            if by:
                out.append(f"{where}: prerequisite {p} is already implied by {by}")
            first = min((order[l.id] for l in node.leaves() if l.id in order), default=None)
            last = max((order[i] for i in wanted if i in order), default=None)
            if None not in (first, last) and last > first:
                out.append(f"{where}: prerequisite {p} comes later in tree order")
    return out


def lint_names(by_id):
    """Subskills in different leaves that say nearly the same thing."""
    names = [(n, i, s["name"]) for n in by_id.values() if n.is_leaf
             for i, s in enumerate(n.subskills, 1) if isinstance(s, dict) and s.get("name")]
    words = [frozenset(WORD.findall(name.lower())) - COMMON_WORDS for _, _, name in names]
    index = {}
    for k, w in enumerate(words):
        for word in w:
            index.setdefault(word, []).append(k)
    out = []
    for k, w in enumerate(words):
        if len(w) < 4:
            continue
        # Any near-duplicate shares one of the three rarest words.
        rare = sorted(w, key=lambda word: len(index[word]))[:3]
        for j in sorted({j for word in rare for j in index[word] if j > k}):
            if names[j][0] is not names[k][0] and len(w & words[j]) >= 0.8 * len(w | words[j]):
                out.append(f"{names[k][0].id} #{names[k][1]} and {names[j][0].id} "
                           f"#{names[j][1]} read alike: {names[k][2]!r}")
    return out


def path_id(node):
    """The id a node would have if it were named after its path."""
    return "-".join(node.dir.relative_to(TREE).parts)


def collect_lint(roots, by_id):
    """Things worth a look that are not errors."""
    out = lint_prerequisites(roots, by_id)
    for node in by_id.values():
        if node.id != path_id(node):
            out.append(f"{rel(node.path)}: id {node.id} does not match its path "
                       f"({path_id(node)})" + ("" if frozen(node) else
                                               "; `reid` can still change it"))
        if not node.is_leaf:
            continue
        where = str(rel(node.path))
        if len(node.subskills) > LINT_SUBSKILLS:
            out.append(f"{where}: {len(node.subskills)} subskills; more than "
                       f"{LINT_SUBSKILLS} rarely fit one session")
        for i, s in enumerate(node.subskills, 1):
            if isinstance(s, dict) and len(str(s.get("name") or "")) > LINT_NAME_LENGTH:
                out.append(f"{where}: subskill {i} has a name of {len(s['name'])} characters; "
                           "off-limits declarations belong in `off_limits`")
        logged = [(p, log_meta(p).get("subskills")) for p in session_logs(node)]
        logged = [(p, names) for p, names in logged if names]
        if logged:
            log, before = logged[-1]
            now = [s.get("name") for s in node.subskills if isinstance(s, dict)]
            for i, (old, new) in enumerate(zip(before, now), 1):
                if old != new:
                    out.append(f"{where}: subskill {i} was {old!r} in {log.name}; "
                               "reworded, or a different subskill?")
    return out + lint_names(by_id)


def cmd_check(args, roots, by_id, problems):
    problems = collect_problems(roots, by_id, problems)
    for p in problems:
        print("PROBLEM:", p)
    if args.lint and not any("form a cycle" in p for p in problems):
        for line in collect_lint(roots, by_id):
            print("LINT:", line)
    if problems:
        sys.exit(1)
    print(f"OK: {len(by_id)} nodes")


def hook_target():
    """True if the hook's input names a file under the tree."""
    try:
        target = json.load(sys.stdin).get("tool_input", {}).get("file_path", "")
    except (ValueError, AttributeError):
        return False
    return bool(target) and Path(target).resolve().is_relative_to(TREE.resolve())


def cmd_hook(args, roots, by_id, problems):
    """PostToolUse hook: validate the tree after a write under it."""
    problems = collect_problems(roots, by_id, problems)
    if problems:
        print("tools/tree.py check found problems after this write:", file=sys.stderr)
        for p in problems:
            print("  " + p, file=sys.stderr)
        sys.exit(2)


# --- guard ------------------------------------------------------------------

# What `record` writes on a subskill, and the value a new subskill starts with.
RECORDED = {"level": 0, "last_tested": None, "unaided": None, "interval": None}


def text_meta(text):
    """The frontmatter of a file's text as a mapping, or None."""
    m = FRONTMATTER.match(text)
    try:
        meta = yaml.safe_load(m.group(1)) if m else None
    except yaml.YAMLError:
        return None
    return meta if isinstance(meta, dict) else None


def committed_text(path):
    """The last committed text of a file in the tree, or None. `./` reads the
    path from the tree, which need not be the root of its repository."""
    try:
        result = subprocess.run(
            ["git", "-C", str(TREE), "show", f"HEAD:./{path.relative_to(TREE.resolve()).as_posix()}"],
            capture_output=True, text=True, encoding="utf-8")
    except (OSError, ValueError):
        return None
    return result.stdout if result.returncode == 0 else None


def guard_problems(tool_input):
    """Why a Write or Edit may not go ahead: it changes a closed log, or a
    value in a node.md that only `record` and `mark` write."""
    target = tool_input.get("file_path")
    if not isinstance(target, str) or not target:
        return []
    path = Path(target).resolve()
    if not path.is_relative_to(TREE.resolve()):
        return []
    try:
        old = path.read_text(encoding="utf-8") if path.is_file() else None
    except (OSError, UnicodeDecodeError):
        return []
    inside = path.relative_to(TREE.resolve()).parts[:-1]
    if path.suffix == ".md" and inside and inside[-1] == "sessions":
        if old is not None and (text_meta(old) or {}).get("state") == "closed":
            return [f"{rel(path)}: a closed log is never edited; correct it with a "
                    "new log (`tools/tree.py log <id>`)"]
        return []
    if path.name != "node.md" or any(d.startswith(".") or d in NOT_NODES for d in inside):
        return []
    if isinstance(tool_input.get("content"), str):
        new = tool_input["content"]
    elif isinstance(tool_input.get("old_string"), str) and isinstance(tool_input.get("new_string"), str):
        count = -1 if tool_input.get("replace_all") else 1
        new = (old or "").replace(tool_input["old_string"], tool_input["new_string"], count) \
            if tool_input["old_string"] else tool_input["new_string"]
    else:
        return []
    before, after = text_meta(old or ""), text_meta(new)
    if after is None:
        # Refused, so that a node is never left unreadable between edits:
        # values `record` wrote since the last commit could not be told from
        # hand edits in the repair.
        return [f"{rel(path)}: this would leave the frontmatter unreadable; "
                "write it as valid YAML between the `---` lines"]
    if old is not None and before is None:
        # The file on disk cannot be read, broken by something other than a
        # Write or Edit: judge the repair against the last committed copy, or
        # against the starting values when there is none.
        before = text_meta(committed_text(path) or "")
    before = before or {}
    out = []
    status = after.get("status")
    if status is not None and status != before.get("status", "planned"):
        out.append(f"{rel(path)}: status {before.get('status', 'planned')} -> {status} "
                   "is written by `tools/tree.py mark`, not by hand")
    was, now = before.get("subskills"), after.get("subskills")
    was = was if isinstance(was, list) else []
    for i, sub in enumerate(now if isinstance(now, list) else [], 1):
        if not isinstance(sub, dict):
            continue
        prev = was[i - 1] if i <= len(was) and isinstance(was[i - 1], dict) else {}
        for key, start in RECORDED.items():
            a, b = prev.get(key, start), sub.get(key, start)
            if a != b:
                out.append(f"{rel(path)}: subskill {i} {key} {a} -> {b} "
                           "is written by `tools/tree.py record`, not by hand")
    return out


def cmd_guard():
    """PreToolUse hook: refuse a write the rules for the tree forbid."""
    try:
        tool_input = json.load(sys.stdin).get("tool_input") or {}
    except (ValueError, AttributeError):
        return
    problems = guard_problems(tool_input) if isinstance(tool_input, dict) else []
    if problems:
        print("tools/tree.py guard refused this write:", file=sys.stderr)
        for p in problems:
            print("  " + p, file=sys.stderr)
        sys.exit(2)


# --- writing ----------------------------------------------------------------

def frontmatter_lines(path):
    """Return (lines, index of the closing --- line)."""
    lines = path.read_text(encoding="utf-8").split("\n")
    if lines[0].strip() != "---":
        sys.exit(f"{rel(path)}: missing frontmatter")
    for i in range(1, len(lines)):
        if lines[i].strip() == "---":
            return lines, i
    sys.exit(f"{rel(path)}: unterminated frontmatter")


def set_key(lines, start, end, indent, key, value):
    """Set `key: value` among lines[start:end] at the given indent, inserting it
    if absent; a value of None removes the key. Returns the change in length."""
    pat = re.compile(rf"^{' ' * indent}{re.escape(key)}:")
    for i in range(start, end):
        if pat.match(lines[i]):
            if value is None:
                del lines[i]
                return -1
            lines[i] = f"{' ' * indent}{key}: {value}"
            return 0
    if value is None:
        return 0
    lines.insert(end, f"{' ' * indent}{key}: {value}")
    return 1


def write_text(path, text):
    """Replace a file in one step, so an interrupted write cannot truncate it."""
    tmp = path.with_name(f".{path.name}.tmp")
    tmp.write_text(text, encoding="utf-8")
    os.replace(tmp, path)


def write_checked(path, lines):
    text = "\n".join(lines)
    m = FRONTMATTER.match(text)
    try:
        ok = m and isinstance(yaml.safe_load(m.group(1)), dict)
    except yaml.YAMLError:
        ok = False
    if not ok:
        sys.exit(f"{rel(path)}: refusing to write, the result would not parse")
    write_text(path, text)


def cmd_record(args, roots, by_id):
    node = find_leaf(by_id, args.id)
    if not 1 <= args.n <= len(node.subskills):
        sys.exit(f"{node.id} has subskills 1-{len(node.subskills)}")
    if args.level is not None and args.level not in range(6):
        sys.exit("level must be 0-5")
    sub = node.subskills[args.n - 1]
    old = sub.get("level", 0)
    new = old if args.level is None else args.level
    today = current_date().isoformat()
    if args.date:
        if not as_date(args.date) or as_date(args.date) > current_date():
            sys.exit("--date must be YYYY-MM-DD and not in the future")
        today = args.date
    before = sub.get("last_tested") or "never"
    if args.unaided and new < old:
        sys.exit(f"--unaided records a check that passed, and level {old} -> {new} "
                 "records one that failed; record it without --unaided.")
    # Unaided checks in a row. A check that failed or needed help ends the
    # run. A subskill already at 4 has made its two, and keeps them when 5 is
    # lowered to 4.
    run = UNAIDED_FOR_INDEPENDENT if old >= 4 else sub.get("unaided") or 0
    if args.unaided:
        run += 1
    elif not 4 <= new < old:
        run = 0
    if new >= 4 and run < UNAIDED_FOR_INDEPENDENT:
        sys.exit(f"level {new} needs {UNAIDED_FOR_INDEPENDENT} unaided checks in a row and "
                 f"this would be {run}. Pass --unaided if the answer needed no help; "
                 "otherwise record 3 or lower.")

    lines, end = frontmatter_lines(node.path)
    starts = [i for i in range(1, end) if re.match(r"^\s*- name:", lines[i])]
    if len(starts) != len(node.subskills):
        sys.exit(f"{rel(node.path)}: cannot locate subskills; expected one "
                 "`- name:` line each")
    start = starts[args.n - 1]
    dash = len(lines[start]) - len(lines[start].lstrip())
    stop = start + 1
    while stop < end and (not lines[stop].strip()
                          or len(lines[stop]) - len(lines[stop].lstrip()) > dash):
        stop += 1
    while not lines[stop - 1].strip():
        stop -= 1
    done = node.status() == "done"
    days = next_interval(sub, new, as_date(today), args.unaided)
    added = set_key(lines, start + 1, stop, dash + 2, "level", new)
    added += set_key(lines, start + 1, stop + added, dash + 2, "last_tested", today)
    # Stored only for a subskill in review, once it differs from the first
    # interval for the level.
    added += set_key(lines, start + 1, stop + added, dash + 2, "interval",
                     days if days != REVIEW_DAYS[new] and in_review(new, done) else None)
    # Kept only while it still decides something: below level 4.
    added += set_key(lines, start + 1, stop + added, dash + 2, "unaided",
                     run if run and new < 4 else None)
    activated = node.meta.get("status") == "planned"
    if activated:
        set_key(lines, 1, end + added, 0, "status", "active")
    write_checked(node.path, lines)

    change = f"{old} -> {new}" if new != old else f"held at {old}"
    print(f"{node.id} #{args.n} {sub.get('name')!r}: {change}, last tested {today} "
          f"(was {before})")
    if new >= REVIEW_FROM_LEVEL:
        print(f"next review in {days} days")
    if new < 4 and args.unaided:
        print(f"unaided checks in a row: {run} of {UNAIDED_FOR_INDEPENDENT} for level 4")
    if activated:
        print("status: planned -> active")
    if node.status() == "done" and new < node.target:
        print(f"SLIPPED: below target {node.target} on a done leaf; it stays done "
              "and is listed first by `due`")


def cmd_mark(args, roots, by_id):
    node = find_leaf(by_id, args.id)
    if args.status == "done":
        short = [s.get("name") for s in node.subskills if s.get("level", 0) < node.target]
        if short:
            sys.exit(f"{node.id} cannot be done: {len(short)} subskill(s) below "
                     f"target {node.target}")
    if args.status == "planned" and any(s.get("level", 0) for s in node.subskills):
        sys.exit(f"{node.id} cannot be planned: it has recorded levels; "
                 "use active")
    old = node.meta.get("status")
    lines, end = frontmatter_lines(node.path)
    set_key(lines, 1, end, 0, "status", args.status)
    write_checked(node.path, lines)
    print(f"{node.id}: status {old} -> {args.status}")


def frozen(node):
    """Why a node's id can no longer change, or None. An id is frozen by the
    first log or recorded level of the node or of any leaf under it."""
    for leaf in node.leaves():
        if session_logs(leaf):
            return f"{leaf.id} has session logs"
        if any(isinstance(s, dict) and (s.get("level") or s.get("last_tested"))
               for s in leaf.subskills):
            return f"{leaf.id} has recorded levels"
    return None


def cmd_reid(args, roots, by_id):
    """Give a node a new id, and its descendants whose ids begin with the old
    one the matching new ids. Rewrites every prerequisite, the focus list and
    the notes; renames the directory when the new id says what it should be."""
    if args.old not in by_id:
        sys.exit(f"no node with id {args.old!r}; reid takes the whole id")
    node = by_id[args.old]
    if not ID.match(args.new):
        sys.exit(f"{args.new!r} is not kebab-case")
    why = frozen(node)
    if why:
        sys.exit(f"{args.old} cannot be given a new id: {why}")
    below, stack = [], [node]
    while stack:
        n = stack.pop()
        below.append(n)
        stack += n.children
    renames = {n.id: args.new + n.id[len(args.old):] for n in below
               if n.id == args.old or n.id.startswith(args.old + "-")}
    for new in renames.values():
        if new in by_id and new not in renames:
            sys.exit(f"{new} is already a node")
    token = re.compile(r"(?<![a-z0-9-])(" + "|".join(
        re.escape(i) for i in sorted(renames, key=len, reverse=True)) + r")(?![a-z0-9-])")
    swap = lambda text: token.sub(lambda m: renames[m.group(1)], text)
    changed = 0
    for n in by_id.values():
        lines, end = frontmatter_lines(n.path)
        new = [swap(l) if i <= end and not re.match(r"\s*(- )?(name|title|source):", l) else l
               for i, l in enumerate(lines)]
        if new != lines:
            write_checked(n.path, new)
            changed += 1
        notes = n.dir / "notes.md"
        if n.id in renames and notes.exists():
            write_text(notes, swap(notes.read_text(encoding="utf-8")))
    if FOCUS.exists():
        write_text(FOCUS, swap(FOCUS.read_text(encoding="utf-8")))
    print(f"{args.old} -> {args.new}: {len(renames)} id(s), {changed} file(s) rewritten")
    parent = "-".join(node.dir.parent.relative_to(TREE).parts)
    slug = args.new[len(parent) + 1:] if parent and args.new.startswith(parent + "-") else (
        "" if parent else args.new)
    target = node.dir.parent / slug
    if slug and slug not in NOT_NODES and target != node.dir:
        if target.exists():
            print(f"directory not renamed: {rel(target)} exists")
        else:
            os.rename(node.dir, target)
            print(f"moved {rel(node.dir)} -> {rel(target)}")


def cmd_log(args, roots, by_id):
    node = find_leaf(by_id, args.id)
    today = current_date().isoformat()
    for p in open_logs(node):
        if log_meta(p).get("kind") != args.kind:
            continue
        if args.kind == "session":
            sys.exit(f"an open session log already exists: {rel(p)}\n"
                     f"append to it, or close it with `tools/tree.py close {node.id}`")
        # A review log is a few lines written from another session. One left
        # open today is this session's and is used again; an older one was
        # abandoned and is closed, so it cannot block reviews of the leaf.
        if p.stem[:10] == today:
            print(rel(p))
            return
        close_log(p)
        print(f"closed a review log left open earlier: {rel(p)}", file=sys.stderr)
    sessions = node.dir / "sessions"
    sessions.mkdir(exist_ok=True)
    path, n = sessions / f"{today}.md", 1
    while path.exists():
        n += 1
        path = sessions / f"{today}-{n}.md"
    if args.kind == "session":
        count = sum(1 for p in session_logs(node) if log_meta(p).get("kind") == "session")
        heading = f"# {node.title}: session {count + 1}, {today}"
    else:
        heading = f"# {node.title}: review, {today}"
    # The subskills as they stand, so that a number in this log still means
    # the same subskill after the leaf has been edited.
    names = yaml.safe_dump({"subskills": [s.get("name") for s in node.subskills]},
                           allow_unicode=True, width=10 ** 6, default_flow_style=False)
    write_text(path, f"---\nnode: {node.id}\ndate: {today}\nkind: {args.kind}\n"
                     f"state: open\nstarted: \"{clock()}\"\n{names}---\n{heading}\n\n"
                     "## Covered\n")
    print(rel(path))


def clock():
    return f"{current_date()} {datetime.datetime.now():%H:%M}"


def close_log(path):
    lines, end = frontmatter_lines(path)
    set_key(lines, 1, end, 0, "state", "closed")
    set_key(lines, 1, end, 0, "ended", f'"{clock()}"')
    write_checked(path, lines)


def cmd_close(args, roots, by_id):
    node = find_leaf(by_id, args.id)
    logs = open_logs(node)
    for p in logs:
        close_log(p)
        print("closed:", rel(p))
    if not logs:
        print(f"{node.id} has no open logs")


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("list")
    p.add_argument("id", nargs="?")
    p.add_argument("--depth", type=int)
    sub.add_parser("next").add_argument("id", nargs="?")
    sub.add_parser("show").add_argument("id")
    p = sub.add_parser("due")
    p.add_argument("--under")
    p.add_argument("--exclude")
    p.add_argument("--prefer")
    p.add_argument("--limit", type=int, default=5)
    p = sub.add_parser("status")
    p.add_argument("id", nargs="?")
    p.add_argument("--depth", type=int)
    sub.add_parser("pace").add_argument("id", nargs="?")
    sub.add_parser("check").add_argument("--lint", action="store_true")
    sub.add_parser("hook")
    sub.add_parser("guard")
    p = sub.add_parser("record")
    p.add_argument("id")
    p.add_argument("n", type=int)
    p.add_argument("level", type=int, nargs="?")
    p.add_argument("--date", help="the day it was tested, if not today")
    p.add_argument("--unaided", action="store_true",
                   help="the answer was right with no hint or narrowing question")
    p = sub.add_parser("mark")
    p.add_argument("id")
    p.add_argument("status", choices=STATUSES)
    p = sub.add_parser("log")
    p.add_argument("id")
    p.add_argument("--kind", choices=LOG_KINDS, default="session")
    sub.add_parser("close").add_argument("id")
    p = sub.add_parser("reid")
    p.add_argument("old")
    p.add_argument("new")
    p = sub.add_parser("focus")
    p.add_argument("ids", nargs="*", metavar="id")
    p.add_argument("--clear", action="store_true")
    args = ap.parse_args()

    # The guard looks at one file and never reads the tree.
    if args.cmd == "guard":
        cmd_guard()
        return
    # The hook fires on every write in the project; read the tree only for
    # writes that land in it.
    if args.cmd == "hook" and not hook_target():
        return
    roots, by_id, problems = load()
    if args.cmd in ("check", "hook"):
        {"check": cmd_check, "hook": cmd_hook}[args.cmd](args, roots, by_id, problems)
        return
    for p in problems:
        print("warning:", p, file=sys.stderr)
    {"list": cmd_list, "next": cmd_next, "show": cmd_show, "due": cmd_due,
     "status": cmd_status, "pace": cmd_pace, "record": cmd_record, "mark": cmd_mark, "log": cmd_log,
     "close": cmd_close, "focus": cmd_focus, "reid": cmd_reid}[args.cmd](args, roots, by_id)


if __name__ == "__main__":
    main()
