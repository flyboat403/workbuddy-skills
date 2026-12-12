# 文档读取方法

## DOCX 文件

**首选：markitdown**
```bash
pip install "markitdown[pptx]" 2>/dev/null
python -m markitdown "<文档路径>" 2>/dev/null
```
markitdown 自动保留标题层次，输出 Markdown 格式，后续版式匹配算法可直接消费。

**降级：python-docx**
```bash
pip install python-docx 2>/dev/null
python -c "
from docx import Document
doc = Document('<文档路径>')
for p in doc.paragraphs:
    if p.text.strip(): print(p.text)
"
```
python-docx 输出纯文本，丢失标题层次。需额外用 `p.style.name` 检测 Heading 样式重建结构。

## PDF 文件

**首选：markitdown**
```bash
pip install "markitdown[pdf]" pymupdf 2>/dev/null
python -m markitdown "<文档路径>" 2>/dev/null
```

**降级：PyMuPDF**
```bash
python -c "
import fitz
doc = fitz.open('<文档路径>')
for page in doc:
    print(page.get_text())
"
```

## 结构化分析

读取完成后分析结构，规划大纲：
- 封面页（标题、副标题、单位、日期）
- 目录页（3-5 个主要章节）
- 章节分隔页（每个主要板块一个）
- 内容页（每个小节 1-2 页）
- 总结/展望页（结尾）

## 降级策略

| 失败场景 | 降级方案 |
|---------|---------|
| markitdown 未安装或解析失败 | 降级到 python-docx（.docx）或 PyMuPDF（.pdf）逐段读取 |
| PDF 为扫描件无文本 | 跳过该文档，提示用户提供可提取文字的 PDF |
| 文档完全无结构化标题 | 按段落长度分页：每 3-5 个段落合并为 1 页内容页 |
