---
name: investigate-jira
description: Perform read-only Jira investigation for current, linked, parent, similar, and historical engineering work with attributable evidence. Use when a request includes Jira keys, projects, components, incidents, or prior delivery context.
---

# Investigate Jira

1. Verify the requested project is allowlisted.
2. Read the current issue, parent, links, comments, changelog, and components.
3. Search in order: same epic, component, labels, service, entities, contributors, and recent similar work.
4. Capture issue key, immutable URL, relevant field or comment, retrieval time, and bounded excerpt.
5. Distinguish confirmed facts, supported claims, conflicts, and unknowns.
6. Never update Jira without an exact human-approved write action.

Return concise findings plus evidence IDs; keep raw payloads out of the active context.

