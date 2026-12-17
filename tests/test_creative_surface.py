import unittest
import numpy as np
from studio.volume.design.geometry import SurfacePlacement, surface_place, Compose, tessellate


class SurfaceTests(unittest.TestCase):
    def setUp(self):
        self.target = np.array([[-5,0,-5],[5,0,-5],[5,0,5],[-5,0,5]],float)
        self.faces = np.array([[0,1,2],[0,2,3]])
        self.piece = np.array([[-1,0,-1],[1,0,-1],[1,2,1]],float)

    def test_gap_and_alignment(self):
        p = SurfacePlacement(target=0,origin=(0,10,0),direction=(0,-1,0),gap=0.5)
        v = surface_place(self.piece,self.target,self.faces,p)
        self.assertAlmostEqual(v[:,1].min(),0.5)
        self.assertAlmostEqual(v[:,1].max(),2.5)

    def test_missed_surface(self):
        p = SurfacePlacement(target=0,origin=(20,10,0),direction=(0,-1,0))
        with self.assertRaises(ValueError):
            surface_place(self.piece,self.target,self.faces,p)

    def test_invalid_direction(self):
        p = SurfacePlacement(target=0,origin=(0,10,0),direction=(0,0,0))
        with self.assertRaises(ValueError):
            surface_place(self.piece,self.target,self.faces,p)

    def test_composed_attachment(self):
        shape={"op":"loft","rings":[[0,2,2,0,0,0],[4,2,2,0,0,0]]}
        solid=Compose(op="compose",pieces=[{"shape":shape},{"shape":shape,"surface":{"target":0,"origin":[0,10,0],"direction":[0,-1,0],"gap":1}}])
        v,f=tessellate(solid)
        self.assertAlmostEqual(v[:,1].max(),9)
        self.assertTrue(np.isfinite(v).all())


if __name__ == "__main__":
    unittest.main()
