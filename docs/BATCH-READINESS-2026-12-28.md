# IRL batch readiness

## Findings

The live archive contains 25,976 catalogue records. The Inbox contains 879
active records and 13 cleaned, filed records. No archive scan, classification
batch, filing or rename was initiated for this pass.

The old UI waited for info and taxonomy before requesting the first gallery.
It also allowed image loading and navigation to compete with initialization.
The exact cause of the operator's original stall was not captured. Live
catalogue API responses were 17–32 ms in the sampled requests. Eight live
thumbnails took 503 ms on the first measured pass and 21 ms on the second.
Cold source access and decoding remain variable.

The new page starts the default archive query early, independently of host
status and taxonomy. It retains cancellation protection, displays loading,
empty and error states, and keeps cached thumbnails. New JPEG thumbnails use
reduced-resolution decoding before orientation and resizing. No cache purge
or archive rescan is required.

## Browser measurements

Read-only native-handler snapshots of the real catalogue and source roots
used separate local origins and initially empty thumbnail caches. Navigation
to the first loaded gallery thumbnail was measured from the browser's
navigation start. The operating system and SMB caches were not flushed.

| UI | Cold | Warm |
| --- | ---: | ---: |
| Previous UI | 411 ms | 81 ms |
| Refined UI with JPEG change | 522 ms | 75 ms |

These are single samples. Earlier refined runs before the JPEG change
measured 133 and 838 ms cold. Cold access did not consistently improve.
An alternating eight-image read-only decoding comparison measured 900 ms
total with the previous decoder and 830 ms with the new decoder. Medians
were 59.7 and 38.3 ms. Source caching and SMB latency affect these results.

## Selection

Select all on page selects the eligible displayed cards only. The count
updates as individual cards are deselected. Changing page, search or filters
clears the selection. The assisted action shows the number eligible for
analysis and submits only those selected eligible IDs. No all-results
selection is submitted.

## Job and GPU evidence

Job `a2af2ea9-87fd-4115-95ea-651ffe122459` was created and system-paused
at 06:53 UTC on 28 December. Its four IDs all occur in completed 12-image
job `afb27b6a-2f44-405b-848a-abcc031558c2` and now have suggestions and
filed records. It is superseded. The new interface retains its history and
does not recommend resuming it. Browser navigation does not cancel durable
jobs. The old job request did not record navigation or a full model
configuration, so the historical trigger cannot be established from it.

Current individual enrichment and batch classification use the same
classifier, model setting and 4096 context through Rust admission. The old
error records a missing verified profile and a resident allocation/context
mismatch. The current profile matches digest 5ced39dfa4ba, Ollama 0.40.25,
context 4096 and parallelism 1, with 5,388,778,863 model bytes on GPU.
The later successful individual and batch jobs show admission worked then.
A warm exact GPU allocation can also satisfy the host's live verification.
The old record does not establish exactly when its mismatched resident
allocation was loaded. No calibration or inference was launched in this pass.

If a new job is system-paused, inspect its reason in Bulk jobs. Use Model Lab
to inspect the matching profile and explicitly calibrate only if the host
requires it. Resume from the checkpoint after resolving the cause.
Manual pauses, restart interruptions, resource pauses and failures have
distinct labels. Superseded historical jobs remain in the record.

## Catalogue and counters

The live search for Nutritional Supplement Container returned the approved
archive record. Its physical path still ends in 2026-12-28-food-can.jpg,
and its original filename is retained through the filing link. The
automated test reopens the catalogue and checks title and FTS search.
No physical rename is performed.

Counters use one SQLite snapshot. Archive-verified and awaiting-cleanup
counts account for the stage between verified indexing and source cleanup.
The interface refreshes when filing or cleanup activity changes. Existing
filing verification and recovery procedures remain in force.

## Activation

Restart the Ariadne control plane normally to load the updated code.
Unattended processing stays disabled. Select Inbox, optionally filter to
Awaiting analysis, choose Select all on page, and use Analyse selected.
No explicit calibration is currently indicated by the stored profile.
The host still makes the admission decision for each new workload.
