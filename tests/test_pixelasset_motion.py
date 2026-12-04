import tempfile
import unittest
import io
from PIL import Image
from pixelasset_mcp.core import Workspace,create_character
from pixelasset_mcp.motion import create_motion,edit_motion,inspect_motion_draft,preview_motion,render_motion

class MotionTests(unittest.TestCase):
    def test_revision_and_render(self):
        with tempfile.TemporaryDirectory() as root:
            ws=Workspace(root)
            c=create_character(ws,name="Motion Mage",size=64)
            original=create_motion(ws,c["asset_id"],"Spell casting",size=64)
            mid=original["asset_id"]
            prior=inspect_motion_draft(ws,mid)
            revised=edit_motion(ws,mid,{"beats":[{"index":1,"changes":{"torso":[12,0,0]}}],
                "score_changes":{"duration":1.5,"controls":{"anticipation":1.2}},
                "art_changes":{"expression":"Powerful","element":"lightning"}},64)
            rid=revised["asset_id"]
            current=inspect_motion_draft(ws,rid)
            self.assertEqual(current["score"]["beats"][1]["torso"],[12,0,0])
            self.assertEqual(current["art"]["expression"],"Powerful")
            self.assertEqual(prior,inspect_motion_draft(ws,mid))
            for rig in (False,True):
                with Image.open(io.BytesIO(preview_motion(ws,rid,[0,.5,1],64,rig=rig))) as im:
                    self.assertEqual(im.size,(192,64))
                    self.assertTrue(im.getbbox())
            clip=render_motion(ws,rid,frames=6,size=64)
            self.assertEqual(clip["fps"],4)
            self.assertTrue(ws.file(clip["asset_id"],"motion-draft.json").is_file())
            with self.assertRaises(ValueError):
                edit_motion(ws,rid,{"remove":[0]},64)
    def test_custom_score_and_loop_validation(self):
        with tempfile.TemporaryDirectory() as root:
            ws=Workspace(root)
            c=create_character(ws,name="Custom",size=64)
            score={"action":"Custom flourish","duration":1,"beats":[{"t":0,"phase":"rest"},{"t":.5,"phase":"reach","right":[10,-15,30]},{"t":1,"phase":"rest"}],"periodic":True}
            m=create_motion(ws,c["asset_id"],score=score,size=64)
            with self.assertRaises(ValueError):
                edit_motion(ws,m["asset_id"],{"beats":[{"index":0,"changes":{"support":.5}}]},64)
            new=edit_motion(ws,m["asset_id"],{"insert":[{"t":.25,"phase":"prepare","root":[0,-8,0]}]},64)
            self.assertEqual(new["beat_count"],4)

if __name__=="__main__":
    unittest.main()
