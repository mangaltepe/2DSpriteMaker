import tempfile
import unittest
from pixelasset_mcp.core import Workspace
from pixelasset_mcp.benchmark import evaluate,template,EXPECTED_COUNTS
from pixelasset_mcp.vfx import create_effect,edit_effect

class BenchmarkTests(unittest.TestCase):
    def test_missing_outputs_are_not_credited(self):
        with tempfile.TemporaryDirectory() as root:
            report=evaluate(Workspace(root),template())
            self.assertEqual(report["technical_passed"],0)
            self.assertEqual(report["technical_possible"],sum(EXPECTED_COUNTS.values()))
            self.assertIsNone(report["visual_score"])
            self.assertFalse(report["all_passed"])
    def test_effect_contract_and_wrong_revision(self):
        with tempfile.TemporaryDirectory() as root:
            ws=Workspace(root)
            base=create_effect(ws,{"name":"Amethyst nova","layers":[{"id":"core","kind":"orb","radius":.12},{"id":"ring","kind":"ring"},{"id":"sparks","kind":"particles","radius":.02}]},96,16)
            b=base["asset_id"]
            good=edit_effect(ws,b,upsert=[{"id":"core","radius":.18}],size=96,frames=16)
            m=template()
            m["tasks"]["effect"]={"base":b,"revision":good["asset_id"]}
            report=evaluate(ws,m)
            self.assertEqual(report["tasks"][2]["passed"],6)
            bad=edit_effect(ws,b,upsert=[{"id":"core","radius":.18},{"id":"ring","radius":.3}],size=96,frames=16)
            m["tasks"]["effect"]["revision"]=bad["asset_id"]
            self.assertLess(evaluate(ws,m)["tasks"][2]["passed"],6)

if __name__=="__main__":
    unittest.main()
