# Karma Flow — Technical Specification

| | |
|---|---|
| **Status** | Draft v0.1 |
| **Version** | 0.1 |
| **Date** | 2026-08-03 |
| **Mode** | Planning only — no implementation code in this document |

---

## 1. Overview

Karma Flow is a personal "one place for all your projects" system with **no user interface**. The entire interface is an **MCP (Model Context Protocol) server** that an agent (opencode, Claude, etc.) talks to. The user provides a **MongoDB connection string** at configuration time; all project context, work logs, indexes, and assets live in that MongoDB. An agent interacting with the user has access to the MCP tools and can read, update, and search the accumulated knowledge of every project the user has worked on.

The core loop:

1. A project's codebase is **synced** into MongoDB (indexed, not fully mirrored — see §11).
2. The user keeps a **structured work log** per project (work log.html style) plus **backlog entries** as they work.
3. Later, the user asks the agent something like *"How did I implement X?"* or *"What tech stack did I use in project Y?"* — the agent uses the **search** tool, traverses the index layer by layer, and reads the relevant sections to answer.

**One line:** *An MCP server backed by MongoDB that gives any agent read/update/search access to a living, hierarchical index of all the user's projects, work logs, and backlog.*

---

## 2. Goals and Non-Goals

### Goals
- No UI. Everything the user touches goes through an agent via MCP.
- MongoDB is the single store of truth (local instance for now).
- Keyword search only — no embeddings, no vector DB.
- Define the **index hierarchy** and the **work log standard (SOP)** so that most project tech types (web, CLI, library, data-science, mobile, docs) are representable.
- Backlog logging built in — a per-project append-only journal.
- Agent-driven "pseudo-semantic" search: the agent calls the search tool repeatedly and deliberately, which compensates for the absence of semantic search.

### Non-Goals (v0.1)
- No web/desktop UI, no dashboard, no frontend of any kind.
- No multi-user/auth — single-user, single MongoDB.
- No cloud deployment — MongoDB is local.
- No vector embeddings, no semantic search, no embedding service integrations.
- No automated file watchers that push to Mongo on every keystroke.
- No git history mining (initial scope: filesystem scan + work logs).

---

## 3. Design Principles

1. **The agent is the interface.** All complexity that would normally live in a UI (navigation, drilling down, reformatting) is delegated to the agent's tool-calling loop.
2. **Index everything, mirror little.** We store structure, metadata, checksums, and *selected* content (work logs, READMEs, config files, excerpts) — not every source file verbatim.
3. **Hierarchy over flatness.** Every query starts at the top layer (projects) and drills down through sub-indexes.
4. **Keyword by default, iteration for depth.** Semantic behavior is emulated by the agent making many targeted keyword calls, not by fancy indexing.
5. **Deterministic and private.** No external embedding calls, no data leaves the user's machine, results are reproducible.
6. **Schema stays tech-agnostic.** A React app, a Python library, and a data-science notebook all map onto the same structures.

---

## 4. Decision Record & Trade-offs

> This section documents the path we discussed and why the current design won. It is the "research" deliverable, kept short on purpose.

### 4.1 Option A — Online, vector DB + embeddings
- **Pros:** True semantic search; can find "conceptually related" code across large corpora; works well when you don't remember exact words.
- **Cons:** Embedding generation cost and latency; external API dependency (privacy leak for personal/work code); requires hosting/infra; a vector DB is a heavier operational burden; harder to keep embeddings in sync when files change; overkill when the user base is a single person's projects.

### 4.2 Option B — Fully local, SQLite
- **Pros:** Zero infra, private, offline, simple.
- **Cons:** SQLite full-text search is limited (stemming/ranking are basic); the store is not naturally a document store (work logs are documents); adding a richer index later means migration; still leaves the "how does the user search" question open.

### 4.3 Chosen — MCP + MongoDB + keyword search
- **Why MongoDB:** documents map 1:1 to work logs and sections; flexible schema survives our "still defining" section taxonomy; built-in `$text` keyword index gives us v1 search with zero extra infrastructure; we can add embeddings *later* without changing the store (just add a collection + one more tool).
- **Why keyword over semantic:** deterministic, offline, private, free, and — critically — **the agent compensates**. An agent can issue several targeted keyword queries, narrow scope, follow references, and re-query, which approximates semantic retrieval. This is the "workaround" we promised.
- **Why MCP as the only interface:** the user already lives inside an agent-powered editor. Building a UI would duplicate navigation logic the agent performs naturally, for zero new capability.
- **Trade-offs accepted:** keyword search misses synonyms/paraphrases the user didn't type; multi-call iteration costs more tokens and latency; agent quality determines search quality. These are acceptable for a single-user, local, personal-knowledge system.

**Verdict:** Option C (MCP + MongoDB + keyword + agent iteration) is the path. It keeps a forward-compatible store (MongoDB) while deferring all semantic infrastructure until it is provably needed.

---

## 5. Architecture Overview

```
┌─────────────────────────────────────────────────────────────┐
│  Agent (opencode / Claude / any MCP client)                 │
│  └─ user asks: "how did I implement auth in project X?"     │
└───────────────▲─────────────────────────────────────────────┘
                │ MCP protocol (stdio or SSE)
┌───────────────┴─────────────────────────────────────────────┐
│  Karma Flow MCP Server                                      │
│  3 read tools · 3 update tools · 1 search tool             │
│  - MCP SDK (TypeScript/Node)                                │
│  - Mongo driver                                            │
│  - sync pipeline (filesystem scanner)                       │
└───────────────▲─────────────────────────────────────────────┘
                │ mongodb://localhost:27017 (user-provided)
┌───────────────┴─────────────────────────────────────────────┐
│  MongoDB (local)                                            │
│  projects · worklogs · backlogs · assets · code_index       │
└─────────────────────────────────────────────────────────────┘
                ▲
        user runs `sync_project` per repo
        (agent-invoked, not a watcher)
```

**Assumptions locked in** (flag if wrong):
- MCP server language: **TypeScript / Node** (first-class MCP SDK support). Python is a viable fallback — decide before implementation.
- Sync trigger: **agent-invoked `sync_project` tool** (not a background watcher, not a separate CLI).
- Backlog logging: **append-only per-session entries** per project.
- Work log format: **defined fresh in this spec** (§8), rendered as one `work_log.html` per project.

---

## 6. Data Model (MongoDB)

Database name: `karma-flow` (configurable). Collections:

### 6.1 `projects` — Layer 1 index (one doc per project)
```json
{
  "projectId": "billing-service",            // unique slug, also used as id elsewhere
  "name": "Billing Service",
  "rootPath": "/home/user/work/billing-service",
  "projectType": "web-app",                  // see §8.3 taxonomy (nullable)
  "techStack": ["typescript", "node", "postgres"],
  "description": "One-line summary (from README or user)",
  "status": "active",                        // active | archived
  "createdAt": "2026-08-03T10:00:00Z",
  "lastSyncedAt": "2026-08-03T12:00:00Z",
  "stats": { "fileCount": 412, "worklogSectionCount": 9, "assetCount": 5 },
  "version": 3                               // bumps on each sync/edit
}
```

### 6.2 `worklogs` — one work log document per project
```json
{
  "projectId": "billing-service",            // unique
  "title": "work_log.html",
  "sourceFormat": "html",                    // html | markdown
  "updatedAt": "2026-08-03T12:00:00Z",
  "sections": [ WorklogSection ]             // recursive tree, see §7 and §8
}
```

`WorklogSection` (recursive, max depth 5):
```json
{
  "sectionId": "solution",
  "heading": "Solution",
  "contentType": "markdown",                 // markdown | html | text
  "content": "We used JWT + refresh rotation...",
  "order": 2,
  "subSections": [ WorklogSection ]
}
```

### 6.3 `backlogs` — append-only per-project journal
```json
{
  "projectId": "billing-service",
  "entryId": "bl-20260803-0001",
  "timestamp": "2026-08-03T18:30:00Z",
  "type": "session",                         // session | task | note | decision
  "summary": "Implemented invoice PDF generation",
  "details": "Used pdfkit; hit font issue on Windows, fixed via path config.",
  "tags": ["pdf", "windows"],
  "refs": [ { "index": "worklog", "location": "sections/solution" } ]
}
```
Indexed on `(projectId, timestamp)`. Written only via `update_worklog` (§9).

### 6.4 `assets` — non-worklog data (images, PDFs, diagrams, other)
```json
{
  "assetId": "as-billing-0001",
  "projectId": "billing-service",
  "name": "architecture-diagram.png",
  "relPath": "worklog/assets/architecture-diagram.png",
  "type": "image",                          // image | pdf | diagram | other
  "mime": "image/png",
  "sizeBytes": 128401,
  "sha256": "9f86d081884c7d659a2f...",
  "importedAt": "2026-08-03T12:00:00Z"
}
```
Only metadata + checksum are stored in Mongo; the file stays on disk (referenced by `relPath`).

### 6.5 `code_index` — scan result for a project's codebase
```json
{
  "projectId": "billing-service",            // unique
  "rootPath": "/home/user/work/billing-service",
  "builtAt": "2026-08-03T12:00:00Z",
  "files": [
    { "path": "src/auth/jwt.ts", "language": "typescript",
      "sizeBytes": 4096, "lastModified": "2026-08-02T09:00:00Z", "sha256": "ab12..." }
  ],
  "directories": [ { "path": "src/auth", "depth": 2 } ],
  "configFiles": [                           // small files read fully
    { "path": "package.json", "content": "{...}" }
  ],
  "docs": [                                  // README + docs, with excerpts
    { "path": "README.md", "excerpt": "Billing service handles..." }
  ]
}
```

### 6.6 `config` — server-level config doc
```json
{
  "_id": "config",
  "schemaVersion": 1,
  "registeredRoots": [ { "projectId": "billing-service", "path": "/home/user/work/billing-service" } ],
  "defaults": { "worklogFormat": "html", "searchLimit": 20 }
}
```

**Searchability:** v1 uses MongoDB `$text` indexes on `worklogs.sections` content (flattened), `backlogs.summary/details`, `code_index.files.path`, and `code_index.configFiles/docs` content. A custom inverted index is the documented v2 upgrade (§10.4).

---

## 7. Index Hierarchy (the layers)

The ground-truth hierarchy that every tool and the SOP respects:

```
Layer 1  projects
         ├── project "billing-service" (projectId, metadata)
         │     ├── worklog  ──> one `worklogs` doc (work_log.html)
         │     │     └── sections ──> recursive subsection tree
         │     ├── backlog  ──> `backlogs` collection (append-only entries)
         │     ├── assets   ──> `assets` collection (images, pdfs, ...)
         │     └── code_index ──> file tree + config files + docs
         │
         ├── project "portfolio-site"
         │     └── ... same shape ...
         └── project "notebook-thesis"
               └── ... same shape ...
```

Rules:
- **Every layer has an id path** so any location is addressable, e.g. `billing-service/worklog/solution/implementation`.
- Sub-indexes are **optional per project** — a project with no codebase yet (e.g. a pure design project) has only `worklog` + `backlog` + `assets`, no `code_index`.
- Nothing is nested inside Mongo documents beyond the worklog section tree; everything else is a top-level collection keyed by `projectId`. This keeps queries simple and collections append-friendly.

---

## 8. Work Log Standard (SOP for content division)

### 8.1 One file, standard top-level sections
Each project has exactly **one** work log (rendered/represented as `work_log.html`). It is divided into the standard top-level sections below. A section may be omitted if irrelevant; new sections may be added via any id not reserved here.

| order | sectionId | heading | purpose |
|---|---|---|---|
| 1 | `problem-statement` | Problem Statement | What problem the project solves |
| 2 | `solution` | Solution | Approach, how it works |
| 3 | `tech-stack` | Tech Stack | Languages, frameworks, services |
| 4 | `architecture` | Architecture | Structure, modules, data flow |
| 5 | `setup` | Setup / Run | How to install and run |
| 6 | `decisions` | Key Decisions | Trade-offs made and why |
| 7 | `work-log` | Work Log | Timeline; links to backlog entries |
| 8 | `gotchas` | Gotchas | Traps, errors, non-obvious fixes |
| 9 | `references` | References | Links, papers, prior code reused |

### 8.2 Recursion rules
- Any section may contain `subSections` (same shape), max depth **5**.
- `sectionId` is a url-safe slug, unique within its parent.
- `contentType` per section: `markdown` (default), `html`, or `text`.
- `content` stores the section body; images are referenced by relative `assetId` (e.g. `assets://as-billing-0001`) not embedded inline, so assets stay dedupable.

### 8.3 Project-type compatibility
`projectType` is advisory metadata, never enforced by schema. The standard section set works for:

- **web-app / mobile** → emphasize `architecture`, `setup`, `tech-stack`
- **cli / library** → emphasize `solution`, `setup`, `gotchas`
- **data-science / notebook** → emphasize `problem-statement`, `decisions`, `work-log`
- **docs / design / mixed** → omit `code_index`; rely on `worklog` + `assets` + `backlog`

Sync behavior varies slightly by type (e.g. notebooks index `.ipynb` cells as docs), but the data model is unchanged.

---

## 9. MCP Tools (3 read + 3 update + 1 search)

### 9.1 Read tools

**`list_projects`** — read the Layer-1 index.
- Input: `{}` (optional: `status`, `projectType`)
- Output: `{ projects: [{ projectId, name, projectType, techStack, status, lastSyncedAt, stats }] }`

**`read_project_index`** — read a project's sub-indexes (Layer 2).
- Input: `{ projectId }`
- Output:
```json
{
  "project": { "projectId": "...", "name": "...", "techStack": [], "lastSyncedAt": "..." },
  "worklog": { "sectionTree": ["problem-statement", "solution", "tech-stack", "..."] },
  "backlog": { "recentEntries": 10, "entryCount": 42 },
  "assets": [ { "assetId": "...", "name": "...", "type": "image" } ],
  "code": { "fileCount": 412, "languages": ["typescript", "sql"] }
}
```

**`read_worklog`** — read content from a work log (or a specific section/subsection).
- Input: `{ projectId, sectionId?, subsectionPath? }` — omit both to get the full work log.
- Output: the requested `WorklogSection` (with `subSections`), or the full `worklogs` doc.

### 9.2 Update tools

**`sync_project`** — create or refresh a project in the index (the ingest tool).
- Input: `{ path, projectId?, projectName?, projectType? }`
- Behavior: scans the filesystem at `path` (per §11), upserts `projects`, rebuilds `code_index`, refreshes asset metadata from `worklog/assets` if present. If `projectId` already exists → refresh; else → create.
- Output: `{ projectId, action: "created"|"updated", filesScanned, indexSummary }`

**`update_worklog`** — all work-log and backlog mutations.
- Input:
```json
{
  "projectId": "billing-service",
  "action": "append_section" | "update_section" | "delete_section"
          | "append_backlog" | "delete_backlog" | "update_backlog",
  "target": { "sectionId": "solution", "subsectionPath": ["solution", "implementation"] },
  "payload": { "heading": "...", "content": "...", "entry": {...}, "summary": "..." }
}
```
- Output: `{ ok: true, updatedAt, newSectionId? | newEntryId? }`

**`delete_project`** — remove a project from the index entirely.
- Input: `{ projectId, alsoDeleteAssetsOnDisk?: boolean }`
- Behavior: deletes `projects`, `worklogs`, `backlogs`, `assets` metadata, `code_index` rows for the project. Does **not** touch the source code on disk.
- Output: `{ ok: true, removed: { projects: 1, worklogs: 1, backlogs: 42, assets: 5 } }`

### 9.3 Search tool

**`search`** — keyword search across the whole index, scopeable.
- Input:
```json
{
  "query": "jwt refresh token",
  "scope": { "projectId?": "billing-service", "index?": "worklog|code|backlog|assets|all" },
  "limit": 20
}
```
- Output:
```json
{
  "results": [
    {
      "projectId": "billing-service",
      "projectName": "Billing Service",
      "index": "worklog",
      "location": "sections/solution/implementation",
      "snippet": "...JWT with refresh rotation...",
      "score": 0.87
    }
  ]
}
```
- Ranking: MongoDB `$text` score, filtered by scope, capped by `limit`. No semantics — matches keywords and stems.

---

## 10. Search Design (keyword + agent iteration)

### 10.1 The workaround, stated explicitly
Semantic search is normally needed when the user doesn't know the exact words. We compensate with **deliberate multi-call iteration by the agent**:

1. Agent runs `search("jwt refresh token")` → returns hits with `location` paths.
2. Agent narrows: `search("refresh rotation", { scope: { projectId, index: "code" } })`.
3. Agent drills down: `read_project_index(projectId)` → `read_worklog(projectId, "solution")` → reads content around the snippet.
4. Agent re-forms the query with terms found in results and repeats until confident.

Because each call is cheap and deterministic, 3–6 iterations reliably emulate what one embedding query would do — without embeddings.

### 10.2 Index traversal protocol (the SOP for the agent)
- Always start at Layer 1 (`list_projects`) when the project is unknown.
- When the project is known, jump straight to `read_project_index` then `read_worklog`.
- Use `search` for "which project/where" questions; use `read_*` for "what does it say" questions.
- If a result points to `sections/...`, resolve via `read_worklog` with the `sectionId`/`subsectionPath`.
- Asset references (`assets://...`) are answered with the on-disk `relPath`, not file content (unless it is a PDF/text asset, in which case the agent reads it from disk).

### 10.3 What is searchable
- Work log section headings + content.
- Backlog summaries, details, tags.
- File paths + languages (`code_index.files.path`).
- Config-file content and README/docs excerpts (`code_index.configFiles`, `code_index.docs`).
- Asset names.

### 10.4 v2 upgrade path (documented, not built)
If keyword iteration proves insufficient, add a `search_index` collection holding a tokenized inverted index (custom, no embedding service) or a `vector_search` tool backed by Mongo Atlas Vector Search. Neither requires changing the data model or the other six tools.

---

## 11. Sync Pipeline (`sync_project`)

1. **Validate path** exists and is readable; resolve to absolute path.
2. **Identify project** — derive `projectId` slug from folder name (or use provided value); load existing `projects` doc if any.
3. **Scan filesystem** recursively, honoring exclusions (`.git`, `node_modules`, `build`, `dist`, `venv`, `.next`, binary-heavy dirs; plus a user `ignore` list in `config`).
4. **Build `code_index`**: file list (path, language by extension, size, mtime, sha256), directory tree, read small config files fully (`package.json`, `pyproject.toml`, `Cargo.toml`, `.env.example` — **never** `.env`), and capture README + docs excerpts.
5. **Detect `projectType`** heuristically (presence of manifest files) unless overridden in input.
6. **Sync assets**: scan `<project>/worklog/assets` (or configured dir) and upsert `assets` metadata by sha256; drop stale asset docs whose file no longer exists.
7. **Upsert** `projects` doc, bump `version`, set `lastSyncedAt`, refresh stats.
8. **Idempotent**: re-running over an unchanged tree changes only `lastSyncedAt` and `builtAt`; unchanged files are skipped via sha256.

**Limits (v0.1):** cap scanned files at 20,000 per project and single-file read size at 256 KB (config `defaults`). Report truncation in the sync output.

---

## 12. Backlog Logging

- Append-only per project; new entries go in via `update_worklog(action: "append_backlog")`.
- Entry shape per §6.3 (`session | task | note | decision`).
- SOP: the agent appends a `session` entry at the end of a working session summarizing what changed and why; `decision` entries capture "why we chose X"; `refs` point into the work log or code index.
- The `work-log` section (§8.1) is the human-readable summary that links to backlog entries; backlog is the raw journal.
- Retention: no automatic pruning in v0.1; `delete_backlog` exists if the user wants cleanup.

---

## 13. SOPs (Standard Operating Procedures)

| # | SOP | Summary |
|---|---|---|
| SOP-1 | **Project registration** | `projectId` = url-safe slug, unique, immutable after creation. `name` = human label. Register roots in `config.registeredRoots`. |
| SOP-2 | **Sync discipline** | Sync after meaningful milestones, not continuously. Never sync secrets (`.env`, key files excluded by default). Sync is idempotent. |
| SOP-3 | **Work log division** | Always the 9 standard sections (§8.1) in order; sub-sections allowed to depth 5; content `markdown` unless HTML is genuinely needed. |
| SOP-4 | **Backlog protocol** | One `session` entry per work session; `decision` entries for rationale; always tag; link `refs` when relevant. |
| SOP-5 | **Asset handling** | Files live on disk under `worklog/assets`; Mongo stores metadata + sha256 only; reference in content via `assets://<assetId>`. |
| SOP-6 | **Search protocol** | Layer-1-first traversal; `search` for locating, `read_*` for reading; narrow scope after first pass (§10.2). |
| SOP-7 | **Index maintenance** | Re-sync (`sync_project`) to refresh; archive (not delete) inactive projects; `delete_project` only for truly dead projects. |
| SOP-8 | **Compatibility** | Schema never branches per tech stack; differences live in content and `projectType` metadata only (§8.3). |

---

## 14. Configuration & Agent Integration

- **Connection string:** the user provides a MongoDB URI at MCP config time:
  - env var `KARMA_FLOW_MONGODB_URI` (default `mongodb://localhost:27017/karma-flow`).
  - never logged, never written into work logs or `config` (only a hash for sanity checks).
- **MCP server config** (e.g. opencode): a `mcp` entry pointing at the server binary (`npx karma-flow-mcp` or a local path) with the env var set.
- **Optional config doc** in `config`: `registeredRoots`, ignore list, `searchLimit`, `worklogFormat` default.
- The server exposes the 7 tools from §9. No auth beyond the connection string; single user.

---

## 15. Error Handling & Edge Cases

| Case | Behavior |
|---|---|
| Missing/invalid MongoDB URI | Server fails fast at startup with a clear message. |
| `sync_project` on a non-existent path | Error output, no documents written. |
| Unknown `projectId` in `read_*`/`update_*` | Structured `not_found` error (agent should try `list_projects`). |
| Path traversal / symlink loops during scan | Realpath normalization; skip symlinked dirs outside the root. |
| Oversized files / too many files | Truncate per §11 limits; report in output. |
| Concurrent edits to the same work log | `version` field on `projects`; last-writer-wins with a note. |
| Secrets in scan | Default ignore list excludes `.env*`, credentials files; documented, not enforced hard. |
| Stale index (code changed on disk, not re-synced) | `lastSyncedAt` shown in all reads; agent can suggest `sync_project`. |

---

## 16. Non-Functional Requirements

- **Performance:** `search` < 300 ms on 50 projects / 20k files each; `sync_project` of a 20k-file repo < 60 s on local disk (v0.1 targets, not hard SLOs).
- **Privacy:** all data local; no embedding/network calls from the server.
- **Reliability:** idempotent sync; checksum-based change detection.
- **Simplicity:** one runtime (Node + MCP SDK + Mongo driver); no UI framework, no vector infra, no queueing.
- **Extensibility:** adding an embedding-backed `vector_search` tool later must not require schema or tool-name changes for the existing seven.

---

## 17. Out of Scope / Future Work

- Semantic/vector search (v2, §10.4).
- Web/desktop UI.
- Multi-user, auth, permissions.
- Auto-watcher/daemon sync.
- Cloud/remote MongoDB deployment.
- Git history mining, issue-tracker imports, cross-project dedup.

---

## 18. Open Questions & Assumptions

Assumptions made where the user left decisions open; flag to change:

1. **MCP server language = TypeScript/Node.** (Fallback: Python.)
2. **Sync is agent-invoked** via `sync_project`, not a watcher and not a CLI.
3. **Backlog logging = append-only per-session entries**, one `session` entry per work session.
4. **Work log format defined fresh in this spec** — one `work_log.html` per project with the 9 standard sections.
5. **Tool split (3 read + 3 update + 1 search)** as listed in §9 — the concrete `list_projects` / `read_project_index` / `read_worklog` + `sync_project` / `update_worklog` / `delete_project` + `search` decomposition.
6. **`assets` stored as metadata-only** (file on disk, sha256 in Mongo). Alternative: copy files into a managed store — rejected as duplication.
7. **MongoDB `$text` for v1 search**; custom inverted index is v2.

---

## 19. Implementation Orientation (next step, no code yet)

When the user approves this spec, the implementation plan should cover, in order:

1. Repo scaffold (TypeScript + MCP SDK + Mongo driver), `config` bootstrap, connection-string handling.
2. Mongo schema migration/init (collections + `$text` indexes).
3. Read tools (3) + tests against a local Mongo with fixture projects.
4. `sync_project` pipeline (scanner → `code_index` → asset sync) + tests.
5. `update_worklog` (sections + backlog) + tests.
6. `delete_project` + tests.
7. `search` tool + ranking + scope + tests.
8. SOP checks as integration tests (e.g. a fixture repo of every `projectType` syncs and round-trips through read/search).
9. Agent-integration smoke test (opencode configured with the server, end-to-end "how did I implement X?" flow).

Planned follow-ups after implementation: validate the 9-section work log against 2–3 real projects of different types and adjust the SOP; benchmark search latency; decide on the custom inverted index only if `$text` ranking disappoints.
