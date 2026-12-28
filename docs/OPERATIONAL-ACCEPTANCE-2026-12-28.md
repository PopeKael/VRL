# IRL workflow corrections

## Findings

- The Inbox query and operation count included all inbox rows. Twelve completed
  transactions retained their inbox records after source removal. The active
  view now excludes those records and the Filed filter exposes them.
- The review screen displayed a generic metadata notice. Inspection persisted
  limited provenance, but did not reconcile dimensions or display the extracted
  values. The reported zero dimensions were not present in the live database
  when checked. The specified portrait already had 1254 × 1254 recorded.
- Review used the same action for pending and approved records. The new
  workspace provides destination preview and explicit filing for approved
  inbox images, with verified cleanup as a separate action.
- A review-page image size rule constrained the shared viewer image a second
  time. Removing that constraint allows the fit calculation to use the stage.
- Notifications are acknowledged against the durable job revision. Paused
  jobs now retain their reason in the restored operation snapshot. The shared
  avatar adapter continues to consume the same operation states.

## Live catalogue and verification

The live catalogue contained 892 inbox records, of which 12 were
`source_removed`, 879 awaited analysis and one was reviewed. The corrected
native Ariadne page, served against a temporary catalogue snapshot and real
read-only image roots, showed 880 active records and 12 under Filed. The
approved portrait offered Preview destination and File image. The preview
resolved to a category/year destination with an inferred creation date.

The specified portrait was inspected in the live catalogue after a verified
SQLite backup. Its SHA-256 and approved descriptive fields were unchanged.
The source was PNG, 1254 × 1254, with no supported EXIF or companion data
found. Technical inspection was persisted. No image was filed.

The snapshot UI was inspected visually. Its source metadata result and
transaction history were checked through the interface. The preview blocks
physical filing, cleanup and inference. Automated tests cover these actions
with disposable data, including reappearing paths, metadata failure,
acknowledgement persistence and paused-job recovery.

## Activation and limits

The updated UI and Python modules require a core restart. Legacy web assets
remain available to the running core until it loads the version 2 routes.
The normal restart stops Ariadne-owned workloads, releases leases and cancels
active sessions. Obtain operator approval before restarting.

Native desktop avatar transitions have not been visually confirmed. The
desktop helper exposed no Ariadne avatar window during inspection. The
existing operation adapter and priority tests cover the state selection.
After restart, observe the avatar during a controlled operation and check
that it returns to idle once all work finishes. Live AI and physical filing
were not initiated for this pass. Unattended processing remains disabled.

To continue, restart through the Ariadne tray menu, open Create → Image
Reference Library → Inbox, then choose the recommended next action. Preview
the destination before explicitly filing the outstanding image. Cleanup
requires a separate confirmation and retains a verified recovery copy.
