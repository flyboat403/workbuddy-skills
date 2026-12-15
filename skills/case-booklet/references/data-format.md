# 输入格式说明

输入是一份**案例集合**：书的全局信息 + 若干案例。支持 **JSON**（推荐、字段完整）或 **Markdown**（手写快）。

---

## A. JSON 格式（推荐）

```json
{
  "book": {
    "title": "案例画册（<title> 标签用）",
    "cover": {
      "em": "AI", "rest": "先锋",
      "line2": "未来人才大赛",
      "subtitle": "先进案例实录",
      "year": "2026",
      "english": "AI for Future Talent",
      "tagline": ["真场景", "真 Offer", "真落地"]
    },
    "brands": [
      {"name": "DRW IDEA", "mark": "D"},
      {"name": "飞书", "img": "assets/feishu.png"},
      {"name": "豆包工作", "mark": "豆"}
    ],
    "qr_caption": ["扫描二维码", "了解更多"]
  },
  "cases": [ … ]
}
```

> `book` 整块可省——全缺省时使用上面的默认值，只改 `cover` 里的字即可。
> `brands` 里每项可用 `img`（图片路径）或 `mark`（单字方块标）/ 都不给则取名字首字。

### 案例对象（每项 = 2 页：视觉页 + 分析页）

| 字段 | 必填 | 说明 | 版式位置 |
|---|---|---|---|
`company` | ✅ | 企业名 | 视觉页 logo（无图时显示文字）/ 分析页标题缺省值 |
`title` | ✅ | 提问式标题，用 `｜` 或 `\n` 拆 2 行（也接受数组） | 视觉页大标题 |
`industry` | – | 行业名（4 字内，竖排显示） | 视觉页右上 |
`tags` | – | 标签胶囊数组，如 `["AI+营销推广"]` | 视觉页胶囊 |
`photo` | ✅ | 场景照片路径（建议 3:4 竖图，≥1200px 宽） | 视觉页下半 73% |
`logo` | – | 企业 logo 图（PNG 透明底最佳），无则用 company 文字 | 视觉页 logo |
`logo_color` | – | 文字 logo 的颜色（默认黑） | 同上 |
`tint` | – | 4 套：`peach` / `green` / `blue` / `sky`（旧名 `purple`→sky、`cream`→peach 仍兼容）；缺省按顺序轮换 | 顶部色块（斜切 + 横向渐变） |
`team_name` | – | 团队/方案昵称（`@老板 今天喝什么？`）；缺省用 `company` | 分析页大标题 |
`badge` | – | 右上角徽章文字（`#晋级全国总决赛 40 强`） | 分析页栏眉 |
`platforms` | – | 平台标签数组（`["豆包工作", "飞书妙记"]`） | 分析页胶囊 |
`members` | – | 成员姓名数组 | 分析页署名 |
`portrait` | – | 团队半身像（**去背 PNG**，透明底） | 分析页右上色块内 |
`seen` | ✅ | 「他们看到了什么」正文，`\n` 分段，**≤300 字** | 双栏左栏 |
`solved` | ✅ | 「他们解决了什么」正文，`\n` 分段，**≤300 字** | 双栏右栏 |
`why` | ✅ | 「为什么选他们」正文，`\n` 分段，**≤300 字** | 底部（**棕色字 + 金线，白底**，无底框） |
`why_heading` | – | why 区标题；缺省 `{company}为什么选他们` | why 区标题（金线之上） |
`qr` | – | URL（自动生成二维码）或 图片路径；缺省画斜纹占位 | 右下二维码 |
`photo_prompt` | – | 文生图提示词（agnes / ImageGen 用；缺 `photo` 时生效） | 由 `fetch_assets.py` 生图 |
`photo_query` | – | Pexels 搜索词（英文 2–3 词；缺 `photo` 时生效） | 由 `fetch_assets.py` 搜图 |
`portrait_prompt` | – | 团队人像文生图提示词（可选） | 由 `fetch_assets.py` 生图 |
`figure` | – | **标题旁配图**（分析页右上角，报告类文体用；原书此处是团队人像） | 展示在斜切色块里 |
`figure_prompt` | – | 配图文生图提示词（白底扁平插画最佳，会自动转透明底） | 由 `fetch_assets.py` 生成 `*-figure.png` |

### 报告类文体（可选，不填则沿用案例版式）

案例册的默认文案是「他们看到了什么 / 他们解决了什么 / 为什么选他们」。
**研究报告、白皮书**这类没有"团队、没有案例"的文体，用下面这些字段改写文案与装饰：

| 字段 | 层级 | 说明 |
|---|---|---|
`labels` | book 或 case | 三块栏目标题：`{"seen":"核心判断","solved":"支撑论据","why":"实践启示"}` |
`kicker` | book 或 case | 视觉页顶部那行小字（默认「真场景 + 真 Offer + 真落地」）；book 级设一次即可 |
`emblem` | case | 没有团队肖像/配图时的兜底：分析页右上角大号浅色徽记（如 `1.1`、`序`） |
`figure` / `figure_prompt` | case | 分析页右上角**标题旁配图**（原书此处是团队人像）；白底插画自动转透明 |
`qr_enabled` | book | `false` → 不要二维码，右下角留空，why 区放宽到 81mm |

```json
{
  "book": {
    "labels": {"seen": "核心判断", "solved": "支撑论据", "why": "实践启示"},
    "kicker": "2026 职业教育智能体发展研究报告 · 画册版",
    "qr_enabled": false
  },
  "cases": [{"company": "生态图谱", "emblem": "2.1", "badge": "第二章 · 2.1", ...}]
}
```

> 报告类文体通常**每张图都是原创示意图**（无 photo 可用），`photo_prompt` 写中文 fine（zimage 支持中文）。
> 参见 `scripts/fetch_assets.py --provider zimage`。

也接受 `team` 嵌套写法（`team.name` / `team.members` / `team.platforms` / `team.portrait` / `team.badge`），等价于顶层字段。

### 最小可用案例

```json
{
  "cases": [{
    "company": "示例科技",
    "title": "如何让客服响应从 5 分钟到 30 秒？｜用 Agent 重构一线支持",
    "photo": "assets/case1.jpg",
    "seen": "客户在高峰期等待超过 8 分钟，30% 的会话被放弃。\n知识库散落在 6 套系统里，新人培训要 3 周。",
    "solved": "用检索增强的客服 Agent 接住 70% 高频问题，复杂问题转人工并附上下文摘要。\n首响中位 28 秒，一线人力省下 40%。",
    "why": "不是做问答机器人，而是先改工作流：Agent 生成草稿、人负责拍板。"
  }]
}
```

---

### 封面主视觉（三选一）

| 写法 | 效果 |
|---|---|
`cover.image` | 用**按本书内容生成 / 用户给的图**（整幅铺满 + 左侧白色渐隐保证标题可读）。推荐：配合 `cover.image_prompt` 让 fetch_assets 生图 |
**不写**（默认） | **按本书配色 + 内页斜线母题自动画「斜带」**——换书换配色即换封面，不是固定图 |
`cover.style: "beacon"` | 原书那套固定矢量（棱镜光束 + 四星 + 低模人形）；只在要复刻原封面时显式写 |

`cover.palette` 可覆盖斜带配色（4 个 hex，默认 `["#F7C58A","#A8D8A0","#8CC7EC","#A8B4F0"]`）。

## B. Markdown 格式（手写）

```markdown
---
title: 优秀案例实录
brands: 飞书 | 豆包工作
tagline: 真场景 + 真 Offer + 真落地
---

## 案例 1｜瑞幸咖啡
- 行业：消费零售
- 标签：AI+营销推广
- 标题：如何打造 AI 门店数字员工｜实现智能搭配、导购与运营提效？
- 照片：assets/photo1.jpg
- 人像：assets/team.png
- 团队：@老板 今天喝什么？
- 徽章：#晋级全国总决赛 40 强
- 平台：豆包工作, 飞书妙记
- 成员：王健俊, 林俊衡, 韩广宁
- 二维码：https://example.com/case/luckin

### 他们看到了什么
正文（可多段，空行分段）……

### 他们解决了什么
正文……

### 为什么选他们
正文……
```

Markdown 约定：
- `## ` 开头 = 一个案例；`## 案例 1｜企业名` 或直接 `## 企业名`
- `- 键：值` 为字段；未识别的键当作正文继续
- `### 他们看到了什么 / 他们解决了什么 / 为什么选他们` 三节正文
- 图片也可用 `![照片](path)` / `![人像](path)`
- 不支持 `tint`（自动轮换）与 `logo`（用企业名文字）

---

## C. 图片来源记录（credits）

`fetch_assets.py` 取图成功后会在 `assets/credits.json` 里记下每张图的来源：

```json
[{"company":"晨光咖啡","kind":"photo","provider":"pexels",
  "query":"barista coffee shop counter","photo_id":39784928,
  "photographer":"Iryna Varanovich",
  "page":"https://www.pexels.com/photo/..."}]
```

Pexels 许可允许免费商用、无需署名，但**建议在册子里保留署名或图片页链接**，
至少让用户能追溯来源。生图（agnes / ImageGen）记录里存的是 prompt。

## D. 图片素材建议

| 素材 | 尺寸 | 要求 |
|---|---|---|
场景照片 `photo` | 3:4 竖图，≥1200×1600 px | 会被 `object-fit: cover` 裁切，主体居中偏下 |
团队人像 `portrait` | 透明底 PNG，高 ≥800px | 2–3 人半身，底边齐平（贴色块下沿） |
企业 logo `logo` | PNG 透明底，高 ≥200px | 横版文字标最佳 |
二维码图片 | ≥400×400 px | 也可直接传 URL 自动生成 |
