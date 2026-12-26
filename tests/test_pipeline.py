import importlib.util
from pathlib import Path
import tempfile
import unittest
from datetime import datetime, timezone

spec = importlib.util.spec_from_file_location("pipeline", Path(__file__).resolve().parents[1]/"scripts/train_and_predict.py")
pipeline = importlib.util.module_from_spec(spec)
spec.loader.exec_module(pipeline)


class PipelineTests(unittest.TestCase):
    def test_missing_and_aliases(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory)/"occupancy.csv"
            self.assertEqual(pipeline.read_rows(path), [])
            path.write_text("observed_at,wing_id,floor,occupied,capacity\n"
                            "2027-01-01T10:00:00Z,l1_west,1,10,20\n"
                            "2027-01-01T10:00:00Z,l1_west,1,10,20\n"
                            "2027-01-01T11:00:00Z,l1_west,1,25,20\n", encoding="utf8")
            rows = pipeline.read_rows(path)
            self.assertEqual(len(rows), 1)
            self.assertEqual(pipeline.train(rows, ["l1_west"], pipeline.calendar())[1], "cold_start")

    def test_baseline_order(self):
        q10,q50,q90,p = pipeline.baseline(datetime(2027,5,10,12,tzinfo=timezone.utc), pipeline.calendar())
        self.assertTrue(0 <= q10 <= q50 <= q90 <= 1)
        self.assertTrue(0 <= p <= 1)


if __name__ == "__main__":
    unittest.main()
