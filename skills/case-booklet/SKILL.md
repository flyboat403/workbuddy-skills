---
name: case-booklet
description: 把一份案例文档（JSON 或 Markdown）按 126×180mm B6 开本版式排成成品——封面 + 每个案例双页（左视觉页大图 / 右分析页双栏文字）+ 封底，输出单文件 HTML 或 PDF。在用户要做「案例集、案例手册、案例画册、优秀案例实录、先进案例汇编、double-page case booklet」、或要把「研究报告、白皮书、行业分析报告」按画册/书册排版、或提到「按 AI 先锋未来人才大赛那套版式做」「案例文档排版成册」「企业案例画册」「报告排成 B6 小册子」时使用。
version: 1.2.0
---

# 案例画册（case-booklet）

**把一份「案例集合」文档变成 126×180mm 的 B6 案例画册**：封面 + 每个案例 2 页
（左=视觉页、右=分析页）+ 封底，输出**单文件 HTML**（可离线打开）或 **PDF**（矢量、可印刷）。

版式规范来自对《AI先锋未来人才大赛先进案例实录》(78 页 · 126×180mm) 的整本实测：
页幅、色值、字高、栏宽、边界位置都是量出来的，不是估的。详见
[references/layout-spec.md](references/layout-spec.md)。

---

## 加载指引（先看这里）

| 你要做的事 | 必须先读 | 不要读 |
|---|---|---|
写 / 改 `cases.json`（字段、Markdown 约定、素材尺寸） | [references/data-format.md](references/data-format.md) | layout-spec.md |
改版式、调字号、改坐标 / 加新页型 | [references/layout-spec.md](references/layout-spec.md)（全部实测值） | data-format.md |
只出图不改版式（跑 build.py） | 本文件够用 | 两个 reference 都不用读 |

`scripts/` 是执行器，**不要手改**；改样式只动 `assets/casebook.css`。

### 动手前先问三句（走错分支会白做）

1. **这是「案例实录」还是「研究报告 / 白皮书」？** → 案例走默认字段（`company/title/photo/seen/solved/why`）；报告走「报告类文体」那组字段（`labels / kicker / figure / emblem / qr_enabled`）。判定看有没有「团队、平台、晋级徽章」——有就是案例。
2. **每页文字大概多少字？** → 先按每栏 12–16 行（≈250–300 字）估算；明显不到 ~150 字/栏就会留白偏多，交给自动放大档；超过 300 字先删，不要指望缩字。
3. **图从哪来？** → 有真实场景就用 Pexels 真实照片（可信度最高）；报告 / 概念型没有真实照片，用 zimage 文生图；报告页右上角配图（`figure`）要**白底扁平插画**——它会被自动转透明叠在色块上。

---

## 四步做完

### 1. 准备输入

写一份 `cases.json`（或手写 `cases.md`）。最小结构：

```json
{
  "cases": [{
    "company": "示例企业",
    "title": "如何让客服响应从 5 分钟到 30 秒？｜用 Agent 重构一线支持",
    "photo": "assets/case1.jpg",
    "seen": "……他们看到了什么……",
    "solved": "……他们解决了什么……",
    "why": "……为什么选他们……"
  }]
}
```

必填只有 6 个字段：`company` `title` `photo` `seen` `solved` `why`。
其余（行业、标签、团队名、平台、成员、人像、二维码、色调、徽章）可选。
完整字段表见 [references/data-format.md](references/data-format.md)。

### 2. 取图（缺 photo 时）

`photo` 没有图？不要用占位图交付——跑取图脚本（详见下方「图片从哪来」）：

```bash
python scripts/fetch_assets.py cases.json --plan          # 看缺哪些图
python scripts/fetch_assets.py cases.json --provider pexels --out-dir assets
python scripts/fetch_assets.py cases.json --update cases.filled.json
```

### 3. 出图

```bash
# HTML（单文件，离线可看）
python scripts/build.py cases.json -o out/book.html

# HTML + PDF
python scripts/build.py cases.json -o out/book.html --pdf

# 图片内嵌 base64（一个 html 拎走）
python scripts/build.py cases.json -o out/book.html --embed

# 只体检，不生成
python scripts/build.py cases.json --check
```

输出页数 = `1 + 案例数×2 + 1`；页面实测 126.0 × 179.9 mm；PDF 由 Chrome/Edge 无头打印，
向量输出（文字可选中）。

### 4. 交付前必看

跑一次 `--check` 或看构建日志里的 `[fit]`：

- `[fit] 自动收缩（文本偏长）: 1:tight` → 系统自动缩小了字号，**可以接受**
- `[fit] 自动放大（留白偏多）: 2:loose` → 正文太短、留白太多，系统自动放大字号填满（正常）
- `[fit] ⚠ 案例 1 缩到最小档仍超版心，请删减` → **必须删字**，否则溢出
- 逐页翻一遍成品：颜色、人像是否去背、照片是否裁切得当

---

## 版式速查（照此对齐原书）

> 只列最常用的几项；**完整实测值（坐标 / 色值 / 渐变 / 曲线）在
> [references/layout-spec.md](references/layout-spec.md)——改版式、调字号前必读它，别凭这张表猜**。

| 项 | 规格 |
|---|---|
页幅 | **126 × 180 mm**（实测 126.0 × 179.9 mm） |
结构 | `封面 → (视觉页 → 分析页) × N → 封底` |
视觉页顶块 | 横向渐变，**下沿是一条斜线**（左 86.4 → 右 64.2mm，斜率 −0.185）；照片顶边沿同一条斜线裁切 |
分析页顶块 | 横向渐变（**4 套色系**轮换），**下沿斜线**（左 65.4 → 右 43.2mm）；左边起于竖条内缘 x=6mm |
跨页竖条 | 宽 **5.9mm** `#5F5F5F`（视觉页右缘 / 分析页左缘 镜像成中缝），**顶端是 S 曲线**（页缘侧 27.1mm → 内缘侧 34mm） |
双栏 | 版心 100.2mm = **47 + 6.6 + 47** mm；左 15.5mm / top 65.0mm |
字级 | 标题 16.5pt/900 → 栏题 7.6pt/800 → 正文 **7.2pt / 行距 4.23mm**；why 6.7pt **棕色 `#7C652F`** |
页边距 | 左 16.1mm（让位竖条）/ 右 9.7mm（故意不对称） |
页眉页脚 | **全无**（无页码） |

字体：`Noto Sans SC` → 缺则回退 苹方 / 微软雅黑 / 思源黑体。靠字重（900/800/600/400）分层。
装饰（金色人形图标、胶囊、QR、斜带封面）全部 CSS/SVG 实现，无需素材；原书那套固定矢量（棱镜光束 / 四星 / 低模人形）只在 `cover.style:"beacon"` 时才用。

## 文字容量（关键）

> 分析页三个板块有**双向自动档**：太长自动缩、太短自动放大。**每段 ≤300 字**是硬上限。

| 板块 | 建议上限 | 超出后 |
|---|---|---|
`seen` / `solved` | 300 字（每栏约 12–16 行） | 自动收缩：dense **6.6pt** → tight **6.05pt** → micro **5.6pt** |
`why` | 300 字 | 同上（why-body：6.2 → 5.8 → 5.4pt） |
标题 | 30 字（2 行内） | 拆行处理，3 行会压到胶囊 |

自动档由**无头浏览器实测**驱动（构建时逐个分析页量 `why` 底边、两栏底部、与 QR 重叠）：
- 溢出 → 该页加收缩档（最多 3 档）；两栏底与 why 顶留白 > 8mm → 该页加放大档 **loose 7.8pt → loose2 8.3pt**（溢出页逐页回退，不会为了放大把页面撑爆）
- 日志读法：`[fit] 自动收缩（文本偏长）: 1:tight` / `[fit] 自动放大（留白偏多）: 2:loose` → **都正常，不用管**
- `[fit] ⚠ 案例 1 缩到最小档仍超版心，请删减` → **必须删字**，再缩字会小到读不清
- 找不到浏览器时自动跳过探测（控制台会提示），此时要自己量一眼留白

## 反模式（都是踩过的坑）

| 别做 | 为什么 / 正确做法 |
|---|---|
分析页顶部胶囊放 3 个 | 一行只放得下 2 个（原书就 2 个）——3 个会换行压到成员署名行。代码已强制 `max_n=2` |
白底插画直接塞进 `figure` | 白底会在渐变块上露白框、盖住胶囊 → `fetch_assets.py` 自动 `make_white_transparent()` 转透明 PNG（手工放图时也先转透明） |
封面写死一张固定图 | 封面默认是「本书配色 + 斜线母题」自动生成的斜带（换书换色即换封面）；要给图才写 `cover.image`，要复刻原书固定矢量才写 `cover.style:"beacon"` |
封面标题里的 `AI` 用渐变文字 | 无头打印会把 `background-clip:text` 渲成色块 → 用实色（`#6C7BF4` 斜体） |
用「打印为 PDF」手动打印 | Chrome 会加页眉页脚 → 用 `--pdf`（已带 `--no-pdf-header-footer`） |
留占位图交付 | 内容图必须来自内容（用户图 > 真实照片 > 生图）；`--plan` 会把缺图列出来 |

## 图片从哪来（素材获取）

两类图，**处理方式完全不同**：

| 类别 | 内容 | 来源 |
|---|---|---|
**设计元素** | 封面斜带 / 金色人形图标 / 胶囊 / 色块 / 竖条（+ `beacon` 风格才用的光束/四星/低模人形） | **SVG + CSS 直接画**，不需要、也不该用照片 |
**内容图** | `photo` 场景照片、`portrait` 团队人像、`figure` 标题旁配图、`logo`、`cover.image` 封面主视觉 | **必须来自内容**：用户给图 → 搜真实照片 → 生图。**禁止留占位图交付** |

### 四条取图路径

> 本机实测：`PEXELS_API_KEY` 存在注册表 `HKCU\Environment`（**沙箱 bash 里 env 为空**，
> 脚本会自动回退读注册表）；Pexels API 要求带 User-Agent（脚本已带 `Mozilla/5.0`，
> 否则 403）；Pexels 网页本身反爬（403），只走 API。

```bash
# 0) 先看缺什么图
python scripts/fetch_assets.py cases.json --plan

# 1) Pexels 搜真实照片（最贴合"案例实录"，可商用）
python scripts/fetch_assets.py cases.json --provider pexels --out-dir assets
#    ↑ 需 PEXELS_API_KEY（环境变量 或 Windows 注册表 HKCU\Environment 均可，
#      到 https://www.pexels.com/api/ 免费申请）

# 2) zimage 文生图（ModelScope Qwen-Image，免费约 500 张/日，中文提示词友好）
python scripts/fetch_assets.py cases.json --provider zimage --out-dir assets
#    ↑ 需 zimage-cli 技能 + MODELSCOPE_API_KEY（约 20 秒/张）

# 3) agnes-ai 文生图（国内站 api.agnes-ai.cn，需 AGNES_CN_API_KEY）
python scripts/fetch_assets.py cases.json --provider agnes --out-dir assets

# 4) 内置 ImageGen（agent 侧调用，按张计费）
python scripts/fetch_assets.py cases.json --provider imagegen --out-dir assets
#    → 输出 assets/imagegen-plan.json（每条的 prompt + 3:4 + dest）
#    → 逐条调 ImageGen（aspect_ratio=3:4，output_dir=assets）后回填

# 5) 回填路径，生成 cases.filled.json
python scripts/fetch_assets.py cases.json --update cases.filled.json
```

**优先级**：用户已有图 > Pexels 真实照片 > 文生图（zimage / agnes / ImageGen）。
理由：这是"案例实录"，真实照片的可信度与版权清晰度都高于 AI 生成图。
**研究报告 / 概念型**内容无真实照片可搜，直接用文生图（zimage 最省事）。

### 给案例加"生图/搜图"字段

```json
{
  "company": "晨光咖啡",
  "photo_prompt": "A bright modern coffee shop interior, two baristas at a wooden counter, warm morning sunlight, candid",
  "photo_query": "coffee shop barista counter",
  "portrait_prompt": "studio half-body portrait of three young professionals, plain white background"
}
```

- `photo_prompt` → 文生图用（zimage / agnes / ImageGen）；缺失时**退回用 `photo_query`**
- `photo_query` → Pexels 搜索词（英文 2–3 个词最准）；缺失时用 `company` 名搜
- `portrait_prompt` → 团队人像文生图（可选；透明底 PNG 最佳，纯色底可用 `mix-blend-mode:multiply` 近似）
- `figure_prompt` → 标题旁配图文生图（**白底扁平插画最佳**，脚本自动转透明 PNG）
- `book.cover.image_prompt` → 封面主视觉文生图（不写 `cover.image` 才用；输出 `assets/cover-art.jpg`）
- 字段为空、且图路径不存在时，`--plan` 会把它列为「待取图」（含 `C 封面`）

### 降级链（key 缺失 / 网络不通时）

| 情况 | 脚本行为 | 你该做的 |
|---|---|---|
`PEXELS_API_KEY` 未设 | 打印「未设置 PEXELS_API_KEY」并失败 | 去 pexels.com/api 申请（免费），或改用 agnes/ImageGen |
`AGNES_CN_API_KEY` / `AGNES_API_KEY` 均未设或不可达 | 打印失败原因（含 SSL/连接错误） | 换 provider；或稍后重试 |
ImageGen 未授权 | 调用被拒 | 换 provider；或让用户在设置里授权 |

> 三条路都不可用时**不要静默失败**：明确告诉用户缺哪张某图，并说明需要 key / 授权。

## 素材准备

- `photo`：3:4 竖图，≥1200px 宽；会被 `object-fit: cover` 裁切
- `portrait`：**透明底 PNG**，2–3 人半身，底边齐平（贴在色块下沿）
- `logo`：透明底 PNG 或省略（省略→企业名当文字 logo）
- `qr`：给 URL 会自动生成二维码（需 `segno`，缺了画占位斜纹）

## 报告类文体（可选改造）

默认版式按「案例」写文案（他们看到了什么 / 他们解决了什么 / 为什么选他们）。
**研究报告、白皮书**没有团队与案例，用这些可选字段改写文案、配图与封面：

| 字段 | 层级 | 作用 |
|---|---|---|
`labels` | book | 三块栏目标题，如 `{"seen":"核心判断","solved":"支撑论据","why":"实践启示"}` |
`kicker` | book | 视觉页顶部小字（默认「真场景 + 真 Offer + 真落地」） |
`emblem` | case | 无团队肖像/配图时的兜底：分析页右上角大号浅色徽记（`1.1` / `序`） |
`figure` / `figure_prompt` | case | **标题旁配图**：分析页右上角（原书此处放团队人像）；白底插画自动转透明底 |
`qr_enabled` | book | `false` 则不要二维码，右下留空、why 区放宽到 81mm |
`cover.image` / `cover.image_prompt` | book | 封面主视觉用「按内容生成 / 用户给的图」（整幅铺满 + 左侧白渐隐）。**不写则自动用斜带封面** |
`cover.style: "beacon"` | book | 只在要复刻原书那套固定矢量（棱镜光束 + 四星 + 低模人形）时才写 |
`cover.palette` | book | 斜带封面配色（4 个 hex），默认 `["#F7C58A","#A8D8A0","#8CC7EC","#A8B4F0"]` |

## 依赖

| 用途 | 需要 | 没有时 |
|---|---|---|
渲染 HTML | Python 3.9+（标准库足够） | — |
自动收缩/放大 + 导出 PDF | Chromium / Chrome / Edge（`CASEBOOK_BROWSER` 可指定路径） | 跳过自动档位探测；PDF 需手动打印 |
取图后处理（缩放 / 裁切 / **白底转透明**） | `pip install pillow` | 图不裁不缩、`figure` 不转透明（白底会露白框） |
二维码 | `pip install segno` | 画占位纹 |
封面「beacon」风格（可选） | `pip install scipy` + `numpy` | 该风格不显示低模人形；默认斜带封面不需要 |
校验页面尺寸（可选） | `pip install pymupdf` | 跳过尺寸回读 |
取图：Pexels | `PEXELS_API_KEY` | 改用 zimage / agnes / ImageGen |
取图：zimage | `zimage-cli` 技能 + `MODELSCOPE_API_KEY` | 改用 Pexels / agnes / ImageGen |
取图：agnes 文生图（国内站） | `AGNES_CN_API_KEY` | 改用 Pexels / zimage / ImageGen |

## 常见问题

| 现象 | 原因 / 处理 |
|---|---|
PDF 页数或尺寸不对 | 不要用「打印为 PDF」手动打印（会加页眉页脚），用 `--pdf`（已带 `--no-pdf-header-footer`） |
人像有白边/发灰 | 素材不是透明底 PNG；去背后再传，或用 `mix-blend-mode:multiply` 的浅色底近似 |
照片被裁掉主体 | 换成 3:4 竖图，主体放在画面下 2/3 |
文字溢出页面 | 看 `[fit]` 日志；`⚠` 就删到 300 字内 |
Markdown 中文名解析怪 | `## 案例 1｜企业名` 这种写法受支持；也可直接 `## 企业名` |
想换色块颜色 | JSON 里给 `tint`（**4 套** `peach / green / blue / sky`；旧名 `purple`→sky、`cream`→peach 仍认）；或改 `assets/casebook.css` 里 `TINTS` 对应的 `--ta/--tb`（分析页）与 `--va/--vb`（视觉页）渐变端色 |
分析页右上角空了 | 没有 `figure` / `portrait` 时只放 `emblem` 徽记；要图就补 `figure`（白底插画会自动转透明） |
想换封面样子 | 默认是自动斜带；给 `cover.palette` 换 4 个色，或给 `cover.image` 用生成图；`cover.style:"beacon"` 才是原书固定矢量 |

## 资源

- [references/layout-spec.md](references/layout-spec.md) — 版式规范（全部实测数值、色值、元素坐标）
- [references/data-format.md](references/data-format.md) — 输入字段表、Markdown 约定、素材尺寸
- [assets/casebook.css](assets/casebook.css) — 样式表（改配色/字号只动这里）
- [scripts/build.py](scripts/build.py) — 构建器（解析 → HTML → 可选 PDF）
- [scripts/fetch_assets.py](scripts/fetch_assets.py) — 素材获取（Pexels / zimage / agnes / ImageGen）+ 封面图 + 白底转透明
- [examples/](examples/) — 可直接跑的示例输入（JSON + Markdown；`build.py examples/cases.json -o out.html` 可跑通）

## 适用与边界

- 这是**版式引擎**，不是内容生成器：正文（seen / solved / why）由用户文档提供，不编造
- 版式是**还原**而非版权：只借用《先进案例实录》的版面参数与视觉语法，不复制其任何
  图片、文字、logo 或品牌标识
- 单页内没有交互（它是印刷品版式）；HTML 版在屏幕上按页居中显示、可 ctrl+P → 存 PDF
