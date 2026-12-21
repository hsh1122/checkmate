import unittest
from unittest.mock import patch

import model
from requirements import extract_rules, EXAMPLE
from server import api, BASE


class TestWorkflow(unittest.TestCase):
    sources = [dict(name="requirements.txt", text=EXAMPLE)]

    def test_extract(self):
        rules = extract_rules(self.sources)
        self.assertEqual([r["threshold"] for r in rules], [20, 3, 2, 5, 2, 0, 0, 0])
        self.assertTrue(all(r["enabled"] and r["sources"] for r in rules))

    def test_section_context(self):
        hits = model.search_report(
            "2.1 技术选型\n相比云端模型，采用本地模型更便于保密。", "技术 理由"
        )
        self.assertIn("相比云端", hits[0]["text"])

    def test_conflict(self):
        rules = extract_rules(
            [
                dict(name="任务书", text="参考文献不少于 5 条。"),
                dict(name="模板", text="至少 6 篇参考文献。"),
            ]
        )
        self.assertTrue(rules[0]["conflict"])
        self.assertFalse(rules[0]["enabled"])

    def test_nearby_count(self):
        rules = extract_rules(
            [dict(name="要求", text="至少 1 张结果图和失败案例分析。分析至少 2 个失败案例。")]
        )
        self.assertTrue(rules[0]["enabled"])
        self.assertEqual(rules[0]["threshold"], 2)

    @patch("model.available", return_value=False)
    def test_offline(self, _):
        data = dict(
            sources=self.sources,
            report=(BASE / "example.txt").read_text(encoding="utf8"),
            choices={r["id"]: r["threshold"] for r in extract_rules(self.sources)},
        )
        result = api("/api/audit", data)
        self.assertEqual(
            {r["id"] for r in result["items"] if r["status"] == "fail"},
            {"references", "github", "failures"},
        )
        self.assertEqual(result["items"][-1]["status"], "review")
        data["choices"] = dict(samples=30)
        item = api("/api/audit", data)["items"][0]
        self.assertTrue(item["edited"])
        self.assertEqual(item["status"], "fail")
        out = api("/api/ask", dict(sources=self.sources, question="参考文献几篇？"))
        self.assertFalse(out["generated"])
        self.assertIn("5 条", out["sources"][0]["text"])

    @patch("model.available", return_value=True)
    @patch("model.chat")
    def test_missing_evidence(self, chat, _):
        chat.side_effect = [
            {
                "tool_calls": [
                    {"function": {"name": "search_report", "arguments": {"query": "选型"}}}
                ]
            },
            {"content": '{"evidence":5, "status":"pass","advice":"","detail":"已说明"}'},
        ]
        item = model.semantic_check("我们采用了本地技术方案。", "选型", {})
        self.assertEqual(item["status"], "review")
        self.assertTrue(item["called"])
