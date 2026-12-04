#!/usr/bin/env python3
"""Query the learn tree under tree/. See CLAUDE.md for the node format.

Commands:
  list [id]              print the tree (or one subtree) with status and progress
  next                   print the next leaf to learn
  show <id>              print one node's details and its ancestors
  due [--exclude id] [--limit n]
                         subskills due for spaced review, most overdue first
  status [id]            dashboard: tree, totals, next session, reviews due,
                         leaves whose notes.md is behind their session logs
  check                  validate the tree; exit 1 on problems
"""
import argparse
import datetime
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
TREE = ROOT / "tree"
STATUSES = ("planned", "active", "done")
# Days until a subskill at a given level is due for review again.
REVIEW_DAYS = {0: 1, 1: 2, 2: 3, 3: 7, 4: 21, 5: 60}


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
        states = {leaf.status() for leaf in self.leaves()}
        if states == {"done"}:
            return "done"
        return "planned" if states == {"planned"} else "active"

    def progress(self):
        """Fraction of the way to target, over all subskills below this node."""
        earned = total = 0
        for leaf in self.leaves():
            for s in leaf.subskills:
                earned += min(s.get("level", 0), leaf.target)
                total += leaf.target
        return earned / total if total else 0.0

    def ancestors(self):
        out, n = [], self.parent
        while n:
            out.append(n)
            n = n.parent
        return out[::-1]


def parse(path):
    text = path.read_text(encoding="utf-8")
    if not text.startswith("---"):
        raise ValueError("missing frontmatter")
    _, front, body = text.split("---", 2)
    meta = yaml.safe_load(front) or {}
    if not isinstance(meta, dict):
        raise ValueError("frontmatter is not a mapping")
    return Node(path, meta, body)


def load():
    """Return (roots, nodes_by_id, problems)."""
    by_dir, problems = {}, []
    for path in sorted(TREE.rglob("node.md")):
        try:
            by_dir[path.parent] = parse(path)
        except (ValueError, yaml.YAMLError) as e:
            problems.append(f"{path.relative_to(ROOT)}: {e}")
    roots, by_id = [], {}
    for d, node in by_dir.items():
        parent = by_dir.get(d.parent)
        if parent:
            node.parent = parent
            parent.children.append(node)
        elif d.parent == TREE:
            roots.append(node)
        else:
            problems.append(f"{node.path.relative_to(ROOT)}: parent directory has no node.md")
        if node.id in by_id:
            problems.append(f"duplicate id {node.id!r}: {node.path.relative_to(ROOT)}")
        elif node.id:
            by_id[node.id] = node
    key = lambda n: (n.order, n.title)
    roots.sort(key=key)
    for node in by_dir.values():
        node.children.sort(key=key)
    return roots, by_id, problems


def bar(frac, width=10):
    filled = round(frac * width)
    return "█" * filled + "░" * (width - filled)


def as_date(value):
    if isinstance(value, datetime.date):
        return value
    if isinstance(value, str):
        try:
            return datetime.date.fromisoformat(value)
        except ValueError:
            return None
    return None


def log_key(path):
    """Sort key putting 2026-12-04 before 2026-12-04-2 before 2026-12-04-10."""
    date, n = path.stem[:10], path.stem[11:]
    return (date, int(n) if n.isdigit() else 1)


def print_tree(node, depth=0):
    label = "  " * depth + node.title
    print(f"{label:<44} [{bar(node.progress())}] {node.progress():>4.0%}  "
          f"{node.status():<8} {node.id}")
    for c in node.children:
        print_tree(c, depth + 1)


def prereqs_met(node, by_id):
    # Prerequisites on a branch apply to everything under it.
    for n in node.ancestors() + [node]:
        for p in n.prereqs:
            if p in by_id and by_id[p].status() != "done":
                return False
    return True


def find(by_id, node_id):
    if node_id not in by_id:
        sys.exit(f"no node with id {node_id!r}; run `tools/tree.py list`")
    return by_id[node_id]


def cmd_list(args, roots, by_id):
    tops = [find(by_id, args.id)] if args.id else roots
    if not tops:
        print("The tree is empty. Plan a topic with /learn-plan.")
    for n in tops:
        print_tree(n)


def cmd_next(args, roots, by_id, leaves=None):
    if leaves is None:
        leaves = [leaf for r in roots for leaf in r.leaves()]
    open_leaves = [n for n in leaves if n.status() != "done"]
    ready = [n for n in open_leaves if prereqs_met(n, by_id)]
    if not open_leaves:
        print("Nothing left to learn: every leaf is done (or the tree is empty).")
    elif not ready:
        print("No leaf has its prerequisites met. Blocked leaves:")
        for n in open_leaves:
            print(f"  {n.id}")
    else:
        # Finish what is started before opening something new.
        pick = next((n for n in ready if n.status() == "active"), ready[0])
        print(pick.id)


def cmd_show(args, roots, by_id):
    node = find(by_id, args.id)
    print("path:", node.path.relative_to(ROOT))
    print("breadcrumb:", " > ".join(n.title for n in node.ancestors() + [node]))
    print(f"status: {node.status()}   progress: {node.progress():.0%}   "
          f"target level: {node.target}")
    for p in node.prereqs:
        state = by_id[p].status() if p in by_id else "MISSING"
        print(f"prerequisite: {p} ({state})")
    if node.is_leaf:
        for s in node.subskills:
            print(f"  [{bar(s.get('level', 0) / 5)}] {s.get('level', 0)}/5  "
                  f"{s.get('name')}  (last tested: {s.get('last_tested') or 'never'})")
        logs = sorted((node.dir / "sessions").glob("*.md"), key=log_key)
        print("sessions:", len(logs))
        if logs:
            print("latest session:", logs[-1].relative_to(ROOT))
    else:
        for c in node.children:
            print(f"  child: {c.id} ({c.status()}, {c.progress():.0%})")
    notes = node.dir / "notes.md"
    print("notes:", notes.relative_to(ROOT) if notes.exists() else "none yet")
    for n in node.ancestors() + [node]:
        if n.body:
            print(f"\n--- {n.title} ---\n{n.body}")


def cmd_due(args, roots, by_id):
    today = datetime.date.today()
    rows = []
    for node in by_id.values():
        if not node.is_leaf or node.id == args.exclude:
            continue
        for s in node.subskills:
            tested = as_date(s.get("last_tested"))
            if not tested:
                continue
            overdue = (today - tested).days - REVIEW_DAYS.get(s.get("level", 0), 7)
            if overdue >= 0:
                rows.append((overdue, node.id, s.get("name"), s.get("level", 0), tested))
    rows.sort(key=lambda r: -r[0])
    if not rows:
        print("Nothing is due for review.")
    for overdue, node_id, name, level, tested in rows[: args.limit]:
        print(f"{node_id} | {name} | level {level} | last tested {tested} | "
              f"{overdue}d overdue")


def session_logs(node):
    return sorted((node.dir / "sessions").glob("*.md"), key=log_key)


def notes_stale(node):
    """True if the leaf has a session log its notes.md does not cover."""
    logs = session_logs(node)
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


def cmd_status(args, roots, by_id):
    tops = [find(by_id, args.id)] if args.id else roots
    if not tops:
        print("The tree is empty. Plan a topic with /learn-plan.")
        return
    for n in tops:
        print_tree(n)

    leaves = [leaf for n in tops for leaf in n.leaves()]
    counts = {s: sum(1 for n in leaves if n.status() == s) for s in STATUSES}
    logs = sorted((log for n in leaves for log in session_logs(n)), key=lambda p: p.stem)
    print(f"\nLeaves: {counts['done']} done, {counts['active']} active, "
          f"{counts['planned']} planned ({len(leaves)} total)")
    print(f"Sessions logged: {len(logs)}"
          + (f", latest {logs[-1].stem[:10]} ({logs[-1].parent.parent.name})" if logs else ""))

    print("\nNext up:")
    cmd_next(args, roots, by_id, leaves)

    print("\nDue for review:")
    today = datetime.date.today()
    rows = []
    for node in leaves:
        for s in node.subskills:
            tested = as_date(s.get("last_tested"))
            if tested:
                overdue = (today - tested).days - REVIEW_DAYS.get(s.get("level", 0), 7)
                if overdue >= 0:
                    rows.append((overdue, node.id, s.get("name"), s.get("level", 0)))
    rows.sort(key=lambda r: -r[0])
    for overdue, node_id, name, level in rows[:10]:
        print(f"  {overdue:>3}d overdue  level {level}  {name}  ({node_id})")
    if len(rows) > 10:
        print(f"  ... and {len(rows) - 10} more")
    if not rows:
        print("  nothing")

    stale = [n.id for n in leaves if notes_stale(n)]
    if stale:
        print("\nNotes out of date (run the scribe on these):")
        for node_id in stale:
            print(f"  {node_id}")


def cmd_check(args, roots, by_id, problems):
    for node in by_id.values():
        where = str(node.path.relative_to(ROOT))
        for p in node.prereqs:
            if p not in by_id:
                problems.append(f"{where}: unknown prerequisite {p!r}")
        if not node.is_leaf:
            if node.subskills:
                problems.append(f"{where}: branch node has subskills")
            continue
        if node.meta.get("status") not in STATUSES:
            problems.append(f"{where}: status must be one of {STATUSES}")
        if not 4 <= len(node.subskills) <= 10:
            problems.append(f"{where}: leaf has {len(node.subskills)} subskills (want 4-10)")
        for s in node.subskills:
            if not isinstance(s, dict) or not s.get("name"):
                problems.append(f"{where}: subskill without a name")
                continue
            if s.get("level", 0) not in range(6):
                problems.append(f"{where}: {s['name']!r} level must be 0-5")
            if s.get("last_tested") and not as_date(s["last_tested"]):
                problems.append(f"{where}: {s['name']!r} last_tested is not a date")
    for path in TREE.rglob("node.md"):
        try:
            if not parse(path).id:
                problems.append(f"{path.relative_to(ROOT)}: missing id")
        except (ValueError, yaml.YAMLError):
            pass  # already reported by load()
    for p in problems:
        print("PROBLEM:", p)
    if problems:
        sys.exit(1)
    print(f"OK: {len(by_id)} nodes")


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("list").add_argument("id", nargs="?")
    sub.add_parser("next")
    sub.add_parser("show").add_argument("id")
    due = sub.add_parser("due")
    due.add_argument("--exclude")
    due.add_argument("--limit", type=int, default=5)
    sub.add_parser("status").add_argument("id", nargs="?")
    sub.add_parser("check")
    args = ap.parse_args()

    roots, by_id, problems = load()
    if args.cmd == "check":
        cmd_check(args, roots, by_id, problems)
        return
    for p in problems:
        print("warning:", p, file=sys.stderr)
    {"list": cmd_list, "next": cmd_next, "show": cmd_show, "due": cmd_due,
     "status": cmd_status}[args.cmd](
        args, roots, by_id)


if __name__ == "__main__":
    main()
