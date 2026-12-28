# Semantic review

Individual review can generate suggestions through the existing Ariadne vision
adapter and Rust-host GPU admission. Suggestions are stored separately from
catalogue decisions. Individual approval and approval of recommended fields
are explicit. Conflicting fields require individual approval. A changed
catalogue value prevents stale suggestions from being accepted. Origin inferred
from an image remains inferred. Source extraction and operator provenance are
displayed separately.

The title assessment retains descriptive names and production identifiers.
Batch approval adopts a meaningful suggested title for generic source names.
Filing uses the approved title, with the existing date, collision, verification
and recovery rules. New archive links retain the source filename in catalogue
metadata. Existing links also provide the original filename.

The semantic gate reads optional `semantic-quality.json` from the IRL data
directory. Defaults require a descriptive title, category, a 20-character
description and confidence of 0.9 for unattended decisions. Unresolved
uncertainty requires review. Type rules can exempt descriptions or allow
specific exceptions. Unattended filing remains disabled in the live config.

```json
{
  "minimum_description": 20,
  "minimum_confidence": 0.9,
  "description_exempt_types": ["overlay", "production thumbnail"],
  "types": {
    "overlay": {"minimum_description": 0},
    "production thumbnail": {"minimum_description": 0}
  }
}
```

## Live portrait

Asset `4ab81732-b98a-4059-9876-b9ff28e387d5` received a pending
`qwen2.5vl:7b` suggestion. Its title and `people/wazza` classification
were retained. The model described a smiling person in a dark cap and shirt
among workshop shelves and tools. It suggested the tags cap, dark shirt,
smiling, workshop, tools and shelves. It could not establish origin from
appearance. Review the description and tags, and leave conflicting title and
subcategory suggestions unaccepted if the existing values are correct.

The available review event and catalogue backups contain no saved origin
decision for this asset. The interface falls back to unknown without an
asset-details row. The earlier reported confirmed origin cannot be recovered
from those records. Confirm it only if independent source evidence is available.
The live catalogue was backed up to the Windows temporary directory before
the pending suggestion was saved.

## Proposed corrections for the four filed records

These proposals use the existing saved vision descriptions. No files were
renamed or moved.

| Current catalogue title | Proposed title | Proposed filename |
| --- | --- | --- |
| IMG20261228123125 | Food Can Nutrition Label | 2026-12-28-food-can-nutrition-label.jpg |
| IMG20261228092514 | Cluttered Desk Setup | 2026-12-28-cluttered-desk-setup.jpg (already present) |
| S__23126052 | Outdoor Dining | 2026-12-27-outdoor-dining.jpg (already present) |
| dashboard | Production System Interface | 2026-12-27-production-system-interface.jpg |

Review the catalogue proposals first. Any physical rename requires a separate
verified archive operation and is outside this pass.

## Verification and activation

The native review page was exercised against an isolated catalogue snapshot
with a simulated regeneration and individual and recommended approvals.
The portrait inference itself used the real existing host admission path.
Ollama reported the model at context 4096 with 5,388,778,863 bytes on GPU.
The lease ended after inference; Ollama retained the model in memory under its
normal residency policy. Desktop avatar presentation was not visually verified
for that direct live inference.

Restart the Ariadne control plane normally to load the updated review routes
and worker. No archive changes or unattended processing are needed. Roll back
the local source commits if necessary. The additive enrichment table can remain
in the catalogue during rollback.
