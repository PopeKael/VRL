# Changelog

## Unreleased

- Individual historical recovery now preserves the filename in a dated
  subfolder when the intended destination is occupied. Existing files remain
  untouched and the chosen destination is recorded in the filing audit.

- Historical Assisted Review now highlights missing filing requirements beside
  the fields, applies saved recommendations after an empty legacy review, and
  offers the next outstanding image after verified filing. Destination file
  timestamps are recorded for subsequent previews.

- Added **Recover and file** in Assisted Review for approved historical failures
  and exceptions. The action confirms and uses verified historical filing without
  resuming the full job. Renamed the bulk control to **Recover selected images**.

- Added return navigation from Ariadne-hosted VRL to the originating IRL page.
- Removed the dependency on a second refresh to hide a successfully dismissed
  transfer notification and guarded against stale responses.

- Added persistent dismissal of completed IRL-to-VRL notifications. Empty
  transfer panels are hidden and new receipts appear on refresh.

### 29 December 2026

- Added structured character profiles, configurable reference templates and a
  default 15-slot pack with reusable monochrome SVG guides. Added a compact
  master-thumbnail gallery with completion counts and conditional navigation.
- Clarified source attachment, direct import, reuse approval and separate master
  confirmation. Character and template editors use readable fields and retain
  original images, provenance and stable slot identities.
- Image review now creates or adopts the same character profile as the
  character editor. Saved identities open directly without duplicate records.
- Improved IRL pagination, lifecycle and origin presentation, metadata-only
  enrichment, transfer confirmation and pending-batch recovery feedback.
- Fixed VRL metadata and reference saves through the Ariadne HTTPS gateway.
  Added correlated diagnostics, actionable errors and browser-tab draft recovery.
- Recorded the Ariadne regression investigation and shutdown fix. The full
  isolated suite passed 114 of 130 modules, with four more passing on rerun.
  Twelve modules remain outstanding. See the [triage report](https://github.com/PopeKael/Ariadne/blob/main/docs/REGRESSION-TRIAGE-2026-12-29.md).

See the [development record](docs/DEVELOPMENT-CHARACTER-REFERENCE-2026-12-29.md)
and [save investigation](docs/VRL-SAVE-HTTP.md) for verification and limits.
