# dashboard-builder（本地深度改造版 v3.1.0）

把数据做成一页式交互看板：命令逐条累积组件，`export` 出**单文件 HTML**（内联 SVG/CSS/JS，
零外链，断网可开）。**19 种图表、8 种命名布局、3 套主题**，并带一个基于 pandas 的统计扩展层。

本仓库这一份不是原版，而是**在原版基础上做过深度改造的本机版本**，改造要点见下。

---

## 来源与引用（务必阅读）

本技能由三部分构成，各自的出处与许可如下：

### 1. 原技能：`dashboard-builder` v2.9.0

- 作者：**BytesAgain** — <https://bytesagain.com>
- 来源：<https://github.com/bytesagain/ai-skills/tree/main/bytesagain-bi-dashboard-builder>
- 通过 [SkillHub](https://skillhub.cn) 以 `@user_638acef9/dashboard-builder` 分发
- 本仓库保留其 `scripts/dashboard.sh`（bash 数据录入与聚合层）与 `references/insight-workflow.md`，
  并对其打了 7 处补丁（见 `scripts/apply_v3_patch.py`）

### 2. 设计规则：`dashboard-design`

> **本技能的设计系统（`assets/design.css`）与 SKILL.md 中的设计准则，提炼自
> [abdiraimov-otabek/dashboard-design-skill](https://github.com/abdiraimov-otabek/dashboard-design-skill)。**
>
> - 作者：**Otabek Abdiraimov** — <https://github.com/abdiraimov-otabek>
> - 仓库：<https://github.com/abdiraimov-otabek/dashboard-design-skill>
> - 许可：**MIT**
> - 蒸馏来源（据其 README）：127 个已上线看板、X 上 64 篇设计师帖子、marked.dev 上 104 个动效参考，
>   以及 Stephen Few / Edward Tufte / Cole Nussbaumer Knaflic / Cleveland & McGill / Nielsen Norman Group 的经典著作

具体引用的是它的这些部分：

| 引用内容 | 落在本技能的哪里 |
|---|---|
| **Quiet / Wordless / Honest / Calm 四条准则** | `SKILL.md` →「四个准则」章节 |
| `perception.md` 的编码梯度、配色规则、刻度规范 | `assets/design.css` 的语义色与 `scripts/render.py` 的 `nice_ticks()` |
| `tokens.md` 的明暗色 token、字号与间距阶梯 | `assets/design.css` 的 `:root` / `[data-theme]` 变量 |
| `layout-ideas.md` 的 8 种命名布局 | `scripts/render.py` 的 `LAYOUTS` + `SKILL.md` 的布局表 |
| `components.md` 的组件形态（KPI、子弹图、漏斗、同期群、可用性条带、瀑布、迷你趋势） | `scripts/render.py` 的 19 个渲染函数 |
| `qa.md` 的自检流程（已知总数、字数审计、显著性测试） | `SKILL.md` →「导出后的自检清单」 |

> 本技能**没有**复制 dashboard-design 的任何文件原文，只按其规则重写为 CSS 变量与 Python 渲染逻辑，
> 并按其字段设计（如「目标竖线」「暖色只标问题」）实现组件。若需完整方法论（10 个场景剧本、
> 设计史与感知理论），请安装原技能。

### 3. 本机改造：v3.0 / v3.1

- `scripts/render.py`（渲染层，Python）— 新增
- `scripts/prep.py`（pandas 统计扩展）— 新增
- `scripts/apply_v3_patch.py`（可重放补丁）— 新增
- `assets/design.css`（设计系统）— 新增
- `references/metrics-by-domain.md`（十领域指标配方）— 新增
- `SKILL.md` — 重写
- `scripts/dashboard.sh` — 打 7 处补丁

---

## 改造内容

### 修掉的原版缺陷

| 问题 | 根因 |
|---|---|
| 折线图 x 轴永远只有数字、没有类目 | `agg` 的 line/area 分支会把标签剥掉。v3 扩展为支持 `标签:值` |
| y 轴刻度是 178 / 157 / 135 这种值 | 线性等分。v3 加 `nice_ticks()`，输出 120 / 140 / 160 / 180 |
| 仪表盘弧长短一截 | `large-arc` 标志写成 `v > 50 ? 1 : 0`，半圆最大 180° 应恒为 0 |
| KPI 卡在 3 列网格里留 1/3 空白 | 改用整行铺满 + 同行等高的网格 |
| 进度条 73.5% 就标成橙色警告 | 阈值 80 过于激进，改为 50 |

### 新增能力

- **组件 15 → 19**：`sparkline`（迷你趋势）、`bullet`（实际 vs 目标 + 三档区间）、
  `uptime`（可用性条带）、`waterfall`（变化归因）
- **8 种命名布局**：`classic-strip` / `control-center` / `status-board` / `monitor-grid` /
  `leaderboard` / `wall` / `list-detail` / `map-hero`
- **3 套主题**：light（默认）/ dark / corporate
- **统计扩展 `prep.py`**（pandas）：多文件合并、两表关联、xlsx 直读、多级分组、条件占比、
  Top-N 集中度、三维透视、同比环比、描述统计（含 P95/P99）
- **十领域配方库** `references/metrics-by-domain.md`：电商 / SaaS / 运维 / 广告 / 财务 /
  销售 / 制造 / 客服 / 教育 / 研发

### 排版细节

- 仪表盘 >3 组时自动切**横向紧凑行**（5 个 gauge 从 260px 压到 150px）
- 数字格式分语义：`1,250,000` → `125万`；带单位（¥ / % / ms / ×）原样保留；
  **卡上紧凑、tooltip 精确**
- 表格单元格含冒号（`09:12`）时改用 `::` 分列，不再切错列

---

## 安装

```bash
git clone https://github.com/flyboat403/workbuddy-skills.git
cp -r workbuddy-skills/skills/dashboard-builder ~/.workbuddy/skills/
python ~/.workbuddy/skills/dashboard-builder/scripts/restore_binaries.py   # 还原 .sh（幂等）
```

依赖：

- **必需**：bash（Git Bash 亦可）、awk
- **推荐**：Python 3.8+（渲染层；没有则回退到原版渲染）
- **统计扩展**：`pip install pandas openpyxl`

## 升级注意（重要）

原版的 `scripts/dashboard.sh` 来自 SkillHub 的 base64 载体，**升级或重跑 `restore_binaries.py`
会把它覆盖回上游原版**，本技能的 7 处补丁会丢失（表现为：export 不再走 Python 渲染层、
`layout` 不认命名布局、折线 x 轴又只剩数字）。

升级后按顺序恢复：

```bash
python scripts/restore_binaries.py      # 从 base64 还原 .sh
python scripts/apply_v3_patch.py        # 重新打 7 个补丁（幂等）
python scripts/apply_v3_patch.py --check   # 7 项全 ✅ 才算完整
```

`render.py` / `prep.py` / `design.css` 是新增文件，不受升级影响。

## 许可

- 原技能（BytesAgain）与设计规则（dashboard-design, MIT）的许可各自适用，见上文引用
- 本机改造部分沿用 MIT

## 致谢

- **BytesAgain** — 提供了这套工具的数据模型与 bash 聚合层
- **Otabek Abdiraimov** — 提供了本技能全部视觉决策的依据（[dashboard-design](https://github.com/abdiraimov-otabek/dashboard-design-skill), MIT）
