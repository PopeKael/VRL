# IRL cold start and contextual selection

## Findings

The first catalogue instance always ran schema setup and `INSERT OR IGNORE`
for taxonomy defaults. Even when the defaults existed, the insert needed a
SQLite write lock. The HTTP adapter holds its instance lock during setup, so
other requests also waited. The browser's existing 12-second request deadline
could expire during that wait. A controlled writer on a disposable backup of
the production catalogue reproduced the wait at the taxonomy insert. The
original operator incident did not reproduce on the first live cold launch,
so the identity of any writer during that incident remains unconfirmed.

Established version-2 catalogues now check schema objects, defaults and the
details index using reads and skip setup writes when ready. Missing objects
and defaults still take the setup path. The initial browser request now shares
the cancellation controller with the gallery. Transient network, timeout and
503 failures get one retry with a visible starting message. The timeout was
not increased.

## Measurements

| Check | Observed result |
| --- | --- |
| Full host cold launch before correction | Direct archive entry succeeded, first visible thumbnail about 1,800 ms. Bootstrap 1,616 ms, API completed at 1,758 ms. The reported timeout did not occur. |
| Disposable production catalogue backup, writer held for 3 seconds | Before correction, open and browse took about 3,066 ms. After correction, about 6 ms while the writer remained held. |
| Fresh core after correction, direct archive entry without an Inbox request | Bootstrap 53 ms, API started 53 ms and completed 80 ms, JSON parsed 185 ms, gallery inserted 188 ms, first thumbnail 215 ms, first visible thumbnail 228 ms. |
| Live core diagnostics | Catalogue initialization 2.48 ms. Across 12 browse requests, mean count 0.98 ms, page 1.10 ms, combined SQL 2.09 ms. |

The corrected test restarted the Python core under the existing Rust host.
It did not restart the entire Rust host after deployment. Browser caches and
host startup conditions differ between samples, so the two browser times are
observations rather than a controlled speedup estimate. The writer test
isolates the lock mechanism and uses a disposable database backup.

## Selection verification

The live Inbox showed the Joyful Bangkok Christmas Group Portrait as awaiting
review. Selecting it showed `1 selected · 1 awaiting review` and Review selected
(1). Adding an unverified image showed separate Analyse (1) and Review (1)
actions. Opening review and returning preserved both checked boxes. Selecting
the page showed 40 selected, 39 awaiting analysis and 1 awaiting review.
Unchecking the portrait showed 39 awaiting analysis. Pagination cleared the
selection, and filtering to the portrait produced the correct review action.
Returning to Browse archive displayed images.

The filing preview action applies only to approved, unfiled Inbox images.
Its eligibility was covered by an isolated test. No live approved filing
selection was exercised. No analysis, approval, filing, renaming, relocation
or deletion was initiated during this pass.

## Verification and activation

56 Python tests and 3 JavaScript selection tests passed. JavaScript syntax and
`git diff --check` passed. The deployed IRL source files matched the tested
files by SHA-256. The corrected core was running during live verification.
No additional restart is needed for that core. A normal restart loads the same
installed files. Full Rust-host cold startup after the correction remains an
operator check. No changes were pushed.

Rollback by reverting the corresponding local commits in VRL and Ariadne,
then restarting the control-plane core through the normal host workflow.
