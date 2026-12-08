"""YSJ STUDIO v13.0 — Graduation Thesis Master Workflow Engine.
1. 3D-Base Geometry-Locked AI Retouching & Make2D Axonometric Prompt Generator
2. Weekly Critique Revision Tracker + 1-Click Rebuild (Panel + Portfolio)
3. Mega-Scale Physical Model 3D-Print Bed Tiling & Laser-Cut Split Guide SVG (1:500 / 1:300 / 1:200)
"""
from __future__ import annotations
import datetime
import json
import math
from pathlib import Path
from typing import Any


RETOUCH_STYLES = {
    "cloud_nine": {
        "name": "Cloud Nine (저채도 쿨그레이 + 웜우드 공모전 톤)",
        "render_prompt": (
            "Retouch this exact 3D base render from Rhino/Revit/D5 while keeping 100% of the building geometry, "
            "structural grid, window divisions, floor heights, and camera angle strictly locked without altering a single structural line. "
            "Apply a refined Korean architectural competition aesthetic: desaturated cool overcast sky, soft diffused daylight, "
            "matte exposed concrete, low-iron architectural glass with subtle reflections, warm pale oak accents, "
            "restrained low-saturation deciduous trees, and realistic human scale figures in muted neutral clothing."
        ),
        "make2d_prompt": (
            "Overlay subtle architectural competition graphics onto this exact Make2D / Revit isometric line drawing without modifying any existing black linework: "
            "add soft translucent pale-gray ground shadow washes, restrained pastel program zone tinting (muted slate blue, warm sand, soft sage), "
            "clean thin circulation arrows, and minimal architectural scale trees and people."
        ),
    },
    "atelier": {
        "name": "Atelier (서정적 미스트 · 미니멀 감성 톤)",
        "render_prompt": (
            "Enhance this exact 3D architectural base render while keeping 100% of the massing, openings, structural frame, and perspective untouched. "
            "Transform the atmosphere into a quiet, poetic architectural photograph: soft misty mountain/urban backdrop, "
            "gentle diffused morning light, tactile board-formed concrete and pale timber textures, natural meadow/stone ground, "
            "and quiet, sparse human figures."
        ),
        "make2d_prompt": (
            "Refine this exact architectural Make2D linework into a minimalist poetic exploded axonometric diagram on pure white background: "
            "keep all hairline vector lines crisp and unchanged, add ultra-light gray ambient occlusion shading and delicate monochrome tree silhouettes."
        ),
    },
    "borderwall": {
        "name": "Borderwall (하이콘트라스트 모노크롬 + 포인트 라인)",
        "render_prompt": (
            "Retouch this exact 3D base render keeping 100% of the structural geometry and perspective locked. "
            "Apply a dramatic high-contrast monochrome architectural competition look: deep charcoal/black sky or moody overcast backdrop, "
            "crisp directional sunlight casting sharp architectural shadows, monochrome concrete/steel materiality, and clean white human silhouettes."
        ),
        "make2d_prompt": (
            "Style this exact Make2D architectural axonometric on a deep charcoal-black background with crisp white vector linework, "
            "subtle architectural shading, and restrained cobalt-blue or amber accent lines highlighting primary circulation and structural axis."
        ),
    },
    "big_nordic": {
        "name": "BIG Nordic (활기찬 북유럽 오후 직사광 톤)",
        "render_prompt": (
            "Retouch this exact 3D base render keeping 100% of the building geometry, facade bays, and camera perspective locked. "
            "Apply bright crisp Scandinavian late-afternoon sunlight, clear sky with light clouds, rich natural timber and glass reflections, "
            "lush green urban landscaping, and lively diverse visitors activating the public plaza."
        ),
        "make2d_prompt": (
            "Convert this exact 3D isometric linework into a crisp BIG-style architectural diagram on clean white background: "
            "keep all building geometry exact, add bold clean color-coded program volumes and crisp directional arrows for sunlight, views, and public circulation."
        ),
    },
}


def ensure_base_3d_folder(project_dir: Path) -> Path:
    d = project_dir / "04_render" / "00_base_3d"
    d.mkdir(parents=True, exist_ok=True)
    return d


def get_retouch_kit(project_dir: Path, style_key: str = "cloud_nine") -> dict:
    base_dir = ensure_base_3d_folder(project_dir)
    exts = {".png", ".jpg", ".jpeg", ".webp"}
    files = [p.name for p in sorted(base_dir.iterdir()) if p.is_file() and p.suffix.lower() in exts]
    st = RETOUCH_STYLES.get(style_key, RETOUCH_STYLES["cloud_nine"])
    return {
        "ok": True,
        "base_dir": str(base_dir),
        "base_files": files,
        "style_key": style_key,
        "style_name": st["name"],
        "render_prompt": st["render_prompt"],
        "make2d_prompt": st["make2d_prompt"],
        "all_styles": {k: v["name"] for k, v in RETOUCH_STYLES.items()},
    }


def load_revisions(project_dir: Path) -> dict:
    rev_file = project_dir / "05_output" / "revisions" / "critique_revisions.json"
    items = []
    if rev_file.exists():
        try:
            items = json.loads(rev_file.read_text(encoding="utf-8"))
        except Exception:
            items = []
    return {"ok": True, "revisions": items, "next_rev": f"Rev.{len(items)+1:02d}"}


def record_revision(project_dir: Path, note: str, panel_style: str, panel_tone: str, panel_svg: str = "") -> dict:
    rev_dir = project_dir / "05_output" / "revisions"
    rev_dir.mkdir(parents=True, exist_ok=True)
    rev_file = rev_dir / "critique_revisions.json"
    items = []
    if rev_file.exists():
        try:
            items = json.loads(rev_file.read_text(encoding="utf-8"))
        except Exception:
            items = []
    rev_code = f"Rev.{len(items)+1:02d}"
    entry = {
        "rev": rev_code,
        "date": datetime.datetime.now().strftime("%Y-%m-%d %H:%M"),
        "note": note.strip() or "크리틱 반영 및 판넬·포트폴리오 일괄 갱신",
        "panel_style": panel_style,
        "panel_tone": panel_tone,
        "panel_svg": panel_svg,
    }
    items.insert(0, entry)
    rev_file.write_text(json.dumps(items, ensure_ascii=False, indent=2), encoding="utf-8")
    return {"ok": True, "entry": entry, "revisions": items}


def generate_model_split_guide(
    project_dir: Path,
    bldg_w_m: float = 160.0,
    bldg_d_m: float = 110.0,
    scale_denom: int = 500,
    bed_mm: float = 200.0,
    contour_layers: int = 12,
) -> dict:
    """Calculate 3D printer bed tiling & laser-cut sheet count for large-scale thesis models + output SVG guide."""
    model_w_mm = round((bldg_w_m * 1000.0) / max(scale_denom, 50), 1)
    model_d_mm = round((bldg_d_m * 1000.0) / max(scale_denom, 50), 1)
    eff_bed = max(bed_mm - 10.0, 80.0)  # 10mm safety margin
    cols = max(1, math.ceil(model_w_mm / eff_bed))
    rows = max(1, math.ceil(model_d_mm / eff_bed))
    total_tiles = cols * rows
    tile_w = round(model_w_mm / cols, 1)
    tile_d = round(model_d_mm / rows, 1)

    # A1/900x600mm laser cutter sheet estimate for contour base (2T/3T formax or mdf)
    laser_sheets = max(1, math.ceil((model_w_mm * model_d_mm * contour_layers) / (860.0 * 560.0) * 1.15))

    # Build clean vector SVG Split Guide
    W, H = 1200, 820
    pad_x, pad_y = 90, 140
    draw_w, draw_h = 740, 560
    sc = min(draw_w / max(model_w_mm, 10), draw_h / max(model_d_mm, 10))
    rw = model_w_mm * sc
    rd = model_d_mm * sc
    ox = pad_x + (draw_w - rw) / 2
    oy = pad_y + (draw_h - rd) / 2

    tiles_svg = []
    for r in range(rows):
        for c in range(cols):
            tx = ox + (c * tile_w) * sc
            ty = oy + (r * tile_d) * sc
            tw = tile_w * sc
            td = tile_d * sc
            code = f"T{r+1}-{c+1}"
            tiles_svg.append(
                f'<rect x="{tx:.1f}" y="{ty:.1f}" width="{tw:.1f}" height="{td:.1f}" fill="#EFF6FF" stroke="#1D4ED8" stroke-width="2" stroke-dasharray="6,4"/>'
                f'<text x="{tx+tw/2:.1f}" y="{ty+td/2-4:.1f}" font-size="16" font-weight="700" fill="#1E3A8A" text-anchor="middle">{code}</text>'
                f'<text x="{tx+tw/2:.1f}" y="{ty+td/2+16:.1f}" font-size="11" fill="#475569" text-anchor="middle">{tile_w:.0f}×{tile_d:.0f}mm</text>'
            )

    svg = f'''<?xml version="1.0" encoding="UTF-8"?>
<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}" style="font-family:'Malgun Gothic',sans-serif;background:#FFFFFF;">
  <rect x="14" y="14" width="{W-28}" height="{H-28}" fill="#FFFFFF" stroke="#0F172A" stroke-width="2"/>
  <rect x="14" y="14" width="{W-28}" height="74" fill="#0F172A"/>
  <text x="38" y="48" font-size="20" font-weight="700" fill="#FFFFFF">대규모 졸업설계 물리 모형 분할 제작 가이드 (1:{scale_denom}) — {project_dir.name}</text>
  <text x="38" y="72" font-size="12" fill="#CBD5E1">실물 대지/매스: {bldg_w_m}m × {bldg_d_m}m  |  모형 크기: {model_w_mm}mm × {model_d_mm}mm  |  3D 프린터 베드: {bed_mm:.0f}×{bed_mm:.0f}mm</text>

  <rect x="{ox:.1f}" y="{oy:.1f}" width="{rw:.1f}" height="{rd:.1f}" fill="none" stroke="#0F172A" stroke-width="3"/>
  {"".join(tiles_svg)}
  <text x="{ox+rw/2:.1f}" y="{oy-16:.1f}" font-size="13" font-weight="700" fill="#0F172A" text-anchor="middle">전체 모형 폭 W = {model_w_mm:.1f} mm ({cols}분할)</text>
  <text x="{ox+rw/2:.1f}" y="{oy+rd+26:.1f}" font-size="12" fill="#64748B" text-anchor="middle">파란 점선 = 3D 프린터 분할 절단선 (조립용 Ø3mm 네오디뮴 자석 또는 다웰핀 홀 권장)</text>

  <rect x="865" y="120" width="295" height="620" fill="#F8FAFC" stroke="#CBD5E1" stroke-width="1.5"/>
  <text x="885" y="155" font-size="14" font-weight="700" fill="#0F172A">모형 제작 발주 · 분할 요약</text>
  <line x1="885" y1="168" x2="1140" y2="168" stroke="#CBD5E1"/>
  <text x="885" y="200" font-size="12.5" fill="#334155">• 모형 축척 : <tspan font-weight="700">1 : {scale_denom}</tspan></text>
  <text x="885" y="228" font-size="12.5" fill="#334155">• 완성 모형 크기 : <tspan font-weight="700">{model_w_mm:.0f} × {model_d_mm:.0f} mm</tspan></text>
  <text x="885" y="256" font-size="12.5" fill="#334155">• 3D 프린터 분할 : <tspan font-weight="700" fill="#1D4ED8">{cols} × {rows} = 총 {total_tiles}조각</tspan></text>
  <text x="885" y="284" font-size="12.5" fill="#334155">• 1조각 크기 : <tspan font-weight="700">{tile_w:.0f} × {tile_d:.0f} mm</tspan></text>
  <text x="885" y="312" font-size="12.5" fill="#334155">• 콘타 적층 수 : <tspan font-weight="700">{contour_layers}층 (2T/3T 포맥스)</tspan></text>
  <text x="885" y="340" font-size="12.5" fill="#334155">• 레이저 원판(900×600) : <tspan font-weight="700">약 {laser_sheets}장</tspan></text>
  <line x1="885" y1="370" x2="1140" y2="370" stroke="#CBD5E1"/>
  <text x="885" y="400" font-size="12" font-weight="700" fill="#B45309">실전 제작 팁 (대규모 복합시설)</text>
  <text x="885" y="426" font-size="11" fill="#475569">1. 매스 본체: 3D 프린터 {total_tiles}분할 PLA 무광 화이트</text>
  <text x="885" y="448" font-size="11" fill="#475569">2. 지형 베이스: 2T~3T 백색 포맥스/아크릴 레이저컷</text>
  <text x="885" y="470" font-size="11" fill="#475569">3. 아트리움/단면: 1:200 단면 모형 별도 분리 제작</text>
  <text x="885" y="492" font-size="11" fill="#475569">4. 접합부: 분할면에 0.2mm 공차 + 순간접착/자석</text>
</svg>'''

    out_dir = project_dir / "06_model"
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / f"{project_dir.name}_model_split_1_{scale_denom}.svg"
    out_path.write_text(svg, encoding="utf-8")
    return {
        "ok": True,
        "svg_path": str(out_path),
        "model_w_mm": model_w_mm,
        "model_d_mm": model_d_mm,
        "cols": cols,
        "rows": rows,
        "total_tiles": total_tiles,
        "laser_sheets": laser_sheets,
    }
