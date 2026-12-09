# -*- coding: utf-8 -*-
# /// script
# requires-python = ">=3.9"
# dependencies = [
#   "pymupdf>=1.23",
# ]
# ///
"""
学术与课程汇报四徽标双栏讲稿 PDF 工程辅助 CLI 工具（academic-presentation-script）。

子命令：
  1. inspect  : 扫描正式报告 PDF 与矢量图目录，精确提取全部图/表页码、底部印码与图片宽高比；
  2. sanitize : 清洗 XeLaTeX 讲稿源码中的反引号、非注释行裸 % 与裸 Unicode 数学符，校验括号与环境闭合；
  3. compile  : 在隔离 scratch 目录执行两遍 xelatex 编译、占用锁安全落盘、渲染逐页 PNG 与计算填充率；
  4. audit    : 核验讲稿 PDF 的四徽标完整度、零缺字、填充率底边距、禁用防御词及与原报告 1:1 页码对齐。
"""
from __future__ import annotations

import argparse
import json
import pathlib
import re
import shutil
import subprocess
import sys
from typing import Any

import fitz

PT_PER_CM = 28.3464567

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


def extract_report_map(report_pdf: pathlib.Path) -> dict[str, Any]:
    """精准提取正式报告 PDF 的每页印码、图题页码（figure_pages）与表题页码（table_pages）。"""
    if not report_pdf.exists():
        raise FileNotFoundError(f"报告文件不存在: {report_pdf}")

    doc = fitz.open(report_pdf)
    figure_pages: dict[int, int] = {}
    table_pages: dict[int, int] = {}
    pages_summary: list[dict[str, Any]] = []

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
                footer_texts.append(re.sub(r"\s+", " ", raw))

            clean = re.sub(r"\s+", " ", raw)
            m = re.match(r"^(图|表)\s*(\d+)\s+(.+)$", clean)
            if not m:
                continue
            kind, num_s, rest = m.group(1), m.group(2), m.group(3)
            # 排除正文叙述句误匹配
            if len(clean) > 60:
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

    return {
        "report_pdf": str(report_pdf),
        "n_pages": len(doc),
        "figure_pages": {str(k): v for k, v in sorted(figure_pages.items())},
        "table_pages": {str(k): v for k, v in sorted(table_pages.items())},
        "pages": pages_summary,
    }


def inspect_figures(fig_dir: pathlib.Path) -> list[dict[str, Any]]:
    """扫描矢量图/位图目录，返回每张图尺寸、高宽比及单页推荐高度上限。"""
    if not fig_dir.exists():
        raise FileNotFoundError(f"图表目录不存在: {fig_dir}")

    items: list[dict[str, Any]] = []
    # 优先 PDF 矢量图，其次 PNG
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
            rec_h = 9.5
        elif ar <= 0.85:
            rec_h = 10.8
        else:
            rec_h = 12.6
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
# Subcommand 1: inspect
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
        print(
            f"[OK] Inspected {args.report.name}: {rmap['n_pages']} pages, "
            f"{n_fig} figures, {n_tab} tables, {n_inv} figure files -> {args.output}"
        )
        return 0
    except Exception as exc:
        print(f"[ERROR] inspect failed: {exc}", file=sys.stderr)
        return 1


# ---------------------------------------------------------------------------
# Subcommand 2: sanitize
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
    ]
    uni_fixes = 0
    for u, repl in unicode_repl:
        cnt = cleaned.count(u)
        if cnt:
            uni_fixes += cnt
            cleaned = cleaned.replace(u, repl)

    # 检测并修复非注释行中的裸 %（跳过行尾续行注释 %）
    pct_fixes = 0
    fixed_lines: list[str] = []
    for ln in cleaned.splitlines():
        if ln.lstrip().startswith("%"):
            fixed_lines.append(ln)
            continue
        trailing = re.search(r"%\s*$", ln)
        core = ln[: trailing.start()] if trailing else ln
        tail = ln[trailing.start() :] if trailing else ""
        # 若 core 中有未转义 % 且后面不是空格注释（即数字后紧跟 % 如 90.2%）
        new_core, n_sub = re.subn(r"(?<!\\)%(?!\s*$)", r"\\%", core)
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
# Subcommand 3: compile
# ---------------------------------------------------------------------------
def cmd_compile(args: argparse.Namespace) -> int:
    if not args.tex.exists():
        print(f"[ERROR] .tex 文件不存在: {args.tex}", file=sys.stderr)
        return 1

    scratch = args.scratch_dir.resolve()
    scratch.mkdir(parents=True, exist_ok=True)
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
# Subcommand 4: audit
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

        # 检测本页是否包含嵌入式原图题注（独立短行 '图 k ...'）
        page_figs_here: list[int] = []
        for b in page.get_text("blocks"):
            if b[6] != 0:
                continue
            clean = re.sub(r"\s+", " ", b[4]).strip()
            mf = re.match(r"^图\s*(\d+)\s+(.+)$", clean)
            if mf and len(clean) <= 70 and "。" not in clean:
                fnum = int(mf.group(1))
                if fnum not in page_figs_here:
                    page_figs_here.append(fnum)
                found_fig_pages.setdefault(fnum, pno)

        # 含图页强制检查四徽标 + 【为何用】（去空白防行尾折行误报）
        compact_txt = re.sub(r"\s+", "", txt)
        missing_badges: list[str] = []
        if page_figs_here:
            for token in ("读图", "术语", "【为何用】", "界值", "易问"):
                if token not in compact_txt:
                    missing_badges.append(token)
            if missing_badges:
                errors.append(
                    f"P.{pno:02d} (图 {page_figs_here}): 缺少必选批注徽标 {missing_badges}"
                )

        # 若提供原报告，核验每处“对应报告 P.xx（...）”页码区间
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

    # 校验图 1..n_figs 齐全且按升序排列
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
        description="学术与课程汇报四徽标双栏讲稿 PDF 辅助工具（inspect / sanitize / compile / audit）"
    )
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_ins = sub.add_parser("inspect", help="提取原报告图/表页码地图与矢量图宽高比")
    p_ins.add_argument("--report", type=pathlib.Path, required=True, help="正式报告 PDF 路径")
    p_ins.add_argument("--figures-dir", type=pathlib.Path, default=None, help="矢量图目录（可选）")
    p_ins.add_argument("--output", type=pathlib.Path, required=True, help="输出 JSON 路径")
    p_ins.set_defaults(func=cmd_inspect)

    p_san = sub.add_parser("sanitize", help="清洗 .tex 反引号/裸%%/Unicode 数学符并检查括号平衡")
    p_san.add_argument("--tex", type=pathlib.Path, required=True, help="待检查 .tex 路径")
    p_san.add_argument("--write-tex", type=pathlib.Path, default=None, help="写出净化后 .tex 路径（可原地覆写）")
    p_san.add_argument("--output", type=pathlib.Path, required=True, help="输出 JSON 路径")
    p_san.set_defaults(func=cmd_sanitize)

    p_cmp = sub.add_parser("compile", help="隔离目录两遍 xelatex 编译、安全落盘与渲染预览")
    p_cmp.add_argument("--tex", type=pathlib.Path, required=True, help="讲稿 .tex 路径")
    p_cmp.add_argument("--target-pdf", type=pathlib.Path, required=True, help="目标交付 PDF 路径")
    p_cmp.add_argument("--scratch-dir", type=pathlib.Path, required=True, help="隔离编译与预览目录")
    p_cmp.add_argument("--preview-dpi", type=int, default=135, help="预览 PNG 分辨率（默认 135）")
    p_cmp.add_argument("--margin-cm", type=float, default=1.38, help="上下页边距 cm（默认 1.38）")
    p_cmp.add_argument("--output", type=pathlib.Path, required=True, help="输出 JSON 路径")
    p_cmp.set_defaults(func=cmd_compile)

    p_aud = sub.add_parser("audit", help="校验四徽标完整性、填充率与原报告页码 1:1 映射")
    p_aud.add_argument("--speech-pdf", type=pathlib.Path, required=True, help="讲稿 PDF 路径")
    p_aud.add_argument("--report-pdf", type=pathlib.Path, default=None, help="原报告 PDF 路径（提供时核验页码 1:1 对齐）")
    p_aud.add_argument("--n-figs", type=int, required=True, help="预期包含的图总数 N")
    p_aud.add_argument("--min-fill", type=float, default=68.0, help="单页最低填充率 %%（默认 68.0）")
    p_aud.add_argument("--min-bottom-gap-cm", type=float, default=0.25, help="单页最低底边距 cm（默认 0.25）")
    p_aud.add_argument("--margin-cm", type=float, default=1.38, help="上下页边距 cm（默认 1.38）")
    p_aud.add_argument("--output", type=pathlib.Path, required=True, help="输出 JSON 路径")
    p_aud.set_defaults(func=cmd_audit)

    return parser


def main() -> int:
    parser = build_parser()
    args = parser.parse_args()
    return int(args.func(args))


if __name__ == "__main__":
    sys.exit(main())
