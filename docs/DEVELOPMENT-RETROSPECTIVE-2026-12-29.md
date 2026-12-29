# IRL / VRL development retrospective and operational acceptance

**Record date:** 29 December 2026  
**Development period:** 27–29 December 2026  
**Status:** Assisted IRL ingestion accepted for operational use; unattended processing disabled.

This record captures the engineering decisions, corrections and operator acceptance behind the Image Reference Library (IRL) and Visual Reference Library (VRL). It is not a claim that every archival image has been semantically analysed or that all VRL production workflows have been accepted.

## Objective and design

IRL is the general-purpose image warehouse: discovery, search, classification, semantic metadata, verified filing, and duplicate handling. VRL is the production reference workshop: approved identities, versions, characters, environments, objects and continuity across generation workflows. They remain independent; selected images can be imported from IRL into VRL without making VRL dependent on the complete archive.

The intended assisted workflow is select one or multiple pages, analyse once, review the saved suggestions and any concerns, explicitly approve and file, verify the destination and catalogue, retain a recovery copy, then remove the incoming source. A model suggestion is not an approval or permission to file. Deterministic safety checks are separate from semantic suggestions.

A local SQLite catalogue, searchable metadata, thumbnail caching and a reusable full-resolution viewer support the libraries. Vision inference uses the existing Ariadne Rust-host GPU admission mechanism rather than bypassing model residency safeguards. Original bytes, provenance, approved metadata and recovery integrity take priority over convenience.

## Development journey: 20 consolidated stages

These are milestones consolidated from development records and the operator's observations, not a count of prompts or commits. Some required multiple correction and verification attempts.

| Stage | What changed and why |
| --- | --- |
| 1. Visual continuity | Started with the need for persistent, curated visual references for AI-assisted creative production. |
| 2. Architecture | Separated the general image warehouse from project-specific production references. Retained optional selective import and reusable components. |
| 3. Discovery | Read-only inventory of 25,963 archive images and examination of existing filing conventions before implementing writes. Inventory is not semantic classification. |
| 4. Interface definition | Approved five distinct views/mockups covering the Create entry, browse, review, jobs and discovery rather than a single oversized workflow. |
| 5. Initial implementation | Established the catalogue, integration and basic safety checks; the early suite passed 23 tests. |
| 6. Browse performance | Indexed queries and progressive thumbnails removed avoidable catalogue work. In a controlled benchmark, median list/count query time fell from 88.66 ms to 4.66 ms. |
| 7. Reference viewer | Added a shared original-resolution viewer with fit, zoom, pan and fullscreen instead of stretching thumbnails. |
| 8. Inbox discovery | Automated incremental discovery and preserved already-indexed images while refreshing. |
| 9. Operational feedback | Connected stages, progress and state to the shared operation interface and Ariadne avatar; distinguished waiting, working and completion. |
| 10. GPU admission | The installed vision model lacked a matching verified residency profile. Calibrated through the existing host path rather than weakening the guard. |
| 11. Real inference | Ran 12 actual image analyses in 75.8 seconds at an early checkpoint; saved suggestions independently of filing. |
| 12. Archive integrity | Controlled filing of 12 approved images took approximately 33 seconds; archive hashes and recovery copies were verified before source cleanup. |
| 13. Semantic naming | Preserved meaningful human titles, added description/tag suggestions, separated provenance from inference and left unknown origin unknown. |
| 14. Cold-start investigation | Addressed avoidable SQLite startup writes and added diagnostics. The operator still encountered intermittent timeout behaviour; isolated fast benchmarks did not establish its cause. |
| 15. Selection | Introduced page-scoped selection, eligibility counts and selection persistence across navigation and review. |
| 16. Single-image filing | Removed redundant approval steps, prepared destination validation on opening and exposed an explicit file action. Suggestions became optional rather than a compulsory detour. |
| 17. Batch review | Reused saved analysis for collective approval and filing, avoiding mandatory repeated single-image review. |
| 18. Naming and collision safety | Distinguished human-readable titles from machine identifiers and deterministic archive filenames. Preserved collision and byte-integrity checks. |
| 19. Real operator batch | A 40-image batch was successfully filed in the operator's actual browser and recorded for Garage Alchemy. A subsequent six-image incident showed repeatability was not yet established. |
| 20. Lifecycle correction | Identified conflicting frontend functions and an obsolete approval path; unified guarded filing, reconciled historical records and exposed explicit resolution for verified held copies. |

### Why the final stages mattered

Passing automated tests did not establish that the operator could complete the workflow. Several earlier checkpoints passed isolated tests while the actual browser still hid required actions or presented misleading state.

After the live 40-image success, six images disappeared from the active Inbox following an analysis action. The operator reported that no approval or filing action had been clicked. A journal recorded a filing request, but its initiating event was not conclusively established. Existing archive and source copies were preserved. Lifecycle reconciliation recovered the six records, and the bulk resolution path validated their existing destinations and hashes before the operator confirmed cleanup. No repeated inference or duplicate archive copies were required. Commit [132e550](https://github.com/PopeKael/Ariadne/commit/132e550075503978db0eab8dc4cf17cf74638fe7) records the final bulk-resolution correction.

The subsequent 80-image run exposed two distinct issues: an approved description shorter than 20 characters and a meaningful approved title caught by a blanket generated-identifier naming restriction. Neither was an established filename collision. The fix requires explicit acknowledgement for short approved descriptions and permits meaningful titles while continuing to reject generated identifiers. The interface exposes concerns and numbered collision resolutions. The two held records were revalidated and filed without rerunning inference on the batch. See [c8a5dc1](https://github.com/PopeKael/Ariadne/commit/c8a5dc1fd34f9e67f2fb89a1dfcb57a3e4bea801).

## Final operator acceptance

The following are operator-observed production results and development reports, not newly rerun benchmarks by the documentation author.

| Assisted batch | Analysed | Analysis time | Seconds/image | Filing outcome |
| --- | ---: | ---: | ---: | --- |
| 12 | 12/12 | 1:29 | 7.42 | 12/12 completed |
| 80 | 80/80 | 9:40 | 7.25 | 78/78 eligible completed; two held before submission, subsequently resolved and filed |
| 160 | 160/160 | 19:55 | 7.47 | 160/160 completed; zero destination failures or exclusions |

The 160-image test followed an operator restart and covered four pages of 40 images. The production UI reported all destinations validated, no exclusions, verified archive/catalogue/recovery copies and removed Inbox sources. The Inbox count decreased from 811 to 651 during that batch. Selection cleared on successful completion.

The three measured batches show consistent analysis throughput on the tested workstation; results are specific to its configuration, inputs and model. Filing time is not included in the analysis timings. The final test supports assisted operational use, not a guarantee that every possible future exception is resolved or that no startup timeout can recur. No unattended filing or existing-archive migration was authorised.

### Verified software baseline

At the operator's reported synchronization checkpoint:

| Repository | Accepted source HEAD | Ahead / behind | Working tree |
| --- | --- | --- | --- |
| Ariadne | [c8a5dc1fd34f9e67f2fb89a1dfcb57a3e4bea801](https://github.com/PopeKael/Ariadne/commit/c8a5dc1fd34f9e67f2fb89a1dfcb57a3e4bea801) | 0 / 0 | Clean |
| VRL | [3d99e839aead5d32ba3431277719d43167603bd6](https://github.com/PopeKael/VRL/commit/3d99e839aead5d32ba3431277719d43167603bd6) | 0 / 0 | Clean |

Reported final test results: VRL Python 66, VRL JavaScript 7, Ariadne Python 12, Ariadne Create UI passed (85 enumerated tests plus the separately reported UI checks). An obsolete VRL test mock was updated before publishing. No force-push or production data change was reported during synchronization. The accepted live integration was the Ariadne deployment at the cited revision; independent parity of every IRL source file between repositories is not asserted. These source hashes identify the tested baseline, even when subsequent documentation-only commits advance the branches.

## Lessons and deferred work

- Real operator acceptance is a release gate, not a replacement for automated tests. Test the actual controls, persistent state and recovery paths together.
- A blocked operation must show the actual rule, what needs attention and a safe available resolution. Displayed eligibility and backend eligibility must agree.
- Deterministic safety and lifecycle checks should not require repeated model inference. Validate file identity and destination before cleanup; keep legitimate variants and recovery copies.
- Preserve bounded batches, explicit operator approval and resumable state. Keep unattended processing disabled until acceptance criteria and exception policy are separately tested.
- Improve pagination at the top of the gallery and provide a deliberate select-all-matching option. Consolidate and prioritise exceptions so routine validation does not become clerical work.
- Investigate intermittent cold-start timeouts using real request traces if they recur. The historical initiating event of the six-image incident remains unconfirmed.
- Plan in-place semantic metadata enrichment of the approximately 26,000-image existing archive as a separate operation, with policies for safe naming, identity and review. At roughly 7.4 seconds per image, 26,000 images would require around 53 hours of inference alone; this is an estimate, not a measured full-archive run. Do not relocate or rename the archive wholesale as part of enrichment.
- VRL continuity workflows remain a separate production acceptance track.

## Related records

- [Architecture](architecture.md) and [integration](integration.md).
- [IRL operations](IRL-OPERATIONS.md) and [current status](../STATUS.md).
- [Readiness](READINESS-2026-12-28.md), [semantic review](SEMANTIC-REVIEW-2026-12-28.md), [batch readiness](BATCH-READINESS-2026-12-28.md), [cold-start and selection](COLD-START-SELECTION-2026-12-28.md).
- [Production acceptance corrections](PRODUCTION-ACCEPTANCE-2026-12-28.md) and [operational acceptance](IRL-OPERATIONAL-ACCEPTANCE-2026-12-28.md) retain earlier results and limitations.
- [Ariadne integration checkpoint](https://github.com/PopeKael/Ariadne/blob/main/docs/irl-acceptance-2026-12-29.md).

The Garage Alchemy experiment illustrates that AI can accelerate implementation, but does not remove architecture, verification, iterative correction or human acceptance. The programming language has changed; the engineering process has not.

---

Part of [Garage Alchemy](https://garage.dia.net.au/). Support is optional: [Buy Me a Coffee](https://buymeacoffee.com/warrengerdes) · [Join the Tribe on Patreon](https://www.patreon.com/c/chanyawazza).
