"""Tests for tools/tree.py, run against a throwaway tree.

    python3 -m unittest discover tests
"""
import datetime
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parent.parent / "tools" / "tree.py"
TODAY = datetime.date.today()


def ago(days):
    return (TODAY - datetime.timedelta(days=days)).isoformat()


def leaf(node_id, order, status="planned", levels=(0, 0, 0, 0), tested=None,
         target=4, prereqs=None):
    out = [f"id: {node_id}", f'title: "{node_id} title"', f"order: {order}"]
    if prereqs:
        out.append(f"prerequisites: [{', '.join(prereqs)}]")
    out += [f"status: {status}", f"target_level: {target}", "subskills:"]
    for i, level in enumerate(levels, 1):
        out += [f'  - name: "Skill {i}: explain it"', f"    level: {level}",
                f"    last_tested: {tested or 'null'}"]
    return "---\n" + "\n".join(out) + "\n---\n\nScope.\n"


def branch(node_id, order):
    return f"---\nid: {node_id}\ntitle: {node_id}\norder: {order}\n---\n\nSummary.\n"


class TreeTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.tree = Path(self.tmp.name) / "tree"
        self.write("a/node.md", branch("a", 1))
        self.write("a/one/node.md", leaf("a-one", 1))
        self.write("a/two/node.md", leaf("a-two", 2, prereqs=["a-one"]))
        self.write("b/node.md", branch("b", 2))
        self.write("b/one/node.md", leaf("b-one", 1))

    def tearDown(self):
        self.tmp.cleanup()

    def write(self, path, text):
        target = self.tree / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text, encoding="utf-8")

    def read(self, path):
        return (self.tree / path).read_text(encoding="utf-8")

    def run_tool(self, *args, stdin=None):
        return subprocess.run([sys.executable, str(SCRIPT), *args], input=stdin,
                              capture_output=True, text=True,
                              env={**os.environ, "LEARN_TREE": str(self.tree),
                                   "LEARN_TODAY": TODAY.isoformat()})

    def ok(self, *args):
        result = self.run_tool(*args)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        return result.stdout

    def fails(self, *args):
        result = self.run_tool(*args)
        self.assertNotEqual(result.returncode, 0, result.stdout)
        return result.stdout + result.stderr

    # check

    def test_check_passes_on_valid_tree(self):
        self.assertIn("OK: 5 nodes", self.ok("check"))

    def test_check_allows_prerequisite_that_comes_later(self):
        self.write("a/one/node.md", leaf("a-one", 1, prereqs=["b-one"]))
        self.ok("check")
        self.assertEqual(self.ok("next").strip(), "b-one")

    def test_check_rejects_prerequisite_cycle(self):
        self.write("a/one/node.md", leaf("a-one", 1, prereqs=["a-two"]))
        self.assertIn("form a cycle: a-one -> a-two -> a-one", self.fails("check"))
        self.write("a/one/node.md", leaf("a-one", 1))
        self.write("b/node.md", branch("b", 2).replace("order: 2", "order: 2\nprerequisites: [a-two]"))
        self.write("a/two/node.md", leaf("a-two", 2, prereqs=["b-one"]))
        self.assertIn("form a cycle", self.fails("check"))

    def test_check_rejects_prerequisite_on_own_ancestor(self):
        self.write("a/one/node.md", leaf("a-one", 1, prereqs=["a"]))
        self.assertIn("one of its ancestors", self.fails("check"))

    def test_check_rejects_shared_order_among_siblings_and_roots(self):
        self.write("b/node.md", branch("b", 1))
        self.assertIn("roots a and b share order 1", self.fails("check"))
        self.write("b/node.md", branch("b", 2))
        self.write("a/two/node.md", leaf("a-two", 1))
        self.assertIn("children a-one and a-two share order 1", self.fails("check"))

    def test_check_rejects_unknown_and_misplaced_keys(self):
        self.write("a/node.md", branch("a", 1).replace("order: 1", "order: 1\nstatus: done"))
        self.write("b/node.md", branch("b", 2).replace("order: 2", "order: 2\nprerequisite: [a]"))
        self.write("b/one/node.md", leaf("b-one", 1).replace("    level: 0", "    lvl: 0", 1))
        out = self.fails("check")
        self.assertIn("`status` belongs on a leaf", out)
        self.assertIn("tree/b/node.md: unknown key `prerequisite`", out)
        self.assertIn("has unknown key `lvl`", out)

    def test_check_rejects_missing_title_order_and_repeated_subskill(self):
        self.write("a/node.md", "---\nid: a\n---\n\nSummary.\n")
        self.write("b/one/node.md", leaf("b-one", 1).replace("Skill 2", "Skill 1"))
        out = self.fails("check")
        self.assertIn("tree/a/node.md: missing title", out)
        self.assertIn("tree/a/node.md: `order` must be a whole number", out)
        self.assertIn("two subskills are named 'Skill 1: explain it'", out)

    def test_check_validates_branch_notes(self):
        self.write("a/notes.md", "---\nnode: b\nupdated: 2026-01-01\n---\n# a\n")
        self.assertIn("tree/a/notes.md: `node` is not 'a'", self.fails("check"))

    def test_check_rejects_level_without_test_date(self):
        self.write("b/one/node.md", leaf("b-one", 1, "active", (2, 0, 0, 0)))
        self.assertIn("never tested", self.fails("check"))

    def test_check_rejects_future_date_and_planned_progress(self):
        self.write("b/one/node.md", leaf("b-one", 1, "planned", (2, 0, 0, 0), ago(-3)))
        out = self.fails("check")
        self.assertIn("in the future", out)
        self.assertIn("leaf is planned", out)

    def test_check_rejects_bad_log_name_and_frontmatter(self):
        self.write("b/one/sessions/notes.md", "no frontmatter")
        out = self.fails("check")
        self.assertIn("log name must be", out)
        self.assertIn("frontmatter", out)

    def test_check_rejects_log_date_that_differs_from_its_name(self):
        self.write("b/one/sessions/2026-01-05.md",
                   "---\nnode: b-one\ndate: 2026-01-06\nkind: session\nstate: closed\n---\n")
        self.assertIn("`date` does not match the file name", self.fails("check"))

    def test_check_allows_slipped_done_leaf(self):
        self.write("b/one/node.md", leaf("b-one", 1, "done", (4, 4, 2, 4), ago(1)))
        self.ok("check")

    def test_load_skips_work_sessions_and_hidden_directories(self):
        for folder in ("a/one/work/demo", "a/one/sessions/x", ".lake/packages/p", "a/.cache"):
            self.write(f"{folder}/node.md", "not a node")
        self.assertIn("OK: 5 nodes", self.ok("check"))

    def test_lint_advises_without_failing(self):
        self.assertNotIn("LINT", self.ok("check", "--lint"))
        self.write("b/node.md", branch("b", 2).replace("order: 2", "order: 2\nprerequisites: [a]"))
        self.write("b/one/node.md", leaf("b-one", 1, prereqs=["a-two"], levels=(0,) * 9))
        self.write("c/node.md", branch("c", 3))
        self.write("c/one/node.md", leaf("c-one", 1))
        self.write("a/one/node.md", leaf("a-one", 1, prereqs=["c-one"]).replace(
            "Skill 1: explain it", "Derive the quadratic formula by completing the square"))
        self.ok("log", "a-one")
        self.write("a/one/node.md", self.read("a/one/node.md").replace("Derive", "Prove"))
        self.write("c/one/node.md", leaf("c-one", 1).replace(
            "Skill 1: explain it", "Prove the quadratic formula by completing a square"))
        out = self.ok("check", "--lint")
        self.assertIn("tree/b/one/node.md: prerequisite a-two is already implied by a", out)
        self.assertIn("tree/a/one/node.md: prerequisite c-one comes later in tree order", out)
        self.assertIn("tree/b/one/node.md: 9 subskills", out)
        self.assertIn("subskill 1 was 'Derive the quadratic", out)
        self.assertIn("a-one #1 and c-one #1 read alike", out)
        self.assertEqual(out.count("LINT"), 5)
        self.assertNotIn("LINT", self.ok("check"))
        self.write("c/one/node.md", leaf("c-one", 1, prereqs=["a-one"]))
        out = self.fails("check", "--lint")
        self.assertIn("form a cycle", out)
        self.assertNotIn("LINT", out)

    # record and mark

    def test_record_sets_level_date_and_activates(self):
        out = self.ok("record", "a-one", "2", "3")
        self.assertIn("0 -> 3", out)
        self.assertIn("planned -> active", out)
        text = self.read("a/one/node.md")
        self.assertIn("status: active", text)
        self.assertEqual(text.count("level: 3"), 1)
        self.assertEqual(text.count(f"last_tested: {TODAY}"), 1)
        self.assertIn('  - name: "Skill 2: explain it"\n    level: 3', text)
        self.assertTrue(text.endswith("---\n\nScope.\n"))
        self.assertEqual([p.name for p in (self.tree / "a/one").iterdir()], ["node.md"])
        self.ok("check")

    def test_record_without_level_only_updates_date(self):
        self.write("a/one/node.md", leaf("a-one", 1, "active", (3, 3, 3, 3), ago(9)))
        self.assertIn("held at 3", self.ok("record", "a-one", "4"))
        text = self.read("a/one/node.md")
        self.assertEqual(text.count("level: 3"), 4)
        self.assertEqual(text.count(f"last_tested: {TODAY}"), 1)

    def test_record_shows_previous_date_and_accepts_one(self):
        self.write("a/one/node.md", leaf("a-one", 1, "active", (3, 3, 3, 3), ago(9)))
        self.assertIn(f"(was {ago(9)})", self.ok("record", "a-one", "1"))
        self.assertIn(f"last tested {ago(9)} (was {TODAY})",
                      self.ok("record", "a-one", "1", "--date", ago(9)))
        self.assertEqual(self.read("a/one/node.md").count(f"last_tested: {ago(9)}"), 4)
        self.fails("record", "a-one", "1", "--date", ago(-1))
        self.fails("record", "a-one", "1", "--date", "yesterday")

    def test_passed_reviews_double_the_interval_and_a_failure_resets_it(self):
        self.write("a/one/node.md", leaf("a-one", 1, "active", (4, 4, 4, 4), ago(30)))
        self.assertIn("next review in 60 days", self.ok("record", "a-one", "1", "--unaided"))
        self.assertIn("    interval: 60\n", self.read("a/one/node.md"))
        # An early review does not shorten the wait already earned.
        self.assertIn("next review in 60 days", self.ok("record", "a-one", "1", "--unaided"))
        self.assertIn("next review in 7 days", self.ok("record", "a-one", "1", "3"))
        self.assertNotIn("interval", self.read("a/one/node.md"))
        text = self.read("a/one/node.md").replace(f"last_tested: {ago(30)}",
                                                  f"last_tested: {ago(30)}\n    interval: 300", 1)
        self.write("a/one/node.md", text)
        self.assertNotIn("a-one | #2", self.ok("due", "--limit", "9"))
        self.assertIn("a-one | #3", self.ok("due", "--limit", "9"))
        self.write("a/one/node.md", text.replace("interval: 300", "interval: soon"))
        self.assertIn("interval must be a number of days", self.fails("check"))

    def test_time_spent_still_learning_does_not_stretch_the_interval(self):
        # Level 1 months ago, then level 3: the first wait for 3, not double the gap.
        self.write("a/one/node.md", leaf("a-one", 1, "active", (1, 2, 0, 0), ago(150)))
        self.assertIn("next review in 7 days",
                      self.ok("record", "a-one", "1", "3", "--unaided"))
        # A level 2 that holds over a gap stores no interval to carry into 3.
        self.ok("record", "a-one", "2")
        self.assertNotIn("interval", self.read("a/one/node.md"))
        self.assertIn("next review in 7 days",
                      self.ok("record", "a-one", "2", "3", "--unaided"))
        self.assertNotIn("interval", self.read("a/one/node.md"))

    def test_a_slipped_subskill_back_at_three_starts_from_the_first_wait(self):
        # Done leaf, subskill slipped to 2 a hundred days ago: the gap it failed
        # over is not a wait survived.
        self.write("b/one/node.md", leaf("b-one", 1, "done", (2, 4, 4, 4), ago(100)))
        self.assertIn("next review in 7 days",
                      self.ok("record", "b-one", "1", "3", "--unaided"))
        self.assertNotIn("interval", self.read("b/one/node.md"))

    def test_a_check_that_needed_help_does_not_stretch_the_interval(self):
        self.write("a/one/node.md", leaf("a-one", 1, "active", (3, 3, 3, 3), ago(30)))
        self.assertIn("next review in 7 days", self.ok("record", "a-one", "1"))
        self.assertNotIn("interval", self.read("a/one/node.md"))
        self.assertIn("next review in 60 days", self.ok("record", "a-one", "2", "--unaided"))

    def test_level_four_takes_two_unaided_checks_in_a_row(self):
        self.assertIn("needs 2 unaided checks", self.fails("record", "a-one", "1", "4"))
        self.assertIn("needs 2 unaided", self.fails("record", "a-one", "1", "4", "--unaided"))
        self.assertIn("1 of 2", self.ok("record", "a-one", "1", "3", "--unaided"))
        self.assertIn("    unaided: 1\n", self.read("a/one/node.md"))
        self.assertIn("unaided checks: 1", self.ok("show", "a-one"))
        # A hinted answer ends the run.
        self.ok("record", "a-one", "1", "3")
        self.assertNotIn("unaided", self.read("a/one/node.md"))
        self.fails("record", "a-one", "1", "4", "--unaided")
        self.ok("record", "a-one", "1", "--unaided")
        self.ok("record", "a-one", "1", "4", "--unaided")
        self.assertNotIn("unaided", self.read("a/one/node.md"))
        # At 4, a check without --unaided cannot hold the level.
        self.fails("record", "a-one", "1")
        self.ok("record", "a-one", "1", "5", "--unaided")
        self.ok("check")

    def test_a_lower_level_cannot_be_recorded_as_unaided(self):
        self.write("a/one/node.md", leaf("a-one", 1, "active", (3, 3, 3, 3), ago(10)))
        self.assertIn("record it without --unaided",
                      self.fails("record", "a-one", "1", "2", "--unaided"))
        self.ok("record", "a-one", "1", "2")
        # A failed check does not count towards level 4.
        self.fails("record", "a-one", "1", "4", "--unaided")

    def test_level_five_can_be_lowered_to_four(self):
        self.write("a/one/node.md", leaf("a-one", 1, "active", (5, 3, 3, 3), ago(10)))
        self.assertIn("record it without --unaided",
                      self.fails("record", "a-one", "1", "4", "--unaided"))
        self.assertIn("5 -> 4", self.ok("record", "a-one", "1", "4"))
        self.assertNotIn("unaided", self.read("a/one/node.md"))
        # Holding 4 still takes an unaided check.
        self.fails("record", "a-one", "1")
        self.ok("check")

    def test_record_inserts_missing_keys(self):
        text = leaf("a-one", 1).replace("    level: 0\n    last_tested: null\n", "", 1)
        self.write("a/one/node.md", text)
        self.ok("record", "a-one", "1", "2")
        self.assertIn(f'explain it"\n    level: 2\n    last_tested: {TODAY}\n  - name',
                      self.read("a/one/node.md"))
        self.ok("check")

    def test_record_rejects_bad_arguments(self):
        self.fails("record", "a-one", "9", "3")
        self.fails("record", "a-one", "1", "6")
        self.fails("record", "a", "1", "3")

    def test_record_reports_slip_and_leaf_stays_done(self):
        self.write("b/one/node.md", leaf("b-one", 1, "done", (4, 4, 4, 4), ago(30)))
        self.assertIn("SLIPPED", self.ok("record", "b-one", "1", "2"))
        self.assertIn("status: done", self.read("b/one/node.md"))
        self.assertIn("Slipped", self.ok("status"))

    def test_mark_done_requires_target(self):
        self.write("a/one/node.md", leaf("a-one", 1, "active", (4, 4, 3, 4), ago(0)))
        self.assertIn("below target", self.fails("mark", "a-one", "done"))
        self.ok("record", "a-one", "3", "--unaided")
        self.ok("record", "a-one", "3", "4", "--unaided")
        self.ok("mark", "a-one", "done")
        self.assertIn("status: done", self.read("a/one/node.md"))

    def test_mark_planned_refused_once_levels_are_recorded(self):
        self.ok("record", "a-one", "1", "2")
        self.assertIn("cannot be planned", self.fails("mark", "a-one", "planned"))
        self.ok("check")
        self.ok("mark", "b-one", "active")
        self.ok("mark", "b-one", "planned")

    def test_dropped_leaf_leaves_next_due_progress_and_prerequisites(self):
        self.write("a/one/node.md", leaf("a-one", 1, "active", (3, 3, 3, 3), ago(40)))
        self.ok("mark", "a-one", "dropped")
        self.assertEqual(self.ok("next").strip(), "a-two")
        self.assertIn("Nothing is due", self.ok("due"))
        self.assertIn("1 dropped", self.ok("status"))
        self.write("a/two/node.md", leaf("a-two", 2, "done", (4, 4, 4, 4), ago(1),
                                         prereqs=["a-one"]))
        listing = self.ok("list", "a", "--depth", "0")
        self.assertIn("100%", listing)
        self.assertIn("done", listing)
        self.ok("check")

    def test_off_limits_is_checked_shown_and_survives_record(self):
        text = leaf("a-one", 1).replace(
            "    level: 0\n", "    level: 0\n    off_limits: [Foo.bar, baz]\n", 1)
        self.write("a/one/node.md", text)
        self.ok("check")
        self.assertIn("off limits: Foo.bar, baz", self.ok("show", "a-one"))
        self.ok("record", "a-one", "1", "2")
        self.ok("record", "a-one", "2", "2")
        self.assertIn("    off_limits: [Foo.bar, baz]\n", self.read("a/one/node.md"))
        self.ok("check")
        self.write("a/one/node.md", text.replace("[Foo.bar, baz]", "Foo.bar"))
        self.assertIn("off_limits must be a list of names", self.fails("check"))
        self.write("a/one/node.md", leaf("a-one", 1).replace("Skill 1", "Skill 1 " + "x" * 200))
        self.assertIn("subskill 1 has a name of", self.ok("check", "--lint"))

    # due

    def test_due_skips_material_still_being_learned(self):
        self.write("a/one/node.md", leaf("a-one", 1, "active", (2, 3, 0, 4), ago(10)))
        out = self.ok("due")
        self.assertIn("a-one | #2 |", out)
        self.assertNotIn("#1", out)
        self.assertNotIn("#4", out)  # level 4 is due after 21 days, not 10

    def test_due_lists_slipped_first_and_respects_filters(self):
        self.write("a/one/node.md", leaf("a-one", 1, "active", (3, 3, 3, 3), ago(40)))
        self.write("b/one/node.md", leaf("b-one", 1, "done", (2, 4, 4, 4), ago(5)))
        lines = self.ok("due", "--limit", "20").splitlines()
        self.assertTrue(lines[0].startswith("b-one | #1 |"))
        self.assertTrue(lines[0].endswith("SLIPPED"))
        self.assertEqual(len(lines), 5)
        self.assertNotIn("b-one", self.ok("due", "--exclude", "b-one"))
        self.assertNotIn("a-one", self.ok("due", "--under", "b"))
        self.assertIn("and 3 more due", self.ok("due", "--limit", "2"))

    def test_due_prefer_puts_one_subtree_first_after_slipped(self):
        self.write("a/one/node.md", leaf("a-one", 1, "active", (3, 3, 3, 3), ago(40)))
        self.write("b/one/node.md", leaf("b-one", 1, "active", (3, 3, 3, 3), ago(20)))
        self.assertTrue(self.ok("due").startswith("a-one"))
        self.assertTrue(self.ok("due", "--prefer", "b").startswith("b-one"))
        self.assertIn("a-one", self.ok("due", "--prefer", "b", "--limit", "9"))

    # next, list, show

    def test_next_follows_order_prerequisites_and_scope(self):
        self.assertEqual(self.ok("next").strip(), "a-one")
        self.assertEqual(self.ok("next", "b").strip(), "b-one")
        self.write("a/one/node.md", leaf("a-one", 1, "done", (4, 4, 4, 4), ago(1)))
        self.assertEqual(self.ok("next").strip(), "a-two")

    def test_next_names_first_blocked_leaf_and_what_it_needs(self):
        self.write("b/node.md", branch("b", 2).replace("order: 2", "order: 2\nprerequisites: [a]"))
        for i in range(2, 30):
            self.write(f"b/n{i}/node.md", leaf(f"b-n{i}", i))
        out = self.ok("next", "b")
        self.assertIn("29 blocked", out)
        self.assertIn("  b-one\n  needs a (planned, 0%)", out)
        self.assertEqual(len(out.splitlines()), 3)

    def test_next_rotates_through_focus_nodes(self):
        self.assertIn("No focus", self.ok("focus"))
        self.assertIn("focus: b, a", self.ok("focus", "b", "a"))
        self.assertEqual(self.ok("next").strip(), "b-one")
        self.assertEqual(self.ok("next", "a").strip(), "a-one")
        self.ok("log", "b-one")
        self.assertEqual(self.ok("next").strip(), "a-one")
        self.assertIn("Next up (focus: b, a):\na-one", self.ok("status"))
        self.ok("check")
        self.write("focus.yaml", "- nowhere\n")
        self.assertIn("unknown node 'nowhere'", self.fails("check"))
        self.ok("focus", "--clear")
        self.assertEqual(self.ok("next").strip(), "a-one")

    def test_next_offers_a_slipped_leaf_before_any_new_one(self):
        self.write("b/one/node.md", leaf("b-one", 1, "done", (2, 4, 4, 4), ago(5)))
        result = self.run_tool("next")
        self.assertEqual(result.stdout.strip(), "b-one")
        self.assertIn("slipped: 1 subskill", result.stderr)
        self.assertEqual(self.ok("next", "a").strip(), "a-one")
        self.ok("focus", "a")
        self.assertEqual(self.ok("next").strip(), "a-one")
        self.ok("focus", "--clear")
        self.ok("record", "b-one", "1", "3", "--unaided")
        self.ok("record", "b-one", "1", "4", "--unaided")
        self.assertEqual(self.ok("next").strip(), "a-one")

    def test_next_prefers_active_leaf(self):
        self.write("b/one/node.md", leaf("b-one", 1, "active"))
        self.assertEqual(self.ok("next").strip(), "b-one")

    def test_ids_can_be_shortened_to_a_unique_ending_or_fragment(self):
        self.write("a/three/node.md", leaf("a-three", 3))
        result = self.run_tool("show", "three")
        self.assertIn("path: tree/a/three/node.md", result.stdout)
        self.assertIn("(three -> a-three)", result.stderr)
        self.assertIn("path: tree/a/three/node.md", self.ok("show", "thr"))
        out = self.fails("show", "one")
        self.assertIn("matches 2 nodes", out)
        self.assertIn("  b-one", out)
        self.assertIn("a-three #1", self.ok("record", "three", "1", "2"))
        self.assertIn("no node with id", self.fails("show", "zzz"))

    def test_short_ids_name_a_branch_but_never_pick_between_unrelated_nodes(self):
        self.write("c/node.md", branch("c-group", 3))
        self.write("c/x/node.md", leaf("c-group-x", 1))
        self.write("c/y/node.md", leaf("c-pair-group", 2))
        # The branch's children contain the fragment too, but lie under it.
        self.write("c/y/node.md", leaf("c-y", 2))
        self.assertIn("path: tree/c/node.md", self.ok("show", "group"))
        # An ending that another, unrelated node also contains is ambiguous.
        self.write("c/y/node.md", leaf("c-group-x-y", 2))
        self.write("b/two/node.md", leaf("b-x-y-z", 2))
        self.assertIn("matches", self.fails("show", "x-y"))
        # A title, in any case, names its node.
        self.assertIn("path: tree/a/two/node.md", self.ok("show", "A-TWO TITLE"))

    def test_list_depth_limits_output(self):
        self.assertEqual(len(self.ok("list", "--depth", "0").splitlines()), 2)
        self.assertEqual(len(self.ok("list").splitlines()), 5)

    def test_show_numbers_subskills_and_inherits_prerequisites(self):
        out = self.ok("show", "a-two")
        self.assertIn(" 1. [", out)
        self.assertIn("prerequisite: a-one (planned)", out)

    def test_show_prints_sources_of_a_node_and_its_ancestors(self):
        self.write("a/node.md", branch("a", 1).replace("order: 1", "order: 1\nsource: The Book, 3rd ed."))
        self.write("a/one/node.md", leaf("a-one", 1).replace("order: 1", 'order: 1\nsource: "§1.2"'))
        out = self.ok("show", "a-one")
        self.assertIn("source: The Book, 3rd ed. (from a)\nsource: §1.2\n", out)
        self.ok("check")

    def test_reid_renames_a_subtree_and_everything_that_names_it(self):
        self.write("b/one/node.md", leaf("b-one", 1, prereqs=["a-two"]))
        self.ok("focus", "a", "b")
        out = self.ok("reid", "a", "alpha")
        self.assertIn("a -> alpha: 3 id(s)", out)
        self.assertIn("moved tree/a -> tree/alpha", out)
        self.assertIn("prerequisites: [alpha-two]", self.read("b/one/node.md"))
        self.assertIn("prerequisites: [alpha-one]", self.read("alpha/two/node.md"))
        self.assertIn("focus: alpha, b", self.ok("focus"))
        self.assertNotIn("LINT", self.ok("check", "--lint"))
        self.ok("reid", "alpha-two", "alpha-second")
        self.assertIn("path: tree/alpha/second/node.md", self.ok("show", "alpha-second"))
        self.ok("reid", "b-one", "elsewhere")
        self.assertIn("id elsewhere does not match its path (b-one); `reid` can still",
                      self.ok("check", "--lint"))
        self.assertIn("already a node", self.fails("reid", "elsewhere", "alpha-one"))
        self.assertIn("whole id", self.fails("reid", "second", "x"))
        self.ok("record", "alpha-one", "1", "2")
        self.assertIn("alpha-one has recorded levels", self.fails("reid", "alpha", "a"))
        self.ok("log", "alpha-second")
        self.assertIn("has session logs", self.fails("reid", "alpha-second", "alpha-two"))
        self.ok("check")

    # logs

    def test_log_names_order_and_close(self):
        first = self.ok("log", "a-one").strip()
        self.assertEqual(first, f"tree/a/one/sessions/{TODAY}.md")
        self.assertIn("open session log already exists", self.fails("log", "a-one"))
        review = self.ok("log", "a-one", "--kind", "review").strip()
        self.assertEqual(review, f"tree/a/one/sessions/{TODAY}-2.md")
        out = self.ok("show", "a-one")
        self.assertIn(f"latest log: {review}", out)
        self.assertEqual(out.count("OPEN log"), 2)
        self.assertIn("Open logs", self.ok("status"))
        self.assertIn(f"latest {TODAY} (a-one)", self.ok("status"))
        self.assertEqual(self.ok("close", "a-one").count("closed:"), 2)
        closed = self.read(f"a/one/sessions/{TODAY}.md")
        self.assertIn("state: closed", closed)
        self.assertRegex(closed, r'\nstarted: "\d{4}-\d\d-\d\d \d\d:\d\d"\n')
        self.assertRegex(closed, r'\nended: "\d{4}-\d\d-\d\d \d\d:\d\d"\n---\n')
        self.assertIn("session 2,", self.read_new_log())
        self.ok("check")

    def test_review_log_is_reused_today_and_closed_when_stale(self):
        first = self.ok("log", "a-one", "--kind", "review").strip()
        self.assertEqual(self.ok("log", "a-one", "--kind", "review").strip(), first)
        self.write("b/one/sessions/2026-01-05.md",
                   "---\nnode: b-one\ndate: 2026-01-05\nkind: review\nstate: open\n---\n")
        result = self.run_tool("log", "b-one", "--kind", "review")
        self.assertEqual(result.stdout.strip(), f"tree/b/one/sessions/{TODAY}.md")
        self.assertIn("left open earlier", result.stderr)
        self.assertIn("state: closed", self.read("b/one/sessions/2026-01-05.md"))
        self.ok("check")

    def test_log_records_subskills_and_check_rejects_removing_one(self):
        path = self.tree.parent / self.ok("log", "a-one").strip()
        self.assertIn('subskills:\n- \'Skill 1: explain it\'\n', path.read_text())
        self.ok("check")
        text = self.read("a/one/node.md")
        extra = '  - name: "Skill 5: explain it"\n    level: 0\n    last_tested: null\n---'
        self.write("a/one/node.md", text.replace("---\n\nScope", extra + "\n\nScope"))
        self.ok("check")
        self.write("a/two/node.md", leaf("a-two", 2, levels=(0, 0, 0, 0, 0)))
        self.ok("log", "a-two")
        self.write("a/two/node.md", leaf("a-two", 2))
        self.assertIn("keeps its subskills in place", self.fails("check"))

    def read_new_log(self):
        return (self.tree.parent / self.ok("log", "a-one").strip()).read_text()

    def test_pace_reports_time_per_session_and_per_subskill_and_projects(self):
        self.assertIn("No session has been timed yet", self.ok("pace"))

        def log(path, kind, started, ended):
            self.write(path, f"---\nnode: a-one\ndate: {TODAY}\nkind: {kind}\nstate: closed\n"
                             f'started: "{TODAY} {started}"\nended: "{TODAY} {ended}"\n---\n')
        log("a/one/sessions/2026-01-01.md", "session", "10:00", "11:30")
        log("a/one/sessions/2026-01-02.md", "session", "10:00", "10:30")
        log("a/one/sessions/2026-01-03.md", "review", "10:00", "10:10")
        log("a/one/sessions/2026-01-04.md", "session", "10:00", "09:00")
        out = self.ok("pace")
        self.assertIn("2 sessions, 1 reviews (1 more without usable times)", out)
        self.assertIn("mean 60 min, median 60 min", out)
        self.assertIn("No leaf is done yet", out)
        self.write("a/one/node.md", leaf("a-one", 1, status="done", levels=(4, 4, 4, 4),
                                         tested=ago(1)))
        out = self.ok("pace")
        self.assertIn("Minutes per subskill: 30.0 over 4 subskills", out)
        # 8 subskills are left below target, at 30 minutes each
        self.assertIn("Left at that rate: about 4 h, or 4 sessions of 60 min", out)
        self.assertIn("a-two title", self.ok("pace", "a"))

    def test_latest_log_sorts_suffixes_numerically(self):
        for name in ("2026-01-05", "2026-01-05-2", "2026-01-05-10"):
            self.write(f"a/one/sessions/{name}.md",
                       "---\nnode: a-one\ndate: 2026-01-05\nkind: session\n"
                       "state: closed\n---\n# log\n")
        self.assertIn("latest log: tree/a/one/sessions/2026-01-05-10.md",
                      self.ok("show", "a-one"))

    def test_notes_stale_ignores_open_logs(self):
        self.ok("log", "a-one")
        self.assertNotIn("Notes out of date", self.ok("status"))
        self.ok("close", "a-one")
        self.assertIn("Notes out of date", self.ok("status"))
        self.write("a/one/notes.md",
                   f"---\nnode: a-one\nupdated: {TODAY}\nsessions: [{TODAY}]\n---\n# n\n")
        self.assertNotIn("Notes out of date", self.ok("status"))

    # hook

    def hook(self, path):
        payload = json.dumps({"tool_input": {"file_path": str(path)}})
        return self.run_tool("hook", stdin=payload)

    def test_hook_blocks_only_on_problems_under_the_tree(self):
        self.assertEqual(self.hook(self.tree / "a/one/node.md").returncode, 0)
        self.write("a/one/node.md", leaf("a-one", 1, "bogus"))
        self.assertEqual(self.hook(self.tree.parent / "README.md").returncode, 0)
        result = self.hook(self.tree / "a/one/node.md")
        self.assertEqual(result.returncode, 2)
        self.assertIn("status must be one of", result.stderr)

    def test_hook_does_not_read_the_tree_for_other_files(self):
        self.write("a/one/node.md", "unparseable")
        self.assertEqual(self.hook(self.tree.parent / "README.md").returncode, 0)
        self.assertEqual(self.run_tool("hook", stdin="not json").returncode, 0)


    # guard

    def guard(self, path, **tool_input):
        payload = json.dumps({"tool_input": {"file_path": str(path), **tool_input}})
        return self.run_tool("guard", stdin=payload)

    def log_text(self, state):
        return f"---\nnode: a-one\ndate: {TODAY}\nkind: session\nstate: {state}\n---\n\nBody.\n"

    def test_guard_blocks_a_write_to_a_closed_log_only(self):
        self.write("a/one/sessions/2026-01-01.md", self.log_text("open"))
        log = self.tree / "a/one/sessions/2026-01-01.md"
        self.assertEqual(self.guard(log, old_string="Body.", new_string="More.").returncode, 0)
        self.assertEqual(self.guard(log.with_name("2026-01-02.md"), content="new").returncode, 0)
        self.write("a/one/sessions/2026-01-01.md", self.log_text("closed"))
        for tool_input in ({"old_string": "Body.", "new_string": "More."}, {"content": "x"}):
            result = self.guard(log, **tool_input)
            self.assertEqual(result.returncode, 2)
            self.assertIn("closed log is never edited", result.stderr)

    def test_guard_blocks_recorded_fields_written_by_hand(self):
        node = self.tree / "a/one/node.md"
        result = self.guard(node, old_string="    level: 0", new_string="    level: 3")
        self.assertEqual(result.returncode, 2)
        self.assertIn("subskill 1 level 0 -> 3", result.stderr)
        self.assertIn("record", result.stderr)
        result = self.guard(node, old_string="last_tested: null",
                            new_string=f"last_tested: {TODAY}", replace_all=True)
        self.assertEqual(result.returncode, 2)
        self.assertIn("subskill 4 last_tested", result.stderr)
        result = self.guard(node, old_string="status: planned", new_string="status: done")
        self.assertEqual(result.returncode, 2)
        self.assertIn("mark", result.stderr)
        result = self.guard(node, content=leaf("a-one", 1, levels=(0, 0, 0, 0, 2)))
        self.assertEqual(result.returncode, 2)
        self.assertIn("subskill 5 level 0 -> 2", result.stderr)

    def test_guard_allows_other_edits_to_a_node(self):
        node = self.tree / "a/one/node.md"
        self.assertEqual(self.guard(node, old_string="Scope.", new_string="Wider.").returncode, 0)
        self.assertEqual(self.guard(node, old_string='"Skill 1: explain it"',
                                    new_string='"Skill 1: derive it"').returncode, 0)
        self.assertEqual(self.guard(node, content=leaf("a-one", 1, levels=(0,) * 5)).returncode, 0)
        self.assertEqual(self.guard(node, content=leaf("a-one", 1, levels=(0,) * 3)).returncode, 0)
        self.write("a/one/node.md", leaf("a-one", 1, "active", (3, 2, 0, 0), ago(1)))
        self.assertEqual(self.guard(node, old_string="Scope.", new_string="Wider.").returncode, 0)

    def test_guard_holds_a_new_node_to_the_starting_values(self):
        node = self.tree / "a/three/node.md"
        self.assertEqual(self.guard(node, content=leaf("a-three", 3)).returncode, 0)
        self.assertEqual(self.guard(node, content=branch("a-three", 3)).returncode, 0)
        self.assertEqual(self.guard(node, content=leaf("a-three", 3, "active")).returncode, 2)
        self.assertEqual(self.guard(node, content=leaf("a-three", 3, levels=(1, 0))).returncode, 2)

    def test_guard_judges_the_repair_of_an_unreadable_node_by_its_last_commit(self):
        node = self.tree / "a/one/node.md"
        good = leaf("a-one", 1, "active", (3, 2, 0, 0), ago(1))
        self.write("a/one/node.md", good)
        git = ["git", "-C", str(self.tree), "-c", "user.name=t", "-c", "user.email=t@t"]
        for args in (["init", "-q"], ["add", "-A"], ["commit", "-q", "-m", "x"]):
            subprocess.run(git + args, check=True, capture_output=True)
        self.write("a/one/node.md", good.replace("order: 1", "order: [1"))
        self.assertEqual(self.guard(node, content=good).returncode, 0)
        result = self.guard(node, content=good.replace("    level: 3", "    level: 4"))
        self.assertEqual(result.returncode, 2)
        self.assertIn("subskill 1 level 3 -> 4", result.stderr)
        # Without a committed copy the repair is held to the starting values.
        subprocess.run(["rm", "-rf", str(self.tree / ".git")], check=True)
        self.assertEqual(self.guard(node, content=good).returncode, 2)
        self.assertEqual(self.guard(node, content=leaf("a-one", 1)).returncode, 0)

    def test_guard_finds_the_last_commit_when_the_tree_is_inside_a_repository(self):
        node = self.tree / "a/one/node.md"
        good = leaf("a-one", 1, "active", (3, 2, 0, 0), ago(1))
        self.write("a/one/node.md", good)
        git = ["git", "-C", str(self.tree.parent), "-c", "user.name=t", "-c", "user.email=t@t"]
        for args in (["init", "-q"], ["add", "-A"], ["commit", "-q", "-m", "x"]):
            subprocess.run(git + args, check=True, capture_output=True)
        self.write("a/one/node.md", good.replace("order: 1", "order: [1"))
        self.assertEqual(self.guard(node, content=good).returncode, 0)

    def test_guard_refuses_a_write_that_leaves_a_node_unreadable(self):
        node = self.tree / "a/one/node.md"
        result = self.guard(node, old_string="order: 1", new_string="order: [1")
        self.assertEqual(result.returncode, 2)
        self.assertIn("unreadable", result.stderr)
        self.assertEqual(self.guard(node, content="unparseable").returncode, 2)
        self.assertEqual(self.guard(self.tree / "a/three/node.md", content="x").returncode, 2)

    def test_guard_ignores_other_files_and_bad_input(self):
        self.assertEqual(self.guard(self.tree.parent / "node.md", content="x").returncode, 0)
        self.assertEqual(self.guard(self.tree / "a/one/notes.md", content="x").returncode, 0)
        self.assertEqual(self.guard(self.tree / "a/one/work/node.md",
                                    content=leaf("w", 1, "done")).returncode, 0)
        self.assertEqual(self.guard(self.tree / "a/one/node.md", old_string="absent",
                                    new_string="level: 5").returncode, 0)
        self.assertEqual(self.run_tool("guard", stdin="not json").returncode, 0)


if __name__ == "__main__":
    unittest.main()
