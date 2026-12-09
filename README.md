# academic-presentation-script (v2.0)

四徽标双栏深度批注汇报讲稿生成技能（Agent Skill）——面向学术答辩、技术评审、科研组会与商业汇报的自动化 XeLaTeX 出版级多主题 PDF 构建工作流。

## 核心亮点

- **5 套内置高颜值版式全保留（自由切换 / 场景自动匹配）**：
  1. **`bento`（默认旗舰）**：现代思源 Bento 卡片风——深石板蓝 Hero + 四格 KPI 指标带 + 满宽 `FIG` 悬浮图框 + 右栏三色独立呼吸微卡 + `2×2` 速查仪表盘。
  2. **`editorial`**：学术顶刊典藏宋黑衬线风——勃艮第红粗顶线 + 开放式无外框杂志双栏（中缝细竖线）+ `SimSun`/静态思源黑/楷体/`Palatino` 字偶 + 双节分裂胶囊。
  3. **`swiss`**：瑞士网格时间轴咨询风——森林墨绿暖金高定配色 + **页眉五幕实时进度指示格** + **左栏纵向时间轴导轨** + `2×2` 高管决策仪表盘。
  4. **`morandi`**：莫兰迪一体画布护眼风——低饱和莫兰迪学术色盘 + **图—表—稿一体式复合画布卡** + 独立「评委追问模拟舱」圆形问答气泡。
  5. **`classic`**：经典康奈尔紧凑双栏风——传统高密度单盒排版，附原报告纯几何 `\rule` 无损框外补页码片段。
- **支持“单份独立 PDF 零源码输入”**：内置 `extract-figures` 子命令，全自动无损提取嵌入式位图（完美合成 `smask` 透明通道）、纯矢量 TikZ/PDF 绘图与同页双图，并针对 `xdvipdfmx + matplotlib` 的 `FXF*` 子集字体自动调用 `pdftocairo -pdf` 净化防乱码。
- **一图一精讲页锁定（`图 k = 第 k+1 页`）与四徽标批注契约**：
  - 左栏：去防御精炼口播正文 + **`读图`**（变化趋势 / 最值·特值 / 反常·机理）。
  - 右栏：**`术语`**（概念定义 + **`为何用`** 选型依据）+ **`界值`**（全部临界阈值、切点与超参边界依据）+ **`易问`**（评委高频追问 1–2 句直答）。
- **六子命令工程化 CLI 闭环（`scripts/speech_pdf_tool.py`）**：`themes` → `extract-figures` → `inspect` → `sanitize` → `compile`（自动隔离挂载静态思源黑体、两遍编译、Windows 锁文件降级落盘）→ `audit`（全五套主题四徽标与原报告页码 1:1 核验）。

## 目录结构

```text
academic-presentation-script/
├── SKILL.md                                    # Agent Skill 核心工作流、五套主题路由与质量契约
├── scripts/
│   └── speech_pdf_tool.py                      # 六子命令独立 CLI（支持 python 与 uv run）
└── references/
    ├── xelatex_four_badge_template.tex         # 主题 classic（经典康奈尔紧凑双栏 + 补页码片段）
    ├── markdown_companion_template.md          # 伴生 Markdown 讲稿模板（按需导出）
    └── themes/
        ├── theme_bento.tex                     # 主题 bento（现代思源 Bento 卡片风，默认）
        ├── theme_editorial.tex                 # 主题 editorial（学术顶刊典藏宋黑衬线风）
        ├── theme_swiss.tex                     # 主题 swiss（瑞士网格时间轴咨询风）
        └── theme_morandi.tex                   # 主题 morandi（莫兰迪一体画布护眼风）
```

## 环境依赖

- **TeX 发行版**：TeX Live 或 MiKTeX（需支持 `xelatex`，含 `ctexart`、`tcolorbox[most]`、`tikz`、`booktabs`、`tabularx`、`fancyhdr`、`xcolor`）。
- **Python 环境**：Python 3.9+ 且安装 `pymupdf`（`pip install pymupdf`）；或直接使用 `uv run` 自动按脚本头部 PEP 723 依赖声明运行。
- **可选增强**：`pdftocairo`（MiKTeX / Poppler 自带），用于无损净化独立 PDF 中含 `FXF*` 子集字体的矢量插图。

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

# 0. 查看并初始化内置主题（可选 bento / editorial / swiss / morandi / classic）
python -B "$SKILL_DIR/scripts/speech_pdf_tool.py" themes --theme bento --init-tex "<scratch>/speech.tex"

# 1. [可选：仅提供独立 PDF 时] 自动无损提取全部矢量/位图原图与预览 PNG
python -B "$SKILL_DIR/scripts/speech_pdf_tool.py" extract-figures `
  --report "<正式报告.pdf>" --output-dir "<scratch>/figures" `
  --preview-dir "<scratch>/fig_preview" --output "<scratch>/extract_report.json"

# 2. 提取原报告图表页码地图、印码偏移与宽高比
python -B "$SKILL_DIR/scripts/speech_pdf_tool.py" inspect `
  --report "<正式报告.pdf>" --figures-dir "<scratch>/figures" --output "<scratch>/report_map.json"

# 3. 净化讲稿 .tex 源码并校验结构平衡
python -B "$SKILL_DIR/scripts/speech_pdf_tool.py" sanitize `
  --tex "<scratch>/speech.tex" --write-tex "<scratch>/speech.tex" --output "<scratch>/sanitize_report.json"

# 4. 隔离目录自动挂载字体、两遍编译、安全落盘与逐页测绘
python -B "$SKILL_DIR/scripts/speech_pdf_tool.py" compile `
  --tex "<scratch>/speech.tex" --target-pdf "<交付目录/汇报讲稿.pdf>" `
  --scratch-dir "<scratch>" --output "<scratch>/compile_metrics.json"

# 5. 自动化红线、五套主题四徽标与原报告页码 1:1 核验
python -B "$SKILL_DIR/scripts/speech_pdf_tool.py" audit `
  --speech-pdf "<交付目录/汇报讲稿.pdf>" --report-pdf "<正式报告.pdf>" `
  --n-figs <图总数> --output "<scratch>/audit_result.json"
```
