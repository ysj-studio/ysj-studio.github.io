"""YSJ STUDIO v12.0 — Interactive Space Bubble -> Wall/Insulation/Material Detail -> CAD/BIM Sync Engine."""
from __future__ import annotations
import datetime
import json
from pathlib import Path
from typing import Any


EXTERIOR_MATERIALS = [
    {"id": "ceramic_siding", "name": "세라믹사이딩 (벽돌/스톤 질감)", "thick_mm": 18, "lambda": 0.16, "color": "#E8DFD1", "d5_hint": "Warm beige ceramic brick siding"},
    {"id": "real_zinc",      "name": "리얼징크 (돌출이음 다크차콜)",   "thick_mm": 25, "lambda": 0.17, "color": "#333940", "d5_hint": "Matte dark charcoal standing-seam zinc"},
    {"id": "brick_red",      "name": "치장벽돌 (적벽돌/고벽돌 0.5B)",  "thick_mm": 90, "lambda": 0.60, "color": "#9A5B44", "d5_hint": "Textured clay masonry brick"},
    {"id": "exposed_rc",     "name": "노출콘크리트 (제물치장)",        "thick_mm": 0,  "lambda": 1.60, "color": "#B8B6B0", "d5_hint": "Architectural board-formed concrete"},
    {"id": "stucco",         "name": "스타코플렉스 (화이트/웜그레이)", "thick_mm": 10, "lambda": 0.45, "color": "#EFECE6", "d5_hint": "Matte warm white exterior stucco"},
    {"id": "limestone",      "name": "라임스톤 / 화강석 건식붙임",     "thick_mm": 30, "lambda": 1.10, "color": "#D6D1C7", "d5_hint": "Honed natural limestone cladding"},
    {"id": "wood_louver",    "name": "탄화목 / 적삼목 우드루버",       "thick_mm": 35, "lambda": 0.13, "color": "#8C6239", "d5_hint": "Natural cedar vertical wood louver"},
]

INSULATION_TYPES = [
    {"id": "pir",      "name": "경질우레탄폼 (준불연 PIR 2종)", "lambda": 0.023, "default_mm": 135},
    {"id": "pf",       "name": "페놀폼 보드 (PF보드 준불연)",   "lambda": 0.020, "default_mm": 120},
    {"id": "eps2",     "name": "비드법 보온판 2종 1호 (네오폴)", "lambda": 0.031, "default_mm": 180},
    {"id": "xps",      "name": "압출법 보온판 특호 (XPS)",      "lambda": 0.027, "default_mm": 160},
    {"id": "mineral",  "name": "미네랄울 / 그라스울 (불연)",    "lambda": 0.034, "default_mm": 195},
]

STRUCTURE_TYPES = [
    {"id": "rc_200",    "name": "철근콘크리트 (RC 200mm)",  "thick_mm": 200, "lambda": 1.60},
    {"id": "rc_180",    "name": "철근콘크리트 (RC 180mm)",  "thick_mm": 180, "lambda": 1.60},
    {"id": "steel_150", "name": "경량철골 스터드 (150mm)",  "thick_mm": 150, "lambda": 0.25},
    {"id": "wood_140",  "name": "경골목구조 (2x6 140mm)",   "thick_mm": 140, "lambda": 0.14},
]

INTERIOR_WALL_TYPES = [
    {"id": "stud_125", "name": "경량스터드 + 석고보드 2P (125mm)", "thick_mm": 125},
    {"id": "rc_150",   "name": "RC 내력벽 + 석고마감 (170mm)",     "thick_mm": 170},
    {"id": "brick_90", "name": "시멘트벽돌 0.5B + 미장 (120mm)",   "thick_mm": 120},
    {"id": "dry_100",  "name": "슬림 건식 칸막이 (100mm)",         "thick_mm": 100},
]

INTERIOR_FINISH_PRESETS = [
    {"id": "warm_vinyl",   "name": "따뜻한 장판 + 화이트 수성페인트", "floor": "친환경 우드 장판", "wall": "석고2P 위 수성페인트", "ceil": "석고보드 위 수성페인트"},
    {"id": "oak_porcelain","name": "오크 강마루 + 포세린타일",       "floor": "오크 강마루 / 포세린타일", "wall": "실크벽지 / 수성페인트", "ceil": "우물천장 석고 VP"},
    {"id": "minimal_birch","name": "테라조 + 자작나무 합판 포인트",  "floor": "테라조 타일 600×600", "wall": "자작나무 합판 + 도장", "ceil": "노출콘크리트 / 음향판"},
    {"id": "modern_epoxy", "name": "무광 에폭시 + 미장 마감",        "floor": "무광 셀프레벨링 에폭시", "wall": "유럽미장(스터코)", "ceil": "우드슬랫 루버 천장"},
]

REGION_WALL_LIMIT = {"중부1": 0.150, "중부2": 0.170, "남부": 0.220, "제주": 0.290}


def get_catalog() -> dict:
    return {
        "exterior_materials": EXTERIOR_MATERIALS,
        "insulation_types": INSULATION_TYPES,
        "structure_types": STRUCTURE_TYPES,
        "interior_wall_types": INTERIOR_WALL_TYPES,
        "interior_finish_presets": INTERIOR_FINISH_PRESETS,
        "region_limits": REGION_WALL_LIMIT,
    }


def _load_json(p: Path, default: Any) -> Any:
    try:
        if p.exists():
            return json.loads(p.read_text(encoding="utf-8"))
    except Exception:
        pass
    return default


def calc_wall_assembly(cfg: dict) -> dict:
    ext = next((x for x in EXTERIOR_MATERIALS if x["id"] == cfg.get("exterior_material")), EXTERIOR_MATERIALS[0])
    ins = next((x for x in INSULATION_TYPES if x["id"] == cfg.get("insulation_type")), INSULATION_TYPES[0])
    st  = next((x for x in STRUCTURE_TYPES if x["id"] == cfg.get("structure_type")), STRUCTURE_TYPES[0])
    iw  = next((x for x in INTERIOR_WALL_TYPES if x["id"] == cfg.get("interior_wall_type")), INTERIOR_WALL_TYPES[0])

    ins_mm = float(cfg.get("insulation_mm") or ins["default_mm"])
    ins_mode = cfg.get("insulation_mode") or "external"  # external | internal | cavity
    region = cfg.get("region") or "중부2"
    gypsum_mm = 19.0
    air_gap_mm = 20.0 if ext["id"] in ("ceramic_siding", "real_zinc", "limestone", "wood_louver") else 0.0

    # Thermal resistance R = Rsi(0.11) + layers + Rso(0.043)
    r_total = 0.11 + 0.043
    r_total += (gypsum_mm / 1000.0) / 0.18
    r_total += (st["thick_mm"] / 1000.0) / st["lambda"]
    r_total += (ins_mm / 1000.0) / ins["lambda"]
    if ext["thick_mm"] > 0:
        r_total += (ext["thick_mm"] / 1000.0) / ext["lambda"]
    if air_gap_mm > 0:
        r_total += 0.09  # ventilated/semi-ventilated cavity approx

    u_val = round(1.0 / r_total, 3)
    limit_u = REGION_WALL_LIMIT.get(region, 0.170)
    total_ext_mm = int(round(ext["thick_mm"] + air_gap_mm + ins_mm + st["thick_mm"] + gypsum_mm))

    if ins_mode == "external":
        layers = [
            {"name": ext["name"], "mm": ext["thick_mm"], "role": "finish_ext", "color": ext["color"]},
            {"name": "통기층/하지각관", "mm": int(air_gap_mm), "role": "air", "color": "#F1F5F9"},
            {"name": f"{ins['name']} (외단열)", "mm": int(ins_mm), "role": "insulation", "color": "#FDE68A"},
            {"name": st["name"], "mm": st["thick_mm"], "role": "structure", "color": "#94A3B8"},
            {"name": "석고보드 2P + 실내마감", "mm": int(gypsum_mm), "role": "finish_int", "color": "#FFFFFF"},
        ]
    elif ins_mode == "internal":
        layers = [
            {"name": ext["name"], "mm": ext["thick_mm"], "role": "finish_ext", "color": ext["color"]},
            {"name": "통기층/하지", "mm": int(air_gap_mm), "role": "air", "color": "#F1F5F9"},
            {"name": st["name"], "mm": st["thick_mm"], "role": "structure", "color": "#94A3B8"},
            {"name": f"{ins['name']} (내단열)", "mm": int(ins_mm), "role": "insulation", "color": "#FDE68A"},
            {"name": "석고보드 2P + 실내마감", "mm": int(gypsum_mm), "role": "finish_int", "color": "#FFFFFF"},
        ]
    else:  # cavity
        half_st = max(90, st["thick_mm"] // 2)
        layers = [
            {"name": ext["name"], "mm": max(ext["thick_mm"], 90), "role": "finish_ext", "color": ext["color"]},
            {"name": f"{ins['name']} (중단열)", "mm": int(ins_mm), "role": "insulation", "color": "#FDE68A"},
            {"name": st["name"], "mm": half_st, "role": "structure", "color": "#94A3B8"},
            {"name": "석고보드 2P + 실내마감", "mm": int(gypsum_mm), "role": "finish_int", "color": "#FFFFFF"},
        ]
    layers = [ly for ly in layers if ly["mm"] > 0]
    return {
        "total_ext_mm": total_ext_mm,
        "interior_wall_mm": iw["thick_mm"],
        "u_value": u_val,
        "limit_u": limit_u,
        "compliant": u_val <= limit_u,
        "region": region,
        "insulation_mode": ins_mode,
        "layers": layers,
        "ext_obj": ext,
        "ins_obj": ins,
        "st_obj": st,
        "iw_obj": iw,
    }


def load_bubble_design(project_dir: Path) -> dict:
    p = project_dir / "01_site" / "bubble_design_spec.json"
    saved = _load_json(p, None)
    if saved and isinstance(saved.get("rooms"), list):
        return {"ok": True, "design": saved, "catalog": get_catalog(), "calc": calc_wall_assembly(saved.get("wall_config", {}))}

    spec = _load_json(project_dir / "project_spec.json", {})
    default_design = {
        "footprint_w_mm": 14500,
        "footprint_d_mm": 13700,
        "floor_height_mm": 3600,
        "rooms": [
            {"id": "r1", "name": "다목적실(거실)", "x": 4500, "y": 5700, "w": 5200, "d": 8000, "color": "#FDBA74", "zone": "Public"},
            {"id": "r2", "name": "주방 / 식당",    "x": 4500, "y": 0,    "w": 5200, "d": 5700, "color": "#FCD34D", "zone": "Service"},
            {"id": "r3", "name": "(여) 어르신휴게","x": 9700, "y": 6500, "w": 4800, "d": 7200, "color": "#F9A8D4", "zone": "Rest"},
            {"id": "r4", "name": "화장실(여)·쉼터","x": 9700, "y": 0,    "w": 4800, "d": 6500, "color": "#93C5FD", "zone": "Core"},
            {"id": "r5", "name": "(남) 어르신휴게","x": 0,    "y": 6500, "w": 4500, "d": 7200, "color": "#86EFAC", "zone": "Rest"},
            {"id": "r6", "name": "현관·화장실(남)","x": 0,    "y": 0,    "w": 4500, "d": 6500, "color": "#CBD5E1", "zone": "Core"},
        ],
        "wall_config": {
            "region": "중부2",
            "insulation_mode": "external",
            "structure_type": "rc_200",
            "insulation_type": "pir",
            "insulation_mm": 135,
            "exterior_material": "ceramic_siding",
            "interior_wall_type": "stud_125",
            "interior_finish_preset": "warm_vinyl",
        },
        "project_name": spec.get("display_name_ko") or project_dir.name,
    }
    return {"ok": True, "design": default_design, "catalog": get_catalog(), "calc": calc_wall_assembly(default_design["wall_config"])}


def _generate_wall_detail_svg(project_dir: Path, calc: dict, title: str) -> Path:
    layers = calc["layers"]
    w_svg, h_svg = 960, 480
    total_mm = max(sum(l["mm"] for l in layers), 100)
    scale = 420.0 / total_mm
    x_cur = 120.0
    y_top, y_h = 110.0, 230.0
    rects = []
    callouts = []
    for idx, ly in enumerate(layers):
        rw = max(ly["mm"] * scale, 18.0)
        hatch = ' stroke-dasharray="4,3"' if ly["role"] == "insulation" else ""
        rects.append(f'<rect x="{x_cur:.1f}" y="{y_top}" width="{rw:.1f}" height="{y_h}" fill="{ly["color"]}" stroke="#0F172A" stroke-width="1.6"{hatch}/>')
        cx = x_cur + rw / 2
        cy = 370 + (idx % 2) * 32
        callouts.append(
            f'<line x1="{cx:.1f}" y1="{y_top+y_h}" x2="{cx:.1f}" y2="{cy-12}" stroke="#E08A3C" stroke-width="1.2"/>'
            f'<circle cx="{cx:.1f}" cy="{y_top+y_h-10}" r="3" fill="#E08A3C"/>'
            f'<text x="{cx:.1f}" y="{cy}" font-size="11.5" font-weight="700" fill="#0F172A" text-anchor="middle">{ly["name"]} ({ly["mm"]}mm)</text>'
        )
        x_cur += rw

    status_col = "#15803D" if calc["compliant"] else "#DC2626"
    status_txt = f"적합 (설계 U={calc['u_value']} ≤ 법정 {calc['limit_u']} W/㎡·K)" if calc["compliant"] else f"보강 필요 (설계 U={calc['u_value']} > 법정 {calc['limit_u']})"
    mode_ko = {"external": "외단열 (External)", "internal": "내단열 (Internal)", "cavity": "중단열 (Cavity)"}.get(calc["insulation_mode"], "외단열")

    svg = f'''<?xml version="1.0" encoding="UTF-8"?>
<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w_svg} {h_svg}" width="{w_svg}" height="{h_svg}" style="font-family:'Malgun Gothic',sans-serif;background:#FFFFFF;">
  <rect x="12" y="12" width="{w_svg-24}" height="{h_svg-24}" fill="#FFFFFF" stroke="#0F172A" stroke-width="2"/>
  <rect x="12" y="12" width="{w_svg-24}" height="64" fill="#0F172A"/>
  <text x="34" y="42" font-size="18" font-weight="700" fill="#FFFFFF">외벽 주단면 상세 (WALL ASSEMBLY DETAIL) — {title}</text>
  <text x="34" y="64" font-size="12" fill="#CBD5E1">단열방식: {mode_ko}  |  외벽 총두께: {calc["total_ext_mm"]}mm  |  내벽두께: {calc["interior_wall_mm"]}mm  |  지역: {calc["region"]}</text>
  <text x="64" y="230" font-size="12" font-weight="700" fill="#475569" text-anchor="middle">실외(EXT)</text>
  <text x="{x_cur+55:.1f}" y="230" font-size="12" font-weight="700" fill="#475569" text-anchor="middle">실내(INT)</text>
  {"".join(rects)}
  {"".join(callouts)}
  <rect x="595" y="110" width="325" height="230" fill="#F8FAFC" stroke="#CBD5E1" stroke-width="1.5"/>
  <text x="615" y="140" font-size="13" font-weight="700" fill="#0F172A">열관류율 · 벽체 스펙 요약</text>
  <line x1="615" y1="152" x2="900" y2="152" stroke="#CBD5E1"/>
  <text x="615" y="180" font-size="12" fill="#334155">• 외벽 총 두께 : <tspan font-weight="700">{calc["total_ext_mm"]} mm</tspan></text>
  <text x="615" y="206" font-size="12" fill="#334155">• 내벽 기준 두께 : <tspan font-weight="700">{calc["interior_wall_mm"]} mm</tspan></text>
  <text x="615" y="232" font-size="12" fill="#334155">• 단열 공법 : <tspan font-weight="700">{mode_ko}</tspan></text>
  <text x="615" y="258" font-size="12" fill="#334155">• 외장재 : <tspan font-weight="700">{calc["ext_obj"]["name"]}</tspan></text>
  <text x="615" y="284" font-size="12" fill="#334155">• 단열재 : <tspan font-weight="700">{calc["ins_obj"]["name"]}</tspan></text>
  <text x="615" y="318" font-size="12" font-weight="700" fill="{status_col}">✓ {status_txt}</text>
</svg>'''
    out_p = project_dir / "02_cad" / "wall_detail_section.svg"
    out_p.parent.mkdir(parents=True, exist_ok=True)
    out_p.write_text(svg, encoding="utf-8")
    return out_p


def _generate_bubble_plan_dxf(project_dir: Path, design: dict, calc: dict) -> Path:
    """Generate a clean ASCII DXF floor plan with real exterior/interior wall double lines & room labels."""
    fw = float(design.get("footprint_w_mm", 14500))
    fd = float(design.get("footprint_d_mm", 13700))
    ext_t = float(calc["total_ext_mm"])
    int_t = float(calc["interior_wall_mm"])
    rooms = design.get("rooms", [])

    ent = []
    def add_line(layer: str, x1: float, y1: float, x2: float, y2: float):
        ent.append(f"0\nLINE\n8\n{layer}\n10\n{x1:.1f}\n20\n{y1:.1f}\n11\n{x2:.1f}\n21\n{y2:.1f}\n")

    def add_rect(layer: str, x: float, y: float, w: float, d: float):
        add_line(layer, x, y, x + w, y)
        add_line(layer, x + w, y, x + w, y + d)
        add_line(layer, x + w, y + d, x, y + d)
        add_line(layer, x, y + d, x, y)

    def add_text(layer: str, x: float, y: float, h: float, txt: str):
        safe = txt.replace("\n", " ")
        ent.append(f"0\nTEXT\n8\n{layer}\n10\n{x:.1f}\n20\n{y:.1f}\n40\n{h:.1f}\n1\n{safe}\n")

    # Outer & inner lines of exterior wall (true thickness ext_t)
    add_rect("A-WALL-EXT", 0, 0, fw, fd)
    add_rect("A-WALL-EXT", ext_t, ext_t, max(fw - 2 * ext_t, 500), max(fd - 2 * ext_t, 500))

    # Room partition walls (double line int_t) & room tags
    for rm in rooms:
        rx, ry, rw, rd = float(rm["x"]), float(rm["y"]), float(rm["w"]), float(rm["d"])
        add_rect("A-WALL-INT", rx, ry, rw, rd)
        if rw > int_t * 2 and rd > int_t * 2:
            add_rect("A-WALL-INT", rx + int_t / 2, ry + int_t / 2, rw - int_t, rd - int_t)
        area_m2 = round((rw * rd) / 1_000_000.0, 2)
        add_text("A-ANNO-TEXT", rx + rw * 0.25, ry + rd * 0.52, 240, f"{rm['name']} ({area_m2}m2)")

    dxf_txt = "0\nSECTION\n2\nENTITIES\n" + "".join(ent) + "0\nENDSEC\n0\nEOF\n"
    out_dxf = project_dir / "02_cad" / "01_revit_raw" / f"{project_dir.name}_bubble_confirmed_plan.dxf"
    out_dxf.parent.mkdir(parents=True, exist_ok=True)
    out_dxf.write_text(dxf_txt, encoding="utf-8")
    return out_dxf


def commit_design_to_cad_bim(project_dir: Path, design: dict) -> dict:
    """Save confirmed bubble layout + wall/insulation/material details and sync to geometry_spec, project_spec, DXF, SVG."""
    calc = calc_wall_assembly(design.get("wall_config", {}))
    # 1. Save bubble_design_spec.json
    bs_path = project_dir / "01_site" / "bubble_design_spec.json"
    bs_path.parent.mkdir(parents=True, exist_ok=True)
    design["updated_at"] = datetime.datetime.now().isoformat(timespec="seconds")
    bs_path.write_text(json.dumps(design, ensure_ascii=False, indent=2), encoding="utf-8")

    # 2. Update geometry_spec.json (for Revit 2027 1:1 BIM sync)
    gs_path = project_dir / "geometry_spec.json"
    gs = _load_json(gs_path, {})
    gs["footprint_mm"] = {"width": design.get("footprint_w_mm", 14500), "depth": design.get("footprint_d_mm", 13700)}
    gs["wall_assembly"] = {
        "exterior_thickness_mm": calc["total_ext_mm"],
        "interior_thickness_mm": calc["interior_wall_mm"],
        "insulation_mode": calc["insulation_mode"],
        "insulation_type": calc["ins_obj"]["name"],
        "exterior_material": calc["ext_obj"]["name"],
        "u_value_w_m2k": calc["u_value"],
        "layers": calc["layers"],
    }
    gs["rooms_mm"] = design.get("rooms", [])
    gs_path.write_text(json.dumps(gs, ensure_ascii=False, indent=2), encoding="utf-8")

    # 3. Update project_spec.json (rooms finish schedule + exterior cladding)
    ps_path = project_dir / "project_spec.json"
    ps = _load_json(ps_path, {})
    fin_preset = next((x for x in INTERIOR_FINISH_PRESETS if x["id"] == design.get("wall_config", {}).get("interior_finish_preset")), INTERIOR_FINISH_PRESETS[0])
    ps["wall_detail"] = gs["wall_assembly"]
    ps["rooms"] = [
        {
            "floor": "1F",
            "name": rm["name"],
            "floor_fin": fin_preset["floor"],
            "base": "지정 걸레받이 H80",
            "wall": fin_preset["wall"],
            "ceil": fin_preset["ceil"],
            "note": f"면적 {round(float(rm['w'])*float(rm['d'])/1e6, 2)}㎡ · {rm.get('zone', '')}",
        }
        for rm in design.get("rooms", [])
    ]
    ps["rooms"].append({
        "floor": "외부",
        "name": "외벽 / 단열 구성",
        "floor_fin": "-",
        "base": "화강석 걸레받이 H300",
        "wall": f"{calc['ext_obj']['name']} + {calc['ins_obj']['name']} ({calc['insulation_mode']})",
        "ceil": "리얼징크 지붕 마감",
        "note": f"외벽 {calc['total_ext_mm']}mm · U={calc['u_value']} W/㎡·K",
    })
    ps_path.write_text(json.dumps(ps, ensure_ascii=False, indent=2), encoding="utf-8")

    # 4. Generate Wall Detail SVG + Confirmed Plan DXF
    svg_p = _generate_wall_detail_svg(project_dir, calc, ps.get("display_name_ko") or project_dir.name)
    dxf_p = _generate_bubble_plan_dxf(project_dir, design, calc)

    return {
        "ok": True,
        "calc": calc,
        "geometry_spec": str(gs_path),
        "wall_detail_svg": str(svg_p),
        "plan_dxf": str(dxf_p),
        "summary": f"확정 완료! 외벽 {calc['total_ext_mm']}mm(U={calc['u_value']}) · 내벽 {calc['interior_wall_mm']}mm → CAD DXF + 외벽상세 SVG + Revit geometry_spec 동시 반영됨",
    }
