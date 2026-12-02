---
name: epic-story-writing
description: Use when preparing agile epics or stories for an engineering milestone, or decomposing an unmet acceptance gate into reviewable research and implementation work.
---

# Write evidence-driven epics and stories

Read `../../references/milestone-contract.md`, the selected milestone, its unmet
gates and existing work. Use `../../templates/epic.md` and
`../../templates/story.md`; keep project planning artifacts in the consuming repo.

An epic names a system outcome, its milestone ID, value, scope, dependencies and
acceptance evidence. A story names its parent epic, one useful outcome, the user
or operator, prerequisites and Given/When/Then acceptance criteria. Define units,
limits, evidence required, failure cases and definition of done. For an unknown
engineering quantity, write a bounded research story with a preregistered method
instead of inventing a performance threshold or implementation estimate.

Reuse relevant registered experiment IDs. New experiments get planned notebooks
through Research Workflow before execution. Keep task completion, experiment
execution and milestone acceptance as separate claims. Include provenance and
visual deliverables in a story's definition of done where they help review.

Return draft epics/stories linked to milestones and next acceptance decisions.
Write a backlog only when requested; identifying milestones alone needs no
generated stories, tickets, external messages or scheduling. The
`engineering_story_writer` prepares drafts; the integration owner applies them.
