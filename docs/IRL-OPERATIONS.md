# IRL implementation and operation

## Current assisted workflow — 29 December 2026

The integrated Ariadne deployment has passed operator acceptance for assisted ingestion. Select images across pages, analyse once, review saved metadata and flagged concerns, then explicitly approve and file. The final filing operation verifies archive and catalogue state, retains recovery copies and removes the incoming source under the configured cleanup safeguards. A held or failed validation must be resolved before submission; no model rerun is needed merely to address filing concerns.

The accepted batch was 160/160 analysed and filed with no destination failures or exclusions. See the [development retrospective](DEVELOPMENT-RETROSPECTIVE-2026-12-29.md) and [status](../STATUS.md) for the exact tested integration revisions and unresolved limitations. The initial checkpoint observations and benchmark entries below are historical; do not interpret their earlier pending-acceptance statements as present status. Unattended processing remains disabled; no existing-archive migration is authorised.

## Layout

`irl/` is the Image Reference Library core and browser views. It has no dependency on VRL or a model. Ariadne installs a copy under `control-plane/irl` and dispatches through `irl_bridge.py`. The existing VRL service and standalone launcher remain unchanged. The optional import adapter copies selected bytes to VRL and records the IRL ID, hash and source location. Imported assets await VRL approval.

The Create page links to both libraries. IRL has separate browse, inbox, review and job views. The VRL workspace links to discovery. Search uses local SQLite FTS5 and indexed filters, and thumbnails are generated on demand in local storage. The worker uses a process lock and durable job items. Interrupted running jobs pause on restart and require an explicit resume.

## Configuration

On Windows the default data directory is `D:/AriadneData/irl` when D: exists. Otherwise the default is `~/AriadneData/irl`. Set `ARIADNE_IRL_DATA` to override it. The module reads `config.json` in the data directory. `ARIADNE_IRL_CONFIG` can point to a UTF-8 JSON file with the following structure. Without configuration, the library has no archive roots.

```json
{
  "data": "D:/AriadneData/irl",
  "roots": {
    "archive": "\\\\fileserver\\home\\Photos\\PhotoLibrary",
    "inbox": "D:/Projects/Images"
  },
  "allow_archive_writes": false,
  "allow_inbox_cleanup": false
}
```

Archive writes and inbox cleanup are disabled by default. Enable them only for a reviewed destination and after testing recovery on disposable copies. Filing uses the configured category routes and preserves meaningful names. Date selection and fallback rules are documented in [the readiness report](READINESS-2026-12-28.md). Existing files are never overwritten. Cleanup is a separate opt-in job. It verifies the destination and index, retains a verified local recovery copy, then removes the inbox copy. Recovery copies are not automatically deleted. No operation reorganises existing archive files.

The local vision adapter uses `qwen2.5vl:7b` by default. Set `ARIADNE_IRL_MODEL` to change it. Requests require an admitted Rust-host inference lease and release it afterward. A denial pauses the job. Manual browsing and review need no GPU. Autonomous classification requires an explicit versioned category allowlist and confidence threshold. Model confidence is uncalibrated, so assisted review is the recommended initial mode. Autonomous classification does not file images.

The fast inventory reads directory facts and labels entries awaiting content verification. It does not claim dimensions or duplicate hashes for those entries. A content scan verifies image headers and hashes file bytes. Import, classification and filing also verify content on demand. The scan uses four concurrent read workers by default. Set `ARIADNE_IRL_SCAN_WORKERS` to a value from 1 to 8 to adjust network load. Stop or pause the job if the share is needed for other work. Content scans yield to foreground jobs at batch boundaries.

## Administration

```powershell
python -B scripts/irl_admin.py stats --data D:/AriadneData/irl
python -B scripts/irl_admin.py inventory --data D:/AriadneData/irl --root archive
python -B scripts/irl_admin.py scan --data D:/AriadneData/irl --root archive
python -B scripts/irl_admin.py resume --data D:/AriadneData/irl --job <job-id>
python -B scripts/irl_admin.py backup --data D:/AriadneData/irl --output D:/AriadneData/irl-backup.sqlite3
```

Use the same roots and data directory for CLI and Ariadne. The backup command uses SQLite's backup API and checks integrity. Preserve the configuration and retained recovery copies alongside backups. Restore into a separate directory, verify integrity and root mappings, stop writers, then point Ariadne to the restored copy. Never restore over a running database. Keep a backup on another disk.

For a new installation, `scripts/irl_configure.py` creates a local configuration from `--data`, `--archive` and `--inbox` arguments. It refuses to overwrite an existing configuration. Machine-specific paths belong in that local file.

## Isolated verification

```powershell
python -B -m unittest discover -s tests -v
python -B scripts/verify_irl_ariadne.py D:/Projects/Ariadne
python -B scripts/verify_ariadne.py D:/Projects/Ariadne
python -B scripts/preview_irl.py D:/Projects/Ariadne
```

The preview uses disposable synthetic images and simulated classification. It binds to `127.0.0.1:18803` and blocks production actions. The HTTP integration test exercises the installed Ariadne handler with temporary IRL and VRL databases. A separate `verify_irl_archive_sample.py` test reads three actual archive images into a disposable catalogue and checks their hashes afterward.

The December 2026 implementation checkpoint passed 23 automated tests, isolated Ariadne and standalone VRL HTTP tests, and three read-only real-image checks. The live directory inventory completed with 25,963 entries and no reported errors. Content hashing is a separate resumable job. The local review snapshot passed SQLite integrity verification. Real Rust-host inference remains unverified because the host pipe did not respond. The internal browser also timed out during visual verification.

For a retained inbox copy, restore from `retained-inbox/<operation-id>.original` to the recorded original path only after checking its hash and confirming the destination is absent. The event and operation tables record the operation and destination. Preserve the archive copy.

## Installation and rollback

The local Ariadne checkout has the integration installed. For another clean checkout at the same compatible baseline, run `python -B integration/install_irl.py D:/Projects/Ariadne --stage .work/irl-stage` to inspect the generated files. Omit `--stage` to install. Use `integration/sync_irl.py` only to update the installed IRL package and bridge after reviewing the diff. Restart Ariadne through its normal maintenance procedure to load source changes. No Rust host restart is performed by these scripts.

Rollback by stopping the control plane, preserving the IRL data and reverting the local integration commit. The existing VRL database and references are not migrated. Restore the previous source revision and restart normally. The archive remains in place.

## API

## Browse performance review, 28 December 2026

The default view sorts by image date, newest first. Dates prefer valid EXIF
capture time, then a valid leading filename date, then filesystem modification
time. The catalogue records the source of each date. Recently added sorts by
catalogue creation time. Search relevance uses FTS5 BM25 when a query is present.
Search indexes titles, descriptions, categories and tags. Initial titles are
filename stems. No semantic model is used.

The real 25,963-image catalogue was copied to a disposable local database for
measurement. No archive files or production catalogue rows were changed.
The one-time schema 2 backfill took 2.31 s on the copy. It found 50 capture
dates and 25,913 filename dates.

| Measurement | Result |
| --- | --- |
| Previous list query and count, median of 10 | 88.66 ms |
| Indexed list and count, median of 10 | 4.66 ms |
| Updated API dispatch, median of 10 | 4.88 ms |
| Cold thumbnail generation, 10 real images | 55–596 ms, median 294 ms |
| Warm local thumbnail, same images | 3–35 ms, median 7 ms |
| Initial SMB stat sample | 3–6 ms |
| Browser preview, warm gallery render / first image | 14 / 29 ms |
| City search, relevance, median of 10 | 9.07 ms |

The old query used a temporary B-tree for ordering. The new query uses
assets_browse_date. The city query returned 265 matches, all in titles, with
zero matches in descriptions, categories or tags. The sampled original
read/decode times were 96–669 ms. Cache state and sample order affect these
figures, so cold generation comparisons are not a controlled speedup claim.
The browser preview used a disposable catalogue and loopback, without the
production page shell. First-image timing starts at browse request initiation.
The inventory and scan jobs were completed during measurement, so concurrent
hashing contention remains unmeasured.

Run the read-only source benchmark with
`python -B scripts/benchmark_irl_browse.py --data D:/AriadneData/irl`.
It requires a checkpointed database without an active WAL and creates a
temporary copy. Use `?perf=1` on the browse page for browser console timings.
The metrics endpoint reports cumulative SQL, API, cache hit and generation
timings for the running process. Local thumbnails are capped at 512 MiB and
trimmed by creation age. A cold miss still needs the share and image decoding.

Before activation, back up the live catalogue with the documented SQLite
backup command. The next normal control-plane start performs the schema 2
backfill. No restart or production migration was performed during this review.
For rollback, stop the control plane and restore the pre-upgrade backup into
a separate data directory with the previous source revision.

The Ariadne-authenticated interface uses `/irl/api/v1/`. GET endpoints include `info`, `assets` with `q`, `root`, `status`, `category`, `offset` and `limit`, `assets/<id>`, `assets/<id>/thumbnail`, `assets/<id>/content`, `jobs` and `jobs/<id>`. POST endpoints include `assets/<id>/review`, `assets/<id>/undo-review`, `assets/<id>/import`, `jobs` and `jobs/<id>/{pause,resume,cancel,retry}`. Writes require a trusted origin and JSON. Job kinds are `inventory`, `scan`, `classify`, `file` and `cleanup`. Filing and cleanup require the corresponding configuration flags. Search returns `items` and `total`.

## Library activity

Entering the Inbox displays the local catalogue immediately and queues a
deduplicated inventory of the inbox. Inventory reads directory facts only.
Verification, classification, filing and cleanup remain explicit actions.
The gallery refreshes as inventory commits and displays the indexed inbox count.

GET `/irl/api/v1/operations` returns the shared operation snapshots and inbox
count. Standalone VRL exposes `/api/v1/operations`. The shared
`operation_state` package describes stages and progress without depending on
either library. Ariadne's presentation adapter maps snapshots to the existing
Rust avatar states. Active work takes precedence over terminal feedback.
Home, Vault and media activity retain their existing priority. The host observes
an already-running loopback VRL without starting it.

Jobs remain durable in the catalogue. Interrupted work is paused on restart
and requires explicit resumption. Live progress snapshots are process-local.
Warnings and failures remain visible in IRL until dismissed. The operation
adapter requires a normal Ariadne restart to activate installed source changes.

Run a read-only source check with a disposable catalogue using
`python scripts/verify_library_activity.py --inbox D:/Downloads/Images --exercise-recovery`.
Add `--real-classification D:/Downloads/Ariadne/control-plane` to request one
real classification through the existing Rust admission guard. This can be
refused when the model lacks a verified residency profile. The check does not
calibrate models or alter original images.
