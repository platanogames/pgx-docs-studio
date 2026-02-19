# Brain System — Portable AI Navigation Guide

**Version:** 1.0
**Origin:** PGX Framework (UE 5.6, C++), validated across 8 production systems + 40+ source files
**Purpose:** This document teaches an AI agent how to create and maintain a Brain navigation system for any software project. It is self-contained — no external references needed.

---

## What Is Brain?

Brain is a **derived documentation cache optimized for AI agents**. It sits alongside human documentation but serves a different audience: LLMs navigating a codebase.

**The problem it solves:** Without Brain, an AI agent exploring a project reads too many files, guesses at patterns, misses gotchas, and produces inconsistent output. Brain replaces exploration with **bounded routing** — the agent reads exactly the files it needs, no more.

**Key insight:** Human docs explain *what* and *why*. Brain docs tell the AI *where to look* and *what to avoid*.

---

## Why It Works

| Principle | Effect |
|-----------|--------|
| **Bounded routing** | Task type determines exactly which files to read (3-4 max) |
| **Semantic IDs** | Every system/component has a stable ID mapped to file paths |
| **Snapshot over reference** | System Cards reproduce API signatures, don't just link to headers |
| **Gotchas elevated** | Implementation traps documented per-system prevent hours of debugging |
| **Staleness detection** | `last_verified` dates on every file flag outdated information |
| **Escape hatch** | When Brain is incomplete, rules permit bounded exploration + mandatory update |
| **Dual sync** | Brain (AI) + Human docs must both be updated — prevents documentation drift |

---

## Architecture Overview

```
Brain/
├── 00_ENTRY.md              ← L0: Hub. Read this FIRST, always.
├── MANIFEST.yaml            ← L0: Semantic ID → file path mapping
├── TASK_ROUTES.md           ← L0: Task type → exact read list
├── Doctrine/
│   └── engineering.md       ← L0: Principles, naming, deliverables checklist
├── Contracts/
│   ├── core_architecture.md ← L1: Base classes, topology, cross-module rules
│   ├── implementation_pattern.md ← L1: Canonical component implementation template
│   └── editor_wiring.md    ← L1: UI registration, toolbar, factories (if applicable)
├── Patterns/
│   ├── {pattern_1}.md       ← L1: Reusable implementation template
│   ├── {pattern_2}.md       ← L1: Reusable implementation template
│   └── ...
└── Systems/
    ├── {system_a}.md        ← L2: API snapshot, delegates, gotchas
    ├── {system_b}.md        ← L2: API snapshot, delegates, gotchas
    └── ...
```

### Layer Hierarchy

| Layer | Purpose | Read When |
|-------|---------|-----------|
| **L0** | Navigation hub, routing, manifest | Always (entry point) |
| **L1** | Architectural contracts and reusable patterns | When implementing new components |
| **L2** | Per-system snapshots (API, state, gotchas) | When modifying a specific system |

**Cardinal Rule:** An agent should never need to read more than 3-4 files for any single task. If it does, the Brain is incomplete — update it first.

---

## Step-by-Step Setup

### Step 1: Create the Entry Point

`Brain/00_ENTRY.md` is the **single file every AI session starts with**. It must contain:

```markdown
---
id: {project}.brain.entry
title: "{Project} AI Navigation Entry Point"
layer: L0
version: 1.0
project_version: {X.Y.Z}
last_verified: {YYYY-MM-DD}
tokens_estimate: 500
---

# {Project} — AI Entry Point

You are navigating {Project}, a {brief description}.
Read this file COMPLETELY before doing anything else.

## Identity

| Key | Value |
|-----|-------|
| Project | {Name} v{X.Y.Z} |
| Location | `{absolute path}` |
| Language | {e.g., C++, TypeScript, Python} |
| Architecture | {e.g., monorepo, microservices, plugin system} |
| User | {context about the developer, communication language} |

## Navigation Rules

1. **Use Brain/Systems/ cards** instead of exploring source code for context.
2. **Use TASK_ROUTES.md** to determine what to read for any task.
3. **Max simultaneous source files**: 3. If you need more, Brain is incomplete.
4. **Escape hatch**: If routes don't cover your case, read up to 3 extra files
   beyond the route, then UPDATE Brain/ before continuing.

## Component Registry

| ID | Component | Status | Module/Package | Type |
|----|-----------|--------|----------------|------|
| {project}.{type}.{name} | {Name} v{X.Y} | implemented/stub | {module} | {type} |
| ... | ... | ... | ... | ... |

## Architecture Invariants (NEVER violate)

1. {Invariant 1 — e.g., dependency direction, topology rule}
2. {Invariant 2 — e.g., communication pattern between modules}
3. {Invariant 3 — e.g., data-driven configuration requirement}

## Task Routing (Quick Reference)

| Task Type | Read These (in order) |
|-----------|----------------------|
| **New component** | `Contracts/implementation_pattern` → `Patterns/{relevant}` |
| **Fix bug** | `Systems/{target}` (key_files only) → error output |
| **Modify behavior** | `Systems/{target}` → source files from key_files |
| **Add feature to existing** | `Systems/{target}` → `Patterns/{relevant}` |

Full routes: `Brain/TASK_ROUTES.md`

## Convention Summary

| What | Pattern | Example |
|------|---------|---------|
| File naming | {pattern} | {example} |
| Module naming | {pattern} | {example} |
| Log/debug prefix | {pattern} | {example} |
| Test naming | {pattern} | {example} |

## Critical File Locations

| Purpose | Path |
|---------|------|
| {Main config} | `{path}` |
| {Entry point} | `{path}` |
| {Registration} | `{path}` |

## Sync Rule (MANDATORY)

When you modify or complete a component, you MUST update:

### A. Brain/ (AI docs)
1. Verify the System Card matches the source code.
2. Update changed signatures, state, or API surface.
3. If you cannot verify, set `last_verified: stale`.
4. New component? Update 00_ENTRY.md Registry + MANIFEST.yaml.

### B. Human docs (EQUALLY MANDATORY)
5. Update {project state doc} — mark as complete, update counts.
6. Update {roadmap doc} — check the phase checkbox.

**Why both:** Brain/ is the AI cache. Human docs are the developer's source of truth.
If only Brain/ is updated, the project appears incomplete to humans.

## What NOT To Do

- Do NOT read all System Cards "for context". Read ONLY the target.
- Do NOT explore the file tree to find files. Use key_files from System Cards.
- Do NOT skip the Sync Rule. A stale Brain/ is worse than no Brain/.
```

### Step 2: Create the Manifest

`Brain/MANIFEST.yaml` maps semantic IDs to file paths — the **single source of truth** for locating anything.

```yaml
# {Project} AI-Brain Manifest v1.0
# Maps semantic IDs to current file paths
# All paths relative to {project root}/
# Update THIS FILE when files are renamed or moved
# Last verified: {YYYY-MM-DD}

brain:
  entry: Brain/00_ENTRY.md
  manifest: Brain/MANIFEST.yaml
  task_routes: Brain/TASK_ROUTES.md
  doctrine: Brain/Doctrine/engineering.md

contracts:
  core_architecture: Brain/Contracts/core_architecture.md
  implementation_pattern: Brain/Contracts/implementation_pattern.md
  # Add more as needed

patterns:
  {pattern_name}: Brain/Patterns/{pattern_name}.md
  # Add one per reusable pattern

systems:
  {project}.system.{name}:
    card: Brain/Systems/{name}.md
    status: implemented
    module: {module_name}
    key_dirs:
      - {path/to/public/}
      - {path/to/private/}
    # Add fields relevant to your project:
    # config, tests, docs, etc.

# Human docs (for awareness, not AI traversal)
human_docs:
  architecture: docs/architecture/
  guides: docs/guides/
  roadmap: docs/ROADMAP.md
```

### Step 3: Create Task Routes

`Brain/TASK_ROUTES.md` is the **dispatch table** — given a task type, it tells the agent exactly what to read.

```markdown
---
id: {project}.brain.task_routes
title: "Task Routes"
layer: L0
last_verified: {YYYY-MM-DD}
---

# Task Routes

Look up your task type below. Read ONLY the listed files, in order.
Do NOT explore beyond this list unless the Escape Hatch applies.

## 1. Implement New Component

**READS (in order):**
1. `Brain/Contracts/implementation_pattern.md` (canonical template)
2. `Brain/Contracts/core_architecture.md` (base classes, topology)
3. `Brain/Patterns/{relevant_pattern}.md` (if applicable)
4. `Brain/Systems/{reference_system}.md` (concrete example)

**ESTIMATED READS:** ~400 tokens
**REFERENCE:** {Name of a well-implemented component to use as model}

**PRODUCES:**
- [ ] Source files (following implementation pattern)
- [ ] Configuration (if applicable)
- [ ] Tests
- [ ] Brain/Systems/{new}.md (System Card)
- [ ] Updated 00_ENTRY.md + MANIFEST.yaml
- [ ] Updated human docs

## 2. Fix Bug in Existing Component

**READS:**
1. `Brain/Systems/{target}.md` → key_files section ONLY
2. The error output / stack trace

**ESTIMATED READS:** ~100 tokens
**NOTES:** Read error output FIRST. Only read source files listed in key_files.

## 3. Add Feature to Existing Component

**READS:**
1. `Brain/Systems/{target}.md` (current API + gotchas)
2. Source files from key_files section
3. `Brain/Patterns/{relevant}.md` (if the feature follows a pattern)

**ESTIMATED READS:** ~250 tokens

## 4. Modify Behavior

**READS:**
1. `Brain/Systems/{target}.md`
2. Source files from key_files

## 5. Write Documentation

**READS:**
1. `Brain/Systems/{target}.md`
2. One existing doc of same type (as template)

**TEMPLATES:** {List reference doc filenames}

## 6. Integration Between Components

**READS:**
1. `Brain/Systems/{source}.md` (contracts_provided section)
2. `Brain/Systems/{target}.md` (contracts_consumed section)

**NOTE:** Do NOT read both full architecture docs. Cards have the integration surface.

## 7. Update Brain/ After Implementation

**READS:**
1. `Brain/Contracts/implementation_pattern.md` (completion checklist)
2. Source files you just created/modified

**WRITES:**
- Brain/Systems/{system}.md (create or update)
- Brain/00_ENTRY.md (registry row)
- Brain/MANIFEST.yaml (new entry)
- {Human docs} (state doc + roadmap)
```

### Step 4: Write Your First Contract

Contracts define **architectural rules** that every component must follow.

#### Template: `Brain/Contracts/implementation_pattern.md`

```markdown
---
id: {project}.contract.implementation_pattern
title: "Canonical Implementation Pattern"
layer: L1
version: 1.0
last_verified: {YYYY-MM-DD}
---

# Implementation Pattern

## File Structure

{ASCII tree showing the mandatory layout for a new component}

## Skeleton

{Pseudocode or annotated template showing the minimum viable component:
 - Constructor / initialization
 - Core API methods
 - Event/delegate declarations
 - Shutdown / cleanup}

## Initialization Pattern

{Step-by-step: what happens at startup, in what order, with what dependencies}

## Configuration Pattern

{How configuration is loaded: files, environment, DI, data assets, etc.}

## Dependency Rules

{What this component may depend on, what it must NOT depend on}

## Completion Checklist

- [ ] Source files created (following skeleton)
- [ ] Configuration created
- [ ] Tests written
- [ ] Brain/Systems/{name}.md created
- [ ] 00_ENTRY.md updated (registry)
- [ ] MANIFEST.yaml updated
- [ ] Human docs updated ({state doc} + {roadmap})
- [ ] {Any project-specific deliverables}

## Cardinal Rule

If it's not in {state doc} AND Brain/, it didn't happen.
```

### Step 5: Create System Card Template

System Cards are **L2 snapshots** — one per implemented component. They capture the API, state, and gotchas so the agent never needs to read 10+ source files.

#### Template: `Brain/Systems/{system_name}.md`

```markdown
---
id: {project}.system.{name}
title: "{Name} System"
layer: L2
version: {X.Y}
status: implemented
module: {module_name}
last_verified: {YYYY-MM-DD}
tokens_estimate: {N}
depends_on: [{project}.core]
contracts_consumed:
  - "{Description of what this system consumes from others}"
contracts_provided:
  - "{Description of what this system exposes to others}"
---

# {Name} System

## Purpose

{One sentence: what this system does and its architectural role.}

## Key Types

| Type | Kind | Fields/Values |
|------|------|---------------|
| {TypeName} | Enum/Struct/Class | {Brief description} |

## Public API ({N} methods)

### Category 1: {e.g., Mutation}
- `MethodName(params) → ReturnType` — {one-line description}

### Category 2: {e.g., Query}
- `MethodName(params) → ReturnType` — {one-line description}

## State Machine (if applicable)

{State1} → {State2} → {State3} → ... → {StateN}

## Events / Delegates / Callbacks

| Name | Type | Signature | When Fired |
|------|------|-----------|------------|
| {OnSomething} | {Delegate/Event/Callback} | {signature} | {trigger} |

## Configuration

- **{ConfigFile/DA}**: {what it controls}
- **{Settings}**: {project settings or env vars}

## Key Files

| File | Purpose |
|------|---------|
| `{path}` | {role} |

## Console / CLI Commands (if applicable)

- `{prefix}.{command}` — {description}

## Gotchas

1. **{Trap name}**: {Description of the non-obvious behavior that would waste
   hours of debugging. Be specific: "uses X, NOT Y" or "must be called BEFORE Z".}
2. **{Trap name}**: {Another gotcha.}
3. **{Trap name}**: {Another gotcha.}
```

**The Gotchas section is the most valuable part.** It captures knowledge that exists nowhere else — the kind of thing a developer discovers after 2 hours of debugging. Examples from PGX:

- "Validation uses `IsInBranch` (string prefix), NOT `MatchesTag` (hierarchy)"
- "Input blocking deferred restore — must wait for fade-out to complete"
- "Cross-DLL: `FNativeGameplayTag` cannot be used across DLL boundaries"
- "`uint32` not supported in Blueprint-exposed UPROPERTY — use `int32`"

### Step 6: Add Patterns (As Needed)

Patterns are **reusable implementation templates** for common tasks. Only create them when you've done the same thing 2+ times.

```markdown
---
id: {project}.pattern.{name}
title: "{Pattern Name}"
layer: L1
last_verified: {YYYY-MM-DD}
---

# {Pattern Name}

## Structure

{What files are involved, their relationships}

## Template

{Annotated code template — enough to implement, not a full copy-paste.
 Show the structure, not every line.}

## Key Rules

1. {Rule that prevents common mistakes}
2. {Rule about naming or structure}

## Reference Implementation

- **{ComponentName}** ({N} items, latest/cleanest) — use as primary reference
- **{ComponentName}** ({N} items, thorough) — use for complex cases
```

---

## Design Principles (Why Each Decision Matters)

### 1. Frontmatter on Every File

```yaml
---
id: {semantic_id}
last_verified: {YYYY-MM-DD}
tokens_estimate: {N}
---
```

- `id` enables programmatic lookup via MANIFEST.yaml
- `last_verified` flags staleness — if the date is old, the agent knows to verify
- `tokens_estimate` helps the agent budget context window usage

### 2. Snapshot Over Reference

**Wrong:** "See `UserService.ts` for the full API"
**Right:** Reproduce the method signatures in the System Card

Why: Reading source files costs tokens and time. The System Card should contain enough information for 80% of tasks without opening source.

### 3. Bounded Reading (Max 3-4 Files)

Every task route lists exactly which files to read. This prevents the agent from:
- Reading all System Cards "for context"
- Exploring directory trees
- Opening tangentially related files

If an agent needs more than 4 files, the Brain is incomplete for that task type.

### 4. The Escape Hatch

Brain will never be 100% complete. The escape hatch acknowledges this:

> "If TASK_ROUTES doesn't cover your case, you may read up to 3 additional
> source files beyond the route. If you need more, the Brain/ is incomplete
> — update it first, then continue the task."

This prevents the agent from either (a) being paralyzed by missing routes, or (b) reading unlimited files.

### 5. Dual Sync Requirement

Every modification requires updating both:
- **Brain/** (AI navigation cache)
- **Human docs** (developer source of truth: state doc, roadmap, etc.)

Without this rule, Brain and reality drift apart within 2-3 sessions.

### 6. Gotchas as First-Class Citizens

Every System Card has a Gotchas section. This is where you capture:
- Non-obvious behaviors ("uses X, NOT Y")
- Order dependencies ("must be called BEFORE Z")
- Platform/environment traps ("doesn't work in environment X")
- API quirks ("returns -1, not null, on failure")

A good Gotchas section saves more time than the entire rest of the card.

### 7. Reference Implementations Named

Every Pattern names 1-2 concrete implementations:

> "**UserService** (12 methods, cleanest) — use as primary reference"

This replaces abstract descriptions with concrete models the agent can actually read.

---

## Adaptation Guide (Project-Specific)

### For Web/TypeScript Projects

Replace UE-specific concepts:
- "Plugin" → "Package" or "Module"
- "Subsystem" → "Service" or "Controller"
- "Config DA" → "Config file" or "Environment variables"
- "Content Browser factory" → "CLI scaffold" or "Generator"
- "Inspector panel" → "Admin dashboard" or "Debug page"
- "Blueprint Library" → "SDK/Public API"
- "NomadTab" → "Route" or "Page"

### For Python/Django/FastAPI Projects

- "System Card" per app/service
- Contracts for: models pattern, serializers, views, middleware
- Patterns for: CRUD endpoints, auth decorators, background tasks
- Gotchas: ORM traps, migration pitfalls, async quirks

### For Microservices

- One System Card per service
- Contracts define: API contract (OpenAPI), event schema, shared types
- MANIFEST maps service IDs to repo paths
- Gotchas: network boundaries, eventual consistency, retry logic

### For Monorepos

- One System Card per package/workspace
- MANIFEST maps package names to directories
- Contracts define: shared types, build dependencies, version constraints
- Task Routes include: "Add new package", "Update shared dependency"

---

## Bootstrapping Checklist

When starting Brain for a new project:

- [ ] **1. Create `Brain/00_ENTRY.md`** — Identity, navigation rules, component registry
- [ ] **2. Create `Brain/MANIFEST.yaml`** — Map all existing components to paths
- [ ] **3. Create `Brain/TASK_ROUTES.md`** — Define 4-6 common task types
- [ ] **4. Write 1 Contract** — The canonical implementation pattern for your project
- [ ] **5. Write 1 System Card** — For your most mature/complex component
- [ ] **6. Write 1 Pattern** — For your most repeated implementation (e.g., CRUD, API endpoint)
- [ ] **7. Test with a real task** — Ask the AI to implement something using only Brain/
- [ ] **8. Iterate** — Add routes, cards, and gotchas as gaps are discovered

**Start small.** 00_ENTRY + MANIFEST + TASK_ROUTES + 1 Contract + 1 System Card is enough to begin. Add Patterns and more Cards as you build.

---

## Maintenance Rules

1. **Every implementation session ends with a Brain update.** This is non-negotiable.
2. **Gotchas are added immediately** when discovered (during debugging, not after).
3. **`last_verified` is updated** only when the card is checked against source code.
4. **Stale cards are marked** with `last_verified: stale` rather than deleted.
5. **MANIFEST.yaml is updated** whenever files are renamed or moved.
6. **New task types** are added to TASK_ROUTES when a gap is hit twice.

---

## Anti-Patterns (What NOT To Do)

| Anti-Pattern | Why It Fails |
|-------------|-------------|
| Dump entire source files into Brain/ | Token waste; Brain should be compressed, not copied |
| Skip Gotchas section | The most valuable section; without it, agents repeat mistakes |
| Update Brain/ but not human docs | Reality drifts; next human session loses context |
| Create System Cards for unimplemented components | Misleads the agent; only card implemented systems |
| Make Brain/ the primary documentation | Brain/ is a derived cache for AI. Human docs are the source of truth |
| Skip `last_verified` dates | No staleness detection; agents trust outdated information |
| Add routes without reference implementations | Abstract routes produce inconsistent output; name a concrete model |

---

## Prompt for Initial Setup

Give this prompt to an AI agent to bootstrap Brain for an existing project:

> I want you to create a Brain/ AI navigation system for this project.
> Read `Brain_System_Portable_Guide.md` first (this file).
>
> Then:
> 1. Explore the project structure and identify the main components/modules.
> 2. Create `Brain/00_ENTRY.md` with the component registry and navigation rules.
> 3. Create `Brain/MANIFEST.yaml` mapping all components to file paths.
> 4. Create `Brain/TASK_ROUTES.md` with the 5 most common task types for this project.
> 5. Create 1 Contract for the canonical implementation pattern.
> 6. Create 1 System Card for the most mature component (include Gotchas!).
> 7. Create 1 Pattern for the most repeated implementation.
>
> Start with 00_ENTRY.md and iterate from there. Keep each file under 150 lines.
> Use `last_verified: {today}` on all files.

---

## Origin & Validation

This system was designed for PGX Framework (C++, Unreal Engine 5.6, 23 plugins, ~1075 source files, 78+ docs). It was validated across:

- 8 production-ready subsystems implemented using Brain-guided routing
- 40+ source files per subsystem (types, subsystem, delegates, config, console, BP library, tests, inspector, factories, docs)
- 6 months of iterative development with consistent AI agent collaboration
- Multiple context window recoveries (Brain enables seamless session continuity)

The system reduced "context gathering" from 15-20 file reads per task to 3-4, and eliminated recurring gotcha-related bugs entirely after the first occurrence.
