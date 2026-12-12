#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Markdown → 合规单文件 HTML（A4、封面、可更新目录、页脚页码）。

为什么要有它：中文正式材料转 Word 时，目录页码、页脚编号、封面无页码这三件事
最容易出错。这里用 CSS 变量 + @page 规则一次定死，后续交给 workbuddy-docx 的
转换链路即可生成带域目录的 DOCX。写作与排版分离，改文不改版。

约定：
  - 第一个 "# " 行作为文档标题（封面用），不作为正文标题
  - "## " 为章，"### " 为节；章进目录一栏，节进目录子栏
  - 表格用标准 Markdown 管道语法，首行为表头
  - 段落会自动拼接换行，无须手工断行

用法：
  python build_plan_html.py --md 稿件.md --out 方案.html
  python build_plan_html.py --md 稿件.md --out 方案.html --org "某某学校" --date "二〇二六年十二月"
  python build_plan_html.py --md 稿件.md --out 方案.html --no-toc

自检：脚本会报告超长段落（>500 字）、表格数与章/节数，超长段落会在正式转换前
被质量门禁拦下，建议在此就断段。
"""
import argparse
import html
import re
import sys

sys.stdout.reconfigure(encoding="utf-8")

CSS = """
:root {
  --fs-cover-title: 30pt; --fs-cover-sub: 15pt; --fs-cover-meta: 12pt;
  --fs-h1: 19pt; --fs-h2: 15pt; --fs-h3: 13pt; --fs-body: 12pt;
  --fs-table: 10.5pt; --fs-toc: 12pt; --fs-toc-sub: 10.5pt;
  --ff-heading: "黑体", "SimHei", "Microsoft YaHei", sans-serif;
  --ff-body: "宋体", "SimSun", serif;
  --lh-body: 1.75; --lh-heading: 1.5; --fw-bold: 700; --fw-normal: 400;
  --color-primary: #1F4E79; --color-text: #1A1A1A; --color-muted: #5A5A5A;
  --color-border: #C9C9C9; --color-table-head: #E8EEF5; --color-bg: #FFFFFF;
  --spacing-paragraph: 0.55em; --spacing-block: 1.0em; --spacing-section: 1.6em;
  --spacing-cell: 4px 6px; --margin-page: 2.54cm; --page-content-width: 15.6cm;
}
@page { margin: var(--margin-page); @bottom-center { content: counter(page); } }
@page cover { @bottom-center { content: none; } }
section[role="cover"] { page: cover; }
body { max-width: var(--page-content-width); margin-left: auto; margin-right: auto;
  background: var(--color-bg); }
.toc-list, .toc-list ol, .toc-list ul { list-style: none; padding-left: 1.2em; margin: 0; }
.toc-title { font-size: var(--fs-h1); font-family: var(--ff-heading);
  font-weight: var(--fw-bold); color: var(--color-primary); text-align: center;
  margin: 0 0 1.2em 0; }
"""


def parse(md):
    """返回 (title, blocks)；blocks 元素为 (kind, payload)。"""
    raw = md.split("\n")
    title, blocks, i, n = "", [], 0, len(raw)
    while i < n:
        s = raw[i].strip()
        if not s:
            i += 1
            continue
        if s.startswith("# ") and not title:
            title = s[2:].strip()
            i += 1
            continue
        if s.startswith("### "):
            blocks.append(("h3", s[4:].strip()))
            i += 1
            continue
        if s.startswith("## "):
            blocks.append(("h2", s[3:].strip()))
            i += 1
            continue
        if s.startswith("|"):
            rows = []
            while i < n and raw[i].strip().startswith("|"):
                rows.append(raw[i].strip())
                i += 1
            cells = [[c.strip() for c in r.strip("|").split("|")]
                     for r in rows if not re.match(r"^\|[\s:\-|]+\|$", r)]
            if cells:
                blocks.append(("table", cells))
            continue
        if s.startswith("- "):
            items = []
            while i < n and raw[i].strip().startswith("- "):
                items.append(raw[i].strip()[2:].strip())
                i += 1
            blocks.append(("ul", items))
            continue
        buf = [s]
        i += 1
        while i < n:
            nx = raw[i].strip()
            if (not nx) or nx.startswith("#") or nx.startswith("|") or nx.startswith("- "):
                break
            buf.append(nx)
            i += 1
        blocks.append(("p", "".join(buf)))
    return title, blocks


def inline(t):
    t = html.escape(t)
    return re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", t)


def render(blocks, toc=True):
    out, toc_items = [], []
    ci = si = 0
    cur = None
    for kind, payload in blocks:
        if kind == "h2":
            ci += 1
            si = 0
            hid = f"section-{ci}"
            cur = [payload, hid, []]
            toc_items.append(cur)
            cls = ' class="executive-summary"' if payload.startswith("执行摘要") else ""
            out.append(
                f'<h1 id="{hid}"{cls} style="font-size:var(--fs-h1);font-family:var(--ff-heading);'
                f'font-weight:var(--fw-bold);color:var(--color-primary);line-height:var(--lh-heading);'
                f'margin-top:var(--spacing-section);margin-bottom:var(--spacing-block);text-align:left">'
                f'{inline(payload)}</h1>')
        elif kind == "h3":
            si += 1
            sid = f"section-{ci}-{si}"
            if cur is not None:
                cur[2].append((payload, sid))
            out.append(
                f'<h2 id="{sid}" style="font-size:var(--fs-h2);font-family:var(--ff-heading);'
                f'font-weight:var(--fw-bold);color:var(--color-text);line-height:var(--lh-heading);'
                f'margin-top:var(--spacing-block);margin-bottom:var(--spacing-paragraph);text-align:left">'
                f'{inline(payload)}</h2>')
        elif kind == "p":
            out.append(
                f'<p style="font-size:var(--fs-body);font-family:var(--ff-body);color:var(--color-text);'
                f'line-height:var(--lh-body);text-indent:2em;text-align:justify;'
                f'margin:0 0 var(--spacing-paragraph) 0">{inline(payload)}</p>')
        elif kind == "ul":
            lis = "".join(
                f'<li style="font-size:var(--fs-body);font-family:var(--ff-body);color:var(--color-text);'
                f'line-height:var(--lh-body);text-align:justify;margin-bottom:0.3em">{inline(x)}</li>'
                for x in payload)
            out.append(f'<ul style="margin:0 0 var(--spacing-paragraph) 0;padding-left:2em">{lis}</ul>')
        elif kind == "table":
            head, body = payload[0], payload[1:]
            th = "".join(
                f'<th style="font-size:var(--fs-table);font-family:var(--ff-heading);font-weight:var(--fw-bold);'
                f'color:var(--color-text);background:var(--color-table-head);border:1px solid var(--color-border);'
                f'padding:var(--spacing-cell);text-align:center;line-height:1.4">{inline(c)}</th>' for c in head)
            trs = []
            for row in body:
                tds = "".join(
                    f'<td style="font-size:var(--fs-table);font-family:var(--ff-body);color:var(--color-text);'
                    f'border:1px solid var(--color-border);padding:var(--spacing-cell);text-align:left;'
                    f'line-height:1.45">{inline(c)}</td>' for c in row)
                trs.append(f"<tr>{tds}</tr>")
            out.append('<table style="width:100%;border-collapse:collapse;margin:var(--spacing-block) 0;'
                       f'table-layout:auto"><thead><tr>{th}</tr></thead><tbody>{"".join(trs)}</tbody></table>')

    toc_html = ""
    if toc and toc_items:
        items = []
        for ctext, cid, subs in toc_items:
            sub = ""
            if subs:
                inner = "".join(
                    f'<li style="font-size:var(--fs-toc-sub);color:var(--color-muted);line-height:1.9;text-align:left">'
                    f'<a href="#{sid}" style="color:var(--color-muted);text-decoration:none">{inline(st)}</a></li>'
                    for st, sid in subs)
                sub = f'<ol class="toc-list">{inner}</ol>'
            items.append(
                f'<li style="font-size:var(--fs-toc);color:var(--color-text);line-height:2.1;text-align:left">'
                f'<a href="#{cid}" style="color:var(--color-text);text-decoration:none">{inline(ctext)}</a>{sub}</li>')
        toc_html = ('<section role="cover"><nav class="doc-toc" aria-label="文档目录">'
                    '<p class="toc-title">目　录</p><ol class="toc-list">'
                    + "".join(items) + "</ol></nav></section>")
    return "".join(out), toc_html, len(toc_items)


def main():
    ap = argparse.ArgumentParser(description="Markdown → 合规 HTML")
    ap.add_argument("--md", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--subtitle", default="", help="封面副标题")
    ap.add_argument("--org", default="", help="封面单位")
    ap.add_argument("--date", default="", help="封面日期（中文数字写法）")
    ap.add_argument("--no-toc", action="store_true")
    a = ap.parse_args()

    md = open(a.md, encoding="utf-8").read()
    title, blocks = parse(md)
    body, toc_html, nchap = render(blocks, toc=not a.no_toc)

    cover = (f'<section role="cover">'
             f'<p style="font-size:var(--fs-cover-title);font-family:var(--ff-heading);font-weight:var(--fw-bold);'
             f'color:var(--color-primary);text-align:center;line-height:1.6;margin:7.5cm 0 0.8em 0">'
             f'{html.escape(title or "（未命名）")}</p>')
    if a.subtitle:
        cover += (f'<p style="font-size:var(--fs-cover-sub);font-family:var(--ff-heading);color:var(--color-text);'
                  f'text-align:center;line-height:1.7;margin:0 0 0.4em 0">{html.escape(a.subtitle)}</p>')
    if a.org:
        cover += (f'<p style="font-size:var(--fs-cover-meta);font-family:var(--ff-body);color:var(--color-muted);'
                  f'text-align:center;line-height:1.9;margin:2.6cm 0 0.3em 0">{html.escape(a.org)}</p>')
    if a.date:
        cover += (f'<p style="font-size:var(--fs-cover-meta);font-family:var(--ff-body);color:var(--color-muted);'
                  f'text-align:center;line-height:1.9;margin:0">{html.escape(a.date)}</p>')
    cover += "</section>"

    doc = (f'<!DOCTYPE html>\n<html lang="zh-CN">\n<head>\n<meta charset="utf-8">\n'
           f'<meta name="docx-page-size" content="A4">\n<title>{html.escape(title)}</title>\n'
           f"<style>{CSS}</style>\n</head>\n<body>\n{cover}\n{toc_html}\n"
           f'<section role="body" data-page-restart="1">{body}</section>\n</body>\n</html>\n')
    open(a.out, "w", encoding="utf-8").write(doc)

    # ---- 自检 ----
    hs = [b for b in blocks if b[0] == "h2"]
    tb = [b for b in blocks if b[0] == "table"]
    longp = [(len(re.sub("<[^>]+>", "", inline(p))), p[:30]) for k, p in blocks if k == "p"]
    longp = [x for x in longp if x[0] > 500]
    print(f"写出：{a.out}")
    print(f"标题：{title}")
    print(f"章 {len(hs)}　节 {sum(1 for b in blocks if b[0] == 'h3')}　表 {len(tb)}　目录条目 {nchap}")
    if longp:
        print(f"\n⚠ 超长段落 {len(longp)} 处（>500 字），质量门禁会拦，建议断段：")
        for ln, head in sorted(longp, reverse=True)[:8]:
            print(f"   {ln} 字 | {head}…")
    else:
        print("段落长度：全部 ≤500 字")


if __name__ == "__main__":
    main()
