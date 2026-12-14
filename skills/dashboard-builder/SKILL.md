---
name: dashboard-builder
slug: dashboard-builder
displayName: 数据看板构建器
description: "把数据做成一页式交互看板：逐条累积组件，export 成单文件 HTML（内联 SVG/CSS/JS，无外链，可离线打开）。19 种图表（柱状/折线/面积/饼图/散点/雷达/热力图/仪表盘/漏斗/直方图/分组/堆叠/进度/表格/大数字/迷你趋势/子弹图/可用性条带/瀑布）、8 种命名布局、3 套主题；pandas 统计层支持多文件合并、两表关联、xlsx 直读、多级分组、条件占比、Top-N 集中度、三维透视、同比环比。设计遵循 Quiet/Wordless/Honest/Calm 四原则：数据健康时全灰、只在有问题处上暖色、屏上不写句子。触发词：做个看板、数据看板、数据大屏、仪表盘、可视化报表、dashboard、KPI board、data visualization、学情分析、班级看板、监控大盘。当需要把一组数字变成能直接发给别人、断网也能打开的看板时使用。"
version: "3.1.0"
author: BytesAgain（v3 改造整合 dashboard-design 设计系统 + pandas 统计层 + 十领域配方）
homepage: https://bytesagain.com
source: https://github.com/bytesagain/ai-skills/tree/main/bytesagain-bi-dashboard-builder
tags: [dashboard, html, chart, reporting, visualization, pandas, analytics]
category: "devtools"
---

# dashboard-builder

把一串数字变成一份**单文件 HTML 看板**。命令逐条累积内容，最后一次性导出。

**MANDATORY - Step 0：还原被 SkillHub 白名单过滤的脚本**

SkillHub 分发按扩展名白名单只保留 `.md/.py/.json`，`scripts/dashboard.sh` 以 base64 内嵌于
`scripts/dashboard.sh.base64.md` 随包。**首次使用前必须还原**（幂等，本机已有 `dashboard.sh` 时自动跳过）：

```bash
python scripts/restore_binaries.py
```

若技能目录里 `scripts/dashboard.sh` 已直接存在（非市场安装），跳过此步。

---

## v3 结构（本机改造版）

| 文件 | 职责 |
|---|---|
| `scripts/dashboard.sh` | 数据录入与 bash 内置聚合（create / widget / metric / agg / probe / stats / corr / export） |
| `scripts/render.py` | **渲染层**：读状态 → 出单文件 HTML。19 种组件的精细版、8 种布局、圆整刻度、类目轴标签、tooltip、表格排序筛选 |
| `scripts/prep.py` | **统计扩展**（pandas）：多文件合并、两表关联、xlsx 直读、多级分组、条件占比、Top-N、三维透视、同比环比、描述统计 |
| `scripts/apply_v3_patch.py` | **改造补丁**：把 v3 的 6 处改动重新打进 `dashboard.sh`（幂等，带 `--check` / `--revert`） |
| `assets/design.css` | **设计系统**：明/暗/商务三套 token、组件样式、响应式与打印样式 |

`export` 会自动调 `render.py`；找不到 Python 3.8+ 时回退到内置渲染（视觉为 v2 版）。
可用 `DASHBOARD_PYTHON` 环境变量指定解释器。

> **⚠ 升级后必须做的两件事**（SkillHub 升级会覆盖 `dashboard.sh`）：
> ```bash
> python scripts/restore_binaries.py     # 还原被白名单过滤掉的 .sh
> python scripts/apply_v3_patch.py       # 重新打 v3 补丁（幂等，已打过会跳过）
> python scripts/apply_v3_patch.py --check   # 确认 6 项全 ✅
> ```
> `render.py` / `prep.py` / `design.css` 是新文件，不受升级影响。

> **这次改造解决的上游缺陷**：折线图 x 轴没有类目标签（`agg` 把标签剥掉了）、y 轴刻度不圆整（178/157/135）、
> 仪表盘弧长算错（large-arc 标志）、配色随机上色、KPI 卡留 1/3 空白。

---

## 建板前先想清楚三件事

不要一上来就挑图表。先回答：

**1. 这份看板给谁看？**
决策者要结论——KPI 在最上面，趋势其次，明细最后。执行者要细节——表格和分项优先。
受众决定面板数量——给决策者看的板要显著短于给执行者看的板。

**2. 每个面板回答什么问题？**
一个回答不了任何问题的面板就删掉。**看板的价值等于它能支撑的决策数，不等于图表数。**
对照检查：如果某个面板无论显示什么数字，看板使用者的行为都不会改变，那它不该存在。

**3. 哪个数字是唯一重要的？**
把它放最上面、用 `number` 给最大字号。如果一排 KPI 里三个数字一样大，等于没有重点——
考虑把次要的降级进 `table` 或第二个面板。

### 四个准则（来自 dashboard-design，决定「好不好看」）

| 准则 | 具体含义 |
|---|---|
| **Quiet（安静）** | 数据健康时全灰。只有**需要人注意**的地方才上暖色（`--dd-warn`）。红色只用于真正变坏，且基数要有意义（1→0 不写 −100%，写「was 1」） |
| **Wordless（无语）** | 屏上不写句子。名字、数字、单位、一两个词的基线即可；解释放 tooltip。段落式解读是报告，不是看板 |
| **Honest（诚实）** | 同一个数字在任何地方出现都必须一致；估算要标注；样本太小不许大声喊 |
| **Calm（克制）** | 轻边框、极浅阴影、单一强调色（`--dd-accent`）。彩虹配色是新手标志 |

### 8 种命名布局

`layout` 直接接受布局名（也兼容旧的 `layout 3 20`）：

| 布局名 | 列数 | 什么时候用 |
|---|---|---|
| `classic-strip` | 3 | 默认。KPI 条 + 主图 + 明细，最通用 |
| `control-center` | 4 | 密集控制台，一屏看全，指标多 |
| `status-board` | 2 | 监控类：状态优先，事件排最前 |
| `monitor-grid` | 4 | 等大面板阵列，异常格显眼（学情 / 值班 / 巡检） |
| `leaderboard` | 3 | 排行驱动，榜单就是主视图 |
| `wall` | 5 | 大屏墙面，卡片小而多 |
| `list-detail` | 3 | 清单 + 详情，适合逐行阅读 |
| `map-hero` | 3 | 一张主图占满上半，细节在下 |

新看板先给用户**两个**候选布局，各一句话说明为什么合适，让用户选——不要每次都用同一种。

### 先定领域，再定指标

不同行业的「必备指标」完全不同。**开工前先读
[`references/metrics-by-domain.md`](references/metrics-by-domain.md)**——里面给了十个领域的
核心问题、必备指标、数据列、计算命令和推荐布局，可以直接照抄再删减。

| 领域 | 核心问题 | 推荐布局 | 关键组件 |
|---|---|---|---|
| 电商 / 零售 | 今天卖得怎么样，哪里在漏 | `classic-strip` | `bar` `pie` `funnel` `sparkline` |
| SaaS / 订阅 | MRR 在涨吗，涨的来自新增还是续费 | `control-center` | `waterfall` `bullet` `pie` |
| 运维 / 监控 | 现在坏了吗，从什么时候开始 | `status-board` | `uptime` `bar` `table` |
| 广告 / 投放 | 哪个计划要停，钱花得值不值 | `monitor-grid` | `bullet` `grouped` `progress` |
| 财务 / 经营 | 钱从哪来、花到哪、剩多少 | `list-detail` | `waterfall` `bullet` `pie` |
| 销售 / CRM | 这个月能不能完成，谁最危险 | `leaderboard` | `bullet` `funnel` `bar` |
| 生产 / 制造 | 产出多少，良率掉没掉，哪条线在停 | `monitor-grid` | `uptime` `gauge` `bar` |
| 客服 / 支持 | 客户等多久，谁在积压 | `list-detail` | `bullet` `bar` `table` |
| 教育 / 教学 | 整体如何，哪个班要干预 | `classic-strip` | `bar` `histogram` `heatmap` |
| 研发 / 项目 | 交付了什么，质量在变好还是变差 | `control-center` | `bullet` `uptime` `line` |

**三条方向约定**（写错会让读者误判）：

- **越低越好**（退货率 / 流失率 / 成本 / 延迟 / 缺陷）：`metric` 方向写 `down`
- **中性量**（花费 / 曝光 / 工单量 / 订单数）：方向写 `neutral`，涨跌都灰——涨不一定是好事
- **比率对目标**（达成率 / SLA / NDR）：用 `bullet`，目标竖线直接画在条上，比 `gauge` 更能说明「差多少」

---

## 图表选型

| 数据在表达什么 | 用什么 | 不要用 |
|---|---|---|
| 单一结果 / 达成率 | `number`、`progress` | `pie` —— 只有一个分量时饼图恒为整圆，零信息量 |
| 类目之间的量级对比 | `bar` | `pie` —— 超过 5 个类目后人眼无法比较扇形角度 |
| 类目排行（谁最大） | `bar` | `pie` —— 扇形不利于排序，条形能一眼排出名次 |
| 占比构成（≤5 项） | `pie` | `bar` —— 条形缺少「合计为 100%」的语义 |
| 随时间 / 顺序的变化 | `line` | `bar` —— 柱子的面积会让人误读成「量」，趋势应用连续的线 |
| 明细清单、可逐行阅读的记录 | `table` | 用图表堆叠去表达本可读的行 —— 明细就用表 |
| 两个数值变量的相关性 | `scatter` | 用 `bar`/`line` 去暗示相关 —— 它们都表达不了「两个量一起变」 |
| 多系列构成对比（同一批类目下的多个度量） | `grouped` / `stacked` | 拆成多张图 —— 读者无法横向比较同一类目的不同系列 |
| 一个变量的分布形态 | `histogram` | 只报均值 —— 均值会掩盖双峰和长尾 |
| 多维画像（≥3 个维度） | `radar` | `bar` —— 条形看不出「整体形状」 |
| 两个维度的交叉结构 | `heatmap` | 堆叠 `bar` —— 二维结构需要二维编码 |
| 单一达成率（要强调） | `gauge` | `number` —— 数字不表达「离 100 还有多远」 |
| 阶段 / 环节转化 | `funnel` | `pie` —— 饼图没有顺序，表达不了逐级流失 |
| 趋势且关心累积量 | `area` | `line` —— 需要「面积=总量」的语义时用 |
| KPI 快照 | `metric` | `progress` —— progress 表达的是「完成了多少」，不是「现在是多少」 |

---

## 快速开始

```bash
S=scripts/dashboard.sh                              # 技能内的脚本路径

$S create "学情分析" "护理专业 · 40 份有效答卷"      # 新建（会清空上一次状态）
$S theme dark ;  $S layout 3 20                     # 深色主题 · 3 列网格

$S metric "有效样本" "40份" "" stable                # KPI 卡
$S widget bar      "五维相对位置" "自我认知:46,学习行为:53,目标主动:62"
$S widget progress "情景模拟偏好率" "85"

$S export "看板.html"                               # 写出单文件 HTML
```

其余十三种组件的数据格式见下方表格。

---

## 命令

| 命令 | 说明 |
|------|------|
| `create <title> [desc]` | 新建看板，**清空当前状态** |
| `theme <name>` | `business` / `light` / `dark`（不调用时的默认）/ `corporate` / `startup`。`theme` 不带参数会切成 `light` |
| `layout <cols> [gap]` | 网格列数与间距，默认 `3 20` |
| `metric <name> <value> [change] [dir]` | KPI 指标卡，`dir` 取 `up`/`down`/`stable` |
| `widget <type> <title> <data>` | 添加组件，`type` 见下表 |
| `agg <type> <csv> …` | 读 CSV 自动聚合（含条件占比 `rate`）后添加组件。**支持类型与写法见下节矩阵** |
| `probe <csv>` | 探查 CSV 的字段、类型与可用列 |
| `stats <csv> <列>` | 单列描述统计：均值 / 中位数 / 标准差 / 四分位 |
| `corr <csv> <列1> <列2> …` | 皮尔逊相关矩阵，并自动添加一张发散热力图 |
| `export [filename]` | 读取状态并写出 HTML，默认 `dashboard.html` |
| `reset` | **清空全部状态（含标题）**，之后必须重新 `create` |
| `help` | 查看帮助 |

---

## 组件类型与数据格式

| type | 数据格式 | 渲染为 |
|------|----------|--------|
| `bar` | `标签:数值,标签:数值` | 横向条形图（长度相对本组最大值） |
| `line` | `标签:值,标签:值` 或 `数值,数值,数值`（至少 2 个，可为负） | 折线图，**x 轴显示类目名**，y 轴圆整刻度 |
| `pie` | `标签:数值,标签:数值`（非负） | conic-gradient 环形图 + 图例 |
| `number` | 任意文本（如 `¥1,250,000`） | 大数字卡，第 4 参数为变化值 |
| `progress` | `0`–`100` 的数值 | 进度条 |
| `table` | 表头与各列用**冒号**分隔，行与行之间用**竖线**分隔 | HTML 表格（首段作表头） |
| `scatter` | `x:y,x:y`（x、y 都为数字，至少 2 点） | SVG 散点图 |
| `grouped` / `stacked` | `类目:值1:值2`，第 4 参数写系列名 `语文,数学,英语` | 分组 / 堆叠横向柱状 |
| `area` | `标签:值,标签:值` 或 `数值,数值`（至少 2 个） | 面积图，x 轴同样显示类目 |
| `histogram` | `数值,数值,…`（**原始值**，第 4 参数为分箱数，默认 8） | 直方图（自动分箱） |
| `radar` | `维度:值1:值2`，第 4 参数写系列名 | 雷达图（≥3 个维度） |
| `heatmap` | `行:列:值,行:列:值` | 热力图（第 4 参数写 `div` 则按正负发散配色） |
| `gauge` | `标签:值`（0–100） | 仪表盘，可一次传多个 |
| `funnel` | `阶段:数值,阶段:数值`（至少 2 级） | 漏斗图 |
| `sparkline` | `数值,数值` 或 `标签:值`（≥2） | 迷你趋势线，无轴无网格，配 KPI 用 |
| `bullet` | `标签:实际:目标,标签:实际:目标` | 子弹图：实际条 + 目标竖线 + 三档区间，达成率一目了然 |
| `uptime` | `服务名:0011010;服务名2:99.95` | 可用性条带（0 正常 / 1 降级 / 2 故障） |
| `waterfall` | `项目:±数值,...`，末项标签含「合计」则作总计 | 瀑布：把总量变化拆成谁贡献了多少 |

表格格式的完整写法（围栏代码里竖线无需转义，直接照抄即可）。
**单元格里含冒号**（如 `09:12`、`12:30:05`）时，把列分隔符换成 `::`，否则会被切错列：

```bash
$S widget table "重点关注" "序号:命中组数|34:4|15:3"
$S widget table "事件" "时间::服务::影响|09:12::支付回调::错误率 12%"
```

---

## 从 CSV 自动聚合

不必自己先算好数字。`agg` 直接读 CSV，按维度分组聚合后添加组件：

```bash
$S probe "成绩.csv"                                   # 先看有哪些列可用
$S agg metric  "成绩.csv" -    总分 mean  "总分平均分"  # KPI 卡：全表聚合，维度写 -
$S agg bar     "成绩.csv" 班级 总分 mean  "各班总分平均分"
$S agg pie     "成绩.csv" 班级 -  count   "各班人数"
$S agg line    "成绩.csv" 班级 总分 mean  "各班总分走势"
$S agg scatter "成绩.csv" 语文 数学       "语文×数学"
```

聚合方式：`sum` / `mean` / `count` / `max` / `min`，外加条件占比 `rate`（见下）。只有 `count` 和 `rate` 允许度量列写 `-`（仅限 `metric`）。

### 哪些组件能走 agg

| agg 写法 | 产出 |
|---|---|
| `agg metric <csv> - <度量列> <聚合> [标题]` | 全表聚合为一张 KPI 卡 |
| `agg bar\|pie\|line\|area\|funnel <csv> <维度列> <度量列> <聚合> [标题]` | 按维度分组 |
| `agg grouped\|stacked\|radar <csv> <维度列> <度量1,度量2,…> <聚合> [标题]` | 多个度量合并成多系列 |
| `agg histogram <csv> - <度量列> [分箱数] [标题]` | 对原始值自动分箱 |
| `agg heatmap <csv> <行维度> <列维度> <度量列> <聚合> [标题]` | 双维度交叉聚合 |
| `agg scatter <csv> <x列> <y列> [标题] [点数上限]` | 两个数值列画散点，默认最多 200 点 |
| `agg bar\|line\|area\|gauge\|metric <csv> <维度列> <列> rate <运算符> <阈值> [标题]` | **条件占比（0–100）** |

### 条件占比 `rate`

`rate` 算「满足条件的行占**有效行**的百分比」，输出 **0–100**，可直接喂 `gauge`：

```bash
$S agg gauge  成绩.csv 班级 数学   rate ">=" 60   "各班数学及格率"
$S agg bar    质检.csv 产线 缺陷数 rate "<=" 0    "各产线良品率"
$S agg bar    检验.csv 科室 结果   rate "==" 阳性 "各科室阳性率"
$S agg bar    订单.csv 店铺 状态   rate "==" 已退货 "各店退货率"
$S agg metric 成绩.csv -    数学   rate ">=" 60   "全年级及格率"
```

- 运算符 `>=` `>` `<=` `<` 要求两边都是数值；`==` / `!=` 数值和文本都行。
  **退货率、离职率、阳性率这类状态型指标靠 `==` 表达。**
- **空值和无法比较的值不计入分母**，命令会报告跳过了多少行——分母是「有效行」不是「全部行」，
  这一点与 `mean` 的行为一致。
- **不适用 `pie` 和 `funnel`**（语义矛盾，工具会拒绝）：
  `pie` 要求「各部分合计 100%」，而 rate 的每个类目是**互相独立**的百分比；
  `funnel` 要求「逐级流失的规模」，各级 rate 拼不成漏斗。
  要数量占比就用 `agg pie … - count`，要逐级规模就用 `agg funnel … - count`。
- 不适用 `scatter` / `histogram` / `heatmap` / `grouped` / `stacked` / `radar`
  ——它们的形状不是「类目:百分比」。

### 哪些组件**不**走 agg

它们的语义不是「按维度聚合成一组数值」，硬套 agg 会得到无意义的图：

| 组件 | 为什么 | 怎么办 |
|---|---|---|
| `table` | 要的是逐行明细，不是聚合值 | `widget table` 直接传 |
| `number` | 要的是任意文本（含千分位等格式） | `widget number` 直接传 |
| `progress` | 要的是单个 0–100 值 | 先用 `agg metric` 算出值，再 `widget progress` 传入 |

写错类型时工具会直接说明属于哪一类并给出替代写法。

### 两个格式前提

- **只支持 CSV**（UTF-8，带不带 BOM 都可以）。xlsx 请先另存为 CSV。
- `agg heatmap` 的**行、列都必须是列**（长表）。若数据是宽表（科目是三个列而不是一个列），
  先转成长表再交叉；否则会把「班级 × 每个不同分数」交叉出上百列。
- 列名写错时会提示「找不到维度列」并建议先跑 `probe`。

---

## 统计扩展层 prep.py（超越 bash 的限制）

bash 版只能读单文件 CSV、5 种聚合、2 维交叉。需要下面这些时用 `prep.py`
（基于 pandas，需 `pip install pandas openpyxl`）：

| 需求 | 命令 |
|---|---|
| 几个班的表合成一张 | `python scripts/prep.py merge --inputs 班1.xlsx 班2.xlsx 班3.xlsx --out 全部.csv` |
| 成绩表关联班级信息（班主任、教室） | `python scripts/prep.py join --left 成绩.csv --right 班级信息.csv --on 班级 --out 全.csv` |
| 多级分组（专业 × 班级） | `python scripts/prep.py agg --input x.csv --by 专业,班级 --metric 总分 --how mean` |
| Top-N + 集中度 | `python scripts/prep.py topn --input x.csv --by 班级 --metric 总分 --n 3` |
| 三维透视 | `python scripts/prep.py pivot --input x.csv --index 专业 --columns 年级 --values 人数 --how sum` |
| 同比 / 环比 | `python scripts/prep.py trend --input 收入.csv --date 月份 --metric 金额 --freq M` |
| 描述统计（分位 / 偏度 / 集中度） | `python scripts/prep.py stat --input x.csv --cols 总分` |
| 看文件结构 | `python scripts/prep.py info --input x.csv` |

`prep.py` 还支持 `std` / `median` 聚合（bash 版没有），以及 xlsx 直读、GBK 自动识别。

**关键用法：`--as widget` 直接输出可执行命令**，复制粘贴即可：

```bash
$ python scripts/prep.py rate --input 学情.csv --by 班级 --col 解剖 --op ">=" --val 60 \
    --as widget --widget gauge --title "各班解剖及格率"
$S widget gauge "各班解剖及格率" "护理1班:73.33,护理2班:83.33,护理3班:80"

# 透视直接喂 heatmap
$ python scripts/prep.py pivot --input 学情.csv --index 班级 --columns 状态 --values 总分 --how count --as widget
# 透视直接喂 grouped（多系列，第 4 参数自动带上系列名）
$ python scripts/prep.py pivot --input 学情.csv --index 班级 --columns 状态 --values 总分 --how count --widget grouped --as widget
```

### 常见指标怎么算

| 要什么指标 | 公式 / 命令 |
|---|---|
| 及格率 / 优秀率 | `rate --col 成绩 --op ">=" --val 60`（优秀改 85） |
| 达标率与缺口 | `rate` 出百分比后用 `gauge` 展示，缺口就是 100 − 值 |
| 同比增长 | `trend --freq M`（自动算同比列，需要 ≥13 期数据） |
| 集中度（是否头部垄断） | `topn --n 3` 会打印「前 3 项占总体 x%」 |
| 离散程度 | `stat` 的标准差与四分位距 |
| 加权总分 | 先 `agg` 各科均分，再按权重加权（或 `--how sum` 后除权重和） |
| 多条件占比 | 先 `join` / `merge` 合并出需要的列，再 `rate` |

---

## 输入校验

工具在添加组件时即校验，**不合格的数据当场报错并以 exit 1 退出，不写入状态**：

| 会被拒绝 | 报错提示会给出 |
|---|---|
| `bar`/`pie` 的数值含逗号（如 `A:1,250`） | 逗号是字段分隔符；千分位只在 `number` 组件里可用 |
| 数值不是数字（如 `A:abc`） | 可用格式：整数 `12`、小数 `12.5` |
| `bar`/`pie` 出现负数 | 条形长度/占比对负数无意义；表达增减请用 `line` 或 `metric` 方向参数 |
| `bar`/`pie` 有空分段（`A:1,,B:2`） | 指出具体输入 |
| `line` / `area` / `histogram` 少于 2 个点 | 指出当前个数 |
| `progress` / `gauge` 超出 0–100 | 指出当前值 |
| `heatmap` 不是「行:列:值」三段 | 指出实际段数 |
| `funnel` 少于 2 级 | 指出当前级数 |
| `scatter` 的 x 或 y 不是数字 | 格式 `x:y`，两者都必须是数字 |
| `grouped` / `stacked` / `radar` 某个值不是数字 | 格式 `类目:值1:值2` |
| 未知组件类型 | 列出全部支持的 15 种 |

---

## 故障排查

| 现象 | 原因 | 处理 |
|---|---|---|
| `export` 报「看板为空」 | 状态文件是空的——`reset` 过，或从没 `create` | 先 `create`，再逐条加组件 |
| `export` 报告的字节数很小 | 组件没真正写进状态 | 看它同时报告的「组件数」——为 0 就是没加成功 |
| 终端里中文是乱码 | Windows 控制台是 GBK 代码页，内容本身是 UTF-8 | **不影响产物**，HTML 文件正确，用浏览器打开即正常 |
| `agg` 报「找不到维度列」 | 列名拼写不符，或列名带 BOM / 空格 | 先跑 `probe <csv>` 看真实列名 |
| **明明有该列却报「找不到维度列」** | **CSV 带 UTF-8 BOM**（Excel「另存为 CSV UTF-8」就是这样），首列名变成 `\ufeff班级`。bash 不剥 BOM | 用 `prep.py merge` 转一遍，或用 Python 以 `encoding='utf-8'` 重写该文件 |
| 报「文件不存在」 | 路径写法不对 | 用绝对路径；Windows 路径在 bash 里写成 `E:/tmp/x.csv` |
| 想读 xlsx | bash 脚本只认 CSV | 用 `prep.py info/agg`（支持 xlsx 直读），或先另存为 CSV |
| **所有系列色变透明 / 灰色** | `--dd-s*`（系列色）被间距变量覆盖（曾是 `--dd-s1: 4px`） | 确认 `assets/design.css` 里间距用 `--dd-sp1..6`，系列色用 `--dd-s1..6` |
| **漏斗条形看不见** | 漏斗轨道曾用 `.ftr` 类名，与页脚同名 | v3 已改为 `.ftrk` / `.ffil`；如仍异常，确认没混用旧 CSS |
| **折线 x 轴只有数字没有类目** | 传了纯数值（`1,2,3`） | 改用 `标签:值` 形式；`agg line` 在 v3 已保留标签 |
| `export` 提示「渲染层失败，回退」 | 找不到 Python 3.8+ | 设 `DASHBOARD_PYTHON` 指向可用解释器，或按报错修数据 |
| `grouped` / `radar` 渲染出「缺少系列名」 | 第 4 参数没传系列名 | 补上，如 `"语文,数学,英语"` |
| **表格列错位 / 内容被切开** | 单元格里含冒号（`09:12`、`12:30`），被当成列分隔符 | 把列分隔符写成 `::`：`"时间::服务|09:12::支付回调"` |
| `uptime` 显示 11000110.00% 这类离谱数字 | `0011000110` 全是数字，被误判成百分比 | v3.x 已修（先按状态序列识别）；若仍出现，确认序列长度 ≥5 且只含 0/1/2 |
| 瀑布图多出/少了「合计」行 | 末项标签含「合计/总计/期末/余额」时才会被当作总计 | 想自动追加合计：不写合计行；想自己控制：末项写 `合计:值` |

---

## 交互功能

导出的 HTML 内置一层原生 JS（约 8 KB），**无外部依赖、离线可用**：

| 交互 | 位置 | 说明 |
|------|------|------|
| 悬停查看数值 | `bar` / `line` / `area` / `scatter` / `heatmap` / `funnel` / `bar` 行 | 浮层显示「标签：数值」，自动避开屏幕边缘 |
| 排序切换 | `bar`（≥4 项） | 点右上角按钮循环：原始 → 降序 → 升序 |
| 图例筛选 | `pie` / `grouped` / `stacked` / `radar` | 点图例项把该系列淡出（**不重算比例**，避免误导） |
| 列排序 | `table` | 点表头循环：升序 → 降序 → 原始；数值列按数值比较，文本列按拼音 |
| 搜索过滤 | `table` | 顶部搜索框按整行文本实时过滤 |
| 明暗切换 | 页头右侧胶囊 | 临时切换 `data-theme`，不写回文件 |

**渐进增强**：所有交互都叠加在静态渲染之上。JS 被禁用时，按钮与搜索框不显示，
图表按静态方式完整呈现——不依赖 JS 也能读。

---

## 渲染规则

- **`metric` 恒定渲染为页面顶部的 KPI 条**，与添加顺序无关。
- **`widget` 按添加顺序依次排列**，顺序不可在导出后调整——想控制版面就先规划好添加次序。
- **`bar` 的条形长度是相对本组最大值**，不是绝对量。同一组里 13 会是满格。
- **数字一律等宽对齐**（tabular-nums），这是「可比较」的前提。
- **坐标轴刻度圆整**：v3 用 nice-number 算法，y 轴出现 120/140/160/180 这类值，不会是 178/157/135。
- **kpi 行整行铺满**，不会在 3 列网格里留下 1/3 空白。

### 设计 token（改配色只改这里）

`assets/design.css` 顶部定义全部变量：

```
--dd-accent   唯一强调色              --dd-money   金额 / 正向业务量
--dd-warn     需要注意                --dd-bad     确实出问题
--dd-s1..s6   多系列对比用的低饱和系列色
--dd-ink / --dd-ink2 / --dd-mut / --dd-faint   四级文字
--dd-sp1..sp6 间距阶梯 4/8/12/16/20/28
```

三套主题：`[data-theme="light"]`（默认）/ `dark` / `corporate`。
页面右上角有「切换明暗」按钮，仅影响当前浏览，不改文件。

> ⚠ **不要合并 `--dd-s*` 与 `--dd-sp*`**：这两个名字曾经撞车（系列色被 4px 覆盖），
> 结果所有系列色失效、饼图与分组条全变灰。

### 响应式与打印

- >1240px：按布局给列数；≤1240px：降到 2 列（wall 降到 3）；≤820px：单列
- 打印时自动去掉按钮与阴影，卡片不跨页断开
- `prefers-reduced-motion` 时关闭全部过渡

---

## 状态与配置

每次 `create` / `widget` / `metric` / `theme` / `layout` 都会把这次调用追加到状态文件，
`export` 据此渲染。状态文件位置：

```
$DASHBOARD_BUILDER_DIR/dashboard.state     # 默认 ~/.dashboard-builder/dashboard.state
```

| 变量 | 必填 | 说明 |
|------|------|------|
| `DASHBOARD_BUILDER_DIR` | 否 | 状态目录，默认 `~/.dashboard-builder/` |

---

## 交付前自检

**`export` 成功只说明文件写出了字节，不说明图是对的。** 所以 `export` 会把每个组件的
实际数据打印出来——**要读它**：

```
🔍 内容自检 —— 命令成功不等于图是对的，请核对下面这些值

  [1] KPI     总分达标率 = 25.89%
  [2] gauge   各班数学及格率 → 7 项  24物联网1班:27.94,24计算机1班:7.02,24汽修1班:25.64 …
  [3] pie     单分量饼图 → 1 项  总计:100
        ⚠ 饼图只有 1 个分量 —— 恒为整圆，零信息量。改用 number 或 progress

  ⚠ 有 1 条提醒，先确认数据取对了再交付
```

核对三件事：

1. **组件数对不对** —— 说好 4 个面板，是不是真出来 4 个。
2. **数值是不是你理解的那些** —— 尤其 `agg` / `rate` 算出来的，抽一两个跟源数据对一下。
3. **有没有 ⚠ 提醒** —— 「所有数值相同」「单分量饼图」这两类几乎总是取错列或写错条件。

**自检查不出所有问题。** 它能发现数值异常，但发现不了「配色刺眼」「标签重叠」这类只有
看到才知道的毛病——更发现不了语义矛盾（比如饼图中心显示「合计 108.98%」）。
**能开浏览器就开一次，渲染出来看一眼不可替代。**

## 建板后：主动提报数据洞察

**先交付用户要的面板**，再执行本节。

**MANDATORY**：只要本次建板读过 CSV，就**必须完整读**
[`references/insight-workflow.md`](references/insight-workflow.md)——
它给出「数据特征 → 建议面板」的对照表、原料获取命令和提报格式。
**Do NOT load**：纯手工数字（没用过 `agg`/`probe`/`stats`/`corr`）的看板跳过此步。

**两条硬约束，无论是否读该文件都必须遵守**：

- 洞察是**提议**，不是自作主张——**必须等用户点头才生成**。
- 每条候选都要能指回一个**实际跑出来的数字**，否则不要提。

## 反模式（NEVER）

- **NEVER 把超过 8 个组件塞进一张板。** 人眼一次扫视最多处理 5–7 个信息块，超出的等于没画。
- **NEVER 用 `pie` 表达时间序列。** 扇形没有顺序，读者看不出「上升」还是「下降」。
- **NEVER 拿 `bar` 的长度去比较两个不同面板的数字。** 每组各自相对自己的最大值，两个面板的「满格」可能是完全不同的量。
- **NEVER 在 `bar`/`pie`/`line` 的数值里写逗号。** 千分位只在 `number` 组件里可用——原因见「输入校验」。
- **NEVER 在同一排 KPI 里放没有单位的数字。** `45.7`、`85%`、`13 人` 必须自带单位，否则读者要猜。
- **NEVER 假设 `create` 是追加操作。** 它清空整个状态文件；做第二份看板必须从 `create` 重新开始。
- **NEVER 手工拼 HTML 来代替这个工具。** 它的 HTML 转义与百分比取整误差处理已经验证过，手写基本会漏掉这两件事。
- **NEVER 用 `export` 的「看板已导出」当作成功证据。** 同时看它报告的文件字节数——非 0 才是真的写出来了。
- **NEVER 未经用户同意就把推断出的面板写进看板。** 洞察是**提议**，不是自作主张——用户只说要 4 个面板，你就交付 4 个，其余的先问。
- **NEVER 提报没有数字支撑的洞察。** 「数据看起来不错」不是洞察；「数学及格率 33.8% 而语文 83.1%」才是。每条候选都要能指回一个跑出来的值。
- **NEVER 把「export 成功」当作「图是对的」。** 命令 exit 0 只说明文件写出了字节。有些错误只有**看输出**才会发现：默认值悄悄补上了漏写的参数、语义矛盾的图表组合、字段错位。`export` 的内容自检就是为这件事准备的——**不读它等于没做自检**。
- **NEVER 假设交互能替代信息设计。** 可排序、可筛选只是让读者方便，**回答不了「该看什么」**——那仍然取决于你在「建板前先想清楚三件事」里做的判断。

---

*Powered by BytesAgain | bytesagain.com · 本机改造版 v3.1.0（整合 dashboard-design 设计系统 + pandas 统计层 + 十领域配方库）*
