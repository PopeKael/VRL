# IRL production acceptance corrections

## Scope and findings

The Inbox had placed Analyse selected inside a collapsed action group.
Navigating to Assisted review opened a different queue without the page
selection. Discovery only inventories files. The production catalogue contained
879 unverified Inbox records and no recent classification job for that group.
The existing Rust-supervised classifier and manual filing gates were retained.

The gallery now starts the default Inbox query during document parsing, keeps
the previous gallery during refresh, and reports errors with a retry. The
activity and workflow details sit beside the heading in a collapsed panel.
Selection is visible on each thumbnail, with Analyse selected beside the
selection controls. Page selections survive a trip to Assisted review and back.
The progress panel uses the existing operation events and job state, links to
persisted suggestions, and supports pause, resume, cancel and dismissal.

## Production measurements

Open the activity panel and expand Page load timings for navigation, resource,
catalogue, rendering and first-visible-thumbnail timings. Add `perf=1` to the
page URL for console events. Measurements are from the internal browser over
the production HTTPS origin.

| Sample | First visible thumbnail |
| --- | --- |
| Instrumented baseline after host startup | 321 ms |
| Revised interface, production samples | 206, 165, 367, 167 ms |

The baseline resource sample started the catalogue request at 98 ms, with
155 ms time to first byte and completion at 322 ms. One revised sample
started at 61 ms, with 22 ms time to first byte and completion at 92 ms.
These are observed samples, not a controlled cold-cache benchmark. The
reported 20-second page delay did not reproduce after the host was available.
Initially the production origin timed out and the loopback core was absent.
The documented host launcher restored service. This outage cannot establish
the cause of the operator's earlier delay. Browser requests now time out and
offer a retry instead of waiting indefinitely.

## Production acceptance

- One image was explicitly submitted for assisted analysis. It completed
  in 16.73 seconds with one saved suggestion and zero errors. Its review
  opened with the original image and the saved suggestion. The source SHA-256
  matched the catalogue after the test.
- Selecting 40 eligible images queued a 40-item assisted job. It was paused
  and cancelled immediately. All 40 items remained pending. This verifies
  submission and controls, with full 40-image inference covered by the
  isolated automated test.
- Rust host logs recorded admission, verification of the existing full-GPU
  profile, lease release, and animated waiting, working and success playback.
  The host returned to idle. The model remained resident under the host's
  existing idle policy when checked.
- No filing, cleanup, renaming or autonomous classification was requested.
  The one completed suggestion remains awaiting operator review. Cancellation
  can leave technical verification in the catalogue.

## Activation and rollback

The HTML, JavaScript and CSS are served from the installed IRL package on
each request. No core restart was needed. An attempted broad shutdown was
rejected by automatic approval review because it could stop other workloads;
the interface was kept compatible with the running API instead.

Rollback by reverting the corresponding local commits in VRL and the Ariadne
checkout. Refresh the browser. No physical archive migration is involved.
