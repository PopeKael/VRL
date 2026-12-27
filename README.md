# Visual Reference Library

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
2. Open its gallery card, edit its metadata and save approval.
3. Create a reference identity with a category, or group the asset with an existing identity. An approved version can be designated master.
4. Add further versions by opening another asset and grouping it with the same reference.

Linked files are never moved or rewritten. Uploaded files are copied into the catalogue's managed storage. Identical file bytes are detected by SHA-256. JPEG, PNG and WebP images up to 24 MiB and 40 megapixels are supported.

## Ariadne

Start the standalone VRL service first. From this checkout, with a clean Ariadne checkout, run

```powershell
.\.venv\Scripts\python.exe integration\install.py D:\Downloads\Ariadne
```

The installer edits the control-plane checkout. Review the diff and restart Ariadne through its normal maintenance procedure to activate it. The Create page opens the library workspace. Image Studio can use an approved reference for image-to-image generation and register an approved output. Video Studio can use an approved reference as its source frame. These library controls work while generation engines are stopped, provided VRL itself is running.

The default adapter origin is `http://127.0.0.1:18791`. Set `ARIADNE_VRL_URL` in the Ariadne process environment if using another loopback port. VRL has no dependency on the adapter.

## Verification and recovery

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
.\.venv\Scripts\python.exe scripts\verify_photo.py --photo "D:\path\to\existing.jpg"
```

The photo check uses a temporary catalogue and a CPU simulation in place of a renderer. It verifies the original file hash remains unchanged. It never writes to the photo directory.

See [architecture and API](docs/architecture.md), [Ariadne integration and rollback](docs/integration.md) and [verification status](STATUS.md). The MIT licence applies to this code. Images retain their own rights.
