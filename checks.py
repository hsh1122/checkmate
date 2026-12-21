"""Local, read-only checks. Count explicit evidence, not instructions or inferred facts."""

import re

# Defaults match the course. Extracted or user-confirmed thresholds take priority.
DEFAULT = {"samples": 20, "metrics": 3, "references": 5, "failures": 2, "prompts": 2}
HEADING = r"^(?:#{1,6}\s*)?(?:第?[一二三四五六七八九十\d]+(?:\.\d+)*章?[.、．)）\s]+)?"
REF = re.compile(HEADING + r"(?:参考文献|References)\s*[:：]?\s*$", re.I)
APPENDIX = re.compile(HEADING + r"附录")
DECLARATION = re.compile(HEADING + r"(?:AI|人工智能)\s*(?:工具\s*)?使用声明\s*[:：]?\s*", re.I)
INSTRUCTION = re.compile(
    r"至少|不少于|不低于|最少|≥|>=|须[有写包含]|建议|计划|预期|要求|请[在写列]|举例|例如|待填|示例"
)
PLACEHOLDER = re.compile(
    r"^(?:回答|无|略|待补充|待填[写入]?|请填写.*|内容待补|此处.*|[.。…_＿\s]*)[:：]?$"
)
NUMBER = r"(?:\d{1,7}|[零一二两三四五六七八九十]{1,3})"


def _number(s):
    if s.isdigit():
        return int(s)
    digits = "零一二三四五六七八九"
    s = s.replace("两", "二")
    if len(s) == 1 and s in digits:
        return digits.index(s)
    if re.fullmatch("[一二三四五六七八九]?十[一二三四五六七八九]?", s):
        a, b = s.split("十")
        return digits.index(a or "一") * 10 + digits.index(b or "零")
    return None


def _result(status, detail, evidence, advice):
    # Keep excerpts suitable for the UI. Each line is copied from the report.
    return dict(
        status=status,
        detail=detail,
        evidence="\n".join(dict.fromkeys(line[:150] for line in evidence))[:460],
        advice="" if status == "pass" else advice,
    )


def _count(n, minimum, unit, label, lines, advice):
    return _result(
        "pass" if n >= minimum else "fail",
        f"{label} {n} {unit}，要求至少 {minimum} {unit}。",
        lines,
        advice,
    )


def _references(lines, minimum):
    advice = "在参考文献章节中逐条列出正文引用的来源，每条以 [1] 等编号开头。"
    start = next((i for i, s in enumerate(lines) if REF.match(s)), None)
    if start is None:
        return _result(
            "review" if any(re.match(r"^\[\d+\]", s) for s in lines) else "fail",
            "未定位到参考文献章节。",
            [],
            advice,
        )
    refs, unparsed = {}, []
    for s in lines[start + 1 :]:
        if APPENDIX.match(s) or re.match(HEADING + r"(?:致谢|附件|提交前核对)", s):
            break
        if re.search(r"格式示例|作者[.．]\s*题名|请在此|按\s*GB/T|^示例", s):
            continue
        label = re.match(r"^(?:[\[［【(（](\d+)[\]］】)）]|(\d+)[、.．])\s*", s)
        entry = s[label.end() :] if label else s
        if PLACEHOLDER.fullmatch(entry):
            continue
        if label:
            refs[label[1] or label[2]] = s
        elif re.search(r"\[(?:[JMDCRSPN]|EB|DB|CP)(?:/OL)?\]", s, re.I):
            refs[s] = s
        else:
            unparsed.append(s)
    if len(refs) < minimum and unparsed:
        return _result(
            "review", f"识别到 {len(refs)} 条文献，还有未能解析的段落。", unparsed[:2], advice
        )
    return _count(len(refs), minimum, "条", "识别到文献", refs.values(), advice)


SAMPLE_SIZE = re.compile(
    r"(?:(?:评测|测试|评估|评价)(?:数据)?(?:集|样本|用例|样例|案例|题目)|样本总数|样本量)"
    r"(?:\s*(?:总数|总量|共计|合计|数量|规模|大小|总计|共有|共|是|为|有|包含|包括|选取|构建|了|采用|[:：=])){0,6}"
    rf"\s*({NUMBER})(?!\d|[.．]\d|\s*[种类%％组])"
)
SAMPLE_ITEMS = re.compile(
    rf"({NUMBER})\s*[个条道份项]\s*(?:评测|测试|评估|评价)(?:样本|用例|样例|案例|数据|问题|题)"
)


def _samples(lines, minimum):
    advice = "明确写出实际评测总量，例如“自建评测集共 X 条样本”，并与评测文件核对。"
    found = {}
    for line in lines:
        for s in re.split(r"[，。,；;]", line):
            if INSTRUCTION.search(s) or re.search(
                r"每[类组]|其中|成功|失败率|仅用|分别|[~～至–-]\s*\d", s
            ):
                continue
            for pattern in (SAMPLE_SIZE, SAMPLE_ITEMS):
                for match in pattern.finditer(s):
                    n = _number(match[1])
                    if n is not None:
                        found[n] = s.strip()
    if len(found) != 1:
        detail = (
            "识别到多个不同的样本量，请确认实际总数。" if found else "未识别到明确的评测样本总数。"
        )
        return _result("review", detail, found.values(), advice)
    return _count(next(iter(found)), minimum, "条", "报告声明", found.values(), advice)


# Aliases within a row identify one metric. Avoid counting OCR variants and abbreviations twice.
METRICS = (
    r"准确率|正确率|accuracy",
    r"精确率|查准率|precision",
    r"召回率|查全率|recall",
    r"F1(?!\d)",
    r"完成率",
    r"命中率|hit@\d",
    r"忠实度|faithfulness",
    r"响应时间|响应时延|延迟|耗时|响应速度|latency",
    r"误报率|假阳性率",
    r"漏报率|假阴性率",
    r"成功率",
    r"拒答率",
    r"幻觉率",
    r"覆盖率",
    r"一致率|一致性",
    r"(?:token|令牌|调用|推理)\s*(?:平均)?(?:消耗|开销|数|成本|费用|用量)",
    r"相似度",
    r"平均倒数排名|MRR",
    r"可用率",
    r"相关性|相关度",
    r"通过率",
)


def _metrics(lines, minimum):
    found = {}
    active = False
    for s in lines:
        if REF.match(s) or APPENDIX.match(s) or DECLARATION.match(s):
            active = False
            continue
        if re.match(
            r"^(?:#+\s*|[一二三四五六七八九十]+[.、．]|\d+[.、．]\s*(?:选题|局限|系统|改进|分析|结论))",
            s,
        ):
            active = False
        if re.match(HEADING + r"(?:评测|测试|评价|评估|实验结果|定量评估|指标)", s):
            active = True
        if INSTRUCTION.search(s):
            continue
        if not (active or re.search("指标|评测|评估|测试结果|对照实验", s)):
            continue
        for i, alias in enumerate(METRICS):
            if re.search(alias, s, re.I):
                found.setdefault(i, s)
    advice = "在评测部分列明各指标名称和计算方式。自定义指标请人工核对。"
    if not found:
        return _result("review", "未在评测部分识别出已知指标名称。", [], advice)
    return _count(len(found), minimum, "个", "识别到不同指标", found.values(), advice)


def _labelled(lines, minimum, prompts):
    label = r"(?:代表性)?(?:提示词|Prompt)" if prompts else r"(?:失败|错误)(?:案例|用例|样例|示例)"
    item = re.compile(
        HEADING + label + rf"\s*[:：#（(]?\s*({NUMBER})[)）]?\s*[：:、.．-]?\s*", re.I
    )
    numbered = re.compile(rf"^(?:案例|用例|[（(\[])?\s*({NUMBER})\s*[）)\].、:：．]\s*")
    in_list = False
    found = {}
    for i, s in enumerate(lines):
        if re.fullmatch(HEADING + label + r"(?:分析|与分析|记录|示例)?\s*[:：]?", s, re.I):
            in_list = True
            continue
        m = item.match(s) or (in_list and numbered.match(s))
        if not m:
            if (
                REF.match(s)
                or APPENDIX.match(s)
                or DECLARATION.match(s)
                or re.match(r"^[一二三四五六七八九十]+、", s)
            ):
                in_list = False
            continue
        key, body = _number(m[1]), s[m.end() :].strip()
        evidence = s
        if not body and i + 1 < len(lines):
            body = lines[i + 1]
            if (
                item.match(body)
                or numbered.match(body)
                or REF.match(body)
                or APPENDIX.match(body)
                or DECLARATION.match(body)
            ):
                continue
            evidence += "\n" + body
        if (
            key is not None
            and not PLACEHOLDER.fullmatch(body)
            and not body.startswith(("请在此", "填写"))
        ):
            found[key] = evidence
    if prompts:
        return _count(
            len(found),
            minimum,
            "条",
            "识别到编号提示词",
            found.values(),
            "逐条使用“提示词 1：…”标注原文，并说明你如何核验和修改。",
        )
    return _count(
        len(found),
        minimum,
        "个",
        "识别到编号失败案例",
        found.values(),
        "逐个使用“失败案例 1：…”注明实际表现、原因和改进思路。",
    )


REPO = re.compile(r"https?://github\.com/([\w-]+)/([\w.-]+)", re.I | re.ASCII)


def _github(lines):
    cover, appendix = {}, {}
    section = cover
    for i, s in enumerate(lines):
        if APPENDIX.match(s):
            section = appendix
        elif section is cover and (
            REF.match(s)
            or DECLARATION.match(s)
            or re.match(HEADING + r"(?:选题与问题|系统设计|评测与|摘要|引言|正文)", s)
        ):
            section = None
        if section is None or (section is cover and i > 25 and "封面" not in s):
            continue
        for match in REPO.finditer(s):
            owner, name = match[1].lower(), match[2].lower().rstrip(".").removesuffix(".git")
            if (
                not name
                or owner in {"username", "your-username", "your_username"}
                or (owner, name) == ("owner", "repo")
            ):
                continue
            section[owner + "/" + name] = match[0]
    evidence = list(cover.values()) + list(appendix.values())
    advice = "将同一公开仓库的完整 GitHub 地址分别填入封面和附录，再手动验证可访问性。"
    if not cover or not appendix:
        missing = "和".join(
            name for name, links in [("封面", cover), ("附录", appendix)] if not links
        )
        return _result("fail", missing + "未找到有效仓库地址。", evidence, advice)
    if len(cover) > 1 or len(appendix) > 1:
        return _result("review", "找到多个候选仓库，需确认项目地址。", evidence, advice)
    if cover.keys() != appendix.keys():
        return _result("fail", "封面和附录指向不同仓库。", evidence, advice)
    return _result("pass", "两处指向同一仓库，未验证公开访问权限。", evidence, "")


def _ai(lines):
    active = False
    candidate = None
    advice = "在 AI 使用声明中如实写明使用情况，包括工具、环节、本人核验与修改。"
    for s in lines:
        header = DECLARATION.match(s)
        if header:
            active = True
            s = s[header.end() :].strip()
        if active and (REF.match(s) or APPENDIX.match(s) or s.startswith(("本人承诺", "本人签名"))):
            break
        if not active or s.startswith(("写明", "请", "说明所用", "提交前核对")):
            continue
        text = re.sub(r"^回答\s*[:：]?\s*", "", s)
        if PLACEHOLDER.fullmatch(text):
            continue
        if text.startswith(("提示词", "代表性提示词", "Prompt")):
            continue
        if re.search(r"未借助|使用|借助|辅助|生成|核验|校验|修改|编写|优化|调试", text):
            return _result("pass", "已找到声明正文，需自行确认分工表述完整、真实。", [s], "")
        candidate = s
    if candidate:
        return _result("review", "已找到声明章节，内容需人工确认。", [candidate], advice)
    return _result("fail", "未找到已填写的 AI 使用声明。", [], advice)


def run_check(tool: str, report: str, threshold: int = 0) -> dict:
    """Return a finding and original text excerpts. No model calls or network I/O."""
    lines = [s.strip() for s in report.splitlines() if s.strip()]
    minimum = threshold or DEFAULT.get(tool, 0)
    if tool == "github":
        return _github(lines)
    if tool == "ai":
        return _ai(lines)
    if tool in {"failures", "prompts"}:
        return _labelled(lines, minimum, tool == "prompts")
    numeric = {"samples": _samples, "metrics": _metrics, "references": _references}
    if tool not in numeric:
        raise ValueError("不支持该检查项")
    return numeric[tool](lines, minimum)
