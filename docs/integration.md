# Ariadne integration

## Installation

The installer checks that the Ariadne working tree is clean and verifies its expected source anchors before writing. It adds `vrl_bridge.py`, `vrl-picker.js` and `vrl-workspace.html` to `control-plane`. It updates the Create page, studio controls, application shell and HTTP handler. It does not start or restart Ariadne or a generation engine.

To inspect the proposed changes against the Ariadne Git HEAD in a separate directory

```powershell
python integration\install.py D:\Downloads\Ariadne --stage .work\ariadne-preview
```

The installer is pinned to the inspected Ariadne source structure. If an anchor changes, review the new implementation before adapting the installer. The installed files are copies of the bridge sources in `integration/`.

## Runtime

Run VRL separately on port 18791. Open Visual Reference Library from Create. Ariadne proxies the library at `/vrl/` using the configured loopback origin. A stopped VRL service produces a service-unavailable response. Starting the library does not start ComfyUI or the video renderer.

Image Studio sends the selected approved asset ID with the generation request. The backend rechecks approval, retrieves the bytes and uploads them to the existing ComfyUI process. Its image-to-image workflow scales and centre-crops the reference to the chosen dimensions and uses a denoise value of 0.65. The provenance sidecar records the reference ID and workflow. Unselected requests retain the existing text-to-image workflow.

After a render, **Approve and register in library** creates a generated asset, approves it and creates a reference identity with that asset as master. The dialog asks for a name and category. Video Studio uses the same picker to populate its source file. Video output registration is outside this image-only catalogue.

## Rollback

Stop Ariadne using its normal shutdown procedure. Inspect the integration diff and revert only the VRL changes in the Ariadne checkout. If the integration was committed separately, revert that commit. Remove the three added adapter files as part of the revert. Preserve unrelated work. Restart Ariadne normally.

Stop VRL before backing up or restoring its data directory. Back up the complete directory, including SQLite and managed images, alongside the local root configuration. Back up linked originals separately. Restoring a catalogue does not restore external source files. Keep the original backup until recovery has been checked.

## Acceptance procedure

1. Start VRL with a configured photo root and register an existing photograph by relative path.
2. Save its approval, create a category identity and set it as master.
3. Open Image Studio, select the approved reference and start the existing image process if required.
4. Enter a prompt and generate a candidate. Inspect the result, then approve and register it.
5. Confirm the generated asset appears in the library and can be selected again.
6. Stop generation processes and confirm the library still opens.

The live generation steps require a working Ariadne image engine and GPU admission. See the status report for the checks actually performed.
