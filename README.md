# Visual Reference Library

The companion Image Reference Library is integrated into Ariadne as an independent module. See [IRL operations](docs/IRL-OPERATIONS.md) for its installation, API, indexing and recovery procedures.

VRL is a local-first catalogue for visual production references. It runs as a standalone browser application on Windows 11 and other systems with Python 3.11 or newer. It needs no GPU, generation engine or Ariadne installation.

## Current milestone — 29 December 2026

IRL and VRL serve different purposes:

- **IRL — the image warehouse:** searchable archive, incoming discovery, AI-assisted metadata, human approval and verified filing with recovery protection.
- **VRL — the production reference workshop:** curated asset identities, approved master images, versions and reuse across creative workflows. It remains independently usable; selected IRL assets can be imported.

The final assisted IRL production test in Ariadne analysed and filed **160/160 images**, with zero destination failures or exclusions. The existing archive was inventoried, not fully semantically enriched. Unattended processing remains disabled; VRL continuity acceptance is a separate milestone.

Read the [development retrospective and production acceptance](docs/DEVELOPMENT-RETROSPECTIVE-2026-12-29.md), [operating guide](docs/IRL-OPERATIONS.md), and [current status](STATUS.md).

The [Historical Archive workflow](docs/IRL-HISTORICAL-ARCHIVE.md) provides
root-only discovery and independently authorised, resumable filing.

The character reference system extends VRL identities with structured profiles,
configurable reference templates and a default 15-slot pack. The Characters
gallery shows approved masters and completion counts. Operators review and
approve independent copies before selecting a master or assigning references.
See [character profiles](docs/CHARACTER-PROFILES.md) and the
[development record](docs/DEVELOPMENT-CHARACTER-REFERENCE-2026-12-29.md).
Image-first and character-first creation share one identity. Chanya was
reconciled in place with her approved master and provenance preserved.
The Ariadne regression investigation remains partially failing. See the
[triage report](https://github.com/PopeKael/Ariadne/blob/main/docs/REGRESSION-TRIAGE-2026-12-29.md)
for the 12 outstanding modules and verification limits.
Changes are recorded in [CHANGELOG.md](CHANGELOG.md).

The IRL transfer panel lets operators dismiss completed VRL notifications.
Dismissals persist in the IRL catalogue and leave transfer history and images
untouched. See [transfer notifications](docs/TRANSFER-NOTIFICATIONS.md).

## Install and run

From this checkout in PowerShell

```powershell
py -3 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e .
.\.venv\Scripts\python.exe -m vrl.server --data .\data --config .\config.local.json
```

Open `http://127.0.0.1:18791/`. Omit `--config` to use uploads only. Create the local configuration file from [the example](config.example.json), replacing its roots with existing directories. The service binds to loopback. Choose another port with `--port` if needed.

## Standalone Windows launcher

After installing the Python dependencies above, double-click `start-vrl.cmd` or run

```powershell
.\scripts\start-vrl.ps1
.\scripts\stop-vrl.ps1
```

The start script launches VRL in the background and reports its address. It uses `config.local.json` when present. The service continues running independently of Ariadne until stopped or Windows shuts down. Open the address in your preferred browser. The stop script stops only the process recorded by the standalone launcher.

Use `-Data`, `-Config`, `-Python` or `-Port` with the start script to override defaults. Supply the same `-Data` and `-Port` to the stop script when using overrides. Logs and the launcher record are stored in the data directory. If Ariadne already started a service, the launcher reports it as running and leaves ownership with Ariadne.

## Use the library

1. Register an asset. Link an existing file using a configured root and relative path, or upload a managed copy.
2. Inspect the image, review the extracted facts and editable suggestions, then register it. Approval can be set during review.
3. Open its gallery card to edit metadata or approval. Failed saves retain a
   browser-tab draft and report the HTTP status and request reference.
4. Create a reference identity with a category, or group the asset with an existing identity. An approved version can be designated master.
5. Add further versions by opening another asset and grouping it with the same reference.
6. Open **Characters** to manage a profile, its source references, master and
   template slots. Transfer from IRL when provenance is required, or import a
   new VRL copy directly.

Linked files are never moved or rewritten. Uploaded files are copied into the catalogue's managed storage. Identical file bytes are detected by SHA-256. JPEG, PNG and WebP images up to 24 MiB and 40 megapixels are supported.

Registration reads available EXIF, IPTC, XMP, image text and recognised sidecars. The review dialog labels suggestions and exposes extracted facts separately. Landscape and portrait previews are bounded to keep the review compact. Origin, production purpose, reference category and approval are independent.

## Ariadne

Start the standalone VRL service first. From this checkout, with a clean Ariadne checkout, run

```powershell
.\.venv\Scripts\python.exe integration\install.py D:\Projects\Ariadne
```

The installer edits the control-plane checkout. Review the diff and restart Ariadne through its normal maintenance procedure to activate it. For a checkout with the original VRL integration already installed, use `python integration\refine_dashboard.py D:\Projects\Ariadne --stage .work\ariadne-preview` to inspect the update first, then omit `--stage` to apply it to a clean checkout. Do not rerun the refinement on an already updated checkout.

The Create page places the library above four compact studio cards. Image Studio can use an approved reference for image-to-image generation and register an approved output. Video Studio can use an approved reference as its source frame. These library controls work while generation engines are stopped, provided VRL itself is running.

Before activating schema version 2, snapshot the catalogue with `python scripts\backup_catalogue.py --data .\data`. See the architecture guide for backup and rollback details.

The default adapter origin is `http://127.0.0.1:18791`. Set `ARIADNE_VRL_URL` in the Ariadne process environment if using another loopback port. VRL has no dependency on the adapter.

## Verification and recovery

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
.\.venv\Scripts\python.exe scripts\verify_photo.py --photo "D:\path\to\existing.jpg"
.\.venv\Scripts\python.exe -B scripts\verify_ariadne.py D:\Projects\Ariadne
```

The photo check uses a temporary catalogue and a CPU simulation in place of a renderer. It verifies the original file hash remains unchanged. It never writes to the photo directory.

See [architecture and API](docs/architecture.md), [Ariadne integration and rollback](docs/integration.md) and [verification status](STATUS.md). The MIT licence applies to this code. Images retain their own rights.

Interface review screenshots are available for [Create](docs/screenshots/dashboard.jpg) and [registration](docs/screenshots/registration.jpg). They use isolated fixtures and simulated runtime status.

## Help and community

Report reproducible bugs or practical improvement ideas through [GitHub Issues](https://github.com/PopeKael/VRL/issues). Please keep personal images, credentials and private configuration out of public reports.

Part of [Garage Alchemy](https://garage.dia.net.au/): useful tools, practical experiments, and the lessons learned while building them.

**Support is optional:** [Buy Me a Coffee](https://buymeacoffee.com/warrengerdes) · [Join the Tribe on Patreon](https://www.patreon.com/c/chanyawazza). No payment is required to use or contribute under the project's licence.
