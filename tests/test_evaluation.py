"""Invariants for the controlled evaluation. No model or network required."""
import contextlib
import io
import json
import unittest
from collections import Counter
from unittest.mock import patch

import evaluate as ev


class EvaluationTests(unittest.TestCase):
    def test_balanced_set_with_preassigned_expectations(self):
        cases = ev.load_cases()
        self.assertEqual(len(cases), 24)
        self.assertEqual(len({c["text"] for c in cases}), 24)
        self.assertEqual(Counter(c["expected"] for c in cases), {"pass": 12, "review": 5, "fail": 7})
        self.assertTrue(all(not r["conflict"] for r in ev.RULES.values()))

    def test_focused_does_not_ask_about_control_experiment(self):
        with patch.object(ev.model, "chat", return_value={"content": '{"status":"pass","detail":"ok"}'}) as chat:
            ev.direct(ev.RULES["metrics"], "评测结果", focused=True)
            question = chat.call_args.args[0][-1]["content"]
            self.assertNotIn("对照实验", question)
            self.assertIn("至少 3 个", question)

    def test_score_denominators(self):
        cases = ev.load_cases()
        rows = []
        for c in cases:
            status = "fail" if c["expected"] == "pass" else c["expected"]
            record = {"status": status, "detail": "test", "seconds": 1, "usage": {"input": 1, "output": 1}}
            rows.append({"id": c["id"], **dict.fromkeys(ev.ARMS, record)})
        data = {"cases_sha256": ev.hashlib.sha256(ev.CASES.read_bytes()).hexdigest(), "rows": rows}
        with contextlib.redirect_stdout(io.StringIO()) as stream:
            ev.score(cases, data)
        for part in ["12/24", "7/7", "12/12", "1.000 秒", "2.00 tokens"]:
            self.assertEqual(stream.getvalue().count(part), len(ev.ARMS))

    def test_archive_rescores_and_mismatched_ids_are_rejected(self):
        data = json.loads((ev.BASE / "results.json").read_text(encoding="utf-8"))
        cases = ev.load_cases()
        with contextlib.redirect_stdout(io.StringIO()):
            ev.score(cases, data)
        data["rows"][0]["id"] = "invalid"
        with self.assertRaises(ValueError):
            ev.score(cases, data)
