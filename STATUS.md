# IRL and VRL implementation status

## Cold-start gallery recovery · 2027-01-02

- A real cold start exposed an 80-second first snapshot build. Concurrent
  requests received a retry response while it ran. The previous live check
  had used an already-warm snapshot.
- Persist the disposable gallery snapshot beside the catalogue and load it
  immediately after restart. Refresh it in the background and retain the
  last good copy. Cache writes are atomic and limited to once per five minutes.
- Prepared the cache from a read-only catalogue connection and started the
  canonical host. The internal browser showed 42 cards, oldest-first sorting,
  page 43–84, and the Resume confirmation. Cancelled the confirmation so the
  job remains paused. No external browser or GitHub checkpoint was used.

## Historical gallery recovery · 2027-01-02

- Removed the 30-second SQL interruption and global gallery admission gate
  that caused repeated 503 responses. Historical browsing now uses a
  read-optimised in-memory snapshot, refreshed in the background.
- Resume no longer depends on directory-facts indexing. The inventory worker
  excludes paused job queues as well as active queues.
- Installed the correction in Ariadne and gracefully restarted the idle
  core. The live internal browser showed 42 cards, oldest-first navigation
  to 43–84, and an enabled Resume control. No job was resumed.
- Backups are in `.work/gallery-recovery-backup-20270102-153524`.
  No GitHub checkpoint was made.

## Gallery contention handling · 2027-01-02

- Replaced seven sequential catalogue requests with one 42-record read.
  Cards are painted in rows of six, yielding between rows.
- The browser lets an active read finish and coalesces navigation to the
  latest request. Failed refreshes retain the previous gallery and retry
  with increasing delays. Historical job changes schedule a throttled refresh.
- The API admits one quick gallery read at a time and returns a retryable
  busy response for competing reads. SQLite gallery queries have a busy
  timeout and a progress deadline. Storage I/O can still delay interruption.
- Synced the four changed runtime files to the Ariadne control plane.
  Backups are in `.work/gallery-backup-20270102-152357`. The running
  Python host must load the changes on its next start. No host restart or
  processing job was initiated.
- All 117 Python and 38 JavaScript tests passed. Tests cover coalescing,
  delayed retry, preserved cards, and API admission. Live acceptance during
  historical processing remains outstanding. Hold the GitHub checkpoint.

## Progressive gallery and review navigation · 2027-01-02

- Staged the Photo Vault changes in VRL and the Ariadne control plane for
  operator acceptance. No GitHub checkpoint has been made for this work.
- The gallery uses 42 slots, six columns at desktop widths of at least
  1200 px, and ordered six-record requests. Placeholders render immediately.
  Completed cards remain visible if a later batch fails. Thumbnails retain
  browser lazy loading after the first eight.
- Recommendations now have a navigation button, an acceptance control beside
  the recommendations, and a return control. Accepting all returns focus to
  the review heading after the save succeeds.
- Regression tests passed. An internal-browser test used a read-only copy of
  the real catalogue, simulated indexing on the copy, and synthetic thumbnails.
  It verified 42 cards in six columns, Next, sorting and selection. One run
  measured placeholders at 107 ms, first visible record and thumbnail at
  560 ms, and all metadata at 689 ms. All thumbnails settled at 14.1 seconds
  after scrolling through the page. These are preview timings.
- A second preview initialized the serving catalogue on its first request
  while the copy was being indexed. Placeholders appeared at 111 ms, the first
  record was inserted at 165 ms, the first synthetic thumbnail loaded at
  180 ms, and all metadata completed at 363 ms. The first visible record
  was observed at 375 ms. Catalogue initialization took 9.48 ms.
- The slowest recorded asset request in that run took 741.6 ms, including a
  578.13 ms SQLite connection stage with 0 ms reported thread CPU time.
  This shows a wait in the connection stage in the preview. It does not
  establish the cause of the earlier production stalls.
- Previous production logs recorded 47–153 second page stages. The snapshot
  tests did not reproduce that stall. Its exact live cause remains unproven.
  New request IDs and thread CPU timings distinguish SQL execution, fetching
  and elapsed waiting in the next live run.
- For operator acceptance, open the Historical Archive with `&perf=1` and
  inspect Library activity → Page load timings. Check Next, sort, selection,
  review navigation and actual thumbnails during ordinary background work.
  Keep Knowledge Vault ingestion running. Hold the GitHub checkpoint until
  acceptance. The installed core loads the Python changes at its next start.

## Historical gallery loading · 2027-01-02

- Historical browsing now reads a bounded catalogue page without waiting for
  an exact count or root discovery. Pagination reports whether more rows exist.
- Root verification starts after the gallery renders. Its progress is polled
  separately, and routine refreshes are spaced fifteen minutes apart.
- Focused historical Python and JavaScript tests passed. The installed core
  was gracefully restarted to load the backend changes. The live internal
  browser displayed photo previews and loaded the next page. The historical
  job remained paused at 18,591 of 25,963 during verification.
- Rollback requires reverting the gallery changes in both repositories and
  restarting the core to reload the previous Python code.

## Historical refresh recovery · 2027-01-01

- Historical job status is recovered independently of archive discovery, so a
  slow scan cannot disable Stop after a page refresh. Existing hosts can recover
  active jobs from library activity while newer hosts use the checkpoint endpoint.
- Verified the live Ariadne page reconnected to the advancing job with Stop
  enabled. An isolated browser fixture verified refresh, stop at a transaction
  boundary and resume from the saved checkpoint. The production job was not stopped.
- The Python checkpoint endpoint becomes available on the next normal core
  restart. The installed JavaScript supports the currently running core already.

## Historical filename collisions · 2027-01-01

- Individual recovery routes occupied filenames into a dated subfolder,
  with a hash subfolder if needed. Full historical processing retains its
  existing conflict hold. Tests use disposable files.

## Historical review guidance · 2027-01-01

- Corrected missing-category and description guidance, saved recommendation
  acceptance after empty legacy reviews, and destination timestamp recording.
- Verified the isolated browser workflow through filing and next-image navigation.
  Production processing remains paused. See the historical archive guide.

## Historical review recovery · 2027-01-01

- Assisted Review offers **Recover and file** for saved, approved historical
  failures and exceptions. The existing verified move path reconciles the paused
  full-job checkpoint after filing and preserves the original error in audit.
- Renamed the bulk action **Recover selected images**. Focused historical tests
  passed in VRL and Ariadne, with JavaScript checks for confirmation and wording.
- Historical processing remains paused. Live browser acceptance of the new action
  has not been performed. See [Historical Archive](docs/IRL-HISTORICAL-ARCHIVE.md).

## Historical Archive · 2026-12-30

- Root-only historical discovery, independently authorised processing, persistent
  exceptions and verified moves are implemented. Full processing requires
  explicit acceptance of a controlled subset and a separate start.
- The read-only baseline found 25,963 root images. Three reviewed temporary
  copies filed successfully. Three admitted vision samples were held for review.
  Production archive files remain unchanged.
- See [Historical Archive](docs/IRL-HISTORICAL-ARCHIVE.md) for evidence,
  recovery and activation instructions. Production acceptance remains pending.

## Development checkpoint · 2026-12-30

- Persistent transfer notification dismissal and refresh are implemented.
- VRL passed 89 Python and 23 JavaScript tests. Focused Ariadne checks ran
  24 Python tests with one standalone-module skip and passed six JavaScript
  tests. The full Ariadne suite was not rerun.
- See [transfer notifications](docs/TRANSFER-NOTIFICATIONS.md) for verification,
  the prior regression limitations and rollback. Existing production data was
  not modified by the tests.

## Character references and operator corrections · 2026-12-29

- Structured character profiles, configurable templates and 15 illustrated slots
  are available. The compact character gallery shows approved masters and counts.
- IRL pagination, human-readable lifecycle and provenance presentation,
  metadata-only enrichment and transfer confirmation are implemented. The
  pending-batch recovery and validation workflow remains operator-controlled.
- VRL metadata saves now pass PATCH through Ariadne's HTTPS gateway. Drafts are
  retained on failure and request diagnostics are correlated across services.
- See the [development record](docs/DEVELOPMENT-CHARACTER-REFERENCE-2026-12-29.md)
  and [save diagnostics](docs/VRL-SAVE-HTTP.md). Unattended processing remains disabled.

## Pending Inbox filing · 2026-12-29

- The Inbox recovers pending saved analysis and prepares filing destinations
  automatically. See [pending Inbox filing](docs/IRL-PENDING-BATCH-2026-12-29.md).

## Batch preview recovery · 2026-12-29

Slow filing previews now use short polling requests with progress and retry.
See [the investigation and rollback](docs/IRL-BATCH-PREVIEW-2026-12-29.md).

## Assisted production acceptance · 2026-12-29

- Live operator acceptance on the integrated Ariadne deployment: 12/12 and 160/160 filed in full; 80/80 analysed, 78 eligible filed initially and the two held validation cases subsequently resolved and filed.
- Final four-page batch: 160/160 analysed in 19:55, 160 validated, zero destination failures/exclusions, 160 filed and indexed with archive/catalogue/recovery verification and source cleanup.
- At synchronization, accepted source revisions were Ariadne `c8a5dc1` and VRL `3d99e83`; both local and remote trees matched according to the development report. VRL 66 Python + 7 JavaScript, Ariadne 12 Python and Create UI checks passed.
- Assisted IRL is operationally accepted; unattended processing remains disabled. VRL continuity workflows and semantic enrichment of the existing archive are separate milestones.
- Deferred: top pagination, prominent exception actions, select-all-matching, unattended policies and in-place archive enrichment. Intermittent cold-start timeout and the historical initiating event of an unexpected filing request are not conclusively explained.
- See the [full development retrospective and acceptance record](docs/DEVELOPMENT-RETROSPECTIVE-2026-12-29.md).

The dated entries below remain historical checkpoints, not the current release state.

## Approved filing workflow · 2026-12-28

- Approved Inbox images prepare their destination on opening and offer filing after validation. AI suggestions remain optional and collapsed.
- Deferred observation: the operator loaded Browse archive directly after waiting approximately two and a half minutes for Ariadne startup indicators to settle. A wider readiness dependency is unconfirmed and remains for separate investigation.

## Production operational acceptance · 2026-12-28

- Three full-host cold starts rendered the production archive directly.
  Two controlled assets completed analysis, review, preview and guarded filing.
- The original intermittent cold-start failure remains unexplained. Keep the
  new request diagnostics available if it recurs. No GitHub push was made.
- See [operational acceptance](docs/IRL-OPERATIONAL-ACCEPTANCE-2026-12-28.md)
  for measurements, integrity checks, evidence and remaining limitations.

## Cold start and contextual selection · 2026-12-28

- Established catalogues avoid startup writes when the schema and defaults are
  already present. Gallery requests share cancellation and retry transient
  startup failures once without increasing the timeout.
- Selection exposes analysis, review and filing preview actions for their
  eligible subsets. Live checks covered the portrait, mixed selection,
  select-all, deselection, filtering, pagination and return from review.
- 56 Python tests and 3 JavaScript tests passed. No live inference or filing
  was initiated. See [cold-start verification](docs/COLD-START-SELECTION-2026-12-28.md)
  for timings, the full-host cold-start limitation and rollback.

## Production acceptance corrections · 2026-12-28

- Inbox selection, assisted analysis, progress and review links are available
  directly in the compact gallery interface.
- Production verification completed one image and submitted, paused and
  cancelled a 40-item batch. No filing was requested.
- See [production acceptance](docs/PRODUCTION-ACCEPTANCE-2026-12-28.md) for
  timing samples, limitations and rollback.

## Batch readiness · 2026-12-28

- Refined initial archive loading, page-scoped selection, job recovery labels
  and filing counters. Added reduced-resolution JPEG thumbnail decoding.
- The historical paused four-image job is superseded by the completed
  12-image batch. The current host has a matching vision residency profile.
- No live classification, calibration, filing or archive rename was initiated.
  Unattended processing remains disabled.
- See [batch readiness](docs/BATCH-READINESS-2026-12-28.md) for measurements,
  limits and restart instructions.

## Semantic review · 2026-12-28

- Individual AI enrichment, title assessment, provenance and semantic quality
  checks are implemented. Unattended filing remains disabled.
- The live portrait was analysed once through Rust-host GPU admission. Its
  suggestions await operator review. Four filed-image corrections are proposals
  only. No source files were renamed or relocated.
- See [semantic review](docs/SEMANTIC-REVIEW-2026-12-28.md) for evidence,
  configuration, limitations and activation.

## Operational readiness · 2026-12-28

- The 12 analysed images were approved, filed to KStore and independently
  verified. Inbox copies were removed after retaining verified recovery copies.
- SQLite integrity passed. The incremental archive inspection found 25,975
  unchanged paths. No existing archive files were reorganised.
- Manual filing is configured. Unattended filing remains disabled pending
  human acceptance. The updated control plane requires a normal restart.
- See [readiness and recovery](docs/READINESS-2026-12-28.md) for measurements,
  limitations and the reorganisation proposal.

## Vision admission investigation · 2026-12-28

- The installed `qwen2.5vl:7b` digest lacked a residency profile for Ollama 0.40.25, context 4096 and parallelism 1. Free VRAM alone does not satisfy Rust admission.
- Model Lab's existing host calibration path created the exact profile. Calibration took 9.3 s. Ollama reported 5,388,778,863 model bytes fully on GPU, with approximately 6,700 MiB WDDM impact.
- The existing assisted batch resumed and saved 12 suggestions in 75.8 s with zero failures. No filing or renaming was performed. Host unload verified VRAM recovery from approximately 6,982 to 14,156 MiB.
- The IRL adapter now passes through the existing Ariadne GPU and model activity contexts. Normal classification still requires a verified profile and cannot calibrate implicitly. Activate the source change at the next normal Ariadne control-plane restart.
- Model Lab reported acknowledged avatar transitions. IRL operation states were observed live, but the native avatar was not visually inspected. The automated suite passed 31 tests.
- For an existing installation, run `integration/sync_irl.py` followed by `integration/connect_irl_gpu.py` against the Ariadne checkout and review its diff. The fresh installer includes the connection. Roll back the corresponding source commits if required.

The approved IRL is implemented in `irl/` and installed in the local Ariadne checkout. The Create dashboard links both libraries. Separate views cover archive browsing, inbox, review, jobs and VRL discovery. The existing VRL standalone path remains supported.

The live read-only directory inventory completed with 25,963 entries and zero reported errors. Content hashing continues as a checkpointed background job in `D:/AriadneData/irl`. Directory-only entries are marked unverified until their contents are inspected. Archive writes and inbox cleanup are disabled by default. No archive migration or production-reference changes were made.

See [IRL operations](docs/IRL-OPERATIONS.md) for configuration, API, backup, rollback and test commands. The isolated Ariadne handler tests use a simulated classifier. Real Rust-host GPU inference and browser visual acceptance remain to be verified after normal Ariadne activation.

## Previous VRL checkpoint

## Interface refinement

- Standalone registration supports managed copies and linked files. Inspection is read-only and exposes image facts, editable suggestions, metadata sources and duplicate detection.
- The review box supports landscape and portrait images. Extracted metadata remains separate from edited provenance.
- Origin, purpose, reference category and approval are independent. Schema version 2 migrates version 1 catalogue records without modifying source images.
- Ariadne Create has a full-width library entry above four compact studio cards. Existing runtime controls remain in place, with details and media paths expandable.
- The Ariadne changes are committed locally as `bb4fdc9` on the existing `main` branch. No Ariadne push was made.

## Verification on 2026-12-27

| Check | Result |
| --- | --- |
| VRL automated suite | 10 tests passed, including isolated launch, duplicate detection, source protection, EXIF, IPTC, XMP, generation metadata and migration |
| Real local photograph | Passed inspection, linked registration, approval, adapter retrieval and CPU-simulated candidate registration in a temporary catalogue. Original SHA-256 unchanged |
| Ariadne HTTP handler | Passed isolated Create, workspace, inspection, registration and approved-image adapter checks using the actual control-plane handler |
| Ariadne UI tests | Node Create test and 3 workspace-shell tests passed |
| Syntax | Python compilation and JavaScript syntax checks passed |
| Desktop layout | Browser measured 1920 × 1080 and document height 1080 with all five capabilities visible |
| Standalone browser | Inspection, editable prefill and bounded landscape and portrait previews verified using isolated synthetic fixtures |

Screenshots use an isolated preview. The dashboard uses simulated runtime status and the registration screenshot uses a synthetic landscape. [Create](docs/screenshots/dashboard.jpg) · [Registration](docs/screenshots/registration.jpg)

## Activation and limitations

- The existing live standalone service is still running the previous code. Automatic approval review rejected the proposed live service restart and production catalogue migration because human review was requested. The updated UI displays a restart notice if it detects that older service. After review, obtain approval, back up the catalogue and restart VRL using the documented launcher.
- The Ariadne Rust host remains stopped. Restart it through the normal procedure after review to activate the local integration. A real GPU render and live Rust-host acceptance remain unverified.
- No test assets were added to the production catalogue. Preview fixtures and catalogue are under the ignored `.work` directory.
- The standalone browser preview on port 18798 uses the isolated catalogue for testing. It is separate from the production service on port 18791.
- Metadata support is bounded and depends on what Pillow exposes. Arbitrary vendor sidecars are retained only when recognised as JSON, XMP or TXT. Search scans metadata in memory.
- VRL is a trusted-loopback, single-user service. Video files and automated classification remain outside Phase 1.

## Library operations refinement · 2026-12-28

- Inbox entry queues incremental discovery while displaying indexed images.
  Shared operation snapshots drive feedback and the Ariadne avatar adapter.
- Standalone VRL uses the same operation interface and a local thumbnail cache.
- A disposable catalogue discovered 887 real inbox images in 0.22–0.23 s.
  Controlled cancellation, failure, worker restart and resumption passed.
- Real classification was paused by Rust admission because the configured
  vision model lacks a matching verified GPU residency profile.
- Rust IPC accepted working, waiting, success, warning, error and idle events.
  The native avatar window was unavailable for visual inspection.
- The running production control plane was left untouched. A normal restart
  is required to activate the installed source changes.

## Operational acceptance corrections · 2026-12-28

The Inbox separates active records from filed history and recommends the next
persisted workflow step. Approved images have explicit destination and filing
actions. Source inspection reconciles technical fields without replacing
approved descriptions. The native UI was checked against a temporary live
catalogue snapshot and real read-only sources. The specified live portrait
was inspected without filing it. See
[the acceptance report](docs/OPERATIONAL-ACCEPTANCE-2026-12-28.md) for limits
and restart instructions. Unattended processing remains disabled.
