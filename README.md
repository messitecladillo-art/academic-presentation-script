# academic-presentation-script

四徽标双栏深度批注汇报讲稿生成技能（Agent Skill）——面向技术评审、商业汇报、科研组会与答辩场景的自动化 XeLaTeX 出版级 PDF 构建工作流。

## 核心能力

- **一图一精讲页锁定（`图 k = 第 k+1 页`）**：每幅核心原图全宽居上，口播正文与深度批注紧贴图下，彻底避免图文跨页拆散。
- **康奈尔双栏四徽标批注体系**：
  - 左栏（`9.95 cm`）：去防御精炼口播正文 + 琥珀标 **`【读图】`**（变化趋势 / 最值·特值 / 反常·机理）。
  - 右栏（`~7.70 cm`）：青标 **`【术语】`**（概念定义 + **`【为何用】`** 选型依据）+ 靛标 **`【界值】`**（全部统计阈值、分箱切点与超参边界依据）+ 红标 **`【易问】`**（评审高频追问 1–2 句直答）。
- **端到端工程化 CLI 闭环（`scripts/speech_pdf_tool.py`）**：
  1. `inspect`：解析正式报告 PDF 图/表真实页码与底部印码，测算矢量图宽高比并给出推荐高度上限。
  2. `sanitize`：自动净化 `.tex` 中的反引号、非注释行裸 `%` 与裸 Unicode 数学符，校验花括号与环境成对闭合。
  3. `compile`：在隔离 `scratch/` 目录执行两遍 `xelatex` 编译，内置 Windows PDF 文件锁降级落盘（`*_更新版.pdf`），自动渲染逐页 PNG 预览并统计版心填充率与底边距。
  4. `audit`：校验缺字替换符、残留反引号、禁用防御词、含图页四徽标齐全度、填充率/底边距阈值，以及讲稿与原报告图/表页码 1:1 严格对齐。
- **无损补页码方案**：内置免疫 `lstlisting` 跨页字体状态切换的纯几何 `\rule` 页脚片段，可在零版心扰动下为无页码报告补齐对称框外页码。

## 目录结构

```text
academic-presentation-script/
├── SKILL.md                                    # Agent Skill 核心工作流与质量契约
├── scripts/
│   └── speech_pdf_tool.py                      # 四子命令独立 CLI（支持 python 与 uv run）
└── references/
    ├── xelatex_four_badge_template.tex         # 四徽标双栏 XeLaTeX 出版级骨架模板
    └── markdown_companion_template.md          # 伴生 Markdown 讲稿模板（按需导出）
```

## 环境依赖

- **TeX 发行版**：TeX Live 或 MiKTeX（需支持 `xelatex`，含 `ctexart`、`tcolorbox[most]`、`booktabs`、`tabularx`、`fancyhdr`）。
- **Python 环境**：Python 3.9+ 且安装 `pymupdf`（`pip install pymupdf`）；或直接使用 `uv run` 自动按脚本内 PEP 723 依赖声明运行。

## 安装方式

将本仓库克隆至全局或项目级 Agent Skills 目录即可自动发现：

```bash
# macOS / Linux
git clone https://github.com/messitecladillo-art/academic-presentation-script.git \
  ~/.gemini/config/skills/academic-presentation-script
```

```powershell
# Windows PowerShell
git clone https://github.com/messitecladillo-art/academic-presentation-script.git `
  "$HOME\.gemini\config\skills\academic-presentation-script"
```

## CLI 快速上手

```powershell
$SKILL_DIR = "$HOME/.gemini/config/skills/academic-presentation-script"

# 1. 提取原报告图表页码地图与矢量图宽高比
python "$SKILL_DIR/scripts/speech_pdf_tool.py" inspect `
  --report "<正式报告.pdf>" --figures-dir "<figures目录>" --output "<scratch>/report_map.json"

# 2. 净化讲稿 .tex 源码并校验结构平衡
python "$SKILL_DIR/scripts/speech_pdf_tool.py" sanitize `
  --tex "<scratch>/speech.tex" --write-tex "<scratch>/speech.tex" --output "<scratch>/sanitize_report.json"

# 3. 隔离目录两遍编译 + 安全落盘 + 渲染预览与版心统计
python "$SKILL_DIR/scripts/speech_pdf_tool.py" compile `
  --tex "<scratch>/speech.tex" --target-pdf "<交付目录/汇报讲稿.pdf>" `
  --scratch-dir "<scratch>" --output "<scratch>/compile_metrics.json"

# 4. 自动化红线、四徽标与原报告页码 1:1 核验
python "$SKILL_DIR/scripts/speech_pdf_tool.py" audit `
  --speech-pdf "<交付目录/汇报讲稿.pdf>" --report-pdf "<正式报告.pdf>" `
  --n-figs <图总数> --output "<scratch>/audit_result.json"
```
