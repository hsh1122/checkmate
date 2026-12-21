"""Reproduce the seven rule checks in Table 2. No Ollama or network required."""
import argparse
import csv
import sys
from pathlib import Path

from checks import run_check
from documents import parse_document
from requirements import CATALOG, EXAMPLE, extract_rules

ROOT = Path(__file__).resolve().parent
TOOLS = ("samples", "metrics", "failures", "references", "prompts", "github", "ai")
LABELS = {"pass": "通过", "fail": "未通过", "review": "待确认"}


def inputs(template):
    # Only read an actual template when explicitly supplied. Do not distribute it.
    if template is not None:
        yield "空白模板", parse_document(template.name, template.read_bytes())
    example = (ROOT / "example.txt").read_text(encoding="utf-8")
    if example.count("campus-lookup") != 1 or "campus-search" not in example:
        raise ValueError("示例中的仓库地址已改变，请核对 example.txt。")
    yield "原始示例", example
    yield "修正链接后", example.replace("campus-lookup", "campus-search", 1)


def compare(template=None):
    thresholds = {r["id"]: r["threshold"] for r in extract_rules([{"name": "课程要求示例", "text": EXAMPLE}])}
    cases = dict(inputs(template))
    rows = {}
    for key in TOOLS:
        rows[key] = [
            run_check(key, report, thresholds[key])["status"] for report in cases.values()
        ]
    return cases.keys(), rows


def main():
    parser = argparse.ArgumentParser(description="输出开发验证表格，不计算模型准确率。")
    parser.add_argument("--template", type=Path, help="可选的本地空白报告模板路径")
    args = parser.parse_args()
    try:
        names, rows = compare(args.template)
    except (OSError, ValueError) as error:
        parser.error(str(error))
    out = csv.writer(sys.stdout, lineterminator="\n")
    out.writerow(["检查项", *names])
    for key, values in rows.items():
        out.writerow([CATALOG[key][0], *(LABELS[v] for v in values)])
    columns = list(zip(*rows.values()))
    for status, label in LABELS.items():
        out.writerow([label + "项数", *(col.count(status) for col in columns)])
    changed = {key for key, values in rows.items() if values[-1] != values[-2]}
    if changed != {"github"} or rows["github"][-2:] != ["fail", "pass"]:
        parser.error("链接修正未产生预期的单项变化，请复核规则。")


if __name__ == "__main__":
    main()
