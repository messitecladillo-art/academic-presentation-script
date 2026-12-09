---
name: academic-presentation-script
description: >-
  Generates publication-grade two-column side-annotated presentation script PDFs
  (课堂汇报/答辩/商业评审四徽标深度批注讲稿 PDF, plus optional Markdown companion) from
  academic, technical, or commercial reports (supporting standalone PDF input with automatic
  lossless vector figure extraction, or separate vector figures + results JSON). Ships with
  5 built-in selectable XeLaTeX aesthetic themes — bento (modern KPI & Bento cards, default),
  editorial (Nature/Economist serif-sans contrast), swiss (emerald timeline rail & header act
  progress bar), morandi (soft eye-care unified canvas & Q&A cabin), and classic — enforcing
  1-figure-per-page locking (图 k = 第 k+1 页), crisp non-defensive spoken prose paired with
  4 structured badges (【读图】, 【术语】+【为何用】, 【界值】, 【易问】), 1-to-1 report
  page-number verification, scratch-isolated XeLaTeX compilation, and per-page visual QA.
---

# 学术与商业汇报四徽标深度批注讲稿生成规范（v2.0 多主题版）

本技能将已定稿的学术论文、课程实验报告、竞赛答辩文稿或商业研究报告（支持**仅提供单份独立 PDF** 或 **报告 PDF + 独立 `figures/` 目录 + `results.json`**），转化为可直接上台提词、答辩防追问的**出版级康奈尔双栏四徽标深度批注讲稿 PDF**（按需同步导出图文一体 Markdown 讲稿）。

## Built-In Layout Themes（5 套内置高颜值版式全保留）

默认采用 **`bento`** 旗舰现代主题；若用户指定主题或要求多风格对比，可通过 `speech_pdf_tool.py themes` 一键初始化任意主题模板：

| 主题代号 | 风格名称 | 模板路径 | 标志性视觉组件 | 推荐场景 |
| :--- | :--- | :--- | :--- | :--- |
| **`bento`**（默认） | 现代思源 Bento 卡片风 | [theme_bento.tex](references/themes/theme_bento.tex) | 深石板蓝 Hero + 四格 KPI 指标带 + 满宽 `FIG` 悬浮图框 + 右栏三色独立呼吸微卡 + `2×2` 速查仪表盘 | 机器学习、数据科学、工程技术评审、商业汇报、平板/屏幕提词 |
| **`editorial`** | 学术顶刊典藏宋黑衬线风 | [theme_editorial.tex](references/themes/theme_editorial.tex) | 勃艮第红粗顶线 + 开放式无外框杂志双栏（中缝细竖线）+ 宋黑楷/Palatino 字偶 + 双节分裂胶囊 + 暖沙读图带 | 硕博论文答辩、学术期刊组会、数学建模国赛正式纸质答辩稿 |
| **`swiss`** | 瑞士网格时间轴咨询风 | [theme_swiss.tex](references/themes/theme_swiss.tex) | 森林墨绿暖金配色 + **页眉五幕实时进度指示格** + **左栏纵向时间轴导轨** + `2×2` 高管决策仪表盘 | 限时竞赛路演、麦肯锡/BCG 咨询风汇报、脱稿快节奏速讲 |
| **`morandi`** | 莫兰迪一体画布护眼风 | [theme_morandi.tex](references/themes/theme_morandi.tex) | 低饱和莫兰迪色盘 + **图—表—稿一体式复合大画布卡** + 独立微红**「评委追问模拟舱」**气泡 | 20 页以上长篇课程报告、开题与中期答辩（长时间盯稿护眼） |
| **`classic`** | 经典康奈尔紧凑双栏风 | [xelatex_four_badge_template.tex](references/xelatex_four_badge_template.tex) | 高密度单盒紧凑双栏 + 附原报告纯几何 `\rule` 无损框外补页码片段 | 传统极简兼容环境、需要原报告无损补页码的作业场景 |

> 若用户未显式指定主题，可按汇报对象自动匹配（技术/数据/商业 $\to$ `bento`；严肃学术/纸质答辩 $\to$ `editorial`；限时路演/咨询决策 $\to$ `swiss`；长篇护眼课程汇报 $\to$ `morandi`），或在汇报开始前简短提示用户可任选 5 套主题之一。

## Overview

- **默认交付**：单份四徽标双栏 XeLaTeX PDF（命名如 `<报告前缀>_汇报讲稿.pdf`）。仅在用户明确要求 Markdown 时，依据 [Markdown 伴生模板](references/markdown_companion_template.md) 同步导出 `.md`。
- **核心版式（一图一精讲页）**：
  - **第 1 页**：封面题头 + 核心指标/导读条 + 全场主线双栏 + 全程幕次节奏与报告页码地图 + 第一幕（算法公式与数据总览）。
  - **第 `2` 至 `N+1` 页**：严格维持 **`图 k` 恒在讲稿 `第 k+1 页`**（`N` 为图表总数；若 `N > 24` 或用户指定极短篇幅，可将同主题相邻两幅宽扁图合并同页，但绝不打乱图号顺序）。原图全宽居上，扁宽图（`ar <= 0.48`）可在图与双栏间配 2–4 行精简核心对照微表，四徽标双栏紧贴其下。
  - **末页（第 `N+2` 页）**：总结收束双栏（含 10 秒升华与局限改进易问）+ **5 分钟限时速讲路线表（5–7 组核心图表）** + **上台前 30 秒核心数字与全部临界界值速查卡 / `2×2` 仪表盘**。
- **文件隔离铁律**：严禁修改已定稿的原报告或源码包；所有 `.tex/.aux/.log/.out`、自动挂载的 `fonts/` 与预览 PNG 必须隔离在 `scratch/` 目录下，不向正式交付目录泄漏任何临时文件。

## Dependencies

- **本地运行环境**：
  - `xelatex`（MiKTeX / TeX Live，需 `ctexart`、`tcolorbox[most]`、`tikz`、`booktabs`、`tabularx`、`fancyhdr`、`xcolor[table]`）。
  - Python 3.9+ 与 `PyMuPDF`（`fitz`）；可选 `pdftocairo`（MiKTeX / Poppler 自带，用于在独立 PDF 提图时自动净化含 `FXF*` 子集字体的矢量插图）。

## Quick Start（6 步端到端闭环）

```powershell
$SKILL_DIR = "$HOME/.gemini/config/skills/academic-presentation-script"

# 0. 查看 5 套内置主题并一键初始化选定主题骨架（默认 bento，可选 editorial/swiss/morandi/classic）
python -B "$SKILL_DIR/scripts/speech_pdf_tool.py" themes `
  --theme bento --init-tex "<scratch>/speech.tex"

# 1. [若仅有独立 PDF、无 figures/ 目录] 无损提取全部矢量原图并生成目检 PNG
python -B "$SKILL_DIR/scripts/speech_pdf_tool.py" extract-figures `
  --report "<正式报告.pdf>" --output-dir "<scratch>/figures" `
  --preview-dir "<scratch>/fig_preview" --output "<scratch>/extract_report.json"

# 2. 提取原报告全部图表精确页码、印码偏移与图片宽高比
python -B "$SKILL_DIR/scripts/speech_pdf_tool.py" inspect `
  --report "<正式报告.pdf>" --figures-dir "<scratch>/figures" --output "<scratch>/report_map.json"

# 3. 撰写讲稿 .tex 后，自动净化反引号/正文裸%/Unicode数学符（保护行内注释）
python -B "$SKILL_DIR/scripts/speech_pdf_tool.py" sanitize `
  --tex "<scratch>/speech.tex" --write-tex "<scratch>/speech.tex" --output "<scratch>/sanitize_report.json"

# 4. 隔离编译（自动挂载静态思源黑体到 scratch/fonts/ + 两遍 xelatex + 占用锁降级落盘 + 逐页渲染）
python -B "$SKILL_DIR/scripts/speech_pdf_tool.py" compile `
  --tex "<scratch>/speech.tex" --target-pdf "<交付目录/汇报讲稿.pdf>" `
  --scratch-dir "<scratch>" --output "<scratch>/compile_metrics.json"

# 5. 自动化红线、五套主题四徽标完整度与原报告 1:1 页码核验
python -B "$SKILL_DIR/scripts/speech_pdf_tool.py" audit `
  --speech-pdf "<交付目录/汇报讲稿.pdf>" --report-pdf "<正式报告.pdf>" `
  --n-figs <图总数> --output "<scratch>/audit_result.json"
```

> `scripts/speech_pdf_tool.py` 头部内置 PEP 723 依赖声明，亦支持 `uv run "<脚本路径>" <subcommand> ...`。

## Workflow

### 1. 情报采集、独立 PDF 无损提图与页码对齐（`extract-figures` → `inspect`）
- 若用户仅提供独立 PDF 而无独立 `figures/` 目录，先执行 `extract-figures`：自动基于 `PyMuPDF show_pdf_page(clip=...)` 无损导出单页矢量 `fig01.pdf .. figNN.pdf`，天然规避 `smask != 0` 裸提黑底与同页双图粘连；若页面含 `xdvipdfmx + matplotlib` 的 `FXF*` 子集字体，自动调用 `pdftocairo -pdf` 单页重编码净化，确保 MuPDF / Poppler / XeLaTeX 全引擎零乱码。
- 运行 `inspect` 生成 `report_map.json`，获取全部图/表物理页码、`printed_page_offset`（前置封面/罗马页码偏移量）与图片高宽比 `ar = H/W`。若原报告存在页码偏移（如 `offset = -3`），页码锚点建议写为 `对应报告 PDF P.xx（图 k）｜正文第 y 页`，同时兼顾机器 `audit` 1:1 校验与纸质翻阅。
- 撰写口播前，务必用图像读取工具目检 `fig_preview/fig*.png`，核实每幅多子图的真实网格方位（左/右 vs 上/下 vs $2\times 2$），严禁凭空猜测方位词。

### 2. 四徽标双栏内容构建（`Four-Badge Deep Annotation Contract`）
无论选用 5 套主题中的哪一套，每个含图单元均整体包裹在 `\noindent\begin{minipage}{\linewidth}...\end{minipage}` 内，严格履行四项批注硬契约：
1. **左栏上半 — 精炼去防御口播**：直给结论、核心数据（`\num{...}`）与机理抓手（`\key{...}`），零防御性自证套话。
2. **左栏下半 — 琥珀/焦糖标 `读图`**：紧贴口播正下方，逐一标清 **变化趋势**、**最值·特值**、**反常·机理**。
3. **右栏 1 — 青标 `术语` + `为何用`**：严禁只给教科书定义，每条必须以 `【为何用】` 或胶囊标 `为何用` 点明选型理由及不用后果。
4. **右栏 2 — 靛标 `界值`**：覆盖全部显著阈值、置信区间端点、分箱切点、划分比例、超参网格与采样边界及其依据。
5. **右栏 3 — 红标 `易问`**：直击导师/评委最易挑刺的假设边界、反常点与替代方案，给出 1–2 句可脱口而出的直答。

### 3. 源码净化、隔离编译、自动审计与逐页视觉 QA（`sanitize` → `compile` → `audit`）
- `compile` 会自动将系统静态思源黑体挂载到 `<scratch>/fonts/`（规避可变字体 `VF.ttf` 默认极细轴），并采用 Windows PDF 锁文件安全降级落盘（被占用时自动另存 `*_更新版.pdf`）。
- 跑通 `audit`（`passed: true, errors: []`）后，逐批目检 `<scratch>/preview/page_*.png`：检查幕横幅单行不折行、双栏 `[t]` `minipage` 顶部 `\vspace{0pt}` 齐平、图表清晰无裁切、页底留白均衡（目标填充率 `72%–96%`，`bottom_gap_cm >= 0.30 cm`）。

## Common Mistakes

1. **`[t]` `minipage` 内首个元素为 `tcolorbox` 却忘加 `\vspace{0pt}`**：TeX 会将 `tcolorbox` 底边当基线导致左右两栏顶部严重错位；所有分栏 `minipage[t]` 首行必须写 `\vspace{0pt}`。
2. **在 `tabularx` 的 `X` 列彩色表头直接写 `\color{white}`**：会插入空行把表头顶歪；统一使用 `\textcolor{white}{\textbf{...}}`。
3. **在 `tcolorbox` 环境传可选参数 `[top=...]` 却未声明 `[1][]`**：会把方括号文本原样印进正文；自定义 `\newtcolorbox` 一律声明 `[1][]` 并在末尾加 `#1`。
4. **对独立 PDF 裸调 `doc.extract_image(xref)` 或直接裁切 `FXF*` 矢量页**：前者会丢失 `smask` 透明通道变黑底，后者在 MuPDF 下乱码；一律使用内置 `extract-figures` 子命令。
5. **圆形序号 `①–⑩` 缺字**：所有主题导言区均须保留 `\xeCJKsetcharclass{"2460}{"2473}{1}`。
