# Karma Flow

One place for all your projects — with no interface.

Karma Flow is an **MCP server** backed by **MongoDB** that gives any agent (opencode, Claude, etc.) read, update, and search access to a living, hierarchical index of every project you've worked on: codebases, work logs, backlog entries, and assets.

The user supplies a MongoDB connection string; the server exposes **7 MCP tools** (3 read, 3 update, 1 search). Keyword search only — no embeddings, no vector DB. The agent compensates for the lack of semantic search by deliberately iterating over the keyword tool and the index layers.

## How it works

1. A project's codebase is **synced** into MongoDB (`sync_project` tool) — indexed, not mirrored.
2. The user keeps a **structured work log** (`work_log.html` per project, 9 standard sections) plus append-only **backlog** entries.
3. The user asks the agent *"How did I implement X?"* — the agent searches, drills through the index, and reads the relevant sections.

## Index hierarchy

- Layer 1 — `projects`
- Layer 2 — per project: `worklog` (sections, recursive), `backlog` (append-only journal), `assets` (images, PDFs, ...), `code_index` (file tree + configs + docs)

## Tools

| Kind | Tools |
|---|---|
| Read | `list_projects`, `read_project_index`, `read_worklog` |
| Update | `sync_project`, `update_worklog`, `delete_project` |
| Search | `search` |

## Getting started

- Mongo: `mongodb://localhost:27017/karma-flow` (env: `KARMA_FLOW_MONGODB_URI`)
- MCP server: TypeScript/Node, MCP SDK, Mongo driver
- Point your MCP-enabled agent at the server and start syncing projects.

## Status

Planning only — see `docs/SPECIFICATION.md` for the full technical specification, data model, tool contracts, and SOPs.
