# 领域指标配方

一句话目的：**不用从零设计**。找到你的领域，照抄「必备指标 + 数据格式 + 命令序列」，
再按需删减。

复用约定：

```bash
S=scripts/dashboard.sh
PY="python scripts/prep.py"
```

指标旁的「必备」是指：**这个领域的读者第一眼就要看它**。次要指标放第二屏。

---

## 1. 电商 / 零售

**核心问题**：今天卖得怎么样？钱花在哪？哪里在漏？

| 指标 | 数据列 | 算法 | 组件 |
|---|---|---|---|
| GMV（成交额） | 订单表 `金额` | `agg metric - 金额 sum` | `metric` |
| 客单价 AOV | 同上 | `agg metric - 金额 mean` | `metric` |
| 转化率 | 访客表 `是否下单` | `agg metric - 是否下单 rate "==" 1` | `metric` |
| 退货率 | `状态` | `rate "==" 已退货` | `metric` ⚠ 越低越好 |
| 品类销量排行 | `品类`, `数量` | `agg bar 品类 数量 sum` | `bar` |
| 渠道占比 | `渠道` | `agg pie 渠道 - count` | `pie`（≤5 渠道） |
| 每日 GMV 趋势 | `日期`, `金额` | `prep.py trend --freq D` | `line` / `sparkline` |
| 转化漏斗 | 各环节人数 | 手填 `阶段:数值` | `funnel` |

**布局**：`classic-strip`（日常看）或 `leaderboard`（品类驱动）

```bash
$S create "电商日报" "全渠道 · 近 30 天"
$S agg metric 订单.csv - 金额 sum "GMV"
$S agg metric 订单.csv - 金额 mean "客单价"
$S agg metric 订单.csv - 状态 rate "==" 已退货 "退货率"
$S agg line   订单.csv 日期 金额 sum "每日 GMV"
$S agg bar    订单.csv 品类 数量 sum "品类销量"
$S agg pie    订单.csv 渠道 - count "渠道构成"
$S widget funnel "下单漏斗" "访问:12000,加购:3400,下单:1800,支付:1620"
```

⚠ 退货率、退款率、成本类是**越低越好**，`metric` 的方向参数要写 `down`。

---

## 2. SaaS / 订阅

**核心问题**：MRR 在涨吗？涨的来自新增还是续费？谁要流失？

| 指标 | 数据列 | 算法 | 组件 |
|---|---|---|---|
| MRR | 订阅表 `月费` | `agg metric - 月费 sum`（仅活跃） | `metric` |
| 新增 MRR / 流失 MRR | `类型`, `月费` | `agg bar 类型 月费 sum` | `waterfall` |
| Churn 率 | `本月是否流失` | `rate "==" 1` | `metric`（越低越好） |
| NDR（净留存） | 期初/期末 MRR | 手工算：期末/期初 | `bullet`（对 100% 目标） |
| 套餐分布 | `套餐` | `agg pie 套餐 - count` | `pie` |
| 客户健康分 | `健康分` | `stat` 分位 | `histogram` |
| 收入构成变化 | 各来源增减 | `±值` 序列 | `waterfall`（最能说明问题） |

**布局**：`control-center`（指标多）或 `classic-strip`

```bash
$S create "SaaS 月度经营" "MRR 与留存"
$S agg metric 订阅.csv - 月费 sum "MRR"
$S agg metric 订阅.csv - 流失率 rate ">" 0 "流失率"
$S widget waterfall "MRR 变化分解" "期初:820000,新签:+96000,升级:+41000,降级:-28000,流失:-63000,合计:926000"
$S widget bullet "各产品线 NDR" "基础版:104:100,专业版:112:100,企业版:118:100"
$S agg pie 订阅.csv 套餐 - count "套餐结构"
```

⚠ **NDR / 续费率这类「越高越好」的比率，用 `bullet` 对 100 打目标位**，比仪表盘更好读。

---

## 3. 运维 / 监控

**核心问题**：现在坏了吗？从什么时候开始坏的？影响多少用户？

| 指标 | 数据列 | 算法 | 组件 |
|---|---|---|---|
| 可用性 | 状态序列 | `服务:0011010` | `uptime` ⭐ |
| 错误率 | `是否 5xx` | `rate "==" 1` | `metric`（>阈值转暖色） |
| P95 延迟 | `耗时ms` | `stat` 的 95 分位 | `metric` |
| 请求量趋势 | `小时`, `QPS` | `agg line 小时 QPS mean` | `line` |
| 错误分布 | `服务`, `错误数` | `agg bar 服务 错误数 sum` | `bar` |
| 事件时间线 | 事件表 | 手填 `table` | `table` |
| 资源水位 | CPU/内存 | `gauge`（0-100） | `gauge` |

**布局**：`status-board`（2 列，事件优先）或 `monitor-grid`

```bash
$S create "服务健康看板" "核心链路 · 实时"
$S metric "可用性" "99.96%" "-0.02pp" down
$S metric "P95 延迟" "186ms" "+12ms" down
$S widget uptime "近 30 天可用性" "api-gateway:0011000010;订单服务:0000000000;支付回调:0002001000;消息队列:0000100000"
$S agg bar 日志.csv 服务 错误数 sum "各服务错误数"
$S widget table "未恢复事件" "时间:服务:影响|09:12:支付回调:3.2%|10:40:消息队列:积压 1.8k"
```

⚠ 运维看板**第一屏必须是「现在是否正常」**，不是趋势图。`uptime` + 事件表优先。

---

## 4. 广告 / 投放

**核心问题**：哪个计划今天要停？钱花得值不值？

| 指标 | 数据列 | 算法 | 组件 |
|---|---|---|---|
| 花费 | `花费` | `agg metric - 花费 sum` | `metric` |
| CPL（线索成本） | 花费/线索数 | `agg metric - 花费 sum` ÷ 线索 | `metric`（越低越好） |
| CTR | 点击/曝光 | `rate` 或手算 | `metric` |
| ROAS | 收入/花费 | 手算 | `bullet`（对目标 ROI） |
| 计划排行 | `计划`, `花费` | `agg bar 计划 花费 sum` | `bar`（带排序） |
| 各渠道对比 | `渠道`,多指标 | `agg grouped 渠道 花费,线索 mean` | `grouped` |
| 预算消耗 | 已花/预算 | `progress` | `progress` |

**布局**：`monitor-grid`（每个计划一格）

```bash
$S create "投放日报" "7 个计划 · 今日"
$S metric "总花费" "¥28,640" "+6.2%" neutral
$S metric "CPL" "¥24.9" "-8.1%" up
$S agg bar 投放.csv 计划 花费 sum "计划花费"
$S agg grouped 投放.csv 渠道 花费,线索 sum "渠道对比" "花费,线索"
$S widget bullet "各计划 ROAS" "秋季拉新:3.2:2.5,老客召回:4.1:3.0,品牌词:6.8:4.0"
```

⚠ 花费、曝光这类**中性量**用 `neutral` 方向，别用红绿——涨不一定是好事。

---

## 5. 财务 / 经营

**核心问题**：钱从哪来、花到哪去、这个月剩多少？

| 指标 | 数据列 | 算法 | 组件 |
|---|---|---|---|
| 收入 / 成本 / 毛利 | 分录表 | `agg metric - 金额 sum` 按科目 | `metric` |
| 毛利率 | 毛利/收入 | 手算 | `metric` |
| 费用构成 | `科目` | `agg pie 科目 金额 sum` | `pie`（≤5） |
| 预算执行 | 已花/预算 | `bullet` | `bullet` ⭐ |
| 收支结余分解 | 各项增减 | `±值` | `waterfall` ⭐ |
| 月度趋势 | `月份`, `金额` | `prep.py trend` | `line` |
| 部门对比 | `部门`, `金额` | `agg bar 部门 金额 sum` | `bar` |
| 应收账款账龄 | `账龄段` | `agg bar 账龄段 金额 sum` | `bar` |

**布局**：`list-detail`（逐项可读）或 `classic-strip`

```bash
$S create "月度经营分析" "2026-11"
$S metric "营业收入" "¥1,280万" "+8.4%" up
$S metric "毛利率" "34.2%" "+1.1pp" up
$S widget waterfall "利润变化分解" "上月利润:186,收入增长:+42,成本上升:-18,费用增加:-9,本月利润:201"
$S widget bullet "部门预算执行" "市场部:92:100,研发部:78:100,运营部:105:100"
$S agg pie 费用.csv 科目 金额 sum "费用构成"
```

⚠ 财务看板要**标注口径**（含税/不含税、本期/累计），否则数字会打架。

---

## 6. 销售 / CRM

**核心问题**：这个月能不能完成？谁的管道最危险？

| 指标 | 数据列 | 算法 | 组件 |
|---|---|---|---|
| 回款 / 签约额 | 合同表 | `agg metric - 金额 sum` | `metric` |
| 目标达成率 | 实际/目标 | `bullet` | `bullet` ⭐ |
| 商机漏斗 | 各阶段 | `阶段:金额` | `funnel` |
| 销售排行 | `销售员`, `金额` | `agg bar 销售员 金额 sum` | `bar`（带排序） |
| 平均成交周期 | `成交天数` | `stat` 中位数 | `metric` |
| 管道健康 | 各阶段金额 | `agg bar 阶段 金额 sum` | `bar` |
| 月度趋势 | `月份` | `prep.py trend` | `line` |

**布局**：`leaderboard`（排行榜驱动）

```bash
$S create "销售月报" "华东大区"
$S widget bullet "各大区达成率" "华东:860:800,华南:640:720,华北:910:850,西南:430:500"
$S agg bar 商机.csv 销售员 金额 sum "个人业绩"
$S widget funnel "商机漏斗" "线索:820,初访:410,方案:226,报价:148,成交:96"
$S agg line 回款.csv 月份 金额 sum "回款趋势"
```

---

## 7. 生产 / 制造

**核心问题**：今天产出多少？良率掉了吗？哪条线在停？

| 指标 | 数据列 | 算法 | 组件 |
|---|---|---|---|
| 产量 | `产出数` | `agg metric - 产出数 sum` | `metric` |
| 良品率 | `是否合格` | `rate "==" 1` | `metric`（低于目标转暖色） |
| 各线良品率 | `产线`, `缺陷数` | `rate "<=" 0` | `gauge`（>3 组自动横向） |
| 停机时间 | `停机分钟` | `agg bar 产线 停机分钟 sum` | `bar` |
| 设备可用性 | 状态序列 | `设备:0011...` | `uptime` ⭐ |
| 缺陷类型分布 | `缺陷类型` | `agg pie 缺陷类型 - count` | `pie` |
| 产量趋势 | `班次` | `agg line 班次 产出数 sum` | `line` |

**布局**：`monitor-grid`（产线阵列）

```bash
$S create "产线日报" "3 条线 · 白班"
$S metric "总产量" "12,480" "+4.2%" up
$S metric "综合良品率" "97.3%" "-0.6pp" down
$S agg gauge 质检.csv 产线 缺陷数 rate "<=" 0 "各线良品率"
$S widget uptime "设备运行状态" "贴片机A:0011100000;注塑机B:0000000100;组装线C:0000000000"
$S agg bar 停机.csv 产线 停机分钟 sum "各线停机"
```

---

## 8. 客服 / 支持

**核心问题**：客户等多久了？谁在积压？问题集中在哪里？

| 指标 | 数据列 | 算法 | 组件 |
|---|---|---|---|
| 工单量 | 工单表 | `agg metric - 工单号 count` | `metric` |
| 首次响应时长 | `首响分钟` | `stat` 中位数 | `metric` |
| 解决率 | `是否解决` | `rate "==" 1` | `metric` |
| SLA 达标 | 各团队 | `bullet` 对目标 | `bullet` ⭐ |
| 积压趋势 | `日期`, 未关单 | `agg line 日期 未关 count` | `line` |
| 问题分类 | `分类` | `agg pie 分类 - count` | `pie` |
| 坐席负载 | `坐席`, `工单数` | `agg bar 坐席 工单数 count` | `bar` |
| 待处理清单 | 明细 | `table` | `table` |

**布局**：`list-detail`（清单是主视图）

```bash
$S create "客服日报" "12 坐席 · 今日"
$S metric "今日工单" "486" "+12%" neutral
$S metric "首响中位数" "8.2 分钟" "-1.4" up
$S metric "解决率" "91.4%" "+2.1pp" up
$S widget bullet "各团队 SLA 达标" "一线:94:95,二线:88:90,技术:96:95"
$S agg bar 工单.csv 坐席 工单号 count "坐席负载"
$S widget table "超时未响应" "工单号:客户:等待|TK-8841:某医院:42分|TK-8852:某学校:38分"
```

---

## 9. 教育 / 教学（本机主场景）

**核心问题**：这批学生整体如何？哪个班/哪门课需要干预？

| 指标 | 数据列 | 算法 | 组件 |
|---|---|---|---|
| 平均分 / 总分 | 成绩表 | `agg metric - 总分 mean` | `metric` |
| 及格率 / 达标率 | `成绩` | `rate ">=" 60` | `metric` |
| 预警人数 | `状态` | `agg metric - 状态 rate "==" 预警` | `metric`（越低越好） |
| 各班对比 | `班级`, `总分` | `agg bar 班级 总分 mean` | `bar` |
| 班级趋势 | `班级` | `agg line 班级 总分 mean` | `line` |
| 成绩分布 | `总分` | `histogram`（看双峰） | `histogram` ⭐ |
| 学科均分 | `班级`,多科 | `agg grouped 班级 语文,数学 mean` | `grouped` |
| 班级×状态 | 交叉 | `prep.py pivot` | `heatmap` |
| 各科及格率 | `班级` | `agg gauge 班级 数学 rate ">=" 60` | `gauge` |
| 重点关注名单 | 明细 | `table` | `table` |

**布局**：`classic-strip` 或 `monitor-grid`

```bash
$S create "护理专业学情" "150 名学生 · 5 门课程"
$S agg metric 学情.csv - 总分 mean "总分均值"
$S agg metric 学情.csv - 总分 rate ">=" 330 "达标率"
$S agg bar   学情.csv 班级 总分 mean "各班总分均值"
$S agg gauge 学情.csv 班级 解剖 rate ">=" 60 "各班解剖及格率"
$S widget histogram "总分离散" "282,301,318,325,334,341,349,352,358,361,366,369,373,377,381,385,392"
$PY pivot --input 学情.csv --index 班级 --columns 状态 --values 总分 --how count --as widget
```

⚠ 教育的坑在**口径**：均分用「总分均值」还是「各科均分的均值」结果不同；
及格线 60 还是 60%（五级制）；「达标率」的分母是全部人还是有效答卷。建板前先问清。

---

## 10. 研发 / 项目

**核心问题**：这周交付了什么？质量在变好还是变差？

| 指标 | 数据列 | 算法 | 组件 |
|---|---|---|---|
| 完成故事点 | 迭代表 | `agg metric - 点数 sum` | `metric` |
| 交付速率趋势 | 各迭代 | `agg line 迭代 点数 sum` | `line` |
| 缺陷密度 | 缺陷/千行 | 手算 | `metric` |
| 缺陷趋势 | `日期`, 缺陷数 | `agg line 日期 缺陷 count` | `line` |
| 各模块缺陷 | `模块` | `agg bar 模块 缺陷 count` | `bar` |
| 迭代目标达成 | 各团队 | `bullet` | `bullet` ⭐ |
| 构建稳定性 | 状态序列 | `流水线:0011...` | `uptime` ⭐ |
| 待修缺陷清单 | 明细 | `table` | `table` |

**布局**：`control-center`

```bash
$S create "研发看板" "Sprint 24 · 3 个团队"
$S widget bullet "各团队迭代达成" "支付:42:40,账户:36:40,风控:28:30"
$S agg line 迭代.csv 迭代 点数 sum "交付速率"
$S widget uptime "CI 流水线近 20 次" "主干:0011000111;预发:0000001100"
$S agg bar 缺陷.csv 模块 缺陷数 count "模块缺陷分布"
```

---

## 通用原则（跨领域）

1. **越低越好的指标**（退货率/流失率/成本/延迟/缺陷）：`metric` 方向写 `down`，涨了才显示红色
2. **中性量**（花费/曝光/工单量）：方向写 `neutral`，涨跌都灰——涨不一定是坏事
3. **比率对目标**：达成率类用 `bullet`（目标线在图上），比 `gauge` 更能说明"差多少"
4. **变化归因**：任何"这个月为什么变了"，用 `waterfall`，比堆叠柱清楚得多
5. **持续状态**：任何"最近 N 天有没有出问题"，用 `uptime`，比折线图一眼看得清
6. **迷你趋势**：KPI 卡旁的 30 天形状用 `sparkline`，不占空间但信息密度高
