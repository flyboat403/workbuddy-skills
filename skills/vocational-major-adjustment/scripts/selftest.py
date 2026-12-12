#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""端到端冒烟自测：模板 → 对照表 → HTML → 闸门 → 交付复检，含反例。

为什么需要它：verify_delivery.py 能拦产物问题，但拦不住“脚本本身被改坏”。
这里用一套最小夹具跑完整链路，并验证三个反例确实会失败：
  1. gates.json 缺 compliance；
  2. 处置含撤销但 transition 写“不适用”；
  3. 对照表 nature 非法。

用法：
  python scripts/selftest.py
  python scripts/selftest.py --keep      # 保留临时目录，便于排查

依赖：openpyxl（生成/读取 xlsx）
"""
import argparse
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
PY = sys.executable


def run(args, expect=0, label=""):
    p = subprocess.run([PY, *map(str, args)], capture_output=True,
                       text=True, encoding="utf-8")
    if p.returncode != expect:
        print(f"✗ {label}（期望退出码 {expect}，实际 {p.returncode}）")
        print(p.stdout[-2500:])
        print(p.stderr[-2500:])
        raise SystemExit(1)
    print(f"✓ {label}")
    return p


def fixture_data():
    quote_support = "增强省内高档数控机床研发和生产能力"
    quote_limit = "及时撤销供给过剩、毕业去向落实率低、办学水平低的专业点"
    quote_proc = "专业设置备案每年集中受理一次"
    return {
        "title": "自测学校 1 个专业 × 1 份文件条款对照表",
        "subtitle2": "引用口径：原文逐字引用。",
        "subtitle3": "数据来源：自测夹具。",
        "levels": [{"value": "省级·职教专项", "label": "省级\n职教专项"}],
        "majors": [{"name": "数控技术应用", "teachers": 8, "conclusion": "保留升级"}],
        "total": True,
        "overall": ["总体判断与使用建议", "自测用，不作为真实结论。"],
        "records": [
            {"major": "数控技术应用", "level": "省级·职教专项",
             "doc": "川教发〔2026〕18号", "clause": "第（一）1条",
             "quote": quote_support, "interface": "对应数控岗位",
             "strength": "强", "nature": "支持",
             "suggestion": "可引", "risk": ""},
            {"major": "数控技术应用", "level": "省级·职教专项",
             "doc": "川教发〔2026〕18号", "clause": "第（一）2条",
             "quote": quote_limit, "interface": "撤销约束",
             "strength": "强", "nature": "限制",
             "suggestion": "撤销时引", "risk": "限制撤销"},
            {"major": "数控技术应用", "level": "省级·职教专项",
             "doc": "川教发〔2026〕18号", "clause": "第（七）1条",
             "quote": quote_proc, "interface": "备案程序",
             "strength": "中", "nature": "程序",
             "suggestion": "按窗口报", "risk": "错过延后一年"},
        ],
        "notes": [{"k": "用途", "v": "自测夹具。"}],
    }


def fixture_draft():
    para = ("数控技术应用专业现有在校生一百二十人，教师八人，其中专业对口五人。"
            "增强省内高档数控机床研发和生产能力，是该专业保留升级的主要政策依据。"
            "撤销专业时须遵守及时撤销供给过剩、毕业去向落实率低、办学水平低的专业点。"
            "专业设置备案每年集中受理一次，错过窗口将延后一年。")
    # 40 + 10 段，约 6500 汉字；每段 < 500 字，避免触发超长段落门禁。
    return ("# 自测学校专业设置调整方案\n\n## 第一章 编制背景与依据\n\n"
            + "\n\n".join([para] * 40)
            + "\n\n## 第二章 专业设置调整\n\n"
            + "\n\n".join([para] * 10) + "\n")


def fixture_gates():
    return {
        "project": "自测学校专业调整",
        "gate1": {"status": "confirmed", "at": "2026-12-09 10:00", "by": "自测",
                  "decision": "一个群三个专业", "changes": []},
        "gate2": {"status": "confirmed", "at": "2026-12-09 10:10", "by": "自测",
                  "decision": "保留 1 个专业", "changes": []},
        "compliance": {
            "level": "中职",
            "controlled": "否",
            "industry_opinion": "不适用",
            "filing_authority": "自测市教育局",
            "filing_window": "2027 年上半年",
            "data_consistency": "已核",
            "transition": "不适用",
            "new_major": "不适用",
        },
    }


def write_json(path, obj):
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=2), encoding="utf-8")


def main():
    ap = argparse.ArgumentParser(description="端到端冒烟自测")
    ap.add_argument("--keep", action="store_true", help="保留临时工作目录")
    a = ap.parse_args()

    try:
        from openpyxl import load_workbook
    except ImportError:
        print("需要 openpyxl：pip install openpyxl")
        return 2

    wd = Path(tempfile.mkdtemp(prefix="vma-selftest-"))
    print(f"工作目录：{wd}")

    data = fixture_data()
    write_json(wd / "数据.json", data)
    (wd / "方案.md").write_text(fixture_draft(), encoding="utf-8")
    write_json(wd / "gates.json", fixture_gates())

    # 1) 生成与结构
    run([HERE / "build_policy_matrix.py", "--data", wd / "数据.json",
         "--out", wd / "对照表.xlsx", "--check-only"], label="对照表校验")
    run([HERE / "build_policy_matrix.py", "--data", wd / "数据.json",
         "--out", wd / "对照表.xlsx"], label="对照表生成")
    wb = load_workbook(wd / "对照表.xlsx")
    ws = wb["对照表"]
    header = [str(c.value or "") for c in ws[4]]
    assert ws.max_column == 11, f"对照表应为 11 列，实际 {ws.max_column}"
    assert "条款性质" in header, "对照表缺“条款性质”列"
    print("✓ 对照表结构：11 列，含条款性质")

    # 2) HTML
    run([HERE / "build_plan_html.py", "--md", wd / "方案.md",
         "--out", wd / "方案.html"], label="HTML 生成")

    # 3) 闸门与交付复检
    run([HERE / "verify_delivery.py", "--workdir", wd, "--stage", "gates"],
        label="闸门复检（正例）")
    run([HERE / "verify_delivery.py", "--workdir", wd, "--stage", "delivery",
         "--matrix", wd / "对照表.xlsx", "--draft", wd / "方案.md",
         "--html", wd / "方案.html"], label="交付复检（正例）")

    # 4) 反例：缺 compliance
    bad1 = wd / "bad-nocomp"
    bad1.mkdir()
    g = fixture_gates()
    g.pop("compliance")
    write_json(bad1 / "gates.json", g)
    run([HERE / "verify_delivery.py", "--workdir", bad1, "--stage", "gates"],
        expect=1, label="反例：缺 compliance 被拦")

    # 5) 反例：撤销但无过渡
    bad2 = wd / "bad-transition"
    bad2.mkdir()
    g = fixture_gates()
    g["gate2"]["decision"] = "撤销 1 个专业"
    g["compliance"]["transition"] = "不适用"
    write_json(bad2 / "gates.json", g)
    run([HERE / "verify_delivery.py", "--workdir", bad2, "--stage", "gates"],
        expect=1, label="反例：撤销无过渡被拦")

    # 6) 反例：非法条款性质
    bad_data = fixture_data()
    bad_data["records"][0]["nature"] = "利好"
    write_json(wd / "bad-data.json", bad_data)
    run([HERE / "build_policy_matrix.py", "--data", wd / "bad-data.json",
         "--out", wd / "bad.xlsx", "--check-only"],
        expect=1, label="反例：非法条款性质被拦")

    print("\n全部自测通过。")
    if a.keep:
        print(f"保留工作目录：{wd}")
    else:
        shutil.rmtree(wd, ignore_errors=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
