import unittest
import numpy as np
from studio.volume.design.collision import overlap_pairs

class CollisionTests(unittest.TestCase):
    def test_overlap(self):
        bounds=[("a",np.zeros(3),np.ones(3)),("b",np.full(3,.5),np.full(3,2)),("c",np.full(3,3),np.full(3,4))]
        pairs=overlap_pairs(bounds)
        self.assertEqual(len(pairs),1)
        self.assertEqual(pairs[0]["components"],["a","b"])
        self.assertAlmostEqual(pairs[0]["box_overlap_cm3"],.125)

    def test_touching(self):
        self.assertEqual(overlap_pairs([("a",np.zeros(3),np.ones(3)),("b",np.ones(3),np.full(3,2))]),[])

    def test_invalid_tolerance(self):
        with self.assertRaises(ValueError):
            overlap_pairs([],float("nan"))
