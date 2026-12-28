import base64
import io
import json
from pathlib import Path
import sqlite3
import struct
import tempfile
import unittest

from PIL import Image, PngImagePlugin
from vrl.library import Conflict, Library, SCHEMA


def png(metadata=None):
    buf = io.BytesIO()
    info = PngImagePlugin.PngInfo()
    for k,v in (metadata or {}).items():
        info.add_text(k,v)
    Image.new("RGB", (80, 60), "teal").save(buf, "PNG", pnginfo=info)
    return buf.getvalue()


class MetadataTests(unittest.TestCase):
    def test_display_metadata_removes_control_characters(self):
        from vrl.metadata import safe_value
        self.assertEqual('Camera', safe_value(b'Camera' + bytes([0])))
        self.assertEqual('Camera', safe_value('Cam' + chr(0) + 'era'))
        self.assertEqual('Camera', safe_value('Camera'.encode('utf-16')))

    def test_embedded_iptc_xmp_and_portrait(self):
        with tempfile.TemporaryDirectory() as temp:
            lib = Library(temp)
            image = io.BytesIO()
            Image.new("RGB", (40, 80), "blue").save(image, "JPEG")
            title = b"IPTC title"
            iim = b"\x1c\x02\x05" + struct.pack(">H", len(title)) + title
            resource = (b"Photoshop 3.0\x00" + b"8BIM" + struct.pack(">H", 0x0404) +
                        b"\x00\x00" + struct.pack(">I", len(iim)) + iim)
            if len(iim) % 2:
                resource += b"\x00"
            jpeg = image.getvalue()
            jpeg = jpeg[:2] + b"\xff\xed" + struct.pack(">H", len(resource)+2) + resource + jpeg[2:]
            result = lib.inspect({"filename":"portrait.jpg"}, jpeg)
            self.assertEqual(result["facts"]["embedded"]["iptc"]["title"], "IPTC title")
            self.assertEqual(result["suggestions"]["title"], "IPTC title")
            xml = ('<rdf:RDF xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#" '
                   'xmlns:dc="http://purl.org/dc/elements/1.1/"><dc:title>Landscape title</dc:title>'
                   '<dc:description>Caption</dc:description></rdf:RDF>')
            info = PngImagePlugin.PngInfo(); info.add_itxt("XML:com.adobe.xmp", xml)
            out = io.BytesIO()
            Image.new("RGB", (80, 40), "green").save(out, "PNG", pnginfo=info)
            result = lib.inspect({"filename":"scene.png"}, out.getvalue())
            self.assertEqual(result["suggestions"]["title"], "Landscape title")
            self.assertEqual(result["sources"]["description"], "XMP")
            exif = Image.Exif(); exif[274] = 6
            rotated = io.BytesIO()
            Image.new("RGB", (80, 40), "green").save(rotated, "JPEG", exif=exif)
            result = lib.inspect({"filename":"rotated.jpg"}, rotated.getvalue())
            self.assertEqual((result["facts"]["display_width"], result["facts"]["display_height"]), (40, 80))

    def test_generated_embedded_and_sidecar_review(self):
        with tempfile.TemporaryDirectory() as temp:
            lib = Library(temp)
            data = png({"Title":"Embedded title", "Description":"A test scene",
                        "Keywords":"scene, teal", "parameters":"steps: 24"})
            fields = {"filename":"fallback.png", "sidecars":[{"name":"fallback.json",
                "data":base64.b64encode(b'{"title":"Side title","seed":42}').decode()}]}
            result = lib.inspect(fields, data)
            self.assertEqual(result["suggestions"]["title"], "Embedded title")
            self.assertEqual(result["suggestions"]["description"], "A test scene")
            self.assertEqual(result["suggestions"]["tags"], ["scene", "teal"])
            self.assertEqual(result["suggestions"]["origin"], "generated")
            self.assertEqual(result["sources"]["title"], "embedded text")
            self.assertEqual(lib.assets()["total"], 0)
            asset = lib.register({**fields, "title":"Reviewed title", "origin":"generated",
                "purpose":"reference", "expected_sha256":result["facts"]["sha256"],
                "provenance":{"seed":42}}, data)
            self.assertEqual(asset["source_metadata"]["sidecars"][0]["raw"], '{"title":"Side title","seed":42}')
            self.assertEqual(asset["purpose"], "reference")
            self.assertEqual(lib.inspect(fields, data)["duplicate_id"], asset["id"])
            updated = lib.update_asset(asset["id"], {"origin":"other", "purpose":"production", "provenance":{"note":"reviewed"}})
            self.assertEqual(updated["source_metadata"], asset["source_metadata"])
            self.assertEqual(updated["provenance"]["note"], "reviewed")

    def test_photo_exif_missing_metadata_and_read_only_link(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp) / "Portraits"; root.mkdir()
            photo = root / "summer_portrait.jpg"
            exif = Image.Exif(); exif[271] = "Camera Co"; exif[272] = "Model 1"; exif[270] = "Camera caption"
            Image.new("RGB", (70, 50), "red").save(photo, exif=exif)
            original = photo.read_bytes()
            (root / "summer_portrait.xmp").write_text(
                '<rdf:RDF xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#" xmlns:dc="http://purl.org/dc/elements/1.1/">'
                '<dc:title>Portrait title</dc:title><dc:subject>family</dc:subject></rdf:RDF>', encoding="utf-8")
            lib = Library(Path(temp) / "data", {"photos":root})
            result = lib.inspect({"root":"photos", "path":photo.name})
            self.assertEqual(result["suggestions"]["title"], "Camera caption")
            self.assertEqual(result["suggestions"]["tags"], ["family"])
            self.assertEqual(result["suggestions"]["origin"], "photograph")
            lib.register({"root":"photos", "path":photo.name, "title":"Reviewed",
                          "origin":"photograph", "expected_sha256":result["facts"]["sha256"]})
            self.assertEqual(photo.read_bytes(), original)
            bare = lib.inspect({"filename":"summer_portrait.png", "directory":"Portraits"}, png())
            self.assertEqual(bare["suggestions"]["title"], "summer portrait")
            self.assertEqual(bare["sources"]["title"], "suggestion")
            self.assertEqual(bare["suggestions"]["tags"], ["Portraits"])
            self.assertEqual(bare["suggestions"]["description"], "summer portrait · Portraits")
            self.assertEqual(bare["suggestions"]["provenance"]["source_filename"], "summer_portrait.png")
            with self.assertRaises(Conflict):
                lib.register({"title":"Changed", "origin":"other", "expected_sha256":"wrong"}, png())

    def test_v1_migration(self):
        with tempfile.TemporaryDirectory() as temp:
            db = sqlite3.connect(Path(temp) / "catalogue.sqlite3")
            db.executescript(SCHEMA)
            db.execute("PRAGMA user_version=1")
            db.execute("INSERT INTO assets VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                ("id","hash","production","Old","", "[]","{}",0,None,"file.png","image/png",1,1,"then"))
            db.commit(); db.close()
            item = Library(temp).asset("id")
            self.assertEqual((item["origin"], item["purpose"]), ("other","production"))
            self.assertEqual(item["source_metadata"], {})
