#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""引文回原文核验：给定短语，返回它在政策全文中的出现次数与所属章节。

为什么需要它：多份政策文件主题重叠、措辞相近，写稿时凭印象归因极易错挂。
典型错误——把只见于市级工业专项的"精密传动件、高强结构件"写成规划纲要的表述；
把"适老化家具"挂到并不含此语的专栏上。出现 0 次即错挂，出现多次则须比对
各处的原话是否一致。

定位方式：不按标题层级数节序（PDF 转 Markdown 后章/节层级常错乱），
而是向上找最近的两个上级标题，输出其原始标题文本，由人确认数字序号。
这样即便序号有争议，也能凭标题找到位置。

用法：
  python cite_check.py 政策全文.md "精密传动件" "适老化家具"
  python cite_check.py 政策全文.md --file 待核短语.txt --context 80
  python cite_check.py 政策全文.md "双优计划" --json
"""
import argparse
import json
import re
import sys

sys.stdout.reconfigure(encoding="utf-8")

H = re.compile(r"^(#{1,4})\s+(.*)$")
CHAP = re.compile(r"^第[一二三四五六七八九十百]+[章节篇]")
COL = re.compile(r"^专栏\s*\d+")


def index_headings(lines):
    """返回 [(line_idx, level, text)]"""
    out = []
    for i, ln in enumerate(lines):
        m = H.match(ln.strip())
        if m:
            out.append((i, len(m.group(1)), m.group(2).strip()))
    return out


def nearest(heads, pos, max_level):
    """pos 之前、level<=max_level 的最后一个标题。"""
    got = None
    for idx, lv, tx in heads:
        if idx >= pos:
            break
        if lv <= max_level:
            got = (tx, lv)
    return got


def scan(lines, heads, phrase, ctx=60, limit=3, offset=0):
    hits = []
    for i, ln in enumerate(lines):
        start = 0
        while True:
            p = ln.find(phrase, start)
            if p < 0:
                break
            chap = nearest(heads, i, 2)
            sect = nearest(heads, i, 4)
            hits.append({
                "line": i + 1 + offset,
                "chapter": chap[0] if chap else "(文首)",
                "section": sect[0] if sect else "",
                "context": ln[max(0, p - ctx): p + len(phrase) + ctx].strip(),
            })
            start = p + len(phrase)
            if len(hits) >= limit:
                return hits, sum(1 for x in lines if phrase in x)
    return hits, sum(1 for x in lines if phrase in x)


def strip_frontmatter(text):
    """去掉 YAML frontmatter，避免元数据里的词被当成正文命中。"""
    if not text.startswith("---"):
        return text, 0
    m = re.match(r"^---\s*\n(.*?)\n---\s*\n", text, re.S)
    if not m:
        return text, 0
    skipped = m.group(0).count("\n")
    return text[m.end():], skipped


def main():
    ap = argparse.ArgumentParser(description="引文回原文核验")
    ap.add_argument("md")
    ap.add_argument("phrases", nargs="*", help="待核短语，可多个")
    ap.add_argument("--file", help="从文本文件读短语，一行一个")
    ap.add_argument("--context", type=int, default=60, help="上下文宽度（默认 60）")
    ap.add_argument("--limit", type=int, default=3, help="每个短语最多展示几处")
    ap.add_argument("--raw", action="store_true", help="连 frontmatter 一起检索（默认跳过）")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()

    text = open(a.md, encoding="utf-8").read()
    offset = 0
    if not a.raw:
        text, offset = strip_frontmatter(text)
    lines = text.split("\n")
    heads = index_headings(lines)

    phrases = list(a.phrases)
    if a.file:
        phrases += [x.strip() for x in open(a.file, encoding="utf-8") if x.strip()]
    if not phrases:
        raise SystemExit("请给出至少一个短语，或用 --file 指定列表")

    result = {}
    for ph in phrases:
        hits, nlines = scan(lines, heads, ph, a.context, a.limit, offset)
        total = sum(ln.count(ph) for ln in lines)
        result[ph] = {"count": total, "lines": nlines, "hits": hits}

    if a.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return

    bad = []
    for ph, r in result.items():
        flag = "命中" if r["count"] else "★ 未出现（错挂风险）"
        print(f"\n【{ph}】出现 {r['count']} 次　{flag}")
        if not r["count"]:
            bad.append(ph)
        for h in r["hits"]:
            print(f"   L{h['line']:<6} 章：{h['chapter'][:34]}")
            if h["section"]:
                print(f"           节：{h['section'][:34]}")
            print(f"           文：…{h['context']}…")

    if bad:
        print("\n" + "=" * 70)
        print("以下短语在本件中未出现，若正文将其归因于本文件，即为错挂：")
        for b in bad:
            print("  -", b)


if __name__ == "__main__":
    main()
