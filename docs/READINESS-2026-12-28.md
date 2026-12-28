# IRL and VRL readiness

## Live acceptance batch

The completed 12-image classification job was approved using its saved
suggestions. No additional inference was requested. A SQLite backup passed
integrity checking before filing. All 12 originals were copied to KStore,
verified with SHA-256, indexed, and linked to their reviewed catalogue metadata.
Verified recovery copies were retained locally before the 12 inbox copies
were removed. No existing archive files were moved or deleted.

The independent verification re-read all 12 destinations and recovery copies,
confirmed the inbox paths were absent, and checked the operation and catalogue
records. SQLite integrity was `ok`. The verification took 10.61 seconds;
the metadata-link verification took 8.80 seconds. The filing command took
approximately 33 seconds of observed wall time.

The local acceptance manifest and per-file results are in
`.work/irl-readiness-plan.json` and `.work/irl-readiness-plan.results.jsonl`.
They contain private filenames and are excluded from Git. The pre-filing backup
is `D:/AriadneData/irl/before-readiness-20261228-143901.sqlite3`.

## Policy and provenance

The original PowerShell filer uses the earliest valid EXIF date, falling back
to Windows creation time, ASCII lowercase hyphenated names capped at 70
characters, the original lowercase extension, and numbered collisions from
2. The new policy prefers the indexed capture date, then a valid dated filename,
then creation time marked inferred. Meaningful existing titles are retained.
Archive destinations use category or asset type followed by year. Override
the folder mapping in `filing-policy.json` in the IRL data directory using
`types` and `subjects` objects. Existing files are never overwritten.

Source metadata extraction is bounded. EXIF, IPTC, XMP, generation fields and
nearby JSON/XMP/TXT companions can be inspected. A detected C2PA marker is
reported without claiming signature verification. Unknown origin remains
unknown. Image bytes and embedded metadata are not rewritten.

## Archive proposal

The incremental directory inspection took part in an 8.80-second combined
proposal and inspection command. It found 25,975 unchanged indexed paths and
zero changes. This was a directory-facts comparison, not a fresh hash of
every archive image. The proposal CSV at
`.work/archive-reorganisation-proposal.csv` contains 9 catalogue-based
candidate routes and 25,966 entries requiring classification or verification.
No reorganisation was executed. Candidate routes need live destination and
hash checks before any separately approved move.

Use `scripts/irl_reconcile.py inspect` for a read-only change plan. New and
modified files are hashed only after the directory pass, with a default limit
of 200. A failed share scan aborts the plan. `apply` with
`--confirm-catalogue-only` rechecks files and changes catalogue records only.
Missing files become exceptions and are never deleted. Identical size and
timestamp changes require a separate explicit content verification.

## Recovery and rollback

Run `scripts/irl_restore_inbox.py --data D:/AriadneData/irl --operation <id>`
to verify and preview one restore. Add `--confirm-operation <id>` to restore
the verified recovery copy without overwriting an existing file. The archive
and recovery copies remain intact. Operation IDs are in the results file.
For a catalogue-wide rollback, stop writers and restore the backup into a
separate data directory first. Reconcile subsequent changes before switching
the configured data directory. Do not overwrite a live SQLite database.

## Operation and activation

Bulk analysis can select an inbox or archive scope and a maximum count.
Existing suggestions and reviewed records are skipped. Jobs checkpoint each
item and pause on interruption. Analysis-only results remain available for
later review. Unattended filing requires explicit `allow_unattended`,
`allow_archive_writes` and `allow_inbox_cleanup` configuration, an explicit
job, a category allowlist and a confidence threshold. It remains disabled
pending human acceptance. Confidence is a heuristic.

VRL accepts `--storage`, `managed_storage` in its configuration, or
`ARIADNE_VRL_STORAGE` for managed blobs. Existing libraries require verified
copies at the new location before switching. The catalogue and thumbnails
remain in the independently configured data directory.

Restart the Ariadne control plane normally to activate Python changes.
Restart a running standalone VRL service to activate its storage setting.
The live batch used the guarded local filing tools. Browser approval and
filing were verified with synthetic data. Native avatar transitions for the
live filing were not observed. The shared operation adapter remains in use.

Manual filing and cleanup are enabled in the local configuration. Unattended
filing remains disabled. The previous configuration is retained alongside
`config.json`. The running core needs a normal restart to load the new API and
worker code. No production restart was performed.

## Agent and programmatic access

The HTTP API remains under `/irl/api/v1/`. Read `summary`, `taxonomy`,
`exceptions`, `assets/<id>` and `assets/<id>/filing-plan`. Post JSON to
`approve` with an ID list, or to `jobs` with a kind, selected IDs or a root
and optional batch size. File and cleanup are separate jobs. The write routes
require the existing trusted-origin checks. `acknowledge` stores a durable
operation revision, and historical job errors remain available in job details.

For optional read-only MCP access, install the `mcp` project extra and run
`python -B scripts/library_mcp.py --library irl --origin http://127.0.0.1:8765`.
For standalone VRL use `--library vrl --origin http://127.0.0.1:18791`.
The server exposes catalogue search, asset details and operation snapshots.
IRL also exposes the summary and filing plan. It does not start the libraries,
load models or perform writes. Future skills should use the documented HTTP
contracts and retain explicit approval for physical actions.
