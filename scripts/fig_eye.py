#!/usr/bin/env python3
"""Fast Post-Render Geometry & Data Eye CLI for Family A Skills 01-05 (v5.0)."""

from __future__ import annotations

import argparse
import csv
import importlib.util
import json
import math
import re
import shutil
import statistics
import subprocess
import sys
import warnings
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple

sys.dont_write_bytecode = True

URL_REF_RE = re.compile(r"url\(#([^)\s]+)\)")
NUM_PAIR_RE = re.compile(r"[-+]?\d*\.?\d+")
STEP_RE = re.compile(r"\b(?:step|阶段)\s*([1-9]\d?)\b", re.I)


def _import_pymupdf():
    try:
        import pymupdf  # type: ignore

        return pymupdf
    except Exception:
        try:
            with warnings.catch_warnings():
                warnings.simplefilter("ignore")
                import fitz as pymupdf  # type: ignore

            return pymupdf
        except Exception:
            return None


def probe_module(name: str) -> Dict[str, Any]:
    if name == "pymupdf":
        mod = _import_pymupdf()
        return {"available": mod is not None, "version": getattr(mod, "__version__", None) if mod else None}
    spec = importlib.util.find_spec(name)
    if spec is None:
        return {"available": False, "version": None}
    ver = None
    try:
        mod = __import__(name)
        ver = getattr(mod, "__version__", None)
    except Exception:
        pass
    return {"available": True, "version": ver}


def detect_cjk_fonts() -> List[str]:
    fonts: List[str] = []
    if shutil.which("fc-list"):
        try:
            out = subprocess.check_output(["fc-list", ":lang=zh", "family"], text=True, timeout=5)
            fonts.extend(sorted({ln.split(",")[0].strip() for ln in out.splitlines() if ln.strip()}))
        except Exception:
            pass
    try:
        from matplotlib import font_manager  # type: ignore

        keys = ("cjk", "wenquanyi", "noto sans sc", "yahei", "simhei", "pingfang", "source han", "heiti")
        for f in font_manager.fontManager.ttflist:
            if any(k in f.name.lower() for k in keys) and f.name not in fonts:
                fonts.append(f.name)
    except Exception:
        pass
    return fonts


def cmd_env_check(_: argparse.Namespace) -> int:
    print(json.dumps({
        "command": "env-check",
        "python_version": sys.version.split()[0],
        "python_libs": {m: probe_module(m) for m in ("matplotlib", "numpy", "pandas", "scipy", "seaborn", "pymupdf", "pdfplumber", "PIL", "lxml", "cairosvg")},
        "cli_tools": {t: bool(shutil.which(t)) for t in ("pdftotext", "pdftoppm", "rsvg-convert", "inkscape", "fc-list")},
        "cjk_fonts": detect_cjk_fonts(),
    }, ensure_ascii=False, indent=2))
    return 0


def cmd_profile(args: argparse.Namespace) -> int:
    path = Path(args.data)
    if not path.is_file():
        print(json.dumps({"command": "profile", "error": f"file_not_found: {path}"}, ensure_ascii=False, indent=2))
        return 0
    sfx = path.suffix.lower()
    rows: List[Dict[str, Any]] = []
    cols: List[str] = []
    if sfx in (".csv", ".tsv"):
        with path.open("r", encoding="utf-8", errors="replace", newline="") as f:
            r = csv.DictReader(f, delimiter="\t" if sfx == ".tsv" else ",")
            cols, rows = list(r.fieldnames or []), list(r)
    elif sfx == ".json":
        obj = json.loads(path.read_text(encoding="utf-8", errors="replace"))
        if isinstance(obj, list):
            rows = [x for x in obj if isinstance(x, dict)]
            cols = list(rows[0].keys()) if rows else []
    elif sfx in (".xlsx", ".xls"):
        try:
            import pandas as pd  # type: ignore

            df = pd.read_excel(path)
            cols, rows = [str(c) for c in df.columns], df.to_dict(orient="records")
        except Exception as exc:
            print(json.dumps({"command": "profile", "error": str(exc)}, ensure_ascii=False, indent=2))
            return 0
    stats: Dict[str, Any] = {}
    for c in cols:
        non_empty = [r.get(c) for r in rows if r.get(c) is not None and str(r.get(c)).strip() != "" and str(r.get(c)).lower() != "nan"]
        nums: List[float] = []
        for v in non_empty:
            try:
                fv = float(v)
                if math.isfinite(fv):
                    nums.append(fv)
            except Exception:
                pass
        if len(nums) == len(non_empty) and nums:
            stats[c] = {"dtype": "numeric", "n": len(nums), "missing": len(rows) - len(non_empty), "min": min(nums), "max": max(nums), "mean": round(statistics.mean(nums), 6), "sd": round(statistics.stdev(nums), 6) if len(nums) > 1 else 0.0}
        else:
            stats[c] = {"dtype": "categorical", "n": len(non_empty), "missing": len(rows) - len(non_empty), "unique": len({str(v) for v in non_empty}), "samples": sorted({str(v) for v in non_empty})[:6]}
    print(json.dumps({"command": "profile", "row_count": len(rows), "columns": cols, "column_stats": stats, "sample_rows": rows[:3]}, ensure_ascii=False, indent=2))
    return 0


def _local_tag(tag: str) -> str:
    return tag.split("}", 1)[-1] if "}" in tag else tag


def _f(val: Optional[str], default: Optional[float] = None) -> Optional[float]:
    if val is None:
        return default
    try:
        return float(re.sub(r"[a-zA-Z%]+$", "", val.strip()))
    except Exception:
        return default


def _estimate_text_bbox(el: ET.Element) -> Optional[Tuple[float, float, float, float, str]]:
    txt = "".join(el.itertext()).strip()
    if not txt:
        return None
    tx, ty = _f(el.attrib.get("x")), _f(el.attrib.get("y"))
    if tx is None or ty is None:
        return None
    fs = _f(el.attrib.get("font-size"), 12.0) or 12.0
    tspans = ["".join(t.itertext()).strip() for t in el if _local_tag(t.tag) == "tspan" and "".join(t.itertext()).strip()]
    lines = tspans if tspans else [txt]
    max_w = max(sum(fs * 0.98 if "\u4e00" <= c <= "\u9fff" else fs * 0.56 for c in ln) for ln in lines)
    anchor = el.attrib.get("text-anchor", "start")
    if anchor == "middle":
        x0, x1 = tx - max_w / 2.0, tx + max_w / 2.0
    elif anchor == "end":
        x0, x1 = tx - max_w, tx
    else:
        x0, x1 = tx, tx + max_w
    h = max(fs * 1.15, len(lines) * fs * 1.25)
    return (x0, ty - fs * 0.9, x1, ty - fs * 0.9 + h, txt)


def _segment_hits_box(p1: Tuple[float, float], p2: Tuple[float, float], box: Tuple[float, float, float, float]) -> bool:
    x0, y0, x1, y1 = box
    for s in range(1, 12):
        t = s / 12.0
        px = p1[0] + (p2[0] - p1[0]) * t
        py = p1[1] + (p2[1] - p1[1]) * t
        if x0 <= px <= x1 and y0 <= py <= y1:
            return True
    return False


def _audit_svg_static(svg_path: Path, mode: str) -> Tuple[Dict[str, Any], List[str], List[str]]:
    issues, warnings = [], []
    info: Dict[str, Any] = {"exists": svg_path.is_file(), "mode": mode}
    if not svg_path.is_file():
        issues.append(f"svg_not_found: {svg_path}")
        return info, issues, warnings
    try:
        root = ET.parse(svg_path).getroot()
    except Exception as exc:
        info["xml_valid"] = False
        issues.append(f"svg_parse_error: {exc}")
        return info, issues, warnings

    defined_ids: Set[str] = {el.attrib["id"] for el in root.iter() if "id" in el.attrib}
    defs_ids: Set[str] = {sub.attrib["id"] for el in root.iter() if _local_tag(el.tag) == "defs" for sub in el.iter() if "id" in sub.attrib}
    referenced_urls: Set[str] = {m for el in root.iter() for v in el.attrib.values() for m in URL_REF_RE.findall(v)}
    dangling = sorted(referenced_urls - defined_ids)
    if dangling:
        issues.append(f"dangling_marker_or_gradient_refs: {dangling}")

    text_els = [el for el in root.iter() if _local_tag(el.tag) == "text"]
    non_empty_texts = ["".join(el.itertext()).strip() for el in text_els if "".join(el.itertext()).strip()]
    if not non_empty_texts:
        issues.append("editable_text_count_zero")

    node_boxes: List[Tuple[str, float, float, float, float]] = []
    for el in root.iter():
        tag = _local_tag(el.tag)
        eid = el.attrib.get("id", "")
        if "bg" in eid.lower() or "background" in eid.lower() or "compartment" in eid.lower():
            continue
        if tag == "rect":
            x, y = _f(el.attrib.get("x"), 0.0) or 0.0, _f(el.attrib.get("y"), 0.0) or 0.0
            w, h = _f(el.attrib.get("width"), 0.0) or 0.0, _f(el.attrib.get("height"), 0.0) or 0.0
            if 20.0 <= w <= 500.0 and 14.0 <= h <= 260.0:
                node_boxes.append((eid or "rect", x, y, x + w, y + h))
        elif tag == "ellipse":
            cx, cy, rx, ry = _f(el.attrib.get("cx")), _f(el.attrib.get("cy")), _f(el.attrib.get("rx")), _f(el.attrib.get("ry"))
            if None not in (cx, cy, rx, ry) and 15.0 <= rx <= 260.0:  # type: ignore[operator]
                node_boxes.append((eid or "ellipse", cx - rx, cy - ry, cx + rx, cy + ry))  # type: ignore[operator]

    text_boxes: List[Tuple[float, float, float, float, str]] = []
    box_overflows: List[Dict[str, Any]] = []
    for el in text_els:
        tb = _estimate_text_bbox(el)
        if tb is None:
            continue
        text_boxes.append(tb)
        tx0, ty0, tx1, ty1, txt = tb
        tcx, tcy = (tx0 + tx1) / 2.0, (ty0 + ty1) / 2.0
        for nid, rx0, ry0, rx1, ry1 in node_boxes:
            if rx0 <= tcx <= rx1 and ry0 <= tcy <= ry1:
                if (tx1 - tx0) > (rx1 - rx0) - 4.0 and (rx1 - rx0) < 360.0:
                    box_overflows.append({"node_id": nid, "text": txt[:50], "est_w": round(tx1 - tx0, 1), "box_w": round(rx1 - rx0, 1)})
                break
    if box_overflows and mode != "chart":
        issues.append(f"box_text_overflows: {len(box_overflows)}")

    edge_hits: List[Dict[str, Any]] = []
    if mode != "chart":
        for el in root.iter():
            tag = _local_tag(el.tag)
            if tag not in ("line", "path"):
                continue
            eid = el.attrib.get("id", "")
            if not (any(k.startswith("marker-") for k in el.attrib) or eid.startswith("e") or "edge" in eid.lower() or "pipe" in eid.lower() or "flow" in eid.lower()):
                continue
            segs: List[Tuple[Tuple[float, float], Tuple[float, float]]] = []
            if tag == "line":
                x1, y1, x2, y2 = _f(el.attrib.get("x1")), _f(el.attrib.get("y1")), _f(el.attrib.get("x2")), _f(el.attrib.get("y2"))
                if None not in (x1, y1, x2, y2):
                    segs.append(((x1, y1), (x2, y2)))  # type: ignore[arg-type]
            else:
                nums = [float(n) for n in NUM_PAIR_RE.findall(el.attrib.get("d", ""))]
                if len(nums) >= 4:
                    segs.append(((nums[0], nums[1]), (nums[-2], nums[-1])))
            for p1, p2 in segs:
                for tx0, ty0, tx1, ty1, txt in text_boxes:
                    if len(txt) <= 2:
                        continue
                    if _segment_hits_box(p1, p2, (tx0 + 2.0, ty0 + 2.0, tx1 - 2.0, ty1 - 2.0)):
                        edge_hits.append({"edge_id": eid or tag, "text": txt[:40]})
                        break
        if edge_hits:
            issues.append(f"edge_text_collisions: {len(edge_hits)}")

    # Mode-specific checks
    if mode == "bio":
        italic_genes = ["".join(e.itertext()).strip() for e in root.iter() if _local_tag(e.tag) in ("text", "tspan") and e.attrib.get("font-style") == "italic" and "".join(e.itertext()).strip()]
        info["italic_gene_count"] = len(italic_genes)
        info["tbar_markers_present"] = any("tbar" in mid.lower() or "inhibit" in mid.lower() for mid in defs_ids)
    elif mode == "workflow":
        step_nums = sorted({int(m) for t in non_empty_texts for m in STEP_RE.findall(t)})
        step_gaps = sorted(set(range(1, max(step_nums) + 1)) - set(step_nums)) if len(step_nums) >= 2 and step_nums[0] == 1 else []
        info["step_numbers_found"] = step_nums
        info["step_number_gaps"] = step_gaps
        if step_gaps:
            issues.append(f"step_number_gaps: missing {step_gaps}")
    elif mode == "ga":
        vb = root.attrib.get("viewBox", "")
        info["viewBox"] = vb
        if len(non_empty_texts) > 65:
            warnings.append(f"ga_high_text_density: {len(non_empty_texts)} text labels (keep Graphical Abstracts concise)")

    has_legend = any("legend" in el.attrib.get("id", "").lower() for el in root.iter()) or any("legend" in t.lower() or "图例" in t for t in non_empty_texts)
    if not has_legend and mode != "chart":
        warnings.append("no_explicit_legend_group_or_label_detected")

    info.update({"xml_valid": True, "editable_text_count": len(non_empty_texts), "dangling_refs": dangling, "box_text_overflows": box_overflows[:10], "edge_text_collisions": edge_hits[:10]})
    return info, issues, warnings


def _inspect_pdf_eye(pdf_path: Path) -> Dict[str, Any]:
    pymupdf = _import_pymupdf()
    if pymupdf is None:
        return {"inspected": False, "reason": "pymupdf_unavailable"}
    doc = pymupdf.open(str(pdf_path))
    overlaps, overflows = [], []
    for pidx, page in enumerate(doc, start=1):
        pw, ph = float(page.rect.width), float(page.rect.height)
        boxes: List[Tuple[Tuple[float, float, float, float], str]] = []
        for blk in page.get_text("dict").get("blocks", []):
            if blk.get("type") != 0:
                continue
            for ln in blk.get("lines", []):
                txt = re.sub(r"\s+", " ", "".join(sp.get("text", "") for sp in ln.get("spans", [])).strip())
                if len(txt) < 2:
                    continue
                lb = ln.get("bbox")
                if not lb or len(lb) < 4:
                    continue
                b = (float(lb[0]), float(lb[1]), float(lb[2]), float(lb[3]))
                boxes.append((b, txt))
                if b[0] < 1.0 or b[1] < 1.0 or b[2] > pw - 1.0 or b[3] > ph - 1.0:
                    overflows.append({"page": pidx, "bbox": [round(v, 1) for v in b], "text": txt[:45]})
        for i in range(len(boxes)):
            for j in range(i + 1, len(boxes)):
                a, b = boxes[i][0], boxes[j][0]
                ix, iy = min(a[2], b[2]) - max(a[0], b[0]), min(a[3], b[3]) - max(a[1], b[1])
                if ix > 4.0 and iy > 2.5:
                    ratio = (ix * iy) / min(max(1.0, (a[2] - a[0]) * (a[3] - a[1])), max(1.0, (b[2] - b[0]) * (b[3] - b[1])))
                    if ratio > 0.08:
                        overlaps.append({"page": pidx, "ratio": round(ratio, 3), "a": boxes[i][1][:35], "b": boxes[j][1][:35]})
    doc.close()
    return {"inspected": True, "pdf_text_overlaps": overlaps[:12], "pdf_boundary_overflows": overflows[:12]}


def _inspect_png_eye(png_path: Path) -> Dict[str, Any]:
    try:
        from PIL import Image, ImageStat  # type: ignore

        with Image.open(png_path) as im:
            rgb = im.convert("RGB")
            w, h = rgb.size
            mean_std = sum(ImageStat.Stat(rgb).stddev) / 3.0
            px = rgb.load()
            ink, total = 0, 0
            for x in range(0, w, max(1, w // 200)):
                for y in (0, h - 1):
                    r, g, b = px[x, y]
                    total += 1
                    if r < 240 or g < 240 or b < 240:
                        ink += 1
            for y in range(0, h, max(1, h // 200)):
                for x in (0, w - 1):
                    r, g, b = px[x, y]
                    total += 1
                    if r < 240 or g < 240 or b < 240:
                        ink += 1
            clip_ratio = ink / max(1, total)
            return {"inspected": True, "width_px": w, "height_px": h, "mean_rgb_std": round(mean_std, 3), "is_blank": mean_std < 1.5, "border_clip_ratio": round(clip_ratio, 3), "edge_clipped": clip_ratio > 0.03}
    except Exception as exc:
        return {"inspected": False, "error": str(exc)}


def cmd_render_and_see(args: argparse.Namespace) -> int:
    svg_path = Path(args.svg)
    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    stem = svg_path.stem

    svg_info, issues, warnings = _audit_svg_static(svg_path, args.mode)
    pdf_out = Path(args.pdf) if args.pdf else (out_dir / f"{stem}.pdf")
    png_out = Path(args.png) if args.png else (out_dir / f"{stem}.png")
    renderer_used: Optional[str] = None

    if svg_path.is_file() and not args.pdf and not args.png:
        if shutil.which("rsvg-convert"):
            try:
                subprocess.run(["rsvg-convert", "-f", "pdf", "-o", str(pdf_out), str(svg_path)], check=True, capture_output=True, timeout=30)
                subprocess.run(["rsvg-convert", "-d", "200", "-p", "200", "-f", "png", "-o", str(png_out), str(svg_path)], check=True, capture_output=True, timeout=30)
                renderer_used = "rsvg-convert"
            except Exception:
                pass
        if renderer_used is None and shutil.which("inkscape"):
            try:
                subprocess.run(["inkscape", str(svg_path), f"--export-filename={pdf_out}"], check=True, capture_output=True, timeout=45)
                subprocess.run(["inkscape", str(svg_path), "--export-dpi=200", f"--export-filename={png_out}"], check=True, capture_output=True, timeout=45)
                renderer_used = "inkscape"
            except Exception:
                pass
        if renderer_used is None:
            try:
                import cairosvg  # type: ignore

                cairosvg.svg2pdf(url=str(svg_path), write_to=str(pdf_out))
                cairosvg.svg2png(url=str(svg_path), write_to=str(png_out), scale=2.0)
                renderer_used = "cairosvg"
            except Exception:
                pass
        if renderer_used is None:
            warnings.append("no_local_svg_rasterizer_available_do_not_fabricate_png_or_pdf")

    pdf_eye = _inspect_pdf_eye(pdf_out) if pdf_out.is_file() else None
    if pdf_eye and pdf_eye.get("pdf_text_overlaps"):
        issues.append(f"pdf_text_overlaps: {len(pdf_eye['pdf_text_overlaps'])}")
    if pdf_eye and pdf_eye.get("pdf_boundary_overflows"):
        issues.append(f"pdf_boundary_overflows: {len(pdf_eye['pdf_boundary_overflows'])}")

    png_eye = _inspect_png_eye(png_out) if png_out.is_file() else None
    if png_eye and png_eye.get("is_blank"):
        issues.append("png_appears_blank_or_uniform")
    if png_eye and png_eye.get("edge_clipped"):
        issues.append(f"png_edge_clipped: border_clip_ratio={png_eye.get('border_clip_ratio')}")

    print(json.dumps({"command": "render-and-see", "renderer_used": renderer_used, "svg_geometry_eye": svg_info, "pdf_geometry_eye": pdf_eye, "png_pixel_eye": png_eye, "warnings": warnings, "issues": issues, "passed": len(issues) == 0}, ensure_ascii=False, indent=2))
    return 0


def cmd_diff(args: argparse.Namespace) -> int:
    b_p, a_p = Path(args.before), Path(args.after)
    if not b_p.is_file() or not a_p.is_file():
        print(json.dumps({"command": "diff", "error": "missing_before_or_after_file"}, ensure_ascii=False, indent=2))
        return 0
    br, ar = ET.parse(b_p).getroot(), ET.parse(a_p).getroot()
    bids = {e.attrib["id"] for e in br.iter() if "id" in e.attrib}
    aids = {e.attrib["id"] for e in ar.iter() if "id" in e.attrib}
    btxt = {"".join(e.itertext()).strip() for e in br.iter() if _local_tag(e.tag) == "text"}
    atxt = {"".join(e.itertext()).strip() for e in ar.iter() if _local_tag(e.tag) == "text"}
    print(json.dumps({"command": "diff", "preserved_ids_count": len(bids & aids), "added_ids": sorted(aids - bids)[:20], "removed_ids": sorted(bids - aids)[:20], "added_texts": sorted(atxt - btxt)[:20], "removed_texts": sorted(btxt - atxt)[:20]}, ensure_ascii=False, indent=2))
    return 0


def extract_contract_keys(contract: Any) -> List[str]:
    if isinstance(contract, dict):
        if isinstance(contract.get("required_fields"), list):
            return [str(x) for x in contract["required_fields"]]
        if isinstance(contract.get("fields"), dict):
            return [str(k) for k in contract["fields"].keys()]
        if isinstance(contract.get("fields"), list):
            return [str(x) for x in contract["fields"]]
        return [str(k) for k in contract.keys() if k not in ("description", "notes", "format")]
    if isinstance(contract, list):
        return [str(x) for x in contract]
    return []


def cmd_validate(args: argparse.Namespace) -> int:
    issues, warnings = [], []
    res_p, case_p = Path(args.result), Path(args.case)
    res_obj: Dict[str, Any] = {}
    case_obj: Dict[str, Any] = {}
    if res_p.is_file():
        try:
            res_obj = json.loads(res_p.read_text(encoding="utf-8"))
        except Exception as exc:
            issues.append(f"invalid_result_json: {exc}")
    else:
        issues.append(f"missing_result_json: {res_p}")
    if case_p.is_file():
        try:
            case_obj = json.loads(case_p.read_text(encoding="utf-8"))
        except Exception as exc:
            warnings.append(f"invalid_case_json: {exc}")
    if case_obj.get("case_id") and res_obj.get("case_id") != case_obj.get("case_id"):
        issues.append("case_id_mismatch")
    missing = [k for k in extract_contract_keys(case_obj.get("output_contract")) if k not in res_obj]
    if missing:
        issues.append(f"missing_output_contract_keys: {missing}")
    out_dir = Path(args.output_dir) if args.output_dir else res_p.parent
    files = sorted(p.name for p in out_dir.iterdir() if p.is_file()) if out_dir.is_dir() else []
    print(json.dumps({"command": "validate", "missing_contract_keys": missing, "output_dir_files": files, "warnings": warnings, "issues": issues, "valid": len(issues) == 0}, ensure_ascii=False, indent=2))
    return 0


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description="Fast Geometry & Data Eye for Family A (v5.0)")
    sub = p.add_subparsers(dest="subcmd", required=True)
    sub.add_parser("env-check").set_defaults(func=cmd_env_check)
    pr = sub.add_parser("profile")
    pr.add_argument("--data", required=True)
    pr.set_defaults(func=cmd_profile)
    rs = sub.add_parser("render-and-see")
    rs.add_argument("--svg", required=True)
    rs.add_argument("--out-dir", required=True)
    rs.add_argument("--mode", default="general", choices=("general", "chart", "bio", "workflow", "ga"))
    rs.add_argument("--pdf", default=None)
    rs.add_argument("--png", default=None)
    rs.set_defaults(func=cmd_render_and_see)
    df = sub.add_parser("diff")
    df.add_argument("--before", required=True)
    df.add_argument("--after", required=True)
    df.set_defaults(func=cmd_diff)
    va = sub.add_parser("validate")
    va.add_argument("--result", required=True)
    va.add_argument("--case", required=True)
    va.add_argument("--output-dir", default=None)
    va.set_defaults(func=cmd_validate)
    return p


def main() -> int:
    return build_parser().parse_args().func(build_parser().parse_args())


if __name__ == "__main__":
    sys.exit(main())
