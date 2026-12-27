# Current-state audit

## Scope and evidence

Discovery on 27 December 2026 inspected the VRL checkout at `D:/Projects/VRL`, Ariadne at `D:/Projects/Ariadne`, the filer at `D:/Projects/Images`, and the accessible archive at `\\fileserver\home\Photos\PhotoLibrary`. Files were read in place. No source images, production references, databases or application files were changed. New review documents and synthetic concepts are in this directory.

## Physical archive

| Observation | Result |
| --- | --- |
| Image files by recognised extension | 25,963, all at archive root |
| Formats | 24,576 JPG, 370 JPEG, 1,017 PNG |
| Image bytes | 80,019,934,446, approximately 74.5 GiB |
| Other media | 263 MP4 and 1 MP3 in the video branch |
| Other file | Root `Thumbs.db`, 37,034,496 bytes |
| Naming | All observed image names matched a date-prefix pattern |
| Date groups | 277 distinct year-month prefixes, largest 2013-02 with 1,012 files |
| Enumeration | 3.186 s and 2.943 s in two passes, no reported errors |

Counts describe the accessible extension-based inventory, excluding internal directories and reparse points. They do not establish file validity, unique content or accurate dates. The estimate of 27,000–28,000 may include other material or a different snapshot. A full content hash was not run.

The root is a large flat image collection. Explorer remains usable independently of any catalogue. `Thumbs.db` has an OLE compound-file signature consistent with a Windows thumbnail cache. Its contents were not examined. Preserve it during discovery.

### `.codex`

The directory exists and recursive read-only enumeration found zero entries. Its observed creation and modification time was 30 September 2026. No dependency was established from the inspected filer and Ariadne sources. Its creator and purpose remain unconfirmed. Leave it untouched. Do not use it for new application data.

### Browse measurements

Twenty reservoir-sampled images were decoded and reduced in memory using Pillow. Times ranged from 114 ms to 2,189 ms, with a median near 345 ms and a nearest-rank 95th percentile near 743 ms. One image triggered Pillow's large-image warning at roughly 109 megapixels. No thumbnails were written. These are single-machine sample timings over SMB, with uncontrolled cache state. They do not measure browser rendering or establish worst-case latency.

## Existing VRL

`vrl/library.py` implements asset inspection, linked and managed registration, SHA-256 duplicate detection, references, versions, master selection, approval and event snapshots. `vrl/server.py` exposes the loopback web UI and versioned API. The standalone launchers and `integration/` scripts support independent operation and Ariadne integration.

The checked-in schema supports version 2. The inspected `data/catalogue.sqlite3` was version 1, 45,056 bytes, with zero assets, references, versions and events. The running service observed during discovery was an older version. No migration or restart was performed. Local configuration points to a different photo root, not the IRL archive.

The current asset list reads all rows and reference memberships, filters in Python and then slices the result. The schema has primary/unique indexes, including unique SHA-256, but no FTS or general filter indexes. Thumbnails read and hash the source and resize on demand. That is appropriate for a small curated collection and unsuitable for rendering a large archive repeatedly.

`benchmark_vrl_search.py` exercised the actual list method against 25,963 synthetic in-memory rows. Two five-run measurements had medians of approximately 226 ms and 195 ms. There were no reference memberships, network reads or real assets. This does not establish real IRL performance. Preserve VRL behaviour and improve its indexing separately if its scale warrants it. The inspected Python runtime supports FTS5 with SQLite 3.42.0. A read-only integrity check of the inspected VRL database returned `ok`, with no foreign-key violations.

The Ariadne Create page has a VRL entry above four studio cards. `control-plane/vrl_bridge.py` can start the existing VRL service on demand, and `vrl-picker.js` integrates the studio picker. `create.html`, `create.js` and `workspace.css` contain the existing dashboard design and controls. Preserve the service lifecycle, health indicators, GPU safeguards and sequence/Workshop access.

## Existing filer and metadata

`D:/Projects/Images/Invoke-SafeImageFiler.ps1` uses Ollama `qwen2.5vl:7b` at the legacy loopback endpoint `127.0.0.1:11434`. It resizes images in memory, requests a description, short name and broad category, and uses confidence thresholds with retry. The script records SHA-256 state and CSV rollback reports. Its apply mode moves files into `Done` or `Undecided`. Dry runs can still write reports and model setup can pull a model. Do not run it against the archive as an inspection tool.

The state file contains 25,424 records, 24,509 filed and 915 undecided. The rollback CSV has 31,229 rows, including 29,931 filed, 1,162 undecided and 136 unreadable. These historical counts are not a count of unique current files. Reports retain old paths; the historical `X:` mapping to the current share was not verified.

`Move-DoneToClean.ps1` copies, checks size and can delete the source. That verification is insufficient for the proposed ingestion contract. `Invoke-PhotoDateRecovery.ps1` uses a cropped printed date and model suggestions. Treat these as uncertain hints. Existing `Done`, `Undecided`, `No Date`, `Test` and reports mean the inbox root is not currently a clean landing zone. Reuse useful parsing and review ideas, not destructive defaults.

No dedicated IRL catalogue was found in the inspected filer tree. The local Ariadne SQLite databases inspected were news-related, not a photo index. The search was scoped to relevant project locations and was not a machine-wide inventory.

## Local inference and resource management

Ollama manifests under `F:/AI/Models/Ollama` include `qwen2.5vl:7b`. A manifest does not prove the weights can load. Read-only requests to the configured current endpoint `127.0.0.1:11434` were refused at inspection time. No model was loaded or called. GPU hardware and available VRAM were not independently verified.

`control-plane/ollama_runtime.py` provides host-admitted inference leases, renewal and release. The Rust host's `host/src/ollama_supervisor.rs` arbitrates model residency and GPU workloads, including a 1 GiB reserve and an existing workload whitelist. Do not bypass it with direct inference requests or assume an `irl` workload is already accepted. `image_jobs.py` provides cancellation and archived results for generation jobs, but its active state is in memory. It is not a durable resumable per-image filing queue.

## Risks and limits

Network availability, changed files, case-insensitive paths, date ambiguity and name collisions matter. Existing filer paths and rollback records are not proof of safe migration. The archive has not been hashed or decoded exhaustively. The existing VRL database and old service are different versions, so code capability and live behaviour must be verified separately before activation.
