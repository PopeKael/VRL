# Proposed architecture

## Boundaries

```text
Ariadne Create and navigation
  |-- IRL workspace --> IRL catalogue, ingestion, review and job runner
  |-- VRL workspace --> existing VRL catalogue and approved references
  |-- studios -------> VRL picker and approved output registration

VRL discovery (optional) --> IRL read API --> selected image + provenance
                                  |              |
                                  +---- VRL managed copy

Shared Ariadne services --> configuration, HTTP, logging, host GPU admission
```

Use two modules in the same Ariadne build. IRL manages the physical archive and broad discovery. VRL manages curated production identities, versions and approvals. Each starts and works without the other. The existing standalone VRL launcher remains supported. No new separate IRL deployment, plugin framework or mandatory inference service is proposed.

Start with a small IRL package behind the existing control-plane routes. Retain the existing VRL API and bridge. Expose a narrow read-only IRL search and preview interface for VRL when IRL is available. The user selects an image and explicitly imports a managed copy into VRL. Record IRL asset ID, content hash, original location at import, timestamp and relevant source metadata. VRL approval and identity assignment remain separate. A later IRL rename or outage must not break the managed VRL copy. Re-import by hash should resolve duplicates through existing VRL rules.

The dashboard gets two adjacent shallow library entries, followed by the existing four studio cards. Keep existing lifecycle and GPU controls and move detailed information into expandable panels. The IRL and VRL each have their own navigation. The VRL discovery entry explains unavailability when IRL is absent. Verify actual viewport and avatar overlap during implementation.

## Storage

Keep the existing VRL data location and schema until a separately approved migration. Proposed new IRL data root is `D:/AriadneData/irl`, subject to local disk capacity and user approval. Configure the location rather than hard-coding it. The archive stays at `\\fileserver\home\Photos\PhotoLibrary` and the inbox at `D:/Projects/Images`.

```text
D:/AriadneData/irl/
  catalogue.sqlite3       local active database
  thumbnails/             disposable, bounded local derivative cache
  staging/                temporary processing files
  logs/                   operational logs
  backups/                consistent snapshots and manifests
```

Avoid SQLite on SMB. Store named root IDs and root-relative paths, with machine-local mappings outside portable metadata. Allow offline roots without losing records. Resolve paths within configured roots, reject traversal and reparse escapes, and handle Windows case-insensitive collisions. Keep cache and infrastructure outside the physical archive and inbox. If temporary inbox folders are needed, reserve a clearly named excluded subdirectory and document it.

## Catalogue and search

Use separate local SQLite databases. Keep VRL's current asset/reference/version/event model and migrate only when needed after a backup. For IRL, propose the following logical tables.

| Table | Purpose |
| --- | --- |
| roots | Stable ID, label and configured location mapping |
| assets | Stable UUID, hash, size, dimensions, format, dates and confidence |
| locations | Asset ID, root ID, relative path, observed size and modification time |
| metadata | Extracted source metadata and editable descriptive fields with provenance |
| categories, tags, asset_tags | Hierarchical categories and many-to-many tags |
| suggestions | Model or rule version, candidate values, confidence and review decision |
| jobs, job_items | Durable request, checkpoint, per-item state, retries and cancellation |
| operations, events | Planned and completed actions, verification evidence and audit trail |

Use a unique root/path key, hash index for exact duplicates, indexes on category, status, date and job state, and FTS5 for titles, descriptions and tags. FTS5 worked in the inspected Python runtime with SQLite 3.42.0. Verify the packaged runtime as well. Maintain search entries transactionally. Multiple locations may share content. A changed file needs reconciliation and must not silently inherit approval. Use stable sorted keyset pagination and bounded page sizes. Cache thumbnails by content hash, orientation and size; load progressively and evict by budget. Reconcile incrementally using size and modification time as hints, with hash verification where required.

Use local WAL for normal concurrent reads and a controlled writer, with busy handling and short transactions. Back up using SQLite's backup API or a quiesced consistent snapshot. Run integrity and foreign-key checks on backups and test restore into a separate directory. Include root mappings, schema version and a manifest. Keep at least one copy off the active disk. Never copy only the main DB file while a WAL may contain committed data.

## Local intelligence and jobs

Manual mode works with no GPU or model. Assisted mode generates recommendations into a review queue. Autonomous mode is limited to explicitly selected batches and versioned rules, with uncertain cases sent to review. Begin with suggestions only. Confidence from a vision model is uncalibrated until tested against human decisions.

Reuse the existing local Ollama capability and host-admitted inference path after verifying model availability. The old filer provides useful prompts and metadata ideas. It does not provide a durable queue. Never call Ollama directly from a background worker around the host's residency controls. Admit a single bounded inference at a time, release leases on completion or cancellation, and pause when production owns resources or the host denies admission. If the host is unavailable, keep browsing and manual review available. Any change to host admission policy needs a narrow review and tests.

Category, object and environment descriptions may be suggested. Named character identity requires trusted context and human confirmation. Facial recognition is outside scope. Exact SHA-256 matches are distinct from visual similarity. Defer perceptual similarity and embeddings until separately approved and evaluated.

Persist jobs and item transitions before side effects. Support batches of 100, 500 or more with bounded queues, progress, pause/cancel, retry and restart recovery. Cancellation occurs at safe item boundaries. Record rules, model version, reviewer and before/after values. Reversal uses audited inverse operations with conflict checks. Never overwrite a changed file during rollback.

## Interface contract

Propose versioned IRL endpoints for search, asset detail, thumbnail, suggestions, review decisions and job status. Keep mutating ingestion and job operations separate from the read-only discovery interface. Restrict local routes to configured roots and existing Ariadne access controls. Document request/response schemas, pagination, errors and offline behaviour before exposing integration. The existing VRL API remains the owner of production approvals and reference relationships.
