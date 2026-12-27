# Phase 1 implementation plan

## Inspection

Ariadne has a static Create page, separate Image and Video Studio workspaces, and a Python HTTP control plane. Its image jobs save PNGs with provenance sidecars. Its video form uploads source images to the existing renderer. Generation has its own GPU admission and lifecycle controls.

The earlier Photo Archive Manager design calls for a read-only index alongside Synology Photos. The available picture folders are an archive, and no runnable Photo Archive Manager checkout was identified during inspection. VRL will link to explicitly allowed originals and keep its own catalogue and managed copies separately.

## Sequence

1. Build a standalone Python service with SQLite, a versioned HTTP API and a browser gallery. Keep originals read-only and store imported bytes separately.
2. Add reference identities, ordered versions, approval, master selection, metadata, tags and provenance.
3. Add a narrow Ariadne adapter and reusable picker. Keep engine-specific conditioning in Ariadne.
4. Exercise the API and workflow with disposable fixtures, verify standalone CPU operation, and document installation and rollback.
5. Review repository state and publish only to the intended public repository when access permits.

## Boundaries

No archive moves, file rewriting, recognition, embeddings, automatic classification or production orchestration. The service binds to loopback by default. Integration activation and live generation depend on the local installation and available engines.
