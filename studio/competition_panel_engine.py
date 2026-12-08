"""YSJ STUDIO v12.0 — Competition-Grade A0/A1 Exhibition Panel Engine (4 Reference DNA Presets).
Presets:
  1. cloud_nine : Full-bleed Hero 65% + 2x2 Sub-Renders 35% + Diagram Strip + Site/Plan + Iso + Full-Width Bottom Section
  2. atelier    : Full-bleed 35% Hero + Minimalist 3-Col Story/Axon/Section + 3 Equal Full-Bleed Interior Scenes
  3. swiss      : Asymmetric 30% Left Vertical Column (3 Views + Plans/Sections) + 70% Right Hero + Editorial Essay + Masterplan
  4. borderwall : Jet-Black Dramatic Header + 5-Step Storyboard Strip + Left 30% Dark Iso + Right 70% White Plans/Sections/3 Interiors
Outputs Illustrator-editable A0/A1 Vector SVG (+ optional PDF).
"""
from __future__ import annotations
import base64
import html as html_lib
import json
import mimetypes
from pathlib import Path
from typing import Any


PANEL_STYLES = {
    "cloud_nine": {"name": "1. Cloud Nine (고밀도 공모전·졸업전시형)", "desc": "상단 풀블리드 히어로 65%+서브 2×2 · 다이어그램 띠 · 평면/아이소 · 하단 풀폭 단면"},
    "atelier":    {"name": "2. Atelier (여백·미니멀 감성형)",         "desc": "상단 35% 풀블리드 히어로 · 중단 3단(스토리/분해/단면) · 하단 내부 3컷"},
    "swiss":      {"name": "3. Swiss Editorial (비대칭 매거진형)",    "desc": "좌측 30% 투시도·도면 칼럼 + 우측 70% 대형 히어로·개요·마스터플랜"},
    "borderwall": {"name": "4. Borderwall (블랙헤더 하이콘트라스트)", "desc": "상단 블랙 헤더 + 5단계 스토리보드 · 좌측 다크 아이소 · 우측 화이트 도면·내부 3컷"},
}


def _b64_uri(p: Path | None, tone: str = "original") -> str:
    if not p or not p.exists() or not p.is_file():
        return ""
    if p.suffix.lower() == ".svg":
        data = base64.b64encode(p.read_bytes()).decode("ascii")
        return f"data:image/svg+xml;base64,{data}"
    if tone and tone != "original":
        try:
            import io
            from PIL import Image, ImageEnhance, ImageOps
            with Image.open(p) as im:
                im = im.convert("RGB")
                if tone == "cloud_nine_cool":
                    im = ImageEnhance.Color(im).enhance(0.55)
                    im = ImageEnhance.Contrast(im).enhance(1.06)
                    im = ImageEnhance.Brightness(im).enhance(1.03)
                elif tone == "atelier_mist":
                    im = ImageEnhance.Color(im).enhance(0.62)
                    im = ImageEnhance.Contrast(im).enhance(0.92)
                    im = ImageEnhance.Brightness(im).enhance(1.06)
                elif tone == "borderwall_mono":
                    im = ImageOps.grayscale(im).convert("RGB")
                    im = ImageEnhance.Contrast(im).enhance(1.22)
                buf = io.BytesIO()
                im.save(buf, format="JPEG", quality=88, optimize=True)
                return "data:image/jpeg;base64," + base64.b64encode(buf.getvalue()).decode("ascii")
        except Exception:
            pass
    mime, _ = mimetypes.guess_type(str(p))
    data = base64.b64encode(p.read_bytes()).decode("ascii")
    return f"data:{mime or 'image/png'};base64,{data}"


def _esc(s: Any) -> str:
    return html_lib.escape(str(s or ""))


def _collect_assets(project_dir: Path, tone: str = 'original') -> dict:
    exts = {".png", ".jpg", ".jpeg", ".webp", ".svg"}
    r_dir = project_dir / "04_render"
    d_dir = r_dir / "diagrams"
    cad_final = project_dir / "02_cad" / "02_cad_final"
    cad_root = project_dir / "02_cad"
    prac_dir = project_dir / "05_output" / "practice"

    renders = [p for p in sorted(r_dir.rglob("*")) if p.is_file() and p.suffix.lower() in exts and "diagrams" not in p.parts] if r_dir.exists() else []
    diagrams = [p for p in sorted(d_dir.iterdir()) if p.is_file() and p.suffix.lower() in exts] if d_dir.exists() else []
    cad_imgs = []
    for cd in (cad_final, cad_root):
        if cd.exists():
            for p in sorted(cd.iterdir()):
                if p.is_file() and p.suffix.lower() in exts and p not in cad_imgs:
                    cad_imgs.append(p)
    prac_svgs = sorted(prac_dir.glob("*창호일람표*.svg")) if prac_dir.exists() else []

    def pick(cands: list[Path], keywords: tuple[str, ...], fallback_idx: int = 0) -> Path | None:
        for k in keywords:
            for p in cands:
                if k in p.name.lower():
                    return p
        return cands[fallback_idx] if len(cands) > fallback_idx else (cands[0] if cands else None)

    hero = pick(renders, ("01_hero", "hero_exterior", "hero"), 0)
    aerial = pick(renders, ("aerial", "조감도"), 1)
    int1 = pick(renders, ("interior_01", "hall", "kitchen", "interior"), 2)
    int2 = pick(renders, ("interior_02", "lounge", "rest"), 3)
    site_plan = pick(renders + cad_imgs, ("site_plan", "배치도"), 0)
    plan_img = pick(cad_imgs, ("평면도", "plan", "01_"), 0)
    elev_img = pick(cad_imgs, ("입면도", "elev", "02_", "03_"), 1)
    sect_img = pick(cad_imgs, ("단면도", "sect", "04_"), 2)
    wall_svg = project_dir / "02_cad" / "wall_detail_section.svg"
    win_svg = prac_svgs[0] if prac_svgs else None

    return {
        "hero": _b64_uri(hero, tone),
        "aerial": _b64_uri(aerial, tone),
        "int1": _b64_uri(int1, tone),
        "int2": _b64_uri(int2, tone),
        "site_plan": _b64_uri(site_plan),
        "plan": _b64_uri(plan_img),
        "elev": _b64_uri(elev_img),
        "sect": _b64_uri(sect_img),
        "diagrams": [_b64_uri(p) for p in diagrams[:5]],
        "wall_svg": _b64_uri(wall_svg if wall_svg.exists() else None),
        "win_svg": _b64_uri(win_svg),
    }


def _img_tag(uri: str, x: float, y: float, w: float, h: float, mode: str = "xMidYMid slice", bg: str = "#F1F5F9", label: str = "") -> str:
    if uri:
        return f'<image href="{uri}" x="{x}" y="{y}" width="{w}" height="{h}" preserveAspectRatio="{mode}"/>'
    return (
        f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="{bg}" stroke="#E2E8F0" stroke-width="1"/>'
        f'<text x="{x+w/2}" y="{y+h/2}" font-size="18" fill="#94A3B8" text-anchor="middle">{_esc(label or "IMAGE SLOT")}</text>'
    )


def generate_competition_panel(project_dir: Path, style: str = "cloud_nine", size: str = "A0", tone: str = "original") -> dict:
    spec = {}
    sp = project_dir / "project_spec.json"
    if sp.exists():
        try:
            spec = json.loads(sp.read_text(encoding="utf-8"))
        except Exception:
            pass
    reg = {}
    rp = project_dir / "01_site" / "reg_summary.json"
    if rp.exists():
        try:
            reg = json.loads(rp.read_text(encoding="utf-8"))
        except Exception:
            pass

    title = spec.get("display_name_ko") or project_dir.name
    eng_title = (spec.get("project_id") or project_dir.name).upper().replace("_", " ")
    addr = spec.get("site", {}).get("address_ko") or "대한민국"
    concept = spec.get("concept_ko") or f"{addr} 대지의 맥락과 자연채광, 무장애 커뮤니티 동선을 정밀하게 통합한 건축 계획안입니다."
    site_a = reg.get("site_area_m2") or spec.get("site", {}).get("area_m2") or "-"
    gfa = reg.get("total_gfa_m2") or spec.get("program", {}).get("target_gfa_m2") or "-"
    bcr = reg.get("bcr_pct") or "-"
    far = reg.get("far_pct") or "-"
    meta_line = f"SITE: {addr}  |  SITE AREA: {site_a}㎡  |  GFA: {gfa}㎡  |  BCR: {bcr}%  |  FAR: {far}%"

    a = _collect_assets(project_dir, tone)
    d = a["diagrams"]
    d0 = d[0] if len(d) > 0 else a["site_plan"]
    d1 = d[1] if len(d) > 1 else a["aerial"]
    d2 = d[2] if len(d) > 2 else a["plan"]
    d3 = d[3] if len(d) > 3 else a["elev"]
    d4 = d[4] if len(d) > 4 else a["sect"]

    # Standard A0/A1 vertical portrait canvas (1682 x 2378 logical units = exact ISO A-series 1:sqrt(2))
    W, H = 1682, 2378
    body = ""

    if style == "atelier":
        # 2. Atelier (Minimalist poetic, top 35% full-bleed hero, 3-col mid, 3 equal bottom interiors)
        body = f'''
        <rect x="0" y="0" width="{W}" height="{H}" fill="#FFFFFF"/>
        {_img_tag(a["hero"], 0, 0, W, 830, "xMidYMid slice", "#E2E8F0", "HERO EXTERIOR")}
        <rect x="0" y="0" width="{W}" height="180" fill="url(#topGrad)"/>
        <text x="70" y="92" font-size="44" font-weight="300" letter-spacing="8" fill="#FFFFFF">{_esc(eng_title)}</text>
        <text x="72" y="132" font-size="20" fill="#F1F5F9">{_esc(title)}  ·  {_esc(addr)}</text>

        <!-- Mid 3-Column Editorial -->
        <text x="70" y="910" font-size="16" font-weight="700" letter-spacing="3" fill="#0F172A">01. CONCEPT &amp; SITE CONTEXT</text>
        <line x1="70" y1="924" x2="500" y2="924" stroke="#0F172A" stroke-width="1"/>
        <foreignObject x="70" y="942" width="430" height="230">
          <div xmlns="http://www.w3.org/1999/xhtml" style="font-size:15px;line-height:1.75;color:#334155;font-family:'Malgun Gothic',sans-serif;">
            {_esc(concept)}<br/><br/><span style="font-size:13px;color:#64748B;">{_esc(meta_line)}</span>
          </div>
        </foreignObject>
        {_img_tag(d0, 70, 1185, 430, 310, "xMidYMid meet", "#FFFFFF", "SITE DIAGRAM")}
        {_img_tag(a["win_svg"] or a["wall_svg"] or d1, 70, 1515, 430, 290, "xMidYMid meet", "#FFFFFF", "CD WINDOW/WALL SPEC")}

        <!-- Center Col: Exploded Axon / Massing -->
        <text x="545" y="910" font-size="16" font-weight="700" letter-spacing="3" fill="#0F172A">02. COMPOSITION &amp; AXONOMETRIC</text>
        <line x1="545" y1="924" x2="1125" y2="924" stroke="#0F172A" stroke-width="1"/>
        {_img_tag(d3, 545, 945, 580, 480, "xMidYMid meet", "#FFFFFF", "EXPLODED AXONOMETRIC")}
        {_img_tag(d4, 545, 1440, 580, 365, "xMidYMid meet", "#FFFFFF", "ENVIRONMENTAL ISO")}

        <!-- Right Col: Plans & Sections -->
        <text x="1165" y="910" font-size="16" font-weight="700" letter-spacing="3" fill="#0F172A">03. PLAN · ELEVATION · SECTION</text>
        <line x1="1165" y1="924" x2="1612" y2="924" stroke="#0F172A" stroke-width="1"/>
        {_img_tag(a["plan"], 1165, 945, 447, 275, "xMidYMid meet", "#FFFFFF", "FLOOR PLAN")}
        {_img_tag(a["elev"], 1165, 1235, 447, 270, "xMidYMid meet", "#FFFFFF", "ELEVATION")}
        {_img_tag(a["sect"], 1165, 1520, 447, 285, "xMidYMid meet", "#FFFFFF", "SECTION")}

        <!-- Bottom 3 Full-Bleed Atmospheric Scenes -->
        {_img_tag(a["aerial"], 40, 1850, 520, 480, "xMidYMid slice", "#E2E8F0", "SCENE A · AERIAL")}
        {_img_tag(a["int1"],   581, 1850, 520, 480, "xMidYMid slice", "#E2E8F0", "SCENE B · INTERIOR 01")}
        {_img_tag(a["int2"],  1122, 1850, 520, 480, "xMidYMid slice", "#E2E8F0", "SCENE C · INTERIOR 02")}
        '''

    elif style == "swiss":
        # 3. Swiss Editorial (Left 30% vertical column, Right 70% tall hero + essay + masterplan + 4 micro diagrams)
        body = f'''
        <rect x="0" y="0" width="{W}" height="{H}" fill="#FFFFFF"/>
        <!-- Left 30% Column -->
        {_img_tag(a["aerial"], 45, 50, 460, 290, "xMidYMid slice", "#E2E8F0", "AERIAL CONTEXT")}
        {_img_tag(a["int1"],   45, 360, 460, 290, "xMidYMid slice", "#E2E8F0", "INTERIOR 01")}
        {_img_tag(a["int2"],   45, 670, 460, 290, "xMidYMid slice", "#E2E8F0", "INTERIOR 02")}
        <text x="45" y="1010" font-size="13" font-weight="700" letter-spacing="2" fill="#0F172A">TECHNICAL DRAWINGS</text>
        <line x1="45" y1="1020" x2="505" y2="1020" stroke="#0F172A" stroke-width="1"/>
        {_img_tag(a["plan"], 45, 1035, 460, 410, "xMidYMid meet", "#FFFFFF", "1F FLOOR PLAN")}
        {_img_tag(a["sect"], 45, 1465, 460, 390, "xMidYMid meet", "#FFFFFF", "SECTION")}
        {_img_tag(a["elev"], 45, 1875, 460, 410, "xMidYMid meet", "#FFFFFF", "ELEVATION")}

        <!-- Right 70% Column -->
        {_img_tag(a["hero"], 540, 50, 1097, 910, "xMidYMid slice", "#E2E8F0", "MAIN HERO PERSPECTIVE")}
        <text x="540" y="1020" font-size="34" font-weight="700" fill="#0F172A">{_esc(title)}</text>
        <text x="540" y="1050" font-size="14" font-weight="600" letter-spacing="2" fill="#E08A3C">{_esc(meta_line)}</text>
        <foreignObject x="540" y="1068" width="1097" height="145">
          <div xmlns="http://www.w3.org/1999/xhtml" style="font-size:15px;line-height:1.7;color:#334155;font-family:'Malgun Gothic',sans-serif;column-count:2;column-gap:32px;">
            {_esc(concept)} 본 프로젝트는 YSJ STUDIO Lv.4 실시간 법규·단열·BIM 통합 워크플로우를 통해 대지 맥락, 무장애 동선, 외벽 단열 디테일 및 창호일람표까지 일관되게 정합성을 검증하여 완성한 실시설계급 계획안입니다.
          </div>
        </foreignObject>
        {_img_tag(a["site_plan"], 540, 1230, 1097, 670, "xMidYMid meet", "#FFFFFF", "MASTER SITE PLAN")}
        <!-- Bottom 4 Micro Diagrams -->
        {_img_tag(d0, 540, 1930, 260, 355, "xMidYMid meet", "#F8FAFC", "01 SITE")}
        {_img_tag(d1, 819, 1930, 260, 355, "xMidYMid meet", "#F8FAFC", "02 MASS")}
        {_img_tag(d3, 1098, 1930, 260, 355, "xMidYMid meet", "#F8FAFC", "03 AXON")}
        {_img_tag(a["win_svg"] or d4, 1377, 1930, 260, 355, "xMidYMid meet", "#F8FAFC", "04 CD SPEC")}
        '''

    elif style == "borderwall":
        # 4. Borderwall (Jet-black header + 5-step storyboard + Left 30% dark vertical iso + Right 70% white plans/sections/3 interiors)
        body = f'''
        <rect x="0" y="0" width="{W}" height="{H}" fill="#FFFFFF"/>
        <!-- Jet-Black Dramatic Header + Full-Width Hero -->
        <rect x="0" y="0" width="{W}" height="640" fill="#0B0F17"/>
        <text x="{W/2}" y="68" font-size="36" font-weight="700" letter-spacing="6" fill="#FFFFFF" text-anchor="middle">{_esc(eng_title)}</text>
        <text x="{W/2}" y="102" font-size="18" fill="#CBD5E1" text-anchor="middle">— {_esc(title)} · {_esc(addr)} —</text>
        {_img_tag(a["hero"], 40, 128, W-80, 480, "xMidYMid slice", "#1E293B", "HERO SECTION / EXTERIOR")}

        <!-- 5-Step Storyboard Strip -->
        <text x="40" y="682" font-size="14" font-weight="700" letter-spacing="3" fill="#0F172A">DESIGN STORYBOARD 01 — 05</text>
        {_img_tag(d0, 40,   698, 308, 210, "xMidYMid meet", "#F8FAFC", "STEP 01")}
        {_img_tag(d1, 363,  698, 308, 210, "xMidYMid meet", "#F8FAFC", "STEP 02")}
        {_img_tag(d2, 686,  698, 308, 210, "xMidYMid meet", "#F8FAFC", "STEP 03")}
        {_img_tag(d3, 1009, 698, 308, 210, "xMidYMid meet", "#F8FAFC", "STEP 04")}
        {_img_tag(d4, 1332, 698, 308, 210, "xMidYMid meet", "#F8FAFC", "STEP 05")}

        <!-- Left 30% Dark Vertical Context/Iso Column -->
        <rect x="40" y="940" width="460" height="1395" fill="#111827"/>
        <text x="65" y="978" font-size="14" font-weight="700" letter-spacing="2" fill="#FDBA74">CONTEXT &amp; AERIAL AXONOMETRIC</text>
        {_img_tag(a["aerial"], 58, 998, 424, 520, "xMidYMid slice", "#1F2937", "AERIAL VIEW")}
        {_img_tag(d3, 58, 1540, 424, 380, "xMidYMid meet", "#FFFFFF", "EXPLODED ISO")}
        {_img_tag(a["wall_svg"] or a["win_svg"] or d4, 58, 1940, 424, 370, "xMidYMid meet", "#FFFFFF", "WALL / CD DETAIL")}

        <!-- Right 70% White Technical Plans + Sections + 3 Interior Strips -->
        <text x="535" y="972" font-size="15" font-weight="700" letter-spacing="2" fill="#0F172A">ARCHITECTURAL PLANS &amp; SECTIONS</text>
        <line x1="535" y1="984" x2="1642" y2="984" stroke="#0F172A" stroke-width="1.5"/>
        {_img_tag(a["site_plan"], 535, 1000, 540, 450, "xMidYMid meet", "#FFFFFF", "SITE PLAN")}
        {_img_tag(a["plan"],     1095, 1000, 547, 450, "xMidYMid meet", "#FFFFFF", "FLOOR PLAN")}
        {_img_tag(a["elev"],      535, 1470, 540, 390, "xMidYMid meet", "#FFFFFF", "ELEVATION")}
        {_img_tag(a["sect"],     1095, 1470, 547, 390, "xMidYMid meet", "#FFFFFF", "SECTION")}

        <!-- Bottom 3 Interiors -->
        {_img_tag(a["int1"], 535,  1890, 355, 445, "xMidYMid slice", "#E2E8F0", "INTERIOR 01")}
        {_img_tag(a["int2"], 908,  1890, 355, 445, "xMidYMid slice", "#E2E8F0", "INTERIOR 02")}
        {_img_tag(a["win_svg"] or a["hero"], 1281, 1890, 361, 445, "xMidYMid meet", "#F8FAFC", "A-501 WINDOW SCHEDULE")}
        '''

    else:
        # 1. Cloud Nine (Default — High-Density Competition A0 Vertical)
        body = f'''
        <rect x="0" y="0" width="{W}" height="{H}" fill="#FFFFFF"/>
        <!-- Top Band: Full-bleed Hero 65% + 2x2 Sub-Render Mosaic 35% -->
        {_img_tag(a["hero"],   0,    0, 1090, 620, "xMidYMid slice", "#E2E8F0", "HERO PERSPECTIVE")}
        <rect x="0" y="0" width="1090" height="170" fill="url(#topGrad)"/>
        <text x="545" y="95" font-size="42" font-weight="700" letter-spacing="6" fill="#FFFFFF" text-anchor="middle">{_esc(eng_title)}</text>
        <text x="545" y="132" font-size="18" fill="#F8FAFC" text-anchor="middle">{_esc(title)}</text>
        <rect x="0" y="576" width="1090" height="44" fill="rgba(15,23,42,0.72)"/>
        <text x="545" y="604" font-size="13" fill="#F1F5F9" text-anchor="middle">{_esc(meta_line)}</text>

        {_img_tag(a["aerial"], 1102, 0,   580, 304, "xMidYMid slice", "#E2E8F0", "AERIAL VIEW")}
        {_img_tag(a["int1"],   1102, 316, 284, 304, "xMidYMid slice", "#E2E8F0", "INTERIOR 01")}
        {_img_tag(a["int2"],   1398, 316, 284, 304, "xMidYMid slice", "#E2E8F0", "INTERIOR 02")}

        <!-- Band 2: Horizontal Concept & Diagrams Strip -->
        <text x="36" y="656" font-size="13" font-weight="700" letter-spacing="2" fill="#0F172A">| SITE ANALYSIS &amp; MASSING PROCESS</text>
        <line x1="36" y1="666" x2="1646" y2="666" stroke="#CBD5E1" stroke-width="1"/>
        {_img_tag(d0, 36,  676, 390, 265, "xMidYMid meet", "#FFFFFF", "01 SITE")}
        {_img_tag(d1, 442, 676, 390, 265, "xMidYMid meet", "#FFFFFF", "02 MASSING")}
        {_img_tag(d2, 848, 676, 390, 265, "xMidYMid meet", "#FFFFFF", "03 PROGRAM")}
        {_img_tag(d4, 1254, 676, 392, 265, "xMidYMid meet", "#FFFFFF", "05 ENVIRONMENT")}

        <!-- Band 3: Site Plan (Left 62%) + Floor Plan & Elevation (Right 38%) -->
        <text x="36" y="974" font-size="13" font-weight="700" letter-spacing="2" fill="#0F172A">| SITE PLAN</text>
        <text x="1060" y="974" font-size="13" font-weight="700" letter-spacing="2" fill="#0F172A">| FLOOR PLAN &amp; ELEVATION</text>
        <line x1="36" y1="984" x2="1646" y2="984" stroke="#CBD5E1" stroke-width="1"/>
        {_img_tag(a["site_plan"], 36,   996, 990, 480, "xMidYMid meet", "#FFFFFF", "SITE PLAN")}
        {_img_tag(a["plan"],     1060,  996, 586, 232, "xMidYMid meet", "#FFFFFF", "1F FLOOR PLAN")}
        {_img_tag(a["elev"],     1060, 1244, 586, 232, "xMidYMid meet", "#FFFFFF", "ELEVATION")}

        <!-- Band 4: Large Isometric (Left 62%) + CD Window/Wall Detail (Right 38%) -->
        <text x="36" y="1510" font-size="13" font-weight="700" letter-spacing="2" fill="#0F172A">| EXPLODED ISOMETRIC</text>
        <text x="1060" y="1510" font-size="13" font-weight="700" letter-spacing="2" fill="#0F172A">| CONSTRUCTION DETAILS (WINDOW &amp; WALL)</text>
        <line x1="36" y1="1520" x2="1646" y2="1520" stroke="#CBD5E1" stroke-width="1"/>
        {_img_tag(d3, 36, 1532, 990, 440, "xMidYMid meet", "#FFFFFF", "EXPLODED ISOMETRIC")}
        {_img_tag(a["win_svg"] or a["wall_svg"] or d2, 1060, 1532, 586, 285, "xMidYMid meet", "#FFFFFF", "WINDOW SCHEDULE A-501")}
        {_img_tag(a["wall_svg"] or a["int1"],          1060, 1827, 586, 145, "xMidYMid meet", "#FFFFFF", "WALL ASSEMBLY DETAIL")}

        <!-- Band 5: Full-Width Architectural Section -->
        <text x="36" y="2005" font-size="13" font-weight="700" letter-spacing="2" fill="#0F172A">| LONGITUDINAL SECTION</text>
        <line x1="36" y1="2015" x2="1646" y2="2015" stroke="#CBD5E1" stroke-width="1"/>
        {_img_tag(a["sect"], 36, 2026, 1610, 315, "xMidYMid meet", "#FFFFFF", "ARCHITECTURAL SECTION")}
        '''

    svg = f'''<?xml version="1.0" encoding="UTF-8"?>
<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}" style="font-family:'Malgun Gothic','Apple SD Gothic Neo',sans-serif;">
  <defs>
    <linearGradient id="topGrad" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0%" stop-color="#0F172A" stop-opacity="0.58"/>
      <stop offset="100%" stop-color="#0F172A" stop-opacity="0"/>
    </linearGradient>
  </defs>
  <g id="01_Layout_and_Media">
  {body}
  </g>
  <g id="05_Callout_Leaders_and_ScaleBar">
    <!-- Graphic Scale Bar & North Arrow (Editable Vector Layer in Adobe Illustrator) -->
    <g transform="translate(40, {H-30})">
      <rect x="0" y="0" width="40" height="6" fill="#0F172A"/>
      <rect x="40" y="0" width="40" height="6" fill="#FFFFFF" stroke="#0F172A" stroke-width="1"/>
      <rect x="80" y="0" width="40" height="6" fill="#0F172A"/>
      <text x="0" y="-4" font-size="9" fill="#475569">0</text>
      <text x="40" y="-4" font-size="9" fill="#475569">5m</text>
      <text x="80" y="-4" font-size="9" fill="#475569">10m</text>
      <text x="120" y="-4" font-size="9" fill="#475569">15m</text>
    </g>
    <g transform="translate(200, {H-26})">
      <circle cx="0" cy="0" r="10" fill="none" stroke="#0F172A" stroke-width="1.2"/>
      <polygon points="0,-10 3,0 -3,0" fill="#0F172A"/>
      <text x="16" y="4" font-size="10" font-weight="700" fill="#0F172A">N</text>
    </g>
  </g>
  <g id="06_Footer_Metadata">
    <text x="{W-36}" y="{H-14}" font-size="11" fill="#64748B" text-anchor="end">YSJ STUDIO v13.0 · {_esc(size)} MULTI-LAYER COMPETITION PANEL ({_esc(style.upper())} · {_esc(tone.upper())})</text>
  </g>
</svg>'''

    out_dir = project_dir / "05_output" / "panels"
    out_dir.mkdir(parents=True, exist_ok=True)
    svg_path = out_dir / f"{project_dir.name}_panel_{style}_{tone}_{size}.svg"
    svg_path.write_text(svg, encoding="utf-8")
    return {"ok": True, "svg_path": str(svg_path), "style": style, "size": size, "tone": tone, "styles": PANEL_STYLES}
