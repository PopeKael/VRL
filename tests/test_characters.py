import io
import json
from pathlib import Path
import tempfile
import threading
import unittest
import urllib.request
from http.server import ThreadingHTTPServer

from PIL import Image
from vrl.library import Conflict, Library
from vrl.server import handler_for


def image(size, colour="red"):
    out = io.BytesIO()
    Image.new("RGB", size, colour).save(out, "PNG")
    return out.getvalue()


class CharacterTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.photos = self.root / "photos"
        self.photos.mkdir()
        self.lib = Library(self.root / "data", {"photos": self.photos})

    def test_image_first_and_character_first_share_identity(self):
        provenance = {"irl_asset_id": "original-irl"}
        a = self.lib.register({"title": "Portrait", "origin": "generated", "provenance": provenance}, image((32, 40)))
        self.lib.update_asset(a["id"], {"approved": True})
        ref = self.lib.save_reference({"name": "Chanya", "category": "characters",
                                       "asset_ids": [a["id"]], "master_id": a["id"]})
        p = self.lib.character(ref["id"])
        self.assertEqual((p["template_id"], p["total"], p["master_id"]), ("production-character", 15, a["id"]))
        self.assertEqual(self.lib.create_character({"name": " chanya "})["id"], ref["id"])
        again = self.lib.save_reference({"name": "CHANYA", "category": "characters", "asset_ids": [a["id"]]})
        self.assertEqual((again["id"], again["master_id"], len(again["versions"])), (ref["id"], a["id"], 1))
        self.assertTrue(self.lib.asset(a["id"])["approved"])
        self.assertEqual(self.lib.asset(a["id"])["provenance"], provenance)
        reopened = Library(self.root / "data", {"photos": self.photos})
        self.assertEqual(len(reopened.characters()), 1)
        self.assertEqual(reopened.character(ref["id"])["master_id"], a["id"])
        first = self.lib.create_character({"name": "Another"})
        linked = self.lib.save_reference({"name": "another", "category": "characters", "asset_ids": [a["id"]]})
        self.assertEqual(linked["id"], first["id"])
        self.assertEqual(self.lib.character(first["id"])["sources"][0]["id"], a["id"])

    def test_legacy_character_identity_is_adopted_without_copying(self):
        a = self.lib.register({"title": "Legacy", "provenance": {"irl_asset_id": "source"}}, image((32, 40)))
        self.lib.update_asset(a["id"], {"approved": True})
        # Simulate a catalogue created before character profiles existed.
        with self.lib.connect() as db:
            db.execute("INSERT INTO refs VALUES(?,?,?,?,?,?,?)", ("legacy", "Chanya", "characters", "", "[]", a["id"], "old"))
            db.execute("INSERT INTO versions VALUES(?,?,?,?)", ("legacy", a["id"], 1, "old"))
        p = self.lib.create_character({"name": "Chanya", "reference_id": "legacy"})
        self.assertEqual((p["id"], p["master_id"], p["sources"][0]["id"]), ("legacy", a["id"], a["id"]))
        self.assertEqual(self.lib.asset(a["id"])["provenance"]["irl_asset_id"], "source")

    def test_character_entry_points_preserve_linked_originals(self):
        original = self.photos / "linked.png"
        original.write_bytes(image((32, 40)))
        a = self.lib.register({"title": "Linked", "root": "photos", "path": original.name,
                               "provenance": {"irl_asset_id": "source"}})
        self.lib.update_asset(a["id"], {"approved": True})
        # A pre-profile reference can have a linked master. Adoption preserves
        # the original and publishes an independently verified VRL copy.
        with self.lib.connect() as db:
            db.execute("INSERT INTO refs VALUES(?,?,?,?,?,?,?)", ("legacy", "Chanya", "characters", "", "[]", a["id"], "old"))
            db.execute("INSERT INTO versions VALUES(?,?,?,?)", ("legacy", a["id"], 1, "old"))
        p = self.lib.create_character({"name": "Chanya", "reference_id": "legacy"})
        self.assertEqual(p["master_id"], a["id"])
        self.assertTrue(p["sources"][0]["managed"])
        self.assertEqual(self.lib.content(a["id"])[1], original.read_bytes())
        self.assertEqual(self.lib.asset(a["id"])["provenance"]["irl_asset_id"], "source")
        self.assertIn("linked_source_preserved", [e["action"] for e in self.lib.history(a["id"])])

    def test_adopt_preserve_copy_approval_and_reopen(self):
        original = self.photos / "portrait.png"
        original.write_bytes(image((1024, 1280)))
        provenance = {"irl_asset_id": "irl-123", "source_path": "original.png"}
        a = self.lib.register({"title": "Portrait", "root": "photos", "path": original.name,
                               "origin": "photograph", "provenance": provenance})
        old = self.lib.save_reference({"name": "Person", "category": "characters", "asset_ids": [a["id"]]})
        p = self.lib.create_character({"name": "Wazza", "reference_id": old["id"], "character_type": "real",
                                       "height_cm": 180, "variants": [{"name": "Workshop", "costume": "Cap"}]})
        self.assertEqual(p["id"], old["id"])
        self.assertIn("Person", p["aliases"])
        self.assertEqual(p["total"], 15)
        # Image-first association has already made the linked source managed.
        self.assertTrue(p["sources"][0]["managed"])
        with self.assertRaises(ValueError):
            self.lib.update_character(p["id"], {"slots": {"face-front": "unlinked"}})
        self.assertEqual([(s["width"], s["height"]) for s in p["slots"]],
                         [(1024, 1280)] * 5 + [(1152, 1536)] * 3 + [(864, 1536)] * 3 + [(1024, 1280)] * 4)
        p = self.lib.add_character_source(p["id"], a["id"])
        self.assertTrue(p["sources"][0]["managed"])
        self.assertFalse(p["sources"][0]["approved"])
        self.assertEqual(self.lib.asset(a["id"])["provenance"], provenance)
        self.assertEqual(original.read_bytes(), self.lib.content(a["id"])[1])
        original.unlink()
        self.assertEqual(self.lib.content(a["id"])[1], image((1024, 1280)))
        with self.assertRaises(ValueError):
            self.lib.update_character(p["id"], {"master_id": a["id"]})
        with self.assertRaises(ValueError):
            self.lib.save_reference({"master_id": a["id"]}, p["id"])
        p = self.lib.update_character(p["id"], {"slots": {"face-front": a["id"]}})
        self.assertEqual((p["complete"], p["approved_count"]), (1, 0))
        self.lib.update_asset(a["id"], {"approved": True})
        p = self.lib.update_character(p["id"], {"master_id": a["id"]})
        self.assertEqual(p["approved_count"], 1)
        with self.assertRaises(Conflict):
            self.lib.update_asset(a["id"], {"approved": False})
        reopened = Library(self.root / "data", {"photos": self.photos})
        self.assertEqual(reopened.character(p["id"]), p)
        self.assertEqual(reopened.references()[0]["master_id"], a["id"])

    def test_mismatch_unlinked_and_template_safety(self):
        p = self.lib.create_character({"name": "Hero", "character_type": "stylised"})
        a = self.lib.register({"title": "Square", "origin": "generated"}, image((1254, 1254)))
        with self.assertRaises(ValueError):
            self.lib.update_character(p["id"], {"slots": {"face-front": a["id"]}})
        self.lib.add_character_source(p["id"], a["id"])
        p = self.lib.update_character(p["id"], {"slots": {"face-front": a["id"]}})
        self.assertEqual(p["complete"], 0)
        self.assertFalse(p["slots"][0]["dimensions_match"])
        template = {"id": "small", "name": "Small", "slots": [
            {"key": "front", "group": "Face", "label": "Front", "width": 1254, "height": 1254}]}
        self.lib.save_character_template(template)
        with self.assertRaises(ValueError):
            self.lib.update_character(p["id"], {"template_id": "small"})
        p = self.lib.update_character(p["id"], {"template_id": "small",
                                                "slots": {"face-front": None, "front": a["id"]}})
        self.assertEqual((p["total"], p["complete"]), (1, 1))
        with self.assertRaises(ValueError):
            self.lib.save_character_template(dict(template, slots=[dict(template["slots"][0], key="other")]), "small")
        with self.assertRaises(ValueError):
            self.lib.update_character(p["id"], {"height_cm": -1})
        with self.assertRaises(ValueError):
            self.lib.save_reference({"category": "objects"}, p["id"])

    def test_http_character_routes(self):
        server = ThreadingHTTPServer(("127.0.0.1", 0), handler_for(self.lib))
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        base = f"http://127.0.0.1:{server.server_port}"
        def call(path, method="GET", body=None):
            req = urllib.request.Request(base + path, method=method,
                data=json.dumps(body).encode() if body is not None else None,
                headers={"Content-Type": "application/json"} if body is not None else {})
            with urllib.request.urlopen(req) as response:
                return response.read()
        self.assertIn(b"characters.js", call("/"))
        self.assertIn(b"Reference template", call("/characters.js"))
        p = json.loads(call("/api/v1/characters", "POST", {"name": "Test"}))
        p = json.loads(call("/api/v1/characters/" + p["id"], "PATCH", {"aliases": ["T"]}))
        self.assertEqual(p["aliases"], ["T"])
        self.assertEqual(json.loads(call("/api/v1/characters/" + p["id"]))["id"], p["id"])


if __name__ == "__main__":
    unittest.main()
