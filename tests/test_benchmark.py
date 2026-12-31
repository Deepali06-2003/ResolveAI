import unittest
from benchmark import metrics,latency,correct,evaluate,report


class BenchmarkTests(unittest.TestCase):
    def test_two_hits(self):
        m=metrics(["b","a","d","c"],["a","c"])
        self.assertEqual(m,{"P@1":0,"R@1":0,"P@3":1/3,"R@3":.5,"MRR":.5})

    def test_excluded(self):
        self.assertEqual(metrics(["b","a","d"],[]),{})

    def test_invalid(self):
        for ids in (["a","b","b"],["b","c","d"]):
            with self.assertRaises(ValueError):
                metrics(ids,["a"])

    def test_p95(self):
        self.assertEqual(latency(list(range(1,21))),dict(median_ms=10.5,p95_ms=19))

    def test_wrong_citation(self):
        result=dict(status="supported",validation=dict(sources=[dict(filename="ad",value="14 days")]))
        self.assertFalse(correct(result,["policy"],["14 days"]))

    def test_smoke(self):
        run=evaluate(1)
        self.assertEqual(len(run["questions"]),31)
        self.assertEqual(len(run["drafts"]),20)
        self.assertEqual(sum(bool(r["gold"]) for r in run["questions"]),25)
        for q in run["questions"]:
            self.assertEqual(set(q["dense"]["ids"]),set(q["hybrid"]["ids"]))
        self.assertIn("Inspect draft decisions",report(run))
