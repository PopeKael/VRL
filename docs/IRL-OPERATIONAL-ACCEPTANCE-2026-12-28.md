# IRL production acceptance — 28 December 2026

## Result and limits

Three complete Rust-host cold starts loaded Browse archive directly at the
production HTTPS origin. The complete controlled analysis, review, preview,
filing, archive verification and next-task path was exercised in the internal
browser. The earlier cold-start timeout did not reproduce in these runs.
Its historical cause remains unconfirmed.

The preserved trace for the reported 13:54:24–13:54:47 UTC window contains
host and core startup events, but no IRL request-level events. The core had
reported ready at 13:51:56 UTC. There is no captured edge or browser request
trace for the failed attempt, so the evidence cannot establish why Inbox
navigation changed its outcome. The earlier SQLite lock hypothesis is not a
confirmed explanation of this incident.

## Confirmed filing defects and changes

On the production page, Preview filing displayed a heading followed by a
timeout. Its original gallery panel had no confirmation action even when the
request succeeded. The actual destination endpoint subsequently completed in
about 0.2 seconds when checked separately. The cause of that first browser
timeout was not captured. Destination checks now show their state, errors and
proposed filename and path beside an explicit confirmation. Approval leads to
the approved image's preview step. Completed filing exposes the next task and
refreshes the active Inbox. Filed sources remain available under Awaiting
cleanup until separately approved cleanup.

Added bounded, content-free local request and filing-stage diagnostics to
`%LOCALAPPDATA%/Ariadne/irl-requests.jsonl`. The browser timing panel now
includes visible-gallery completion and controls usability. The original
request timeout was not increased for archive browsing. Filing preview has a
separate bounded wait for storage validation.

## Cold-start browser measurements

Each run used the normal host launcher and orderly Exit Ariadne command. The
only readiness probe on each new host was `/api/core/ready`. No IRL endpoint
was requested before opening the production archive directly. Browser caches
were not cleared between runs. Values are milliseconds from navigation start.

| Full host PID | Host ready | API start / end | First visible | Visible gallery complete | Controls usable |
| --- | ---: | ---: | ---: | ---: | ---: |
| 15720 | 5,063 | 98 / 128 | 243 | 237 | 320 |
| 30048 | 6,327 | 40 / 72 | 174 | 163 | 340 |
| 28396 | 6,301 | 78 / 126 | 203 | 194 | 335 |

The first corrected run also repeated Archive → Inbox → Archive twice.
Visible-gallery completion checks images within the viewport, not all 40
thumbnails. The UI's paint-opportunity markers are not compositor timings.

## Controlled workflow and integrity

Two newly generated, uniquely named test illustrations were analysed one at a
time through the real UI and Rust-host admission path. Both produced persisted
suggestions, were manually approved, previewed and explicitly filed. The
second verified the revised approval-to-preview transition. Both archive
copies appeared in the archive and disappeared from the default active Inbox.
The next-task link was verified on the filed record. No action filed the
Joyful Bangkok Christmas Group Portrait.

Read-only SQLite integrity check returned `ok`, with zero foreign-key errors.
Both source and destination SHA-256 values matched their catalogue records.
Journal state was `indexed`, with verified-stage, verified-destination,
linking and indexing events. Original test inbox sources remain in place.
Separate cleanup and its recovery-copy creation were deliberately not run.
The two controlled archive copies and sources were retained for inspection.
No unattended processing or mass reorganisation was enabled.

## Evidence and rollback

Screenshots, startup traces, request logs and `integrity.json` are in the local
`.work/irl-acceptance-evidence/` folder. These private runtime artefacts are
excluded from Git. The regression suite passed 57 Python and 3 JavaScript tests.
The installed host is running the corrected code. No further restart is needed.
Revert the corresponding local commits and perform a normal host restart to
roll back the code. Preserve the catalogue and test records.
