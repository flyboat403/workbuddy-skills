#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""apply_v3_patch.py — 把 v3 改造重新打进 scripts/dashboard.sh

**为什么需要它**：`dashboard.sh` 来自 SkillHub 的 base64 载体，升级或重跑
`restore_binaries.py` 会把它覆盖回上游原版，导致：
  · export 不再调用 render.py（退回 v2 视觉）
  · layout 不认 8 种命名布局
  · line / area 的 x 轴又只剩数字

本脚本把这 4 处改动重新打上，**幂等**（已打过的会跳过），失败时明确报错而不是静默改坏。

用法：
    python scripts/apply_v3_patch.py            # 打补丁
    python scripts/apply_v3_patch.py --check    # 只检查状态，不改文件
    python scripts/apply_v3_patch.py --revert   # 从 .v3bak 还原
"""

from __future__ import annotations

import argparse
import re
import shutil
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
TARGET = HERE / "dashboard.sh"
BACKUP = HERE / "dashboard.sh.v3bak"

# 标记字符串：文件里出现它就说明补丁已打过
MARK_PY = "_find_python()"
MARK_LAYOUT = "8 种命名布局"
MARK_EXPORT = "v3 渲染层"
MARK_LINE = "v3：允许「标签:值」形式"
MARK_AREA = "v3：与 line 一致"
MARK_WIDGETS = "sparkline|bullet|uptime|waterfall) ;;"

# ---- 补丁 7：四个领域通用组件（sparkline / bullet / uptime / waterfall）----
NEW_TYPES = "sparkline|bullet|uptime|waterfall"

P7_ISNUM_OLD = '''_isnum() { [[ "${1:-}" =~ ^-?([0-9]+(\\.[0-9]*)?|\\.[0-9]+)$ ]]; }'''
P7_ISNUM_NEW = '''_isnum() { [[ "${1:-}" =~ ^[+-]?([0-9]+(\\.[0-9]*)?|\\.[0-9]+)$ ]]; }
# 注：v3 允许前导 +（瀑布图常写 +320 / -90 表示增减）'''

P7_LIST_OLD = ("bar|pie|line|progress|table|number|scatter|grouped|stacked|area|"
               "histogram|radar|heatmap|gauge|funnel) ;;")
P7_LIST_NEW = ("bar|pie|line|progress|table|number|scatter|grouped|stacked|area|"
               "histogram|radar|heatmap|gauge|funnel|" + NEW_TYPES + ") ;;")

P7_HELP_OLD = ("添加组件 (bar|line|pie|number|progress|table|scatter|grouped|stacked|"
               "area|histogram|radar|heatmap|gauge|funnel)")
P7_HELP_NEW = ("添加组件 (bar|line|pie|number|progress|table|scatter|grouped|stacked|"
               "area|histogram|radar|heatmap|gauge|funnel|" + NEW_TYPES + ")")

P7_PREVIEW_OLD = '''      echo "✅ 散点图组件已添加到看板"
      ;;
    *)'''
P7_PREVIEW_NEW = '''      echo "✅ 散点图组件已添加到看板"
      ;;
    sparkline|bullet|uptime|waterfall)
      echo "## 📊 ${wtype} 组件: ${title}"
      echo ""
      echo "数据: ${data}"
      echo ""
      echo "✅ 组件已添加（该类型在导出的 HTML 中渲染，无 ASCII 预览）"
      ;;
    *)'''

P7_VALIDATE_OLD = '''        case "$v" in -*) _die "funnel 不接受负数（「$item」）" ;; esac
      done
      ;;
    histogram)'''
P7_VALIDATE_NEW = '''        case "$v" in -*) _die "funnel 不接受负数（「$item」）" ;; esac
      done
      ;;
    sparkline)
      [ -n "$data" ] || _die "sparkline 缺少数据" "格式：数值,数值（至少 2 个）"
      IFS=',' read -ra items <<< "$data"
      [ "${#items[@]}" -ge 2 ] || _die "sparkline 至少需要 2 个数据点" "当前只有 ${#items[@]} 个"
      for item in "${items[@]}"; do
        v="${item##*:}"
        _isnum "$v" || _die "sparkline 的数据项「$item」不是数字" "格式：数值,数值 或 标签:值"
      done
      ;;
    bullet)
      [ -n "$data" ] || _die "bullet 缺少数据" "格式：标签:实际:目标,标签:实际:目标"
      IFS=',' read -ra items <<< "$data"
      for item in "${items[@]}"; do
        [ -n "$item" ] || continue
        case "$item" in
          *:*:*) ;;
          *) _die "bullet 的数据项「$item」缺少目标值" "格式：标签:实际:目标（如 华东:860:800）" ;;
        esac
        local _a _t
        _a="$(echo "$item" | awk -F: '{print $(NF-1)}')"
        _t="${item##*:}"
        _isnum "$_a" || _die "bullet 的实际值「$_a」不是数字" "格式：标签:实际:目标"
        _isnum "$_t" || _die "bullet 的目标值「$_t」不是数字" "格式：标签:实际:目标"
      done
      ;;
    uptime)
      [ -n "$data" ] || _die "uptime 缺少数据" "格式：服务名:001101;服务名2:99.95"
      case "$data" in
        *:*) ;;
        *) _die "uptime 的数据项缺少冒号" "格式：服务名:0011010（0 正常 / 1 降级 / 2 故障）或 服务名:99.95" ;;
      esac
      ;;
    waterfall)
      [ -n "$data" ] || _die "waterfall 缺少数据" "格式：起点:数值,增减:±数值,..."
      IFS=',' read -ra items <<< "$data"
      [ "${#items[@]}" -ge 2 ] || _die "waterfall 至少需要 2 项" "当前只有 ${#items[@]} 项"
      for item in "${items[@]}"; do
        [ -n "$item" ] || continue
        case "$item" in *:*) ;; *) _die "waterfall 的数据项「$item」缺少冒号" "格式：标签:数值（可为负）" ;; esac
        v="${item##*:}"
        _isnum "$v" || _die "waterfall 的值「$v」不是数字" "格式：标签:数值（可为负）"
      done
      ;;
    histogram)'''

# ---- 补丁 1：注入 SKILL_DIR / _find_python / _layout_cols ----
PATCH_INFRA_ANCHOR = 'STATE_FILE="$DATA_DIR/dashboard.state"\n'
PATCH_INFRA = '''STATE_FILE="$DATA_DIR/dashboard.state"
mkdir -p "$DATA_DIR"

# v3：技能根目录（render.py 与 assets/ 所在处）
SKILL_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." 2>/dev/null && pwd)"

# v3：定位可用的 Python（用于渲染层与统计层）
_find_python() {
  if [ -n "${DASHBOARD_PYTHON:-}" ] && [ -x "$DASHBOARD_PYTHON" ]; then
    printf '%s' "$DASHBOARD_PYTHON"; return 0
  fi
  local c
  for c in python python3 py; do
    if command -v "$c" >/dev/null 2>&1; then
      if "$c" -c 'import sys; sys.exit(0 if sys.version_info>=(3,8) else 1)' >/dev/null 2>&1; then
        command -v "$c"; return 0
      fi
    fi
  done
  for c in "/c/Program Files/Python313/python.exe" "/c/Program Files/Python312/python.exe" \\
           "/usr/bin/python3" "/usr/local/bin/python3"; do
    [ -x "$c" ] && { printf '%s' "$c"; return 0; }
  done
  return 1
}

# v3：命名布局的列数（与 render.py 的 LAYOUTS 保持一致）
_layout_cols() {
  case "$1" in
    classic-strip)  echo 3 ;;
    control-center) echo 4 ;;
    status-board)   echo 2 ;;
    monitor-grid)   echo 4 ;;
    leaderboard)    echo 3 ;;
    wall)           echo 5 ;;
    list-detail)    echo 3 ;;
    map-hero)       echo 3 ;;
    *)              echo 3 ;;
  esac
}
'''

# ---- 补丁 2：layout 支持 8 种命名布局 ----
PATCH_LAYOUT_ANCHOR = '''cmd_layout() {
  local columns="${1:-3}"
  local gap="${2:-20}"
  _state_meta layout "${columns}x${gap}"
'''
PATCH_LAYOUT = '''cmd_layout() {
  local columns="${1:-3}"
  local gap="${2:-20}"

  # v3：8 种命名布局（来自 dashboard-design 的 layouts）
  case "$columns" in
    classic-strip|control-center|status-board|monitor-grid|leaderboard|wall|list-detail|map-hero)
      _state_meta layout "$columns"
      echo "✅ 布局已设为「${columns}」（$(_layout_cols "$columns") 列）"
      echo "   经典条带=classic-strip / 控制台=control-center / 状态板=status-board"
      echo "   监控阵列=monitor-grid / 排行榜=leaderboard / 大屏=wall"
      echo "   清单详情=list-detail / 主图优先=map-hero"
      return 0
      ;;
  esac

  _state_meta layout "${columns}x${gap}"
'''

# ---- 补丁 3：export 走 render.py ----
PATCH_EXPORT_ANCHOR = '''  if [ ! -s "$STATE_FILE" ]; then
    echo "❌ 看板为空。请先执行 create / widget / metric 添加内容，再 export。"
    return 1
  fi

'''
PATCH_EXPORT = '''  if [ ! -s "$STATE_FILE" ]; then
    echo "❌ 看板为空。请先执行 create / widget / metric 添加内容，再 export。"
    return 1
  fi

  # ---------- v3 渲染层：整合 dashboard-design 设计系统 ----------
  local _py _rp
  _py="$(_find_python || true)"
  _rp="$SKILL_DIR/scripts/render.py"
  if [ -n "$_py" ] && [ -f "$_rp" ]; then
    echo "🎨 渲染层 v3（design system: quiet / wordless / honest）"
    if "$_py" "$_rp" -o "$filename" --state "$STATE_FILE" --css "$SKILL_DIR/assets/design.css"; then
      return 0
    fi
    echo "⚠ 渲染层失败，回退到内置导出"
  else
    echo "ℹ 未找到 Python 或 render.py，使用内置导出（视觉效果为 v2 版）"
  fi

'''

# ---- 补丁 4：line 允许标签 ----
PATCH_LINE_ANCHOR = '''      for item in "${items[@]}"; do
        _isnum "$item" || _die "line 的数据项「$item」不是数字" "格式：数值,数值,数值（可为负）"
      done'''
PATCH_LINE = '''      # v3：允许「标签:值」形式，标签会显示在 x 轴（纯数值仍兼容）
      for item in "${items[@]}"; do
        local _v="${item##*:}"
        _isnum "$_v" || _die "line 的数据项「$item」不是数字" \\
          "格式：数值,数值 或 标签:值,标签:值（值可为负）"
      done'''

# ---- 补丁 6：area 也允许标签（histogram 仍要求纯数值）----
PATCH_AREA_ANCHOR = '''    area|histogram)
      [ -n "$data" ] || _die "$wtype 缺少数据" "格式：数值,数值,数值（至少 2 个）"
      IFS=',' read -ra items <<< "$data"
      [ "${#items[@]}" -ge 2 ] || _die "$wtype 至少需要 2 个数据点" "当前只有 ${#items[@]} 个"
      for item in "${items[@]}"; do
        _isnum "$item" || _die "$wtype 的数据项「$item」不是数字" "格式：数值,数值（histogram 为原始数值，会自动分箱）"
      done
      ;;'''
PATCH_AREA = '''    histogram)
      [ -n "$data" ] || _die "$wtype 缺少数据" "格式：原始数值,数值（至少 2 个，会自动分箱）"
      IFS=',' read -ra items <<< "$data"
      [ "${#items[@]}" -ge 2 ] || _die "$wtype 至少需要 2 个数据点" "当前只有 ${#items[@]} 个"
      for item in "${items[@]}"; do
        _isnum "$item" || _die "$wtype 的数据项「$item」不是数字" "histogram 为原始数值，会自动分箱"
      done
      ;;
    area)
      [ -n "$data" ] || _die "$wtype 缺少数据" "格式：数值,数值 或 标签:值,标签:值（至少 2 个）"
      IFS=',' read -ra items <<< "$data"
      [ "${#items[@]}" -ge 2 ] || _die "$wtype 至少需要 2 个数据点" "当前只有 ${#items[@]} 个"
      # v3：与 line 一致，允许「标签:值」，标签显示在 x 轴
      for item in "${items[@]}"; do
        local _av="${item##*:}"
        _isnum "$_av" || _die "$wtype 的数据项「$item」不是数字" "格式：数值,数值 或 标签:值,标签:值"
      done
      ;;'''

# ---- 补丁 5：agg 不再剥掉 line/area 的标签 ----
PATCH_STRIP_RE = re.compile(
    r"  # line / area 的数据格式是纯数值序列[^\n]*\n"
    r"  if \[ \"\$ctype\" = \"line\" \][\s\S]*?\n  fi\n\n", re.M)
PATCH_STRIP_NEW = ("  # v3：line / area 保留「标签:值」，让 x 轴能显示类目名\n"
                   "  # （上游此处会剥掉标签，导致折线图横轴只能显示序号）\n\n")


def check(text: str) -> dict:
    return {
        "infra": MARK_PY in text,
        "layout": MARK_LAYOUT in text,
        "export": MARK_EXPORT in text,
        "line": MARK_LINE in text,
        "area": MARK_AREA in text,
        "widgets": MARK_WIDGETS in text,
        "strip": "v3：line / area 保留" in text,
    }


def apply_widgets(text: str) -> str:
    """补丁 7：加 4 个领域通用组件的白名单 / 帮助 / 预览 / 校验。"""
    if MARK_WIDGETS in text:
        print("  ⏭  领域通用组件：已打过，跳过")
        return text
    steps = [
        ("_isnum 允许前导 +", P7_ISNUM_OLD, P7_ISNUM_NEW),
        ("类型白名单", P7_LIST_OLD, P7_LIST_NEW),
        ("帮助文本", P7_HELP_OLD, P7_HELP_NEW),
        ("预览分支", P7_PREVIEW_OLD, P7_PREVIEW_NEW),
        ("数据校验", P7_VALIDATE_OLD, P7_VALIDATE_NEW),
    ]
    for name, old, new in steps:
        if old not in text:
            raise SystemExit(f"❌ 领域通用组件／{name}：锚点未命中，上游结构可能已变。\n"
                             f"   请手工检查 scripts/dashboard.sh 的对应段落。")
        text = text.replace(old, new, 1)
    print("  ✅ 领域通用组件（sparkline / bullet / uptime / waterfall）：已打上")
    return text


def apply_one(text: str, mark: str, name: str, anchor: str, replacement: str) -> str:
    if mark in text:
        print(f"  ⏭  {name}：已打过，跳过")
        return text
    if anchor not in text:
        raise SystemExit(f"❌ {name}：锚点未命中，上游结构可能已变。\n"
                         f"   请手工检查 scripts/dashboard.sh，或把本脚本的锚点更新后再跑。")
    print(f"  ✅ {name}：已打上")
    return text.replace(anchor, replacement, 1)


def main(argv=None):
    ap = argparse.ArgumentParser(description="把 v3 改造重新打进 dashboard.sh")
    ap.add_argument("--check", action="store_true", help="只检查状态")
    ap.add_argument("--revert", action="store_true", help="从 .v3bak 还原")
    args = ap.parse_args(argv)

    if not TARGET.exists():
        sys.exit(f"❌ 找不到 {TARGET}\n   先跑 python scripts/restore_binaries.py")
    text = TARGET.read_text(encoding="utf-8")

    if args.revert:
        if not BACKUP.exists():
            sys.exit("❌ 没有找到 .v3bak 备份，无法还原")
        shutil.copy2(BACKUP, TARGET)
        print(f"✅ 已从 {BACKUP.name} 还原 dashboard.sh")
        return 0

    st = check(text)
    if args.check:
        print("v3 补丁状态：")
        for k, v in st.items():
            print(f"  {'✅' if v else '❌'} {k}")
        print("\n全部 ✅ 表示改造完整；有 ❌ 就跑 python scripts/apply_v3_patch.py")
        return 0 if all(st.values()) else 1

    if all(st.values()):
        print("✅ v3 补丁已全部在位，无需改动")
        return 0

    # 首次打补丁先备份原版
    if not BACKUP.exists():
        shutil.copy2(TARGET, BACKUP)
        print(f"  📦 已备份原版 → {BACKUP.name}")

    print("开始打 v3 补丁：")
    text = apply_one(text, MARK_PY, "基础设施（SKILL_DIR / _find_python / _layout_cols）",
                     PATCH_INFRA_ANCHOR, PATCH_INFRA)
    text = apply_one(text, MARK_LAYOUT, "layout 命名布局",
                     PATCH_LAYOUT_ANCHOR, PATCH_LAYOUT)
    text = apply_one(text, MARK_EXPORT, "export 走 render.py",
                     PATCH_EXPORT_ANCHOR, PATCH_EXPORT)
    text = apply_one(text, MARK_LINE, "line 允许标签",
                     PATCH_LINE_ANCHOR, PATCH_LINE)
    text = apply_one(text, MARK_AREA, "area 允许标签（histogram 保持纯数值）",
                     PATCH_AREA_ANCHOR, PATCH_AREA)
    text = apply_widgets(text)

    if "v3：line / area 保留" not in text:
        new_text, n = PATCH_STRIP_RE.subn(PATCH_STRIP_NEW, text, count=1)
        if n:
            text = new_text
            print("  ✅ agg 保留 line/area 标签：已打上")
        else:
            print("  ⚠ agg 剥标签段落未找到（可能上游已改）——检查 agg line 的 x 轴是否正常")
    else:
        print("  ⏭  agg 保留标签：已打过，跳过")

    TARGET.write_text(text, encoding="utf-8")
    st = check(text)
    print("\n自检：")
    for k, v in st.items():
        print(f"  {'✅' if v else '❌'} {k}")
    if not all(st.values()):
        print("\n⚠ 有补丁未生效，请检查上面的报错")
        return 1
    print(f"\n✅ v3 补丁完成（{len(text)} 字节）")
    print("   验证：bash scripts/dashboard.sh export /tmp/t.html 应打印「🎨 渲染层 v3」")
    return 0


if __name__ == "__main__":
    sys.exit(main())
