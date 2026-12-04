import tempfile
import unittest
from pixelasset_mcp.core import Workspace, render_animation
from pixelasset_mcp.design import create_design, inspect_design, patch_design, adjust_component, adjust_lighting

class CreativeDesignTests(unittest.TestCase):
    def test_original_geometry_and_revision(self):
        with tempfile.TemporaryDirectory() as root:
            ws=Workspace(root)
            base=create_design(ws,template=0,size=64,finish_template=False)
            aid=base["asset_id"]
            self.assertTrue(ws.file(aid,"design-sheet.png").is_file())
            data=inspect_design(ws,aid)
            self.assertIn("spine",data["joints"])
            p={"materials":{"ruby":{"color":"#C42F60","emission":0.4}},
                "upsert":[{"id":"custom-crystal","layer":"equipment","attachment":"Rhand",
                    "material":"ruby","geometry":{"op":"extrude","profile":[[-3,-4],[3,-4],[0,8]],"depth":2},
                    "transform":{"translate":[0,5,12]}}]}
            new=patch_design(ws,aid,p,64)
            nid=new["asset_id"]
            self.assertNotEqual(nid,aid)
            self.assertNotIn("custom-crystal",[c.id for c in ws.dna(aid).components])
            self.assertEqual(inspect_design(ws,nid,"custom-crystal")["material"]["color"],"#C42F60")
            moved=adjust_component(ws,nid,"custom-crystal",{"transform":{"translate":[0,8,12]}},64)
            self.assertEqual(inspect_design(ws,moved["asset_id"],"custom-crystal")["component"]["transform"]["translate"],[0,8,12])
            lit=adjust_lighting(ws,moved["asset_id"],{"rim":0.8},64)
            self.assertEqual(ws.dna(lit["asset_id"]).rim,0.8)
            anim=render_animation(ws,lit["asset_id"],"Relaxed walk",frames=4,size=64)
            self.assertTrue(ws.file(anim["asset_id"],"sheet.png").is_file())
            with self.assertRaises(ValueError):
                patch_design(ws,aid,{"upsert":[p["upsert"][0]|{"material":"missing"}]},64)
    def test_original_draft_without_template(self):
        with tempfile.TemporaryDirectory() as root:
            ws=Workspace(root)
            draft={"name":"Crystal sentinel","blueprint":{"brief":"Crystal sentinel","silhouette":"Tall angular","personality":"Alert","signature":"Crystal","palette":["#384C70","#A9DFF5"],"target":64},
                "silhouette":[{"id":"crown","layer":"ornament","attachment":"head","material":"enamel",
                    "geometry":{"op":"extrude","profile":[[-6,0],[6,0],[0,10]],"depth":2},"transform":{"translate":[0,24,0]}}]}
            c=create_design(ws,draft=draft,size=64)
            self.assertIn("crown",[p.id for p in ws.dna(c["asset_id"]).components])

if __name__=="__main__":
    unittest.main()
