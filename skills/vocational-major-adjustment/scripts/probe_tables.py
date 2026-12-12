#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""表格结构探测与口径验算（学籍统计表、专业目录等）。

用途：
  1. 打印工作簿的 sheet / 尺寸 / 表头，避免盲读
  2. 自动验算"总人数"列的口径——它等于哪几个年级之和、是否漏掉某个年级
  3. 校验合计行与逐行之和是否一致

为什么需要它：这类统计表的"总人数"常只含前几个年级（不含当年新生），
而表头写的是"截至某日"，极易误读为全口径。差额恰好等于某一年级的人数，
即为该列不含这一年年级。手工核六个专业容易出错，脚本一次扫完。

用法：
  python probe_tables.py 学籍表.xls
  python probe_tables.py 学籍表.xls --sheet 2026 --dump

依赖：.xls 需 xlrd>=2.0；.xlsx 需 openpyxl
"""
import argparse
import os
import sys

sys.stdout.reconfigure(encoding="utf-8")


def load_grid(path, sheet=None):
    """返回 [(sheet_name, rows)]，rows 为二维列表（已转字符串）。"""
    ext = os.path.splitext(path)[1].lower()
    out = []
    if ext == ".xls":
        import xlrd
        book = xlrd.open_workbook(path)
        names = [sheet] if sheet else book.sheet_names()
        for nm in names:
            sh = book.sheet_by_name(nm)
            rows = [[str(sh.cell_value(r, c)).replace("\n", "").strip()
                     for c in range(sh.ncols)] for r in range(sh.nrows)]
            out.append((nm, rows))
    elif ext in (".xlsx", ".xlsm"):
        from openpyxl import load_workbook
        wb = load_workbook(path, data_only=True)
        names = [sheet] if sheet else wb.sheetnames
        for nm in names:
            ws = wb[nm]
            rows = [["" if v is None else str(v).replace("\n", "").strip()
                     for v in row] for row in ws.iter_rows(values_only=True)]
            out.append((nm, rows))
    else:
        raise SystemExit("只支持 .xls / .xlsx / .xlsm")
    return out


def num(s):
    try:
        return float(str(s).replace(",", "").strip())
    except Exception:
        return None


def find_header(rows, key="总人数", scan=8):
    for i, row in enumerate(rows[:scan]):
        if any(key in c for c in row):
            return i
    return None


def build_labels(rows, h):
    """把表头（可能跨两行、含合并单元格）压成单行标签。"""
    top = rows[h]
    sub = rows[h + 1] if h + 1 < len(rows) else None
    labels, carry = [], ""
    for i, c in enumerate(top):
        c = c.strip()
        if c:
            carry = c
        label = carry
        if sub and i < len(sub) and sub[i].strip() in ("人数", "班额", "数量", "小计"):
            label = f"{carry}/{sub[i].strip()}"
        labels.append(label)
    return labels


def analyse(sheet_name, rows):
    print("=" * 72)
    print(f"SHEET: {sheet_name}  行 {len(rows)}  列 {max((len(r) for r in rows), default=0)}")
    h = find_header(rows)
    if h is None:
        print("  [提示] 未找到含'总人数'的表头，按普通表格打印前 5 行：")
        for r in rows[:5]:
            print("   ", r)
        return
    labels = build_labels(rows, h)
    print("  表头行:", h)
    for i, lb in enumerate(labels):
        if lb:
            print(f"    [{i}] {lb}")

    total_idx = next((i for i, lb in enumerate(labels) if "总人数" in lb), None)
    # 年级人数列：标签含"级"且（无子标签 或 子标签为人数）
    grade_cols = [(lb, i) for i, lb in enumerate(labels)
                  if "级" in lb and ("人数" in lb or "级" == lb.replace("级", "").strip() or "/人数" in lb)]
    grade_cols = [(lb, i) for lb, i in grade_cols if "班额" not in lb]
    if total_idx is None or not grade_cols:
        print("  [提示] 未能识别'总人数'或年级人数列，跳过口径验算。")
        return

    print(f"\n  口径验算：'总人数'对比 {' + '.join(lb for lb, _ in grade_cols)}")
    tot_all, sum_all = 0.0, 0.0
    for r in rows[h + 1:]:
        if not any(c.strip() for c in r):
            continue
        name = r[1] if len(r) > 1 else ""
        if "合计" in "".join(r[:2]) or "合计" in name:
            name = "【合计行】"
        tv = num(r[total_idx]) if total_idx < len(r) else None
        vals = [num(r[i]) if i < len(r) else None for _, i in grade_cols]
        if tv is None:
            if any(v for v in vals):
                print(f"    {name:<22} 总人数为空，各年级有值 → 疑似未填合计")
            continue
        s = sum(v for v in vals if v is not None)
        mark = "一致" if abs(s - tv) < 0.5 else "不一致"
        print(f"    {name:<22} 总人数={tv:>6.0f}  各年级和={s:>6.0f}  {mark}")
        if mark == "不一致":
            diff = s - tv
            hits = [lb for (lb, _), v in zip(grade_cols, vals) if v is not None and abs(v - diff) < 0.5]
            if len(hits) == 1:
                why = "差额 %.0f 恰等于 %s → 该列不含这一年级" % (diff, hits[0])
            elif len(hits) > 1:
                why = "差额 %.0f，同时等于 %s，需按表头口径确认是哪一年" % (diff, " / ".join(hits))
            else:
                why = "差额 %.0f，未匹配到单一年级，需人工核" % diff
            print(f"      └─ {why}")
        if "合计" not in name:
            tot_all += tv
            sum_all += s
    print(f"\n  合计：总人数列 {tot_all:.0f} ／ 各年级和 {sum_all:.0f}")


def main():
    ap = argparse.ArgumentParser(description="表格结构探测与口径验算")
    ap.add_argument("file")
    ap.add_argument("--sheet", default=None, help="只分析指定 sheet")
    ap.add_argument("--dump", action="store_true", help="额外打印原始前 10 行")
    a = ap.parse_args()
    for nm, rows in load_grid(a.file, a.sheet):
        analyse(nm, rows)
        if a.dump:
            print("  --- 原始前 10 行 ---")
            for r in rows[:10]:
                print("   ", r)


if __name__ == "__main__":
    main()
