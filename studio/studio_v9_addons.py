"""YSJ STUDIO v9.0 — Solar & Daylight Envelope, Material Spec Board, Mobile Read-Only View & GitHub Sync."""

from __future__ import annotations
import re

import datetime
import html
import json
import math
import shutil
import socket
import subprocess
from pathlib import Path


def _read_json(p: Path, default):
    if p.exists():
        try:
            return json.loads(p.read_text(encoding="utf-8"))
        except Exception:
            pass
    return default


def get_lan_ip() -> str:
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        ip = s.getsockname()[0]
        s.close()
        return ip
    except Exception:
        return "127.0.0.1"


# ---------------------------------------------------------------------------
# 1. Solar Altitude & Korean 정북일조 사선 Envelope Simulator (SVG + JSON)
# ---------------------------------------------------------------------------
def generate_solar_envelope(project_dir: Path, latitude: float = 36.78) -> dict:
    spec = _read_json(project_dir / "project_spec.json", {})
    site_dir = project_dir / "01_site"
    site_dir.mkdir(parents=True, exist_ok=True)

    proj_name = spec.get("display_name_ko") or spec.get("project_name_ko") or project_dir.name
    floors_str = str(spec.get("program", {}).get("target_floors") or "지상 5층")
    num_floors = 5
    for n in range(15, 0, -1):
        if str(n) in floors_str:
            num_floors = n
            break
    bldg_h = round(num_floors * 3.3 + 0.8, 1)  # m

    # Real meridian solar altitudes for Korea (~36.8N)
    alt_summer = round(90.0 - latitude + 23.44, 1)   # ~76.7 deg
    alt_equinox = round(90.0 - latitude, 1)          # ~53.2 deg
    alt_winter = round(90.0 - latitude - 23.44, 1)   # ~29.8 deg

    # Shadow lengths at solar noon (m)
    sh_summer = round(bldg_h / math.tan(math.radians(alt_summer)), 1)
    sh_equinox = round(bldg_h / math.tan(math.radians(alt_equinox)), 1)
    sh_winter = round(bldg_h / math.tan(math.radians(alt_winter)), 1)

    # Korean Building Act 정북일조 사선제한: H <= 9m -> 1.5m setback; H > 9m -> H/2 setback
    setback_9m = 1.5
    setback_top = round(bldg_h / 2.0, 2) if bldg_h > 9.0 else 1.5

    w, h = 920, 480
    g_y = 390  # ground line
    scale = 14.0  # px per meter
    bx_left = 260
    bx_w = int(14 * scale)
    bx_right = bx_left + bx_w
    top_y = int(g_y - bldg_h * scale)
    y_9m = int(g_y - 9.0 * scale)

    # North boundary line on right side (bx_right + 1.5m)
    north_x = int(bx_right + setback_9m * scale)
    # Envelope diagonal from (north_x - 1.5m, 9m) up-left at 2:1 slope (dz/dx = 2 -> dx = (H-9)/2)
    env_top_x = int(north_x - setback_top * scale)

    # Floor slab lines + stepped terrace profile
    floor_lines = []
    for f in range(1, num_floors + 1):
        fy = int(g_y - f * 3.3 * scale)
        step_x = bx_right if f * 3.3 <= 9.0 else int(north_x - (f * 3.3 / 2.0) * scale)
        step_x = max(bx_left + 70, min(bx_right, step_x))
        floor_lines.append(f'<line x1="{bx_left}" y1="{fy}" x2="{step_x}" y2="{fy}" stroke="#52525B" stroke-width="1.2"/>')
        floor_lines.append(f'<text x="{bx_left - 34}" y="{fy + 4}" font-family="sans-serif" font-size="10" fill="#71717A">{f}F</text>')

    # Stepped building silhouette polygon
    poly_pts = f"{bx_left},{g_y} {bx_right},{g_y} {bx_right},{y_9m} {env_top_x},{top_y} {bx_left},{top_y}"

    # Solar rays from South (left) hitting roof & terrace
    def ray_line(alt_deg: float, color: str, label: str, y_off: int):
        dx = 175
        dy = int(dx * math.tan(math.radians(min(78, alt_deg))))
        x2, y2 = bx_left + 30, top_y + y_off
        x1, y1 = x2 - dx, max(45, y2 - dy)
        return (
            f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="{color}" stroke-width="2" stroke-dasharray="5 3"/>'
            f'<text x="{x1 - 4}" y="{y1 - 6}" font-family="sans-serif" font-size="10.5" font-weight="700" fill="{color}">{label} ({alt_deg}°)</text>'
        )

    svg = f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}">
  <rect width="{w}" height="{h}" fill="#FFFFFF"/>
  <!-- Header -->
  <rect x="24" y="18" width="4" height="36" fill="#E08A3C"/>
  <text x="38" y="34" font-family="sans-serif" font-size="14" font-weight="800" fill="#18181B">SOLAR &amp; NORTH-SETBACK ENVELOPE · {html.escape(proj_name)}</text>
  <text x="38" y="51" font-family="sans-serif" font-size="10.5" fill="#71717A">위도 {latitude}°N 기준 계절별 남중고도 · 정북일조 사선제한(9m이하 1.5m / 초과 H/2) 단면 검증</text>

  <!-- Ground Line -->
  <line x1="40" y1="{g_y}" x2="{w - 40}" y2="{g_y}" stroke="#18181B" stroke-width="2"/>
  <text x="52" y="{g_y + 18}" font-family="sans-serif" font-size="10.5" font-weight="700" fill="#D97706">◀ SOUTH (남측 · 채광 유입)</text>
  <text x="{w - 220}" y="{g_y + 18}" font-family="sans-serif" font-size="10.5" font-weight="700" fill="#52525B">NORTH (정북 인접대지 경계) ▶</text>

  <!-- Building Stepped Terrace Mass -->
  <polygon points="{poly_pts}" fill="rgba(224,138,60,0.14)" stroke="#18181B" stroke-width="2"/>
  {"".join(floor_lines)}

  <!-- North Boundary & Setback Envelope Line -->
  <line x1="{north_x}" y1="75" x2="{north_x}" y2="{g_y + 10}" stroke="#EF4444" stroke-width="1.6" stroke-dasharray="6 4"/>
  <text x="{north_x + 6}" y="94" font-family="sans-serif" font-size="10" font-weight="700" fill="#EF4444">정북 인접대지 경계선</text>
  <line x1="{north_x - int(1.5*scale)}" y1="{y_9m}" x2="{env_top_x - 30}" y2="{top_y - 60}" stroke="#E08A3C" stroke-width="2" stroke-dasharray="4 3"/>
  <text x="{env_top_x + 12}" y="{top_y - 12}" font-family="sans-serif" font-size="10.5" font-weight="700" fill="#E08A3C">정북일조 사선 (최상층 이격 {setback_top}m)</text>

  <!-- Seasonal Solar Rays -->
  {ray_line(alt_summer, "#F59E0B", "하지", 10)}
  {ray_line(alt_equinox, "#E08A3C", "춘·추분", 40)}
  {ray_line(alt_winter, "#3B82F6", "동지", 70)}

  <!-- Quantitative Summary Box (Right) -->
  <rect x="615" y="120" width="275" height="235" rx="6" fill="#F8F8FA" stroke="#E4E4E7"/>
  <text x="633" y="148" font-family="sans-serif" font-size="11.5" font-weight="800" fill="#18181B">계절별 일조 · 그림자 분석 요약</text>
  <line x1="633" y1="158" x2="872" y2="158" stroke="#E4E4E7"/>
  <text x="633" y="182" font-family="sans-serif" font-size="10.5" fill="#262626">• 건물 최고 높이 : 약 {bldg_h}m ({num_floors}개 층)</text>
  <text x="633" y="206" font-family="sans-serif" font-size="10.5" fill="#D97706">• 하지 남중고도 {alt_summer}° → 그림자 {sh_summer}m</text>
  <text x="633" y="230" font-family="sans-serif" font-size="10.5" fill="#E08A3C">• 춘추분 남중고도 {alt_equinox}° → 그림자 {sh_equinox}m</text>
  <text x="633" y="254" font-family="sans-serif" font-size="10.5" fill="#2563EB">• 동지 남중고도 {alt_winter}° → 그림자 {sh_winter}m</text>
  <line x1="633" y1="272" x2="872" y2="272" stroke="#E4E4E7"/>
  <text x="633" y="294" font-family="sans-serif" font-size="10.5" font-weight="700" fill="#18181B">정북일조 사선 대응 전략</text>
  <text x="633" y="314" font-family="sans-serif" font-size="9.5" fill="#52525B">9m 초과부 H/2({setback_top}m) 사선 절삭을</text>
  <text x="633" y="330" font-family="sans-serif" font-size="9.5" fill="#52525B">4~5층 계단식 남·북 테라스로 적극 전환</text>
</svg>'''

    svg_path = site_dir / "solar_daylight_envelope.svg"
    svg_path.write_text(svg, encoding="utf-8")
    report = {
        "project": project_dir.name,
        "latitude": latitude,
        "building_height_m": bldg_h,
        "altitudes_deg": {"summer": alt_summer, "equinox": alt_equinox, "winter": alt_winter},
        "noon_shadow_m": {"summer": sh_summer, "equinox": sh_equinox, "winter": sh_winter},
        "north_setback_m": {"under_9m": setback_9m, "top_floor": setback_top},
    }
    (site_dir / "solar_report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    return {"ok": True, "svg": svg, "svg_path": str(svg_path), "report": report}


# ---------------------------------------------------------------------------
# 2. Architectural Material & Spec Board Generator (SVG + JSON + D5 PBR)
# ---------------------------------------------------------------------------
MATERIAL_PALETTES = {
    "concrete_wood": {
        "title": "노출콘크리트 + 탄화목 수직 루버 + 저철분 유리",
        "items": [
            {"code": "EXT-01", "name": "송판 노출 콘크리트", "hex": "#B5B3AE", "d5": "Roughness 0.72 · Bump 0.35", "cost": "185,000원/㎡"},
            {"code": "EXT-02", "name": "탄화목 수직 루버 (Kengo Kuma 톤)", "hex": "#A9744F", "d5": "Roughness 0.58 · Wood Grain", "cost": "240,000원/㎡"},
            {"code": "EXT-03", "name": "삼중 로이 저철분 유리", "hex": "#C8DCE6", "d5": "Specular 0.85 · Opacity 0.25", "cost": "290,000원/㎡"},
            {"code": "INT-01", "name": "화이트 오크 원목 마루", "hex": "#D7BE9C", "d5": "Roughness 0.45 · Warm 3000K", "cost": "135,000원/㎡"},
        ],
    },
    "brick_zinc": {
        "title": "고벽돌 조적 + 차콜 알루미늄 징크 + 오크 소핏",
        "items": [
            {"code": "EXT-01", "name": "적고벽돌 치장쌓기", "hex": "#9E4F3E", "d5": "Roughness 0.82 · Normal 0.6", "cost": "165,000원/㎡"},
            {"code": "EXT-02", "name": "차콜 티타늄 징크 돌출잇기", "hex": "#3B3E44", "d5": "Metallic 0.75 · Roughness 0.32", "cost": "210,000원/㎡"},
            {"code": "EXT-03", "name": "블랙 아노다이징 알루미늄 창호", "hex": "#232528", "d5": "Metallic 0.85 · Roughness 0.28", "cost": "310,000원/㎡"},
            {"code": "INT-01", "name": "따뜻한 스투코 미장 벽체", "hex": "#EFECE6", "d5": "Roughness 0.78 · Matte", "cost": "68,000원/㎡"},
        ],
    },
    "sanaa_white": {
        "title": "화이트 스타코 + 초박형 블랙 커튼월 + 알루미늄 루버",
        "items": [
            {"code": "EXT-01", "name": "초미립 화이트 스타코 플렉스", "hex": "#F4F4F2", "d5": "Roughness 0.80 · Clean White", "cost": "95,000원/㎡"},
            {"code": "EXT-02", "name": "초박형 알루미늄 커튼월", "hex": "#DCE8EE", "d5": "Specular 0.90 · Clear", "cost": "340,000원/㎡"},
            {"code": "EXT-03", "name": "화이트 펀칭 메탈 패널", "hex": "#E2E4E8", "d5": "Metallic 0.55 · Perforated", "cost": "225,000원/㎡"},
            {"code": "INT-01", "name": "라이트 그레이 에폭시 테라조", "hex": "#D5D7DB", "d5": "Roughness 0.28 · Gloss", "cost": "145,000원/㎡"},
        ],
    },
    "limestone_bronze": {
        "title": "베이지 라임스톤 석재 + 브론즈 금속 루버 + Warm Glass",
        "items": [
            {"code": "EXT-01", "name": "포르투갈 베이지 라임스톤 (혼드)", "hex": "#DCD3C4", "d5": "Roughness 0.65 · Stone", "cost": "260,000원/㎡"},
            {"code": "EXT-02", "name": "헤어라인 브론즈 아노다이징 루버", "hex": "#7D6249", "d5": "Metallic 0.88 · Anisotropic", "cost": "280,000원/㎡"},
            {"code": "EXT-03", "name": "웜 틴티드 복층유리", "hex": "#BFC7C1", "d5": "Specular 0.82 · Low-E", "cost": "275,000원/㎡"},
            {"code": "INT-01", "name": "월넛 우드 패널링", "hex": "#6E4F3A", "d5": "Roughness 0.42 · Satin", "cost": "190,000원/㎡"},
        ],
    },
}


def generate_material_board(project_dir: Path, palette_key: str = "concrete_wood") -> dict:
    spec = _read_json(project_dir / "project_spec.json", {})
    rdir = project_dir / "04_render"
    rdir.mkdir(parents=True, exist_ok=True)

    proj_name = spec.get("display_name_ko") or spec.get("project_name_ko") or project_dir.name
    pal = MATERIAL_PALETTES.get(palette_key) or MATERIAL_PALETTES["concrete_wood"]

    w, h = 920, 420
    cards = []
    cw = 205
    for idx, it in enumerate(pal["items"]):
        x = 28 + idx * (cw + 16)
        cards.append(f'''
  <g transform="translate({x}, 94)">
    <rect x="0" y="0" width="{cw}" height="280" rx="6" fill="#FFFFFF" stroke="#E4E4E7"/>
    <rect x="0" y="0" width="{cw}" height="138" rx="6" fill="{it['hex']}"/>
    <rect x="12" y="12" width="58" height="20" rx="3" fill="rgba(24,24,27,0.78)"/>
    <text x="41" y="25" text-anchor="middle" font-family="sans-serif" font-size="9.5" font-weight="700" fill="#FFFFFF">{it['code']}</text>
    <text x="14" y="164" font-family="sans-serif" font-size="11.5" font-weight="800" fill="#18181B">{html.escape(it['name'][:17])}</text>
    <text x="14" y="186" font-family="sans-serif" font-size="9.5" fill="#71717A">HEX: {it['hex']}</text>
    <text x="14" y="206" font-family="sans-serif" font-size="9.5" fill="#52525B">D5: {html.escape(it['d5'])}</text>
    <line x1="14" y1="226" x2="{cw - 14}" y2="226" stroke="#E4E4E7"/>
    <text x="14" y="246" font-family="sans-serif" font-size="9" fill="#71717A">추정 시공 단가 (참고)</text>
    <text x="14" y="264" font-family="sans-serif" font-size="11.5" font-weight="700" fill="#E08A3C">{html.escape(it['cost'])}</text>
  </g>''')

    svg = f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}">
  <rect width="{w}" height="{h}" fill="#FAFAFB"/>
  <rect x="28" y="24" width="4" height="40" fill="#E08A3C"/>
  <text x="42" y="42" font-family="sans-serif" font-size="15" font-weight="800" fill="#18181B">MATERIAL &amp; SPEC BOARD · {html.escape(proj_name)}</text>
  <text x="42" y="62" font-family="sans-serif" font-size="11" fill="#71717A">{html.escape(pal['title'])} (D5 Render PBR &amp; 공사비 단가 연동)</text>
  {"".join(cards)}
  <text x="28" y="400" font-family="sans-serif" font-size="9.5" fill="#71717A">YSJ STUDIO v9.0 · 04_render/material_spec_board.svg</text>
</svg>'''

    svg_path = rdir / "material_spec_board.svg"
    svg_path.write_text(svg, encoding="utf-8")
    (rdir / "material_spec.json").write_text(json.dumps({"palette_key": palette_key, **pal}, ensure_ascii=False, indent=2), encoding="utf-8")
    return {"ok": True, "svg": svg, "svg_path": str(svg_path), "palette": pal}


# ---------------------------------------------------------------------------
# 3. Mobile Read-Only Viewer HTML (/mobile)
# ---------------------------------------------------------------------------
MOBILE_VIEW_HTML = """<!DOCTYPE html>
<html lang="ko">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=device-width, initial-scale=1, maximum-scale=1" />
<title>YSJ STUDIO · Mobile Read-Only</title>
<style>
  :root { --bg:#F8F8FA; --card:#FFFFFF; --ink:#18181B; --muted:#71717A; --accent:#E08A3C; --line:#E4E4E7; }
  * { box-sizing:border-box; }
  body { margin:0; font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',sans-serif; background:var(--bg); color:var(--ink); padding:16px 14px 48px; }
  header { display:flex; justify-content:space-between; align-items:center; margin-bottom:14px; }
  h1 { margin:0; font-size:17px; letter-spacing:0.06em; }
  .badge { font-size:11px; font-weight:700; padding:4px 10px; border-radius:999px; background:#FFF7ED; color:var(--accent); border:1px solid #FED7AA; }
  .card { background:var(--card); border:1px solid var(--line); border-radius:12px; padding:14px; margin-bottom:12px; }
  .title { font-size:12px; font-weight:700; color:var(--muted); text-transform:uppercase; letter-spacing:0.08em; margin-bottom:8px; }
  .proj { padding:10px 0; border-bottom:1px solid var(--line); }
  .proj:last-child { border-bottom:none; }
  .btn { display:block; text-align:center; padding:12px; border-radius:10px; background:var(--ink); color:#fff; text-decoration:none; font-weight:700; font-size:13px; margin-bottom:12px; }
  .note { font-size:11px; color:var(--muted); text-align:center; margin-top:16px; }
</style>
</head>
<body>
  <header>
    <h1>YSJ STUDIO</h1>
    <span class="badge" id="mDday">읽기 전용</span>
  </header>
  <a class="btn" href="/portfolio">🌐 A4 에디토리얼 포트폴리오 열기 →</a>
  <div class="card">
    <div class="title">진행 프로젝트 현황</div>
    <div id="mProjects">불러오는 중...</div>
  </div>
  <div class="card">
    <div class="title">마감 마일스톤 체크리스트</div>
    <div id="mSteps">불러오는 중...</div>
  </div>
  <div class="note">YSJ STUDIO v9.0 · 스마트폰 읽기 전용 뷰 (PC 제어 비활성화)</div>
<script>
async function boot() {
  try {
    const [pr, ms] = await Promise.all([
      fetch('/api/projects').then(r => r.json()),
      fetch('/api/milestones').then(r => r.json()),
    ]);
    if (ms && ms.title) {
      const diff = Math.round((new Date(ms.target_date + 'T00:00:00') - new Date().setHours(0,0,0,0)) / 86400000);
      document.getElementById('mDday').textContent = `${ms.title} ${diff >= 0 ? 'D-' + diff : 'D+' + Math.abs(diff)}`;
      document.getElementById('mSteps').innerHTML = (ms.steps || []).map(s => `<div style="padding:5px 0;font-size:13px;">${s.done ? '✅' : '⬜'} ${s.label}</div>`).join('');
    }
    const list = (pr && pr.projects) || [];
    document.getElementById('mProjects').innerHTML = list.length ? list.map(p => `
      <div class="proj">
        <div style="font-weight:700;font-size:14px;">${p.name || p.id}</div>
        <div style="font-size:12px;color:#71717A;margin-top:2px;">${p.id} · ${p.address || ''}</div>
      </div>`).join('') : '<div style="font-size:13px;color:#71717A;">등록된 프로젝트가 없습니다.</div>';
  } catch (e) {
    document.getElementById('mProjects').textContent = 'PC 서버와 연결할 수 없습니다.';
  }
}
boot();
</script>
</body>
</html>"""


# ---------------------------------------------------------------------------
# 4. Architecture-Safe GitHub Backup & Portfolio Pages Sync
# ---------------------------------------------------------------------------
ARCH_GITIGNORE = """# YSJ STUDIO Architecture-Safe .gitignore (Large BIM/CAD/3D binaries excluded)
*.rvt
*.rfa
*.rte
*.dwg
*.dxf
*.bak
*.3dm
*.3dmbak
*.stl
*.obj
*.fbx
*.psd
*.ai
*.mp4
*.mov
__pycache__/
*.pyc
.DS_Store
Thumbs.db
"""


def run_github_sync(root_dir: Path, repo_url: str = "", commit_msg: str = "") -> dict:
    """Create architecture-safe .gitignore and run git init/add/commit/push if git is installed."""
    gi_path = root_dir / ".gitignore"
    if not gi_path.exists():
        gi_path.write_text(ARCH_GITIGNORE, encoding="utf-8")

    def _clean_repo_url(raw: str) -> str:
        raw = (raw or "").strip()
        if not raw:
            return ""
        m = re.search(r"https?://[^\s\)\]<>\"']+", raw)
        return m.group(0).rstrip(".,;") if m else raw

    cfg_path = root_dir / "github_sync_config.json"
    cfg = _read_json(cfg_path, {"repo_url": ""})
    cleaned_in = _clean_repo_url(repo_url)
    if cleaned_in:
        cfg["repo_url"] = cleaned_in
        cfg_path.write_text(json.dumps(cfg, ensure_ascii=False, indent=2), encoding="utf-8")
    elif cfg.get("repo_url"):
        cleaned_cfg = _clean_repo_url(cfg.get("repo_url", ""))
        if cleaned_cfg != cfg.get("repo_url"):
            cfg["repo_url"] = cleaned_cfg
            cfg_path.write_text(json.dumps(cfg, ensure_ascii=False, indent=2), encoding="utf-8")

    target_url = _clean_repo_url(cfg.get("repo_url", ""))
    msg = commit_msg.strip() or f"YSJ STUDIO sync {datetime.datetime.now().strftime('%Y-%m-%d %H:%M')}"

    def _git(args: list[str]) -> tuple[int, str]:
        try:
            proc = subprocess.run(["git"] + args, cwd=str(root_dir), capture_output=True, text=True, timeout=30)
            return proc.returncode, (proc.stdout + "\n" + proc.stderr).strip()
        except Exception as e:
            return 1, str(e)

    logs = [f".gitignore 확인 완료 ({gi_path.name})"]
    if not (root_dir / ".git").exists():
        rc, out = _git(["init"])
        logs.append(f"git init (rc={rc}): {out}")

    if not target_url:
        rc_rem, out_rem = _git(["remote", "get-url", "origin"])
        if rc_rem == 0 and out_rem.strip():
            target_url = _clean_repo_url(out_rem.strip())
            if target_url:
                cfg["repo_url"] = target_url
                cfg_path.write_text(json.dumps(cfg, ensure_ascii=False, indent=2), encoding="utf-8")

    if target_url:
        _git(["remote", "remove", "origin"])
        rc, out = _git(["remote", "add", "origin", target_url])
        logs.append(f"remote origin 설정: {target_url}")

    # Mirror lightweight public portfolio to /docs for 1-click GitHub Pages (Settings -> Pages -> /docs)
    docs_dir = root_dir / "docs"
    port_dir = root_dir / "portfolio"
    if port_dir.exists():
        from urllib.parse import unquote
        docs_dir.mkdir(parents=True, exist_ok=True)
        idx_src = port_dir / "index.html"
        if idx_src.exists():
            shutil.copy2(idx_src, docs_dir / "index.html")
        # Fix: studio_dashboard.py writes portfolio_live_data.json; check both filenames!
        live_candidates = [port_dir / "portfolio_live_data.json", port_dir / "portfolio_live.json"]
        live_src = next((p for p in live_candidates if p.exists()), None)
        if live_src is not None:
            live_obj = json.loads(live_src.read_text(encoding="utf-8"))
            media_root = docs_dir / "media"
            media_root.mkdir(parents=True, exist_ok=True)
            copied_media = 0
            for w in live_obj.get("works", []):
                # Rewrite cover image if it uses /api/media?path=
                img_u = str(w.get("image", ""))
                if img_u.startswith("/api/media?path="):
                    raw_q = img_u.split("path=", 1)[1].split("&", 1)[0]
                    rel_p = unquote(raw_q)
                    abs_src = root_dir / "projects" / rel_p
                    if abs_src.exists() and abs_src.is_file():
                        dst_rel = Path(rel_p)
                        dst_abs = media_root / dst_rel
                        dst_abs.parent.mkdir(parents=True, exist_ok=True)
                        shutil.copy2(abs_src, dst_abs)
                        mtime_v = int(abs_src.stat().st_mtime)
                        w["image"] = "./media/" + str(dst_rel).replace("\\", "/") + f"?v={mtime_v}"
                        copied_media += 1
                for key in ("renders", "drawings", "diagramPack", "practiceSheets"):
                    for item in w.get(key, []):
                        src_url = str(item.get("src", ""))
                        if src_url.startswith("/api/media?path="):
                            raw_q = src_url.split("path=", 1)[1].split("&", 1)[0]
                            rel_p = unquote(raw_q)
                            abs_src = root_dir / "projects" / rel_p
                            if abs_src.exists() and abs_src.is_file():
                                dst_rel = Path(rel_p)
                                dst_abs = media_root / dst_rel
                                dst_abs.parent.mkdir(parents=True, exist_ok=True)
                                shutil.copy2(abs_src, dst_abs)
                                mtime_v = int(abs_src.stat().st_mtime)
                                item["src"] = "./media/" + str(dst_rel).replace("\\", "/") + f"?v={mtime_v}"
                                copied_media += 1
            live_json_txt = json.dumps(live_obj, ensure_ascii=False, indent=2)
            (docs_dir / "portfolio_live.json").write_text(live_json_txt, encoding="utf-8")
            (docs_dir / "portfolio_live_data.json").write_text(live_json_txt, encoding="utf-8")
            logs.append(f"GitHub Pages용 /docs 동기화 완료 (작품 {len(live_obj.get('works', []))}개 · 이미지 {copied_media}장 포함)")
        else:
            logs.append("안내: 아직 발행된 포트폴리오 데이터(portfolio_live_data.json)가 없습니다. 먼저 '🚀 포트폴리오 발행'을 눌러주세요.")
    _git(["add", "-A", "docs/"])
    _git(["add", ".gitignore", "portfolio/", "studio/", "style_dna_vault.json", "studio_milestones.json"])
    rc_c, out_c = _git(["commit", "-m", msg])
    logs.append(f"git commit (rc={rc_c}): {out_c[:200]}")

    pushed = False
    if target_url:
        rc_p, out_p = _git(["push", "-u", "origin", "HEAD"])
        pushed = (rc_p == 0)
        logs.append(f"git push (rc={rc_p}): {out_p[:240]}")
    else:
        logs.append("안내: 원격 GitHub 저장소 URL을 입력하면 버튼 한 번으로 자동 Push 및 GitHub Pages 배포가 완료됩니다.")

    return {"ok": True, "pushed": pushed, "repo_url": target_url, "logs": logs}
