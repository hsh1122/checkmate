"""Regression tests for textual evidence. These are not scored evaluation data."""

import unittest

from checks import run_check


class CheckTests(unittest.TestCase):
    def check(self, tool, text, expected, threshold=0):
        result = run_check(tool, text, threshold)
        self.assertEqual(result["status"], expected, result)
        self.assertEqual(set(result), {"status", "detail", "evidence", "advice"})
        self.assertEqual(bool(result["advice"]), expected != "pass")
        for line in result["evidence"].splitlines():
            self.assertIn(line, text)
        return result

    def test_empty_template(self):
        text = """封面 https://github.com/<用户名>/<仓库名>
三、评测与结果分析
评测集不少于 20 条。请写出至少 3 个指标，如准确率、召回率、F1。
分析至少 2 个失败案例，列出至少 2 条提示词。
五、AI 使用声明
写明所用 AI 工具及版本，未使用请写“未使用 AI 工具”。
回答：
本人承诺：没有伪造数据。
六、参考文献
格式示例：作者. 题名[EB/OL].
附录 A
https://github.com/用户名/仓库名"""
        for tool in ("prompts", "github", "ai", "samples", "metrics", "references", "failures"):
            with self.subTest(tool=tool):
                self.assertNotEqual(run_check(tool, text, 1)["status"], "pass")

    def test_samples(self):
        for text in (
            "自建评测集共 20 条样本，其中 8 条正常。",
            "本次编写了二十一条测试用例。",
            "评测样本总数为 ２５",
            "评测集规模：30",
            "样本量为 20",
        ):
            with self.subTest(text=text):
                self.check("samples", text, "pass")
        self.check("samples", "评测集中共 19 条样本。".replace("集中", "集"), "fail")
        self.check("samples", "评测集约 20–25 条", "review")
        self.check("samples", "测试集有 20 条，评测集有 24 条。", "review")
        self.check("samples", "准确率为 98%，耗时 20 秒", "review")

    def test_metrics(self):
        self.check("metrics", "评测指标：F1、召回率（Recall）、平均响应时间", "pass")
        self.check("metrics", "评测指标：F1、召回率（Recall）、查全率", "fail")
        self.check("metrics", "三、评测与结果分析\n1. 准确率\n2. 耗时\n3. Token 成本", "pass")
        self.check("metrics", "系统设计\n优化了准确率、召回率、耗时。", "review")

    def test_bibliography(self):
        text = """[3] 行内标注
六、参考文献
[1] 李某. 测试文章.
[2] 张某. 另一本书.
[2] 张某. 另一本书.
[3] 待填写
附录 A
[4] 评测数据"""
        self.check("references", text, "pass", 2)
        self.check("references", text, "fail", 3)
        self.check("references", "参考文献\n来自某文献", "review", 1)
        self.check("references", "## 参考文献\n甲. 文献[M].\n乙. 数据[DB/OL].", "pass", 2)

    def test_prompt_labels(self):
        self.check("prompts", "代表性提示词一：核对文献数量\nPrompt 2:\n给出流程建议", "pass")
        self.check("prompts", "提示词 1：\n提示词 2：待填写", "fail", 1)
        self.check("prompts", "提示词 1：\n提示词 2：请检查实现", "fail")
        self.check("prompts", "列出 2 条提示词及核验过程。", "fail")

    def test_failure_labels(self):
        self.check("failures", "失败案例一：未检出\n失败案例 2：误报", "pass")
        self.check("failures", "失败案例分析\n1. 查询超时\n2. 输出截断", "pass")
        self.check("failures", "失败案例 1：遗漏\n失败案例一：重复", "fail")
        self.check("failures", "请给出 2 个失败案例。", "fail")

    def test_ai(self):
        self.check("ai", "AI 使用声明：本次未使用 AI 工具。", "pass")
        self.check("ai", "五、AI 使用声明\n工具：Codex\n辅助设计测试用例。", "pass")
        self.check("ai", "AI 使用声明\n回答：\n六、参考文献\n[1] 文本生成", "fail")
        self.check("ai", "AI 使用声明\nCodex", "review")

    def test_github(self):
        cover = "封面 https://github.com/Li/homework.git\n"
        appendix = "附录 A\nhttps://github.com/li/Homework/"
        self.check("github", cover + appendix, "pass")
        self.check("github", cover + appendix + "\nhttps://github.com/li/extras", "review")
        self.check("github", cover + appendix.replace("Homework", "other"), "fail")
        self.check(
            "github", "六、参考文献\n[1] https://github.com/li/Homework\n" + appendix, "fail"
        )
        self.check("github", cover * 2, "fail")

    def test_unknown_check(self):
        with self.assertRaises(ValueError):
            run_check("unsupported", "内容")
