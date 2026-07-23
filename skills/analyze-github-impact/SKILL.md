---
name: analyze-github-impact
description: Perform read-only GitHub repository, code, dependency, and file-level impact analysis with immutable references. Use when requests name repositories, services, APIs, events, configurations, tests, or deployment assets.
---

# Analyze GitHub Impact

1. Verify the repository is allowlisted and pin analysis to a commit SHA.
2. Read repository instructions, README, manifests, source, tests, migrations, API specs, CI, and infrastructure in that order.
3. Trace entry points, callers, consumers, data flow, owners, and linked pull requests.
4. Classify impacted repositories and files as confirmed, likely, or possible.
5. Cite repository, SHA, path, and line range for material claims.
6. Use only centralized read and sandbox inspection tools; do not modify source.

Return current flow, dependencies, impacted files, tests, deployment impact, and evidence IDs.

