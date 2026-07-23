---
name: langgraph-docs
description: Use this skill for requests related to LangGraph, Deep Agents, checkpointing, state graphs, memory, persistence, or agent orchestration when accurate documentation-backed guidance is needed.
---

# langgraph-docs

## Overview

Use this skill to access LangGraph and Deep Agents documentation before giving implementation guidance or changing orchestration code.

## Instructions

### 1. Fetch the documentation index

Use the `fetch_url` tool to read:

```text
https://docs.langchain.com/llms.txt
```

The index lists available documentation pages and descriptions.

### 2. Select relevant documentation

Choose 2-4 documentation URLs from the index based on the task. Prioritize:

- specific how-to guides for implementation changes;
- core concept pages for explanation or design questions;
- tutorials for end-to-end examples; and
- reference docs for API details.

### 3. Fetch and synthesize

Use `fetch_url` to read the selected pages. Answer directly first, then include only the minimum context needed to justify the guidance.

For code changes:

- align with the repository's `AGENTS.md`;
- preserve deterministic LangGraph policy gates;
- keep Deep Agents as the bounded supervision and delegation layer;
- cite documentation URLs in findings or design notes when relevant; and
- do not quote long passages from documentation.

### 4. Fallback

If documentation cannot be fetched, say so in the output and proceed from local code and installed package behavior only. Mark any version-specific claims as assumptions.
