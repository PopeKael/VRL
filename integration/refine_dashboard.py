"""Update an already integrated, clean local Ariadne checkout.

Use --stage DIRECTORY to produce review copies without editing Ariadne.
"""
import argparse
from pathlib import Path
import subprocess

HERE = Path(__file__).resolve().parent
FILES = ("server.py", "create.html", "workspace.css", "vrl_bridge.py",
         "test_create_ui.cjs", "test_workspace_shell.py")


def replace(text, old, new):
    if text.count(old) != 1:
        raise ValueError(f"Expected one occurrence of {old[:90]!r}")
    return text.replace(old, new, 1)


def refine_tests(files):
    files["test_create_ui.cjs"] = replace(files["test_create_ui.cjs"],
        "['Music Engine', 'Image', 'Video', 'Speech Studio']",
        "['Music Studio', 'Image Studio', 'Video Studio', 'Speech Studio']")
    files["test_create_ui.cjs"] = replace(files["test_create_ui.cjs"],
        "assert.match(createHtml, /id=\"speech-open\"",
        "assert.ok(createHtml.indexOf('vrl-banner') < createHtml.indexOf('production-grid'));\nassert.match(createHtml, /id=\"speech-open\"")
    files["test_workspace_shell.py"] = replace(files["test_workspace_shell.py"],
        'self.assertIn("Launch the Ariadne image workspace", create)',
        'self.assertIn("Image Studio", create)\n        self.assertIn("Visual Reference Library", create)')
    files["test_workspace_shell.py"] = replace(files["test_workspace_shell.py"],
        'self.assertIn("Suno", create)', 'self.assertIn("music-provider-select", create)')
    files["test_workspace_shell.py"] = replace(files["test_workspace_shell.py"],
        'self.assertIn("Music Engine", create)', 'self.assertIn("Music Studio", create)')


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("ariadne", type=Path)
    parser.add_argument("--stage", type=Path)
    args = parser.parse_args()
    if not args.stage:
        status = subprocess.check_output(["git", "-C", str(args.ariadne), "status", "--porcelain"], text=True)
        if status.strip():
            raise SystemExit("Ariadne has uncommitted changes. Review them before updating.")
    raw = {name: subprocess.check_output(["git", "-C", str(args.ariadne), "show",
            "HEAD:control-plane/" + name]) for name in FILES}
    files = {name: value.decode("utf-8").replace("\r\n", "\n") for name, value in raw.items()}
    if 'def vrl_request(self)' not in files["server.py"] or 'id="music-provider-select"' not in files["create.html"]:
        raise SystemExit("Expected an existing VRL integration and Create page.")
    files["server.py"] = replace(files["server.py"],
        "0 < length <= 34 * 1024 * 1024", "0 < length <= 36 * 1024 * 1024")
    files["create.html"] = (HERE / "create-dashboard.html").read_text(encoding="utf-8")
    files["workspace.css"] += "\n" + (HERE / "create-dashboard.css").read_text(encoding="utf-8")
    files["vrl_bridge.py"] = (HERE / "vrl_bridge.py").read_text(encoding="utf-8")
    refine_tests(files)
    target = args.stage.resolve() if args.stage else args.ariadne.resolve() / "control-plane"
    target.mkdir(parents=True, exist_ok=True)
    for name, content in files.items():
        newline = "\r\n" if b"\r\n" in raw[name] else "\n"
        (target / name).write_bytes(content.replace("\n", newline).encode("utf-8"))
    print("VRL dashboard refinement written to", target)


if __name__ == "__main__":
    main()
