# Archive and ingestion proposal

## Physical organisation

The existing archive is browsable in Explorer and uses date-prefixed filenames. Its flat root contains nearly 26,000 images. A date hierarchy is a practical candidate for future filing, pending review of date quality.

```text
PhotoLibrary/
  YYYY/
    MM/
      image-name.jpg
  Undated/
    batch-id/
  Video/                  existing branch, unchanged
```

Use day subdirectories for exceptionally large months after measuring actual volumes. Keep categories, identities and tags in the catalogue so one image can have several descriptions without moving it. Prefer verified capture dates where reliable, then documented filename dates. Record the source and uncertainty. Unknown or conflicting dates go to review or an undated batch. Do not infer dates from file creation time without labelling that fallback.

This is a future filing scheme. Leave the current archive in place. Any restructuring needs a separate inventory, verified backup, collision plan, path mapping and rollback rehearsal. Do not touch `.codex`, `Thumbs.db` or video files. The purpose of `.codex` is unconfirmed.

## Safe ingestion

1. Discover supported inbox files while excluding processing directories and existing filer output unless explicitly selected.
2. Validate format and size, read metadata safely, and calculate the source hash. Compare exact hashes with indexed assets.
3. Generate optional suggestions and obtain the required review or rule decision.
4. Choose a destination and collision-safe name. Record the planned operation and source fingerprint.
5. Copy to local or destination staging as appropriate. Verify the copied hash, then publish without overwriting an existing file. Handle cross-volume and SMB failures explicitly.
6. Commit the catalogue location and operation record. Reopen the destination and verify its hash and indexed identity.
7. Only after both verifications, and after confirming the inbox source is unchanged, allow policy-authorised removal of that inbox copy. Prefer a reversible retention period. Never remove the archive destination.

If interrupted, reconcile the operation journal with the source, staging and destination before retrying. An existing destination with the expected hash can be adopted after verification. A different hash is a conflict. A verified copy with an uncommitted index is indexed on recovery. A committed index with an unremoved inbox copy remains a safe pending cleanup. Repeated processing must not create duplicate entries or delete files twice.

Record exact duplicates as references or review decisions. A duplicate match alone does not authorise deletion. Name collisions get a deterministic suffix or a review decision. Rollback must verify the current file before reversing an operation and must stop on conflicts.
