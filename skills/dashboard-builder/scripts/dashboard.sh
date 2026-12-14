#!/usr/bin/env bash
set -euo pipefail

# Dashboard Builder — 数据看板构建器
# Usage: bash scripts/dashboard.sh <command> [args...]

CMD="${1:-help}"
shift 2>/dev/null || true

# ---------- 状态存储（本次修复新增）----------
# 原版每个命令只向终端打印、彼此完全独立，因此 export 无内容可导。
# 这里把每次调用追加到 TSV 状态文件，export 才能渲染出真实看板。
DATA_DIR="${DASHBOARD_BUILDER_DIR:-$HOME/.dashboard-builder}"
STATE_FILE="$DATA_DIR/dashboard.state"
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
  for c in "/c/Program Files/Python313/python.exe" "/c/Program Files/Python312/python.exe" \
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
mkdir -p "$DATA_DIR"

_state_append() {   # 5 字段 TSV: kind / a / b / c / d
  printf '%s\t%s\t%s\t%s\t%s\n' "$1" "$2" "$3" "$4" "$5" >> "$STATE_FILE"
}
_state_meta() { _state_append meta "$1" "$2" "" ""; }
_state_get() {      # 取某个 meta 的最后一次写入
  [ -f "$STATE_FILE" ] || return 0
  awk -F'\t' -v k="$1" '$1=="meta" && $2==k { v=$3 } END { if (v!="") print v }' "$STATE_FILE" || true
}
_state_reset() { : > "$STATE_FILE"; }

show_help() {
  cat <<'EOF'
Dashboard Builder — 数据看板构建器

Commands:
  create <title> [description]          创建新看板（会清空当前状态）
  widget <type> <title> <data>          添加组件 (bar|line|pie|number|progress|table|scatter|grouped|stacked|area|histogram|radar|heatmap|gauge|funnel|sparkline|bullet|uptime|waterfall)
  metric <name> <value> [change] [dir]  添加 KPI 指标卡 (dir: up|down|stable)
  layout <columns> [gap]                设置布局 (列数, 间距px)
  theme <name>                          切换主题 (business|light|dark|corporate|startup)
  agg <type> <csv> <维度列> <度量列> <聚合> [标题]
                                        读 CSV 自动聚合后添加组件
                                        type: bar|pie|line|scatter|metric
                                        聚合: sum|mean|count|max|min|rate
                                        占比: agg <type> <csv> <维度> <列> rate <运算符> <阈值>
                                              运算符 >= > <= < == !=，输出 0-100 百分比
                                        metric 用: agg metric <csv> - <度量列> <聚合> [标题]
                                        多度量: agg grouped <csv> <维度> <度量1,度量2> <聚合>
                                        分箱:   agg histogram <csv> - <度量列> [分箱数]
                                        交叉:   agg heatmap <csv> <行维> <列维> <度量> <聚合>
  probe <csv>                           探查 CSV 的字段、类型与可用列
  stats <csv> <列名>                    单列描述统计（均值/中位数/标准差/四分位）
  corr <csv> <列1> [列2] ...            多列皮尔逊相关矩阵 + 发散热力图
  export <filename>                     读取状态并写出 HTML
  reset                                 清空当前看板状态
  help                                  显示帮助

Examples:
  dashboard.sh create "销售日报" "2024年Q1销售数据"
  dashboard.sh widget bar "月销售" "Jan:120,Feb:150,Mar:180"
  dashboard.sh widget number "总营收" "¥1,250,000" "+12.5%"
  dashboard.sh widget progress "目标完成率" "78"
  dashboard.sh metric "DAU" "15,230" "+8.2%" "up"
  dashboard.sh layout 3 20
  dashboard.sh theme dark
  dashboard.sh export dashboard.html

  Powered by BytesAgain | bytesagain.com | hello@bytesagain.com
EOF
}

cmd_create() {
  local title="${1:?请提供看板标题}"
  local desc="${2:-}"
  _state_reset                      # 新建看板 = 清空旧状态
  _state_meta title "$title"
  _state_meta desc "$desc"
  cat <<EOF
╔══════════════════════════════════════════════════════════════╗
║  📊 数据看板创建成功                                          ║
╠══════════════════════════════════════════════════════════════╣
║                                                              ║
║  标题: ${title}
║  描述: ${desc:-（无）}
║  创建时间: $(date '+%Y-%m-%d %H:%M:%S')
║                                                              ║
║  📋 下一步操作:                                               ║
║  1. 添加组件:  dashboard.sh widget bar "图表名" "数据"         ║
║  2. 添加指标:  dashboard.sh metric "KPI名" "数值"             ║
║  3. 设置布局:  dashboard.sh layout 3                          ║
║  4. 选择主题:  dashboard.sh theme dark                        ║
║  5. 导出文件:  dashboard.sh export output.html                ║
║                                                              ║
╚══════════════════════════════════════════════════════════════╝

### 看板结构（Markdown预览）

# 📊 ${title}
${desc:+> $desc}

---

| 区域 | 建议组件 | 说明 |
|------|---------|------|
| 顶部 | number/metric | KPI核心指标，一眼看全局 |
| 中部 | bar/line | 趋势和对比图表 |
| 底部 | table/progress | 明细数据和进度跟踪 |

💡 建议：先用 \`widget\` 添加 3-8 个组件（不超过 8 个），再用 \`export\` 生成HTML
EOF
}

cmd_widget() {
  local wtype="${1:?请指定组件类型: bar|line|pie|number|progress|table|scatter|grouped|stacked|area|histogram|radar|heatmap|gauge|funnel}"
  local title="${2:?请提供组件标题}"
  local data="${3:-}"
  _validate_widget "$wtype" "$title" "$data"
  _state_append widget "$wtype" "$title" "$data" "${4:-}"

  case "$wtype" in
    bar)
      echo "## 📊 柱状图组件: ${title}"
      echo ""
      echo '```'
      echo "类型: 柱状图 (Bar Chart)"
      echo "标题: ${title}"
      echo "数据: ${data}"
      echo ""
      if [[ -n "$data" ]]; then
        # Parse data and draw ASCII bar chart（支持小数）
        local max_val=0
        local items=()
        IFS=',' read -ra pairs <<< "$data"
        for pair in "${pairs[@]}"; do
          local label="${pair%%:*}"
          local val="${pair##*:}"
          _isnum "$val" || continue
          items+=("${label}:${val}")
          max_val="$(_fmax "$max_val" "$val")"
        done
        local bar_width=30
        for item in "${items[@]}"; do
          local label="${item%%:*}"
          local val="${item##*:}"
          local bar_len
          bar_len="$(_round "$(awk -v v="$val" -v m="$max_val" -v w="$bar_width" 'BEGIN{ if (m+0 > 0) print v*w/m; else print 0 }')")"
          local bar=""
          for ((i=0; i<bar_len; i++)); do bar+="█"; done
          printf "  %-10s |%-${bar_width}s| %s\n" "$label" "$bar" "$val"
        done
      fi
      echo '```'
      echo ""
      echo "✅ 柱状图组件已添加到看板"
      ;;
    line)
      echo "## 📈 折线图组件: ${title}"
      echo ""
      echo '```'
      echo "类型: 折线图 (Line Chart)"
      echo "标题: ${title}"
      echo "数据: ${data}"
      echo ""
      if [[ -n "$data" ]]; then
        IFS=',' read -ra pairs <<< "$data"
        local vals=()
        local labels=()
        local max_val=0
        local min_val=999999999
        for pair in "${pairs[@]}"; do
          local v="${pair##*:}"
          _isnum "$v" || continue
          labels+=("${pair%%:*}")
          local vi; vi="$(_round "$v")"   # ASCII 图按取整整数绘制（支持小数输入）
          vals+=("$vi")
          (( vi > max_val )) && max_val=$vi
          (( vi < min_val )) && min_val=$vi
        done
        local height=8
        local range=$((max_val - min_val))
        (( range == 0 )) && range=1
        for ((row=height; row>=0; row--)); do
          local threshold=$(( min_val + range * row / height ))
          printf "%8s │ " "$threshold"
          for v in "${vals[@]}"; do
            local level=$(( (v - min_val) * height / range ))
            if (( level == row )); then
              printf "● "
            elif (( level > row )); then
              printf "│ "
            else
              printf "  "
            fi
          done
          echo ""
        done
        printf "%8s └─" ""
        for l in "${labels[@]}"; do printf "──"; done
        echo ""
        printf "%10s" ""
        for l in "${labels[@]}"; do printf "%-2s" "$l"; done
        echo ""
      fi
      echo '```'
      echo ""
      echo "✅ 折线图组件已添加到看板"
      ;;
    pie)
      echo "## 🥧 饼图组件: ${title}"
      echo ""
      echo '```'
      echo "类型: 饼图 (Pie Chart)"
      echo "标题: ${title}"
      echo "数据: ${data}"
      echo ""
      if [[ -n "$data" ]]; then
        local total=0
        IFS=',' read -ra pairs <<< "$data"
        for pair in "${pairs[@]}"; do
          local val="${pair##*:}"
          _isnum "$val" || continue
          total="$(_fadd "$total" "$val")"
        done
        local symbols=("█" "▓" "▒" "░" "◆" "◇" "●" "○")
        local idx=0
        echo "  分布:"
        for pair in "${pairs[@]}"; do
          local label="${pair%%:*}"
          local val="${pair##*:}"
          _isnum "$val" || continue
          local pct=0
          pct="$(_pct "$val" "$total")"
          local bar_len=$((pct / 3))
          local bar=""
          local sym="${symbols[$((idx % ${#symbols[@]}))]}"
          for ((i=0; i<bar_len; i++)); do bar+="$sym"; done
          printf "  %s %-10s %3d%% %s\n" "$sym" "$label" "$pct" "$bar"
          idx=$((idx + 1))
        done
        echo ""
        echo "  总计: ${total}"
      fi
      echo '```'
      echo ""
      echo "✅ 饼图组件已添加到看板"
      ;;
    number)
      local change="${4:-}"
      echo "## 🔢 数字卡片: ${title}"
      echo ""
      echo '```'
      echo "┌────────────────────────────┐"
      echo "│  ${title}"
      printf "│  %-26s│\n" "${data}"
      if [[ -n "$change" ]]; then
        local arrow="→"
        if [[ "$change" == +* ]]; then arrow="↑"; fi
        if [[ "$change" == -* ]]; then arrow="↓"; fi
        printf "│  %s %-24s│\n" "$arrow" "$change"
      fi
      echo "└────────────────────────────┘"
      echo '```'
      echo ""
      echo "✅ 数字卡片已添加到看板"
      ;;
    progress)
      echo "## 📊 进度条组件: ${title}"
      echo ""
      local pct="${data:-0}"
      _isnum "$pct" || pct=0
      local pct_i; pct_i="$(_round "$pct")"   # 条格按取整整数绘制（支持小数输入）
      local filled=$((pct_i / 5))
      local empty=$((20 - filled))
      local bar=""
      for ((i=0; i<filled; i++)); do bar+="█"; done
      for ((i=0; i<empty; i++)); do bar+="░"; done
      echo '```'
      echo "┌────────────────────────────┐"
      echo "│  ${title}"
      echo "│  [${bar}] ${pct}%"
      echo "└────────────────────────────┘"
      echo '```'
      echo ""
      echo "✅ 进度条组件已添加到看板"
      ;;
    table)
      echo "## 📋 表格组件: ${title}"
      echo ""
      echo "数据: ${data}"
      echo ""
      echo "✅ 表格组件已添加到看板"
      ;;
    grouped|stacked|area|histogram|radar|heatmap|gauge|funnel)
      echo "## 📊 ${wtype} 组件: ${title}"
      echo ""
      echo "数据: ${data}"
      [ -n "${4:-}" ] && echo "系列/参数: ${4}"
      echo ""
      echo "✅ ${wtype} 组件已添加到看板"
      ;;
    scatter)
      echo "## 🎯 散点图组件: ${title}"
      echo ""
      echo '```'
      echo "类型: 散点图 (Scatter Plot)"
      echo "标题: ${title}"
      echo "数据: ${data}"
      echo '```'
      echo ""
      echo "✅ 散点图组件已添加到看板"
      ;;
    sparkline|bullet|uptime|waterfall)
      echo "## 📊 ${wtype} 组件: ${title}"
      echo ""
      echo "数据: ${data}"
      echo ""
      echo "✅ 组件已添加（该类型在导出的 HTML 中渲染，无 ASCII 预览）"
      ;;
    *)
      echo "❌ 未知组件类型: ${wtype}"
      echo "支持: bar, line, pie, number, progress, table, scatter, grouped, stacked, area, histogram, radar, heatmap, gauge, funnel"
      return 1
      ;;
  esac
}

cmd_metric() {
  local name="${1:?请提供指标名称}"
  local value="${2:?请提供指标数值}"
  local change="${3:-}"
  local direction="${4:-stable}"
  _state_append metric "$name" "$value" "$change" "$direction"

  local icon="→"
  local color_hint="neutral"
  case "$direction" in
    up)   icon="↑"; color_hint="green (positive)" ;;
    down) icon="↓"; color_hint="red (negative)" ;;
    *)    icon="→"; color_hint="gray (stable)" ;;
  esac

  echo "## 📌 KPI 指标卡片"
  echo ""
  echo '```'
  echo "┌─────────────────────────────────┐"
  printf "│  📌 %-28s│\n" "${name}"
  echo "│                                 │"
  printf "│  %-31s│\n" "${value}"
  if [[ -n "$change" ]]; then
    printf "│  %s %-29s│\n" "$icon" "${change}"
  fi
  printf "│  趋势: %-25s│\n" "${color_hint}"
  echo "│                                 │"
  echo "└─────────────────────────────────┘"
  echo '```'
  echo ""
  echo "✅ KPI指标卡片已添加"
}

cmd_layout() {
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

  cat <<EOF
## 🔧 布局配置

\`\`\`
布局模式: CSS Grid
列数: ${columns}
间距: ${gap}px

┌─────────┬─────────┬─────────┐
EOF

  local col_display=""
  for ((i=1; i<=columns; i++)); do
    if [[ -n "$col_display" ]]; then col_display+=" │ "; fi
    col_display+="  Col ${i}  "
  done
  echo "│ ${col_display} │"

  cat <<EOF
├─────────┼─────────┼─────────┤
│ Widget  │ Widget  │ Widget  │
│   1     │   2     │   3     │
├─────────┼─────────┼─────────┤
│ Widget  │ Widget  │ Widget  │
│   4     │   5     │   6     │
└─────────┴─────────┴─────────┘

CSS Grid 样式:
  display: grid;
  grid-template-columns: repeat(${columns}, 1fr);
  gap: ${gap}px;
\`\`\`

✅ 布局已配置为 ${columns} 列，间距 ${gap}px
EOF
}

cmd_theme() {
  local theme="${1:-light}"
  _state_meta theme "$theme"

  case "$theme" in
    light)
      cat <<'EOF'
## 🎨 主题: Light (浅色)

```
背景色:   #FFFFFF (白色)
卡片背景:  #F8F9FA (浅灰)
文字颜色:  #212529 (深灰)
主色调:    #4361EE (蓝色)
成功色:    #2EC4B6 (青绿)
警告色:    #FF6B6B (红色)
边框:     #DEE2E6 (灰色)
阴影:     0 2px 8px rgba(0,0,0,0.1)
```

✅ 已切换到 Light 主题 — 适合打印和投影
EOF
      ;;
    dark)
      cat <<'EOF'
## 🎨 主题: Dark (深色)

```
背景色:   #1A1A2E (深蓝黑)
卡片背景:  #16213E (深蓝)
文字颜色:  #E8E8E8 (浅灰)
主色调:    #00D2FF (荧光蓝)
成功色:    #00F5D4 (荧光绿)
警告色:    #FF6B6B (珊瑚红)
边框:     #2A2A4A (暗紫)
阴影:     0 4px 12px rgba(0,0,0,0.3)
```

✅ 已切换到 Dark 主题 — 适合大屏展示和监控
EOF
      ;;
    corporate)
      cat <<'EOF'
## 🎨 主题: Corporate (商务)

```
背景色:   #F5F5F5 (米灰)
卡片背景:  #FFFFFF (白色)
文字颜色:  #333333 (深灰)
主色调:    #1B4F72 (商务蓝)
成功色:    #27AE60 (深绿)
警告色:    #E74C3C (正红)
边框:     #BDC3C7 (银灰)
阴影:     0 1px 4px rgba(0,0,0,0.08)
```

✅ 已切换到 Corporate 主题 — 适合商务汇报
EOF
      ;;
    business)
      cat <<'EOF'
## 🎨 主题: Business (商务蓝)
EOF
      cat <<'EOF'

```
背景色:   #F0F2F5 (浅灰)
卡片背景:  #FFFFFF (白)
文字颜色:  #333333 (深灰)
主色调:    #1A73E8 (Google 蓝)
成功色:    #34A853 (Google 绿)
警告色:    #EA4335 (Google 红)
头部:      linear-gradient(135deg, #1A73E8, #4285F4)
```
EOF
      cat <<'EOF'

✅ 已切换到 Business 主题 — 移植自 dashboard-gen
EOF
      ;;
    startup)
      cat <<'EOF'
## 🎨 主题: Startup (活力)

```
背景色:   #FAFAFA (近白)
卡片背景:  #FFFFFF (白色)
文字颜色:  #2D3436 (墨灰)
主色调:    #6C5CE7 (紫色)
成功色:    #00B894 (翠绿)
警告色:    #FDCB6E (琥珀)
强调色:    #FD79A8 (粉红)
边框:     #DFE6E9 (云灰)
阴影:     0 4px 16px rgba(108,92,231,0.15)
圆角:     12px
```

✅ 已切换到 Startup 主题 — 适合产品演示
EOF
      ;;
    *)
      echo "❌ 未知主题: ${theme}"
      echo "可选: business, light, dark, corporate, startup"
      return 1
      ;;
  esac
}

# ================= 渲染层（本次修复新增） =================
_esc() {   # 纯 bash 内置实现：原版对每个字段 fork 一次 sed，全表渲染近千次 fork 会被沙箱中途终止
  local s="$1"
  s="${s//&/\&amp;}"; s="${s//</\&lt;}"; s="${s//>/\&gt;}"; s="${s//\"/\&quot;}"
  printf '%s' "$s"
}

_theme_palette() {
  HDR=""; HDRINK=""; HDRSUB=""      # 头部底色：默认为空（无底色）
  BARMONO=""                        # 非空则柱状图用主色单色渲染（颜色不编码信息时更干净）
  case "$1" in
    business)  BG="#F0F2F5"; CARD="#FFFFFF"; INK="#333333"; MUT="#6B7280"; BRD="#E0E0E0"; PRI="#1A73E8"; OK="#34A853"
               HDR="linear-gradient(135deg, #1A73E8, #4285F4)"; HDRINK="#FFFFFF"; HDRSUB="rgba(255,255,255,0.85)"
               BARMONO="1"
               WARN="#EA4335"; GOLD="#FBBC04"; PURP="#7B61FF"; TEAL="#00ACC1"; ORNG="#F57C00" ;;
    light)     BG="#FFFFFF"; CARD="#F8F9FA"; INK="#212529"; MUT="#6C757D"; BRD="#DEE2E6"; PRI="#4361EE"; OK="#2EC4B6"
               BARMONO="1"
               WARN="#FF6B6B"; GOLD="#FFD700"; PURP="#A855F7"; TEAL="#4ECDC4"; ORNG="#FF8C00" ;;
    corporate) BG="#F5F5F5"; CARD="#FFFFFF"; INK="#333333"; MUT="#7F8C8D"; BRD="#BDC3C7"; PRI="#1B4F72"; OK="#27AE60"
               BARMONO="1"
               WARN="#E74C3C"; GOLD="#F39C12"; PURP="#8E44AD"; TEAL="#16A085"; ORNG="#D35400" ;;
    startup)   BG="#FAFAFA"; CARD="#FFFFFF"; INK="#2D3436"; MUT="#8A9499"; BRD="#DFE6E9"; PRI="#6C5CE7"; OK="#00B894"
               WARN="#FF7675"; GOLD="#FDCB6E"; PURP="#A29BFE"; TEAL="#00CEC9"; ORNG="#E17055" ;;
    *)         BG="#1A1A2E"; CARD="#16213E"; INK="#E8E8E8"; MUT="#7A8BA8"; BRD="#2A2A4A"; PRI="#00D2FF"; OK="#00F5D4"
               WARN="#FF6B6B"; GOLD="#FFD700"; PURP="#A855F7"; TEAL="#4ECDC4"; ORNG="#FF8C00" ;;
  esac
  [ -n "$HDR" ] || HDR="transparent"
  [ -n "$HDRINK" ] || HDRINK="$PRI"
  [ -n "$HDRSUB" ] || HDRSUB="$MUT"
}
_pick() {   # 结果写入全局 _COL（原版用 echo + 命令替换，每次 fork 一个子 shell）
  case "$(( $1 % 7 ))" in
  0) _COL="$PRI" ;; 1) _COL="$OK" ;; 2) _COL="$GOLD" ;; 3) _COL="$WARN" ;;
  4) _COL="$PURP" ;; 5) _COL="$TEAL" ;; *) _COL="$ORNG" ;; esac
}

# 颜色插值：_mix <hexFrom> <hexTo> <0..1> → 结果写入 _MIX（纯 awk，不依赖 gawk 的 hex 字面量）
_mix() {
  _MIX="$(awk -v A="$1" -v B="$2" -v T="$3" '
    function hx(c) { return index("0123456789abcdef", tolower(c)) - 1 }
    function v2(s) { return hx(substr(s,1,1)) * 16 + hx(substr(s,2,1)) }
    BEGIN {
      ar = v2(substr(A,2,2)); ag = v2(substr(A,4,2)); ab = v2(substr(A,6,2))
      br = v2(substr(B,2,2)); bg = v2(substr(B,4,2)); bb = v2(substr(B,6,2))
      printf "#%02X%02X%02X", int(ar+(br-ar)*T+0.5), int(ag+(bg-ag)*T+0.5), int(ab+(bb-ab)*T+0.5)
    }')"
}

# ---------- 数值工具（小数支持修复）----------
# _isnum 现接受整数与小数（含负号、.5 形式）
_isnum() { [[ "${1:-}" =~ ^[+-]?([0-9]+(\.[0-9]*)?|\.[0-9]+)$ ]]; }
# 注：v3 允许前导 +（瀑布图常写 +320 / -90 表示增减）
# 浮点比较：a > b 时返回 0
_fgt() { awk -v a="$1" -v b="$2" 'BEGIN{exit !(a+0 > b+0)}'; }
# 取两数较大者（保留原始字符串精度）
_fmax() { awk -v a="$1" -v b="$2" 'BEGIN{printf "%.10g", (a+0 >= b+0) ? a : b}'; }
_fmin() { awk -v a="$1" -v b="$2" 'BEGIN{printf "%.10g", (a+0 <= b+0) ? a : b}'; }
# 浮点加法（%.10g 避免 0.30000000000000004 类噪声）
_fadd() { awk -v a="$1" -v b="$2" 'BEGIN{printf "%.10g", a+b}'; }
# 四舍五入到整数（向远离 0 方向取整）
_round() { awk -v x="${1:-0}" 'BEGIN{printf "%d", (x<0) ? x-0.5 : x+0.5}'; }
# 百分比取整：v/m*100，m 为 0 时返回 0
_pct() { awk -v v="$1" -v m="$2" 'BEGIN{ if (m+0 == 0) print 0; else printf "%d", (v*100/m) + ((v*100/m<0) ? -0.5 : 0.5) }'; }

# ================= 输入校验（v2.1.0 新增） =================
# 原则：宁可当场报错，也不要静默产出一张错误的图。
_die() {
  echo "❌ $1" >&2
  shift
  local m
  for m in "$@"; do echo "   $m" >&2; done
  exit 1
}

_validate_widget() {
  local wtype="$1" title="$2" data="$3"
  local items=() item lab v

  case "$wtype" in
    bar|pie|line|progress|table|number|scatter|grouped|stacked|area|histogram|radar|heatmap|gauge|funnel|sparkline|bullet|uptime|waterfall) ;;
    *) _die "未知组件类型: $wtype" "支持: bar, line, pie, number, progress, table, scatter, grouped, stacked, area, histogram, radar, heatmap, gauge, funnel" ;;
  esac

  [ -n "$title" ] || _die "组件标题不能为空"

  case "$wtype" in
    bar|pie)
      [ -n "$data" ] || _die "$wtype 缺少数据" "格式：标签:数值,标签:数值"
      IFS=',' read -ra items <<< "$data"
      for item in "${items[@]}"; do
        [ -n "$item" ] || _die "$wtype 的数据里有空的逗号分段" "输入：$data"
        case "$item" in
          *:*) ;;
          *) _die "$wtype 的数据项「$item」缺少冒号" \
                  "格式应为 标签:数值" \
                  "若本意是千分位（如 A:1,250），请去掉逗号 —— 逗号是字段分隔符，千分位只在 number 组件里可用" ;;
        esac
        lab="${item%%:*}"; v="${item##*:}"
        [ -n "$lab" ] || _die "$wtype 的数据项「$item」标签为空"
        _isnum "$v" || _die "$wtype 的数据项「$item」里「$v」不是数字" \
                         "可用：整数 12、小数 12.5"
        case "$v" in
          -*) _die "$wtype 不接受负数（「$item」）" \
                  "条形长度/占比对负数没有意义；要表达增减请用 line 组件或 metric 方向参数" ;;
        esac
      done
      ;;
    grouped|stacked|radar)
      [ -n "$data" ] || _die "$wtype 缺少数据" "格式：类目:值1:值2（多系列）"
      IFS=',' read -ra items <<< "$data"
      for item in "${items[@]}"; do
        [ -n "$item" ] || continue
        IFS=':' read -ra parts <<< "$item"
        [ "${#parts[@]}" -ge 2 ] || _die "$wtype 的数据项「$item」至少要有 类目:值" "格式：类目:值1:值2"
        local _pi
        for (( _pi = 1; _pi < ${#parts[@]}; _pi++ )); do
          _isnum "${parts[$_pi]}" || _die "$wtype 的「${parts[$_pi]}」不是数字" "格式：类目:值1:值2"
        done
      done
      ;;
    heatmap)
      [ -n "$data" ] || _die "heatmap 缺少数据" "格式：行:列:值,行:列:值"
      IFS=',' read -ra items <<< "$data"
      for item in "${items[@]}"; do
        [ -n "$item" ] || continue
        IFS=':' read -ra parts <<< "$item"
        [ "${#parts[@]}" -eq 3 ] || _die "heatmap 的数据项「$item」应为 行:列:值 三段" "当前是 ${#parts[@]} 段"
        _isnum "${parts[2]}" || _die "heatmap 的值「${parts[2]}」不是数字" "格式：行:列:值"
      done
      ;;
    gauge)
      [ -n "$data" ] || _die "gauge 缺少数据" "格式：标签:数值（0-100）"
      IFS=',' read -ra items <<< "$data"
      for item in "${items[@]}"; do
        [ -n "$item" ] || continue
        lab="${item%%:*}"; v="${item##*:}"
        _isnum "$v" || _die "gauge 的值「$v」不是数字" "格式：标签:数值（0-100）"
        if _fgt "$v" 100 || _fgt 0 "$v"; then _die "gauge 的值必须在 0-100 之间" "当前：$item"; fi
      done
      ;;
    funnel)
      [ -n "$data" ] || _die "funnel 缺少数据" "格式：阶段:数值,阶段:数值"
      IFS=',' read -ra items <<< "$data"
      [ "${#items[@]}" -ge 2 ] || _die "funnel 至少需要 2 级" "当前 ${#items[@]} 级"
      for item in "${items[@]}"; do
        [ -n "$item" ] || continue
        case "$item" in *:*) ;; *) _die "funnel 的数据项「$item」缺少冒号" "格式：阶段:数值" ;; esac
        v="${item##*:}"
        _isnum "$v" || _die "funnel 的值「$v」不是数字" "格式：阶段:数值"
        case "$v" in -*) _die "funnel 不接受负数（「$item」）" ;; esac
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
    histogram)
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
      ;;
    scatter)
      [ -n "$data" ] || _die "scatter 缺少数据" "格式：x:y,x:y（至少 2 个点）"
      IFS=',' read -ra items <<< "$data"
      [ "${#items[@]}" -ge 2 ] || _die "scatter 至少需要 2 个点" "当前只有 ${#items[@]} 个"
      for item in "${items[@]}"; do
        case "$item" in
          *:*) ;;
          *) _die "scatter 的数据项「$item」缺少冒号" "格式应为 x:y" ;;
        esac
        lab="${item%%:*}"; v="${item##*:}"
        _isnum "$lab" || _die "scatter 的 x 值「$lab」不是数字" "格式：x:y，x 与 y 都必须是数字"
        _isnum "$v" || _die "scatter 的 y 值「$v」不是数字" "格式：x:y，x 与 y 都必须是数字"
      done
      ;;
    line)
      [ -n "$data" ] || _die "line 缺少数据" "格式：数值,数值,数值（至少 2 个）"
      IFS=',' read -ra items <<< "$data"
      [ "${#items[@]}" -ge 2 ] || _die "line 至少需要 2 个数据点" "当前只有 ${#items[@]} 个"
      # v3：允许「标签:值」形式，标签会显示在 x 轴（纯数值仍兼容）
      for item in "${items[@]}"; do
        local _v="${item##*:}"
        _isnum "$_v" || _die "line 的数据项「$item」不是数字" \
          "格式：数值,数值 或 标签:值,标签:值（值可为负）"
      done
      ;;
    progress)
      [ -n "$data" ] || _die "progress 缺少数据" "格式：0-100 的数值"
      _isnum "$data" || _die "progress 的值「$data」不是数字" "格式：0-100 的数值"
      if _fgt "$data" 100 || _fgt 0 "$data"; then
        _die "progress 的值必须在 0-100 之间" "当前：$data"
      fi
      ;;
    table)
      [ -n "$data" ] || _die "table 缺少数据" "格式：表头1:表头2|行1列1:行1列2"
      case "$data" in
        *'|'*) ;;
        *) _die "table 至少需要表头和一行数据，用 | 分隔" "当前输入里没有 | 分隔符" ;;
      esac
      ;;
    number)
      [ -n "$data" ] || _die "number 缺少数据" "格式：任意文本，如 ¥1,250,000"
      ;;
  esac
}

# ---------- CSV 解析与聚合（v2.3.0，从 dashboard-gen 移植的自动聚合）----------
_AWK_CSV='
function split_csv(line, arr,   i, c, inQ, f, n) {
  n = 0; f = ""; inQ = 0
  for (i = 1; i <= length(line); i++) {
    c = substr(line, i, 1)
    if (inQ) {
      if (c == "\"") { if (substr(line, i+1, 1) == "\"") { f = f "\""; i++ } else inQ = 0 }
      else f = f c
    } else {
      if (c == "\"") inQ = 1
      else if (c == ",") { arr[++n] = f; f = "" }
      else f = f c
    }
  }
  arr[++n] = f
  return n
}
function trim(s,   b) {
  b = sprintf("%c%c%c", 239, 187, 191)          # UTF-8 BOM
  if (index(s, b) == 1) s = substr(s, 4)
  gsub(/^[ \t\r]+|[ \t\r]+$/, "", s); return s
}
function isnum(s) { return (s ~ /^-?([0-9]+(\.[0-9]*)?|\.[0-9]+)$/) }
function num2s(x,   s) {
  if (x == int(x) && x < 1e15 && x > -1e15) return sprintf("%d", x)
  s = sprintf("%.2f", x); sub(/0+$/, "", s); sub(/\.$/, "", s); return s
}
'

_AWK_AGG='
NR == 1 {
  n = split_csv($0, h)
  for (i = 1; i <= n; i++) { h[i] = trim(h[i]); if (h[i] == DIM) di = i; if (h[i] == MEAS) mi = i }
  if (!di)                  { print "E|找不到维度列"; fatal = 1; exit }
  if (HOW != "count" && !mi) { print "E|找不到度量列"; fatal = 1; exit }
  next
}
{
  n = split_csv($0, f)
  g = (di <= n) ? trim(f[di]) : ""
  if (g == "") next
  if (!(g in seen)) { seen[g] = 1; order[++k] = g }
  if (HOW == "count") { cnt[g]++; next }
  v = (mi <= n) ? trim(f[mi]) : ""
  if (v == "" || !isnum(v)) next
  v = v + 0
  if (!(g in s)) { s[g] = v; mn[g] = v; mx[g] = v } else { s[g] += v; if (v < mn[g]) mn[g] = v; if (v > mx[g]) mx[g] = v }
  nc[g]++
}
END {
  if (fatal) exit 1
  if (k == 0) { print "E|没有可聚合的数据行"; exit 1 }
  for (i = 1; i <= k; i++) {
    g = order[i]
    if      (HOW == "count") r = cnt[g] + 0
    else if (HOW == "sum")   r = s[g]
    else if (HOW == "mean")  r = (nc[g] > 0) ? s[g] / nc[g] : 0
    else if (HOW == "max")   r = mx[g]
    else                     r = mn[g]
    printf "%s%s:%s", (i > 1 ? "," : ""), g, num2s(r)
  }
  printf "\n"
}
'

_AWK_STAT='
NR == 1 {
  n = split_csv($0, h)
  for (i = 1; i <= n; i++) { h[i] = trim(h[i]); if (h[i] == MEAS) mi = i }
  if (HOW != "count" && !mi) { print "E|找不到度量列"; fatal = 1; exit }
  next
}
{
  if (HOW == "count") { c++; next }
  m = split_csv($0, f)
  v = (mi <= m) ? trim(f[mi]) : ""
  if (v == "" || !isnum(v)) next
  v = v + 0
  if (!init) { s = v; mn = v; mx = v; init = 1 } else { s += v; if (v < mn) mn = v; if (v > mx) mx = v }
  c++
}
END {
  if (fatal) exit 1
  if (c == 0) { print "E|没有可统计的数据行"; exit 1 }
  if      (HOW == "count") r = c
  else if (HOW == "sum")   r = s
  else if (HOW == "mean")  r = s / c
  else if (HOW == "max")   r = mx
  else                     r = mn
  printf "%s\n", num2s(r)
}
'

_AWK_SCATTER='
NR == 1 {
  n = split_csv($0, h)
  for (i = 1; i <= n; i++) { h[i] = trim(h[i]); if (h[i] == XC) xi = i; if (h[i] == YC) yi = i }
  if (!xi) { print "E|找不到 x 列"; fatal = 1; exit }
  if (!yi) { print "E|找不到 y 列"; fatal = 1; exit }
  next
}
{
  m = split_csv($0, f)
  xv = (xi <= m) ? trim(f[xi]) : ""; yv = (yi <= m) ? trim(f[yi]) : ""
  if (!isnum(xv) || !isnum(yv)) next
  n_out++
  if (n_out > CAP) next
  printf "%s%s:%s", (n_out > 1 ? "," : ""), num2s(xv + 0), num2s(yv + 0)
}
END { if (fatal) exit 1; if (n_out == 0) { print "E|没有有效的数值对"; exit 1 } printf "\n" }
'

_AWK_PROBE='
NR == 1 { n = split_csv($0, h); for (i = 1; i <= n; i++) { h[i] = trim(h[i]); if (h[i] == "") h[i] = "列" i }
          print "COLS\t" n; next }
{
  rows++
  m = split_csv($0, f)
  for (i = 1; i <= n; i++) {
    v = (i <= m) ? trim(f[i]) : ""
    if (v == "") { miss[i]++; continue }
    num[i]++
    if (isnum(v)) { isn[i]++ }
    if (!((i SUBSEP v) in uniq)) { uniq[i SUBSEP v] = 1; uc[i]++ }
    if (ns[i] < 3) { samp[i] = samp[i] (ns[i] > 0 ? " / " : "") v; ns[i]++ }
  }
}
END {
  print "ROWS\t" rows
  for (i = 1; i <= n; i++) {
    t = (num[i] > 0 && isn[i] == num[i]) ? "数值" : "文本"
    printf "F\t%s\t%s\t%d\t%d\t%s\n", h[i], t, uc[i] + 0, miss[i] + 0, samp[i]
  }
}
'

_AWK_COLVALS='
NR == 1 {
  n = split_csv($0, h)
  for (i = 1; i <= n; i++) { h[i] = trim(h[i]); if (h[i] == COLO) ci = i }
  if (!ci) { print "E|找不到列: " COLO; fatal = 1; exit }
  next
}
{
  if (k >= CAP) next
  c = split_csv($0, f)
  v = (ci <= c) ? trim(f[ci]) : ""
  if (v == "" || !isnum(v)) next
  printf "%s%s", (k++ ? "," : ""), v
}
END { if (fatal) exit 1; if (k == 0) { print "E|该列没有有效数值"; exit 1 } printf "\n" }
'

_AWK_HEAT='
NR == 1 {
  n = split_csv($0, h)
  for (i = 1; i <= n; i++) { h[i] = trim(h[i])
    if (h[i] == D1) i1 = i; if (h[i] == D2) i2 = i; if (h[i] == MC) im = i }
  if (!i1) { print "E|找不到行维度列: " D1; fatal = 1; exit }
  if (!i2) { print "E|找不到列维度列: " D2; fatal = 1; exit }
  if (HOW != "count" && !im) { print "E|找不到度量列: " MC; fatal = 1; exit }
  next
}
{
  c = split_csv($0, f)
  r = (i1 <= c) ? trim(f[i1]) : ""
  q = (i2 <= c) ? trim(f[i2]) : ""
  if (r == "" || q == "") next
  key = r SUBSEP q
  if (!(key in seen)) { seen[key] = 1; ord[++no] = key }
  if (HOW == "count") { s[key]++; nc[key]++; next }
  v = (im <= c) ? trim(f[im]) : ""
  if (v == "" || !isnum(v)) next
  v = v + 0
  if (!(key in has)) { has[key] = 1; s[key] = v; mn[key] = v; mx[key] = v }
  else { s[key] += v; if (v < mn[key]) mn[key] = v; if (v > mx[key]) mx[key] = v }
  nc[key]++
}
END {
  if (fatal) exit 1
  if (no == 0) { print "E|没有可交叉聚合的数据行"; exit 1 }
  for (i = 1; i <= no; i++) {
    key = ord[i]
    split(key, pr, SUBSEP)
    if      (HOW == "count") r = s[key] + 0
    else if (HOW == "sum")   r = s[key]
    else if (HOW == "mean")  r = (nc[key] > 0) ? s[key] / nc[key] : 0
    else if (HOW == "max")   r = mx[key]
    else                     r = mn[key]
    printf "%s%s:%s:%s", (i > 1 ? "," : ""), pr[1], pr[2], num2s(r)
  }
  printf "\n"
}
'

_AWK_RATE='
NR == 1 {
  n = split_csv($0, h)
  for (i = 1; i <= n; i++) {
    h[i] = trim(h[i])
    if (h[i] == COLO) ci = i
    if (GRP != "-" && h[i] == GRP) gi = i
  }
  if (!ci) { print "E|找不到列: " COLO; fatal = 1; exit }
  if (GRP != "-" && !gi) { print "E|找不到维度列: " GRP; fatal = 1; exit }
  next
}
{
  c = split_csv($0, f)
  g = (GRP == "-") ? "__ALL__" : ((gi <= c) ? trim(f[gi]) : "")
  if (g == "") next
  if (!(g in seen)) { seen[g] = 1; ord[++no] = g }
  v = (ci <= c) ? trim(f[ci]) : ""
  if (v == "") { sk[g]++; next }
  hit = 0; ok = 0
  if (OP == "==" || OP == "!=") {
    ok = 1
    if (THR ~ /^-?([0-9]+(\.[0-9]*)?|\.[0-9]+)$/ && isnum(v)) hit = ((v + 0) == (THR + 0))
    else                                                     hit = (v == THR)
    if (OP == "!=") hit = !hit
  } else if (isnum(v) && THR ~ /^-?([0-9]+(\.[0-9]*)?|\.[0-9]+)$/) {
    ok = 1; x = v + 0; y = THR + 0
    if      (OP == ">=") hit = (x >= y)
    else if (OP == ">")  hit = (x >  y)
    else if (OP == "<=") hit = (x <= y)
    else if (OP == "<")  hit = (x <  y)
  }
  if (!ok) { sk[g]++; next }
  tot[g]++
  if (hit) k[g]++
}
END {
  if (fatal) exit 1
  if (no == 0) { print "E|没有可统计的数据行"; exit 1 }
  line = ""
  for (i = 1; i <= no; i++) {
    g = ord[i]
    r = (tot[g] > 0) ? 100 * k[g] / tot[g] : 0
    line = line (i > 1 ? "," : "") g ":" num2s(r)
  }
  print line
  ts = 0; for (g in sk) ts += sk[g]
  printf "SKIPPED\t%d\n", ts + 0
}
'

cmd_agg() {
  local ctype="${1:?用法: agg <bar|pie|line|area|funnel|grouped|stacked|radar|histogram|heatmap|scatter|metric> <csv> ...}"
  local file="${2:?缺少 CSV 文件}"
  local dim="${3:-}" meas="${4:-}" how="${5:-sum}" label="${6:-}" cap="${7:-200}"
  [ -f "$file" ] || _die "文件不存在: $file"

  # ---------- 散点图：独立参数形式 agg scatter <csv> <x列> <y列> [标题] [上限] ----------
  if [ "$ctype" = "scatter" ]; then
    [ -n "$dim" ] && [ -n "$meas" ] || _die "scatter 需要 x 列与 y 列" \
        "用法: agg scatter <csv> <x列> <y列> [标题] [点数上限]"
    [ -n "$label" ] || label="$dim × $meas 散点"
    local sout
    sout="$(awk -v XC="$dim" -v YC="$meas" -v CAP="$cap" "$_AWK_CSV$_AWK_SCATTER" "$file" 2>&1)" || true
    case "${sout%%$'\n'*}" in
      E\|*)
        local semsg="${sout#E|}"; semsg="${semsg%%$'\n'*}"
        _die "$semsg" "文件: $file" "可用列名请先跑: probe $file" ;;
    esac
    [ -n "$sout" ] || _die "散点数据为空" "检查列名「$dim」「$meas」是否存在且为数值"
    local npts; npts="$(awk -F',' '{print NF}' <<< "$sout")"
    _validate_widget scatter "$label" "$sout"
    _state_append widget scatter "$label" "$sout" ""
    echo "✅ 已聚合并添加 scatter 组件：$label"
    echo "   来源: $file   x: $dim   y: $meas   点数: $npts"
    return 0
  fi

  # ---------- 条件占比：agg <type> <csv> <维度> <列> rate <运算符> <阈值> [标题] ----------
  if [ "$how" = "rate" ]; then
    # 注意：不能用 $cap —— 它的默认值 200 是散点图的点数上限，会让「缺阈值」静默变成 rate "<=" 200
    local rop="$label" rthr="${7:-}" rtitle="${8:-}"
    case "$ctype" in
      bar|line|area|gauge|metric) ;;
      pie)
        _die "rate 不适用于 pie —— 两者语义矛盾" \
             "pie 表达「各部分合计为 100%」，而 rate 算出的每个类目是**互相独立**的百分比，合计不是 100%" \
             "比率对比请用 bar 或 gauge；若要「各类目数量占比」，用: agg pie <csv> <维度列> - count" ;;
      funnel)
        _die "rate 不适用于 funnel —— 两者语义矛盾" \
             "funnel 表达「逐级流失的规模」，各级的 rate 拼不成漏斗" \
             "比率对比请用 bar；逐级规模用: agg funnel <csv> <阶段列> - count" ;;
      scatter|histogram|heatmap|grouped|stacked|radar)
        _die "$ctype 不支持 rate 聚合" \
             "rate 产出的是「类目:百分比」序列，这些类型要的形状不是这个" \
             "适用：bar / line / area / gauge / metric" ;;
      *) _die "rate 不支持图表类型: $ctype" \
             "适用：bar / line / area / gauge / metric" ;;
    esac
    case "$rop" in
      ">="|">"|"<="|"<"|"=="|"!=") ;;
      "") _die "rate 缺少运算符" \
              "用法: agg <type> <csv> <维度列> <度量列> rate <运算符> <阈值> [标题]" ;;
      *)  _die "未知运算符: $rop" "支持 >= > <= < == !=" ;;
    esac
    [ -n "$rthr" ] || _die "rate 缺少阈值" \
        "用法: agg <type> <csv> <维度列> <度量列> rate <运算符> <阈值> [标题]"
    [ -n "$meas" ] || _die "rate 缺少度量列" "指出要对哪一列做条件判断"

    local rout
    rout="$(awk -v GRP="$dim" -v COLO="$meas" -v OP="$rop" -v THR="$rthr" \
                 "$_AWK_CSV$_AWK_RATE" "$file" 2>&1)" || true
    case "${rout%%$'\n'*}" in
      E\|*) local rm="${rout#E|}"; rm="${rm%%$'\n'*}"
            _die "$rm" "文件: $file" "可用列名请先跑: probe $file" ;;
    esac
    local rdata="${rout%%$'\n'*}"
    [ -n "$rdata" ] || _die "占比计算结果为空" "检查列「$meas」"
    local rrest="${rout#*$'\n'}"
    local rskip; rskip="$(awk -F'\t' '$1=="SKIPPED"{print $2}' <<< "$rrest")"
    local rdesc="$meas $rop $rthr"

    if [ "$ctype" = "metric" ]; then
      local rval="${rdata#*:}"
      [ -n "$rtitle" ] || rtitle="$rdesc 占比"
      _state_append metric "$rtitle" "${rval}%" "" "stable"
      echo "✅ 已计算占比并添加 KPI 卡：$rtitle = ${rval}%"
      echo "   来源: $file  条件: $rdesc  已跳过: ${rskip:-0} 行（空值或无法比较）"
      return 0
    fi

    if [ "$dim" = "-" ]; then rtitle="${rtitle:-整体 $rdesc 占比（%）}"
    else [ -n "$rtitle" ] || rtitle="$dim 的 $rdesc 占比（%）"; fi

    # line / area 的数据格式是纯数值序列，与通用 agg 路径一样需要剥掉标签
    if [ "$ctype" = "line" ] || [ "$ctype" = "area" ]; then
      local _acc="" _p
      local -a _ps
      local _ifs="$IFS"; IFS=','; read -ra _ps <<< "$rdata"; IFS="$_ifs"
      for _p in "${_ps[@]}"; do
        if [ -z "$_acc" ]; then _acc="${_p##*:}"; else _acc="$_acc,${_p##*:}"; fi
      done
      rdata="$_acc"
    fi

    _validate_widget "$ctype" "$rtitle" "$rdata"
    _state_append widget "$ctype" "$rtitle" "$rdata" ""
    echo "✅ 已计算占比并添加 $ctype 组件：$rtitle"
    echo "   来源: $file  维度: $dim  条件: $rdesc  已跳过: ${rskip:-0} 行（空值或无法比较）"
    return 0
  fi

  # ---------- KPI 卡：对全表聚合，无需维度 ----------
  if [ "$ctype" = "metric" ]; then
    [ -n "$meas" ] && [ "$meas" != "-" ] || {
      [ "$how" = "count" ] || _die "agg metric 需要度量列" "用法: agg metric <csv> - <度量列> <聚合> [标题]"; }
    [ -n "$meas" ] && [ "$meas" != "-" ] || meas=""
    case "$how" in sum|mean|count|max|min) ;; *) _die "未知聚合方式: $how" "支持 sum / mean / count / max / min" ;; esac
    local mval
    mval="$(awk -v MEAS="$meas" -v HOW="$how" "$_AWK_CSV$_AWK_STAT" "$file" 2>&1)" || true
    case "${mval%%$'\n'*}" in
      E\|*) local cmsg="${mval#E|}"; cmsg="${cmsg%%$'\n'*}"; _die "$cmsg" "文件: $file" ;;
    esac
    [ -n "$mval" ] || _die "统计结果为空" "检查度量列「$meas」"
    [ -n "$label" ] || label="${meas:-行数}（$how）"
    _state_append metric "$label" "$mval" "" "stable"
    echo "✅ 已聚合并添加 KPI 卡：$label = $mval"
    echo "   来源: $file  度量: ${meas:-（计数）}  聚合: $how"
    return 0
  fi

  # ---------- 多度量聚合：分组 / 堆叠 / 雷达 ----------
  if [ "$ctype" = "grouped" ] || [ "$ctype" = "stacked" ] || [ "$ctype" = "radar" ]; then
    [ -n "$dim" ] || _die "$ctype 缺少维度列" \
        "用法: agg $ctype <csv> <维度列> <度量列1,度量列2,...> <聚合> [标题]"
    local -a mlist
    IFS=',' read -ra mlist <<< "$meas"
    if [ "${#mlist[@]}" -lt 2 ]; then
      _die "$ctype 需要至少 2 个度量列" \
           "度量列用逗号分隔，如：语文,数学,英语" \
           "当前收到「${meas:-（空）}」——若只有一个度量，请改用 agg bar"
    fi
    case "$how" in
      sum|mean|count|max|min) ;;
      *) _die "未知聚合方式: $how" "支持 sum / mean / count / max / min" ;;
    esac
    local -a res=()
    local m one
    for m in "${mlist[@]}"; do
      one="$(awk -v DIM="$dim" -v MEAS="$m" -v HOW="$how" "$_AWK_CSV$_AWK_AGG" "$file" 2>&1)" || true
      case "${one%%$'\n'*}" in
        E\|*) local em="${one#E|}"; em="${em%%$'\n'*}"
              _die "$em" "度量列: $m" "可用列名请先跑: probe $file" ;;
      esac
      [ -n "$one" ] || _die "度量列「$m」聚合结果为空" "检查该列是否有数值"
      res+=("$one")
    done
    # 同一文件 + 同一维度列 → 各次聚合的类目顺序必然一致，可按位置合并
    local merged="" i r
    local -a base
    IFS=',' read -ra base <<< "${res[0]}"
    for (( i = 0; i < ${#base[@]}; i++ )); do
      local lab="${base[$i]%%:*}"
      local row="$lab"
      for r in "${res[@]}"; do
        local -a rp
        IFS=',' read -ra rp <<< "$r"
        row="$row:${rp[$i]##*:}"
      done
      merged="$merged${merged:+,}$row"
    done
    [ -n "$label" ] || label="$dim × ${meas//,/、}（$how）"
    _validate_widget "$ctype" "$label" "$merged"
    _state_append widget "$ctype" "$label" "$merged" "$meas"
    echo "✅ 已聚合并添加 $ctype 组件：$label"
    echo "   来源: $file  维度: $dim  度量: $meas  聚合: $how  系列数: ${#mlist[@]}"
    return 0
  fi

  # ---------- 直方图：对原始值分箱 ----------
  if [ "$ctype" = "histogram" ]; then
    [ "$dim" = "-" ] || _die "agg histogram 的维度应写 -" \
        "用法: agg histogram <csv> - <度量列> [分箱数] [标题]"
    [ -n "$meas" ] || _die "agg histogram 缺少度量列" \
        "用法: agg histogram <csv> - <度量列> [分箱数] [标题]"
    local bins="${how:-8}"
    _isnum "$bins" || _die "分箱数「$bins」不是数字" \
        "用法: agg histogram <csv> - <度量列> [分箱数] [标题]"
    local hv
    hv="$(awk -v COLO="$meas" -v CAP="${HIST_CAP:-50000}" "$_AWK_CSV$_AWK_COLVALS" "$file" 2>&1)" || true
    case "${hv%%$'\n'*}" in
      E\|*) local he="${hv#E|}"; he="${he%%$'\n'*}"
            _die "$he" "文件: $file" "可用列名请先跑: probe $file" ;;
    esac
    [ -n "$hv" ] || _die "该列没有有效数值" "度量列: $meas"
    local hn
    hn="$(awk -F',' '{print NF}' <<< "$hv")"
    [ -n "$label" ] || label="$meas 分布"
    _state_append widget histogram "$label" "$hv" "$bins"
    echo "✅ 已提取原始值并添加 histogram 组件：$label"
    echo "   来源: $file  度量: $meas  分箱: $bins  有效值: $hn 个"
    return 0
  fi

  # ---------- 热力图：双维度交叉聚合 ----------
  if [ "$ctype" = "heatmap" ]; then
    local d1="$dim" d2="$meas" mcol="$how" howx="$label" htitle="${7:-}"
    if [ -z "$d1" ] || [ -z "$d2" ] || [ -z "$mcol" ] || [ -z "$howx" ]; then
      _die "agg heatmap 参数不足" \
           "用法: agg heatmap <csv> <行维度> <列维度> <度量列> <聚合> [标题]"
    fi
    case "$howx" in
      sum|mean|count|max|min) ;;
      *) _die "未知聚合方式: $howx" "支持 sum / mean / count / max / min" ;;
    esac
    local hd
    hd="$(awk -v D1="$d1" -v D2="$d2" -v MC="$mcol" -v HOW="$howx" "$_AWK_CSV$_AWK_HEAT" "$file" 2>&1)" || true
    case "${hd%%$'\n'*}" in
      E\|*) local hme="${hd#E|}"; hme="${hme%%$'\n'*}"
            _die "$hme" "文件: $file" "可用列名请先跑: probe $file" ;;
    esac
    [ -n "$hd" ] || _die "交叉聚合结果为空" "检查列「$d1」与「$d2」"
    [ -n "$htitle" ] || htitle="$d1 × $d2（$howx）"
    _validate_widget heatmap "$htitle" "$hd"
    _state_append widget heatmap "$htitle" "$hd" ""
    echo "✅ 已交叉聚合并添加 heatmap 组件：$htitle"
    echo "   来源: $file  行: $d1  列: $d2  度量: $mcol  聚合: $howx"
    return 0
  fi

  # ---------- 常规聚合 ----------
  # area 与 funnel 的数据形状与 line / bar 完全相同，没有理由拒绝
  case "$ctype" in
    bar|pie|line|area|funnel) ;;
    number|progress|table)
      _die "agg 不支持 $ctype —— 它不表示「按维度聚合成一组数值」" \
           "agg 产出的是 类目:数值 序列；$ctype 需要的是" \
           "$([ "$ctype" = "table" ] && echo '逐行明细' || echo '单值或任意文本')" ;;
    gauge)
      _die "agg 暂不支持 gauge（需要比率，不是量级）" \
           "agg 计算的是求和/均值/计数这类量级，而 gauge 要的是 0-100 的率值。" \
           "变通：算出比率后用 widget gauge 传入" ;;
    *) _die "agg 不支持图表类型: $ctype" \
           "支持 bar / pie / line / area / funnel / scatter / metric" ;;
  esac
  case "$how" in
    sum|mean|count|max|min) ;;
    *) _die "未知聚合方式: $how" "支持 sum / mean / count / max / min / rate" ;;
  esac
  [ -n "$dim" ] || _die "缺少维度列" "用法: agg <type> <csv> <维度列> <度量列|-> <聚合> [标题]"
  if [ "$how" != "count" ]; then
    if [ -z "$meas" ] || [ "$meas" = "-" ]; then
      _die "聚合方式「$how」需要一个数值度量列" \
           "收到的度量列是「${meas:-（空）}」" \
           "只有 count 允许用 - 占位：agg <type> $file <维度列> - count"
    fi
  fi
  [ "$meas" = "-" ] && meas=""

  local out
  out="$(awk -v DIM="$dim" -v MEAS="$meas" -v HOW="$how" "$_AWK_CSV$_AWK_AGG" "$file" 2>&1)" || true
  case "${out%%$'\n'*}" in
    E\|*)
      local emsg="${out#E|}"; emsg="${emsg%%$'\n'*}"
      _die "$emsg" "文件: $file" "可用列名请先跑: probe $file" ;;
  esac
  [ -n "$out" ] || _die "聚合结果为空" "检查维度列「$dim」是否有值"

  # v3：line / area 保留「标签:值」，让 x 轴能显示类目名
  # （上游此处会剥掉标签，导致折线图横轴只能显示序号）

  [ -n "$label" ] || label="$dim 的 ${meas:-计数}（$how）"
  _validate_widget "$ctype" "$label" "$out"
  _state_append widget "$ctype" "$label" "$out" ""
  echo "✅ 已聚合并添加 $ctype 组件：$label"
  echo "   来源: $file  维度: $dim  度量: ${meas:-（无）}  聚合: $how"
  echo "   结果: $out"
}

cmd_probe() {
  local file="${1:?用法: probe <csv>}"
  [ -f "$file" ] || _die "文件不存在: $file"
  local raw
  raw="$(awk "$_AWK_CSV$_AWK_PROBE" "$file" 2>&1)" || true
  [ -n "$raw" ] || _die "解析失败" "文件可能是空文件或非 CSV"
  local cols rows
  cols="$(awk -F'\t' '$1=="COLS"{print $2}' <<< "$raw")"
  rows="$(awk -F'\t' '$1=="ROWS"{print $2}' <<< "$raw")"
  echo "📊 数据探查报告"
  echo "────────────────────────────"
  echo "📁 文件：$file"
  echo "📏 规模：${rows:-0} 行 × ${cols:-0} 列"
  echo ""
  echo "📌 字段详情："
  awk -F'\t' '$1=="F" { printf "   %-14s %-4s  唯一值 %-5s 缺失 %-4s  示例: %s\n", $2, $3, $4, $5, $6 }' <<< "$raw"
  echo ""
  echo "🎯 可用于聚合的维度列（文本，唯一值少）："
  awk -F'\t' '$1=="F" && $3=="文本" && $4+0 > 0 && $4+0 <= 30 { printf "   %s\n", $2 }' <<< "$raw"
  echo "🎯 可用于聚合的度量列（数值）："
  awk -F'\t' '$1=="F" && $3=="数值" { printf "   %s\n", $2 }' <<< "$raw"
  echo "────────────────────────────"
}

_AWK_CORR='
NR == 1 {
  n = split_csv($0, h)
  for (i = 1; i <= n; i++) { h[i] = trim(h[i]); colidx[h[i]] = i }
  m = split(NAMES, want, ",")
  for (k = 1; k <= m; k++) {
    w = trim(want[k])
    if (!(w in colidx)) { print "E|找不到列: " w; fatal = 1; exit }
    idx[k] = colidx[w]
    name[k] = w
  }
  next
}
{
  if (nr >= CAP) next
  c = split_csv($0, f)
  nr++
  for (k = 1; k <= m; k++) {
    v = (idx[k] <= c) ? trim(f[idx[k]]) : ""
    if (v != "" && isnum(v)) { V[k, nr] = v + 0; OK[k, nr] = 1 }
  }
}
END {
  if (fatal) exit 1
  if (nr < 3) { print "E|数据行不足（需要至少 3 行）"; exit 1 }
  # 成对完整样本（pairwise deletion）——与 Excel CORREL / pandas corr 一致
  for (i = 1; i <= m; i++) {
    for (j = 1; j <= m; j++) {
      if (i == j) { printf "V\t%s\t%s\t1.0000\t%d\n", name[i], name[j], 0; continue }
      n = 0; sx = sy = sxx = syy = sxy = 0
      for (t = 1; t <= nr; t++) {
        if (!OK[i, t] || !OK[j, t]) continue
        x = V[i, t]; y = V[j, t]
        n++; sx += x; sy += y; sxx += x*x; syy += y*y; sxy += x*y
      }
      num = n*sxy - sx*sy
      d1 = n*sxx - sx*sx; d2 = n*syy - sy*sy
      den = (d1 > 0 && d2 > 0) ? sqrt(d1*d2) : 0
      r = (den > 0 && n > 1) ? num/den : 0
      printf "V\t%s\t%s\t%.4f\t%d\n", name[i], name[j], r, n
    }
  }
  printf "ROWS\t%d\n", nr
}
'

_AWK_STATS='
function pct(b, n, p,   pos, lo, frac) {   # 线性插值分位数，与 pandas / Excel QUARTILE.INC 一致
  if (n <= 0) return 0
  if (n == 1) return b[1]
  pos = (n - 1) * p
  lo = int(pos)
  frac = pos - lo
  if (lo + 2 > n) return b[n]
  return b[lo+1] + frac * (b[lo+2] - b[lo+1])
}
NR == 1 { n = split_csv($0, h); for (i = 1; i <= n; i++) { h[i] = trim(h[i]); if (h[i] == COLO) ci = i }
          if (!ci) { print "E|找不到列: " COLO; fatal = 1; exit }
          next }
{ c = split_csv($0, f); v = (ci <= c) ? trim(f[ci]) : ""
  if (v == "") { miss++; next }
  if (!isnum(v)) { bad++; next }
  a[++k] = v + 0 }
END {
  if (fatal) exit 1
  if (k == 0) { print "E|该列没有有效数值"; exit 1 }
  n = asort(a, b)
  s = 0; for (i = 1; i <= n; i++) s += b[i]
  mean = s / n
  ss = 0; for (i = 1; i <= n; i++) ss += (b[i]-mean)^2
  sd = (n > 1) ? sqrt(ss/(n-1)) : 0
  med = pct(b, n, 0.50); q1 = pct(b, n, 0.25); q3 = pct(b, n, 0.75)
  printf "N\t%d\nMISS\t%d\nBAD\t%d\nMEAN\t%.4f\nMED\t%.4f\nSD\t%.4f\nMIN\t%.4f\nQ1\t%.4f\nQ3\t%.4f\nMAX\t%.4f\n",
         n, miss+0, bad+0, mean, med, sd, b[1], q1, q3, b[n]
}
'

cmd_corr() {
  local file="${1:?用法: corr <csv> <列1> [列2] ...}"
  shift
  [ -f "$file" ] || _die "文件不存在: $file"
  [ "$#" -ge 2 ] || _die "至少需要 2 个数值列" "用法: corr $file 语文 数学"
  local names; names="$(IFS=,; echo "$*")"
  local raw
  raw="$(awk -v NAMES="$names" -v CAP="${CORR_CAP:-20000}" "$_AWK_CSV$_AWK_CORR" "$file" 2>&1)" || true
  case "${raw%%$'\n'*}" in
    E\|*) local e="${raw#E|}"; _die "${e%%$'\n'*}" "文件: $file" ;;
  esac
  [ -n "$raw" ] || _die "相关性计算失败" "文件: $file"
  local nn; nn="$(awk -F'\t' '$1=="ROWS"{print $2}' <<< "$raw")"
  echo "📊 皮尔逊相关系数矩阵（成对完整样本，共 $nn 行）"
  echo "──────────────────────────────────────────"
  local -a cols=()
  while IFS=$'\t' read -r t a b c; do
    [ "$t" = "V" ] || continue
    [ "$a" = "$b" ] && { cols+=("$a"); printf "  %-12s" "$a"; }
  done <<< "$raw"
  echo ""
  local r
  for r in "${cols[@]}"; do
    printf "  %-12s" "$r"
    awk -F'\t' -v R="$r" '$1=="V" && $2==R { printf "%8s", $4 }' <<< "$raw"
    echo ""
  done
  echo "──────────────────────────────────────────"
  echo "  读法：|r| ≥ 0.7 强相关，0.4~0.7 中等，< 0.2 基本无关；正负号表示方向"
  local hmdata
  hmdata="$(awk -F'\t' '$1=="V"{ printf "%s%s:%s:%s", (NR>1?",":""), $2, $3, $4 }' <<< "$raw")"
  _state_append widget heatmap "相关系数矩阵（n=$nn）" "$hmdata" "div"
  echo ""
  echo "✅ 已添加热力图组件「相关系数矩阵」（正相关偏主色，负相关偏警示色）"
}

cmd_stats() {
  local file="${1:?用法: stats <csv> <列名>}"
  local col="${2:?缺少列名}"
  [ -f "$file" ] || _die "文件不存在: $file"
  local raw
  raw="$(awk -v COLO="$col" "$_AWK_CSV$_AWK_STATS" "$file" 2>&1)" || true
  case "${raw%%$'\n'*}" in
    E\|*) local e="${raw#E|}"; _die "${e%%$'\n'*}" "文件: $file" "可用列名请先跑: probe $file" ;;
  esac
  [ -n "$raw" ] || _die "统计失败" "文件: $file"
  local g; g(){ awk -F'\t' -v K="$1" '$1==K{print $2}' <<< "$raw"; }
  echo "📊 描述统计 — $col"
  echo "──────────────────────────────────────────"
  printf "  有效样本 %-10s 缺失 %-8s 非数值 %s\n" "$(g N)" "$(g MISS)" "$(g BAD)"
  printf "  均值     %-10s 中位数 %-8s 标准差 %s\n" "$(g MEAN)" "$(g MED)" "$(g SD)"
  printf "  最小     %-10s Q1 %-8s Q3 %-8s 最大 %s\n" "$(g MIN)" "$(g Q1)" "$(g Q3)" "$(g MAX)"
  echo "──────────────────────────────────────────"
}

cmd_reset() {
  DATA_DIR="${DASHBOARD_BUILDER_DIR:-$HOME/.dashboard-builder}"
  STATE_FILE="$DATA_DIR/dashboard.state"
  if [ -f "$STATE_FILE" ]; then
    _state_reset
    echo "🗑️  已清空看板状态"
    echo "   ${STATE_FILE}"
  else
    echo "ℹ️  本来就没有状态文件，无需清空"
    echo "   ${STATE_FILE}"
  fi
}

_render_metric() {   # name value change direction
  local name="$1" value="$2" change="$3" dir="$4"
  local col="$MUT" arrow="→"
  case "$dir" in up) col="$OK"; arrow="↑" ;; down) col="$WARN"; arrow="↓" ;; esac
  printf '<div class="card metric"><div class="metric-label">%s</div><div class="metric-value">%s</div>' \
         "$(_esc "$name")" "$(_esc "$value")"
  if [ -n "$change" ]; then
    printf '<div class="metric-change %s" style="color:%s">%s %s</div>' "$dir" "$col" "$arrow" "$(_esc "$change")"
  fi
  printf '</div>\n'
}

_render_number() {   # title data change
  local title="$1" data="$2" change="$3"
  printf '<div class="card metric"><div class="metric-label">%s</div><div class="metric-value">%s</div>' \
         "$(_esc "$title")" "$(_esc "$data")"
  if [ -n "$change" ]; then
    local col="$MUT" arrow="→"
    case "$change" in +*) col="$OK"; arrow="↑" ;; -*) col="$WARN"; arrow="↓" ;; esac
    printf '<div class="metric-change" style="color:%s">%s %s</div>' "$col" "$arrow" "$(_esc "$change")"
  fi
  printf '</div>\n'
}

_render_bar() {      # title data [subtitle]（支持小数 + 交互：tooltip / 排序）
  local title="$1" data="$2" sub="${3:-bar · 长度相对最大值 · 点标题可排序}"
  local pairs p lab v max=0 i=0 pct col
  IFS=',' read -ra pairs <<< "$data"
  for p in "${pairs[@]}"; do
    v="${p##*:}"; _isnum "$v" || continue
    max="$(_fmax "$max" "$v")"
  done
  if [ "$max" = "0" ]; then max=1; fi
  printf '<div class="card"><div class="chd"><h3>%s</h3><button class="srt" type="button">排序：原始</button></div><div class="u">%s</div><div class="rows" data-sortable>' "$(_esc "$title")" "$(_esc "$sub")"
  for p in "${pairs[@]}"; do
    lab="${p%%:*}"; v="${p##*:}"; _isnum "$v" || continue
    pct="$(_pct "$v" "$max")"
    if [ -n "$BARMONO" ]; then col="$PRI"; else _pick "$i"; col="$_COL"; fi
    printf '<div class="row" data-v="%s" data-tip="%s：%s"><span class="lb">%s</span><span class="tr"><span class="fl" style="width:%s%%;background:%s"></span></span><span class="vl">%s</span></div>' \
           "$v" "$(_esc "$lab")" "$(_esc "$v")" "$(_esc "$lab")" "$pct" "$col" "$(_esc "$v")"
    i=$(( i + 1 ))
  done
  printf '</div></div>\n'
}

_render_pie() {      # title data（支持小数 + 交互：图例点击筛选）
  local title="$1" data="$2" pairs p lab v total=0
  IFS=',' read -ra pairs <<< "$data"
  local items=()
  for p in "${pairs[@]}"; do
    lab="${p%%:*}"; v="${p##*:}"; _isnum "$v" || continue
    total="$(_fadd "$total" "$v")"; items+=("$lab:$v")
  done
  printf '<div class="card"><h3>%s</h3><div class="u">pie · 点击图例可筛选</div>' "$(_esc "$title")"
  if [ "${#items[@]}" -eq 0 ] || awk -v t="$total" 'BEGIN{exit !(t+0 == 0)}'; then
    printf '<div class="empty">无有效数据</div></div>\n'; return 0
  fi
  local n=${#items[@]} acc=0 i=0 grad="" to col pct item
  for item in "${items[@]}"; do
    v="${item##*:}"; pct="$(_pct "$v" "$total")"; to=$(( acc + pct )); i=$(( i + 1 ))
    if [ "$i" -eq "$n" ]; then to=100; fi      # 末片吸收取整误差，保证合计 100%
    _pick "$(( i - 1 ))"; col="$_COL"
    if [ -z "$grad" ]; then grad="$col ${acc}% ${to}%"; else grad="$grad, $col ${acc}% ${to}%"; fi
    acc="$to"
  done
  printf '<div class="piewrap"><div class="pie" style="background:conic-gradient(%s)"><div class="hole"><b>%s</b><span>合计</span></div></div><div class="legend">' \
         "$grad" "$total"
  i=0
  for item in "${items[@]}"; do
    lab="${item%%:*}"; v="${item##*:}"; _pick "$i"; col="$_COL"
    printf '<div class="lg" title="点击筛选"><span class="dot" style="background:%s"></span><span class="lgl">%s</span><span class="lgv">%s</span></div>' \
           "$col" "$(_esc "$lab")" "$(_esc "$v")"
    i=$(( i + 1 ))
  done
  printf '</div></div></div>\n'
}

_render_scatter() {  # title data（x:y 数值对，SVG 散点图）
  local title="$1" data="$2" pairs p xs ys
  IFS=',' read -ra pairs <<< "$data"
  local px=() py=() n=0
  local xmin="" xmax="" ymin="" ymax=""
  for p in "${pairs[@]}"; do
    xs="${p%%:*}"; ys="${p##*:}"
    _isnum "$xs" || continue; _isnum "$ys" || continue
    px+=("$xs"); py+=("$ys"); n=$(( n + 1 ))
  done
  printf '<div class="card"><h3>%s</h3><div class="u">scatter · 悬停数据点查看坐标</div>' "$(_esc "$title")"
  if [ "$n" -lt 2 ]; then printf '<div class="empty">至少需要 2 个数据点</div></div>\n'; return 0; fi
  xmin="${px[0]}"; xmax="${px[0]}"; ymin="${py[0]}"; ymax="${py[0]}"
  local i
  for i in "${!px[@]}"; do
    if _fgt "$xmin" "${px[$i]}"; then xmin="${px[$i]}"; fi
    if _fgt "${px[$i]}" "$xmax"; then xmax="${px[$i]}"; fi
    if _fgt "$ymin" "${py[$i]}"; then ymin="${py[$i]}"; fi
    if _fgt "${py[$i]}" "$ymax"; then ymax="${py[$i]}"; fi
  done
  local W=520 H=260 PADL=46 PADR=16 PADT=14 PADB=30
  local sx sy x y ox oy
  sx="$(awk -v a="$xmax" -v b="$xmin" 'BEGIN{s=a-b; if(s+0==0)s=1; printf "%.10g", s}')"
  sy="$(awk -v a="$ymax" -v b="$ymin" 'BEGIN{s=a-b; if(s+0==0)s=1; printf "%.10g", s}')"
  printf '<svg viewBox="0 0 %s %s" width="100%%" height="%s"><rect x="%s" y="%s" width="%s" height="%s" fill="none" stroke="%s"/>' \
         "$W" "$H" "$H" "$PADL" "$PADT" "$(( W - PADL - PADR ))" "$(( H - PADT - PADB ))" "$BRD"
  for i in "${!px[@]}"; do
    x="$(awk -v v="${px[$i]}" -v mn="$xmin" -v sp="$sx" -v w="$(( W - PADL - PADR ))" -v base="$PADL" 'BEGIN{printf "%d", base + (v-mn)*w/sp + 0.5}')"
    y="$(awk -v v="${py[$i]}" -v mn="$ymin" -v sp="$sy" -v h="$(( H - PADT - PADB ))" -v base="$(( H - PADB ))" 'BEGIN{printf "%d", base - (v-mn)*h/sp + 0.5}')"
    printf '<circle cx="%s" cy="%s" r="5" fill="%s" fill-opacity="0.65" stroke="%s" stroke-width="1.5" class="dotp" data-tip="(%s, %s)"/>' \
           "$x" "$y" "$PRI" "$PRI" "${px[$i]}" "${py[$i]}"
  done
  printf '</svg>'
  printf '<div class="ax"><span>x: %s ~ %s</span><span>y: %s ~ %s</span><span>n = %s</span></div></div>\n' \
         "$xmin" "$xmax" "$ymin" "$ymax" "$n"
}


# ---- 多序列：分组 / 堆叠柱状 ----
_render_grouped() {  # title data series_csv [mode]
  local title="$1" data="$2" series="$3" mode="${4:-grouped}"
  local -a items snames
  IFS=',' read -ra items <<< "$data"
  IFS=',' read -ra snames <<< "$series"
  local ns=${#snames[@]}
  if [ "$ns" -lt 1 ]; then
    printf '<div class="card"><h3>%s</h3><div class="empty">缺少系列名（第 4 参数写「语文,数学,英语」）</div></div>\n' "$(_esc "$title")"
    return 0
  fi
  local -a scols=(); local si
  for (( si = 0; si < ns; si++ )); do _pick "$si"; scols+=("$_COL"); done

  # 全局刻度：stacked 用各行合计，grouped 用单值最大
  local gmax
  gmax="$(awk -v D="$data" -v M="$mode" 'BEGIN{
    n = split(D, rows, ","); G = 0
    for (i = 1; i <= n; i++) {
      c = split(rows[i], p, ":")
      s = 0; mx = 0
      for (j = 2; j <= c; j++) {
        if (p[j] !~ /^-?([0-9]+(\.[0-9]*)?|\.[0-9]+)$/) continue
        s += p[j] + 0; if (p[j] + 0 > mx) mx = p[j] + 0
      }
      if (M == "stacked") { if (s > G) G = s } else { if (mx > G) G = mx }
    }
    if (G <= 0) G = 1
    printf "%.10g", G }')"

  local label="分组柱状（系列对比）"
  if [ "$mode" = "stacked" ]; then label="堆叠柱状（构成对比）"; fi
  printf '<div class="card"><h3>%s</h3><div class="u">%s</div><div class="mlegend">' "$(_esc "$title")" "$label"
  for (( si = 0; si < ns; si++ )); do
    printf '<span class="mlg"><i style="background:%s"></i>%s</span>' "${scols[$si]}" "$(_esc "${snames[$si]}")"
  done
  printf '</div><div class="rows">'
  local item parts pv j pct acc
  for item in "${items[@]}"; do
    [ -n "$item" ] || continue
    IFS=':' read -ra parts <<< "$item"
    printf '<div class="row"><span class="lb">%s</span><span class="tr %s">' \
           "$(_esc "${parts[0]}")" "$([ "$mode" = "stacked" ] && echo stk || echo grp)"
    acc=0
    for (( j = 1; j < ns + 1; j++ )); do
      pv="${parts[$j]:-}"
      _isnum "$pv" || pv=0
      if [ "$mode" = "stacked" ]; then
        pct="$(_pct "$pv" "$gmax")"
        acc=$(( acc + ${pct%.*} ))
        if [ "$acc" -gt 100 ]; then
          pct=$(( pct - (acc - 100) ))
          if [ "$pct" -lt 0 ]; then pct=0; fi
          acc=100
        fi
        printf '<span class="fl" style="width:%s%%;background:%s" data-tip="%s / %s：%s"></span>' \
               "$pct" "${scols[$(( j - 1 ))]}" "$(_esc "${parts[0]}")" "$(_esc "${snames[$(( j - 1 ))]}")" "$pv"
      else
        pct="$(_pct "$pv" "$gmax")"
        printf '<span class="slot"><span class="fl" style="width:%s%%;background:%s" data-tip="%s / %s：%s"></span></span>' \
               "$pct" "${scols[$(( j - 1 ))]}" "$(_esc "${parts[0]}")" "$(_esc "${snames[$(( j - 1 ))]}")" "$pv"
      fi
    done
    printf '</span></div>'
  done
  printf '</div></div>\n'
}

# ---- 面积图 ----
_render_area() {     # title data（SVG polygon，支持小数）
  local title="$1" data="$2"
  local -a pairs; local p
  IFS=',' read -ra pairs <<< "$data"
  local pts=() n=0 min=0 max=0 first=1 v
  for p in "${pairs[@]}"; do
    v="${p##*:}"; _isnum "$v" || continue
    if [ "$first" -eq 1 ]; then min="$v"; max="$v"; first=0
    else
      if _fgt "$min" "$v"; then min="$v"; fi
      if _fgt "$v" "$max"; then max="$v"; fi
    fi
    pts+=("$v"); n=$(( n + 1 ))
  done
  printf '<div class="card"><h3>%s</h3><div class="u">area · 折线填充</div>' "$(_esc "$title")"
  if [ "$n" -lt 2 ]; then printf '<div class="empty">至少需要 2 个数据点</div></div>\n'; return 0; fi
  local W=520 H=170 PAD=26
  local span; span="$(awk -v a="$max" -v b="$min" 'BEGIN{s=a-b; if (s+0 == 0) s=1; printf "%.10g", s}')"
  local line="" dots="" i=0 x y base=$(( H - PAD ))
  for v in "${pts[@]}"; do
    x=$(( PAD + i * (W - 2 * PAD) / (n - 1) ))
    y="$(awk -v v="$v" -v mn="$min" -v sp="$span" -v h="$(( H - 2 * PAD ))" -v b="$base" 'BEGIN{printf "%d", b - (v-mn)*h/sp + 0.5}')"
    if [ -z "$line" ]; then line="$x,$y"; else line="$line $x,$y"; fi
    dots="$dots<circle cx=\"$x\" cy=\"$y\" r=\"4\" class=\"dotp\" data-tip=\"第 $(( i + 1 )) 点：$v\"/>"
    i=$(( i + 1 ))
  done
  local fill="${line% *} $(( PAD + (n - 1) * (W - 2 * PAD) / (n - 1) )),$base $PAD,$base"
  printf '<svg viewBox="0 0 %s %s" width="100%%" height="%s"><polygon fill="%s" fill-opacity="0.22" points="%s"/><polyline fill="none" stroke="%s" stroke-width="2.5" points="%s"/>%s</svg>' \
         "$W" "$H" "$H" "$PRI" "$fill" "$PRI" "$line" "$dots"
  printf '<div class="ax"><span>最低 %s</span><span>最高 %s</span></div></div>\n' "$min" "$max"
}

# ---- 直方图（自动分箱）----
_render_histogram() { # title data [bins]
  local title="$1" data="$2" bins="${3:-8}"
  _isnum "$bins" || bins=8
  local pairs
  pairs="$(awk -v D="$data" -v K="$bins" '
    function num2s(x,  s) { if (x == int(x)) return sprintf("%d", x); s = sprintf("%.2f", x); sub(/0+$/,"",s); sub(/\.$/,"",s); return s }
    BEGIN{
      n = split(D, a, ","); c = 0
      for (i = 1; i <= n; i++) { if (a[i] !~ /^-?([0-9]+(\.[0-9]*)?|\.[0-9]+)$/) continue; v = a[i]+0; vals[++c] = v
        if (c == 1) { mn = v; mx = v } else { if (v < mn) mn = v; if (v > mx) mx = v } }
      if (c == 0) { print ""; exit }
      if (mx == mn) mx = mn + 1
      w = (mx - mn) / K
      for (i = 1; i <= K; i++) cnt[i] = 0
      for (i = 1; i <= c; i++) { b = int((vals[i]-mn)/w) + 1; if (b > K) b = K; if (b < 1) b = 1; cnt[b]++ }
      for (i = 1; i <= K; i++) {
        lo = mn + (i-1)*w; hi = mn + i*w
        printf "%s%s-%s:%d", (i>1 ? "," : ""), num2s(lo), num2s(hi), cnt[i]
      }
      printf "\n" }')"
  if [ -z "$pairs" ]; then
    printf '<div class="card"><h3>%s</h3><div class="empty">没有可用的数值</div></div>\n' "$(_esc "$title")"
    return 0
  fi
  _render_bar "$title" "$pairs" "histogram · 自动分箱 $bins 组 · 点标题可排序"
}

# ---- 漏斗图 ----
_render_funnel() {   # title data（标签:数值）
  local title="$1" data="$2"
  local -a items; local p
  IFS=',' read -ra items <<< "$data"
  local labs=() vals=() n=0 v lab
  for p in "${items[@]}"; do
    lab="${p%%:*}"; v="${p##*:}"; _isnum "$v" || continue
    labs+=("$lab"); vals+=("$v"); n=$(( n + 1 ))
  done
  printf '<div class="card"><h3>%s</h3><div class="u">funnel · 逐级转化</div>' "$(_esc "$title")"
  if [ "$n" -lt 2 ]; then printf '<div class="empty">至少需要 2 级</div></div>\n'; return 0; fi
  local vmax="${vals[0]}"; local i
  for (( i = 1; i < n; i++ )); do if _fgt "${vals[$i]}" "$vmax"; then vmax="${vals[$i]}"; fi; done
  _isnum "$vmax" || vmax=1
  local W=520 LH=46
  local H=$(( n * LH + 10 ))
  printf '<svg viewBox="0 0 %s %s" width="100%%" height="%s">' "$W" "$H" "$H"
  local wt wb yt yb cx=260 half_t half_b xt1 xt2 xb1 xb2 col pct
  for (( i = 0; i < n; i++ )); do
    yt=$(( i * LH + 5 )); yb=$(( yt + LH - 4 ))
    half_t="$(awk -v v="${vals[$i]}" -v m="$vmax" 'BEGIN{printf "%.1f", 210*(v+0)/(m+0)}')"
    if [ $(( i + 1 )) -lt "$n" ]; then
      half_b="$(awk -v v="${vals[$(( i + 1 ))]}" -v m="$vmax" 'BEGIN{printf "%.1f", 210*(v+0)/(m+0)}')"
    else
      half_b="$(awk -v v="${vals[$i]}" -v m="$vmax" 'BEGIN{printf "%.1f", 210*(v+0)/(m+0)*0.55}')"
    fi
    xt1="$(awk -v c="$cx" -v h="$half_t" 'BEGIN{printf "%.1f", c-h}')"
    xt2="$(awk -v c="$cx" -v h="$half_t" 'BEGIN{printf "%.1f", c+h}')"
    xb1="$(awk -v c="$cx" -v h="$half_b" 'BEGIN{printf "%.1f", c-h}')"
    xb2="$(awk -v c="$cx" -v h="$half_b" 'BEGIN{printf "%.1f", c+h}')"
    _pick "$i"; col="$_COL"
    pct="$(_pct "${vals[$i]}" "$vmax")"
    printf '<polygon points="%s,%s %s,%s %s,%s %s,%s" fill="%s" fill-opacity="0.9" class="fnlp" data-tip="%s：%s"/>' \
           "$xt1" "$yt" "$xt2" "$yt" "$xb2" "$yb" "$xb1" "$yb" "$col" "$(_esc "${labs[$i]}")" "${vals[$i]}"
    printf '<text x="%s" y="%s" text-anchor="middle" font-size="12" fill="#FFFFFF" font-weight="600">%s · %s</text>' \
           "$cx" "$(( yt + 27 ))" "$(_esc "${labs[$i]}")" "${vals[$i]}"
  done
  printf '</svg></div>\n'
}

# ---- 雷达图 ----
_render_radar() {    # title data series_csv
  local title="$1" data="$2" series="${3:-}"
  local -a items snames
  IFS=',' read -ra items <<< "$data"
  if [ -n "$series" ]; then IFS=',' read -ra snames <<< "$series"; fi
  [ "${#snames[@]}" -ge 1 ] || snames=("数值")
  local ns=${#snames[@]}
  local -a scols=(); local si
  for (( si = 0; si < ns; si++ )); do _pick "$si"; scols+=("$_COL"); done
  local -a axis=(); local item parts
  for item in "${items[@]}"; do
    IFS=':' read -ra parts <<< "$item"
    axis+=("${parts[0]}")
  done
  local na=${#axis[@]}
  printf '<div class="card"><h3>%s</h3><div class="u">radar · 多维画像</div>' "$(_esc "$title")"
  if [ "$na" -lt 3 ]; then printf '<div class="empty">雷达图至少需要 3 个维度</div></div>\n'; return 0; fi
  printf '<div class="mlegend">'
  for (( si = 0; si < ns; si++ )); do
    printf '<span class="mlg"><i style="background:%s"></i>%s</span>' "${scols[$si]}" "$(_esc "${snames[$si]}")"
  done
  printf '</div>'

  local W=440 H=380 CX=220 CY=190 R=140
  printf '<svg viewBox="0 0 %s %s" width="100%%" height="%s">' "$W" "$H" "$H"
  # 网格环
  local ring ri
  for ri in 1 2 3 4; do
    local rr=$(( R * ri / 4 ))
    local poly
    poly="$(awk -v n="$na" -v r="$rr" -v cx="$CX" -v cy="$CY" 'BEGIN{
      pi = atan2(0, -1)
      for (i = 0; i < n; i++) { a = -pi/2 + 2*pi*i/n
        printf "%s%.1f,%.1f", (i>0 ? " " : ""), cx + r*cos(a), cy + r*sin(a) } }')"
    printf '<polygon points="%s" fill="none" stroke="%s" stroke-width="0.8"/>' "$poly" "$BRD"
  done
  # 轴线 + 轴标签
  local axs
  axs="$(awk -v n="$na" -v r="$R" -v cx="$CX" -v cy="$CY" 'BEGIN{
    pi = atan2(0, -1)
    for (i = 0; i < n; i++) { a = -pi/2 + 2*pi*i/n
      tx = cx + (r+26)*cos(a); ty = cy + (r+26)*sin(a) + 4
      printf "%.1f,%.1f,%.1f,%.1f,%.1f,%.1f\n", cx, cy, cx+r*cos(a), cy+r*sin(a), tx, ty } }')"
  local li=0 lx1 ly1 lx2 ly2 tx ty
  while IFS=',' read -r lx1 ly1 lx2 ly2 tx ty; do
    [ -n "$lx1" ] || continue
    printf '<line x1="%s" y1="%s" x2="%s" y2="%s" stroke="%s" stroke-width="0.8"/>' "$lx1" "$ly1" "$lx2" "$ly2" "$BRD"
    printf '<text x="%s" y="%s" text-anchor="middle" font-size="11" fill="%s">%s</text>' "$tx" "$ty" "$MUT" "$(_esc "${axis[$li]:-}")"
    li=$(( li + 1 ))
  done <<< "$axs"
  # 每个系列一个多边形
  local allmax
  allmax="$(awk -v D="$data" 'BEGIN{
    n = split(D, rows, ","); G = 0
    for (i = 1; i <= n; i++) { c = split(rows[i], p, ":")
      for (j = 2; j <= c; j++) { if (p[j] !~ /^-?([0-9]+(\.[0-9]*)?|\.[0-9]+)$/) continue
        if (p[j]+0 > G) G = p[j]+0 } }
    if (G <= 0) G = 1
    printf "%.10g", G }')"
  local s poly pts2
  for (( si = 0; si < ns; si++ )); do
    pts2="$(awk -v D="$data" -v IDX="$(( si + 1 ))" -v N="$na" -v G="$allmax" -v r="$R" -v cx="$CX" -v cy="$CY" 'BEGIN{
      pi = atan2(0, -1); n = split(D, rows, ",")
      for (i = 0; i < N; i++) {
        c = split(rows[i+1], p, ":")
        v = (IDX+1 <= c) ? p[IDX+1] + 0 : 0
        a = -pi/2 + 2*pi*i/N
        rr = r * v / G
        printf "%s%.1f,%.1f", (i>0 ? " " : ""), cx + rr*cos(a), cy + rr*sin(a) } }')"
    printf '<polygon points="%s" fill="%s" fill-opacity="0.18" stroke="%s" stroke-width="2"/>' \
           "$pts2" "${scols[$si]}" "${scols[$si]}"
  done
  printf '</svg></div>\n'
}

# ---- 热力图 ----
_render_heatmap() {  # title data [div]（行:列:值；第 3 参数为 div 时按正负发散配色）
  local title="$1" data="$2" hmode="${3:-}"
  local raw
  raw="$(awk -v D="$data" '
    function num2s(x,  s) { if (x == int(x)) return sprintf("%d", x); s = sprintf("%.2f", x); sub(/0+$/,"",s); sub(/\.$/,"",s); return s }
    BEGIN{
      n = split(D, rows, ",")
      for (i = 1; i <= n; i++) {
        c = split(rows[i], p, ":")
        if (c < 3) continue
        if (!(p[1] in seen_r)) { seen_r[p[1]] = 1; ro[++nr] = p[1] }
        if (!(p[2] in seen_c)) { seen_c[p[2]] = 1; co[++nc] = p[2] }
        v = p[3] + 0
        val[p[1] SUBSEP p[2]] = v
        if (k == 0) { mn = v; mx = v; k = 1 } else { if (v < mn) mn = v; if (v > mx) mx = v }
      }
      if (k == 0) { print "E"; exit 1 }
      for (i = 1; i <= nc; i++) print "C\t" co[i]
      printf "B\t%s\t%s\n", num2s(mn), num2s(mx)
      for (i = 1; i <= nr; i++)
        for (j = 1; j <= nc; j++) {
          key = ro[i] SUBSEP co[j]
          printf "V\t%s\t%s\t%s\n", ro[i], co[j], (key in val) ? num2s(val[key]) : ""
        }
    }' 2>&1)" || true
  printf '<div class="card"><h3>%s</h3><div class="u">heatmap · 颜色深浅表示数值大小</div>' "$(_esc "$title")"
  if [ -z "$raw" ] || [ "${raw%%$'\n'*}" = "E" ]; then
    printf '<div class="empty">数据格式应为 行:列:值</div></div>\n'; return 0
  fi
  local -a cols=(); local mn="" mx=""
  while IFS=$'\t' read -r t a b c; do
    case "$t" in
      C) cols+=("$a") ;;
      B) mn="$a"; mx="$b" ;;
    esac
  done <<< "$raw"
  local ncc=${#cols[@]}
  if [ "$ncc" -eq 0 ]; then
    printf '<div class="empty">没有有效单元格</div></div>\n'; return 0
  fi
  printf '<div class="hm" style="grid-template-columns:auto repeat(%s,minmax(38px,1fr))">' "$ncc"
  printf '<span class="hmh"></span>'
  local k
  for k in "${cols[@]}"; do printf '<span class="hmh">%s</span>' "$(_esc "$k")"; done
  local prev="" color tt
  while IFS=$'\t' read -r t a b c; do
    [ "$t" = "V" ] || continue
    if [ "$a" != "$prev" ]; then
      printf '<span class="hmr">%s</span>' "$(_esc "$a")"
      prev="$a"
    fi
    if [ -z "$c" ]; then
      printf '<span class="hmc hmx">·</span>'
    else
      if [ "$hmode" = "div" ]; then
        tt="$(awk -v v="$c" 'BEGIN{ t = v+0; if (t<-1)t=-1; if(t>1)t=1; printf "%.4f", t }')"
        if awk -v t="$tt" 'BEGIN{exit !(t+0 < 0)}'; then
          _mix "$CARD" "$WARN" "$(awk -v t="$tt" 'BEGIN{printf "%.4f", -t}')"
        else
          _mix "$CARD" "$PRI" "$tt"
        fi
      else
        tt="$(awk -v v="$c" -v mn="$mn" -v mx="$mx" 'BEGIN{ d = mx-mn; if (d+0 == 0) d = 1; t = (v-mn)/d; if (t<0)t=0; if(t>1)t=1; printf "%.4f", t }')"
        _mix "$CARD" "$PRI" "$tt"
      fi
      color="$_MIX"
      printf '<span class="hmc" style="background:%s" data-tip="%s / %s：%s">%s</span>' \
             "$color" "$(_esc "$a")" "$(_esc "$b")" "$c" "$c"
    fi
  done <<< "$raw"
  printf '</div>'
  printf '<div class="ax"><span>最小 %s</span><span>最大 %s</span></div></div>\n' "$mn" "$mx"
}

# ---- 仪表盘 ----
_render_gauge() {    # title data（标签:数值 0-100）
  local title="$1" data="$2"
  local -a items; local p
  IFS=',' read -ra items <<< "$data"
  local labs=() vals=() n=0 v lab
  for p in "${items[@]}"; do
    lab="${p%%:*}"; v="${p##*:}"; _isnum "$v" || continue
    labs+=("$lab"); vals+=("$v"); n=$(( n + 1 ))
  done
  printf '<div class="card"><h3>%s</h3><div class="u">gauge · 0-100 刻度</div>' "$(_esc "$title")"
  if [ "$n" -lt 1 ]; then printf '<div class="empty">需要 标签:数值</div></div>\n'; return 0; fi
  printf '<div class="gauges">'
  local i col pct d
  for (( i = 0; i < n; i++ )); do
    v="${vals[$i]}"; _isnum "$v" || v=0
    if awk -v x="$v" 'BEGIN{exit !(x+0 < 0)}'; then v=0; fi
    if awk -v x="$v" 'BEGIN{exit !(x+0 > 100)}'; then v=100; fi
    if awk -v x="$v" 'BEGIN{exit !(x+0 >= 70)}'; then col="$OK"
    elif awk -v x="$v" 'BEGIN{exit !(x+0 >= 40)}'; then col="$GOLD"
    else col="$WARN"; fi
    printf '<div class="gauge"><svg viewBox="0 0 120 82" width="120" height="82">'
    printf '<path d="M 12 70 A 48 48 0 1 1 108 70" fill="none" stroke="%s" stroke-width="9" stroke-linecap="round" opacity="0.45"/>' "$BRD"
    d="$(awk -v v="$v" 'BEGIN{ pi=atan2(0,-1); sweep=240*(v+0)/100
      a0=150*pi/180; a1=(150+sweep)*pi/180
      large = (sweep > 180) ? 1 : 0
      x0=60+48*cos(a0); y0=70+48*sin(a0); x1=60+48*cos(a1); y1=70+48*sin(a1)
      printf "M %.2f %.2f A 48 48 0 %d 1 %.2f %.2f", x0, y0, large, x1, y1 }')"
    printf '<path d="%s" fill="none" stroke="%s" stroke-width="9" stroke-linecap="round"/>' "$d" "$col"
    printf '<text x="60" y="62" text-anchor="middle" font-size="19" font-weight="700" fill="%s">%s</text>' "$col" "$v"
    printf '</svg><div class="glb">%s</div></div>' "$(_esc "${labs[$i]}")"
  done
  printf '</div></div>\n'
}

_render_progress() { # title pct（支持小数，如 26.5）
  local title="$1" pct="$2" col="$PRI"
  _isnum "$pct" || pct=0
  if awk -v p="$pct" 'BEGIN{exit !(p+0 >= 50)}'; then col="$OK"; fi
  printf '<div class="card"><h3>%s</h3><div class="u">progress</div><div class="pg"><div class="pg-h"><span>完成度</span><b style="color:%s">%s%%</b></div><div class="pg-track"><div class="pg-fill" style="width:%s%%;background:%s"></div></div></div></div>\n' \
         "$(_esc "$title")" "$col" "$pct" "$pct" "$col"
}

_render_table() {    # title data（H1:H2|R1C1:R1C2|... + 交互：列排序 / 搜索）
  local title="$1" data="$2" r c cells rows first=1
  IFS='|' read -ra rows <<< "$data"
  printf '<div class="card tablecard"><h3>%s</h3><div class="u">table · 点表头排序，可搜索</div><div class="tfilter"><input type="search" placeholder="搜索…" aria-label="搜索表格"></div><table>' "$(_esc "$title")"
  for r in "${rows[@]}"; do
    IFS=':' read -ra cells <<< "$r"
    if [ "$first" -eq 1 ]; then
      printf '<thead><tr>'
      for c in "${cells[@]}"; do printf '<th>%s</th>' "$(_esc "$c")"; done
      printf '</tr></thead><tbody>'; first=0
    else
      printf '<tr>'
      for c in "${cells[@]}"; do printf '<td>%s</td>' "$(_esc "$c")"; done
      printf '</tr>'
    fi
  done
  printf '</tbody></table></div>\n'
}

_render_line() {     # title data（SVG polyline，支持小数 + 交互：点悬停）
  local title="$1" data="$2" pairs p lab v
  IFS=',' read -ra pairs <<< "$data"
  local pts=() n=0 min=0 max=0 first=1
  for p in "${pairs[@]}"; do
    v="${p##*:}"; _isnum "$v" || continue
    if [ "$first" -eq 1 ]; then min="$v"; max="$v"; first=0
    else
      if _fgt "$min" "$v"; then min="$v"; fi
      if _fgt "$v" "$max"; then max="$v"; fi
    fi
    pts+=("$v"); n=$(( n + 1 ))
  done
  printf '<div class="card"><h3>%s</h3><div class="u">line · 悬停数据点查看数值</div>' "$(_esc "$title")"
  if [ "$n" -lt 2 ]; then printf '<div class="empty">至少需要 2 个数据点</div></div>\n'; return 0; fi
  local W=520 H=150 PAD=26
  local span; span="$(awk -v a="$max" -v b="$min" 'BEGIN{s=a-b; if (s+0 == 0) s=1; printf "%.10g", s}')"
  local poly="" dots="" i=0 x y
  for v in "${pts[@]}"; do
    x=$(( PAD + i * (W - 2 * PAD) / (n - 1) ))
    y="$(awk -v v="$v" -v mn="$min" -v sp="$span" -v h="$(( H - 2 * PAD ))" -v base="$(( H - PAD ))" 'BEGIN{printf "%d", base - (v-mn)*h/sp + 0.5}')"
    if [ -z "$poly" ]; then poly="$x,$y"; else poly="$poly $x,$y"; fi
    dots="$dots<circle cx=\"$x\" cy=\"$y\" r=\"5\" class=\"dotp\" data-tip=\"第 $(( i + 1 )) 点：$v\"/>"
    i=$(( i + 1 ))
  done
  printf '<svg viewBox="0 0 %s %s" width="100%%" height="%s"><polyline fill="none" stroke="%s" stroke-width="2.5" points="%s"/>%s</svg>' \
         "$W" "$H" "$H" "$PRI" "$poly" "$dots"
  printf '<div class="ax"><span>最低 %s</span><span>最高 %s</span></div></div>\n' "$min" "$max"
}

# 取数据的前 k 项做预览 → 写入 _HEAD（按逗号边界切，绝不会切坏多字节字符）
_head_items() {
  _HEAD="$(awk -F',' -v K="$2" '{
    k = (NF < K ? NF : K)
    s = $1
    for (i = 2; i <= k; i++) s = s "," $i
    printf "%s%s", s, (NF > k ? " …" : "")
  }' <<< "$1")"
}

# 组件数据的紧凑签名 → 写入 _SIG
_sig_of() {
  local t="$1" d="$2" n
  case "$t" in
    table)
      local rows cols
      rows="$(awk -F'|' '{print NF}' <<< "$d")"
      cols="$(awk -F'|' 'NR==1{n=split($1,a,":"); print n}' <<< "$d")"
      _SIG="${cols} 列 × $(( rows - 1 )) 行"
      ;;
    number|progress)
      _SIG="$d"
      ;;
    line|area)
      n="$(awk -F',' '{print NF}' <<< "$d")"
      _head_items "$d" 4
      _SIG="${n} 个点  ${_HEAD}"
      ;;
    histogram)
      n="$(awk -F',' '{print NF}' <<< "$d")"
      _head_items "$d" 3
      _SIG="${n} 个原始值（导出时按分箱渲染）  ${_HEAD}"
      ;;
    *)
      n="$(awk -F',' '{print NF}' <<< "$d")"
      _head_items "$d" 3
      _SIG="${n} 项  ${_HEAD}"
      ;;
  esac
}

# 健全性检查：返回一行提醒，或空字符串 → 写入 _WARN
_sanity() {
  local t="$1" d="$2"
  _WARN=""
  case "$t" in
    pie)
      local n; n="$(awk -F',' '{print NF}' <<< "$d")"
      if [ "$n" -lt 2 ]; then
        _WARN="饼图只有 1 个分量 —— 恒为整圆，零信息量。改用 number 或 progress"
        return 0
      fi
      ;;
    bar|line|area|histogram|scatter|heatmap)
      _WARN="$(awk -v D="$d" '
        BEGIN{
          n = split(D, it, ","); cnt = 0; same = 1; first = ""
          for (i = 1; i <= n; i++) {
            m = split(it[i], p, ":")
            v = p[m]
            if (v !~ /^-?([0-9]+(\.[0-9]*)?|\.[0-9]+)$/) continue
            if (cnt == 0) first = v + 0
            else if ((v + 0) != first) same = 0
            cnt++
          }
          if (cnt >= 3 && same) printf "所有数值都是 %g —— 图会是平的，确认没取错列", first
        }')"
      ;;
  esac
  return 0
}

cmd_export() {
  local filename="${1:-dashboard.html}"

  if [ ! -s "$STATE_FILE" ]; then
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

  local title desc theme layout cols gap
  title="$(_state_get title)"; title="${title:-数据看板}"
  desc="$(_state_get desc)"
  theme="$(_state_get theme)"; theme="${theme:-dark}"
  layout="$(_state_get layout)"; layout="${layout:-3x20}"
  cols="${layout%x*}"; gap="${layout#*x}"
  _isnum "$cols" || cols=3
  _isnum "$gap"  || gap=20
  _theme_palette "$theme"

  local mf wf
  # 不用 mktemp：本机 rm 被 safe-delete 拦截器接管，会拒绝 C:\ 形式的临时路径并终止整个进程
  mf="$DATA_DIR/.export-metrics.tmp"; wf="$DATA_DIR/.export-widgets.tmp"
  : > "$mf"; : > "$wf"
  awk -F'\t' '$1=="metric"' "$STATE_FILE" > "$mf" || true
  awk -F'\t' '$1=="widget"' "$STATE_FILE" > "$wf" || true
  local mcount ncount
  mcount="$(wc -l < "$mf" | tr -d ' ')"; mcount="${mcount:-0}"
  ncount="$(wc -l < "$wf" | tr -d ' ')"; ncount="${ncount:-0}"

  local TITLE_E DESC_E
  TITLE_E="$(_esc "$title")"
  DESC_E="$(_esc "$desc")"

  {
    cat <<HTMLEOF
<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>${TITLE_E}</title>
<style>
  * { margin:0; padding:0; box-sizing:border-box; }
  body { background:${BG}; color:${INK}; font-family:-apple-system, BlinkMacSystemFont, 'Segoe UI', 'Microsoft YaHei', sans-serif; padding-bottom:28px; }
  .hdr { padding:26px 24px 18px; border-bottom:1px solid ${BRD}; background:${HDR}; }
  .hdr h1 { font-size:24px; font-weight:700; color:${HDRINK}; letter-spacing:1px; }
  .hdr .sub { font-size:13px; color:${HDRSUB}; margin-top:6px; }
  .dashboard { display:grid; grid-template-columns:repeat(${cols}, 1fr); gap:${gap}px; padding:24px; max-width:1560px; margin:0 auto; }
  .card { background:${CARD}; border:1px solid ${BRD}; border-radius:8px; padding:18px; box-shadow:0 4px 12px rgba(0,0,0,0.18); }
  .card h3 { font-size:14.5px; font-weight:600; color:${PRI}; margin-bottom:2px; }
  .card .u { font-size:11px; color:${MUT}; margin-bottom:12px; }
  .metric { display:flex; flex-direction:column; justify-content:center; }
  .metric-label { font-size:12.5px; color:${MUT}; }
  .metric-value { font-size:2.1em; font-weight:700; line-height:1.15; font-variant-numeric:tabular-nums; margin:2px 0 4px; }
  .metric-change { font-size:12.5px; font-weight:600; }
  .kpi { display:grid; grid-template-columns:repeat(auto-fit, minmax(190px, 1fr)); gap:${gap}px; grid-column:1 / -1; }
  .kpi .card { padding:14px 16px; max-width:360px; }
  .kpi .metric-value { font-size:1.75em; }
  .rows .row { display:flex; align-items:center; gap:8px; margin:5px 0; font-size:12.5px; }
  .rows .lb { width:112px; text-align:right; color:${INK}; flex:none; }
  .rows .tr { flex:1; height:14px; background:rgba(128,128,128,0.16); border-radius:3px; overflow:hidden; }
  .rows .fl { display:block; height:100%; border-radius:3px; }
  .rows .vl { width:46px; color:${MUT}; font-variant-numeric:tabular-nums; }
  .piewrap { display:flex; align-items:center; gap:18px; flex-wrap:wrap; }
  .pie { width:150px; height:150px; border-radius:50%; position:relative; flex:none; }
  .hole { position:absolute; inset:32px; background:${CARD}; border-radius:50%; display:flex; flex-direction:column; align-items:center; justify-content:center; }
  .hole b { font-size:19px; }
  .hole span { font-size:10px; color:${MUT}; }
  .legend { flex:1; min-width:150px; }
  .lg { display:flex; align-items:center; gap:7px; font-size:12px; padding:2.5px 0; }
  .dot { width:9px; height:9px; border-radius:2px; flex:none; }
  .lgl { flex:1; color:${INK}; }
  .lgv { color:${MUT}; font-variant-numeric:tabular-nums; }
  table { width:100%; border-collapse:collapse; font-size:12.5px; }
  th { text-align:left; font-size:11px; color:${MUT}; font-weight:600; border-bottom:1px solid ${BRD}; padding:7px 6px; }
  td { padding:8px 6px; border-bottom:1px solid rgba(128,128,128,0.16); vertical-align:top; }
  .pg-h { display:flex; justify-content:space-between; font-size:12.5px; margin-bottom:6px; }
  .pg-track { height:10px; background:rgba(128,128,128,0.16); border-radius:5px; overflow:hidden; }
  .pg-fill { height:100%; border-radius:5px; }
  .ax { display:flex; justify-content:space-between; font-size:11px; color:${MUT}; margin-top:4px; }
  .mlegend { display:flex; gap:14px; flex-wrap:wrap; margin:0 0 10px; font-size:11.5px; color:${MUT}; }
  .mlg i { display:inline-block; width:9px; height:9px; border-radius:2px; margin-right:5px; vertical-align:middle; }
  .tr.grp { display:flex; gap:3px; }
  .tr.grp .slot { flex:1; height:9px; border-radius:3px; background:rgba(128,128,128,.12); overflow:hidden; }
  .tr.grp .slot .fl { display:block; height:100%; border-radius:3px; }
  .tr.stk { display:flex; border-radius:3px; overflow:hidden; }
  .tr.stk .fl { height:100%; }
  .hm { display:grid; gap:3px; font-size:11px; }
  .hmh { color:${MUT}; text-align:center; padding:2px 0; font-size:10.5px; }
  .hmr { color:${MUT}; text-align:right; padding-right:6px; white-space:nowrap; font-size:10.5px; align-self:center; }
  .hmc { text-align:center; padding:5px 2px; border-radius:3px; color:${INK}; font-variant-numeric:tabular-nums; }
  .gauges { display:flex; gap:18px; flex-wrap:wrap; justify-content:center; }
  .gauge { text-align:center; }
  .glb { font-size:11.5px; color:${MUT}; margin-top:2px; }
  .empty { font-size:12.5px; color:${MUT}; }
  .chd { display:flex; justify-content:space-between; align-items:center; gap:10px; }
  .srt { display:none; font:inherit; font-size:11.5px; padding:3px 10px; cursor:pointer;
         background:transparent; color:${PRI}; border:1px solid ${PRI}; border-radius:99px; white-space:nowrap; }
  .srt:hover { background:${PRI}; color:${CARD}; }
  .row[data-tip] { cursor:default; }
  .row[data-tip]:hover .tr { outline:1px solid ${PRI}; outline-offset:1px; }
  .row[data-tip]:hover .lb, .row[data-tip]:hover .vl { color:${PRI}; font-weight:600; }
  .lg { cursor:pointer; border-radius:4px; padding:2.5px 4px; transition:opacity .15s, background .15s; }
  .lg:hover { background:rgba(128,128,128,.14); }
  .lg.off { opacity:.3; }
  .dotp { fill:${CARD}; stroke:${PRI}; stroke-width:2; cursor:pointer; }
  .fnlp { cursor:pointer; }
  .dotp:hover { fill:${PRI}; }
  .tfilter { display:none; margin:0 0 10px; }
  .tfilter input { width:100%; padding:6px 10px; font:inherit; font-size:12.5px; border-radius:6px;
                   background:rgba(128,128,128,.12); color:${INK}; border:1px solid ${BRD}; }
  th.sortable { cursor:pointer; user-select:none; white-space:nowrap; }
  th.sortable:hover { color:${PRI}; }
  th[data-dir]::after { content:' \25B4\25BE'; font-size:9px; opacity:.45; }
  th[data-dir="asc"]::after  { content:' \25B4'; opacity:1; color:${PRI}; }
  th[data-dir="desc"]::after { content:' \25BE'; opacity:1; color:${PRI}; }
  .js .srt, .js .tfilter { display:block; }
  .tip { position:fixed; z-index:99; pointer-events:none; display:none; padding:5px 9px; font-size:12px;
         border-radius:6px; background:${CARD}; color:${INK}; border:1px solid ${PRI};
         box-shadow:0 4px 14px rgba(0,0,0,.35); white-space:nowrap; }
  .ftr { text-align:center; font-size:11.5px; color:${MUT}; padding:14px 24px 0; border-top:1px solid ${BRD}; margin-top:8px; }
  @media (max-width:1100px) { .dashboard { grid-template-columns:1fr 1fr; } }
  @media (max-width:700px)  { .dashboard { grid-template-columns:1fr; } }
</style>
</head>
<body>
<div class="hdr"><h1>${TITLE_E}</h1>
HTMLEOF
    if [ -n "$desc" ]; then printf '<div class="sub">%s</div>\n' "$DESC_E"; fi
    cat <<'HTMLEOF_HDR'
</div>
<div class="dashboard">
HTMLEOF_HDR

    if [ -s "$mf" ]; then
      echo '<div class="kpi">'
      # 注意：不能用 IFS=$'\t' read —— 制表符属于 IFS 空白字符，连续两个会被合并成一个分隔符，
      # 于是「空的 change 字段」被吞掉、change/direction 整体错位（KPI 会多出一行「→ stable」）。
      # 改用非空白的 0x1F 做传输分隔符。
      while IFS=$'\x1f' read -r _k name value change direction; do
        [ -n "${name:-}" ] && _render_metric "$name" "$value" "${change:-}" "${direction:-stable}"
      done < <(awk -F'\t' '{ printf "%s\037%s\037%s\037%s\037%s\n", $1, $2, $3, $4, $5 }' "$mf")
      echo '</div>'
    fi

    if [ -s "$wf" ]; then
      while IFS=$'\t' read -r _k wtype wtitle wdata wextra; do
        case "${wtype:-}" in
          bar)      _render_bar      "$wtitle" "$wdata" ;;
          line)     _render_line     "$wtitle" "$wdata" ;;
          pie)      _render_pie      "$wtitle" "$wdata" ;;
          number)   _render_number   "$wtitle" "$wdata" "${wextra:-}" ;;
          progress) _render_progress "$wtitle" "$wdata" ;;
          table)    _render_table    "$wtitle" "$wdata" ;;
          scatter)  _render_scatter  "$wtitle" "$wdata" ;;
          grouped)  _render_grouped  "$wtitle" "$wdata" "${wextra:-}" grouped ;;
          stacked)  _render_grouped  "$wtitle" "$wdata" "${wextra:-}" stacked ;;
          radar)    _render_radar    "$wtitle" "$wdata" "${wextra:-}" ;;
          heatmap)  _render_heatmap  "$wtitle" "$wdata" "${wextra:-}" ;;
          gauge)    _render_gauge    "$wtitle" "$wdata" ;;
          funnel)   _render_funnel   "$wtitle" "$wdata" ;;
          area)     _render_area     "$wtitle" "$wdata" ;;
          histogram) _render_histogram "$wtitle" "$wdata" "${wextra:-}" ;;
        esac
      done < "$wf"
    fi

    cat <<'HTMLEOF'
</div>
<div class="ftr">Generated by BytesAgain dashboard-builder · 单文件自包含，无外部依赖，可离线打开</div>
HTMLEOF
    cat <<'HTMLEOF_JS'
<script>
(function(){
  var d = document; d.documentElement.classList.add('js');

  /* ---- 悬浮提示 ---- */
  var tip = d.createElement('div'); tip.className = 'tip'; d.body.appendChild(tip);
  function showTip(e, txt){
    tip.textContent = txt; tip.style.display = 'block';
    var w = tip.offsetWidth, h = tip.offsetHeight;
    var x = e.clientX + 14, y = e.clientY + 14;
    if (x + w > innerWidth - 8)  x = e.clientX - w - 14;
    if (y + h > innerHeight - 8) y = e.clientY - h - 14;
    tip.style.left = x + 'px'; tip.style.top = y + 'px';
  }
  function hideTip(){ tip.style.display = 'none'; }
  d.addEventListener('mouseover', function(e){
    var t = e.target.closest && e.target.closest('[data-tip]');
    if (t) showTip(e, t.getAttribute('data-tip'));
  });
  d.addEventListener('mouseout', function(e){
    var t = e.target.closest && e.target.closest('[data-tip]');
    if (t) hideTip();
  });
  d.addEventListener('scroll', hideTip, true);

  /* ---- 柱状图排序 ---- */
  d.querySelectorAll('.rows[data-sortable]').forEach(function(box){
    var rows = Array.prototype.slice.call(box.querySelectorAll('.row'));
    if (rows.length < 3) return;
    var btn = box.parentNode.querySelector('.srt');
    if (!btn) return;
    var mode = 0;
    var labels = ['排序：原始', '排序：降序', '排序：升序'];
    btn.addEventListener('click', function(){
      mode = (mode + 1) % 3;
      btn.textContent = labels[mode];
      var list = rows.slice();
      if (mode === 1) list.sort(function(a,b){ return parseFloat(b.dataset.v) - parseFloat(a.dataset.v); });
      if (mode === 2) list.sort(function(a,b){ return parseFloat(a.dataset.v) - parseFloat(b.dataset.v); });
      list.forEach(function(r){ box.appendChild(r); });
    });
  });

  /* ---- 饼图图例筛选 ---- */
  d.querySelectorAll('.piewrap').forEach(function(wrap){
    var pie = wrap.querySelector('.pie'), legend = wrap.querySelector('.legend');
    if (!pie || !legend) return;
    var lgs = Array.prototype.slice.call(legend.querySelectorAll('.lg'));
    if (!lgs.length) return;
    /* 直接从已渲染的图例 DOM 读取颜色与数值，避免任何序列化/转义问题 */
    var segs = lgs.map(function(el){
      var dot = el.querySelector('.dot'), val = el.querySelector('.lgv');
      return {
        c: dot ? (dot.style.background || dot.style.backgroundColor) : '#888',
        v: val ? parseFloat(val.textContent) : 0
      };
    });
    var off = {};
    lgs.forEach(function(el, i){
      el.addEventListener('click', function(){
        off[i] = !off[i];
        el.classList.toggle('off', !!off[i]);
        var list = segs.filter(function(s, j){ return !off[j]; });
        var total = list.reduce(function(a, s){ return a + (+s.v); }, 0);
        if (total <= 0){ pie.style.background = 'rgba(128,128,128,.22)'; }
        else {
          var acc = 0, g = [];
          list.forEach(function(s, k){
            var to = (k === list.length - 1) ? 100 : acc + (+s.v) * 100 / total;
            g.push(s.c + ' ' + acc.toFixed(2) + '% ' + to.toFixed(2) + '%'); acc = to;
          });
          pie.style.background = 'conic-gradient(' + g.join(',') + ')';
        }
        var hole = wrap.querySelector('.hole b');
        if (hole) hole.textContent = Math.round(total * 100) / 100;
      });
    });
  });

  /* ---- 表格排序 + 搜索 ---- */
  d.querySelectorAll('.tablecard').forEach(function(card){
    var table = card.querySelector('table'); if (!table) return;
    var tbody = table.querySelector('tbody'); if (!tbody) return;
    var rows = Array.prototype.slice.call(tbody.querySelectorAll('tr'));
    var box = card.querySelector('.tfilter');
    if (box){
      var inp = box.querySelector('input');
      inp.addEventListener('input', function(){
        var q = inp.value.trim().toLowerCase();
        rows.forEach(function(r){
          r.style.display = (!q || r.textContent.toLowerCase().indexOf(q) >= 0) ? '' : 'none';
        });
      });
    }
    var ths = Array.prototype.slice.call(table.querySelectorAll('th'));
    ths.forEach(function(th, i){
      th.classList.add('sortable');
      var dir = 0;
      th.addEventListener('click', function(){
        dir = (dir + 1) % 3;
        ths.forEach(function(o){ if (o !== th) o.removeAttribute('data-dir'); });
        if (dir === 0) th.removeAttribute('data-dir');
        else th.setAttribute('data-dir', dir === 1 ? 'asc' : 'desc');
        var list = rows.slice();
        if (dir > 0){
          list.sort(function(a, b){
            var x = (a.children[i] ? a.children[i].textContent : '').trim();
            var y = (b.children[i] ? b.children[i].textContent : '').trim();
            var nx = parseFloat(x), ny = parseFloat(y);
            var r = (!isNaN(nx) && !isNaN(ny)) ? nx - ny : x.localeCompare(y, 'zh');
            return dir === 1 ? r : -r;
          });
        }
        list.forEach(function(r){ tbody.appendChild(r); });
      });
    });
  });
})();
</script>
</body>
</html>
HTMLEOF_JS
  } > "$filename"

  local bytes
  bytes="$(wc -c < "$filename" | tr -d ' ')"

  # ---------- 内容自检：命令跑通 ≠ 图是对的，这里把实际数据摊出来 ----------
  local _n=0 _warns=0 _w
  local _chk=""
  if [ -s "$mf" ]; then
    while IFS=$'\x1f' read -r _k _name _value _c1 _c2; do
      [ -n "${_name:-}" ] || continue
      _n=$(( _n + 1 ))
      _chk="${_chk}  [${_n}] KPI     ${_name} = ${_value}
"
    done < <(awk -F'\t' '{printf "%s\037%s\037%s\037%s\037%s\n",$1,$2,$3,$4,$5}' "$mf")
  fi
  if [ -s "$wf" ]; then
    while IFS=$'\x1f' read -r _k _t _title _data _extra; do
      [ -n "${_t:-}" ] || continue
      _n=$(( _n + 1 ))
      _sig_of "$_t" "$_data"
      _sanity "$_t" "$_data"
      _chk="${_chk}  [${_n}] ${_t}  ${_title} → ${_SIG}
"
      if [ -n "$_WARN" ]; then
        _chk="${_chk}        ⚠ ${_WARN}
"
        _warns=$(( _warns + 1 ))
      fi
    done < <(awk -F'\t' '{printf "%s\037%s\037%s\037%s\037%s\n",$1,$2,$3,$4,$5}' "$wf")
  fi

  : > "$mf"; : > "$wf"   # 清空而不删除：本机删除操作会被 safe-delete 拦截器接管

  echo "## 📤 导出看板 HTML"
  echo ""
  echo "  标题:   ${title}"
  echo "  主题:   ${theme}    布局: ${cols} 列 / ${gap}px"
  echo "  指标卡: ${mcount} 张"
  echo "  组件数: ${ncount} 个"
  echo ""
  if [ "$_n" -gt 0 ]; then
    echo "## 🔍 内容自检 —— 命令成功不等于图是对的，请核对下面这些值"
    echo ""
    printf '%s' "$_chk"
    echo ""
    if [ "$_warns" -gt 0 ]; then
      echo "  ⚠ 有 ${_warns} 条提醒，先确认数据取对了再交付"
    else
      echo "  ✓ 未发现全等值、单分量饼图这类明显问题"
    fi
    echo ""
  fi
  echo "📁 输出文件: ${filename}  (${bytes} bytes)"
  echo "✅ 看板已导出 — 可直接在浏览器中打开"
}

case "$CMD" in
  create)       cmd_create "$@" ;;
  widget)       cmd_widget "$@" ;;
  metric)       cmd_metric "$@" ;;
  layout)       cmd_layout "$@" ;;
  export)       cmd_export "$@" ;;
  theme)        cmd_theme "$@" ;;
  agg)          cmd_agg "$@" ;;
  probe)        cmd_probe "$@" ;;
  corr)         cmd_corr "$@" ;;
  stats)        cmd_stats "$@" ;;
  reset)        cmd_reset ;;
  help|--help)  show_help ;;
  *)
    echo "❌ 未知命令: $CMD"
    echo "运行 'dashboard.sh help' 查看帮助"
    exit 1
    ;;
esac
