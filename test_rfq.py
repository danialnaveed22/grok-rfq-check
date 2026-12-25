import io
import json
import os
import unittest
from unittest.mock import patch
import rfq


def sample():
    return {"lines": [{"id": k, "factors": f, "unit": u}
                      for k, (f, u) in rfq.EXPECTED.items()]}


class TestRFQ(unittest.TestCase):
    def test_dispositions(self):
        matches = {k for k, v in rfq.EXPECTED.items() if rfq.reconcile(k, *v)[0] == "MATCH"}
        self.assertEqual(matches, {"A", "E", "F", "H"})

    def test_nested_arabic(self):
        self.assertIn("1800 piece", rfq.reconcile("A", [3, 12, 50], "piece")[1])

    def test_quantity_mismatch(self):
        self.assertIn("120 pair(s), offered 12", rfq.reconcile("C", [12, 10], "pair")[1])

    def test_no_pair_conversion(self):
        self.assertIn("offer uses pair", rfq.reconcile("D", [120], "piece")[1])

    def test_no_invented_pack(self):
        self.assertEqual(rfq.reconcile("B", [3, 12, 50], "piece")[0], "HOLD")

    def test_missing_pack(self):
        self.assertIn("missing", rfq.reconcile("B", [3, 12, 0], "piece")[1])

    def test_incomplete_or_duplicate(self):
        for change in ("duplicate", "missing"):
            data = sample()
            if change == "missing":
                data["lines"].pop()
            else:
                data["lines"].append(data["lines"][0])
            with self.assertRaises(ValueError):
                rfq.validate(data)

    def test_invalid_factors(self):
        for invalid in ([], [True], [-1], ["50"], [1.5]):
            data = sample()
            data["lines"][0]["factors"] = invalid
            with self.assertRaises(ValueError):
                rfq.validate(data)

    @patch.dict(os.environ, {"XAI_API_KEY": "test-only"})
    @patch("rfq.urlopen")
    def test_api_contract(self, request):
        response = {"status": "completed", "output": [{"type": "reasoning"},
                    {"type": "message", "content": [
                        {"type": "output_text", "text": json.dumps(sample())}]}]}
        request.return_value = io.BytesIO(json.dumps(response).encode())
        self.assertEqual(rfq.validate(rfq.extract()), rfq.EXPECTED)
        req = request.call_args.args[0]
        payload = json.loads(req.data)
        self.assertEqual(req.full_url, "https://api.grok.com/v1/responses")
        self.assertEqual(json.loads(payload["input"][1]["content"]), rfq.LINES)
        self.assertFalse(payload["store"])
        self.assertEqual(payload["text"]["format"]["schema"], rfq.SCHEMA)

    @patch.dict(os.environ, {"XAI_API_KEY": "test-only"})
    @patch("rfq.urlopen")
    def test_incomplete_response(self, request):
        request.return_value = io.BytesIO(b'{"status":"incomplete"}')
        with self.assertRaises(ValueError):
            rfq.extract()


if __name__ == "__main__":
    unittest.main()
