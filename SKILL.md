---
name: academic-presentation-script
description: >-
  Generates publication-grade two-column side-annotated presentation script PDFs
  (课堂汇报/答辩/组会四徽标深度批注讲稿 PDF, plus optional Markdown companion) from
  academic, technical, or commercial reports (学术答辩、技术评审、商业与科研汇报), vector
  figures, and experiment results JSON. Enforces 1-figure-per-page full-width locking
  (图 k = 第 k+1 页), crisp non-defensive spoken prose paired with 4 structured badges —
  【读图】(变化趋势 / 最值·特值 / 反常·机理), 【术语】(概念定义 + 【为何用】选型理由),
  【界值】(全部边界与分隔点取值依据), and 【易问】(导师方向高频追问直答) — plus 1-to-1
  report page-number verification, scratch-isolated XeLaTeX compilation, and per-page visual QA.
---

# 学术与课程汇报四徽标深度批注讲稿生成规范

本技能将已定稿的学术报告、课程实验报告或科研论文及其矢量图表与实验结果 JSON，转化为可直接上台提词、答辩防追问的**康奈尔双栏四徽标深度批注讲稿 PDF**（按需同步导出图文一体 Markdown 讲稿）。

## Overview

- **默认交付**：单份四徽标双栏 XeLaTeX PDF（命名如 `<报告前缀>_汇报讲稿.pdf` 或 `<项目主题>_汇报讲稿.pdf`）。仅在用户明确要求 Markdown 时，依据 [Markdown 伴生模板](references/markdown_companion_template.md) 同步生成 `.md` 版本。
- **核心版式（一图一精讲页）**：
  - **第 1 页**：封面题头 + 四徽标导读条 + 全场主线双栏盒 + 全程幕次节奏与报告页码地图 + 第一幕（算法公式与数据总览）。
  - **第 `2` 至 `N+1` 页**：严格维持 **`图 k` 恒在讲稿 `第 k+1 页`**（`N` 为图表总数；若 `N > 24` 或用户指定极短篇幅，可将同主题相邻两幅宽扁图合并同页，但绝不打乱小节与图号顺序）。每页原图全宽居上，可选精简核心对照三线表居中，四徽标双栏盒紧贴其下。
  - **末页（第 `N+2` 页）**：总结收束双栏盒（含 10 秒升华与下一步改进易问）+ **5 分钟限时速讲路线表（7 组核心图表）** + **上台前 30 秒核心数字与全部临界界值速查卡**。
- **文件隔离铁律**：严禁修改已定稿的正式报告、AI 记录或代码包（除非用户明确要求给原报告补页码）；所有 `.tex/.aux/.log/.out` 与预览 PNG 必须隔离在会话 `scratch/speech_pdf/` 目录下，不向正式交付目录泄漏任何临时文件。

## Dependencies

- **关联技能协同**：
  - `ml-coursework-report-craft`：当汇报对象为机器学习/统计建模报告时，继承其零防御文风红线、`results.json` 动态取数口径，以及正式报告闭合边框外对称印码（`— 2 —` 至 `— M —`）体系。
  - `survey-report-architect` / `academic-problem-analyzer`：当汇报对象为市场调查报告或数学建模竞赛论文时，复用其母洞察主线与假设边界术语。
- **本地运行环境**：
  - `xelatex`（MiKTeX / TeX Live，需 `ctexart`、`tcolorbox[most]`、`booktabs`、`tabularx`、`fancyhdr`；无需 `paracol`）。
  - Python 3 + `PyMuPDF`（`fitz`），无外部网络 API 调用、无速率限制。

## Quick Start

完整闭环分为 5 步，所有数据与页码严禁手工盲猜：

```powershell
$SKILL_DIR = "$HOME/.gemini/config/skills/academic-presentation-script"

# 1. 提取原报告全部图表精确页码、印码与矢量图宽高比
python "$SKILL_DIR/scripts/speech_pdf_tool.py" inspect `
  --report "<正式报告.pdf>" --figures-dir "<figures目录>" --output "<scratch>/report_map.json"

# 2. 基于 references/xelatex_four_badge_template.tex 撰写讲稿 .tex，并自动净化反引号/裸%/Unicode数学符
python "$SKILL_DIR/scripts/speech_pdf_tool.py" sanitize `
  --tex "<scratch>/speech.tex" --write-tex "<scratch>/speech.tex" --output "<scratch>/sanitize_report.json"

# 3. 隔离目录两遍 XeLaTeX 编译 + 占用锁安全落盘 + 渲染逐页 PNG 与填充率统计
python "$SKILL_DIR/scripts/speech_pdf_tool.py" compile `
  --tex "<scratch>/speech.tex" --target-pdf "<交付目录/汇报讲稿.pdf>" `
  --scratch-dir "<scratch>" --output "<scratch>/compile_metrics.json"

# 4. 自动化红线、四徽标完整度与原报告 1:1 页码核验
python "$SKILL_DIR/scripts/speech_pdf_tool.py" audit `
  --speech-pdf "<交付目录/汇报讲稿.pdf>" --report-pdf "<正式报告.pdf>" `
  --n-figs <图总数> --output "<scratch>/audit_result.json"
```

> `scripts/speech_pdf_tool.py` 头部内置 PEP 723 依赖声明，亦支持 `uv run "<脚本路径>" <subcommand> ...` 直接调用。

## Workflow

### 1. 情报采集与页码对齐（`inspect`）
- 先运行 `inspect` 生成 `report_map.json`，锁定每幅图 `图 1..N` 与每张表 `表 1..M` 在正式报告中的精确物理页码、底部印码及图片高宽比 `ar = H/W`。
- 若原报告未编页码且用户同时要求补页码，使用 `\AddToShipoutPictureBG` 在闭合黑框外底部居中绘制几何短横页码（见 [XeLaTeX 模板末尾补页码片段](references/xelatex_four_badge_template.tex)），确保零版心扰动且免疫 `lstlisting` 跨页吞字。
- 读取作业说明、参考文献与实验输出 `results.json`：锁定所有精确指标，识别指导教师/评委的代表性论文或研究方向，提前在【易问】中埋设直击其关注点的机理呼应。

### 2. 四徽标双栏内容构建（`Four-Badge Deep Annotation Contract`）
参考 [四徽标 XeLaTeX 模板](references/xelatex_four_badge_template.tex)（A4，`left/right=1.20cm`，`top/bottom=1.38cm`，`speakpair` 左栏 `9.95cm` / 右栏 `~7.70cm`），每个含图单元整体包裹在 `\noindent\begin{minipage}{\linewidth}...\end{minipage}` 内，必须满足以下四项硬约束：

1. **左栏上半 — 精炼去防御口播稿**：
   - 言简意赅，直接给结论与核心数值，禁止防御性自证套话（如“为了证明代码无误…”）。
   - 用 `\num{蓝粗体}` 突出必报数据，`\key{红粗体}` 突出论证抓手；**凡涉及多子图方位词（“第一行/第二行” vs “左列/右列”），必须目检原图核对真实网格排布**。
2. **左栏下半 — 琥珀标 `\readfig{变化趋势}{最值·特值}{反常·机理}`（`读图`）**：
   - 紧贴原图与口播正文正下方（同步消化左栏空白、自然对齐左右栏高度），每幅图逐一标清：
     - **变化趋势**：单调递增/递减、倒 U / 勾形、幂律衰减、拐点/饱和平台、相变切换；
     - **最值·特值**：全局最高/最低值、最优超参点、拐点数值、理论基线/上界落差；
     - **反常·机理**：曲线尖峰、优劣倒挂、方向非对称反转、双指标背离、离群高精/低精点及其统计或物理成因。
3. **右栏 1 — 青标 `\term{术语名称}{概念定义。}{此处为何用及不用后果。}`（`术语`）**：
   - **严禁仅给教科书定义**，每条术语必须以 **`【为何用】`** 阐明为何此处选用该方法/统计量/对照基线，以及省略或误用会漏检什么信号或导致什么失真。
4. **右栏 2 — 靛标 `\bound{界值/切点名称}{精确取值与推导/设定依据}`（`界值`）**：
   - 覆盖当前页全部统计临界值（如 Bonferroni 阈值、随机矩阵谱上下界）、置信区间端点、分箱切点、训练/验证/测试划分比例、候选超参网格范围、缓冲带、维度截断点与数据索引分界点，逐一写明数值及其数学推导或实验设计依据。
5. **右栏 3 — 红标 `\ask{导师高频易问点}{1–2 句直击机理回答}`（`易问`）**：
   - 结合指导教师领域及评审最容易质疑的漏洞（如方法失效原因、看似违背直觉的下界/反超、消融对照与替代解释），给出可直接脱口而出的 1–2 句直答。

### 3. 源码净化与隔离编译（`sanitize` → `compile`）
- 编译前必跑 `sanitize` 清洗任何意外混入的 Markdown 反引号、非注释行裸 `%`、裸 Unicode 数学符，并校验花括号与环境成对闭合。
- 运行 `compile` 在 `scratch/` 内两遍 `xelatex` 编译，自动输出 `compile_metrics.json`（含 `missing_chars`、`overfull_vbox`、`overfull_hbox` 与逐页 `fill_pct` / `bottom_gap_cm`）。
- 遵循 **Windows PDF 文件锁安全落盘**：若原目标 PDF 正被阅读器占用，自动落盘为 `<原名>_更新版.pdf` 并在 JSON 中标记 `locked_fallback: true`，绝不强行关闭用户程序。

### 4. 自动化核验与逐页视觉审查（`audit` + 目检）
- 运行 `audit` 校验：零缺字替换符、零残留反引号、四徽标全覆盖（每个含图页含 `读图`、`术语`、`【为何用】`、`界值`、`易问`）、每页填充率 `70%–98%` 且 `bottom_gap_cm >= 0.30`、每处 `对应报告 P.xx` 与原报告真实图/表页码 1:1 严丝合缝。
- 调用图像读取工具逐批目检 `<scratch>/preview/page_*.png`：重点排查幕横幅是否换行、子图刻度字号是否清晰、方向词（行/列）与真实图是否吻合、底边距是否紧贴页码。若某页过挤或偏空，仅调整该页 `\figblock` 的 `height` 上限 `0.4–1.5cm` 后重编，切勿删减实质批注内容。

## Utility Scripts

统一入口：`scripts/speech_pdf_tool.py`（所有子命令均将完整结果写入 `--output` 指定 JSON，stdout 仅输出单行状态摘要，出错以 `exit 1` 退出）：

| 子命令 | 必选参数 | 作用与失败判定 |
| :--- | :--- | :--- |
| `inspect` | `--report`, `--output`（可选 `--figures-dir`） | 提取报告全部图/表页码与印码、读取矢量图宽高比并给出推荐高度上限。 |
| `sanitize` | `--tex`, `--output`（可选 `--write-tex`） | 清洗反引号/裸 `%`/裸 Unicode 数学符，校验 `{}` 与 `\begin/\end` 闭合（不闭合即 `exit 1`）。 |
| `compile` | `--tex`, `--target-pdf`, `--scratch-dir`, `--output` | 隔离两遍 `xelatex` 编译、检查缺字与溢出、锁定降级落盘、渲染预览 PNG 与填充率（编译错/缺字/纵溢出即 `exit 1`）。 |
| `audit` | `--speech-pdf`, `--n-figs`, `--output`（可选 `--report-pdf`） | 核验四徽标齐全、填充率与底边距、禁词/反引号，以及与原报告图/表页码 1:1 对齐（任一违例即 `exit 1`）。 |

## Common Mistakes

1. **LaTeX 源码混入反引号 `` `...` `` 或裸 `%`**：反引号会渲染为弯左引号，未转义 `%` 会把后半行正文注释掉；写入 `.tex` 后必须执行 `sanitize`。
2. **未将幕横幅和原图封进同一 `minipage`**：`tcolorbox` 的 `sidebyside` 盒不可跨页，若 `\actbar` 或 `\figblock` 留在外层，极易导致幕横幅孤立在页底或图片与解说跨页拆散。
3. **凭印象写子图“左列/中列/右列”**：未打开原图确认网格方向（如 $4\times 3$ 实为按行排布 $k$），极易在上台口播时指错方向；务必在视觉审查阶段对照 PNG 复核所有方位词。
4. **圆形序号 `①–⑩` 缺字或 `lstlisting` 跨页吞破折号**：讲稿导言区必须包含 `\xeCJKsetcharclass{"2460}{"2473}{1}`；原报告补页码时严禁在 `\AddToShipoutPictureBG` 写字符型 `—`，一律改用纯几何 `\rule[2.85pt]{9.5pt}{0.48pt}` 免疫 `listings` 字体状态切换。
5. **直接在交付目录跑 `xelatex`**：会在正式作业目录留下 `.aux/.log/.out`，且一旦用户打开 PDF 就会 `dvipdfmx:fatal` 报错；务必使用 `compile` 子命令在 `scratch/` 隔离编译并安全拷贝。
