import json
import tempfile
import unittest
from pathlib import Path
from PIL import Image
from pixelasset_mcp.core import Workspace, create_character, edit_character, render_animation, render_effect, effect_frames, inspect_motion

class PixelAssetTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.ws = Workspace(self.tmp.name)
    def tearDown(self):
        self.tmp.cleanup()
    def test_character_revision_and_motion(self):
        c = create_character(self.ws, name="Test mage", size=64)
        original = self.ws.dna(c["asset_id"])
        revised = edit_character(self.ws,c["asset_id"],{"colors":{"cloth":"#803040"}},64)
        self.assertNotEqual(c["asset_id"], revised["asset_id"])
        self.assertEqual(original.seed, self.ws.dna(revised["asset_id"]).seed)
        self.assertEqual(self.ws.dna(revised["asset_id"]).colors["cloth"],"#803040")
        report = inspect_motion(self.ws,c["asset_id"],"Relaxed walk")
        self.assertEqual(report["samples"],17)
        clip = render_animation(self.ws,c["asset_id"],"Relaxed walk",frames=4,size=64)
        with Image.open(self.ws.file(clip["asset_id"],"sheet.png")) as image:
            self.assertEqual(image.mode,"RGBA")
        metadata=json.loads(self.ws.file(clip["asset_id"],"animation.json").read_text())
        self.assertEqual(metadata["frame_count"],4)
    def test_effects_and_determinism(self):
        for kind in ("fire","lightning","shield","burst"):
            a=effect_frames(kind,64,5,"#FF8030",139,1)
            b=effect_frames(kind,64,5,"#FF8030",139,1)
            self.assertEqual([im.tobytes() for im in a],[im.tobytes() for im in b])
            self.assertTrue(a[2].getbbox())
        e=render_effect(self.ws,"fire",frames=5,size=64)
        self.assertEqual(e["frames"],5)
        self.assertTrue(self.ws.file(e["asset_id"],"sheet.png").exists())
    def test_path_and_limits(self):
        for bad in ("../outside","/tmp","x"*32):
            with self.assertRaises(ValueError):
                self.ws.folder(bad)
        with self.assertRaises(ValueError):
            render_effect(self.ws,"fire",frames=100)
        with self.assertRaises(ValueError):
            create_character(self.ws,name="bad",size=1024)

if __name__ == "__main__":
    unittest.main()
