"""Install the narrow VRL integration into an existing clean Ariadne checkout.

Use --stage DIRECTORY to validate edits on copies without changing Ariadne.
"""
import argparse
from pathlib import Path
import shutil
import subprocess
if __package__:
    from .refine_dashboard import refine_tests
else:
    from refine_dashboard import refine_tests

HERE = Path(__file__).resolve().parent
FILES = ("server.py", "create.html", "workspace.css", "image.html", "video.html", "image.js", "video.js", "page-shell.js",
         "test_create_ui.cjs", "test_workspace_shell.py")
ADDED = ("vrl_bridge.py", "vrl-picker.js", "vrl-workspace.html")


def replace(text, old, new):
    if text.count(old) != 1:
        raise ValueError(f"Expected exactly one anchor: {old[:100]!r}")
    return text.replace(old, new, 1)


def changes(original):
    f = dict(original)
    s = f["server.py"]
    s = replace(s, "class AriadneHandler(BaseHTTPRequestHandler):", """class AriadneHandler(BaseHTTPRequestHandler):""")
    anchor = "    def workspace_request(self) -> bool:"
    s = replace(s, anchor, '''    def vrl_request(self) -> bool:
        if not urlparse(self.path).path.startswith("/vrl/"):
            return False
        import vrl_bridge
        if self.headers.get("Sec-Fetch-Site") == "cross-site" or (
            self.command != "GET" and not self._camera_request_origin_is_trusted(require_origin=True)
        ):
            self.send_json({"error": "Untrusted VRL request."}, 403)
            return True
        try:
            target = vrl_bridge.proxy_path(self.path)
            data = None
            content_type = None
            if self.command != "GET":
                content_type = self.headers.get_content_type()
                length = int(self.headers.get("Content-Length", "0"))
                if content_type != "application/json" or not 0 < length <= 36 * 1024 * 1024:
                    raise ValueError("Invalid VRL request body.")
                data = self.rfile.read(length)
            status, mime, payload = vrl_bridge.request(target, self.command, data, content_type)
            self.send_bytes(payload, mime, status)
        except ValueError as exc:
            self.send_json({"error": str(exc)}, 400)
        except OSError:
            if self.command == "GET" and urlparse(self.path).path == "/vrl/":
                self.send_bytes(vrl_bridge.unavailable_page(), "text/html; charset=utf-8", 503)
            else:
                self.send_json({"error": "VRL service unavailable. Check the library service log."}, 503)
        return True

''' + anchor)
    s = replace(s, '    def do_GET(self) -> None:  # noqa: N802\n',
                '    def do_GET(self) -> None:  # noqa: N802\n        if self.vrl_request():\n            return\n')
    s = replace(s, '    def do_POST(self) -> None:  # noqa: N802\n',
                '''    def do_PATCH(self) -> None:  # noqa: N802
        if not self.vrl_request():
            self.send_json({"error": "Route not found."}, 404)

    def do_POST(self) -> None:  # noqa: N802
        if self.vrl_request():
            return
''')
    s = replace(s, '        if path == "/create":\n',
                '''        if path in {"/visual-reference-library", "/vrl-picker.js"}:
            name = "vrl-workspace.html" if path == "/visual-reference-library" else "vrl-picker.js"
            self.send_asset(name, ("text/html" if name.endswith(".html") else "text/javascript") + "; charset=utf-8")
            return
        if path == "/create":
''')
    s = replace(s, '"/create", "/image", "/system",',
                '"/create", "/image", "/visual-reference-library", "/system",')
    s = replace(s, '        IMAGE_GENERATION_ACTIVE = True\n        announce_media_lifecycle',
                '''        reference_id = str(body.get("reference_id") or "")
        reference_file = ""
        if reference_id:
            import vrl_bridge
            try:
                reference_file = vrl_bridge.upload_comfy(reference_id, IMAGE_ENGINE_URL)
            except (ValueError, OSError, KeyError) as exc:
                return {"ok": False, "message": f"Could not load approved reference: {exc}"}, 503
        IMAGE_GENERATION_ACTIVE = True
        announce_media_lifecycle''')
    s = replace(s, '            queued = post_json(f"{IMAGE_ENGINE_URL}/prompt", {"client_id": client_id, "prompt_id": client_id, "prompt": image_prompt_workflow(str(model["filename"]), prompt, negative_prompt, width, height, seed)}, timeout=30.0)',
                '''            workflow = image_prompt_workflow(str(model["filename"]), prompt, negative_prompt, width, height, seed)
            if reference_file:
                workflow["10"] = {"class_type": "LoadImage", "inputs": {"image": reference_file}}
                workflow["11"] = {"class_type": "ImageScale", "inputs": {"image": ["10", 0], "upscale_method": "lanczos", "width": width, "height": height, "crop": "center"}}
                workflow["5"] = {"class_type": "VAEEncode", "inputs": {"pixels": ["11", 0], "vae": ["4", 2]}}
                workflow["3"]["inputs"]["denoise"] = 0.65
            queued = post_json(f"{IMAGE_ENGINE_URL}/prompt", {"client_id": client_id, "prompt_id": client_id, "prompt": workflow}, timeout=30.0)''')
    s = replace(s, '            provenance.update(identity)\n',
                '''            provenance.update(identity)
            if reference_id:
                provenance["reference"] = {"vrl_asset_id": reference_id, "denoise": 0.65}
                provenance["engine"]["workflow"] = "ariadne.image-to-image/v1"
''')
    f["server.py"] = s
    f["create.html"] = replace(f["create.html"], '      </section>\n\n      <section class="workflow-band">',
        '''        <article class="production-card image-card">
          <div class="card-visual"><span class="card-glyph">▧</span><span class="card-status">Local library</span></div>
          <div class="card-body"><h3>Visual Reference Library</h3><p>Organise and approve reusable visual references.</p>
          <div class="card-actions"><a class="ws-button primary" href="/visual-reference-library">Open library</a></div></div>
        </article>
      </section>

      <section class="workflow-band">''')
    f["image.html"] = replace(f["image.html"], '<button id="image-accept" class="ws-button primary" type="button" hidden>Accept image into project</button>',
        '<button id="image-accept" class="ws-button primary" type="button" hidden>Accept image into project</button><button id="vrl-register" class="ws-button" type="button" hidden>Approve and register in library</button>')
    for name in ("image.html", "video.html"):
        f[name] = replace(f[name], '<script src="/page-shell.js"></script>',
                         '<script src="/page-shell.js"></script><script src="/vrl-picker.js"></script>')
    f["image.js"] = replace(f["image.js"], '  async function generate() {',
        '''  let selectedReference = null, latestVRLOutput = null;
  window.ariadneVRL.mount(imagePrompt, item => { selectedReference = item; });
  const registerVRL = document.querySelector("#vrl-register");
  registerVRL.onclick = () => {
    if (latestVRLOutput) void window.ariadneVRL.register(latestVRLOutput.url, latestVRLOutput.provenance);
  };
  async function generate() {''')
    f["image.js"] = replace(f["image.js"], '      latestCandidate = payload.project && payload.asset',
        '''      latestVRLOutput = {url:payload.image.url, provenance:{source:"ariadne", job_id:payload.job_id, model:payload.model, seed:payload.seed}};
      document.querySelector("#vrl-register").hidden = false;
      latestCandidate = payload.project && payload.asset''')
    f["image.js"] = replace(f["image.js"], '    latestCandidate = null;\n    imageFeedback.className',
        '    latestCandidate = null; latestVRLOutput = null; registerVRL.hidden = true;\n    imageFeedback.className')
    f["image.js"] = replace(f["image.js"], '      if (imageProject.value) body.project_id',
        '      if (selectedReference) body.reference_id = selectedReference.id;\n      if (imageProject.value) body.project_id')
    f["video.js"] = replace(f["video.js"], '  form.addEventListener("submit", async event => {',
        '''  let librarySource = false;
  window.ariadneVRL.mount(el("source"), async item => {
    if (!item) {
      if (librarySource) { el("source").value = ""; el("source").dispatchEvent(new Event("change")); }
      librarySource = false; return;
    }
    const response = await fetch("/vrl/api/v1/assets/" + item.id + "/content");
    if (!response.ok) throw new Error("Reference unavailable.");
    const blob = await response.blob(), transfer = new DataTransfer();
    const ext = {"image/png":"png","image/jpeg":"jpg","image/webp":"webp"}[blob.type] || "png";
    transfer.items.add(new File([blob], "vrl-" + item.id + "." + ext, {type:blob.type}));
    el("source").files = transfer.files; librarySource = true;
    el("source").dispatchEvent(new Event("change"));
  });
  form.addEventListener("submit", async event => {''')
    f["page-shell.js"] = replace(f["page-shell.js"], '"/create","/image","/video","/music","/sequence","/speech"',
        '"/create","/image","/video","/music","/sequence","/speech","/visual-reference-library"')
    for studio in ("image", "video"):
        old = f'"/{studio}": {{name: "{studio}", scripts: ["/media-workspace.js"'
        new = f'"/{studio}": {{name: "{studio}", scripts: ["/vrl-picker.js", "/media-workspace.js"'
        f["page-shell.js"] = replace(f["page-shell.js"], old, new)
    f["page-shell.js"] = replace(f["page-shell.js"], '    "/create": {name: "create", scripts: ["/create.js"]},',
        '    "/visual-reference-library": {name: "vrl", scripts: []},\n    "/create": {name: "create", scripts: ["/create.js"]},')
    f["create.html"] = (HERE / "create-dashboard.html").read_text(encoding="utf-8")
    f["workspace.css"] += "\n" + (HERE / "create-dashboard.css").read_text(encoding="utf-8")
    refine_tests(f)
    return f


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("ariadne", type=Path)
    parser.add_argument("--stage", type=Path)
    args = parser.parse_args()
    source = args.ariadne.resolve() / "control-plane"
    if not args.stage:
        status = subprocess.check_output(["git", "-C", str(args.ariadne), "status", "--porcelain"], text=True)
        if status.strip():
            raise SystemExit("Ariadne has uncommitted changes. Review them before installing.")
    if not args.stage and any((source / name).exists() for name in ADDED):
        raise SystemExit("VRL integration files already exist. Review before installing.")
    if args.stage:
        raw = {name: subprocess.check_output(["git", "-C", str(args.ariadne), "show", "HEAD:control-plane/" + name])
               for name in FILES}
    else:
        raw = {name: (source / name).read_bytes() for name in FILES}
    result = changes({name: data.decode("utf-8").replace("\r\n", "\n") for name, data in raw.items()})
    target = args.stage.resolve() if args.stage else source
    target.mkdir(parents=True, exist_ok=True)
    for name, content in result.items():
        newline = "\r\n" if b"\r\n" in raw[name] else "\n"
        (target / name).write_bytes(content.replace("\n", newline).encode("utf-8"))
    for name in ADDED:
        shutil.copyfile(HERE / name, target / name)
    print("VRL integration written to", target)


if __name__ == "__main__":
    main()
