# Ariadne integration

## Installation

The installer checks that the Ariadne working tree is clean and verifies its expected source anchors before writing. It adds `vrl_bridge.py`, `vrl-picker.js` and `vrl-workspace.html` to `control-plane`. It updates the Create page, studio controls, application shell and HTTP handler. It does not start or restart Ariadne or a generation engine.

To inspect the proposed changes against the Ariadne Git HEAD in a separate directory

```powershell
python integration\install.py D:\Projects\Ariadne --stage .work\ariadne-preview
```

The installer is pinned to the inspected Ariadne source structure. If an anchor changes, review the new implementation before adapting the installer. The installed files are copies of the bridge sources in `integration/`.

For an existing original VRL integration, use `python integration\refine_dashboard.py D:\Projects\Ariadne --stage .work\ariadne-preview` to inspect the changes. Omit `--stage` to apply them to a clean checkout. The update changes the Create page, scoped CSS, bridge request limits and inspection route, and the associated UI tests. The Create page keeps the existing lifecycle handlers and GPU controls. Runtime details and configured paths expand on demand.

## Runtime

Run VRL separately on port 18791 or let the bridge start it on demand. Open Visual Reference Library from Create. Ariadne proxies the library at `/vrl/` using the configured loopback origin. Starting the library does not start ComfyUI or the video renderer.

The bridge also starts VRL on demand if no compatible service is listening. It looks for a sibling `VRL` checkout and uses the Ariadne Python interpreter. Set `ARIADNE_VRL_ROOT` to override the checkout location and `ARIADNE_VRL_DATA` to override the data directory. The default data directory is `VRL/data`. A local `config.local.json` is loaded when present. Startup diagnostics go to `service.log` in the data directory.

A service started independently is reused and remains independent of Ariadne shutdown. A service launched by the bridge is stopped when the core exits normally. The interpreter must have Pillow installed. Restart the Ariadne core to activate bridge changes. The recovery page offers a retry if startup fails.

For an independent Windows session, run `start-vrl.cmd` before opening Ariadne. The Rust host can then be stopped while VRL continues running. Use `stop-vrl.cmd` to stop the independently launched service. The launcher records its process identity in the data directory and will not stop an Ariadne-owned process.

Image Studio sends the selected approved asset ID with the generation request. The backend rechecks approval, retrieves the bytes and uploads them to the existing ComfyUI process. Its image-to-image workflow scales and centre-crops the reference to the chosen dimensions and uses a denoise value of 0.65. The provenance sidecar records the reference ID and workflow. Unselected requests retain the existing text-to-image workflow.

After a render, **Approve and register in library** creates a generated asset, approves it and creates a reference identity with that asset as master. The dialog asks for a name and category. Video Studio uses the same picker to populate its source file. Video output registration is outside this image-only catalogue.

## Rollback

Stop Ariadne using its normal shutdown procedure. Inspect the integration diff and revert only the VRL changes in the Ariadne checkout. If the dashboard refinement was committed separately, revert that commit first. Revert the original integration commit only if removing VRL entirely. Preserve unrelated work. Restart Ariadne normally.

Stop VRL before backing up or restoring its data directory. Back up the complete directory, including SQLite and managed images, alongside the local root configuration. Back up linked originals separately. Restoring a catalogue does not restore external source files. Keep the original backup until recovery has been checked.

## Acceptance procedure

1. Start VRL with a configured photo root and register an existing photograph by relative path.
2. Save its approval, create a category identity and set it as master.
3. Open Image Studio, select the approved reference and start the existing image process if required.
4. Enter a prompt and generate a candidate. Inspect the result, then approve and register it.
5. Confirm the generated asset appears in the library and can be selected again.
6. Stop generation processes and confirm the library still opens.

The live generation steps require a working Ariadne image engine and GPU admission. See the status report for the checks actually performed.
