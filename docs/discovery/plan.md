# Implementation and acceptance plan

All phases below are proposals. Stop here for architecture and visual approval. No production migration or application change is authorised by this discovery report.

## 1. Boundaries and dashboard

Agree on the module split, local IRL data root and optional discovery contract. Add the adjacent IRL and VRL Create entries using the existing design language. Keep the four studios, sequence projects, Workshop, lifecycle controls, health and GPU safeguards. Implement the IRL shell without requiring VRL or a model.

Acceptance includes either module absent, both present, engines stopped, responsive layout, keyboard navigation, avatar clearance and a 1920×1080 viewport at 100% zoom. Verify the existing standalone VRL still starts independently.

## 2. Catalogue and read-only discovery

Create the local IRL schema, root configuration, incremental scan and metadata search. Index a disposable sample first. Add cached thumbnails and paged browsing. Scan the archive read-only only after approval. Never migrate or rename existing files during indexing.

Acceptance includes representative formats, missing metadata, large images, offline shares, changed files, path traversal and case collisions. Measure cold and warm page latency at 26,000 and larger synthetic records. Verify FTS results, stable pagination, backup integrity and restore into a fresh directory.

## 3. Manual ingestion and recovery

Implement the journalled copy, destination verification, indexing and optional retained-source cleanup. Use a disposable inbox and archive for tests. Exercise duplicate content, conflicting names, interrupted copies, lost SMB connections, repeat runs and changed sources. Verify that no source is removed before destination and index verification. Test rollback without overwriting subsequent user changes.

## 4. Assisted review and jobs

Reuse host-admitted Ollama inference with a narrow resource policy. Persist item state and suggestions. Add review, cancellation, resume, audit and reversible edits. Test host denial, active production workloads, process termination, lease release and 100/500-item batches using a fake inference adapter first. Qualify the real model separately with a bounded, explicitly authorised sample. Calibrate confidence against review decisions.

## 5. Optional VRL import

Add a narrow IRL read interface and VRL discovery view. Import only the selected asset into managed VRL storage with provenance and hash verification. Test duplicate imports, unavailable IRL, changed source, offline archive and independent VRL use after import. Verify production pickers show only approved VRL assets.

## 6. Controlled rollout

Review audit results before enabling any autonomous rules. Start with explicitly selected batches and a conservative review threshold. Compare decisions against human review. Enable unattended filing only after separate approval of rules, backup, recovery and rollback evidence. Any physical reorganisation of the existing archive is a separate project and approval.

## Risks and dependencies

| Risk | Mitigation |
| --- | --- |
| SMB outage or path change | Local index, offline state, root mappings and resumable reconciliation |
| Partial copy or collision | Hash verification, no overwrite, durable operation journal |
| Incorrect dates or AI labels | Track evidence and confidence, review uncertain cases, retain originals |
| GPU contention | Host admission, bounded work, pause on denial, release leases |
| Schema or data loss | Consistent backups, versioned migrations, restore rehearsal |
| VRL integration coupling | Optional read adapter, managed copies, standalone regression tests |
| Existing filer dependencies | Inventory historical state and paths before retiring any workflow |

## Migration and rollback

No existing database or archive migration is required for the first read-only catalogue. Before any VRL schema update, take a consistent snapshot and retain the matching application version. Roll back by stopping writers and restoring the snapshot and matching code into a separate verified location before switching configuration. IRL rollback begins by stopping jobs and preserving the journal. Reverse only verified operations with conflict checks. Retain the old filer and its reports until the replacement has passed acceptance.
