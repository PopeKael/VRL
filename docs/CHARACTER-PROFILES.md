# Character profiles

Character profiles extend the existing VRL reference identity. Versions remain
ordinary VRL assets, with their original hashes, provenance, approval and history.
An existing character identity can be explicitly adopted during profile creation.
Its old name becomes an alias and its versions remain linked. A master is selected
separately from approved, independently managed versions. Removing approval from
a master is blocked until the master changes.

## Storage and validation

The catalogue adds character profiles, templates and slot assignments in separate
tables. The existing reference ID is the profile ID. Assignments reference existing
versions through a foreign key. Changes are transactional and recorded in the
catalogue event history. Templates have stable slot keys and can be extended or
created in the interface. Removing an assigned slot is blocked. When changing
templates, clear incompatible assignments first.

The default template has five 1024 × 1280 portraits, three 1152 × 1536
half-body views, three 864 × 1536 full-body views and four 1024 × 1280
expressions. Dimensions are checked against the registered original pixel size.
An incompatible assignment remains a draft and does not count as complete or
approved. No image is cropped, stretched or regenerated. Approval of an image and
selection of a master are explicit operator actions.

Adding a linked asset verifies its hash and publishes an independent managed
copy before associating it. The original remains untouched. Existing IRL
provenance stays on the asset. Origin remains photograph, generated or unknown
until an operator has evidence to classify it. Appearance variants and optional
measurement and scale settings are metadata only. There is no automated
generation, background removal or overlay rendering.

## Operator acceptance

Open Characters in VRL. Wazza uses the existing workshop identity and the two
existing source portraits. Both originals are 1254 × 1254, so neither satisfies
the default template dimensions. They remain unassigned and unapproved for
operator review. Select the master only after approving a suitable source.

Back up the catalogue and managed image store together before a rollback. The
new tables are additive. An older application can read the existing assets and
references, but will not expose character-specific fields or slots. Retain the
database and image store to restore those records.
