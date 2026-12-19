# AGENTS.md

本仓库是一个 Agent Skill 包（`vocational-major-adjustment`），不是应用。`SKILL.md` 是产品本体，`scripts/` 是它调用的工具，`references/` 和 `assets/` 是按需加载的证据库与模板。没有 README、包清单、测试、lint 或 CI。`references/compliance.md` 与 `references/decision-criteria.md` 是合规与决策入口；改流程先读这两份。

所有面向用户的产物都是中文公文；新增文档、模板文案、脚本报错保持中文。

## 常用命令

在仓库根目录执行（脚本按传入的相对路径读写文件）：

- 依赖：`pip install openpyxl xlrd`。openpyxl 必需；xlrd 只在读旧版 `.xls` 底稿时需要（当前环境未装）。
- 建对照表：`python scripts/build_policy_matrix.py --data 数据.json --out 对照表.xlsx`
  - 空白骨架：`--template 骨架.json`；只校验不生成：`--check-only`（校验失败退出码 1）。
- 引文定位：`python scripts/cite_check.py 政策.md "完整短语"`。0 次命中即错挂；可并列多个短语或用 `--file`。
- 三张清单：`python scripts/query_policy_lists.py --stats`；匹配 `--match 专业清单.txt --province 四川 --level 高职专科`（省×层次边界与映射见 `references/policy-lists.md`）
- 表格口径：`python scripts/probe_tables.py 学籍表.xls [--sheet 名] [--dump]`
- 师资审计：`python scripts/audit_faculty.py 花名册.xls --match "专业=关键词1,关键词2;专业B=关键词"`；交付版加 `--no-name`（默认输出姓名，属个人信息）。
- 表稿比对：`python scripts/crosscheck_matrix.py --matrix 对照表.xlsx --draft 方案.md`
- 生成 HTML：`python scripts/build_plan_html.py --md 方案.md --out 方案.html`
- 交付复检：`python scripts/verify_delivery.py --workdir <案例目录> --stage gates`；成稿后再 `--stage delivery --report 复检报告.md`。
- 脚本冒烟：`python scripts/selftest.py`（模板→11 列 xlsx→HTML→闸门正反例；改脚本后先跑）。
- 发布 SkillHub：`/root/.local/bin/skillhub publish . --changelog "..."`；预检加 `--dry-run`。需先 `skillhub login --key skh_...`，token 不写进仓库。

没有 `npm test` 之类的目标；`scripts/selftest.py` 是端到端冒烟（含三个反例），改脚本后先跑它，再用真实底稿跑上述命令。

## 流程硬约束（改代码时别破坏）

- 顺序固定：对照表 xlsx → 组群建议（闸一）→ 处置建议（闸二）→ 正文 → 报批备案（阶段八）。`gates.json` 的 `gate1`/`gate2` 必须是 `{"status":"confirmed","decision":"..."}`；只有 `confirmed` 没写 `decision` 也 FAIL。还必须含 `compliance`（层次/国控/备案机关与窗口/四表一致性/transition/new_major），缺项或“待取得”直接 FAIL。
- `--workdir` 是案例输出目录，不是本 skill 仓库；`gates.json`、xlsx、md 都放那里。
- 对照表由脚本生成，禁止手搓公式和样式。JSON 必需顶层字段 `levels[]`、`majors[]`、`records[]`；record 必填 `major`、`level`、`doc`、`clause`、`quote`、`interface`、`strength`、`nature`。`strength` 只能是 `强/中/弱`；`nature` 只能是 `支持/限制/禁止/程序`，`level` 必须在 `levels` 中。对照表 11 列，强度 H、性质 I、建议 J、风险 K。
- 工作表名与表头是脚本契约：`对照表`、`汇总`、`说明`，表头需含 `任教专业`、`层级`、`原文`、`强度`、`性质`。改名会让 `crosscheck_matrix.py` 和 `verify_delivery.py` 找不到数据。
- 复检硬阈值：正文 ≥4000 汉字、单段 ≤500 字符、HTML 含 `docx-page-size`/`@page`/`toc`；不满足直接 FAIL。汇总页“合计”还要与明细行数一致。
- `crosscheck_matrix.py` 只把 ≥15 字的无出处引文算硬差异，<15 字是噪声；“强支持条款未用”与“约束条款未提”只警告，但必须补引/写入风险或说明不适用。
- 中职/高职不能混：目录层次、代码、备案层级、生师比、群规模、升学通道都不同；县域中职群默认 3 个，高职/职业本科通常 3—5 个。

## 环境与集成坑

- openpyxl 写公式不写缓存值：`data_only=True` 回读汇总页会得到 None/0。需要缓存时用 workbuddy-sheetagent 的 `recalc.py`，路径用 `find ~/.workbuddy/... -name recalc.py` 动态取，别写死插件版本号。
- `verify_delivery.py` 按 glob 自动找 `*对照表*.xlsx`、`*方案*.md`、`*.html`、`*.docx`，产物命名要能匹配，或显式传 `--matrix/--draft/--html/--docx`。
- DOCX 不在本仓库生成；`SKILL.md` 的 HTML→DOCX 步骤依赖外部 `workbuddy-docx`。本仓库没有转换脚本，不要找 `convert_doc.py` 或重写排版。
- 提问工具：OpenCode 用 `question`，Claude Code 用 `AskUserQuestion`；技能正文统一写“选项式提问”，不要只绑定其中一个名字。裁决结果仍写入 `gates.json`。
- 表格类重活（读写 xlsx、建表）按 `SKILL.md` 交给 `workbuddy-sheetagent`；本仓库脚本只做探测、生成与校验。
- `assets/policy-library-guangyuan/` 仅限广元市**中职**。先读 `00-索引.md`，再用 `cite_check.py` 定位，不要通读五万字原文；广元高职只能用 01/02/09 作上位依据、03/04/06 证产业，另取省级高职文件。非广元案例必须先向用户索取当地政策与管理规则（见 `references/policy-sourcing.md`）。
- `assets/职业教育专业目录.xlsx` 按**层次**+专业名或代码检索（中职/高职专科/职业本科三层，共 1518 个专业，与教育部 2026 年 7 月更新版一致），不要整表读入上下文；含 2025-12 增补 54 个专业、2026-07 增补 27 个专业（备注列标注「2026年7月增补」）；含全部 49 个国控专业（代码带 K，备注列标注「国家控制布点专业」）。

## 改 SKILL.md 时

这是 Skill 而非普通文档，用 skill-judge 的 8 个维度自检（description、知识增量、反模式、渐进披露、自由度、模式识别、可用性）。修改时保持：

- frontmatter 含官方键 `name`/`description`/`license`，以及 SkillHub 发布必需的 `slug`/`displayName`/`version`/`summary`/`tags`。缺 `slug`、`version` 或 `displayName` 会被 `skillhub publish` 直接拒绝，修改时不要删；其余非标准键不要加。版本号要与正文末尾一致。
- `description` 决定技能是否被激活，必须保留 WHAT + WHEN + 触发词（专业调整、组群、备案、国控、在校生过渡、撤销等），不要为了“简洁”删触发场景。
- 正文控制在 300 行以内（当前 298）；description ≤ 300 字（当前 285）；新增细节放 `references/`，并在“参考文件怎么用”表里补“何时读 / 何时不读”。不要把 reference 整段抄回正文。
- 中职/高职双适用是硬要求：新增规则先问“这条对高职也成立吗”，不能成立就写成层次条件；不要把中职案例、生师比、群规模、备案层级写成普适结论。
- 只写会让人返工的非显然约束；不要加“什么是专业群”这类基础概念或通用写作建议。
- 改脚本参数、字段或产物名时，同步更新 `SKILL.md` 的命令、`references/` 的字段表和 `verify_delivery.py` 的发现规则；不一致时以脚本为准。
