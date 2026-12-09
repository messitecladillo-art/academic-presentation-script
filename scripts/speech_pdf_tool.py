# -*- coding: utf-8 -*-
# /// script
# requires-python = ">=3.9"
# dependencies = [
#   "pymupdf>=1.23",
# ]
# ///
"""
学术与商业汇报四徽标双栏讲稿 PDF 工程辅助 CLI 工具 v2.0（academic-presentation-script）。

六大子命令：
  1. themes          : 列出全部 5 套内置高颜值版式主题（bento/editorial/swiss/morandi/classic），或一键初始化 .tex 骨架；
  2. extract-figures : 从独立 PDF 报告无损裁切全部矢量/位图原图（兼容 smask 透明遮罩、多图同页与 pdftocairo 子集字体净化）；
  3. inspect         : 扫描正式报告 PDF 与图表目录，提取图/表物理页码、印码偏移（printed_page_offset）与推荐图高；
  4. sanitize        : 清洗 .tex 中的反引号、正文裸 %（保护真实行内注释）与裸 Unicode 数学符，校验括号与环境闭合；
  5. compile         : 自动挂载系统静态思源黑体到隔离 scratch/fonts/，两遍 xelatex 编译、锁文件降级落盘与逐页渲染测绘；
  6. audit           : 核验五套主题四徽标完整度、零缺字、填充率底边距、禁用防御词及与原报告 1:1 页码对齐。
"""
from __future__ import annotations

import argparse
from collections import Counter
import json
import os
import pathlib
import re
import shutil
import subprocess
import sys
from typing import Any

import fitz

PT_PER_CM = 28.3464567
SKILL_ROOT = pathlib.Path(__file__).resolve().parent.parent

THEME_REGISTRY: dict[str, dict[str, str]] = {
    "bento": {
        "name": "现代思源 Bento 卡片风（推荐默认）",
        "template": "references/themes/theme_bento.tex",
        "fonts": "思源黑体静态 OTF（Regular/Medium/Bold，自动回退雅黑）+ Segoe UI + Consolas",
        "highlights": "深石板蓝 Hero + 四格 KPI 带 + 满宽 FIG 悬浮图框 + 右栏三色独立呼吸微卡 + 2x2 速查仪表盘",
        "best_for": "机器学习、数据科学、工程技术评审、商业汇报与平板/屏幕提词",
    },
    "editorial": {
        "name": "学术顶刊典藏宋黑衬线风",
        "template": "references/themes/theme_editorial.tex",
        "fonts": "SimSun 正文（零伪粗体）+ 静态思源黑体 Bold 标题 + 楷体追问 + Palatino 衬线西文",
        "highlights": "勃艮第红粗顶线 + 开放式无外框杂志双栏（中缝细竖线）+ 双节分裂胶囊 + 暖沙读图带",
        "best_for": "硕博学位论文答辩、学术期刊组会、数学建模竞赛正式纸质答辩稿",
    },
    "swiss": {
        "name": "瑞士网格时间轴咨询风",
        "template": "references/themes/theme_swiss.tex",
        "fonts": "Microsoft YaHei（Regular/Bold，自动回退思源黑体）+ Calibri + Consolas",
        "highlights": "森林墨绿暖金高定配色 + 页眉五幕实时进度指示格 + 左栏纵向时间轴导轨 + 2x2 决策仪表盘",
        "best_for": "限时竞赛路演、麦肯锡/BCG 风格高管决策汇报、脱稿快节奏速讲",
    },
    "morandi": {
        "name": "莫兰迪一体画布护眼风",
        "template": "references/themes/theme_morandi.tex",
        "fonts": "等线 DengXian（Regular/Bold，自动回退思源黑体）+ Georgia 人文衬线",
        "highlights": "低饱和莫兰迪学术色盘 + 图—表—稿一体式复合大画布卡 + 独立「评委追问模拟舱」气泡",
        "best_for": "20 页以上长篇课程报告、开题与中期答辩（长时间盯稿极度护眼）",
    },
    "classic": {
        "name": "经典康奈尔紧凑双栏风",
        "template": "references/xelatex_four_badge_template.tex",
        "fonts": "SimSun + SimHei + Times New Roman + Consolas",
        "highlights": "传统高密度单盒双栏 + 附原报告纯几何 \\rule 无损框外补页码片段",
        "best_for": "极简兼容环境、传统课程实验报告与需要原报告无损补页码的场景",
    },
}

PROSE_REF_KEYWORDS = (
    "所示",
    "可见",
    "比较了",
    "汇总了",
    "给出了",
    "对比了",
    "展示了",
    "揭示了",
    "表明",
    "进一步",
    "在全部",
    "与表",
    "与图",
    "分别",
)

FORBIDDEN_SPEECH_PHRASES = [
    "为证明手写实现无误",
    "防数据泄露",
    "防泄露",
    "封存测试集",
    "置换零假设",
]

CODE_TOKENS = {
    "results.json",
    "config.yaml",
    "main.py",
    "argpartition",
    "cumsum",
    "log1p",
    "z-score",
    "PCA",
    "SVD",
    "UMAP",
}


def write_json(path: pathlib.Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")


def _find_pdftocairo() -> str | None:
    found = shutil.which("pdftocairo")
    if found:
        return found
    candidates = [
        pathlib.Path(r"C:\Program Files\MiKTeX\miktex\bin\x64\pdftocairo.exe"),
        pathlib.Path(r"C:\Program Files (x86)\MiKTeX\miktex\bin\pdftocairo.exe"),
        pathlib.Path.home() / r"AppData\Local\Programs\MiKTeX\miktex\bin\x64\pdftocairo.exe",
        pathlib.Path("/usr/bin/pdftocairo"),
        pathlib.Path("/usr/local/bin/pdftocairo"),
        pathlib.Path("/opt/homebrew/bin/pdftocairo"),
    ]
    for cand in candidates:
        if cand.exists():
            return str(cand)
    return None


def _stage_static_cjk_fonts(scratch_dir: pathlib.Path) -> list[str]:
    """在系统标准字体目录中查找静态思源黑体 OTF，并隔离挂载到 scratch/fonts/ 以规避 VF 可变字体的极细轴问题。"""
    search_dirs: list[pathlib.Path] = []
    windir = os.environ.get("WINDIR")
    if windir:
        search_dirs.append(pathlib.Path(windir) / "Fonts")
    localappdata = os.environ.get("LOCALAPPDATA")
    if localappdata:
        search_dirs.append(pathlib.Path(localappdata) / "Microsoft" / "Windows" / "Fonts")
    search_dirs.extend(
        [
            pathlib.Path.home() / "Library" / "Fonts",
            pathlib.Path("/Library/Fonts"),
            pathlib.Path("/usr/share/fonts/opentype/noto"),
            pathlib.Path("/usr/share/fonts/noto-cjk"),
            pathlib.Path("/usr/share/fonts"),
        ]
    )

    mapping = {
        "NotoSansSC-Regular.otf": [
            "Noto Sans SC (TrueType).otf",
            "NotoSansSC-Regular.otf",
            "NotoSansCJKsc-Regular.otf",
            "SourceHanSansCN-Regular.otf",
        ],
        "NotoSansSC-Medium.otf": [
            "Noto Sans SC Medium (TrueType).otf",
            "NotoSansSC-Medium.otf",
            "NotoSansCJKsc-Medium.otf",
            "SourceHanSansCN-Medium.otf",
        ],
        "NotoSansSC-Bold.otf": [
            "Noto Sans SC Bold (TrueType).otf",
            "NotoSansSC-Bold.otf",
            "NotoSansCJKsc-Bold.otf",
            "SourceHanSansCN-Bold.otf",
        ],
    }

    staged: list[str] = []
    dst_dir = scratch_dir / "fonts"
    for target_name, candidates in mapping.items():
        dst_file = dst_dir / target_name
        if dst_file.exists():
            staged.append(target_name)
            continue
        found_src: pathlib.Path | None = None
        for d in search_dirs:
            if not d.exists():
                continue
            for cname in candidates:
                p = d / cname
                if p.exists():
                    found_src = p
                    break
            if found_src is not None:
                break
        if found_src is not None:
            dst_dir.mkdir(parents=True, exist_ok=True)
            shutil.copy2(found_src, dst_file)
            staged.append(target_name)
    return staged


def extract_report_map(report_pdf: pathlib.Path) -> dict[str, Any]:
    """精准提取正式报告 PDF 的每页印码、印码偏移量、图题页码（figure_pages）与表题页码（table_pages）。"""
    if not report_pdf.exists():
        raise FileNotFoundError(f"报告文件不存在: {report_pdf}")

    doc = fitz.open(report_pdf)
    figure_pages: dict[int, int] = {}
    table_pages: dict[int, int] = {}
    pages_summary: list[dict[str, Any]] = []
    offset_votes: Counter[int] = Counter()

    for pno, page in enumerate(doc, start=1):
        H = page.rect.height
        blocks = page.get_text("blocks")
        page_figs: list[str] = []
        page_tabs: list[str] = []
        footer_texts: list[str] = []

        for b in blocks:
            if b[6] != 0:
                continue
            raw = b[4].strip()
            if not raw:
                continue
            if b[1] > H - 72:
                ft = re.sub(r"\s+", " ", raw)
                footer_texts.append(ft)
                m_pg = re.match(r"^[—–\-\s]*(\d+)[—–\-\s]*$", ft)
                if m_pg:
                    printed = int(m_pg.group(1))
                    if 1 <= printed <= len(doc) + 5:
                        offset_votes[printed - pno] += 1

            clean = re.sub(r"\s+", " ", raw)
            m = re.match(r"^(图|表)\s*(\d+)\s+(.+)$", clean)
            if not m:
                continue
            kind, num_s, rest = m.group(1), m.group(2), m.group(3)
            if len(clean) > 70:
                continue
            if any(p in rest for p in ("。", "；", "：")):
                continue
            if any(rest.startswith(kw) or f" {kw}" in rest[:12] for kw in PROSE_REF_KEYWORDS):
                continue

            num = int(num_s)
            if kind == "图":
                figure_pages.setdefault(num, pno)
                page_figs.append(f"图 {num}: {rest}")
            else:
                table_pages.setdefault(num, pno)
                page_tabs.append(f"表 {num}: {rest}")

        pages_summary.append(
            {
                "pdf_page": pno,
                "footer": footer_texts,
                "figures": page_figs,
                "tables": page_tabs,
            }
        )

    printed_offset = offset_votes.most_common(1)[0][0] if offset_votes else 0
    return {
        "report_pdf": str(report_pdf),
        "n_pages": len(doc),
        "printed_page_offset": printed_offset,
        "figure_pages": {str(k): v for k, v in sorted(figure_pages.items())},
        "table_pages": {str(k): v for k, v in sorted(table_pages.items())},
        "pages": pages_summary,
    }


def inspect_figures(fig_dir: pathlib.Path) -> list[dict[str, Any]]:
    """扫描矢量图/位图目录，返回每张图尺寸、高宽比及单页推荐高度上限。"""
    if not fig_dir.exists():
        raise FileNotFoundError(f"图表目录不存在: {fig_dir}")

    items: list[dict[str, Any]] = []
    pdfs = sorted(fig_dir.glob("*.pdf"))
    targets = pdfs if pdfs else sorted(fig_dir.glob("*.png"))

    for fp in targets:
        doc = fitz.open(fp)
        rect = doc[0].rect
        w, h = float(rect.width), float(rect.height)
        ar = h / w if w > 0 else 0.0
        if ar <= 0.45:
            rec_h = 7.0
        elif ar <= 0.65:
            rec_h = 9.0
        elif ar <= 0.85:
            rec_h = 10.4
        else:
            rec_h = 12.2
        items.append(
            {
                "file": fp.name,
                "width_pt": round(w, 1),
                "height_pt": round(h, 1),
                "aspect_ratio_hw": round(ar, 3),
                "recommended_max_height_cm": rec_h,
            }
        )
    return items


def measure_page_fill(page: fitz.Page, margin_cm: float = 1.38) -> dict[str, float]:
    """计算单页版心纵向填充率（排除页眉页脚）与底边距（cm）。"""
    H = float(page.rect.height)
    m_pt = margin_cm * PT_PER_CM
    top_cut = m_pt - 3.0
    bot_cut = H - m_pt + 3.0
    ys: list[float] = []

    for b in page.get_text("blocks"):
        if top_cut < b[1] < bot_cut:
            ys.extend([float(b[1]), float(b[3])])
    for im in page.get_image_info(xrefs=False):
        bb = im["bbox"]
        if top_cut < bb[1] < bot_cut:
            ys.extend([float(bb[1]), float(bb[3])])
    for d in page.get_drawings():
        r = d["rect"]
        if top_cut < r.y0 < bot_cut and r.height > 2.0:
            ys.extend([float(r.y0), float(r.y1)])

    if not ys:
        return {"fill_pct": 0.0, "bottom_gap_cm": round((H - 2 * m_pt) / PT_PER_CM, 2)}

    usable_h = H - 2.0 * m_pt
    span = max(ys) - min(ys)
    fill = min(100.0, span / usable_h * 100.0)
    bottom_gap_cm = (H - m_pt - max(ys)) / PT_PER_CM
    return {
        "fill_pct": round(fill, 1),
        "bottom_gap_cm": round(bottom_gap_cm, 2),
    }


# ---------------------------------------------------------------------------
# Subcommand 0: themes
# ---------------------------------------------------------------------------
def cmd_themes(args: argparse.Namespace) -> int:
    payload: dict[str, Any] = {"default_theme": "bento", "themes": {}}
    for key, info in THEME_REGISTRY.items():
        tpl_path = SKILL_ROOT / info["template"]
        payload["themes"][key] = {
            **info,
            "template_path": str(tpl_path),
            "exists": tpl_path.exists(),
        }

    if args.init_tex is not None:
        if args.theme not in THEME_REGISTRY:
            print(f"[ERROR] 未知主题 '{args.theme}'，可选: {', '.join(THEME_REGISTRY)}", file=sys.stderr)
            return 1
        src = SKILL_ROOT / THEME_REGISTRY[args.theme]["template"]
        if not src.exists():
            print(f"[ERROR] 主题模板缺失: {src}", file=sys.stderr)
            return 1
        args.init_tex.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, args.init_tex)
        payload["initialized"] = {"theme": args.theme, "target_tex": str(args.init_tex)}

    if args.output is not None:
        write_json(args.output, payload)

    if args.init_tex is not None:
        print(f"[OK] Initialized theme '{args.theme}' -> {args.init_tex}")
    else:
        names = ", ".join(f"{k}({v['name']})" for k, v in THEME_REGISTRY.items())
        print(f"[OK] Available themes ({len(THEME_REGISTRY)}): {names}")
    return 0


# ---------------------------------------------------------------------------
# Subcommand 1: extract-figures
# ---------------------------------------------------------------------------
def _is_equation_number_block(b: tuple[Any, ...]) -> bool:
    if b[6] != 0:
        return False
    txt = re.sub(r"\s+", " ", b[4]).strip()
    return float(b[2]) >= 470.0 and bool(re.search(r"\(\d+\.\d+\)?$", txt))


def _is_non_figure_text_block(b: tuple[Any, ...], page_h: float) -> bool:
    if b[6] != 0:
        return False
    txt = re.sub(r"\s+", " ", b[4]).strip()
    if not txt:
        return True
    if float(b[1]) > page_h - 65.0:
        return True
    if re.match(r"^(图|表)\s*\d+\s+", txt) and len(txt) <= 75 and "。" not in txt:
        return True
    if re.match(r"^([一二三四五六七八九十]+[、\s]|\d+\s*\.\s*\d+)", txt) and float(b[0]) < 100.0:
        return True
    if re.match(r"^[一二三四五六七八九十]+\s+\S+", txt) and 200.0 < float(b[0]) < 320.0 and len(txt) <= 16:
        return True
    if float(b[0]) <= 116.0 and (
        float(b[2]) >= 485.0 or "。" in txt or "；" in txt or "：" in txt or txt.startswith("•")
    ):
        return True
    if _is_equation_number_block(b):
        return True
    return False


def cmd_extract_figures(args: argparse.Namespace) -> int:
    try:
        rmap = extract_report_map(args.report)
        doc = fitz.open(args.report)
        out_dir = args.output_dir
        out_dir.mkdir(parents=True, exist_ok=True)
        prev_dir = args.preview_dir
        if prev_dir is not None:
            prev_dir.mkdir(parents=True, exist_ok=True)

        pdftocairo = _find_pdftocairo()
        cairo_tmp_dir = out_dir / "_cairo_tmp"

        by_page: dict[int, list[int]] = {}
        for k_s, pno in rmap["figure_pages"].items():
            by_page.setdefault(pno, []).append(int(k_s))

        extracted_items: list[dict[str, Any]] = []
        warnings: list[str] = []

        for pno in sorted(by_page):
            pg = doc[pno - 1]
            W, H = float(pg.rect.width), float(pg.rect.height)
            blks = sorted(
                [b for b in pg.get_text("blocks") if b[6] == 0 and b[4].strip()],
                key=lambda x: x[1],
            )
            fnums = sorted(by_page[pno])

            has_fxf = any("FXF" in str(f) for f in pg.get_fonts())
            want_cairo = args.cairo_mode == "always" or (args.cairo_mode == "auto" and has_fxf)
            cairo_doc: fitz.Document | None = None
            if want_cairo:
                if pdftocairo is None:
                    warnings.append(f"P.{pno:02d}: 检测到 FXF 子集字体但未找到 pdftocairo，回退直切模式")
                else:
                    cairo_tmp_dir.mkdir(parents=True, exist_ok=True)
                    cairo_pdf = cairo_tmp_dir / f"p{pno:02d}.pdf"
                    proc = subprocess.run(
                        [pdftocairo, "-pdf", "-f", str(pno), "-l", str(pno), str(args.report), str(cairo_pdf)],
                        capture_output=True,
                        text=True,
                        encoding="utf-8",
                        errors="replace",
                    )
                    if proc.returncode == 0 and cairo_pdf.exists():
                        cairo_doc = fitz.open(cairo_pdf)
                    else:
                        warnings.append(f"P.{pno:02d}: pdftocairo 净化失败(rc={proc.returncode})，回退直切模式")

            cap_blks: dict[int, tuple[Any, ...]] = {}
            for fn_i in fnums:
                for b in blks:
                    clean = re.sub(r"\s+", " ", b[4]).strip()
                    if re.match(rf"^图\s*{fn_i}\s+", clean) and len(clean) <= 75:
                        cap_blks[fn_i] = b
                        break

            for idx_f, fn_i in enumerate(fnums):
                cb = cap_blks.get(fn_i)
                if cb is None:
                    warnings.append(f"图 {fn_i} (P.{pno:02d}): 未定位到独立题注块，已跳过")
                    continue
                y_bot_limit = float(cb[1]) - 1.5
                y_top_limit = 45.0
                if idx_f > 0 and fnums[idx_f - 1] in cap_blks:
                    prev_cb = cap_blks[fnums[idx_f - 1]]
                    y_top_limit = max(y_top_limit, float(prev_cb[3]) + 4.0)

                for d in pg.get_drawings():
                    r = d["rect"]
                    if r.y1 < cb[1] - 20.0 and r.height < 2.0 and r.width > 340.0 and r.x0 < 98.0:
                        has_tab_above = any(
                            re.match(r"^表\s*\d+\s+", re.sub(r"\s+", " ", b[4]).strip())
                            and b[3] <= r.y0 + 5.0
                            for b in blks
                        )
                        if has_tab_above:
                            y_top_limit = max(y_top_limit, float(r.y1) + 4.0)

                for b in blks:
                    if b[3] <= cb[1] - 2.0 and _is_non_figure_text_block(b, H):
                        extra = 18.0 if _is_equation_number_block(b) else 2.0
                        y_top_limit = max(y_top_limit, float(b[3]) + extra)

                elems: list[fitz.Rect] = []
                for im in pg.get_image_info(xrefs=False):
                    bb = fitz.Rect(im["bbox"])
                    if bb.y0 >= y_top_limit - 3.0 and bb.y1 <= y_bot_limit + 3.0:
                        elems.append(bb)
                for d in pg.get_drawings():
                    r = d["rect"]
                    if r.y0 >= y_top_limit - 1.0 and r.y1 <= y_bot_limit + 2.0 and r.width > 0.5:
                        elems.append(r)
                for b in blks:
                    if (
                        b[1] >= y_top_limit
                        and b[3] <= y_bot_limit + 1.5
                        and not _is_non_figure_text_block(b, H)
                    ):
                        elems.append(fitz.Rect(b[:4]))

                if not elems:
                    warnings.append(f"图 {fn_i} (P.{pno:02d}): 窗口 y=[{y_top_limit:.1f},{y_bot_limit:.1f}] 未检出图元")
                    continue

                u = elems[0]
                for e in elems[1:]:
                    u = u | e
                pad = 3.0
                clip = fitz.Rect(
                    max(35.0, u.x0 - pad),
                    max(42.0, u.y0 - pad),
                    min(W - 35.0, u.x1 + pad),
                    min(y_bot_limit, u.y1 + pad),
                )

                out_doc = fitz.open()
                out_pg = out_doc.new_page(width=clip.width, height=clip.height)
                if cairo_doc is not None:
                    out_pg.show_pdf_page(out_pg.rect, cairo_doc, 0, clip=clip)
                else:
                    out_pg.show_pdf_page(out_pg.rect, doc, pno - 1, clip=clip)

                fig_pdf = out_dir / f"fig{fn_i:02d}.pdf"
                out_doc.save(fig_pdf, garbage=4, deflate=True)
                out_doc.close()

                prev_path: str | None = None
                if prev_dir is not None:
                    reopen = fitz.open(fig_pdf)
                    pp = prev_dir / f"fig{fn_i:02d}.png"
                    reopen[0].get_pixmap(dpi=args.preview_dpi, alpha=False).save(pp)
                    reopen.close()
                    prev_path = str(pp)

                extracted_items.append(
                    {
                        "fig_num": fn_i,
                        "report_pdf_page": pno,
                        "file": fig_pdf.name,
                        "path": str(fig_pdf),
                        "preview_png": prev_path,
                        "cairo_sanitized": cairo_doc is not None,
                        "bbox_pt": [round(clip.x0, 1), round(clip.y0, 1), round(clip.x1, 1), round(clip.y1, 1)],
                        "aspect_ratio_hw": round(clip.height / clip.width, 3) if clip.width > 0 else 0.0,
                    }
                )

            if cairo_doc is not None:
                cairo_doc.close()

        if cairo_tmp_dir.exists():
            shutil.rmtree(cairo_tmp_dir, ignore_errors=True)

        payload = {
            "passed": len(extracted_items) == len(rmap["figure_pages"]),
            "report_pdf": str(args.report),
            "output_dir": str(out_dir),
            "expected_figures": len(rmap["figure_pages"]),
            "extracted_figures": len(extracted_items),
            "pdftocairo_path": pdftocairo,
            "warnings": warnings,
            "items": sorted(extracted_items, key=lambda x: x["fig_num"]),
        }
        write_json(args.output, payload)
        print(
            f"[OK] Extracted {len(extracted_items)}/{len(rmap['figure_pages'])} figures from "
            f"{args.report.name} -> {out_dir} (warnings={len(warnings)})"
        )
        return 0 if payload["passed"] else 1
    except Exception as exc:
        print(f"[ERROR] extract-figures failed: {exc}", file=sys.stderr)
        return 1


# ---------------------------------------------------------------------------
# Subcommand 2: inspect
# ---------------------------------------------------------------------------
def cmd_inspect(args: argparse.Namespace) -> int:
    try:
        rmap = extract_report_map(args.report)
        if args.figures_dir is not None:
            rmap["figures_inventory"] = inspect_figures(args.figures_dir)
        write_json(args.output, rmap)
        n_fig = len(rmap["figure_pages"])
        n_tab = len(rmap["table_pages"])
        n_inv = len(rmap.get("figures_inventory", []))
        off = rmap["printed_page_offset"]
        print(
            f"[OK] Inspected {args.report.name}: {rmap['n_pages']} pages (offset={off:+d}), "
            f"{n_fig} figures, {n_tab} tables, {n_inv} figure files -> {args.output}"
        )
        return 0
    except Exception as exc:
        print(f"[ERROR] inspect failed: {exc}", file=sys.stderr)
        return 1


# ---------------------------------------------------------------------------
# Subcommand 3: sanitize
# ---------------------------------------------------------------------------
def _convert_backtick(match: re.Match[str]) -> str:
    inner = match.group(1)
    if inner in CODE_TOKENS or re.match(
        r"^[A-Za-z0-9_.-]+\.(?:py|csv|json|yaml|yml|toml|tex|pdf|md)$", inner
    ):
        return r"\texttt{" + inner.replace("_", r"\_") + "}"
    s = inner
    s = s.replace("%", r"\%")
    s = s.replace("->", r"$\to$")
    s = s.replace(">=", r"$\ge$")
    s = s.replace("<=", r"$\le$")
    s = s.replace("∈", r"$\in$")
    s = s.replace("×", r"$\times$")
    s = s.replace("α", r"$\alpha$")
    s = s.replace("η²", r"$\eta^2$")
    s = s.replace("ρ", r"$\rho$")
    s = re.sub(r"\b(\d+\^\{?-?\d+\}?)\b", r"$\1$", s)
    s = re.sub(r"(\[-?\d+(?:\.\d+)?,\s*-?\d+(?:\.\d+)?\]\^\d+)", r"$\1$", s)
    s = re.sub(r"\b([A-Za-z]_[A-Za-z0-9]+=-?\d+(?:\.\d+)?)\b", r"$\1$", s)
    if s.startswith("<"):
        s = "$<" + s[1:] + "$"
    s = s.replace("$$", " ")
    return s


def cmd_sanitize(args: argparse.Namespace) -> int:
    if not args.tex.exists():
        print(f"[ERROR] .tex 文件不存在: {args.tex}", file=sys.stderr)
        return 1

    raw = args.tex.read_text(encoding="utf-8")
    bt_before = len(re.findall(r"`[^`]+`", raw))
    cleaned = re.sub(r"`([^`]+)`", _convert_backtick, raw)

    unicode_repl = [
        ("∈", r"$\in$"),
        ("α", r"$\alpha$"),
        ("η²", r"$\eta^2$"),
        ("≥", r"$\ge$"),
        ("≤", r"$\le$"),
        ("→", r"$\to$"),
        ("±", r"$\pm$"),
        ("≈", r"$\approx$"),
        ("≠", r"$\neq$"),
        ("∇", r"$\nabla$"),
        ("−", "-"),
    ]
    uni_fixes = 0
    for u, repl in unicode_repl:
        cnt = cleaned.count(u)
        if cnt:
            uni_fixes += cnt
            cleaned = cleaned.replace(u, repl)

    # 仅转义正文中的裸百分号（紧跟数字/字母/右括号的 %），严格保护导言区及代码行尾的真实 % 注释
    pct_fixes = 0
    fixed_lines: list[str] = []
    for ln in cleaned.splitlines():
        if ln.lstrip().startswith("%"):
            fixed_lines.append(ln)
            continue
        # 保留行内真实注释（前有空白的 % ... 或行尾续行 %）
        m_comment = re.search(r"(?<!\\)(?:\s+%.*|%\s*)$", ln)
        core = ln[: m_comment.start()] if m_comment else ln
        tail = ln[m_comment.start() :] if m_comment else ""
        new_core, n_sub = re.subn(r"(?<=[0-9A-Za-z\)\}])(?<!\\)%", r"\\%", core)
        pct_fixes += n_sub
        fixed_lines.append(new_core + tail)
    cleaned = "\n".join(fixed_lines) + ("\n" if raw.endswith("\n") else "")

    # 校验花括号与环境平衡（忽略注释行与转义括号）
    no_comments = "\n".join(
        re.sub(r"(?<!\\)%.*$", "", ln) for ln in cleaned.splitlines()
    )
    no_esc = re.sub(r"\\[{}]", "", no_comments)
    depth = 0
    errors: list[str] = []
    for ch in no_esc:
        if ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
            if depth < 0:
                errors.append("存在多余右花括号 '}'")
                break
    if depth != 0:
        errors.append(f"花括号未闭合（净深度={depth}）")

    begins = re.findall(r"\\begin\{([^}]+)\}", no_comments)
    ends = re.findall(r"\\end\{([^}]+)\}", no_comments)
    if len(begins) != len(ends):
        errors.append(f"环境开闭不等: begin={len(begins)}, end={len(ends)}")

    if args.write_tex is not None:
        args.write_tex.parent.mkdir(parents=True, exist_ok=True)
        args.write_tex.write_text(cleaned, encoding="utf-8")

    report = {
        "tex": str(args.tex),
        "written_to": str(args.write_tex) if args.write_tex else None,
        "backtick_spans_fixed": bt_before,
        "unicode_math_fixed": uni_fixes,
        "bare_percent_fixed": pct_fixes,
        "brace_net_depth": depth,
        "begin_count": len(begins),
        "end_count": len(ends),
        "errors": errors,
        "passed": len(errors) == 0,
    }
    write_json(args.output, report)

    if errors:
        print(f"[FAILED] sanitize errors={len(errors)} -> {args.output}", file=sys.stderr)
        return 1
    print(
        f"[OK] Sanitized {args.tex.name}: backticks={bt_before}, unicode={uni_fixes}, "
        f"pct={pct_fixes}, errors=0 -> {args.output}"
    )
    return 0


# ---------------------------------------------------------------------------
# Subcommand 4: compile
# ---------------------------------------------------------------------------
def cmd_compile(args: argparse.Namespace) -> int:
    if not args.tex.exists():
        print(f"[ERROR] .tex 文件不存在: {args.tex}", file=sys.stderr)
        return 1

    scratch = args.scratch_dir.resolve()
    scratch.mkdir(parents=True, exist_ok=True)
    staged_fonts = _stage_static_cjk_fonts(scratch)

    local_tex = scratch / args.tex.name
    if args.tex.resolve() != local_tex:
        shutil.copy2(args.tex, local_tex)

    for run_idx in (1, 2):
        proc = subprocess.run(
            ["xelatex", "-interaction=nonstopmode", "-halt-on-error", local_tex.name],
            cwd=str(scratch),
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
        )
        if proc.returncode != 0:
            err_report = {
                "passed": False,
                "failed_pass": run_idx,
                "returncode": proc.returncode,
                "staged_fonts": staged_fonts,
                "stdout_tail": proc.stdout.splitlines()[-40:],
                "stderr_tail": proc.stderr.splitlines()[-20:],
            }
            write_json(args.output, err_report)
            print(f"[ERROR] XeLaTeX pass {run_idx} failed -> {args.output}", file=sys.stderr)
            return 1

    log_path = local_tex.with_suffix(".log")
    log_text = log_path.read_text(encoding="utf-8", errors="replace") if log_path.exists() else ""
    missing_chars = [ln for ln in log_text.splitlines() if "Missing character" in ln]
    overfull_v = [ln for ln in log_text.splitlines() if r"Overfull \vbox" in ln]
    overfull_h = [ln for ln in log_text.splitlines() if r"Overfull \hbox" in ln]

    built_pdf = local_tex.with_suffix(".pdf")
    args.target_pdf.parent.mkdir(parents=True, exist_ok=True)
    locked_fallback = False
    saved_pdf = args.target_pdf
    try:
        shutil.copy2(built_pdf, args.target_pdf)
    except PermissionError:
        locked_fallback = True
        saved_pdf = args.target_pdf.with_name(f"{args.target_pdf.stem}_更新版.pdf")
        shutil.copy2(built_pdf, saved_pdf)

    prev_dir = scratch / "preview"
    if prev_dir.exists():
        shutil.rmtree(prev_dir)
    prev_dir.mkdir(parents=True, exist_ok=True)

    doc = fitz.open(saved_pdf)
    page_metrics: list[dict[str, Any]] = []
    for i, page in enumerate(doc, start=1):
        png_path = prev_dir / f"page_{i:02d}.png"
        page.get_pixmap(dpi=args.preview_dpi).save(png_path)
        m = measure_page_fill(page, margin_cm=args.margin_cm)
        page_metrics.append({"page": i, "preview_png": str(png_path), **m})

    passed = len(missing_chars) == 0 and len(overfull_v) == 0
    payload = {
        "passed": passed,
        "saved_pdf": str(saved_pdf),
        "locked_fallback": locked_fallback,
        "staged_fonts": staged_fonts,
        "n_pages": len(doc),
        "file_size_bytes": saved_pdf.stat().st_size,
        "missing_chars_count": len(missing_chars),
        "missing_chars_samples": missing_chars[:10],
        "overfull_vbox_count": len(overfull_v),
        "overfull_vbox_samples": overfull_v[:10],
        "overfull_hbox_count": len(overfull_h),
        "overfull_hbox_samples": overfull_h[:10],
        "preview_dir": str(prev_dir),
        "pages": page_metrics,
    }
    write_json(args.output, payload)

    if not passed:
        print(
            f"[FAILED] Compile issues: missing={len(missing_chars)}, "
            f"overfull_v={len(overfull_v)} -> {args.output}",
            file=sys.stderr,
        )
        return 1

    lock_note = " (LOCKED FALLBACK)" if locked_fallback else ""
    print(
        f"[OK] Built {saved_pdf.name}{lock_note}: {len(doc)} pages, "
        f"missing=0, overfull_v=0, overfull_h={len(overfull_h)} -> {args.output}"
    )
    return 0


# ---------------------------------------------------------------------------
# Subcommand 5: audit
# ---------------------------------------------------------------------------
def _expand_num_refs(kind: str, text: str) -> list[int]:
    """从括号内提取如 '图 1–5'、'图 12–14, 表 6–7'、'表 3' 的编号列表。"""
    nums: list[int] = []
    pattern = re.compile(rf"{kind}\s*(\d+)(?:\s*[–\-]\s*(\d+))?")
    for m in pattern.finditer(text):
        a = int(m.group(1))
        b = int(m.group(2)) if m.group(2) else a
        nums.extend(range(a, b + 1))
    return nums


def cmd_audit(args: argparse.Namespace) -> int:
    if not args.speech_pdf.exists():
        print(f"[ERROR] 讲稿 PDF 不存在: {args.speech_pdf}", file=sys.stderr)
        return 1

    doc = fitz.open(args.speech_pdf)
    errors: list[str] = []
    warnings: list[str] = []
    found_fig_pages: dict[int, int] = {}
    page_details: list[dict[str, Any]] = []

    report_map = extract_report_map(args.report_pdf) if args.report_pdf else None
    rep_fig_pages = {int(k): v for k, v in report_map["figure_pages"].items()} if report_map else {}
    rep_tab_pages = {int(k): v for k, v in report_map["table_pages"].items()} if report_map else {}

    page_cue_checks: list[dict[str, Any]] = []

    for pno, page in enumerate(doc, start=1):
        txt = page.get_text("text")
        m = measure_page_fill(page, margin_cm=args.margin_cm)

        if "\ufffd" in txt or "\uffff" in txt:
            errors.append(f"P.{pno:02d}: 检测到缺字替换符 (U+FFFD/U+FFFF)")
        if "`" in txt:
            errors.append(f"P.{pno:02d}: 检测到残留 Markdown 反引号 '`'")
        for kw in FORBIDDEN_SPEECH_PHRASES:
            if kw in txt:
                errors.append(f"P.{pno:02d}: 命中禁用防御词 '{kw}'")

        if m["fill_pct"] < args.min_fill:
            errors.append(f"P.{pno:02d}: 版面填充率偏低 ({m['fill_pct']}% < {args.min_fill}%)")
        if m["bottom_gap_cm"] < args.min_bottom_gap_cm:
            errors.append(
                f"P.{pno:02d}: 底部安全距离不足 ({m['bottom_gap_cm']}cm < {args.min_bottom_gap_cm}cm)"
            )

        page_figs_here: list[int] = []
        for b in page.get_text("blocks"):
            if b[6] != 0:
                continue
            clean = re.sub(r"\s+", " ", b[4]).strip()
            mf = re.match(r"^图\s*(\d+)\s+(.+)$", clean)
            if mf and len(clean) <= 85 and "。" not in clean:
                fnum = int(mf.group(1))
                if fnum not in page_figs_here:
                    page_figs_here.append(fnum)
                found_fig_pages.setdefault(fnum, pno)

        # 含图页强制检查四徽标 + 为何用（兼容【为何用】与胶囊微标「为何用」）
        compact_txt = re.sub(r"\s+", "", txt)
        missing_badges: list[str] = []
        if page_figs_here:
            for token in ("读图", "术语", "界值", "易问"):
                if token not in compact_txt:
                    missing_badges.append(token)
            if "【为何用】" not in compact_txt and "为何用" not in compact_txt:
                missing_badges.append("为何用")
            if missing_badges:
                errors.append(
                    f"P.{pno:02d} (图 {page_figs_here}): 缺少必选批注徽标 {missing_badges}"
                )

        if report_map is not None:
            for cm in re.finditer(
                r"对应报告\s*(?:PDF\s*)?P\.(\d+)(?:\s*[–\-]\s*(\d+))?\s*（([^）]+)）",
                txt,
            ):
                lo = int(cm.group(1))
                hi = int(cm.group(2)) if cm.group(2) else lo
                inside = cm.group(3)
                ref_figs = _expand_num_refs("图", inside)
                ref_tabs = _expand_num_refs("表", inside)
                for fn in ref_figs:
                    actual = rep_fig_pages.get(fn)
                    ok = actual is not None and lo <= actual <= hi
                    page_cue_checks.append(
                        {
                            "speech_page": pno,
                            "cue": cm.group(0),
                            "item": f"图 {fn}",
                            "expected_range": [lo, hi],
                            "report_actual_page": actual,
                            "ok": ok,
                        }
                    )
                    if not ok:
                        errors.append(
                            f"P.{pno:02d}: 页码错位 — 讲稿标注 '{cm.group(0)}'，但原报告中 图 {fn} 实际位于 P.{actual}"
                        )
                for tn in ref_tabs:
                    actual = rep_tab_pages.get(tn)
                    ok = actual is not None and lo <= actual <= hi
                    page_cue_checks.append(
                        {
                            "speech_page": pno,
                            "cue": cm.group(0),
                            "item": f"表 {tn}",
                            "expected_range": [lo, hi],
                            "report_actual_page": actual,
                            "ok": ok,
                        }
                    )
                    if not ok:
                        errors.append(
                            f"P.{pno:02d}: 页码错位 — 讲稿标注 '{cm.group(0)}'，但原报告中 表 {tn} 实际位于 P.{actual}"
                        )

        page_details.append(
            {
                "page": pno,
                "figures_on_page": page_figs_here,
                "missing_badges": missing_badges,
                **m,
            }
        )

    missing_figs = [i for i in range(1, args.n_figs + 1) if i not in found_fig_pages]
    if missing_figs:
        errors.append(f"讲稿缺失原图题注: {missing_figs}")
    else:
        ordered_pages = [found_fig_pages[i] for i in range(1, args.n_figs + 1)]
        if ordered_pages != sorted(ordered_pages):
            errors.append(f"图号页序发生倒置: {found_fig_pages}")
        if len(doc) == args.n_figs + 2:
            off_one_to_one = [
                i for i in range(1, args.n_figs + 1) if found_fig_pages[i] != i + 1
            ]
            if off_one_to_one:
                warnings.append(f"以下图未严格落在第 k+1 页: {off_one_to_one}")

    passed = len(errors) == 0
    payload = {
        "passed": passed,
        "speech_pdf": str(args.speech_pdf),
        "report_pdf": str(args.report_pdf) if args.report_pdf else None,
        "n_pages": len(doc),
        "n_figs_expected": args.n_figs,
        "found_fig_pages": {str(k): v for k, v in sorted(found_fig_pages.items())},
        "report_cue_checks_total": len(page_cue_checks),
        "report_cue_checks_failed": sum(1 for c in page_cue_checks if not c["ok"]),
        "errors": errors,
        "warnings": warnings,
        "pages": page_details,
        "report_cue_checks": page_cue_checks,
    }
    write_json(args.output, payload)

    if not passed:
        print(f"[AUDIT FAILED] {len(errors)} error(s) -> {args.output}", file=sys.stderr)
        return 1
    print(
        f"[AUDIT PASSED] {args.speech_pdf.name}: {len(doc)} pages, {len(found_fig_pages)}/{args.n_figs} figs, "
        f"{len(page_cue_checks)} report page-cues verified, 0 errors -> {args.output}"
    )
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="学术与商业汇报四徽标双栏讲稿 PDF 辅助工具 v2.0（themes / extract-figures / inspect / sanitize / compile / audit）"
    )
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_thm = sub.add_parser("themes", help="列出全部 5 套内置高颜值主题，或一键初始化对应 .tex 骨架")
    p_thm.add_argument("--theme", choices=list(THEME_REGISTRY.keys()), default="bento", help="待初始化的主题名（默认 bento）")
    p_thm.add_argument("--init-tex", type=pathlib.Path, default=None, help="将选定主题模板拷贝至该 .tex 路径（可选）")
    p_thm.add_argument("--output", type=pathlib.Path, default=None, help="输出主题清单 JSON 路径（可选）")
    p_thm.set_defaults(func=cmd_themes)

    p_ext = sub.add_parser("extract-figures", help="从独立 PDF 报告无损提取全部矢量/位图原图（兼容 smask 与 pdftocairo 字体净化）")
    p_ext.add_argument("--report", type=pathlib.Path, required=True, help="正式报告 PDF 路径")
    p_ext.add_argument("--output-dir", type=pathlib.Path, required=True, help="输出矢量图目录（fig01.pdf .. figNN.pdf）")
    p_ext.add_argument("--preview-dir", type=pathlib.Path, default=None, help="同步导出预览 PNG 目录（可选）")
    p_ext.add_argument("--preview-dpi", type=int, default=150, help="预览 PNG 分辨率（默认 150）")
    p_ext.add_argument(
        "--cairo-mode",
        choices=["auto", "always", "never"],
        default="auto",
        help="pdftocairo 字体净化策略：auto（检出 FXF 子集字体自动启用）/ always / never",
    )
    p_ext.add_argument("--output", type=pathlib.Path, required=True, help="输出提取报告 JSON 路径")
    p_ext.set_defaults(func=cmd_extract_figures)

    p_ins = sub.add_parser("inspect", help="提取原报告图/表页码地图、印码偏移与矢量图宽高比")
    p_ins.add_argument("--report", type=pathlib.Path, required=True, help="正式报告 PDF 路径")
    p_ins.add_argument("--figures-dir", type=pathlib.Path, default=None, help="矢量图目录（可选）")
    p_ins.add_argument("--output", type=pathlib.Path, required=True, help="输出 JSON 路径")
    p_ins.set_defaults(func=cmd_inspect)

    p_san = sub.add_parser("sanitize", help="清洗 .tex 反引号/正文裸%%/Unicode 数学符并检查括号平衡")
    p_san.add_argument("--tex", type=pathlib.Path, required=True, help="待检查 .tex 路径")
    p_san.add_argument("--write-tex", type=pathlib.Path, default=None, help="写出净化后 .tex 路径（可原地覆写）")
    p_san.add_argument("--output", type=pathlib.Path, required=True, help="输出 JSON 路径")
    p_san.set_defaults(func=cmd_sanitize)

    p_cmp = sub.add_parser("compile", help="隔离目录自动挂载字体、两遍 xelatex 编译、安全落盘与渲染预览")
    p_cmp.add_argument("--tex", type=pathlib.Path, required=True, help="讲稿 .tex 路径")
    p_cmp.add_argument("--target-pdf", type=pathlib.Path, required=True, help="目标交付 PDF 路径")
    p_cmp.add_argument("--scratch-dir", type=pathlib.Path, required=True, help="隔离编译与预览目录")
    p_cmp.add_argument("--preview-dpi", type=int, default=135, help="预览 PNG 分辨率（默认 135）")
    p_cmp.add_argument("--margin-cm", type=float, default=1.35, help="上下页边距 cm（默认 1.35）")
    p_cmp.add_argument("--output", type=pathlib.Path, required=True, help="输出 JSON 路径")
    p_cmp.set_defaults(func=cmd_compile)

    p_aud = sub.add_parser("audit", help="校验五套主题四徽标完整性、填充率与原报告页码 1:1 映射")
    p_aud.add_argument("--speech-pdf", type=pathlib.Path, required=True, help="讲稿 PDF 路径")
    p_aud.add_argument("--report-pdf", type=pathlib.Path, default=None, help="原报告 PDF 路径（提供时核验页码 1:1 对齐）")
    p_aud.add_argument("--n-figs", type=int, required=True, help="预期包含的图总数 N")
    p_aud.add_argument("--min-fill", type=float, default=68.0, help="单页最低填充率 %%（默认 68.0）")
    p_aud.add_argument("--min-bottom-gap-cm", type=float, default=0.25, help="单页最低底边距 cm（默认 0.25）")
    p_aud.add_argument("--margin-cm", type=float, default=1.35, help="上下页边距 cm（默认 1.35）")
    p_aud.add_argument("--output", type=pathlib.Path, required=True, help="输出 JSON 路径")
    p_aud.set_defaults(func=cmd_audit)

    return parser


def main() -> int:
    parser = build_parser()
    args = parser.parse_args()
    return int(args.func(args))


if __name__ == "__main__":
    sys.exit(main())
