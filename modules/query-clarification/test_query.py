"""Run with python -m unittest -v from this directory."""
import unittest
from engine import query


class QueryTests(unittest.TestCase):
    def test_latest(self):
        out = query("机加池最新泥位")["output"]
        self.assertEqual(out["value"], 1.8)
        self.assertEqual(out["unit"], "m")
        self.assertTrue(out["time"].endswith("10:00:00+08:00"))

    def test_one_turn(self):
        first = query("查泥位趋势")
        self.assertEqual(first["state"], "NEED_CLARIFICATION")
        self.assertEqual(first["missing"], ["设备", "时间"])
        self.assertIsNone(first["function"])
        last = query("一号池，近30分钟", first)
        self.assertEqual(last["function"], "get_trend")
        self.assertEqual(last["output"]["n"], 31)
        self.assertEqual(last["output"]["series"][0][1], 1.65)

    def test_mean(self):
        self.assertAlmostEqual(query("机加池过去一小时的平均泥位")["output"]["value"], 1.65)

    def test_incomplete_or_conflicting(self):
        first = query("查泥位趋势")
        for extra in ("一号池", "一号池，近30分钟进水流量", "2号池，近半小时"):
            last = query(extra, first)
            self.assertEqual(last["state"], "REJECTED")
            self.assertIsNone(last["function"])

    def test_no_control(self):
        for result in (query("打开排泥阀"), query("启动排泥泵", query("查泥位趋势"))):
            self.assertEqual(result["state"], "UNSUPPORTED")
            self.assertIsNone(result["function"])

    def test_case_isolation(self):
        other = "incident-002"
        self.assertEqual(query("机加池最新泥位", case=other)["output"]["value"], 1.95)
        self.assertEqual(query("一号池，近30分钟", query("查泥位趋势"), case=other)["state"], "REJECTED")

    def test_faq(self):
        self.assertTrue(query("排泥前检查的规程")["output"]["source"].startswith("DEMO-01"))

    def test_classifier(self):
        self.assertEqual(query("机加池最新泥位", mode="逻辑回归")["intent"], "实时")


if __name__ == "__main__":
    unittest.main()
