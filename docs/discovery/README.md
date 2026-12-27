# IRL and VRL architecture review

Read-only discovery, 27 December 2026. This is the architecture and visual approval gate. The application, image archive, inbox and production catalogue have not been changed by this discovery.

## Review materials

- [Current-state audit](current-state.md) records evidence, measurements and limits.
- [Target architecture](architecture.md) proposes module boundaries, storage, indexing, AI and jobs.
- [Archive and ingestion](archive.md) covers physical filing, safe processing and recovery.
- [Implementation and acceptance plan](plan.md) gives the proposed sequence and approval gates.
- [Visual concepts](mockups/index.html) opens the five static Ariadne-style boards. They use synthetic illustrations and example values. Controls are illustrative.

## Recommendation

Keep IRL and VRL independent within the same Ariadne build. Reuse the existing VRL and Ariadne host services. Add an IRL catalogue and durable job runner on local storage. Let VRL optionally discover IRL assets and import a reviewed copy with provenance. Neither module requires the other. Preserve VRL's existing standalone operation.

## Discovery tools

The scripts in this directory inspect data or generate concepts. Run Python with `-B` to avoid writing bytecode. Archive inspection reads directory entries and, unless disabled, decodes up to 20 sampled images in memory. It never writes to the archive.

```powershell
py -3 -B docs/discovery/audit_archive.py '\\fileserver\home\Photos\PhotoLibrary' --no-thumbnails
py -3 -B docs/discovery/inspect_sqlite.py data/catalogue.sqlite3
py -3 -B docs/discovery/benchmark_vrl_search.py
```

The thumbnail sample requires Pillow. SQLite inspection uses an immutable read-only connection and may omit uncheckpointed WAL data. Use a consistent backup for authoritative live inspection. The benchmark uses only synthetic in-memory rows. The concept generator writes SVG and HTML files under `mockups`.

## Decision requested

Review the boundaries, local data location, date-based filing proposal and five concepts. Implementation and any archive migration require subsequent approval. The purpose and creator of the archive's empty `.codex` directory remain unknown.
