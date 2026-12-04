import io
import tempfile
import unittest
from PIL import Image
from pixelasset_mcp.core import Workspace
from pixelasset_mcp.vfx import Effect,create_effect,edit_effect,read_effect,preview_effect,render_frame
from pixelasset_mcp.review import review_asset

SPEC={"name":"Arcane nova","seed":42,"layers":[
    {"id":"halo","kind":"ring","radius":.22,"palette":["#4C2388","#BD8FFF"]},
    {"id":"core","kind":"orb","radius":.12,"blend":"add","palette":["#6030A0","#FFFFFF"]},
    {"id":"sparks","kind":"particles","radius":.035,"count":40,"speed":.5,"gravity":[0,.15]},
    {"id":"rune","kind":"arc","radius":.3,"spread":180,"spin":180},
    {"id":"lightning","kind":"bolt","origin":[.4,.8],"direction":-90,"length":.5},
    {"id":"ray","kind":"beam","origin":[.5,.5],"direction":0,"length":.3}
]}

class VFXTests(unittest.TestCase):
    def test_layered_render_revision_and_preview(self):
        with tempfile.TemporaryDirectory() as root:
            ws=Workspace(root)
            effect=create_effect(ws,SPEC,64,12)
            aid=effect["asset_id"]
            spec=read_effect(ws,aid)
            self.assertEqual(render_frame(spec,.5,64).tobytes(),render_frame(spec,.5,64).tobytes())
            self.assertTrue(all(render_frame(spec,.5,64,l.id).getbbox() for l in spec.layers))
            self.assertGreater(review_asset(ws,aid)["unique_frames"],3)
            revised=edit_effect(ws,aid,upsert=[{"id":"core","radius":.22}],remove=["ray"],size=64,frames=12)
            self.assertEqual(len(read_effect(ws,revised["asset_id"]).layers),5)
            self.assertEqual(read_effect(ws,aid).layers[1].radius,.12)
            self.assertNotEqual(render_frame(spec,.5,64).tobytes(),render_frame(read_effect(ws,revised["asset_id"]),.5,64).tobytes())
            with Image.open(io.BytesIO(preview_effect(ws,aid,[.2,.5,.8],64,"core"))) as im:
                self.assertEqual(im.size,(192,64))
                self.assertTrue(im.getbbox())
    def test_validation(self):
        with self.assertRaises(ValueError):
            Effect.model_validate({"name":"bad","layers":[{"id":"a","kind":"orb","start":.9,"end":.1}]})
        with self.assertRaises(ValueError):
            Effect.model_validate({"name":"bad","layers":[{"id":"a","kind":"orb"}]*2})
        with self.assertRaises(ValueError):
            Effect.model_validate({"name":"bad","layers":[{"id":"a","kind":"python","source":"pass"}]})

if __name__=="__main__":
    unittest.main()
