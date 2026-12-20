# Dependency and revision checks

## Find the first eligible work

1. List remaining tasks by stable ID. Flag duplicates and ambiguous references
   before assigning evidence. Preserve exclusions and completed work whose
   acceptance still holds. For every material assumption, name the first task
   relying on it and the observation that would distinguish the alternatives.
2. Separate a preference for order from a required input. For each hard input,
   identify an existing artifact, producer or external decision. Record when
   it is needed (start or acceptance), who can supply or approve it and what
   proves delivery. Match signatures, versions, units, nullability, errors and
   permissions. Flag an absent producer even if another mismatch already blocks
   that consumer. Avoid guessing defaults or conversions.
3. From available evidence, identify tasks that can advance now. Separate work
   possible before acceptance from work requiring a verified output. Simulate
   each feasible delivery at its actual boundary and repeat until no further
   progress is possible. A simulated output establishes order only. A substitute
   may enable development while the real integration check remains mandatory.
4. Trace stalled tasks to all unsatisfied inputs. Follow each blocker through
   consumers of the affected output, including joins. Remove only blockers
   actually resolved. A cycle of hard start requirements needs a changed
   prerequisite or an agreed independent input. Never assume a task inside
   the cycle can go first. Check independent branches before declaring BLOCKED.
5. Before proposing parallel work, name shared files, schemas, state and other
   write targets. Serialize conflicting updates or agree on ownership and a
   merge check. Parallel eligibility never grants delegation or write access.

## Reconcile a change

Identify the changed decision or contradicted premise and compare it with
the evidence behind each affected check. Follow the changed output into each
consumer, its acceptance checks and release gates. Stop where both contract
and proof still hold. For example, if a producer switches from seconds to
milliseconds, an agreed adapter can preserve a downstream seconds interface.
Verify conversion and boundary values before relying on that interface.

For authorized revisions, update the existing plan. Keep task IDs, record the
reason and historical results under **Deviations**, reopen invalidated checks
and affected tasks, and mark removed work excluded. Preserve unrelated passes.
For review alone, describe these changes without modifying files.

Repeat the walk. Align scope, requirements, tasks, checks, release gates and
handoff. Name the first actionable task, any limits on completion, all blocked
IDs and exactly what would clear each blocker. Reassess after independent work
finishes. When nothing remains, report evidence or gaps without an execution
offer.
