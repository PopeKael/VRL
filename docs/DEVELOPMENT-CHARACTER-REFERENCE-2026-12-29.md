# Character references and operator corrections

## Design

Character profiles extend existing VRL reference identities. Source versions remain
ordinary assets, with independent managed copies, hashes, provenance and approval
history. The profile, template and slot tables are additive. Slot keys remain
stable when labels or ordering change. Removing assigned slots is blocked.
The default pack contains five facial, three half-body, three full-body and four
expression references. Exact original dimensions determine completion. Mismatched
images remain drafts without cropping or stretching.

Approval and master selection are separate operator confirmations. A master must
be an approved independent copy, and approval cannot be revoked while it is the
master. IRL transfer preserves provenance; direct import creates a VRL copy
without an IRL transfer record. The gallery uses only approved masters and refreshes
on return or focus. SVG guides remain available for empty reference slots.

Image review and character creation share the reference ID. Saving a Characters
identity creates the default profile in the same catalogue transaction, or adopts
the matching identity. Linked source bytes are verified and copied into managed
storage while the original remains in place. Repeated creation keeps existing
approval and master selections. Ambiguous names require explicit selection.

## Operator corrections

IRL retains selection across pages, places pagination beside the image count and
separates physical location from semantic approval. Source evidence supports
origin suggestions and metadata-only enrichment without replacing approved fields.
Transfer confirmation links to VRL. Pending saved analysis can be recovered and
destinations validated without repeating inference. Filing remains explicitly
approved and protected by verification and recovery checks. Unattended processing
remains disabled.

## Verification and recovery

Focused tests cover character persistence, approvals, master selection, slot
assignments, provenance, SVG guides, gallery scrolling and refresh, and the real
Ariadne TLS gateway with a temporary catalogue. The live interface was checked
for Wazza's approved master thumbnail and profile navigation. The single live
profile did not exercise overflow controls, which were tested with fixtures.
The existing Chanya identity was adopted in place and verified in the live
gallery and image review. Its approved master, source hash and provenance were
preserved. No new production image was imported or approved for this check.
The metadata save investigation and request log locations are in
[VRL-SAVE-HTTP.md](VRL-SAVE-HTTP.md).

Run `python -m unittest discover -s tests -p "test_*.py"` and each
`node tests/*.cjs` test from the checkout. The gateway integration test needs
the sibling Ariadne checkout and `cryptography`. Back up the catalogue and
managed storage together before rollback. Older versions do not expose the
additional profile fields, so retain the database for recovery.

## Regression investigation

The Ariadne investigation compared the original 21 failed or timed-out
modules against upstream and local revisions. No failures were attributed to
the recent IRL/VRL changes. A pre-existing shutdown routing defect was fixed
and covered by a new test. The focused shutdown, HTTPS gateway and IRL tests
passed 18 tests and 4 subtests.

The fresh isolated full run passed 114/130 modules. Four more passed on
controlled reruns, giving 118 distinct passing modules across runs. Twelve
remain outstanding, so the full suite is not green. The VRL run separately
passed 87 Python and 21 JavaScript tests.

The outstanding Ariadne modules are `application_shell`, `coding_agent`,
`configuration_persistence`, `home_attachment_retention`, `hermes_pilot`,
`music_generation`, `news_admin_password_real`, `news_service_routes`,
`quick_capture`, `turn_assembly`, `vault_completion` and `vault_v2_controls`.
The [Ariadne triage report](https://github.com/PopeKael/Ariadne/blob/main/docs/REGRESSION-TRIAGE-2026-12-29.md)
records the individual contract mismatches and environment limitations.
