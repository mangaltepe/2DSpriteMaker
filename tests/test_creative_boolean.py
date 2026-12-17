import unittest
import numpy as np
from studio.volume.design.geometry import Boolean, tessellate


def box(offset=0):
    return {"shape":{"op":"extrude","profile":[[0,0],[2,0],[2,2],[0,2]],"depth":2},
            "transform":{"translate":[offset,0,0]}}


def volume(v,f):
    return abs(np.einsum("ij,ij->i",v[f[:,0]],np.cross(v[f[:,1]],v[f[:,2]])).sum())/6


class BooleanTests(unittest.TestCase):
    def test_overlapping_boxes(self):
        for operation, expected in (("union",12),("difference",4),("intersection",4)):
            with self.subTest(operation=operation):
                v,f=tessellate(Boolean(op="boolean",operation=operation,operands=[box(),box(1)]))
                self.assertAlmostEqual(volume(v,f),expected,places=5)
                self.assertTrue(np.isfinite(v).all())

    def test_empty_intersection(self):
        with self.assertRaises(ValueError):
            tessellate(Boolean(op="boolean",operation="intersection",operands=[box(),box(5)]))

    def test_empty_difference(self):
        with self.assertRaises(ValueError):
            tessellate(Boolean(op="boolean",operation="difference",operands=[box(),box()]))


if __name__ == "__main__":
    unittest.main()
