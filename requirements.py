"""Map course requirements to supported checks. Keep the evidence alongside every rule."""

import re
import math
from collections import Counter

# A small, curated vocabulary for this course. No thresholds are assumed for unknown tasks.
CATALOG = {
    "samples": ("评测样本量", "条", r"评测样本|评测集|测试样本|测试用例"),
    "metrics": ("可计算指标", "个", r"(?:可计算|评测|评价|评估)指标|指标"),
    "failures": ("失败案例", "个", r"失败案例|失败用例"),
    "references": ("参考文献", "条", r"参考文献|文献、数据集|文献"),
    "prompts": ("代表性提示词", "条", r"提示词|[Pp]rompt"),
    "github": ("仓库链接一致性", "", r"(?i:github)|仓库链接"),
    "ai": ("AI 使用声明", "", r"(?i:AI)\s*(?:工具)?使用声明|人工智能使用声明"),
    "semantic": ("技术选型与取舍", "", r"备选方案|替代方案|方案的取舍"),
}

# Standalone example when teacher files are not available. These are paraphrased requirements.
EXAMPLE = """自建不少于 20 条评测样本，覆盖正常、边界和失败情形。
定义至少 3 个可计算指标，进行至少一组对照实验。
分析至少 2 个失败案例，说明原因和改进思路。
参考文献不少于 5 条，引用格式采用 GB/T 7714。
AI 使用声明须写明分工和核验过程，并列出至少 2 条代表性提示词。
封面和附录 A 的 GitHub 仓库链接必须一致，并确保公开可访问。
说明技术选型理由，分析至少一项备选方案的取舍。
报告建议 8–15 页。截止时间以学习通通知为准。"""

MINIMUM = re.compile(
    r"(?:不少于|至少|不低于|最少|不小于|≥|>=)\s*(\d{1,5}|[一二两三四五六七八九十])\s*(?:个|条|组|篇|项|种|例|份)?"
)
NUM = {c: i for i, c in enumerate("零一二三四五六七八九十")}
NUM["两"] = 2


def passages(sources):
    for source in sources:
        for index, line in enumerate(source["text"].splitlines(), 1):
            line = line.strip()
            if not line:
                continue
            for sentence in re.split(r"(?<=[。！？；])", line):
                for i in range(0, len(sentence), 460):
                    text = sentence[i : i + 460].strip()
                    if len(text) > 1:
                        yield {"source": source["name"], "line": index, "text": text}


def extract_rules(sources):
    found = {}
    for p in passages(sources):
        for key, (title, unit, pattern) in CATALOG.items():
            text = p["text"]
            anchor = re.search(pattern, text)
            if not anchor:
                continue
            threshold = 0
            if unit:
                # Tie each number to its own noun, never to the next clause.
                values = []
                for n in MINIMUM.finditer(text):
                    if re.search(r"\d\s*$", n[0]) and n.end() < anchor.start():
                        continue
                    middle = text[min(n.end(), anchor.end()) : max(n.start(), anchor.start())]
                    if len(middle) > 15 or re.search(
                        r"[，。；,、]|提示词|指标|样本|案例|组对照|组实验|方案|文献", middle
                    ):
                        continue
                    raw = n[1]
                    values.append((len(middle), int(raw) if raw.isdigit() else NUM[raw]))
                if not values:
                    continue
                threshold = min(values)[1]
            elif key == "github" and not re.search("封面|附录", text):
                continue
            elif key == "ai" and len(text) < 8:
                continue
            item = found.setdefault(
                key,
                dict(
                    id=key,
                    title=title,
                    unit=unit,
                    threshold=threshold,
                    sources=[],
                    conflict=False,
                    enabled=True,
                ),
            )
            if item["threshold"] != threshold:
                item.update(conflict=True, enabled=False)
            if not any(x["text"] == text for x in item["sources"]):
                item["sources"].append(p)
    result = []
    for key in CATALOG:
        if key not in found:
            continue
        item = found[key]
        item["sources"].sort(
            key=lambda p: ("一致" not in p["text"], "附录" not in p["text"], -len(p["text"]))
        )
        item["sources"] = item["sources"][:4]
        if key == "semantic":
            item["question"] = "报告是否说明选用某项技术的理由，并与至少一种具体备选方案比较取舍？"
        result.append(item)
    return result


def terms(text):
    for word in re.findall(r"[a-z0-9]+|[\u4e00-\u9fff]+", text.lower()):
        if re.match(r"[a-z0-9]", word):
            yield word
        else:
            yield from (word[i : i + 2] for i in range(len(word) - 1))


def retrieve(sources, query, limit=5):
    """IDF-weighted Chinese bigram search. Always return original text with line references."""
    aliases = {
        "多少篇": "文献",
        "截止": "截止时间",
        "交作业": "提交",
        "最晚": "截止时间",
        "文献": "参考文献",
        "提示词": "代表性提示词",
        "何时": "时间",
        "几页": "报告 页",
        "样本": "评测样本",
        "选型": "选型 备选 取舍 相比 相较 采用 选择 放弃 对比",
    }
    query += " " + " ".join(extra for key, extra in aliases.items() if key in query)
    q = Counter(terms(query))
    docs = list(passages(sources))
    matches = [set(terms(d["text"])) & q.keys() for d in docs]
    freq = Counter(term for m in matches for term in m)

    def score(i):
        return sum(min(3, q[t]) * math.log(1 + len(docs) / freq[t]) for t in sorted(matches[i])) / (
            1 + len(docs[i]["text"]) / 450
        )

    ranked = sorted((i for i in range(len(docs)) if matches[i]), key=score, reverse=True)
    return [docs[i] for i in ranked[:limit]]
