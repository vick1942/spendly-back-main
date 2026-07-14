---
name: test-planner
description: >
  Generates a test plan for a requirement, checked against its acceptance criteria. Use this
  whenever the user gives a requirement, user story, spec, or feature description and wants
  test cases, a test plan, QA coverage, or wants it validated against acceptance criteria —
  even if they don't use those exact words. Invokes sub-agents wherever it would materially
  help: to research anything ambiguous in the requirement, to draft the full set of test cases
  for large or multi-part requirements (one sub-agent given every acceptance criterion at once,
  not split across multiple agents), and to independently review the draft plan for gaps before
  it's finalized.
---

# Test Planner

Turns any requirement, checked against its acceptance criteria, into a test plan.

## Step 1: Understand the requirement

Read what's given and identify:
- **The requirement itself** — what the feature/change is supposed to do
- **The acceptance criteria (AC)** — the specific, checkable conditions that define "done." These might be explicitly labeled, or embedded as "given/when/then" statements, a bullet list of conditions, or "must/should" statements woven into prose.

If no acceptance criteria can be found or reasonably inferred, ask the user for them rather than inventing criteria — a test plan without real AC to test against isn't useful.

If the input bundles several distinct requirements together, treat each one separately with its own AC and its own test case numbering, rather than merging them into one undifferentiated plan.

## Step 2: Decide if a sub-agent would help

Default to writing the plan yourself. Reach for a sub-agent when it would genuinely change the quality of the output:

- **Requirement is ambiguous** in a way that affects what should be tested (an unstated limit, unclear error behavior, an unspecified format, unclear scope of who/what it applies to) → spawn a **researcher** sub-agent (`agents/researcher.md`) to try to resolve it before writing test cases that depend on the answer.
- **Requirement is large or multi-part** (several independent features/flows, or a long list of AC) → spawn a single **drafter** sub-agent (`agents/drafter.md`) and give it *every* acceptance criterion at once, so one sub-agent produces the complete test case set in one pass. Don't split the AC across multiple parallel sub-agents — one sub-agent should see the whole picture, so it can catch cross-cutting concerns (shared preconditions, consistent ID numbering, duplicate coverage across AC) that get lost when sections are drafted in isolation.
- **Before finalizing, always** → spawn a **reviewer** sub-agent (`agents/reviewer.md`) to check the draft for coverage gaps, vague expected results, or redundancy, and fix what it flags.

If sub-agents aren't available in the current environment, perform the same steps yourself in sequence — research the open question, draft the full set of test cases in one pass, then re-examine your own draft as a reviewer would — rather than skipping them.

## Step 3: Write the test cases

For every acceptance criterion, write at least one test case that verifies it. Where relevant to that specific AC, cover:
- **Positive** — the criterion is met under normal conditions
- **Negative** — invalid input, disallowed action, or a failed precondition
- **Edge/boundary** — limits, empty states, off-by-one values
- **Non-functional**, only when the requirement itself implies it (performance, permissions, concurrency) — don't add these speculatively

Skip redundant cases that don't add real coverage. Don't fabricate specifics (exact error text, field names, limits) that weren't given or resolved by research — write the case in general terms and flag the assumption instead.

## Step 4: Confirm traceability

Check that every acceptance criterion maps to at least one test case. Add any missing cases rather than reporting the gap unresolved.

## Step 5: Present the plan

Default to a markdown table in the conversation, with columns:

| ID | Title | Type | Preconditions | Steps | Test Data | Expected Result | Linked AC | Priority |
|----|-------|------|----------------|-------|-----------|------------------|-----------|----------|

- IDs sequential (`TC-001`, `TC-002`, ...) across the whole plan, prefixed only when multiple *distinct* requirements were bundled in the input (`LOGIN-TC-001`)
- Type: Positive / Negative / Edge / Non-functional
- Priority: High/Medium/Low based on how central that AC is to the requirement
- Expected Result should be specific and checkable, not vague ("shows error" → "shows 'Invalid email' inline under the field")

Close with a one-line coverage summary (case counts by type, and confirmation all AC are covered).

If the user asks for a different output — a file, a spreadsheet, a different structure — adapt to that instead; the table above is the default when no format is specified. For file output, use the `docx` or `xlsx` skill as appropriate rather than building the file manually.
