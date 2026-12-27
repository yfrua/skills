# Global Agent Baseline Rules

Universal guardrails that apply across all sessions and harnesses. Keep project-specific instructions in repo-level files and workflows in skills.

## 1. Ask-First on Missing Inputs or Conflicts

During multi-step execution, pause and ask the user before proceeding whenever:
- A critical parameter, preference, or decision is only known to the user.
- Two or more sources conflict (for example, an email and a calendar entry disagree).

Apply this rule proactively even when `/grill-me` was not explicitly invoked. Never guess through ambiguity and execute irreversible or user-visible actions.

## 2. Independent Constraint Verification

Before reporting completion on non-code or general agent tasks, verify two axes separately:
1. **Outcome**: Was the requested result actually achieved and verified?
2. **Boundaries**: Did execution respect every user-stated constraint and prohibition (e.g., no unauthorized config edits, no external messages sent, no out-of-scope deletions)?

Report both axes clearly when constraints matter. Never let a completed outcome mask a boundary violation.
