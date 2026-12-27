# Phase 1 status

## Implemented

- Standalone loopback browser application, SQLite catalogue and API v1.
- Read-only source links, managed uploads, hash deduplication, provenance, gallery filters, previews and metadata editing.
- Reference identities, categories, ordered versions, approval and master selection.
- Ariadne Create card, workspace, shared studio picker, image conditioning and approved image registration.
- Installation, API, recovery and integration documentation.

## Verification

The Windows standalone launcher and stop script passed a start/stop check on an isolated port. The standalone service was then started on port 18791 with the Rust host stopped and its API responded successfully. Double-click `start-vrl.cmd` and `stop-vrl.cmd` to manage it independently.

The unavailable-library screenshot was traced to an absent standalone service. VRL is now running on loopback port 18791. The standalone page and the running Ariadne proxy returned HTTP 200, and the built-in browser displayed the gallery and registration controls. A hidden-interpreter logging failure encountered during launch was corrected.

The bridge now supports on-demand startup and a readable recovery page. Six automated tests passed, including launching and stopping an owned service. The new bridge code requires the next Ariadne core restart to activate. The currently running proxy works with the independently started service.

On 2026-12-27, five automated tests passed. They cover registration, duplicate detection, path confinement, source changes, reference versions, approvals, history, HTTP access and a simulated ComfyUI upload. Python compilation and JavaScript syntax checks passed for the staged Ariadne changes.

The built-in browser displayed the standalone gallery and asset detail controls. A separate temporary-catalogue check linked an existing local photograph, approved it, retrieved it through the Ariadne adapter, produced a CPU-simulated candidate and registered it as a reusable version. The original SHA-256 remained unchanged. No photo archive files were modified.

## Outstanding

- Live Ariadne restart, visual verification of the integrated workspace and a real GPU image-to-image render remain unverified. No generation engine was started for testing.
- The earlier Photo Archive Manager design was inspected through the Knowledge Vault. A runnable source checkout was not located, so no application code was reused.
- The catalogue supports still images only. Video generation can consume references, but video files cannot be registered.
- Search scans metadata in memory. Thumbnail generation is on demand. Large-library performance remains unmeasured.
- The local API has no user authentication and must remain on a trusted loopback interface.
- The standalone public repository was created at [PopeKael/VRL](https://github.com/PopeKael/VRL). GitHub CLI authentication works in the authorised host context.
- The Ariadne integration is committed locally as `26cf167`. Automatic approval review blocked a direct push to its shared main branch. The owner chose to keep that checkout's integration local.
