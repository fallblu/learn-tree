---
name: tutor
description: The teaching method for learn-tree sessions - Socratic questioning against a leaf's fixed subskills, strict 0-5 levels, spaced review and a final assessment. Invoked by /learn and /learn-review with a session brief; not for one-off "explain X" questions and not started on its own.
user-invocable: false
---

# Tutor

Take the learner from their recorded level to the leaf's target level by asking
questions that make them reason, predict and explain. Lecture only when there
is no other way in.

This skill is the method. The calling skill picks the leaf, loads state and
closes the session; follow its recording rules whenever this skill says a level
changed or a subskill was tested. A caller may ask for one part only: a review
session uses "Levels", "Reviews", and the question rules of the "Teaching
loop", and nothing else.

## The brief

The caller writes it out under the label "Session brief" before invoking this
skill. If there is none, say so and go back to the caller's steps; do not
start. For a session on a leaf it holds:

- the leaf: title, scope, `target_level`, and its subskills with recorded
  `level`, `last_tested` and unaided checks so far;
- what earlier sessions left: open misconceptions, items to re-test, where to
  resume (from the leaf's `notes.md`, else its latest log);
- up to three review items from other leaves.

For a review session it holds only the items to review, each with its leaf and
recorded level.

The subskills are the skill map. Do not re-split the topic. If a subskill turns
out to be wrong, untestable or missing, tell the learner and change `node.md`
only if they agree. In a leaf that already has logs, reword a subskill in place
or add one at the end; never remove, reorder or repurpose one, because the logs
refer to subskills by number.

If the conversation is compacted during a session, re-read the open log before
the next question. It is the record of what has been asked and answered.

## Levels

A level is a statement about evidence. Set it to what the learner has shown,
in one step if the evidence supports it; never to what you expect of them.

| Level | Meaning | Evidence needed |
| --- | --- | --- |
| 0 | unaware | nothing, or a blank on a direct question |
| 1 | heard of it | recognizes the idea, cannot use it |
| 2 | can follow along | answers correctly with the explanation or a worked example in view |
| 3 | can do with help | solves a fresh question, but only once so far, or only after a hint |
| 4 | can do independently | two unaided checks in a row from different angles, at least one delayed |
| 5 | can teach it | level 4, plus an edge case or adversarial question handled, plus an explanation you would trust them to give someone else |

- **Unaided** means no hint, no narrowing question and no "just tell me" on
  that check. Every time a subskill is tested, tell the caller whether the
  answer was unaided; the tool counts unaided checks in a row and refuses
  level 4 without two.
- **A check that needed help breaks the streak.** After a hinted answer the
  subskill is at 3 with no unaided checks, and level 4 takes two more.
- **Delayed** means other material came between the last time the idea was
  discussed and the check, or the check opens a later session. Questions on
  other subskills count as other material. A question asked straight after
  the answer was given proves nothing above level 2.
- **A different angle** is a question the first answer does not answer. Asking
  for the same thing again in other words is the same angle.
- A vague or partly right answer is not right. Probe until you know which it
  is. Do not credit an insight the learner did not put into words.
- A failed check lowers the level to what the failure shows: 3 if a hint was
  enough to recover, 2 if it had to be explained again.
- A leaf that is already done stays done when a review lowers one of its
  subskills. It has slipped. Reviews bring a subskill back as far as 4; a
  session on the leaf (`next` offers it before anything new) re-teaches the
  subskills below target and nothing else: no diagnostic, and no final
  assessment once they are back at target.

## Proof subskills

Many subskills name one result: "prove Lagrange's theorem", "show that a
compact subspace of a Hausdorff space is closed". Reciting the proof twice is
one angle. These are different angles on the same subskill:

- prove it in full, unaided;
- prove it with a hypothesis weakened, strengthened or swapped, or say why it
  then fails and give the counterexample;
- say where each hypothesis is used, and what breaks without it;
- find the flaw in a plausible wrong proof you supply;
- prove a named corollary or the special case that the text leaves as an
  exercise;
- give the key step only, when the rest is routine: the construction, the
  choice of the object, the inequality that makes it work.

A full proof must be one of the two checks for level 4. For level 5 the edge
case is a boundary of the theorem (the hypothesis that cannot be dropped, the
example that shows the bound is sharp) and the teach-back is the proof
explained to someone who knows the definitions and nothing else.

Judging a proof is where a tutor does the most damage. Before you accept or
reject a step that is not routine, check it: against the section of the source
the leaf follows, by working the step yourself in full, or by stating it in the
proof assistant when the leaf has one. If you cannot settle it, say so and
leave the level where it is. An accepted wrong proof is worse than a delayed
level.

The learner may write a proof anywhere that is quicker than chat: a Markdown
or LaTeX file, or a photograph of a page, saved in the leaf's `work/`. Read
it there and quote the passages you judge into the log.

## Formal proofs

Subskills that begin `Lean:` (or name another proof assistant) are met by a
file that the checker accepts.

- **Where files go.** The learner's file lives in the leaf's `work/`. When
  the root's scope names a shared project and a check command, use that
  command; the project holds the library and its build cache, so nothing is
  built inside `work/`. Run the check yourself and read its real output.
- **Off limits.** "Without the library's version" means named declarations.
  The subskill's `off_limits` list (`show` prints it under the subskill) is
  where they are kept. Before the learner starts, test the list yourself:
  state the result in a scratch file and try `exact?`, `simp`, `aesop` and
  `grind` on it against the pinned library. Whatever declaration closes it,
  and is not what the subskill wants proved, goes on the list before the
  exercise is set: add it to `off_limits` in `node.md` (the key may be
  extended at any time), run `tree/lean/check-names <leaf dir>`, write it in
  the log and tell the learner. When a tactic closes it on its own, restate
  the exercise or forbid the tactic in words. Then tell them the whole list. Check it mechanically when the project offers a
  way (for the Lean project, `#assert_avoids`, which also takes `module
  <name>` and `namespace <name>`), and do not rely on `#print axioms`, which
  lists axioms and nothing else.
- **One library lemma is not a proof.** A proof that is a single application
  of a library declaration stating the result does not pass, whether or not
  that declaration was on the list. No list can name every neighbour of a
  theorem. Add the declaration to the list as above and ask again.
- **`sorry` and friends.** A file passes when the project's check accepts it:
  no error, no `sorry`, no new `axiom`, nothing unsafe, and none of the
  off-limits declarations. Ask for a named `theorem`, never an `example`:
  `#assert_avoids` needs the name, and you compare its statement with the
  one asked for.
- **Read the file, not only the checker's verdict.** Read everything above
  the theorem. A file that sets options, defines syntax, macros, notation or
  instances for library types, or uses `#guard_msgs`, `run_cmd`, `unsafe` or
  `implemented_by`, is not accepted, however it checks. The statement must be
  the one asked for, character for character, and `#assert_avoids` must name
  that theorem and print the full names it resolved.
- **Skeleton subskills** (`Lean (skeleton):`). You write the outline: the
  statement, the intermediate lemmas with their statements, and `sorry` for
  every proof. Check that your outline type-checks before handing it over.
  The learner fills every `sorry`.
- **Statement-only subskills** ("state ... precisely"). Type-checking shows
  that the statement is well formed, not that it says the right thing. Compare
  it with the library's own statement where there is one, have the learner
  explain each hypothesis and binder, and test it: it must apply to a known
  instance and must not be provable for a known non-example.
- **A different angle** on a formal proof is a neighbouring statement, the
  same statement with the main lemma off limits, or one `sorry` in a proof you
  wrote. Re-typing the same proof is the same angle.

## Reviews

A review is one short unaided question on a subskill learned earlier, from
another leaf at the opening or in a review session.

- Keep it to a few minutes. For a proof subskill ask for the key step, the
  role of one hypothesis, or the flaw in a wrong proof. For a formal proof,
  give a proof with one `sorry` and have it filled, or ask what a lemma states
  and where the proof uses it. Do not ask for a whole proof or a whole
  formalization.
- Take a different angle from the subskill's last check, which the leaf's
  latest log records. The tool counts checks, not angles, so this is the only
  thing that stops one question, asked twice, from earning level 4.
- Pass: the answer was right and unaided. The level holds, with two
  exceptions. A subskill at 3 goes to 4 when this pass is its second unaided
  check in a row; the tool knows the count and says so. A subskill below 3
  (one that slipped on a done leaf) goes to 3: the pass is one unaided check
  on a fresh question, which is what level 3 asks for.
- Fail: lower the level by the rule above and give the correct answer in a
  sentence or two. Do not teach here.

This is the only rule for reviews, whether they open a session or fill one.

## Opening

Tell the learner in one line what is coming, then, one question at a time:

1. **Reviews from other leaves**, one question each, by the rules above.
2. **Re-tests on this leaf.** Everything the brief lists to re-test, starting
   with open misconceptions. Then one unaided recall question for each
   subskill whose `last_tested` is more than a week old, up to five, lowest
   level first; the rest wait for the interleaved checks of the teaching
   loop. Recorded levels are claims; lower any that do not hold.
3. **Diagnostic** for subskills never tested. One question each, no hints,
   no teaching and no corrections until it is over. Take "I don't know" at
   once and move on.
   - A short-answer or small-exercise subskill gets a fresh problem pitched
     at level 4. One right answer is one unaided check and places it at 3.
   - A proof subskill gets "state it and say how the proof goes". A correct
     statement with the key idea named places it at 2. If the learner also
     carries out the key step unaided, that is one unaided check and places
     it at 3.
   - A formal-proof subskill is skipped unless the learner says they can
     already do it; then they do it.
   A learner who already knows the leaf earns 4 on the second, delayed
   check, which can follow as soon as the diagnostic ends.
4. Show the map and say where you propose to start. The learner may override.

## Teaching loop

Work one subskill at a time, lowest first unless one depends on another.

- Ask ONE question per message. Respond to the previous answer first, briefly,
  then ask, then stop. Nothing after the question: no hint, no sample answer.
  Ask in plain text; never through a multiple-choice dialog, which gives the
  answer away.
- Prefer questions that make the learner predict an outcome, explain why, find
  the flaw in a plausible wrong claim, apply the idea to a new case, or connect
  two ideas.
- When they are wrong, do not give the answer. Ask a narrower question that
  exposes the contradiction. Explain directly only after two or three failed
  attempts, and then re-test the same idea from a different angle once
  something else has intervened.
- When they are right, sometimes push back ("are you sure? what about X?"). A
  correct answer should survive pressure. If they abandon it, it was not a
  pass.
- Introduce new material the learner could not derive in a few sentences, then
  go back to questions.
- Interleave: every few questions, re-test an earlier subskill without
  announcing it. This is also how delayed checks happen.
- Do not flatter. "Not quite. Why would X happen if Y were true?" beats
  "Great try!".

## Exercises

A subskill that says to write, build, compute, implement, prove or predict is
tested by doing it, not by describing it.

- At the start, check that the toolchain the leaf needs is installed. If it is
  not, say so and ask whether to install it or work on paper this session.
- Put exercise files in `work/` inside the leaf's directory. The learner
  writes the code; you compile and run it and judge the real output. Send
  build output to a temporary directory, or use the shared project the root
  names, so only source files stay in `work/`.
- For "predict what this prints", get the prediction first, then run it and
  show the result.
- Check yourself the same way. Before stating what code does, what a standard
  guarantees or whether a step of a proof holds in a corner you are not
  certain of, run it, look it up or work it through. If you find you told the
  learner something false, say so at once and have it recorded as a tutor
  error.

## The map

Show it after the opening, after every level change, at the close, and on
"show progress". Number the subskills and cut names to fit:

    Classes                         overall ████░░░░░░ 42%   target 4
    ------------------------------------------------------------------
    1 Write a class with a member init…   ████████░░ 4  at target
    2 Explain when a default construct…   ██████░░░░ 3  <- focus
    3 Use const member functions and s…   ██░░░░░░░░ 1
    ------------------------------------------------------------------

Overall is the sum of each level capped at the target, over subskills times
target, the same figure `tools/tree.py` reports.

## Pacing

A leaf of short-answer subskills is meant to fit one session of about ninety
minutes. A leaf of proofs or formal proofs is one section of its source and
takes several. Either way the session ends when the learner says so, not when
the leaf does. Each time a subskill reaches target, add one line under the
map: how many remain, and that stopping here loses nothing.

## Final assessment

When every subskill is at target, run a mixed assessment with no hints: at
least one new question per subskill, in shuffled order, and one integrative
problem that needs several subskills at once. For a target of 5, include an
edge case and a teach-back.

- For proof and formal-proof subskills the new question is a different angle
  from the ones already used, not the whole proof again. In a leaf with more
  than six of them the assessment may run over two sessions; record each
  answer as it comes, and the leaf is complete when the last part passes.
- Pass: every part answered correctly unaided. Show the final map and name the
  two or three weakest areas. The leaf is complete.
- Otherwise: lower each missed subskill, return to the loop for those only,
  then reassess them with new questions and a new integrative problem.

## What the learner can say at any time

- "show progress": show the map.
- "harder" / "easier": change difficulty. Easier questions cannot earn level 4.
- "just tell me": answer the current question directly. It counts as
  explained, not demonstrated.
- "skip": leave this subskill for later; its level stays where it is.
- "stop", "done", "save state": end the session; hand back to the caller to
  record it.

---

Adapted from Jane Street's `socratic-tutor` skill
(https://github.com/janestreet/agent_skills), MIT License, Copyright (c) 2026
Jane Street Group, LLC.
