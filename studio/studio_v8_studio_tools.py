"""YSJ STUDIO v8.2 — Pre-Design, 6-Page Editorial Proposal Book, Exhibition Panel & Defense Script Engine."""

from __future__ import annotations

import datetime
import html
import io
import json
import math
import os
import random
from pathlib import Path
from typing import Any


def _load_json(path: Path, default: Any) -> Any:
    if path.exists():
        try:
            return json.loads(path.read_text(encoding="utf-8"))
        except Exception:
            pass
    return default


def _save_json(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


def _read_spec(project_dir: Path) -> dict:
    return _load_json(project_dir / "project_spec.json", {})


def _read_reg(project_dir: Path) -> dict:
    return _load_json(project_dir / "01_site" / "reg_summary.json", {})


def _extract_metrics(spec: dict, reg: dict) -> dict:
    regs = spec.get("regulations") or {}
    site = spec.get("site") or {}
    prog = spec.get("program") or {}

    def first_val(*vals, default=None):
        for v in vals:
            if v is not None and v != "" and v != "-":
                return v
        return default

    site_area = float(first_val(site.get("area_m2"), reg.get("site_area_m2"), default=300.0))
    max_bcr = first_val(reg.get("max_bcr_pct"), reg.get("legal_bcr_pct"), regs.get("max_bcr_pct"), regs.get("max_bcr"), site.get("max_bcr"), default=60.0)
    max_far = first_val(reg.get("max_far_pct"), reg.get("legal_far_pct"), regs.get("max_far_pct"), regs.get("max_far"), site.get("max_far"), default=250.0)
    bcr = first_val(reg.get("bcr_pct"), reg.get("planned_bcr_pct"), regs.get("bcr_pct"), default="-")
    far = first_val(reg.get("far_pct"), reg.get("planned_far_pct"), regs.get("far_pct"), default="-")
    gfa = first_val(reg.get("total_gfa_m2"), reg.get("gfa_m2"), prog.get("target_gfa_m2"), default=round(site_area * float(max_far) / 100.0, 1))
    return {
        "site_area": site_area,
        "max_bcr": float(max_bcr),
        "max_far": float(max_far),
        "bcr": bcr,
        "far": far,
        "gfa": gfa,
    }


def _classify_img_role(fp: Path) -> str:
    n = fp.name.lower()
    if n.startswith("hero_exterior"):
        return "exterior"
    if n.startswith("aerial"):
        return "aerial"
    if "diagram" in n or any(n.startswith(k) for k in ("01_site", "02_mass", "03_bubble", "04_exploded", "05_iso")):
        return "diagram"
    try:
        from PIL import Image
        with Image.open(fp) as im:
            rgb = im.convert("RGB").resize((80, 60))
            px = list(rgb.getdata())
            total = len(px)
            white_cnt = sum(1 for r, g, b in px if r > 235 and g > 235 and b > 235)
            if white_cnt / total >= 0.40:
                return "diagram"
            top_px = px[: 80 * 15]
            sky_cnt = sum(1 for r, g, b in top_px if (b > r + 15 and b > 95) or (r > 180 and g > 190 and b > 205))
            if sky_cnt / len(top_px) >= 0.25:
                return "exterior"
            return "aerial"
    except Exception:
        return "exterior"


# ---------------------------------------------------------------------------
# 1. Editable D-Day Milestones (studio_milestones.json)
# ---------------------------------------------------------------------------
DEFAULT_MILESTONES = {
    "title": "최종 마감",
    "target_date": (datetime.date.today() + datetime.timedelta(days=45)).isoformat(),
    "steps": [
        {"id": "m1", "label": "대지분석 심화 & Figure-Ground 완료", "done": True},
        {"id": "m2", "label": "사례조사 비교표 & 프로그램 면적표 확정", "done": False},
        {"id": "m3", "label": "Revit BIM 모델링 & 평·입·단면도 CAD 정리", "done": False},
        {"id": "m4", "label": "필수 다이어그램 5종 & 메인 투시도 제작", "done": False},
        {"id": "m5", "label": "A4 설계 제안서 & A0 전시 패널 최종 출력", "done": False},
    ],
}


def load_milestones(root_dir: Path) -> dict:
    p = root_dir / "studio_milestones.json"
    data = _load_json(p, None)
    if not isinstance(data, dict):
        data = json.loads(json.dumps(DEFAULT_MILESTONES))
        _save_json(p, data)
    return data


def save_milestones(root_dir: Path, payload: dict) -> dict:
    p = root_dir / "studio_milestones.json"
    cur = load_milestones(root_dir)
    if "title" in payload:
        cur["title"] = str(payload["title"]).strip() or "최종 마감"
    if "target_date" in payload:
        cur["target_date"] = str(payload["target_date"]).strip() or cur["target_date"]
    if isinstance(payload.get("steps"), list):
        cur["steps"] = payload["steps"]
    _save_json(p, cur)
    return cur


# ---------------------------------------------------------------------------
# 2. Site Analysis Deep Pack (Figure-Ground SVG + Walking Radius + SWOT)
# ---------------------------------------------------------------------------
def _generate_fg_blocks(seed_key: str, w: int = 960, h: int = 620) -> list[tuple[int, int, int, int, bool]]:
    rng = random.Random(seed_key)
    cx, cy = w // 2, h // 2
    blocks = []
    for gx in range(70, w - 70, 56):
        for gy in range(75, h - 75, 48):
            if math.hypot(gx - cx, gy - cy) < 68:
                continue
            if abs(gy - (cy + 60)) < 22 or abs(gx - (cx - 92)) < 18:
                continue
            if rng.random() < 0.22:
                continue
            bw = rng.randint(22, 44)
            bh = rng.randint(18, 36)
            ox = gx + rng.randint(-6, 6)
            oy = gy + rng.randint(-5, 5)
            near = math.hypot(ox - cx, oy - cy) < 210
            blocks.append((ox, oy, bw, bh, near))
    return blocks


def generate_site_deep_pack(project_dir: Path) -> dict:
    spec = _read_spec(project_dir)
    reg = _read_reg(project_dir)
    m = _extract_metrics(spec, reg)
    site_dir = project_dir / "01_site"
    site_dir.mkdir(parents=True, exist_ok=True)

    proj_name = spec.get("display_name_ko") or spec.get("project_name_ko") or project_dir.name
    address = spec.get("site", {}).get("address_ko") or spec.get("site", {}).get("address") or "대상지"
    zoning = spec.get("site", {}).get("zoning_ko") or reg.get("zoning") or "제2종일반주거지역"
    site_area = m["site_area"]
    use_str = spec.get("program", {}).get("primary_use_ko") or spec.get("program", {}).get("primary_use") or "복합 건축물"
    floors = spec.get("program", {}).get("target_floors") or "지상 5층"

    w, h = 960, 620
    cx, cy = w // 2, h // 2
    blocks = _generate_fg_blocks(project_dir.name, w, h)

    streets_svg = [
        f'<line x1="0" y1="{cy + 78}" x2="{w}" y2="{cy + 42}" stroke="#D4D4D8" stroke-width="14"/>',
        f'<line x1="{cx - 110}" y1="0" x2="{cx - 75}" y2="{h}" stroke="#E4E4E7" stroke-width="9"/>',
        f'<line x1="{cx + 125}" y1="0" x2="{cx + 150}" y2="{h}" stroke="#E4E4E7" stroke-width="8"/>',
        f'<line x1="0" y1="{cy - 118}" x2="{w}" y2="{cy - 135}" stroke="#E4E4E7" stroke-width="7"/>',
        f'<line x1="0" y1="{cy + 195}" x2="{w}" y2="{cy + 175}" stroke="#EFEFF2" stroke-width="6"/>',
    ]
    blocks_svg = [
        f'<rect x="{ox}" y="{oy}" width="{bw}" height="{bh}" fill="{"#1F2937" if near else "#52525B"}" opacity="{"0.92" if near else "0.45"}"/>'
        for (ox, oy, bw, bh, near) in blocks
    ]

    parcel_w, parcel_h = 84, 58
    px, py = cx - parcel_w // 2, cy - parcel_h // 2

    svg = f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}">
  <rect width="{w}" height="{h}" fill="#FFFFFF"/>
  <g>{"".join(streets_svg)}</g>
  <g>{"".join(blocks_svg)}</g>
  <circle cx="{cx}" cy="{cy}" r="145" fill="none" stroke="#E08A3C" stroke-width="1.4" stroke-dasharray="6 5"/>
  <circle cx="{cx}" cy="{cy}" r="265" fill="none" stroke="#71717A" stroke-width="1.1" stroke-dasharray="4 6"/>
  <text x="{cx + 106}" y="{cy - 106}" font-family="sans-serif" font-size="11" font-weight="700" fill="#E08A3C">200m (도보 3분)</text>
  <text x="{cx + 190}" y="{cy - 190}" font-family="sans-serif" font-size="11" fill="#52525B">500m (도보 7분)</text>
  <path d="M {cx - 190} {cy + 145} Q {cx} {cy + 235} {cx + 190} {cy + 145}" fill="none" stroke="#F59E0B" stroke-width="2" stroke-dasharray="3 4"/>
  <text x="{cx - 46}" y="{cy + 206}" font-family="sans-serif" font-size="11" font-weight="600" fill="#D97706">SOUTH SOLAR ARC</text>
  <rect x="{px - 5}" y="{py - 5}" width="{parcel_w + 10}" height="{parcel_h + 10}" fill="rgba(224,138,60,0.18)" stroke="#E08A3C" stroke-width="2.2"/>
  <rect x="{px}" y="{py}" width="{parcel_w}" height="{parcel_h}" fill="#E08A3C"/>
  <text x="{cx}" y="{cy + 4}" text-anchor="middle" font-family="sans-serif" font-size="11" font-weight="700" fill="#FFFFFF">SITE ({site_area:.0f}㎡)</text>
  <rect x="20" y="18" width="380" height="58" fill="rgba(255,255,255,0.94)" stroke="#E4E4E7"/>
  <text x="34" y="40" font-family="sans-serif" font-size="13" font-weight="700" fill="#18181B">FIGURE-GROUND &amp; CONTEXT · {html.escape(proj_name)}</text>
  <text x="34" y="60" font-family="sans-serif" font-size="11" fill="#52525B">{html.escape(address)} | {html.escape(zoning)}</text>
  <g transform="translate({w - 72}, 54)">
    <circle cx="0" cy="0" r="22" fill="#FFFFFF" stroke="#262626" stroke-width="1.2"/>
    <polygon points="0,-16 6,8 0,3 -6,8" fill="#262626"/>
    <text x="0" y="-26" text-anchor="middle" font-family="sans-serif" font-size="10" font-weight="700" fill="#262626">N</text>
  </g>
  <g transform="translate({w - 190}, {h - 34})">
    <rect x="0" y="0" width="160" height="22" fill="rgba(255,255,255,0.92)" stroke="#E4E4E7"/>
    <line x1="12" y1="13" x2="72" y2="13" stroke="#262626" stroke-width="2"/>
    <line x1="72" y1="13" x2="132" y2="13" stroke="#A1A1AA" stroke-width="2"/>
    <text x="12" y="9" font-family="sans-serif" font-size="8.5" fill="#262626">0</text>
    <text x="64" y="9" font-family="sans-serif" font-size="8.5" fill="#262626">100m</text>
    <text x="122" y="9" font-family="sans-serif" font-size="8.5" fill="#262626">200m</text>
  </g>
</svg>'''

    svg_path = site_dir / "site_figure_ground.svg"
    svg_path.write_text(svg, encoding="utf-8")

    swot_md = f"""# 대지분석 심화 & SWOT 설계 전략 — {proj_name}

- **대상지**: {address} ({zoning}, 대지면적 {site_area:.1f}㎡)
- **계획 용도 / 규모**: {use_str} / {floors}
- **생성 시각**: {datetime.datetime.now().strftime('%Y-%m-%d %H:%M')}

## 1. 도시 조직 및 보행권 분석 (Figure-Ground)
- **반경 200m (도보 3분)**: 전면 가로와 직접 면하는 근린 생활권으로, 1층 필로티·개방형 진입부 계획을 통해 보행 연속성 확보.
- **반경 500m (도보 7분)**: 주변 저·중층 주거 및 근린시설 밀집 구역으로, 단계적 매스 분절(Setback Terrace)로 스카이라인 조화 유도.

## 2. SWOT 매트릭스
| 구분 | 핵심 분석 내용 | 설계 대응 전략 |
| :--- | :--- | :--- |
| **Strength** | 전면도로 접근성 우수, 남향 채광 조건 확보 | 보행·차량 분리 및 남측 개구부·테라스 집중 |
| **Weakness** | 인접 대지 일조 사선 및 소규모 필지 제약 | 정북일조 사선을 계단식 테라스 외부공간으로 전환 |
| **Opportunity** | 주변 노후 저층지 내 상징적 거점 형성 가능 | 목재 루버·곡면 캐노피 등 친환경 파사드 아이덴티티 |
| **Threat** | 인접 건물 프라이버시 간섭 및 주차 수요 | 1층 필로티 주차 집중 + 수직 루버 각도 제어 |
"""
    swot_path = site_dir / "site_swot_strategy.md"
    swot_path.write_text(swot_md, encoding="utf-8")
    return {"ok": True, "svg": svg, "svg_path": str(svg_path), "swot_path": str(swot_path), "swot_md": swot_md}


# ---------------------------------------------------------------------------
# 3. Precedent Matrix & Space Program Balancer
# ---------------------------------------------------------------------------
def load_pre_design_data(project_dir: Path) -> dict:
    spec = _read_spec(project_dir)
    reg = _read_reg(project_dir)
    m = _extract_metrics(spec, reg)
    site_dir = project_dir / "01_site"

    max_gfa = round(m["site_area"] * m["max_far"] / 100.0, 1)

    default_precedents = [
        {"name": "사례 01 · 일본 모리야마 하우스 (SANAA)", "area": "290 ㎡", "strategy": "분절 매스·외부 정원 분산", "takeaway": "소규모 필지 내 입체 외부공간 확보"},
        {"name": "사례 02 · 연남동 계단식 다가구 (국내)", "area": "520 ㎡", "strategy": "정북일조 사선 → 테라스 전환", "takeaway": "법규 제약을 주거 쾌적성으로 반전"},
        {"name": "사례 03 · 8 House (BIG)", "area": "61,000 ㎡", "strategy": "연속 경사로·커뮤니티 데크", "takeaway": "수직 동선과 공용 공간의 결합"},
    ]
    precedents = _load_json(site_dir / "precedents.json", default_precedents)

    default_program = {
        "site_area_m2": m["site_area"],
        "max_far_pct": m["max_far"],
        "target_gfa_m2": max_gfa,
        "ratios": {"private": 60, "public": 16, "core": 12, "parking": 12},
    }
    program = _load_json(site_dir / "space_program.json", default_program)
    program["site_area_m2"] = m["site_area"]
    program["max_far_pct"] = m["max_far"]
    program["target_gfa_m2"] = max_gfa

    critiques = _load_json(site_dir / "critique_log.json", [
        {"week": "1차 리뷰", "date": datetime.date.today().isoformat(), "feedback": "1층 필로티 진입부와 주차 동선 간섭 정리 필요", "response": "보행 진입축을 좌측 포켓광장으로 분리하고 코어 위치 조정"},
    ])
    concept = _load_json(site_dir / "proposal_concept.json", {
        "tagline": "법규의 제약을 입체 테라스와 열린 가로로 뒤집는 친환경 도심 주거",
        "narrative": f"{spec.get('site', {}).get('address_ko') or '대상지'}의 일조 사선제한과 협소한 필지 조건을 계단식 테라스와 투시형 필로티로 재해석해, 주변 도시 맥락과 호흡하는 지속가능한 건축 대안을 제안합니다.",
    })

    fg_path = site_dir / "site_figure_ground.svg"
    fg_svg = fg_path.read_text(encoding="utf-8") if fg_path.exists() else ""

    return {
        "ok": True,
        "precedents": precedents,
        "space_program": program,
        "critiques": critiques,
        "concept": concept,
        "figure_ground_svg": fg_svg,
    }


def save_pre_design_data(project_dir: Path, payload: dict) -> dict:
    site_dir = project_dir / "01_site"
    site_dir.mkdir(parents=True, exist_ok=True)
    if "precedents" in payload and isinstance(payload["precedents"], list):
        _save_json(site_dir / "precedents.json", payload["precedents"])
    if "space_program" in payload and isinstance(payload["space_program"], dict):
        _save_json(site_dir / "space_program.json", payload["space_program"])
    if "critiques" in payload and isinstance(payload["critiques"], list):
        _save_json(site_dir / "critique_log.json", payload["critiques"])
    if "concept" in payload and isinstance(payload["concept"], dict):
        _save_json(site_dir / "proposal_concept.json", payload["concept"])
    return {"ok": True}


# ---------------------------------------------------------------------------
# 4. Jury Defense Script & Anticipated Q&A Generator
# ---------------------------------------------------------------------------
def generate_defense_script(project_dir: Path) -> dict:
    spec = _read_spec(project_dir)
    reg = _read_reg(project_dir)
    m = _extract_metrics(spec, reg)
    pre = load_pre_design_data(project_dir)
    out_dir = project_dir / "05_output"
    out_dir.mkdir(parents=True, exist_ok=True)

    proj_name = spec.get("display_name_ko") or spec.get("project_name_ko") or project_dir.name
    address = spec.get("site", {}).get("address_ko") or spec.get("site", {}).get("address") or "대상지"
    zoning = spec.get("site", {}).get("zoning_ko") or reg.get("zoning") or "제2종일반주거지역"
    use_str = spec.get("program", {}).get("primary_use_ko") or "건축물"
    floors = spec.get("program", {}).get("target_floors") or "지상 5층"

    critiques = pre.get("critiques") or []
    crit_lines = "\n".join(
        f"- **{c.get('week', '')}**: {c.get('feedback', '')} → *{c.get('response', '') or '반영 완료'}*"
        for c in critiques
    ) or "- (등록된 크리틱 기록 없음)"

    script = f"""# 심사 발표 대본 & 예상 압박 질문 방어 가이드 — {proj_name}

## 1. 3분 핵심 발표 대본 (약 450~550자)
> 안녕하십니까. **{address}**에 계획한 **{proj_name}** 발표를 시작하겠습니다.
>
> 본 대지는 **{zoning}, 대지면적 {m['site_area']:.1f}㎡** 규모로, 도심 저층 밀집 지역 특유의 일조권 사선제한과 협소한 보행 환경이라는 과제를 안고 있습니다. 저는 이 법규적 제약을 단순히 볼륨을 깎아내는 한계가 아니라, **입체적인 외부 테라스와 가로 개방형 필로티로 전환하는 설계 전략**을 택했습니다.
>
> 규모는 **{floors} ({use_str})**, 법정 한도인 건폐율 {m['max_bcr']:.0f}%·용적률 {m['max_far']:.0f}% 이내(계획 건폐율 {m['bcr']}% / 용적률 {m['far']}%)로 법규 안정성을 확보했습니다. 1층은 차량과 보행 동선을 명확히 분리해 열린 진입부를 만들고, 상층부는 일조 사선에 맞춘 계단식 테라스와 친환경 루버 외피로 채광·환기·프라이버시를 동시에 해결했습니다. 이상으로 발표를 마치겠습니다.

## 2. 심사 전 반영된 크리틱 이력 (Before → After)
{crit_lines}

## 3. 예상 압박 질문 5선 & 모범 방어 답변
1. **Q. 정북일조 사선이나 인접 대지 간섭을 실제로 법규 기준에 맞춰 검토했는가?**
   - **A.** 국가법령정보센터 지자체 조례와 Revit 3D 모델 면적 기준을 실시간 검산해 건폐율({m['bcr']}%/{m['max_bcr']:.0f}%)·용적률({m['far']}%/{m['max_far']:.0f}%) 모두 법정 한도 내로 맞췄으며, 사선 절삭 구간을 상층부 전용 테라스로 활용했습니다.
2. **Q. 1층 필로티 공간이 단순 주차장으로만 죽어 보이지 않는가?**
   - **A.** 차량 진출입구와 보행 주출입구를 분리하고, 코어 전면부에 포켓 쉼터와 투시형 로비를 배치해 가로 경관과의 단절을 최소화했습니다.
3. **Q. 사례조사에서 가져온 전략이 이 대지에 어떻게 다르게 적용됐는가?**
   - **A.** 기존 대규모 사례의 테라스 개념을 {m['site_area']:.0f}㎡ 중소 필지 스케일에 맞게 수직 코어 중심의 콤팩트한 모듈로 재구성해 공사비와 시공성을 함께 확보했습니다.
4. **Q. 구조 시스템과 외피(루버/지붕)의 시공성 및 유지관리 대책은?**
   - **A.** 기준층은 경제적인 RC 라멘/벽식 모듈을 유지하고, 최상층 캐노피·파사드 루버만 경량 모듈화해 구조 하중과 유지보수 비용을 줄였습니다.
5. **Q. 이 프로젝트만의 가장 차별화된 한 문장 핵심은?**
   - **A.** "{zoning}의 빡빡한 법규 조건을 가장 쾌적한 입체 테라스와 열린 가로 공간으로 뒤집은 현실적 대안"입니다.
"""
    out_path = out_dir / "defense_script.md"
    out_path.write_text(script, encoding="utf-8")
    return {"ok": True, "path": str(out_path), "script": script}


# ---------------------------------------------------------------------------
# 5. 6-Page Publication-Grade A4 Proposal Book Generator (PDF & DOCX)
# ---------------------------------------------------------------------------
def _find_korean_font() -> str | None:
    candidates = [
        r"C:\Windows\Fonts\malgun.ttf",
        r"C:\Windows\Fonts\NanumGothic.ttf",
        "/usr/share/fonts/truetype/nanum/NanumGothic.ttf",
        "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
    ]
    for c in candidates:
        if os.path.exists(c):
            return c
    return None


def _draw_vector_figure_ground(c, x0: float, y0: float, box_w: float, box_h: float, seed_key: str, site_area: float, font_name: str):
    """Draw razor-sharp 300DPI vector Figure-Ground + 200m/500m radius + Solar Arc directly onto reportlab canvas."""
    from reportlab.lib import colors

    c.saveState()
    c.setFillColor(colors.HexColor("#FFFFFF"))
    c.setStrokeColor(colors.HexColor("#E4E4E7"))
    c.rect(x0, y0, box_w, box_h, fill=1, stroke=1)

    # Scale virtual 960x620 coords into (x0, y0, box_w, box_h)
    sx = box_w / 960.0
    sy = box_h / 620.0
    cx = x0 + 480 * sx
    cy = y0 + 310 * sy

    # Streets
    c.setStrokeColor(colors.HexColor("#E4E4E7"))
    c.setLineWidth(5)
    c.line(x0, y0 + (620 - 388) * sy, x0 + box_w, y0 + (620 - 352) * sy)
    c.setLineWidth(3)
    c.line(x0 + 370 * sx, y0, x0 + 405 * sx, y0 + box_h)
    c.line(x0 + 605 * sx, y0, x0 + 630 * sx, y0 + box_h)
    c.line(x0, y0 + (620 - 192) * sy, x0 + box_w, y0 + (620 - 175) * sy)

    # Surrounding Figure-Ground blocks
    for ox, oy, bw, bh, near in _generate_fg_blocks(seed_key, 960, 620):
        rx = x0 + ox * sx
        ry = y0 + (620 - oy - bh) * sy
        c.setFillColor(colors.HexColor("#27272A") if near else colors.HexColor("#A1A1AA"))
        c.rect(rx, ry, bw * sx, bh * sy, fill=1, stroke=0)

    # Walking radius circles (200m / 500m)
    c.setDash(4, 3)
    c.setStrokeColor(colors.HexColor("#E08A3C"))
    c.setLineWidth(1.1)
    c.circle(cx, cy, 145 * min(sx, sy), fill=0, stroke=1)
    c.setStrokeColor(colors.HexColor("#71717A"))
    c.setLineWidth(0.8)
    c.circle(cx, cy, 245 * min(sx, sy), fill=0, stroke=1)
    c.setDash()

    # Target Site Parcel (Amber)
    pw_s, ph_s = 84 * sx, 58 * sy
    c.setFillColor(colors.HexColor("#E08A3C"))
    c.rect(cx - pw_s / 2, cy - ph_s / 2, pw_s, ph_s, fill=1, stroke=0)
    c.setFillColor(colors.white)
    c.setFont(font_name, 7)
    c.drawCentredString(cx, cy - 2.5, f"SITE {site_area:.0f}㎡")

    # Radius labels & North indicator
    c.setFillColor(colors.HexColor("#E08A3C"))
    c.setFont(font_name, 7.5)
    c.drawString(cx + 80 * sx, cy + 88 * sy, "200m (도보 3분)")
    c.setFillColor(colors.HexColor("#52525B"))
    c.drawString(cx + 145 * sx, cy + 148 * sy, "500m (도보 7분)")
    c.setFillColor(colors.HexColor("#D97706"))
    c.drawCentredString(cx, y0 + 18, "▲ SOUTH SOLAR ACCESS · 남향 일조축")

    # North badge
    nx, ny = x0 + box_w - 24, y0 + box_h - 24
    c.setFillColor(colors.white)
    c.setStrokeColor(colors.HexColor("#262626"))
    c.setLineWidth(0.8)
    c.circle(nx, ny, 12, fill=1, stroke=1)
    c.setFillColor(colors.HexColor("#262626"))
    c.setFont(font_name, 8)
    c.drawCentredString(nx, ny - 3, "N")
    c.restoreState()


def _wrap_text(text: str, max_chars: int = 48) -> list[str]:
    words = text.replace("\n", " ").split()
    lines, cur = [], ""
    for w in words:
        if len(cur) + len(w) + 1 <= max_chars:
            cur = (cur + " " + w).strip()
        else:
            if cur:
                lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    return lines or [""]


def generate_proposal_book(project_dir: Path, fmt: str = "pdf") -> dict:
    spec = _read_spec(project_dir)
    reg = _read_reg(project_dir)
    m = _extract_metrics(spec, reg)
    pre = load_pre_design_data(project_dir)
    out_dir = project_dir / "05_output"
    out_dir.mkdir(parents=True, exist_ok=True)

    proj_name = spec.get("display_name_ko") or spec.get("project_name_ko") or project_dir.name
    address = spec.get("site", {}).get("address_ko") or spec.get("site", {}).get("address") or "대상지"
    zoning = spec.get("site", {}).get("zoning_ko") or reg.get("zoning") or "제2종일반주거지역"
    use_str = spec.get("program", {}).get("primary_use_ko") or "건축물"
    floors = spec.get("program", {}).get("target_floors") or "지상 5층"
    concept = pre.get("concept") or {}
    tagline = concept.get("tagline") or "법규의 제약을 입체 테라스와 열린 가로로 전환하는 건축 대안"
    narrative = concept.get("narrative") or f"{address} 대지에 계획된 {proj_name} 설계 제안서입니다."

    # Separate renders into Hero Perspectives vs Diagrams using pixel classifier
    exts = {".png", ".jpg", ".jpeg"}
    all_renders = []
    rdir = project_dir / "04_render"
    if rdir.exists():
        all_renders = [p for p in sorted(rdir.rglob("*"), key=lambda x: x.stat().st_mtime, reverse=True) if p.is_file() and p.suffix.lower() in exts]

    hero_pri = {"exterior": 0, "aerial": 1, "landscape": 2, "interior": 3, "diagram": 9}
    classified = [(p, _classify_img_role(p)) for p in all_renders]
    perspectives = [p for p, role in sorted(classified, key=lambda x: hero_pri.get(x[1], 5)) if role != "diagram"]
    diagrams = [p for p, role in classified if role == "diagram"]
    cover_img = perspectives[0] if perspectives else (all_renders[0] if all_renders else None)

    # Prioritized CAD drawings (03_plotted > 02_cad_final > 01_revit_raw > 02_cad)
    cad_imgs = []
    for sub in ("03_plotted", "02_cad_final", "01_revit_raw", ""):
        cd = (project_dir / "02_cad" / sub) if sub else (project_dir / "02_cad")
        if cd.exists():
            found = [p for p in sorted(cd.iterdir(), key=lambda x: x.name.lower()) if p.is_file() and p.suffix.lower() in exts]
            if found:
                cad_imgs = found[:4]
                break

    if fmt == "docx":
        out_path = out_dir / f"{project_dir.name}_proposal_book.docx"
        try:
            from docx import Document
            from docx.shared import Inches, Pt, RGBColor

            doc = Document()
            doc.add_heading(f"{proj_name} — 건축 설계 제안서", level=0)
            p_sub = doc.add_paragraph(f"YSJ STUDIO | {project_dir.name} | {address} | {zoning}")
            p_sub.runs[0].font.size = Pt(10)
            p_sub.runs[0].font.color.rgb = RGBColor(100, 100, 110)
            doc.add_paragraph(f"핵심 컨셉: {tagline}")
            doc.add_paragraph(narrative)

            doc.add_heading("01. 건축 개요 및 법규 검토", level=1)
            tbl = doc.add_table(rows=6, cols=2)
            tbl.style = "Table Grid"
            for i, (k, v) in enumerate([
                ("대지 위치", str(address)),
                ("용도지역", str(zoning)),
                ("대지면적", f"{m['site_area']:.1f} ㎡"),
                ("주용도 / 규모", f"{use_str} / {floors}"),
                ("건폐율 (계획/법정)", f"{m['bcr']}% / 법정 {m['max_bcr']:.0f}%"),
                ("용적률 (계획/법정)", f"{m['far']}% / 법정 {m['max_far']:.0f}%"),
            ]):
                tbl.cell(i, 0).text = k
                tbl.cell(i, 1).text = v

            doc.add_heading("02. 대지분석 SWOT 전략", level=1)
            for s in [
                "Strength: 전면도로 접근성 우수 및 남향 채광 확보 → 주진입부 보행·차량 분리",
                "Weakness: 정북일조 사선 및 소규모 필지 제약 → 계단식 테라스 외부공간 전환",
                "Opportunity: 주변 저층지 내 상징적 거점 형성 → 목재 루버·곡면 캐노피 아이덴티티",
                "Threat: 인접 건물 프라이버시 간섭 → 1층 필로티 주차 집중 + 수직 루버 각도 제어",
            ]:
                doc.add_paragraph(f"- {s}")

            doc.add_heading("03. 사례조사 비교 매트릭스", level=1)
            precs = pre.get("precedents") or []
            if precs:
                pt = doc.add_table(rows=len(precs) + 1, cols=4)
                pt.style = "Table Grid"
                for ci, hd in enumerate(["사례명", "규모", "핵심 전략", "설계 적용점"]):
                    pt.cell(0, ci).text = hd
                for ri, item in enumerate(precs, 1):
                    pt.cell(ri, 0).text = str(item.get("name", ""))
                    pt.cell(ri, 1).text = str(item.get("area", ""))
                    pt.cell(ri, 2).text = str(item.get("strategy", ""))
                    pt.cell(ri, 3).text = str(item.get("takeaway", ""))

            doc.add_heading("04. 프로그램 면적 배분 & 크리틱 반영", level=1)
            sp = pre.get("space_program") or {}
            ratios = sp.get("ratios") or {}
            tgfa = float(sp.get("target_gfa_m2") or m["gfa"])
            for label, key in [("전용 공간", "private"), ("공용·커뮤니티", "public"), ("수직 코어·설비", "core"), ("주차·필로티", "parking")]:
                pct = float(ratios.get(key, 0))
                doc.add_paragraph(f"- {label}: {pct:.0f}% ({tgfa * pct / 100.0:.1f} ㎡)")
            for cr in pre.get("critiques") or []:
                doc.add_paragraph(f"[{cr.get('week', '')}] {cr.get('feedback', '')} → {cr.get('response', '')}")

            if perspectives or diagrams:
                doc.add_heading("05. 투시도 및 다이어그램", level=1)
                for im in (perspectives[:2] + diagrams[:2]):
                    try:
                        doc.add_picture(str(im), width=Inches(5.8))
                        doc.add_paragraph(im.name)
                    except Exception:
                        pass

            doc.save(str(out_path))
            return {"ok": True, "path": str(out_path), "format": "docx", "pages": 6}
        except ImportError:
            fb_path = out_dir / f"{project_dir.name}_proposal_book.html"
            fb_path.write_text(
                f"<html><head><meta charset='utf-8'><title>{html.escape(proj_name)} 설계 제안서</title></head>"
                f"<body style='font-family:sans-serif;max-width:800px;margin:40px auto;line-height:1.7;'>"
                f"<h1>{html.escape(proj_name)} — 건축 설계 제안서</h1><p>{html.escape(address)} | {html.escape(zoning)}</p>"
                f"<p>Word .docx 직접 출력을 원하시면 터미널에서 <code>py -m pip install python-docx</code>를 설치해 주세요.</p></body></html>",
                encoding="utf-8",
            )
            return {"ok": True, "path": str(fb_path), "format": "html_fallback", "note": "python-docx 미설치로 HTML 저장됨"}

    # Default: 6-Page Publication-Grade A4 PDF via reportlab
    out_path = out_dir / f"{project_dir.name}_proposal_book.pdf"
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont
    from reportlab.pdfgen import canvas

    font_name = "Helvetica"
    kr_font = _find_korean_font()
    if kr_font:
        try:
            pdfmetrics.registerFont(TTFont("YSJKR", kr_font))
            font_name = "YSJKR"
        except Exception:
            pass

    c = canvas.Canvas(str(out_path), pagesize=A4)
    pw, ph = A4
    M = 42
    CW = pw - M * 2
    amber = colors.HexColor("#E08A3C")
    ink = colors.HexColor("#18181B")
    muted = colors.HexColor("#71717A")
    line_col = colors.HexColor("#E4E4E7")
    soft_bg = colors.HexColor("#F8F8FA")

    def draw_header_footer(sec_code: str, sec_title: str, page_no: int, total_pages: int = 6):
        c.setFillColor(amber)
        c.rect(M, ph - 44, 24, 3, fill=1, stroke=0)
        c.setFont(font_name, 9.5)
        c.drawString(M + 32, ph - 46, f"{sec_code}  ·  {sec_title}")
        c.setFillColor(muted)
        c.setFont(font_name, 8.5)
        c.drawRightString(pw - M, ph - 46, f"{proj_name} ({project_dir.name})")
        c.setStrokeColor(line_col)
        c.setLineWidth(0.8)
        c.line(M, ph - 54, pw - M, ph - 54)
        # Footer
        c.line(M, 44, pw - M, 44)
        c.setFillColor(muted)
        c.setFont(font_name, 8)
        c.drawString(M, 30, "YSJ STUDIO · ARCHITECTURAL DESIGN PROPOSAL")
        c.drawRightString(pw - M, 30, f"{page_no:02d} / {total_pages:02d}")

    # ==================== PAGE 1: EDITORIAL COVER ====================
    c.setFillColor(amber)
    c.rect(M, ph - 50, 52, 4, fill=1, stroke=0)
    c.setFillColor(muted)
    c.setFont(font_name, 9.5)
    c.drawString(M, ph - 68, f"YSJ STUDIO  ·  ARCHITECTURAL DESIGN PROPOSAL  ·  {project_dir.name}")
    c.setFillColor(ink)
    c.setFont(font_name, 26)
    c.drawString(M, ph - 114, str(proj_name)[:26])
    c.setFillColor(amber)
    c.setFont(font_name, 11)
    c.drawString(M, ph - 138, tagline[:55])
    c.setFillColor(muted)
    c.setFont(font_name, 9.5)
    c.drawString(M, ph - 158, f"{address}  |  {zoning}  |  대지 {m['site_area']:.1f}㎡  |  {floors}")

    if cover_img:
        try:
            c.setFillColor(soft_bg)
            c.rect(M, ph - 520, CW, 340, fill=1, stroke=0)
            c.drawImage(str(cover_img), M, ph - 520, width=CW, height=340, preserveAspectRatio=True, anchor="c")
        except Exception:
            pass

    # Bottom Specs Grid on Cover
    c.setFillColor(soft_bg)
    c.setStrokeColor(line_col)
    c.rect(M, 78, CW, 118, fill=1, stroke=1)
    c.setFillColor(amber)
    c.rect(M, 78, 4, 118, fill=1, stroke=0)
    spec_cols = [
        ("LOCATION", str(address)[:26], "ZONING", str(zoning)),
        ("SITE / GFA", f"{m['site_area']:.1f}㎡ / {m['gfa']}㎡", "SCALE", f"{use_str} · {floors}"),
        ("BCR (건폐율)", f"{m['bcr']}% (법정 {m['max_bcr']:.0f}%)", "FAR (용적률)", f"{m['far']}% (법정 {m['max_far']:.0f}%)"),
    ]
    sy = 172
    for l1, v1, l2, v2 in spec_cols:
        c.setFillColor(muted)
        c.setFont(font_name, 7.5)
        c.drawString(M + 16, sy, l1)
        c.drawString(M + CW / 2 + 8, sy, l2)
        c.setFillColor(ink)
        c.setFont(font_name, 10)
        c.drawString(M + 16, sy - 14, v1)
        c.drawString(M + CW / 2 + 8, sy - 14, v2)
        sy -= 36

    c.setFillColor(muted)
    c.setFont(font_name, 8)
    c.drawString(M, 42, f"Prepared by YSJ STUDIO v8.2  ·  {datetime.date.today().isoformat()}")
    c.drawRightString(pw - M, 42, "01 / 06")
    c.showPage()

    # ==================== PAGE 2: PROJECT OVERVIEW & DESIGN STRATEGY ====================
    draw_header_footer("01", "PROJECT OVERVIEW & CODE COMPLIANCE", 2)
    y = ph - 82
    c.setFillColor(ink)
    c.setFont(font_name, 13)
    c.drawString(M, y, "1. 설계 배경 및 핵심 컨셉")
    y -= 20
    c.setFillColor(soft_bg)
    c.setStrokeColor(line_col)
    c.rect(M, y - 64, CW, 70, fill=1, stroke=1)
    c.setFillColor(amber)
    c.rect(M, y - 64, 3, 70, fill=1, stroke=0)
    c.setFillColor(ink)
    c.setFont(font_name, 10)
    c.drawString(M + 14, y - 14, f"“{tagline[:54]}”")
    c.setFillColor(muted)
    c.setFont(font_name, 9)
    ny = y - 34
    for ln in _wrap_text(narrative, 58)[:2]:
        c.drawString(M + 14, ny, ln)
        ny -= 14

    y -= 94
    c.setFillColor(ink)
    c.setFont(font_name, 13)
    c.drawString(M, y, "2. 건축 개요 및 법규 검토표")
    y -= 16
    rows = [
        ("프로젝트명", proj_name, "프로젝트 코드", project_dir.name),
        ("대지 위치", address[:22], "용도지역", zoning),
        ("대지 면적", f"{m['site_area']:.1f} ㎡", "계획 연면적", f"{m['gfa']} ㎡"),
        ("주용도", use_str[:22], "규모", floors),
        ("건폐율 (계획/법정)", f"{m['bcr']}% / {m['max_bcr']:.0f}% 이하", "용적률 (계획/법정)", f"{m['far']}% / {m['max_far']:.0f}% 이하"),
        ("주요 구조", "철근콘크리트조(RC) + 경량 캐노피", "마감 전략", "노출콘크리트 · 목재 루버 · 저철분 유리"),
    ]
    row_h = 26
    for idx, (k1, v1, k2, v2) in enumerate(rows):
        ry = y - (idx + 1) * row_h
        c.setFillColor(soft_bg)
        c.setStrokeColor(line_col)
        c.rect(M, ry, 92, row_h, fill=1, stroke=1)
        c.rect(M + CW / 2, ry, 92, row_h, fill=1, stroke=1)
        c.setFillColor(colors.white)
        c.rect(M + 92, ry, CW / 2 - 92, row_h, fill=1, stroke=1)
        c.rect(M + CW / 2 + 92, ry, CW / 2 - 92, row_h, fill=1, stroke=1)
        c.setFillColor(muted)
        c.setFont(font_name, 8.5)
        c.drawString(M + 6, ry + 9, k1)
        c.drawString(M + CW / 2 + 6, ry + 9, k2)
        c.setFillColor(ink)
        c.setFont(font_name, 9)
        c.drawString(M + 98, ry + 9, str(v1)[:24])
        c.drawString(M + CW / 2 + 98, ry + 9, str(v2)[:24])

    y -= len(rows) * row_h + 36
    c.setFillColor(ink)
    c.setFont(font_name, 13)
    c.drawString(M, y, "3. 3대 핵심 설계 전략")
    y -= 18
    strategies = [
        ("01 법규의 공간화", "정북일조 사선제한 절삭 구간을 상층부 계단식 테라스로 전환해 채광과 입체 외부공간을 동시에 확보합니다."),
        ("02 가로 개방형 필로티", "1층 차량 진출입과 보행 동선을 분리하고, 포켓 쉼터와 투시형 로비를 배치해 닫힌 주차장 파사드를 해소합니다."),
        ("03 패시브 환경 외피", "남향 개구부 집중과 수직 목재 루버 각도 제어로 여름철 일사 차단·프라이버시 보호·자연 맞통풍을 구현합니다."),
    ]
    col_w = (CW - 16) / 3
    for i, (st_t, st_d) in enumerate(strategies):
        bx = M + i * (col_w + 8)
        c.setFillColor(soft_bg)
        c.setStrokeColor(line_col)
        c.rect(bx, y - 135, col_w, 135, fill=1, stroke=1)
        c.setFillColor(amber)
        c.rect(bx, y - 4, col_w, 4, fill=1, stroke=0)
        c.setFillColor(ink)
        c.setFont(font_name, 10)
        c.drawString(bx + 10, y - 24, st_t)
        c.setFillColor(muted)
        c.setFont(font_name, 8.5)
        ty = y - 44
        for ln in _wrap_text(st_d, 20)[:5]:
            c.drawString(bx + 10, ty, ln)
            ty -= 14
    c.showPage()

    # ==================== PAGE 3: SITE ANALYSIS DEEP PACK (FIGURE-GROUND + SWOT) ====================
    draw_header_footer("02", "SITE ANALYSIS · FIGURE-GROUND & SWOT STRATEGY", 3)
    y = ph - 78
    c.setFillColor(ink)
    c.setFont(font_name, 12.5)
    c.drawString(M, y, "1. 도시 조직(Figure-Ground) & 반경 200m/500m 보행권 분석")
    _draw_vector_figure_ground(c, M, y - 325, CW, 310, project_dir.name, m["site_area"], font_name)

    y = y - 352
    c.setFillColor(ink)
    c.setFont(font_name, 12.5)
    c.drawString(M, y, "2. 대지 SWOT 분석 및 설계 대응 매트릭스")
    y -= 14
    swot_rows = [
        ("S · 강점", "전면도로 접근성 우수 및 남향 채광 조건 양호", "보행·차량 진입 분리 및 남측 개구부·테라스 집중"),
        ("W · 약점", "인접 대지 정북일조 사선 및 중소 필지 볼륨 제약", "사선 절삭면을 입체 계단식 테라스 외부공간으로 전환"),
        ("O · 기회", "주변 저층 노후지 내 상징적 주거 거점 형성 가능", "목재 루버·곡면 캐노피 등 친환경 파사드 아이덴티티"),
        ("T · 위협", "인접 건물 시선 간섭 및 1층 주차장 경관 단절", "투시형 필로티 포켓 쉼터 + 수직 루버 각도 제어"),
    ]
    sh = 44
    for idx, (tag, desc, strat) in enumerate(swot_rows):
        ry = y - (idx + 1) * sh
        c.setFillColor(amber if idx == 0 else soft_bg)
        c.setStrokeColor(line_col)
        c.rect(M, ry, 74, sh, fill=1, stroke=1)
        c.setFillColor(colors.white)
        c.rect(M + 74, ry, CW / 2 - 42, sh, fill=1, stroke=1)
        c.rect(M + CW / 2 + 32, ry, CW / 2 - 32, sh, fill=1, stroke=1)
        c.setFillColor(colors.white if idx == 0 else ink)
        c.setFont(font_name, 9)
        c.drawCentredString(M + 37, ry + 18, tag)
        c.setFillColor(muted)
        c.setFont(font_name, 8.5)
        c.drawString(M + 82, ry + 26, "현황 분석:")
        c.setFillColor(ink)
        c.drawString(M + 82, ry + 12, desc[:30])
        c.setFillColor(amber)
        c.drawString(M + CW / 2 + 40, ry + 26, "설계 대응:")
        c.setFillColor(ink)
        c.drawString(M + CW / 2 + 40, ry + 12, strat[:30])
    c.showPage()

    # ==================== PAGE 4: PRECEDENT MATRIX & SPACE PROGRAM ====================
    draw_header_footer("03", "PRECEDENT MATRIX & SPACE PROGRAM", 4)
    y = ph - 82
    c.setFillColor(ink)
    c.setFont(font_name, 12.5)
    c.drawString(M, y, "1. 국내외 유사 사례 비교 매트릭스")
    y -= 16
    precs = (pre.get("precedents") or [])[:4]
    # Header
    c.setFillColor(ink)
    c.rect(M, y - 24, CW, 24, fill=1, stroke=0)
    c.setFillColor(colors.white)
    c.setFont(font_name, 8.5)
    c.drawString(M + 8, y - 16, "사례명")
    c.drawString(M + 170, y - 16, "규모")
    c.drawString(M + 230, y - 16, "핵심 설계 전략")
    c.drawString(M + 375, y - 16, "본 프로젝트 적용점")
    y -= 24
    for item in precs:
        rh = 36
        c.setFillColor(colors.white)
        c.setStrokeColor(line_col)
        c.rect(M, y - rh, CW, rh, fill=1, stroke=1)
        c.setFillColor(ink)
        c.setFont(font_name, 8.5)
        c.drawString(M + 8, y - 22, str(item.get("name", ""))[:22])
        c.drawString(M + 170, y - 22, str(item.get("area", ""))[:10])
        c.setFillColor(muted)
        c.drawString(M + 230, y - 22, str(item.get("strategy", ""))[:20])
        c.setFillColor(ink)
        c.drawString(M + 375, y - 22, str(item.get("takeaway", ""))[:20])
        y -= rh

    y -= 34
    c.setFillColor(ink)
    c.setFont(font_name, 12.5)
    c.drawString(M, y, "2. 프로그램 면적 배분 계획 (법정 용적률 한도 연동)")
    y -= 28
    sp = pre.get("space_program") or {}
    ratios = sp.get("ratios") or {}
    tgfa = float(sp.get("target_gfa_m2") or m["gfa"])
    bar_colors = [amber, colors.HexColor("#3F3F46"), colors.HexColor("#71717A"), colors.HexColor("#A1A1AA")]
    for idx, (label, key) in enumerate([("전용 공간", "private"), ("공용·커뮤니티", "public"), ("수직 코어·설비", "core"), ("주차·필로티", "parking")]):
        pct = float(ratios.get(key, 0))
        area_v = tgfa * pct / 100.0
        c.setFillColor(ink)
        c.setFont(font_name, 9.5)
        c.drawString(M, y, f"{label}")
        c.setFillColor(soft_bg)
        c.rect(M + 115, y - 3, 280, 14, fill=1, stroke=0)
        c.setFillColor(bar_colors[idx])
        c.rect(M + 115, y - 3, max(4, 280 * min(100, pct) / 100.0), 14, fill=1, stroke=0)
        c.setFillColor(ink)
        c.drawRightString(pw - M, y, f"{pct:.0f}%  ({area_v:.1f} ㎡)")
        y -= 28

    y -= 24
    c.setFillColor(ink)
    c.setFont(font_name, 12.5)
    c.drawString(M, y, "3. 층별 예상 프로그램 조닝 요약")
    y -= 16
    floor_plan_rows = [
        ("1F (필로티)", "주차장 · 보행 포켓 쉼터 · 투시형 진입 로비 · 코어"),
        ("2F ~ 3F", "기준층 전용 주거 유닛 · 남향 발코니 · 자연 맞통풍 코어"),
        ("4F ~ 5F", "정북일조 사선 대응 계단식 테라스 유닛 · 최상층 곡면 캐노피"),
    ]
    for fl, desc in floor_plan_rows:
        c.setFillColor(soft_bg)
        c.setStrokeColor(line_col)
        c.rect(M, y - 32, 95, 32, fill=1, stroke=1)
        c.setFillColor(colors.white)
        c.rect(M + 95, y - 32, CW - 95, 32, fill=1, stroke=1)
        c.setFillColor(amber)
        c.setFont(font_name, 9)
        c.drawString(M + 10, y - 20, fl)
        c.setFillColor(ink)
        c.drawString(M + 108, y - 20, desc)
        y -= 32
    c.showPage()

    # ==================== PAGE 5: DIAGRAMS & CRITIQUE LOG ====================
    draw_header_footer("04", "CONCEPT DIAGRAMS & CRITIQUE RESPONSE", 5)
    y = ph - 82
    c.setFillColor(ink)
    c.setFont(font_name, 12.5)
    c.drawString(M, y, "1. 매스 프로세스 및 환경·동선 다이어그램")
    y -= 12
    if diagrams:
        dw = (CW - 12) / 2 if len(diagrams) >= 2 else CW
        dh = 215
        for idx, dp in enumerate(diagrams[:2]):
            dx = M + idx * (dw + 12)
            c.setFillColor(colors.white)
            c.setStrokeColor(line_col)
            c.rect(dx, y - dh, dw, dh, fill=1, stroke=1)
            try:
                c.drawImage(str(dp), dx + 4, y - dh + 18, width=dw - 8, height=dh - 24, preserveAspectRatio=True, anchor="c")
            except Exception:
                pass
            c.setFillColor(muted)
            c.setFont(font_name, 7.5)
            c.drawString(dx + 8, y - dh + 6, dp.name[:38])
        y -= (dh + 30)
    else:
        c.setFillColor(soft_bg)
        c.rect(M, y - 90, CW, 80, fill=1, stroke=1)
        c.setFillColor(muted)
        c.setFont(font_name, 9)
        c.drawCentredString(pw / 2, y - 54, "04_render/diagrams/ 폴더에 다이어그램을 저장하면 이 영역에 자동 배치됩니다.")
        y -= 115

    c.setFillColor(ink)
    c.setFont(font_name, 12.5)
    c.drawString(M, y, "2. 리뷰 · 크리틱 반영 로그 (Before → After)")
    y -= 16
    for cr in (pre.get("critiques") or [])[:5]:
        fb = str(cr.get("feedback") or "").strip()
        rp = str(cr.get("response") or "").strip()
        if not rp and "/" in fb:
            parts = fb.split("/", 1)
            fb, rp = parts[0].strip(), parts[1].strip()
        c.setFillColor(soft_bg)
        c.setStrokeColor(line_col)
        c.rect(M, y - 48, CW, 44, fill=1, stroke=1)
        c.setFillColor(amber)
        c.rect(M, y - 48, 3, 44, fill=1, stroke=0)
        c.setFillColor(ink)
        c.setFont(font_name, 9)
        c.drawString(M + 12, y - 20, f"[{cr.get('week', '리뷰')}] 지적: {fb[:54]}")
        c.setFillColor(muted)
        c.setFont(font_name, 8.5)
        c.drawString(M + 12, y - 36, f"→ 설계 반영: {(rp or '검토 및 도면 반영 완료')[:58]}")
        y -= 52
    c.showPage()

    # ==================== PAGE 6: CAD DRAWINGS & PERSPECTIVES ====================
    draw_header_footer("05", "ARCHITECTURAL DRAWINGS & PERSPECTIVES", 6)
    y = ph - 82
    c.setFillColor(ink)
    c.setFont(font_name, 12.5)
    c.drawString(M, y, "1. 주요 공간 투시도 및 조감도")
    y -= 12
    p_show = perspectives[:2]
    if p_show:
        pw2 = (CW - 12) / 2 if len(p_show) >= 2 else CW
        ph2 = 220
        for idx, pp in enumerate(p_show):
            px = M + idx * (pw2 + 12)
            c.setFillColor(soft_bg)
            c.setStrokeColor(line_col)
            c.rect(px, y - ph2, pw2, ph2, fill=1, stroke=1)
            try:
                c.drawImage(str(pp), px + 3, y - ph2 + 18, width=pw2 - 6, height=ph2 - 22, preserveAspectRatio=True, anchor="c")
            except Exception:
                pass
            c.setFillColor(muted)
            c.setFont(font_name, 7.5)
            c.drawString(px + 8, y - ph2 + 6, pp.name[:38])
        y -= (ph2 + 30)
    else:
        y -= 40

    c.setFillColor(ink)
    c.setFont(font_name, 12.5)
    c.drawString(M, y, "2. 최종 CAD 도면 (평면도 · 입면도 · 단면도)")
    y -= 12
    if cad_imgs:
        cw2 = (CW - 12) / 2 if len(cad_imgs) >= 2 else CW
        ch2 = 215
        for idx, cp in enumerate(cad_imgs[:2]):
            cx2 = M + idx * (cw2 + 12)
            c.setFillColor(colors.white)
            c.setStrokeColor(line_col)
            c.rect(cx2, y - ch2, cw2, ch2, fill=1, stroke=1)
            try:
                c.drawImage(str(cp), cx2 + 4, y - ch2 + 18, width=cw2 - 8, height=ch2 - 22, preserveAspectRatio=True, anchor="c")
            except Exception:
                pass
            c.setFillColor(muted)
            c.setFont(font_name, 7.5)
            c.drawString(cx2 + 8, y - ch2 + 6, cp.name[:38])
    else:
        c.setFillColor(soft_bg)
        c.rect(M, y - 95, CW, 85, fill=1, stroke=1)
        c.setFillColor(muted)
        c.setFont(font_name, 9)
        c.drawCentredString(pw / 2, y - 56, "02_cad/03_plotted/ 또는 02_cad/에 최종 도면 PNG를 저장하면 자동 수록됩니다.")

    c.showPage()
    c.save()
    return {"ok": True, "path": str(out_path), "format": "pdf", "pages": 6}


# ---------------------------------------------------------------------------
# 6. A0 / A1 Exhibition Panel Builder (Vector SVG)
# ---------------------------------------------------------------------------
def _img_to_b64_uri(fp: Path, max_w: int = 1200) -> str:
    import base64
    try:
        from PIL import Image
        with Image.open(fp) as im:
            im = im.convert("RGB")
            if im.width > max_w:
                im = im.resize((max_w, int(im.height * max_w / im.width)))
            buf = io.BytesIO()
            im.save(buf, format="JPEG", quality=86, optimize=True)
            return "data:image/jpeg;base64," + base64.b64encode(buf.getvalue()).decode("ascii")
    except Exception:
        return "data:image/png;base64," + base64.b64encode(fp.read_bytes()).decode("ascii")


def _img_to_b64_uri(fp: Path, max_w: int = 1200) -> str:
    import base64
    try:
        from PIL import Image
        with Image.open(fp) as im:
            im = im.convert("RGB")
            if im.width > max_w:
                im = im.resize((max_w, int(im.height * max_w / im.width)))
            buf = io.BytesIO()
            im.save(buf, format="JPEG", quality=86, optimize=True)
            return "data:image/jpeg;base64," + base64.b64encode(buf.getvalue()).decode("ascii")
    except Exception:
        return "data:image/png;base64," + base64.b64encode(fp.read_bytes()).decode("ascii")


def generate_exhibition_panel(project_dir: Path, size: str = "A0", count: int = 2) -> dict:
    """Generate filled A0/A1 exhibition boards (Base64-embedded SVG + Print-Ready PDF) using real project renders, diagrams & CAD drawings."""
    spec = _read_spec(project_dir)
    reg = _read_reg(project_dir)
    m = _extract_metrics(spec, reg)
    panels_dir = project_dir / "05_output" / "panels"
    panels_dir.mkdir(parents=True, exist_ok=True)

    proj_name = spec.get("display_name_ko") or spec.get("project_name_ko") or project_dir.name
    address = spec.get("site", {}).get("address_ko") or spec.get("site", {}).get("address") or "대상지"
    zoning = spec.get("site", {}).get("zoning_ko") or reg.get("zoning") or "제2종일반주거지역"
    floors = spec.get("program", {}).get("target_floors") or "지상 5층"

    exts = {".png", ".jpg", ".jpeg", ".webp"}
    rdir = project_dir / "04_render"
    all_renders = [p for p in sorted(rdir.rglob("*"), key=lambda x: x.stat().st_mtime, reverse=True) if p.is_file() and p.suffix.lower() in exts] if rdir.exists() else []
    diag_dir = rdir / "diagrams"
    pack_diags = [p for p in sorted(diag_dir.iterdir(), key=lambda x: x.name.lower()) if p.is_file() and p.suffix.lower() in exts] if diag_dir.exists() else []

    hero_pri = {"exterior": 0, "aerial": 1, "landscape": 2, "interior": 3, "diagram": 9}
    classified = [(p, _classify_img_role(p)) for p in all_renders]
    perspectives = [p for p, role in sorted(classified, key=lambda x: hero_pri.get(x[1], 5)) if role != "diagram"]
    diagrams = pack_diags if pack_diags else [p for p, role in classified if role == "diagram"]

    cad_imgs = []
    for sub in ("03_plotted", "02_cad_final", "01_revit_raw", ""):
        cd = (project_dir / "02_cad" / sub) if sub else (project_dir / "02_cad")
        if cd.exists():
            found = [p for p in sorted(cd.iterdir(), key=lambda x: x.name.lower()) if p.is_file() and p.suffix.lower() in exts]
            if found:
                cad_imgs = found[:6]
                break

    size_mm = (841, 1189) if size.upper() == "A0" else (594, 841)
    count = max(1, min(4, int(count)))

    board_titles = [
        ("01", "CONCEPT · SITE · HERO PERSPECTIVE", "대지분석 · 매스 프로세스 · 메인 투시도"),
        ("02", "DIAGRAMS · FLOOR PLANS · ELEVATIONS", "필수 다이어그램 · 평면도 · 입면도"),
        ("03", "SECTIONS · DETAILS · INTERIOR VIEWS", "단면도 · 구조/외피 디테일 · 내부 공간"),
        ("04", "PHYSICAL MODEL · SUSTAINABILITY · SUMMARY", "모형 · 환경/법규 요약 · 결론"),
    ]

    svg_files = []
    preview_svgs = []
    board_assets_for_pdf = []

    for idx in range(count):
        num, en_sub, ko_sub = board_titles[idx]
        w, h = 841, 1189

        hero_fp = perspectives[idx] if idx < len(perspectives) else (perspectives[0] if perspectives else None)
        b_diags = diagrams[idx * 3 : idx * 3 + 3] if idx * 3 < len(diagrams) else diagrams[:3]
        cad_fp = cad_imgs[idx] if idx < len(cad_imgs) else (cad_imgs[0] if cad_imgs else None)
        board_assets_for_pdf.append((num, en_sub, ko_sub, hero_fp, b_diags, cad_fp))

        def img_tag(fp: Path | None, x: int, y: int, bw: int, bh: int, placeholder: str, fit: str = "xMidYMid slice") -> str:
            if fp and fp.exists():
                uri = _img_to_b64_uri(fp, max_w=1100)
                return (
                    f'<rect x="{x}" y="{y}" width="{bw}" height="{bh}" fill="#FFFFFF" stroke="#E4E4E7"/>'
                    f'<image href="{uri}" x="{x + 2}" y="{y + 2}" width="{bw - 4}" height="{bh - 22}" preserveAspectRatio="{fit}"/>'
                    f'<rect x="{x}" y="{y + bh - 20}" width="{bw}" height="20" fill="#FAFAFB" stroke="#E4E4E7"/>'
                    f'<text x="{x + 8}" y="{y + bh - 6}" font-family="sans-serif" font-size="9.5" fill="#52525B">{html.escape(fp.name[:42])}</text>'
                )
            return (
                f'<rect x="{x}" y="{y}" width="{bw}" height="{bh}" fill="#F8F8FA" stroke="#D4D4D8" stroke-dasharray="6 4"/>'
                f'<text x="{x + bw // 2}" y="{y + bh // 2}" text-anchor="middle" font-family="sans-serif" font-size="11.5" font-weight="600" fill="#A1A1AA">{placeholder}</text>'
            )

        zone_a_svg = img_tag(hero_fp, 48, 142, w - 96, 390, f"ZONE A · HERO VISUAL ({size} BOARD {num})", "xMidYMid slice")
        slot_xs = [48, 302, 556]
        slot_ws = [236, 236, 237]
        zone_b_parts = []
        for s_i in range(3):
            dfp = b_diags[s_i] if s_i < len(b_diags) else None
            zone_b_parts.append(img_tag(dfp, slot_xs[s_i], 554, slot_ws[s_i], 260, f"DIAGRAM SLOT B-{s_i + 1}", "xMidYMid meet"))
        zone_c_svg = img_tag(cad_fp, 48, 836, 490, 265, "ZONE C · CAD DRAWINGS (02_cad/03_plotted/)", "xMidYMid meet")

        svg = (
            f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{size_mm[0]}mm" height="{size_mm[1]}mm">\n'
            f'  <rect width="{w}" height="{h}" fill="#FFFFFF"/>\n'
            f'  <rect x="36" y="36" width="{w - 72}" height="{h - 72}" fill="none" stroke="#E4E4E7" stroke-width="1"/>\n'
            f'  <rect x="36" y="36" width="6" height="72" fill="#E08A3C"/>\n'
            f'  <text x="56" y="68" font-family="sans-serif" font-size="28" font-weight="800" fill="#18181B">{html.escape(proj_name)}</text>\n'
            f'  <text x="56" y="96" font-family="sans-serif" font-size="13" fill="#71717A">{en_sub} · {ko_sub}</text>\n'
            f'  <text x="{w - 52}" y="78" text-anchor="end" font-family="sans-serif" font-size="36" font-weight="800" fill="#E08A3C">{num}/{count:02d}</text>\n'
            f'  <line x1="36" y1="122" x2="{w - 36}" y2="122" stroke="#262626" stroke-width="1.5"/>\n'
            f'  {zone_a_svg}\n'
            f'  {"".join(zone_b_parts)}\n'
            f'  {zone_c_svg}\n'
            f'  <rect x="556" y="836" width="237" height="265" fill="#FFFFFF" stroke="#E4E4E7"/>\n'
            f'  <rect x="556" y="836" width="237" height="4" fill="#E08A3C"/>\n'
            f'  <text x="574" y="868" font-family="sans-serif" font-size="12" font-weight="800" fill="#E08A3C">PROJECT DATA</text>\n'
            f'  <text x="574" y="896" font-family="sans-serif" font-size="11" fill="#262626">Site: {html.escape(address)[:24]}</text>\n'
            f'  <text x="574" y="918" font-family="sans-serif" font-size="11" fill="#262626">Zoning: {html.escape(zoning)}</text>\n'
            f'  <text x="574" y="940" font-family="sans-serif" font-size="11" fill="#262626">Area: {m["site_area"]:.1f} ㎡ / {floors}</text>\n'
            f'  <text x="574" y="962" font-family="sans-serif" font-size="11" fill="#262626">BCR: {m["bcr"]}% (Max {m["max_bcr"]:.0f}%)</text>\n'
            f'  <text x="574" y="984" font-family="sans-serif" font-size="11" fill="#262626">FAR: {m["far"]}% (Max {m["max_far"]:.0f}%)</text>\n'
            f'  <text x="574" y="1014" font-family="sans-serif" font-size="10" fill="#71717A">Embedded: {len(perspectives)} Views · {len(diagrams)} Diagrams · {len(cad_imgs)} CAD</text>\n'
            f'  <line x1="36" y1="{h - 68}" x2="{w - 36}" y2="{h - 68}" stroke="#E4E4E7" stroke-width="1"/>\n'
            f'  <text x="48" y="{h - 48}" font-family="sans-serif" font-size="11" fill="#71717A">YSJ STUDIO v9.1 · EXHIBITION PANEL ({size} {num}/{count:02d})</text>\n'
            f'  <text x="{w - 48}" y="{h - 48}" text-anchor="end" font-family="sans-serif" font-size="11" fill="#71717A">{project_dir.name}</text>\n'
            f'</svg>'
        )
        fp = panels_dir / f"panel_{size.lower()}_{num}.svg"
        fp.write_text(svg, encoding="utf-8")
        svg_files.append(str(fp))
        preview_svgs.append(svg)

    pdf_path = panels_dir / f"{project_dir.name}_exhibition_panel_{size.lower()}.pdf"
    try:
        from reportlab.lib import colors
        from reportlab.lib.pagesizes import A3
        from reportlab.pdfbase import pdfmetrics
        from reportlab.pdfbase.ttfonts import TTFont
        from reportlab.pdfgen import canvas

        font_name = "Helvetica"
        kr_font = _find_korean_font()
        if kr_font:
            try:
                pdfmetrics.registerFont(TTFont("YSJKR_P", kr_font))
                font_name = "YSJKR_P"
            except Exception:
                pass

        c = canvas.Canvas(str(pdf_path), pagesize=A3)
        pw, ph = A3
        sx, sy = pw / 841.0, ph / 1189.0
        amber = colors.HexColor("#E08A3C")
        ink = colors.HexColor("#18181B")
        muted = colors.HexColor("#71717A")
        line_col = colors.HexColor("#E4E4E7")

        for num, en_sub, ko_sub, hero_fp, b_diags, cad_fp in board_assets_for_pdf:
            c.setFillColor(amber)
            c.rect(36 * sx, ph - 108 * sy, 6 * sx, 72 * sy, fill=1, stroke=0)
            c.setFillColor(ink)
            c.setFont(font_name, 22)
            c.drawString(56 * sx, ph - 68 * sy, str(proj_name)[:28])
            c.setFillColor(muted)
            c.setFont(font_name, 10.5)
            c.drawString(56 * sx, ph - 96 * sy, f"{en_sub} · {ko_sub}")
            c.setFillColor(amber)
            c.setFont(font_name, 26)
            c.drawRightString((841 - 52) * sx, ph - 78 * sy, f"{num}/{count:02d}")
            c.setStrokeColor(ink)
            c.line(36 * sx, ph - 122 * sy, (841 - 36) * sx, ph - 122 * sy)

            if hero_fp and hero_fp.exists():
                try:
                    c.drawImage(str(hero_fp), 48 * sx, ph - 532 * sy, width=(841 - 96) * sx, height=390 * sy, preserveAspectRatio=True, anchor="c")
                except Exception:
                    pass
            for s_i, sx0 in enumerate([48, 302, 556]):
                c.setStrokeColor(line_col)
                c.rect(sx0 * sx, ph - 814 * sy, 236 * sx, 260 * sy, fill=0, stroke=1)
                if s_i < len(b_diags) and b_diags[s_i].exists():
                    try:
                        c.drawImage(str(b_diags[s_i]), (sx0 + 3) * sx, ph - 810 * sy, width=230 * sx, height=252 * sy, preserveAspectRatio=True, anchor="c")
                    except Exception:
                        pass
            c.setStrokeColor(line_col)
            c.rect(48 * sx, ph - 1101 * sy, 490 * sx, 265 * sy, fill=0, stroke=1)
            if cad_fp and cad_fp.exists():
                try:
                    c.drawImage(str(cad_fp), 52 * sx, ph - 1097 * sy, width=482 * sx, height=257 * sy, preserveAspectRatio=True, anchor="c")
                except Exception:
                    pass
            c.rect(556 * sx, ph - 1101 * sy, 237 * sx, 265 * sy, fill=0, stroke=1)
            c.setFillColor(amber)
            c.setFont(font_name, 10)
            c.drawString(572 * sx, ph - 868 * sy, "PROJECT DATA")
            c.setFillColor(ink)
            c.setFont(font_name, 9)
            c.drawString(572 * sx, ph - 896 * sy, f"Site: {address[:22]}")
            c.drawString(572 * sx, ph - 918 * sy, f"Zoning: {zoning}")
            c.drawString(572 * sx, ph - 940 * sy, f"Area: {m['site_area']:.1f}㎡ · {floors}")
            c.drawString(572 * sx, ph - 962 * sy, f"BCR/FAR: {m['bcr']}% / {m['far']}%")
            c.showPage()
        c.save()
    except Exception:
        pdf_path = None

    return {
        "ok": True,
        "size": size.upper(),
        "count": count,
        "panels_dir": str(panels_dir),
        "files": svg_files,
        "pdf_path": str(pdf_path) if pdf_path else "",
        "preview_svg": preview_svgs[0] if preview_svgs else "",
        "preview_svgs": preview_svgs,
        "embedded_counts": {"perspectives": len(perspectives), "diagrams": len(diagrams), "cad": len(cad_imgs)},
    }
