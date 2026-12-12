#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""教师花名册结构审计：按任教专业聚合学历、教师资格、毕业专业对口性。

为什么需要它：只看"最高学历"列会以为人人本科、结构良好；真正决定能不能教
专业课的是"毕业院校及专业"和"教师资格类别"。某专业 8 名教师里可能只有 5 人
专业对口、2 人持中职教资——"师资整体平移"之类的表述由此被证伪。

输出三张交叉表：
  1. 任教专业 × 学历
  2. 任教专业 × 教师资格类别
  3. 任教专业 × 毕业专业（去重列表 + 对口人数）

用法：
  python audit_faculty.py 花名册.xls
  python audit_faculty.py 花名册.xls --sheet 2026年春
  python audit_faculty.py 花名册.xls --match "计算机网络技术=计算机,软件;美发与形象设计=形象,美容,美发"

依赖：.xls 需 xlrd>=2.0；.xlsx 需 openpyxl
"""
import argparse
import json
import os
import sys
from collections import Counter, OrderedDict

sys.stdout.reconfigure(encoding="utf-8")


def load_rows(path, sheet=None):
    ext = os.path.splitext(path)[1].lower()
    if ext == ".xls":
        import xlrd
        book = xlrd.open_workbook(path)
        names = book.sheet_names()
        nm = sheet or names[-1]
        sh = book.sheet_by_name(nm)
        rows = [[str(sh.cell_value(r, c)).replace("\n", "").strip()
                 for c in range(sh.ncols)] for r in range(sh.nrows)]
        return nm, rows
    if ext in (".xlsx", ".xlsm"):
        from openpyxl import load_workbook
        wb = load_workbook(path, data_only=True)
        nm = sheet or wb.sheetnames[-1]
        ws = wb[nm]
        rows = [["" if v is None else str(v).replace("\n", "").strip()
                 for v in row] for row in ws.iter_rows(values_only=True)]
        return nm, rows
    raise SystemExit("只支持 .xls / .xlsx / .xlsm")


def find_header(rows, key="任教专业", scan=10):
    for i, row in enumerate(rows[:scan]):
        if any(key in c for c in row):
            return i
    return None


def build_labels(rows, h):
    top = rows[h]
    sub = rows[h + 1] if h + 1 < len(rows) else None
    labels, carry = [], ""
    for i, c in enumerate(top):
        c = c.strip()
        if c:
            carry = c
        label = carry
        if sub and i < len(sub) and sub[i].strip() and sub[i].strip() != carry:
            label = f"{carry}/{sub[i].strip()}"
        labels.append(label)
    return labels


def pick(labels, *keys, exact=None):
    """返回第一个匹配的列号。exact 优先精确匹配子标签。"""
    if exact:
        for i, lb in enumerate(labels):
            tail = lb.split("/")[-1]
            if tail in exact:
                return i
    for i, lb in enumerate(labels):
        if any(k in lb for k in keys):
            return i
    return None


def parse_match(spec):
    """'专业A=关键词1,关键词2;专业B=关键词3' -> {专业A: [kw...]}"""
    out = {}
    if not spec:
        return out
    for part in spec.split(";"):
        if "=" not in part:
            continue
        k, v = part.split("=", 1)
        out[k.strip()] = [x.strip() for x in v.split(",") if x.strip()]
    return out


def main():
    ap = argparse.ArgumentParser(description="花名册师资结构审计")
    ap.add_argument("file")
    ap.add_argument("--sheet", default=None, help="默认取最后一个 sheet（通常是最新学年）")
    ap.add_argument("--match", default=None, help="对口关键词表，如 '专业=关键词1,关键词2;...'")
    ap.add_argument("--no-name", action="store_true", help="不输出姓名（交付版必加）")
    a = ap.parse_args()

    nm, rows = load_rows(a.file, a.sheet)
    h = find_header(rows)
    if h is None:
        raise SystemExit("未找到含'任教专业'的表头行，请用 --sheet 指定或用 probe_tables.py 先看结构")
    labels = build_labels(rows, h)

    i_major = pick(labels, "任教专业")
    i_edu = pick(labels, "学历", exact={"学历", "最高学历"})
    i_school = pick(labels, "毕业院校", exact={"毕业院校及专业", "毕业专业", "所学专业"})
    i_cert = pick(labels, "教师资格", exact={"教师资格证类别", "教师资格类别", "教师资格"})

    print(f"文件：{os.path.basename(a.file)}　SHEET：{nm}　表头行：{h}")
    print(f"列定位：任教专业=[{i_major}] 学历=[{i_edu}] 毕业专业=[{i_school}] 教师资格=[{i_cert}]")
    if i_major is None:
        raise SystemExit("未定位到'任教专业'列")

    recs = []
    for r in rows[h + 1:]:
        if i_major >= len(r) or not r[i_major]:
            continue
        nmv = r[1] if len(r) > 1 else ""
        if not nmv:
            continue
        recs.append({
            "name": nmv,
            "major": r[i_major],
            "edu": r[i_edu] if i_edu is not None and i_edu < len(r) else "",
            "school": r[i_school] if i_school is not None and i_school < len(r) else "",
            "cert": r[i_cert] if i_cert is not None and i_cert < len(r) else "",
        })

    print(f"有效记录：{len(recs)} 人\n")
    if not a.no_name:
        print("⚠ 输出含教师姓名与毕业专业，属个人信息。交付版请加 --no-name；")
        print("  内部核验也应最小化留存，方案与备案附件不得出现身份证号、住址、电话。\n")

    by_major = OrderedDict()
    for x in recs:
        by_major.setdefault(x["major"], []).append(x)

    match = parse_match(a.match)
    print("=" * 82)
    print("一、按任教专业汇总")
    print(f"{'专业':<20}{'人数':>4}{'本科':>5}{'专科':>5}{'中职教资':>8}{'高校教资':>8}{'企业兼职':>8}{'对口':>5}")
    for m, lst in sorted(by_major.items(), key=lambda kv: -len(kv[1])):
        edu = Counter(x["edu"] for x in lst)
        cert = Counter(x["cert"] for x in lst)
        kws = match.get(m, [])
        ok = sum(1 for x in lst if kws and any(k in x["school"] for k in kws))
        ok_s = str(ok) if kws else "-"
        print(f"{m:<20}{len(lst):>4}{edu.get('本科', 0):>5}{edu.get('专科', 0):>5}"
              f"{cert.get('中等职业学校教师资格', 0):>8}"
              f"{cert.get('高等学校教师资格', 0):>8}"
              f"{cert.get('企业兼职教师', 0):>8}{ok_s:>5}")

    print("\n" + "=" * 74)
    print("二、毕业专业分布（判断对口性的依据，需人工复核）")
    for m, lst in sorted(by_major.items(), key=lambda kv: -len(kv[1])):
        print(f"\n【{m}】{len(lst)} 人")
        for x in lst:
            nmflag = "" if a.no_name else x["name"] + " | "
            print(f"   {nmflag}{x['edu']:<4} {x['school'][:34]:<36} {x['cert']}")

    print("\n" + "=" * 74)
    print("三、全体结构")
    print("  学历：", dict(Counter(x["edu"] for x in recs)))
    print("  教师资格：", dict(Counter(x["cert"] for x in recs)))
    print("\n提示：'对口'列按 --match 关键词匹配，仅作初筛。定稿前须逐人核对毕业专业，")
    print("      并在方案中把教师数拆成'可承担专业课 / 需转岗 / 需资格整改'三个数。")
    print("      中职专业课看中职教师资格，高职看高等学校教师资格；两类都要与任教专业匹配。")


if __name__ == "__main__":
    main()
