# Visual Reference Library

The companion Image Reference Library is integrated into Ariadne as an independent module. See [IRL operations](docs/IRL-OPERATIONS.md) for its installation, API, indexing and recovery procedures.

VRL is a local-first catalogue for visual production references. It runs as a standalone browser application on Windows 11 and other systems with Python 3.11 or newer. It needs no GPU, generation engine or Ariadne installation.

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
3. Open its gallery card to edit metadata or approval.
4. Create a reference identity with a category, or group the asset with an existing identity. An approved version can be designated master.
5. Add further versions by opening another asset and grouping it with the same reference.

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
