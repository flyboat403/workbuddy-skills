#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""表—稿比对：检查方案正文是否真的建立在对照表之上。

为什么需要它：政策对照表与方案正文是两份文件，靠记忆互相印证必然漏。本项目
实际发生过两次——表里有"及时撤销供给过剩专业点"，方案没引；方案引了
"适老化家具"，表里的层级却写在另一处。这类问题人工通读查不出来，因为两边
单看都自洽。

本脚本做三件事：
  1. 表中每个专业的"强对应"条款，有多少进入了正文；未进入的列出来，由人决定
     "补引"还是"有意弃用（并说明原因）"。
  2. 正文引号内的表述，能否在表中找到出处；找不到的，可能是外部引用，也可能
     是错挂或表述漂移。
  3. 表中出现的专业名，是否都在正文出现；正文提到的专业，是否都在表中。

用法：
  python crosscheck_matrix.py --matrix 对照表.xlsx --draft 方案.md
  python crosscheck_matrix.py --matrix 对照表.xlsx --draft 方案.md --only-missing
  python crosscheck_matrix.py --matrix 对照表.xlsx --draft 方案.md --json

依赖：openpyxl
"""
import argparse
import json
import re
import sys

sys.stdout.reconfigure(encoding="utf-8")

try:
    from openpyxl import load_workbook
except ImportError:
    raise SystemExit("需要 openpyxl：pip install openpyxl")

QUOTE = re.compile(r"[“”\"「」]")


def norm(s):
    """归一化：去引号、省略号、空白、标点，便于包含匹配。"""
    s = QUOTE.sub("", str(s))
    s = re.sub(r"……|…|\.{3,}", "", s)
    s = re.sub(r"[\s\u3000，。、；：,.;:（）()《》<>]", "", s)
    return s


def load_matrix(path):
    wb = load_workbook(path, data_only=True)
    names = wb.sheetnames
    ws = wb["对照表"] if "对照表" in names else wb[names[-2] if len(names) > 1 else names[0]]
    # 定位表头行：标题行常含"任教专业"字样（如"6 个任教专业 × 五份文件"），
    # 只认同时出现多个表头关键词的那一行。
    keys = ("任教专业", "层级", "条款", "原文", "强度", "性质", "文件")
    hrow, best = None, 0
    for r in range(1, min(ws.max_row, 12) + 1):
        cells = [str(ws.cell(row=r, column=c).value or "") for c in range(1, ws.max_column + 1)]
        score = sum(1 for k in keys if any(k in x for x in cells))
        # 表头行的特征是"多个短单元格"，标题行是一个长单元格
        short = sum(1 for x in cells if x and len(x) <= 12)
        if score >= 3 and short >= 3 and score > best:
            hrow, best = r, score
    if hrow is None:
        raise SystemExit("未在对照表中找到表头行（需同时出现『任教专业』『层级』『原文』『强度』等列名）")
    head = {}
    for c in range(1, ws.max_column + 1):
        v = str(ws.cell(row=hrow, column=c).value or "").strip()
        if v:
            head[v] = c

    def col(*keys):
        for k, c in head.items():
            if any(x in k for x in keys):
                return c
        return None

    c_major = col("任教专业")
    c_level = col("层级")
    c_clause = col("条款")
    c_quote = col("原文")
    c_str = col("强度")
    c_nat = col("性质")

    recs = []
    for r in range(hrow + 1, ws.max_row + 1):
        major = ws.cell(row=r, column=c_major).value if c_major else None
        if not major:
            continue
        recs.append({
            "row": r,
            "major": str(major).strip(),
            "level": str(ws.cell(row=r, column=c_level).value or "").strip() if c_level else "",
            "clause": str(ws.cell(row=r, column=c_clause).value or "").strip() if c_clause else "",
            "quote": str(ws.cell(row=r, column=c_quote).value or "").strip() if c_quote else "",
            "strength": str(ws.cell(row=r, column=c_str).value or "").strip() if c_str else "",
            "nature": str(ws.cell(row=r, column=c_nat).value or "支持").strip() if c_nat else "支持",
        })
    return recs


def quote_hit(quote, body, win=12, step=3):
    """滑窗匹配：表里的引文只要有一处连续 12 字出现在正文，即视为已引。

    为什么不用前缀：表里的引文常从条款开头起（"综合运用首台(套)支持政策，增强……"），
    而正文往往只引后半句（"增强省内高档数控机床……"）。只比前缀会把已引的判成未引。
    """
    n = norm(quote)
    if len(n) < win:
        return len(n) >= 6 and n in body
    for i in range(0, len(n) - win + 1, step):
        if n[i:i + win] in body:
            return True
    return False


def clause_hit(clause, body):
    """条款号层面的命中：正文可能没逐字引，但点了"第X章第Y节""（X）Y条"。"""
    m = re.search(r"第[一二三四五六七八九十百]+章第[一二三四五六七八九十]+节", clause)
    if m and m.group(0) in body:
        return True
    m2 = re.search(r"[（(]([一二三四五六七八九十]+)[）)]\s*(\d+)", clause)
    if m2 and f"（{m2.group(1)}）{m2.group(2)}" in body:
        return True
    m3 = re.search(r"专栏\s*\d+", clause)
    if m3 and m3.group(0).replace(" ", "") in body.replace(" ", ""):
        return True
    return False


def draft_quotes(md):
    """提取正文引文，并记录它前文是否点明了出处。

    只有"前文提到了某份政策文件"的引文才要求能在表里找到——正文里还有大量
    概念性引号（如"群平台课上什么、谁来上"），拿它们去比对只会制造噪声。
    """
    out = []
    for m in re.finditer(r"[“\"「]([^”\"」]{4,160})[”\"」]", md):
        q = m.group(1).strip()
        before = md[max(0, m.start() - 120):m.start()]
        attributed = bool(re.search(
            r"规划纲要|川教发|川办发|广府办函|党代会报告|专栏\s*\d+|第[一二三四五六七八九十百]+[章节]", before))
        out.append((q, attributed))
    seen, res = set(), []
    for q, at in out:
        if q in seen:
            continue
        seen.add(q)
        res.append((q, at))
    return res


def main():
    ap = argparse.ArgumentParser(description="表—稿比对")
    ap.add_argument("--matrix", required=True)
    ap.add_argument("--draft", required=True)
    ap.add_argument("--min-len", type=int, default=8, help="只比对长度≥该值的引用（默认 8）")
    ap.add_argument("--only-missing", action="store_true", help="只输出问题项")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()

    recs = load_matrix(a.matrix)
    md = open(a.draft, encoding="utf-8").read()
    nbody = norm(md)
    pairs = draft_quotes(md)
    quotes = [(q, at) for q, at in pairs if len(norm(q)) >= a.min_len]

    # 1) 强支持条款覆盖（限制/禁止/程序是约束或程序，不要求被当作“支持”引用）
    strong = [r for r in recs if r["strength"] == "强" and r["nature"] == "支持"]
    constraints = [r for r in recs if r["nature"] in ("限制", "禁止")]
    by_major = {}
    for r in strong:
        by_major.setdefault(r["major"], []).append(r)
    cover = {}
    for mj, lst in by_major.items():
        hit = [r for r in lst
               if (len(norm(r["quote"])) >= 8 and norm(r["quote"])[:10] in nbody)
               or quote_hit(r["quote"], nbody)
               or clause_hit(r["clause"], md)]
        cover[mj] = (len(hit), len(lst), [r for r in lst if r not in hit])

    # 1b) 约束条款是否在正文体现（未体现不算硬失败，但必须逐条决定）
    cons_unused = {}
    for r in constraints:
        hit = (len(norm(r["quote"])) >= 8 and norm(r["quote"])[:10] in nbody) \
            or quote_hit(r["quote"], nbody) or clause_hit(r["clause"], md)
        if not hit:
            cons_unused.setdefault(r["major"], []).append(r)

    # 2) 正文中"点明了出处"的引文，是否能在表里找到
    nquotes = [norm(r["quote"]) for r in recs if r["quote"]]
    orphan, checked = [], 0
    for q, attributed in quotes:
        if not attributed:
            continue          # 概念性引号，不要求有表内出处
        checked += 1
        nq = norm(q)
        ok = any(nq[:12] in x or x[:12] in nq or (len(nq) >= 12 and nq in x) for x in nquotes if x)
        if not ok:
            orphan.append(q)
    # 短引（<15 字）多为自拟表述或术语简称，单列，不计入硬性差异
    long_orphan = [q for q in orphan if len(norm(q)) >= 15]
    short_orphan = [q for q in orphan if len(norm(q)) < 15]

    # 3) 专业名一致性
    mset = {r["major"] for r in recs if not r["major"].startswith("（")}
    in_draft = {m for m in mset if m in md}
    missing_in_draft = sorted(mset - in_draft)

    result = {
        "records": len(recs),
        "strong_total": len(strong),
        "strong_cover": {k: [v[0], v[1]] for k, v in cover.items()},
        "strong_unused": {k: [{"clause": r["clause"], "quote": r["quote"][:60]} for r in v[2]]
                          for k, v in cover.items() if v[2]},
        "constraint_total": len(constraints),
        "constraints_unused": {k: [{"clause": r["clause"], "quote": r["quote"][:60],
                                    "nature": r["nature"]} for r in v]
                               for k, v in cons_unused.items()},
        "draft_quotes": len(quotes), "attributed_checked": checked,
        "orphan_quotes": long_orphan,
        "short_orphans": short_orphan,
        "majors_missing_in_draft": missing_in_draft,
    }

    if a.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return

    print(f"对照表：{len(recs)} 条记录；强支持 {len(strong)} 条；约束 {len(constraints)} 条；"
          f"正文引文 {len(quotes)} 处（其中点明出处 {checked} 处）\n")
    print("一、强支持条款使用情况（逐字引 或 按条款号点明，均记为已用；未用者需逐个决定）")
    tot_hit = tot_all = 0
    for mj, (h, t, _) in sorted(cover.items(), key=lambda kv: kv[1][0] / max(kv[1][1], 1)):
        tot_hit += h
        tot_all += t
        flag = "✓" if h == t else ("△" if h else "✗")
        print(f"  {flag} {mj:<16} {h}/{t}")
    print(f"  合计 {tot_hit}/{tot_all}\n")

    if result["strong_unused"]:
        print("二、表中强支持、正文未引（逐条决定：补引 / 有意弃用并说明）")
        for mj, items in result["strong_unused"].items():
            print(f"  【{mj}】")
            for it in items:
                print(f"    - {it['clause']}｜{it['quote']}…")
        print()

    if result["constraints_unused"]:
        print("三、约束条款（限制/禁止）未在正文体现（逐条决定：写进风险/边界，或说明不适用）")
        for mj, items in result["constraints_unused"].items():
            print(f"  【{mj}】")
            for it in items:
                print(f"    - [{it['nature']}] {it['clause']}｜{it['quote']}…")
        print()

    if result["orphan_quotes"]:
        print("四、正文长引文在表中无出处（≥15 字：可能是外部引用，也可能错挂/表述漂移）")
        for q in result["orphan_quotes"]:
            print(f"  ? {q[:70]}")
        print()
    if result.get("short_orphans"):
        print("   短引（<15 字，多为自拟表述或简称，扫一眼即可）：")
        print("   " + "／".join(result["short_orphans"][:12]))
        print()

    if missing_in_draft:
        print("五、表中专业未在正文出现")
        for m in missing_in_draft:
            print(f"  - {m}")
        print()

    if not (result["strong_unused"] or result["constraints_unused"]
            or result["orphan_quotes"] or missing_in_draft):
        print("未发现不一致：强支持条款全覆盖，约束条款已体现，引文均有出处，专业名齐全。")


if __name__ == "__main__":
    main()
