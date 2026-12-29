import re
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

from vrl.characters import _slots


class CharacterGuideTests(unittest.TestCase):
    def test_sprite_covers_default_slots_and_preserves_aspect(self):
        html = (Path(__file__).resolve().parents[1] / "vrl/web/index.html").read_text(encoding="utf-8")
        sprite = ET.fromstring(re.search(r'<svg\b[^>]*character-guide-sprite.*?</svg>', html, re.S)[0])
        symbols = {s.attrib["id"]: s for s in sprite.iter() if s.tag.endswith("symbol")}
        slots = _slots()
        self.assertEqual(len(slots), 15)
        for slot in slots:
            with self.subTest(slot=slot["key"]):
                symbol = symbols["cg-" + slot["key"]]
                _, _, w, h = map(float, symbol.attrib["viewBox"].split())
                self.assertAlmostEqual(w / h, slot["width"] / slot["height"])
        for node in sprite.iter():
            if node.tag.endswith("use"):
                self.assertIn(node.attrib["href"][1:], symbols)
        for key in ("face-right45", "face-right", "half-right45"):
            use = next(iter(symbols["cg-" + key]))
            self.assertIn("scale(-1 1)", use.attrib["transform"])
