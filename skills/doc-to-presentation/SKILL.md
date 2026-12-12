---
name: doc-to-presentation
description: "将Word(.docx)或PDF文档转化为16:9专业PPTX演示文稿，自动分析文档结构、智能匹配16种版式、从11套主题中选择配色、生成HTML预览并输出可编辑PPTX文件。使用场景：(1) 用户需要将.docx或pdf文档做成PPT，(2) 用户上传文档并说'生成演示文稿'或'做成PPT'，(3) 用户从汇报材料/论文/报告要求生成幻灯片，(4) 用户说'把这个文档做成演示文档'。触发关键词：文档转PPT、docx转pptx、pdf转ppt、生成演示文稿、做成PPT。"
version: 2.0.0
---

# 文档转PPTX演示文稿

## 概述

将 Word 文档（.docx）或 PDF 文档转化为专业的 16:9 PPTX 演示文稿。自动分析文档结构、提取层次化内容、设计配色方案、搜索配图、生成 HTML 预览，最后输出可编辑的 PPTX 文件。

> ⚠️ **生成 PPTX 前务必阅读** [`AGENTS.md`](AGENTS.md) — 包含 3 条静默文件损坏陷阱（颜色 # 前缀、对象复用变异、中文引号解析错误），以及图片防变形规则和输出验证步骤。这些是踩坑经验，忽略任何一条都可能导致生成的 PPTX 文件无法打开。

## 触发关键词

- "把文档做成PPT"
- "从文档生成演示文稿"
- "将汇报材料转为PPT"
- "文档转演示文档"
- "docx转pptx"
- "pdf转ppt"

## 工作流程

### 第一步：读取并分析文档

> **MANDATORY — READ ENTIRE FILE**：[`references/doc-reading.md`](references/doc-reading.md)。包含 DOCX/PDF 读取命令（markitdown → python-docx/PyMuPDF 降级链）、大纲规划模板和文档读取降级策略。

规划演示文稿大纲：封面页 → 目录页 → 章节分隔页 → 内容页 → 总结/展望页。

**智能版式匹配：** 在分析文档内容时，检测以下特征信号，自动为每页推荐最佳版式：

**结构信号（必中）：**
| 文档信号 | 推荐版式 |
|---------|---------|
| 标题后紧跟「一、」「二、」等章节编号 | 目录页 + 章节分隔页 |
| 章节标题 + 3-6 个要点列表 | 左右分栏内容页 |
| 章节标题 + 4 个子项，每项有标题+描述 | 2x2 网格页 |

**关键词特征检测（命中时替换默认版式）：**
| 关键词/模式 | 替换版式 |
|------------|---------|
| 年份序列（2020→2021→2025）、「第一阶段」「步骤一」 | 时间轴页 |
| 「相比」「对比」「现状/目标」「优势/劣势」配对 | 对比页 |
| 纯数字连续出现（XX万元、XX人次、XX%） | 大数字突出页 |
| 引用块、破折号开头、「——XXX」 | 引用强调页 |
| 表格数据（多行多列结构化内容） | 数据表格页 |
| 「第一步/第二步/第三步」等步骤编号 | 流程步骤页 |
| 两段并列无其他元素 | 双栏文本页 |
| 3 个并列子项 | 三列卡片页 |
| 图片较小（横图宽<3"）、文字较多 | 图文混合页 |

**文档读取降级策略：**

| 失败场景 | 降级方案 |
|---------|---------|
| markitdown 未安装或解析失败 | 降级到 python-docx（.docx）或 PyMuPDF（.pdf）逐段读取 |
| PDF 为扫描件无文本 | 跳过该文档，提示用户提供可提取文字的 PDF |
| 文档完全无结构化标题 | 按段落长度分页：每 3-5 个段落合并为 1 页内容页 |

分析完成后输出**版式建议表**：
```
| 页码 | 内容模块 | 推荐版式 | 理由 |
|------|---------|---------|------|
| 1 | 封面 | 封面页 | 文档标题 |
| 2 | 提纲 | 目录页 | N个章节 |
| 3 | 第一章分隔 | 章节分隔页 | 结构信号 |
| 4 | ... | ... | ... |
```

> **✅ 检查点 1 — 规划完成**：确认版式建议表中每一页都有明确的版式类型和内容来源。如有未决策的页，回到结构分析补充。

### 第二步：设计配色方案

从 `references/themes/` 目录选择预设主题（共 11 套）：

**基础主题（3 套）：**
| 文件 | 名称 | 主色 | 适用场景 |
|------|------|------|----------|
| `culture.json` | 文化/教育/政务 | `7A1A1A` 深红+`C4933C` 金 | 文化传承、教育汇报、政务公文 |
| `business.json` | 金融/商务/科技 | `1E2761` 藏青+`FFB703` 琥珀 | 商业计划、金融报告、科技展示 |
| `modern.json` | 互联网/创业 | `1A1A2E` 深黑+`E94560` 玫红 | 创业路演、产品发布、通用汇报 |

**专项主题（8 套，从 ppt-master 继承）：**
| 文件 | 名称 | 主色 | 适用场景 |
|------|------|------|----------|
| `academic_blue.json` | 学术答辩 | `003366` 深蓝+`CC0000` 红 | 论文答辩、科研汇报、课题申报 |
| `government_blue.json` | 政务科技 | `0050B3` 科技蓝+`00B4D8` 青 | 政府项目、科技规划、重点工程 |
| `medical.json` | 医学健康 | `0066B3` 医疗蓝+`FF6B35` 橙 | 医学报告、病例讨论、健康讲座 |
| `pixel_retro.json` | 极客游戏 | `39FF14` 霓虹绿+`FF2E97` 粉 | 技术分享、产品发布、极客演讲 |
| `psychology.json` | 心理人文 | `2E5C8E` 蓝+`3D8B7A` 绿 | 心理培训、人文讲座、咨询分享 |
| `finance.json` | 金融银行 | `C8152D` 金融红+`2175D9` 蓝 | 金融方案、银行提案、客户汇报 |
| `cqu_blue.json` | 高校教育 | `006BB7` 校徽蓝+`D4A84B` 金 | 高校答辩、教学汇报、学术交流 |
| `catarc_blue.json` | 企业工程 | `004098` 企业蓝+`CC0000` 红 | 工程报告、产业汇报、企业宣传 |

**智能主题匹配规则：**
| 文档特征 | 推荐主题 |
|---------|---------|
| 党建、政务、公文、政府 | `government_blue` 或 `government_red`（SKILL.md 中 culture 也可用） |
| 论文、答辩、期刊、课题 | `academic_blue` |
| 医院、临床、护理、病例 | `medical` |
| 心理咨询、培训、人文讲座 | `psychology` |
| 银行、投资、金融产品 | `finance` |
| 大学、学院、教务处、教研室 | `cqu_blue` |
| 工程报告、产业规划、企业 | `catarc_blue` |
| 游戏、编程、黑客、极客 | `pixel_retro` |
| 默认（无明确特征） | 文档长度 < 5 页 → `modern`；公文语气 → `culture`；商务语气 → `business` |

每个主题 JSON 均包含 14 个颜色令牌（primary/primaryDark/accent/secondary/bg/dark/text 等）和 `typography` 字号层次（h1-h4 + body + caption + emphasis）。

> **✅ 检查点 2 — 配色确定**：确认选定的主题文件存在且与文档场景匹配。用 `head -5 references/themes/<主题>.json` 快速验证 JSON 格式正常。

### 第三步：搜索配图（Pexels）

> **Before searching images, ask yourself:**
> - 哪些页面真正需要配图增强传达效果？（封面、章节开篇、数据对比页优先；流程页和纯文字页可跳过）
> - 哪些页面可以用排版本身（颜色分区、字体对比、间距节奏）传达信息，不需要配图？
> - 配图风格（色调、构图、主题）是否与所选主题一致？

```python
import requests, json
API_KEY = "YOUR_PEXELS_API_KEY"
headers = {"Authorization": API_KEY}
params = {"query": "中文关键词的英文翻译", "per_page": 5, "orientation": "landscape"}
r = requests.get("https://api.pexels.com/v1/search", headers=headers, params=params)
```

为每页内容匹配 1-2 张配图，记录 `src`（large2x 分辨率）和 `photographer` 用于署名。

**配图失败降级策略：**

| 失败场景 | 降级方案 |
|---------|---------|
| Pexels API 429 限流 | 等待 60s 后重试 1 次；仍失败则降级 |
| Pexels 无搜索结果 | 用更宽泛的英文关键词重试 1 次；仍无结果则降级 |
| 无 API Key 或全部失败 | 用主题 `accent` 色纯色矩形（带 15% 透明度）替代配图位置 |
| 单页配图加载超时 | 跳过该页配图，使用主题 `secondaryLight` 色块 + 居中大号 Unicode 图标 |

### 第四步：计算图片显示尺寸（防止变形）

从 Pexels 获取图片后，先下载并获取原始尺寸，再计算正确的显示尺寸：

```python
from PIL import Image
from io import BytesIO

# 右侧图片区域尺寸（标准内容页布局）
area_w, area_h = 4.8, 5.625   # 单位：英寸
area_ratio = area_w / area_h   # ≈ 0.853

img = Image.open(BytesIO(response.content))
img_ratio = img.width / img.height

if img_ratio >= area_ratio:
    # 横图：按高度适配
    display_h = area_h
    display_w = area_h * img_ratio
else:
    # 竖图：按宽度适配
    display_w = area_w
    display_h = area_w / img_ratio

# 居中偏移
offset_x = (area_w - display_w) / 2 + 5.2  # +5.2 是右栏起始位置
offset_y = (area_h - display_h) / 2
```

关键原则：
- **始终使用 `contain` 模式** `sizing: { type: "contain", w: display_w, h: display_h }`
- 不要使用 `cover` 模式，可能在某些渲染器中导致变形
- 上下或左右的空余区域用深色背景填充

### 第五步：生成 HTML 预览页面

> **Before generating HTML, ask yourself:**
> - 有哪些版式需要在预览中展示？（对照第一步的版式建议表）
> - 哪些关键内容/数据需要在预览时验证排版效果？
> - 是否每个章节至少有一页代表？

创建 16:9 比例的 HTML 页面，每页幻灯片以单独 `<div>` 呈现，支持键盘/按钮翻页浏览。参考 `references/preview_template.html` 的 CSS 布局结构适配当前文档内容。

> ⛔ **检查点 3 — 生成就绪（BLOCKING）**：逐一确认 (a) 版式建议表完整 (b) 主题文件已选定 (c) 每页配图 URL 或降级方案已确定 (d) 图片尺寸已计算。**如有任一项未完成，必须回到对应步骤补齐，不得跳过直接生成 PPTX。**

### 第六步：生成 PPTX 演示文稿

> **MANDATORY — 开始生成 PPTX 前必须读取以下文件：**
>
> 1. `AGENTS.md` — 3 条静默文件损坏陷阱（颜色 # 前缀、对象复用变异、中文引号），忽略即损坏
> 2. `references/create_pptx_example.js` — 全部 16 种版式的完整实现代码（969 行），每个 `create*Slide()` 函数包含正确的坐标、字号和形状参数，**直接改编使用，不要从零重写**
> 3. `references/themes/<选定的主题>.json` — 14 种颜色令牌 + 7 级字号层次（h1-h4 + body + caption + emphasis）
>
> **Do NOT 加载**: `references/preview_template.html` — 仅作 CSS 布局参考，不用于 JS 生成逻辑。

使用 `pptxgenjs`（Node.js）从零创建幻灯片：

```bash
npm install pptxgenjs
```

关键实现要点：

1. **布局与尺寸**：`pres.layout = "LAYOUT_16x9"`（10" × 5.625"）

2. **配色**：JavaScript 字符串中的六位颜色值**不加 `#` 前缀**，否则文件损坏。
   WHY：pptxgenjs 将颜色值直接写入 OOXML `<srgbClr val="7A1A1A"/>` 属性，该属性按规范不接受 `#`。带 `#` 的颜色值导致生成的 XML 非法，PowerPoint 会静默拒绝打开文件——没有任何错误提示，只是打不开。

3. **对象复用陷阱**：PptxGenJS 会原地修改 options 对象，因此给多个 shape/addText 调用传参时，**每次必须创建全新的 options 对象**，不可复用。使用工厂函数：
   ```js
   const makeShadow = () => ({ type: "outer", blur: 4, offset: 2, angle: 135, color: "000000", opacity: 0.12 });
   ```
   WHY：pptxgenjs 内部会 `delete` 已消费的 options keys（如 `shadow`、`align`）。复用同一对象时，第二次调用收到的对象已残缺，导致属性随机丢失、样式漂移到错误页面。工厂函数每调用一次返回新的独立对象，彻底避免此问题。

4. **文字换行**：多行文本使用 `\n` 配合 `lineSpacingMultiple` 参数

5. **图片**：
   - 使用 URL 直接引用 Pexels 图片（支持从 URL 加载）
   - 用 `sizing: { type: "contain", w: display_w, h: display_h }` 防止变形
   WHY：`cover` 模式会裁切图片边缘以填满区域——对于人像、图表、 logo 等主体内容靠近边缘的图片，裁切会丢失关键信息。`contain` 在区域内完整显示原图，空白区用背景色填充，视觉效果一致且不丢内容。
   - 底部添加深色渐变遮罩和摄影师署名

6. **内容安全**：所有包含中文双引号（\u201C \u201D）的字符串，必须用单引号或 Unicode 转义（`\u201C` / `\u201D`），避免 JavaScript 字符串解析错误
   WHY：中文双引号 `\u201C` `\u201D` 是不同的 Unicode 码点。当它们出现在 JS 双引号字符串 `"..."` 内部时，解析器会将字符串内的第一个 ASCII `"` 误判为边界符——即使它看起来和 `\u201C` 完全不同。结果是乱码或 `SyntaxError`。单引号字符串 `'...'` 或显式转义可彻底解除此歧义。

**PPTX 生成故障排查：**

| 症状 | 根因 | 修复 |
|------|------|------|
| 文件打不开/损坏 | 颜色值带了 `#` 前缀 | 去掉所有颜色值的 `#`，只用六位十六进制 |
| 多个 slide 样式错乱 | 复用了同一个 options 对象 | 每次调用 addText/addShape 用工厂函数创建新对象 |
| Node.js 解析报错 | 中文双引号在 `"..."` 内 | 改用单引号字符串或 `\u201C`/`\u201D` |
| 图片被拉伸变形 | 用了 `cover` 模式 | 改为 `sizing: { type: "contain", w, h }` |
| 文字超出文本框 | 未设置 `wrap: true` | 在 addText options 中加 `wrap: true` |

### 第七步：验证输出

验证 PPTX 内容完整性：

```bash
python -c "
from pptx import Presentation
prs = Presentation('<output.pptx>')
print(f'Slides: {len(prs.slides)}')
print(f'Dimensions: {prs.slide_width/914400:.2f}\" x {prs.slide_height/914400:.2f}\"')
for i, slide in enumerate(prs.slides, 1):
    texts = []
    for shape in slide.shapes:
        if shape.has_text_frame:
            for p in shape.text_frame.paragraphs:
                t = p.text.strip()
                if t: texts.append(t)
    print(f'Slide {i}: {len(texts)} text elements')
"
```

验证图片比例不变形：

```bash
python -c "
from pptx import Presentation
prs = Presentation('<output.pptx>')
for i, slide in enumerate(prs.slides, 1):
    for shape in slide.shapes:
        if shape.shape_type == 13:  # Picture type
            w = shape.width / 914400
            h = shape.height / 914400
            print(f'Slide {i}: image {w:.2f}\" x {h:.2f}\" (ratio={w/h:.4f})')
"
```

图片宽高比应与原始图片一致（常见 Pexels 横图 1.68:1 = 1260/750）。

## 幻灯片版式模板

### 封面页
深色背景 + 学校/单位名 + 主标题（大字） + 副标题 + 分隔线 + 日期

### 目录页
浅色背景 + 编号圆圈 + 章节标题 + 右侧描述

### 章节分隔页
深色背景 + 大编号水印 + 图标 + 标题 + 描述

### 内容页（左右分栏）
左侧浅色面板：标签 + 标题 + 副标题 + 分隔线 + 要点列表（带金色圆点 bullet）
右侧深色面板：图片（contain 居中）+ 底部署名遮罩

### 网格页（2x2 卡片）
顶部标题栏 + 四个带阴影的卡片，每个卡片有左侧强调色条 + 图标 + 标题 + 描述

### 总结页
深色背景 + 标题 + 三栏总结卡片 + 底部单位信息

## 扩展版式结构库

> **MANDATORY — 生成 PPTX 时必须参考以下版式规格。** 完整版式实现代码在 `references/create_pptx_example.js`（每种版式一个 `create*Slide()` 函数）。
>
> 根据文档内容特点，从以下版式中灵活组合使用，避免整份文档只用一两种布局：

### 时间轴页
展示发展历程、里程碑、阶段规划。横向时间线，节点处标注年份/阶段，下方配简要文字说明。
```
JS实现要点：用 LINE 画横线 + OVAL 画节点圆点 + addText 在节点上下方标注
```

### 对比页（左右对照）
左侧 A 方案/现状，右侧 B 方案/目标，中间用竖线分隔。每侧各 3-5 个要点。
```
布局：左侧 0.5-4.8" 浅色卡，右侧 5.2-9.5" 浅色卡，中间竖线分隔
```

### 大数字突出页
1-2 个核心指标以大字号（48-60pt）展示，下方配小字说明和图标。适合展示关键成果、经费、人数等。
```
布局：数字居中或并排两个，数字用 Georgia Bold 48pt，说明文字 14pt
```

### 全图背景页
背景图片铺满整页 + 半透明深色遮罩（transparency 30-50%）+ 居中的大号标题文字。适合章节开篇或重要结论。
```
布局：addImage 铺满 10x5.625，叠加 RECTANGLE 遮罩，顶部/居中 addText
```

### 流程步骤页
横向 3-5 个步骤，每个步骤用编号圆圈 + 标题 + 简要说明，步骤之间用箭头连接。
```
布局：等分宽度，每个步骤占 1.6-2.0"，圆号在上，文字在下，箭头用 LINE
```

### 双栏文本页
两栏文字并列（无图片），适合法规条款、政策解读、并列知识点。
```
布局：左侧 0.5-4.8"，右侧 5.2-9.8"，中间竖线或留白分隔
```

### 三列卡片页
三张卡片横向排列，每张卡片含图标 + 标题 + 短描述，适合并列展示三个项目/方法/理念。
```
布局：每列宽约 2.8"，间距 0.3"，卡片带阴影和顶部色条
```

### 引用强调页
大号引文居中显示，左侧加粗竖线（强调色），下方注明来源。适合领导讲话、核心观点。
```
布局：左侧竖线 0.08" 宽，引文 20pt 斜体/Georgia，来源 11pt 浅色靠右
```

### 数据表格页
将文档中的表格数据直接转化为 PPT 表格，保留表头样式（深色背景+白字），行交替色。
```
布局：x: 0.8-9.2"，行高 0.35-0.45"，表头用主色填充
```

### 图文混合页
左侧内容摘要 + 右侧小图（非全高），图片在垂直方向居中，适合图片较小时使用。
```
布局：左侧 0.5-5.5" 文字，右侧 5.8-9.5" 图片高 3.5"，垂直居中
```
