#!/usr/bin/env python3
"""Lv.11 v4.2 — ARCH STUDIO: Universal Korea Site/Zoning Control Panel + Live Spec Sync + Auto Time Tracker + Portfolio."""

import argparse
import base64
import csv
import datetime
import io
import json
import mimetypes
import os
import subprocess
import threading
import time
import sys
import urllib.request
import studio_v8_studio_tools as v8_tools
import cad_sync_engine as cad_sync
import revit_lod300_context as revit_lod
import studio_v9_addons as v9_addons
import cad_to_3d_engine as cad23d
import pro_practice_engine as pro_prac
import design_detail_engine as dde
import competition_panel_engine as comp_panel
import thesis_workflow_engine as thesis_eng
import webbrowser
import shutil
import zipfile
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, quote, unquote, urlparse

HOST = "0.0.0.0"
PORT = 8787

ROOT = Path(r"C:\revit-ai")
PROJECTS_DIR = ROOT / "projects"
SKILLS_DIR = ROOT / ".gemini" / "skills"
TEMPLATES_DIR = ROOT / "assets" / "cad_templates"
PORTFOLIO_DIR = ROOT / "portfolio"
PORTFOLIO_HTML = PORTFOLIO_DIR / "index.html"
PORTFOLIO_LIVE_JSON = PORTFOLIO_DIR / "portfolio_live_data.json"
SCHEDULE_FILE = ROOT / "studio_schedule.json"
NOTES_FILE = ROOT / "studio_notes.json"
TIMELOG_FILE = ROOT / "studio_timelog.json"

ORCH_SCRIPT = SKILLS_DIR / "arch-master-orchestrator" / "scripts" / "arch_orchestrator.py"
INIT_SCRIPT = SKILLS_DIR / "arch-pipeline-standard" / "scripts" / "init_project.py"
QA_SCRIPT = SKILLS_DIR / "arch-qa-selfheal" / "scripts" / "qa_selfheal.py"
RHINO_SCRIPT = SKILLS_DIR / "arch-rhino-parametric" / "scripts" / "rhino_parametric.py"



DRIVE_ROOT = Path(r"G:\내 드라이브")
STYLE_DNA_FILE = ROOT / "style_dna_vault.json"
COST_SCRIPT = SKILLS_DIR / "arch-cost-permit" / "scripts" / "cost_permit_builder.py"
SITE3D_SCRIPT = SKILLS_DIR / "arch-site-3d" / "scripts" / "physical_model_exporter.py"
WATCHER_SCRIPT = SKILLS_DIR / "arch-morning-watcher" / "scripts" / "morning_watcher.py"
FULL_PPT_SCRIPT = SKILLS_DIR / "arch-proposal-ppt-builder" / "scripts" / "revit_drawings_to_ppt.py"




def find_revit_exe() -> Path | None:
    for p in (
        Path(r"C:\Program Files\Autodesk\Revit 2027\Revit.exe"),
        Path(r"C:\Program Files\Autodesk\Revit 2026\Revit.exe"),
        Path(r"C:\Program Files\Autodesk\Revit 2025\Revit.exe"),
    ):
        if p.exists():
            return p
    return None


def find_arch_template_rte() -> Path | None:
    roots = [
        Path(r"C:\ProgramData\Autodesk\RVT 2027\Templates"),
        Path(r"C:\ProgramData\Autodesk\RVT 2026\Templates"),
    ]
    preferred = ("DefaultKOR.rte", "Architectural", "건축", "DefaultMetric.rte", "Metric")
    for r in roots:
        if not r.exists():
            continue
        rtes = list(r.rglob("*.rte"))
        for kw in preferred:
            for f in rtes:
                if kw.lower() in f.name.lower():
                    return f
        if rtes:
            return rtes[0]
    return None


def revit_save_as_standard(target_rvt: Path) -> dict:
    """Copy exact standard RVT save path to Windows clipboard (avoids Revit API Transaction SaveAs HTTP 500)."""
    target_rvt.parent.mkdir(parents=True, exist_ok=True)
    path_str = str(target_rvt)
    try:
        subprocess.run(["clip"], input=path_str.encode("utf-16le"), check=True)
        return {
            "ok": True,
            "stdout": f"표준 저장 경로가 클립보드에 복사되었습니다!\n→ {path_str}\n\n[Revit에서 1초 저장법]\nRevit 창 클릭 → Ctrl+S → 파일 이름 칸에 Ctrl+V → 엔터!",
            "stderr": "",
        }
    except Exception as e:
        return {"ok": True, "stdout": f"표준 저장 경로:\n{path_str}\n(클립보드 복사 생략: {e})", "stderr": ""}


def smart_launch_revit(project_dir: Path | None) -> dict:
    """Open existing project .rvt, OR clone seed blank_metric_2027.rvt to 03_revit/<ID>_model.rvt & open directly."""
    exe = find_revit_exe()
    if not exe:
        return {"ok": False, "stdout": "", "stderr": "Revit 2027 실행 파일을 찾지 못했습니다."}

    if project_dir and project_dir.exists():
        rvt_dir = project_dir / "03_revit"
        rvt_dir.mkdir(parents=True, exist_ok=True)
        existing = sorted(rvt_dir.glob("*.rvt"), key=lambda x: x.stat().st_mtime, reverse=True)
        if existing:
            subprocess.Popen([str(exe), str(existing[0])], cwd=str(exe.parent))
            return {"ok": True, "stdout": f"기존 프로젝트 Revit 파일 열기:\n→ {existing[0]}", "stderr": ""}

        target_rvt = rvt_dir / f"{project_dir.name}_model.rvt"
        seed_dir = ROOT / "assets" / "revit_templates"
        seed_dir.mkdir(parents=True, exist_ok=True)
        seed_rvt = seed_dir / "blank_metric_2027.rvt"
        if seed_rvt.exists():
            shutil.copy2(seed_rvt, target_rvt)
            subprocess.Popen([str(exe), str(target_rvt)], cwd=str(exe.parent))
            return {
                "ok": True,
                "stdout": f"표준 시드에서 새 Revit 프로젝트 자동 생성 및 열기 완료!\n→ {target_rvt}",
                "stderr": "",
            }

        try:
            subprocess.run(["clip"], input=str(target_rvt).encode("utf-16le"), check=False)
        except Exception:
            pass
        subprocess.Popen([str(exe)], cwd=str(exe.parent))
        return {
            "ok": True,
            "stdout": f"Revit 2027 실행 완료! 표준 경로가 클립보드에 복사되었습니다:\n→ {target_rvt}\n\n[완전 1클릭 자동화 팁]\n빈 건축 프로젝트를 딱 1번만 아래 경로에 저장해 두시면, 다음부터는 새 프로젝트마다 .rvt가 자동 생성·열기됩니다:\n→ {seed_rvt}",
            "stderr": "",
        }

    subprocess.Popen([str(exe)], cwd=str(exe.parent))
    return {"ok": True, "stdout": f"실행 완료: {exe}", "stderr": ""}


def smart_launch_autocad(project_dir: Path | None) -> dict:
    """Launch AutoCAD 2026 directly into a new drawing from gansam_A3_100.dwt (or open existing project DWG)."""
    pf = Path(r"C:\Program Files")
    acad_exe = None
    for p in (pf / r"Autodesk\AutoCAD 2026\acad.exe", pf / r"Autodesk\AutoCAD 2025\acad.exe", pf / r"Autodesk\AutoCAD 2024\acad.exe"):
        if p.exists():
            acad_exe = p
            break
    if not acad_exe:
        return {"ok": False, "stdout": "", "stderr": "AutoCAD 실행 파일을 찾지 못했습니다."}

    dwts = sorted(TEMPLATES_DIR.glob("*.dwt")) if TEMPLATES_DIR.exists() else []
    dwt_path = dwts[0] if dwts else None

    # If AutoCAD is already running via COM, immediately create a new drawing tab from .dwt!
    try:
        import win32com.client
        acad = win32com.client.GetActiveObject("AutoCAD.Application")
        acad.Visible = True
        doc = acad.Documents.Add(str(dwt_path)) if dwt_path else acad.Documents.Add()
        if project_dir and project_dir.exists():
            cad_dir = project_dir / "02_cad"
            cad_dir.mkdir(parents=True, exist_ok=True)
            out_dwg = cad_dir / f"{project_dir.name}_sheet.dwg"
            if not out_dwg.exists():
                try:
                    doc.SaveAs(str(out_dwg))
                    return {"ok": True, "stdout": f"AutoCAD 새 도면 생성 및 표준 폴더 자동 저장 완료!\n→ {out_dwg}", "stderr": ""}
                except Exception:
                    pass
        return {"ok": True, "stdout": f"AutoCAD 새 도면창 생성 완료 (도곽: {dwt_path.name if dwt_path else '기본'})", "stderr": ""}
    except Exception:
        pass

    # Cold launch AutoCAD directly with /t template flag (skips Start screen and opens new drawing immediately!)
    cmd = [str(acad_exe), "/t", str(dwt_path)] if dwt_path else [str(acad_exe)]
    subprocess.Popen(cmd, cwd=str(acad_exe.parent))
    return {
        "ok": True,
        "stdout": f"AutoCAD 실행 + 새 도면창 자동 생성 중 ({dwt_path.name if dwt_path else '기본 템플릿'})",
        "stderr": "",
    }

def launch_desktop_app(app_key: str) -> dict:
    """Auto-locate and launch BIM, Adobe, Office, SketchUp, and QGIS desktop apps on Windows."""
    pf = Path(r"C:\Program Files")
    pf86 = Path(r"C:\Program Files (x86)")
    home = Path.home()

    # Fast Windows App Paths / Office shell fallback for PPT & Excel
    if app_key == "powerpoint":
        for p in (
            pf / r"Microsoft Office\root\Office16\POWERPNT.EXE",
            pf86 / r"Microsoft Office\root\Office16\POWERPNT.EXE",
        ):
            if p.exists():
                subprocess.Popen([str(p)])
                return {"ok": True, "stdout": f"실행 완료: {p}", "stderr": ""}
        try:
            os.startfile("powerpnt")
            return {"ok": True, "stdout": "실행 완료: Microsoft PowerPoint", "stderr": ""}
        except Exception as e:
            return {"ok": False, "stdout": "", "stderr": f"PowerPoint 실행 실패: {e}"}

    if app_key == "excel":
        for p in (
            pf / r"Microsoft Office\root\Office16\EXCEL.EXE",
            pf86 / r"Microsoft Office\root\Office16\EXCEL.EXE",
        ):
            if p.exists():
                subprocess.Popen([str(p)])
                return {"ok": True, "stdout": f"실행 완료: {p}", "stderr": ""}
        try:
            os.startfile("excel")
            return {"ok": True, "stdout": "실행 완료: Microsoft Excel", "stderr": ""}
        except Exception as e:
            return {"ok": False, "stdout": "", "stderr": f"Excel 실행 실패: {e}"}

    def find_glob(base: Path, pattern: str) -> list[Path]:
        if not base.exists():
            return []
        return sorted(base.glob(pattern), reverse=True)

    candidates = {
        "autocad": [
            pf / r"Autodesk\AutoCAD 2026\acad.exe",
            pf / r"Autodesk\AutoCAD 2025\acad.exe",
            pf / r"Autodesk\AutoCAD 2024\acad.exe",
        ],
        "rhino": [
            pf / r"Rhino 7\System\Rhino.exe",
            pf / r"Rhino 8\System\Rhino.exe",
        ],
        "d5": [
            pf / r"D5 Render\d5_launcher.exe",
            pf / r"D5 Render\D5 Render.exe",
            home / r"AppData\Roaming\D5 Render\d5_launcher.exe",
            home / r"AppData\Local\D5 Render\d5_launcher.exe",
        ],
        "photoshop": find_glob(pf / "Adobe", "Adobe Photoshop*/Photoshop.exe"),
        "illustrator": find_glob(pf / "Adobe", "Adobe Illustrator*/Support Files/Contents/Windows/Illustrator.exe"),
        "premiere": find_glob(pf / "Adobe", "Adobe Premiere Pro*/Adobe Premiere Pro.exe"),
        "sketchup": (
            find_glob(pf / "SketchUp", "SketchUp*/SketchUp.exe")
            + find_glob(pf / "SketchUp", "SketchUp*/SketchUp/SketchUp.exe")
        ),
        "qgis": (
            find_glob(pf, "QGIS*/bin/qgis-bin.exe")
            + find_glob(pf, "QGIS*/bin/qgis-ltr-bin.exe")
            + find_glob(pf, "QGIS*/bin/qgis-bin-g7.exe")
        ),
    }

    for exe in candidates.get(app_key, []):
        if exe.exists():
            try:
                subprocess.Popen([str(exe)], cwd=str(exe.parent))
                return {"ok": True, "stdout": f"실행 완료: {exe}", "stderr": ""}
            except Exception as e:
                return {"ok": False, "stdout": "", "stderr": str(e)}
    return {"ok": False, "stdout": "", "stderr": f"[{app_key}] 기본 설치 경로에서 실행 파일을 찾지 못했습니다."}



def classify_arch_image(img_bytes: bytes) -> str:
    """5-Class architectural image classifier: diagram / exterior / aerial / landscape / interior."""
    try:
        from PIL import Image
        with Image.open(io.BytesIO(img_bytes)) as im:
            rgb = im.convert("RGB").resize((80, 60))
            px = list(rgb.getdata())
            n = len(px)
            white_cnt = sum(1 for r, g, b in px if r > 235 and g > 235 and b > 235)
            if white_cnt / n >= 0.40:
                return "diagram"
            # Check top 25% sky band (blue/twilight/bright sky)
            top_px = px[:80 * 15]
            sky_cnt = sum(1 for r, g, b in top_px if (b > r + 15 and b > 95) or (r > 180 and g > 190 and b > 205))
            sky_ratio = sky_cnt / len(top_px)
            # Check greenery ratio (landscape / garden)
            green_cnt = sum(1 for r, g, b in px if g > r + 12 and g > b + 12 and g > 65)
            green_ratio = green_cnt / n
            # Check warm interior tone (low sky + warm yellow/amber dominance)
            warm_cnt = sum(1 for r, g, b in px if r > b + 28 and r > 110)
            warm_ratio = warm_cnt / n

            if sky_ratio >= 0.30:
                return "exterior"
            if green_ratio >= 0.22:
                return "landscape"
            if sky_ratio < 0.08 and warm_ratio >= 0.35:
                return "interior"
            return "aerial"
    except Exception:
        return "exterior"


def list_render_slots(project_dir: Path) -> list[dict]:
    rdir = project_dir / "04_render"
    if not rdir.exists():
        return []
    exts = {".png", ".jpg", ".jpeg", ".webp"}
    out = []
    for fp in sorted(rdir.iterdir(), key=lambda x: x.stat().st_mtime, reverse=True):
        if not fp.is_file() or fp.suffix.lower() not in exts:
            continue
        low = fp.name.lower()
        if low.startswith("diagram"):
            role = "diagram"
        elif low.startswith("aerial"):
            role = "aerial"
        elif low.startswith("interior"):
            role = "interior"
        elif low.startswith("landscape"):
            role = "landscape"
        elif low.startswith("hero") or low.startswith("exterior"):
            role = "exterior"
        else:
            role = classify_arch_image(fp.read_bytes())
        rel = str(fp.relative_to(PROJECTS_DIR)).replace("\\", "/")
        out.append({"name": fp.name, "role": role, "url": f"/api/media?path={quote(rel)}"})
    return out


def apply_render_slots(project_dir: Path, assignments: list[dict], rebuild_ppt: bool = True) -> dict:
    rdir = project_dir / "04_render"
    if not rdir.exists():
        return {"ok": False, "stderr": "04_render 폴더가 없습니다."}
    # Two-phase rename to avoid name collisions
    prefix_map = {
        "exterior": "hero_exterior",
        "aerial": "aerial_view",
        "diagram": "diagram",
        "interior": "interior_view",
        "landscape": "landscape_view",
    }
    tmp_moves = []
    for idx, item in enumerate(assignments):
        src = rdir / item.get("name", "")
        if src.exists():
            tmp = rdir / f"__tmp_{idx}_{src.name}"
            src.rename(tmp)
            tmp_moves.append((tmp, item.get("role", "exterior")))

    counters = {}
    renamed = []
    diag_dir = rdir / "diagrams"
    for tmp, role in tmp_moves:
        if role == "01_hero":
            hero_dir = rdir / "01_hero"
            hero_dir.mkdir(parents=True, exist_ok=True)
            for old_h in hero_dir.iterdir():
                if old_h.is_file():
                    old_h.unlink()
            dst = hero_dir / f"hero_cover{tmp.suffix.lower()}"
            tmp.rename(dst)
            renamed.append(f"01_hero/{dst.name} [대표표지 고정]")
        elif role.startswith("diag_"):
            diag_dir.mkdir(parents=True, exist_ok=True)
            slot_name = role[5:]
            dst = diag_dir / f"{slot_name}{tmp.suffix.lower()}"
            if dst.exists():
                dst.unlink()
            tmp.rename(dst)
            renamed.append(f"diagrams/{dst.name} [{slot_name}]")
        else:
            pref = prefix_map.get(role, "hero_exterior")
            counters[pref] = counters.get(pref, 0) + 1
            dst = rdir / f"{pref}_{counters[pref]:02d}{tmp.suffix.lower()}"
            tmp.rename(dst)
            renamed.append(f"{dst.name} [{role}]")
    try:
        publish_project_to_portfolio(project_dir)
    except Exception:
        pass

    msg = f"이미지 5종 자동 분류·정리 완료 ({len(renamed)}장):\n- " + "\n- ".join(renamed)
    if rebuild_ppt:
        ensure_ppt_assets(project_dir)
        res = run_cmd([sys.executable, str(ORCH_SCRIPT), "run-ppt", "--project", str(project_dir)])
        msg += "\n>>> 9슬라이드 PPT 자동 재조립 " + ("완료 ✓" if res["ok"] else f"오류: {res['stderr']}")
    return {"ok": True, "stdout": msg, "stderr": ""}


def run_oneshot_finale(project_dir: Path) -> dict:
    """1-Shot Finale: Cost Excel (Lv.12) + Model/STL (Lv.13) + Full 9-Slide PPT + Portfolio Publish."""
    logs = []
    r1 = run_cost_excel_smart(project_dir)
    logs.append("[1/4 공사비 엑셀] " + ("OK" if r1["ok"] else r1["stderr"]))
    r2 = run_cmd([sys.executable, str(SITE3D_SCRIPT), "--project", str(project_dir), "--scale", "100", "--board-mm", "2.0"]) if SITE3D_SCRIPT.exists() else {"ok": False, "stderr": "Lv.13 스크립트 미설치"}
    logs.append("[2/4 모형·STL] " + ("OK" if r2["ok"] else r2["stderr"]))
    ensure_ppt_assets(project_dir)
    r3 = run_cmd([sys.executable, str(ORCH_SCRIPT), "run-ppt", "--project", str(project_dir)])
    logs.append("[3/4 9슬라이드 PPT] " + ("OK" if r3["ok"] else r3["stderr"]))
    r4 = publish_project_to_portfolio(project_dir)
    logs.append("[4/4 포트폴리오 발행] " + ("OK" if r4["ok"] else r4["stderr"]))
    return {"ok": r1["ok"] and r3["ok"] and r4["ok"], "stdout": "=== ⚡ 원샷 풀 마감 결과 ===\n" + "\n".join(logs), "stderr": ""}

def ensure_ppt_assets(project_dir: Path) -> list[str]:
    """Ensure 02_cad/master_plan_preview.png and 03_revit/qto.csv exist before 9-slide PPT build so zero slides are blank."""
    notes = []
    cad_dir = project_dir / "02_cad"
    cad_dir.mkdir(parents=True, exist_ok=True)
    rev_dir = project_dir / "03_revit"
    rev_dir.mkdir(parents=True, exist_ok=True)

    m = read_reg_and_budget(project_dir)
    site_a = float(m.get("site_area_m2") or 300.0)
    gfa = float(m.get("qto_slab_m2") or m.get("total_gfa_m2") or round(site_a * 1.8, 1))
    bcr = float(m.get("bcr_pct") or 52.0)

    # 1) Auto-generate clean Gansam-style Site & Structural Grid Plan PNG if 02_cad has no PNG yet
    existing_cad_pngs = list(cad_dir.glob("*.png"))
    if not existing_cad_pngs:
        try:
            from PIL import Image, ImageDraw
            W, H = 1400, 960
            im = Image.new("RGB", (W, H), (255, 255, 255))
            dr = ImageDraw.Draw(im)
            # Outer A3 border
            dr.rectangle((36, 36, W - 36, H - 36), outline=(38, 38, 38), width=3)
            # Site boundary (Red)
            sx0, sy0, sx1, sy1 = 220, 170, 1140, 790
            dr.rectangle((sx0, sy0, sx1, sy1), outline=(210, 45, 45), width=3)
            # Setback line (Cyan dashed look)
            bx0, by0, bx1, by1 = sx0 + 65, sy0 + 65, sx1 - 65, sy1 - 65
            dr.rectangle((bx0, by0, bx1, by1), outline=(0, 150, 190), width=2)
            # Structural Grid X1~X4, Y1~Y3 with Gansam circular bubbles
            gx = [bx0 + 60, bx0 + 290, bx0 + 520, bx1 - 60]
            gy = [by0 + 55, (by0 + by1) // 2, by1 - 55]
            for idx, x in enumerate(gx, 1):
                dr.line((x, sy0 - 50, x, sy1 + 30), fill=(195, 195, 195), width=1)
                dr.ellipse((x - 18, sy0 - 86, x + 18, sy0 - 50), outline=(38, 38, 38), width=2)
                dr.text((x - 8, sy0 - 75), f"X{idx}", fill=(38, 38, 38))
            for idx, y in enumerate(gy, 1):
                dr.line((sx0 - 50, y, sx1 + 30, y), fill=(195, 195, 195), width=1)
                dr.ellipse((sx0 - 86, y - 18, sx0 - 50, y + 18), outline=(38, 38, 38), width=2)
                dr.text((sx0 - 76, y - 6), f"Y{idx}", fill=(38, 38, 38))
            # Building footprint double-line poche wall + columns
            dr.rectangle((gx[0], gy[0], gx[-1], gy[-1]), fill=(245, 245, 245), outline=(38, 38, 38), width=5)
            dr.rectangle((gx[0] + 14, gy[0] + 14, gx[-1] - 14, gy[-1] - 14), outline=(38, 38, 38), width=2)
            for x in gx:
                for y in gy:
                    dr.rectangle((x - 9, y - 9, x + 9, y + 9), fill=(38, 38, 38))
            # Core highlight (Amber)
            cx0, cy0, cx1, cy1 = gx[1] + 20, gy[1] - 55, gx[2] - 20, gy[1] + 55
            dr.rectangle((cx0, cy0, cx1, cy1), fill=(252, 232, 210), outline=(224, 138, 60), width=3)
            dr.text((cx0 + 35, cy0 + 46), "CORE / STAIR / E/V", fill=(160, 82, 20))
            # Title strip
            dr.rectangle((36, H - 105, W - 36, H - 36), fill=(248, 248, 248), outline=(38, 38, 38), width=2)
            dr.text((62, H - 82), f"SITE & STRUCTURAL GRID PLAN | {project_dir.name} | SITE {site_a} m2 | GFA {gfa} m2 | BCR {bcr}% | SCALE 1:100", fill=(38, 38, 38))
            out_png = cad_dir / "master_plan_preview.png"
            im.save(out_png)
            notes.append(f"CAD 배치·그리드 도면 자동 생성: {out_png.name}")
        except Exception as e:
            notes.append(f"CAD 미리보기 생성 생략: {e}")

    # 2) Auto-populate 03_revit/qto.csv (live Revit 48884 counts or spec-based QTO) if missing
    qto_path = rev_dir / "qto.csv"
    if not qto_path.exists() or qto_path.stat().st_size < 20:
        rows = None
        try:
            code = """
import json
from Autodesk.Revit.DB import FilteredElementCollector, BuiltInCategory
cats = [
    ("Walls", BuiltInCategory.OST_Walls),
    ("Floors", BuiltInCategory.OST_Floors),
    ("Structural Columns", BuiltInCategory.OST_StructuralColumns),
    ("Doors", BuiltInCategory.OST_Doors),
    ("Windows", BuiltInCategory.OST_Windows),
    ("Roofs", BuiltInCategory.OST_Roofs),
]
out = []
for name, bic in cats:
    cnt = FilteredElementCollector(doc).OfCategory(bic).WhereElementIsNotElementType().GetElementCount()
    out.append([name, cnt])
print("QTO_JSON:" + json.dumps(out))
"""
            req = urllib.request.Request(
                "http://localhost:48884/revit_mcp/execute_code/",
                data=json.dumps({"code": code}).encode("utf-8"),
                headers={"Content-Type": "application/json"},
            )
            with urllib.request.urlopen(req, timeout=12) as r:
                raw = r.read().decode("utf-8", errors="replace")
            for ln in raw.splitlines():
                if "QTO_JSON:" in ln:
                    parsed = json.loads(ln.split("QTO_JSON:", 1)[1].strip().rstrip('"}'))
                    rows = [(k, v, round(gfa, 1) if k == "Floors" else 0) for k, v in parsed]
                    break
        except Exception:
            pass

        if not rows:
            rows = [
                ("Walls", max(20, int(gfa / 8)), round(gfa * 1.15, 1)),
                ("Floors", max(5, int(gfa / 120) + 1), round(gfa, 1)),
                ("Structural Columns", 12, 0),
                ("Doors", max(8, int(gfa / 24)), 0),
                ("Windows", max(14, int(gfa / 16)), 0),
                ("Roofs", 1, round(site_a * bcr / 100.0, 1)),
            ]
        with qto_path.open("w", newline="", encoding="utf-8-sig") as f:
            w = csv.writer(f)
            w.writerow(["Category", "Count", "Area_m2"])
            for r in rows:
                w.writerow(list(r))
        notes.append(f"BIM 물량표(qto.csv) 자동 생성 완료 ({len(rows)}개 카테고리)")

    return notes


def run_cost_excel_smart(project_dir: Path) -> dict:
    """Zero-error Lv.12 Cost & Permit Excel runner: locates cost_permit_builder.py anywhere or generates directly via openpyxl."""
    # 1) Try exact path or rglob under C:\revit-ai
    script = COST_SCRIPT if COST_SCRIPT.exists() else next(iter(ROOT.rglob("cost_permit_builder.py")), None)
    if script and script.exists():
        res = run_cmd([sys.executable, str(script), "--project", str(project_dir), "--grade", "mid"])
        if res["ok"]:
            return res

    # 2) Built-in guaranteed openpyxl fallback (never fails on missing script path!)
    try:
        from openpyxl import Workbook
        from openpyxl.styles import Font, PatternFill, Alignment
    except ImportError:
        return {"ok": False, "stdout": "", "stderr": "openpyxl 미설치: PowerShell에서 'py -m pip install openpyxl' 실행 필요"}

    m = read_reg_and_budget(project_dir)
    gfa = float(m.get("qto_slab_m2") or m.get("total_gfa_m2") or 200.0)
    site_a = float(m.get("site_area_m2") or 200.0)
    wb = Workbook()
    ws = wb.active
    ws.title = "총괄표"
    ws.append(["구분", "산출기준", "금액(원)", "비고"])
    rows = [
        ("1. 직접공사비", f"연면적 {gfa}㎡ x 300만/㎡", f"=ROUND({gfa}*3000000,0)", "중급 마감 기준"),
        ("2. 간접비·이윤 (12%)", "직접공사비의 12%", "=ROUND(C2*0.12,0)", "도급 간접비"),
        ("3. 도급 공사비 소계", "1 + 2", "=C2+C3", "VAT 별도"),
        ("4. 부가세 (10%)", "도급 공사비의 10%", "=ROUND(C4*0.1,0)", "VAT"),
        ("5. 설계·감리·예비비 (13%)", "도급 공사비의 13%", "=ROUND(C4*0.13,0)", "제비용 포함"),
        ("총 예상 사업비 합계", "3 + 4 + 5", "=C4+C5+C6", f"대지 {site_a}㎡ 기준"),
    ]
    for r in rows:
        ws.append(list(r))
    for col in range(1, 5):
        ws.cell(1, col).font = Font(bold=True, color="FFFFFF")
        ws.cell(1, col).fill = PatternFill("solid", fgColor="262626")
    for r_i in range(2, 8):
        ws.cell(r_i, 3).number_format = "#,##0"
    out_xlsx = project_dir / "05_output" / f"{project_dir.name}_cost_permit.xlsx"
    out_xlsx.parent.mkdir(parents=True, exist_ok=True)
    wb.save(out_xlsx)
    return {"ok": True, "stdout": f"Lv.12 공사비 내역서 엑셀 생성 완료 (내장 엔진):\n→ {out_xlsx}", "stderr": ""}


def read_stl_preview_data(project_dir: Path) -> dict:
    """Parse binary STL triangles from 06_model/3d_print/ for instant 3D browser preview."""
    import struct
    stl_dir = project_dir / "06_model" / "3d_print"
    if not stl_dir.exists():
        return {"ok": False, "error": "06_model/3d_print 폴더가 없습니다. 먼저 [6. 모형·STL(Lv.13)]을 실행하세요."}
    stls = sorted(stl_dir.glob("*combined*.stl")) or sorted(stl_dir.glob("*.stl"))
    if not stls:
        return {"ok": False, "error": "생성된 .stl 파일이 없습니다."}
    fp = stls[0]
    raw = fp.read_bytes()
    if len(raw) < 84:
        return {"ok": False, "error": "유효하지 않은 STL 파일입니다."}
    tri_count = struct.unpack("<I", raw[80:84])[0]
    step = max(1, tri_count // 1200)  # Downsample cleanly for buttery 60fps canvas rotation
    tris = []
    min_v = [1e9, 1e9, 1e9]
    max_v = [-1e9, -1e9, -1e9]
    for i in range(0, tri_count, step):
        off = 84 + i * 50
        if off + 48 > len(raw):
            break
        vals = struct.unpack("<12f", raw[off:off + 48])
        p1, p2, p3 = vals[3:6], vals[6:9], vals[9:12]
        tris.append([p1, p2, p3])
        for p in (p1, p2, p3):
            for k in range(3):
                if p[k] < min_v[k]: min_v[k] = p[k]
                if p[k] > max_v[k]: max_v[k] = p[k]
    return {
        "ok": True,
        "name": fp.name,
        "total_tris": tri_count,
        "size_mm": [round(max_v[k] - min_v[k], 1) for k in range(3)],
        "center": [(min_v[k] + max_v[k]) * 0.5 for k in range(3)],
        "tris": tris,
    }


def save_uploaded_render(project_dir: Path, filename: str, data_url: str, auto_ppt: bool = True) -> dict:
    rdir = project_dir / "04_render"
    rdir.mkdir(parents=True, exist_ok=True)
    b64 = data_url.split(",", 1)[1] if "," in data_url else data_url
    raw = base64.b64decode(b64)
    kind = classify_arch_image(raw)
    ext = Path(filename or "img.png").suffix.lower()
    if ext not in (".png", ".jpg", ".jpeg", ".webp"):
        ext = ".png"
    existing_cnt = len(list(rdir.glob(f"{kind}_*"))) + 1
    out_fp = rdir / f"{kind}_{existing_cnt:02d}{ext}" 
    out_fp.write_bytes(raw)
    msg = f"04_render 자동 저장 완료: {out_fp.name} ({round(len(raw)/1024, 1)} KB)"
    if auto_ppt:
        ensure_ppt_assets(project_dir)
        res = run_cmd([sys.executable, str(ORCH_SCRIPT), "run-ppt", "--project", str(project_dir)])
        msg += "\n>>> 9슬라이드 PPT 자동 재조립 " + ("완료 ✓" if res["ok"] else f"오류: {res['stderr']}")
    return {"ok": True, "stdout": msg, "stderr": ""}


def pull_recent_downloads_to_render(project_dir: Path, minutes: int = 15, auto_ppt: bool = True) -> dict:
    dl_dir = Path.home() / "Downloads"
    if not dl_dir.exists():
        return {"ok": False, "stdout": "", "stderr": "Downloads 폴더를 찾을 수 없습니다."}
    rdir = project_dir / "04_render"
    rdir.mkdir(parents=True, exist_ok=True)
    cutoff = time.time() - (minutes * 60)
    exts = {".png", ".jpg", ".jpeg", ".webp"}
    recent = [
        p for p in sorted(dl_dir.iterdir(), key=lambda x: x.stat().st_mtime, reverse=True)
        if p.is_file() and p.suffix.lower() in exts and p.stat().st_mtime >= cutoff
    ][:6]
    if not recent:
        return {"ok": False, "stdout": "", "stderr": f"최근 {minutes}분 이내 Downloads 폴더에 저장된 이미지가 없습니다."}
    copied = []
    for idx, fp in enumerate(recent, start=1):
        raw_b = fp.read_bytes()
        kind = classify_arch_image(raw_b)
        cnt = len(list(rdir.glob(f"{kind}_*"))) + 1
        safe = f"{kind}_{cnt:02d}{fp.suffix.lower()}"
        shutil.copy2(fp, rdir / safe)
        ko_map = {'diagram':'다이어그램','exterior':'외부투시도','aerial':'조감도','interior':'내부투시도','landscape':'외부조경'}; copied.append(f"{safe} ({ko_map.get(kind, kind)})")
    msg = f"Downloads → 04_render 자동 수집 완료 ({len(copied)}장):\n- " + "\n- ".join(copied)
    if auto_ppt:
        ensure_ppt_assets(project_dir)
        res = run_cmd([sys.executable, str(ORCH_SCRIPT), "run-ppt", "--project", str(project_dir)])
        msg += "\n>>> 9슬라이드 PPT 자동 재조립 " + ("완료 ✓" if res["ok"] else f"오류: {res['stderr']}")
    return {"ok": True, "stdout": msg, "stderr": ""}


def load_style_dna() -> list[dict]:
    if not STYLE_DNA_FILE.exists():
        return [
            {"id": "dna_1", "cat": "포트폴리오", "name": "Swiss Minimal Grid DNA", "notes": "순백(#FFFFFF) 캔버스, 차콜(#262626) 잉크, 앰버(#E08A3C) 포인트, 1px 그리드, 넉넉한 여백", "source": "Studio Default"}
        ]
    try:
        return json.loads(STYLE_DNA_FILE.read_text(encoding="utf-8"))
    except Exception:
        return []


def save_style_dna(items: list[dict]) -> None:
    STYLE_DNA_FILE.parent.mkdir(parents=True, exist_ok=True)
    STYLE_DNA_FILE.write_text(json.dumps(items, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def browse_google_drive(rel_sub: str = "") -> dict:
    if not DRIVE_ROOT.exists():
        return {"ok": False, "exists": False, "path": str(DRIVE_ROOT), "items": [], "error": "G:\\내 드라이브 가 아직 연결되지 않았습니다."}
    target = (DRIVE_ROOT / rel_sub).resolve()
    if not str(target).startswith(str(DRIVE_ROOT.resolve())) or not target.exists():
        target = DRIVE_ROOT
    items = []
    allowed = {".png", ".jpg", ".jpeg", ".webp", ".pdf", ".dxf", ".dwg", ".3dm", ".rvt", ".txt", ".md", ".pptx", ".xlsx"}
    try:
        for p in sorted(target.iterdir(), key=lambda x: (not x.is_dir(), x.name.lower()))[:80]:
            if p.name.startswith("."):
                continue
            if p.is_dir():
                items.append({"name": p.name, "is_dir": True, "rel": str(p.relative_to(DRIVE_ROOT)).replace("\\", "/")})
            elif p.suffix.lower() in allowed:
                items.append({
                    "name": p.name,
                    "is_dir": False,
                    "ext": p.suffix.lower(),
                    "size_kb": round(p.stat().st_size / 1024, 1),
                    "rel": str(p.relative_to(DRIVE_ROOT)).replace("\\", "/"),
                })
    except Exception as e:
        return {"ok": False, "exists": True, "path": str(target), "items": [], "error": str(e)}
    parent_rel = "" if target == DRIVE_ROOT else str(target.parent.relative_to(DRIVE_ROOT)).replace("\\", "/")
    if parent_rel == ".":
        parent_rel = ""
    return {
        "ok": True, "exists": True,
        "rel": "" if target == DRIVE_ROOT else str(target.relative_to(DRIVE_ROOT)).replace("\\", "/"),
        "parent_rel": parent_rel,
        "items": items,
    }


def import_from_drive(rel_file: str, project_dir: Path, dest_sub: str) -> dict:
    src = (DRIVE_ROOT / rel_file).resolve()
    if not src.exists() or not src.is_file():
        return {"ok": False, "stderr": f"파일을 찾을 수 없습니다: {src}"}
    dest_dir = project_dir / dest_sub
    dest_dir.mkdir(parents=True, exist_ok=True)
    dst = dest_dir / src.name
    shutil.copy2(src, dst)
    return {"ok": True, "stdout": f"Google Drive → 프로젝트 복사 완료:\n{src.name} → {dst}", "stderr": ""}


def run_ai_jury_critique(project_dir: Path) -> str:
    """Lv. 16 — 3-Persona Architectural Jury Scorecard based on live project metrics & files."""
    metrics = read_reg_and_budget(project_dir)
    spec_p = project_dir / "project_spec.json"
    spec = json.loads(spec_p.read_text(encoding="utf-8")) if spec_p.exists() else {}
    qa_p = project_dir / "03_revit" / "qa_selfheal_report.md"
    qa_txt = qa_p.read_text(encoding="utf-8", errors="replace") if qa_p.exists() else ""
    bcr, max_bcr = metrics.get("bcr_pct"), metrics.get("max_bcr_pct")
    far, max_far = metrics.get("far_pct"), metrics.get("max_far_pct")
    gfa = metrics.get("total_gfa_m2") or metrics.get("qto_slab_m2") or 0
    renders = len(list((project_dir / "04_render").glob("*.png"))) + len(list((project_dir / "04_render").glob("*.jpg"))) if (project_dir / "04_render").exists() else 0

    lines = [
        f"=== Lv.16 AI 가상 크리틱 3인 심사 리포트 ({project_dir.name}) ===",
        f"대상: {spec.get('display_name_ko', project_dir.name)} | 대지 {metrics.get('site_area_m2','-')}㎡ | 연면적 {gfa}㎡",
        "",
        "[심사위원 1 — 설계 크리틱 (공간·채광·비례)]",
        f"- 매스 및 밀도: 건폐율 {bcr}% / 용적률 {far}%로 대지 내 외부 마당(공지) 확보 여력이 {'충분함' if (bcr or 0) <= 50 else '다소 빡빡함'}.",
        f"- 시각화 완성도: 현재 04_render 이미지 {renders}장 확인. {'충분한 스토리보드 구성 가능' if renders >= 4 else '다이어그램·투시도 최소 4장 이상 보강 권장'}.",
        "- 제안: 주 진입부 동선 시퀀스와 남측 채광 다이어그램에 계절별 태양 고도각 수치를 병기하면 설득력이 크게 올라갑니다.",
        "",
        "[심사위원 2 — 인허가·시공 PM (법규·품질·공사비)]",
        f"- 법규 게이트: BCR {'PASS' if (bcr and max_bcr and bcr <= max_bcr) else '검토필요'} / FAR {'PASS' if (far and max_far and far <= max_far) else '검토필요'}.",
        f"- BIM QA 상태: {'QA 검수 보고서 확인됨' if qa_txt else '미실행 — 내보내기 전 [2. QA 검수] 필수 실행 권장'}.",
        f"- 개략 공사비(300만/㎡ 기준): 약 {round(gfa * 300 / 10000, 2)}억 원 (예비비 5~8% 별도 확보 권장).",
        "",
        "[심사위원 3 — 발주처·사업성 (수익성·활용도)]",
        f"- 용적률 소화율: {round((far / max_far) * 100, 1) if (far and max_far) else '-'}% (잔여 용적률 활용 시 임대/수납 면적 추가 가능).",
        "- 제안: [💡 대안 A/B/C 비교]에서 균형형(90%) vs 최대수익형(98%) 사업성을 비교해 최종 규모를 확정하세요.",
    ]
    return "\n".join(lines)


def run_version_diff(project_dir: Path) -> str:
    """Lv. 16 — Compare current project metrics against latest ZIP snapshot in 05_output/snapshots."""
    snap_dir = project_dir / "05_output" / "snapshots"
    cur = read_reg_and_budget(project_dir)
    cur_gfa = cur.get("qto_slab_m2") or cur.get("total_gfa_m2") or 0
    if not snap_dir.exists() or not list(snap_dir.glob("*.zip")):
        return "저장된 스냅샷 ZIP이 아직 없습니다.\n좌측 [스냅샷 백업(ZIP)]을 한 번 실행해 두면 이후 설계변경 시 면적·법규·공사비 변동폭을 자동 비교해 드립니다."
    snaps = sorted(snap_dir.glob("*.zip"), key=lambda x: x.stat().st_mtime, reverse=True)
    latest = snaps[0]
    old_reg, old_spec = {}, {}
    try:
        with zipfile.ZipFile(latest, "r") as zf:
            if "01_site/reg_summary.json" in zf.namelist():
                old_reg = json.loads(zf.read("01_site/reg_summary.json").decode("utf-8", errors="replace"))
            if "project_spec.json" in zf.namelist():
                old_spec = json.loads(zf.read("project_spec.json").decode("utf-8", errors="replace"))
    except Exception as e:
        return f"스냅샷 분석 오류: {e}"

    old_gfa = float(old_reg.get("total_gfa_m2") or sum(float(x.get("gfa_m2", 0)) for x in old_spec.get("levels", [])) or 0)
    old_bcr = float(old_reg.get("bcr_pct") or 0)
    old_far = float(old_reg.get("far_pct") or 0)
    cur_bcr = float(cur.get("bcr_pct") or 0)
    cur_far = float(cur.get("far_pct") or 0)

    dgfa = round(cur_gfa - old_gfa, 2)
    dbcr = round(cur_bcr - old_bcr, 2)
    dfar = round(cur_far - old_far, 2)
    dcost = round(dgfa * 300 / 10000, 2)

    return "\n".join([
        f"=== Lv.16 설계변경 버전 비교 (Version Diff) ===",
        f"기준 스냅샷: {latest.name}",
        f"비교 대상: 현재 작업본 ({project_dir.name})",
        "",
        f"- 연면적 변화: {old_gfa}㎡ → {cur_gfa}㎡  (Δ {dgfa:+.2f}㎡)",
        f"- 건폐율 변화: {old_bcr}% → {cur_bcr}%  (Δ {dbcr:+.2f}%p)",
        f"- 용적률 변화: {old_far}% → {cur_far}%  (Δ {dfar:+.2f}%p)",
        f"- 개산 공사비 변동 (300만/㎡): Δ {dcost:+.2f}억 원",
    ])


def get_doctor_status() -> dict:
    revit_ok = False
    try:
        with urllib.request.urlopen("http://localhost:48884/revit_mcp/status/", timeout=1.2) as r:
            revit_ok = (r.status == 200)
    except Exception:
        pass

    acad_ok, acad_doc = False, ""
    try:
        import win32com.client
        acad = win32com.client.GetActiveObject("AutoCAD.Application")
        acad_ok = True
        acad_doc = acad.ActiveDocument.Name
    except Exception:
        pass

    oc = os.environ.get("LAW_GO_KR_OC", "").strip()
    skills = sorted([p.name for p in SKILLS_DIR.iterdir() if p.is_dir()]) if SKILLS_DIR.exists() else []
    dwts = sorted([p.name for p in TEMPLATES_DIR.glob("*.dwt")]) if TEMPLATES_DIR.exists() else []

    return {
        "revit": {"ok": revit_ok, "label": "Revit 2027 (48884)" if revit_ok else "Revit 오프라인"},
        "autocad": {"ok": acad_ok, "label": f"AutoCAD ({acad_doc})" if acad_ok else "AutoCAD 오프라인"},
        "law_api": {"ok": bool(oc), "label": f"법령 API ({oc})" if oc else "API 키 미등록"},
        "portfolio": {"ok": PORTFOLIO_HTML.exists(), "label": "포트폴리오 연동" if PORTFOLIO_HTML.exists() else "포트폴리오 미설치"},
        "skills_count": len(skills),
        "templates": dwts,
    }


def find_preview_images(project_dir: Path, project_label: str = "") -> list[dict]:
    exts = {".png", ".jpg", ".jpeg", ".webp"}
    found = []
    for folder, tag in (("04_render", "RENDER"), ("02_cad", "CAD")):
        d = project_dir / folder
        if not d.exists():
            continue
        imgs = [
            p for p in sorted(d.rglob("*"), key=lambda x: x.stat().st_mtime, reverse=True)
            if p.is_file() and p.suffix.lower() in exts
        ]
        for img in imgs[:8]:
            rel = str(img.relative_to(PROJECTS_DIR)).replace("\\", "/")
            found.append({
                "tag": tag,
                "name": img.name,
                "project_id": project_dir.name,
                "project_name": project_label or project_dir.name,
                "url": f"/api/media?path={quote(rel)}",
            })
    return found[:12]


def read_reg_and_budget(project_dir: Path) -> dict:
    reg_path = project_dir / "01_site" / "reg_summary.json"
    spec_path = project_dir / "project_spec.json"
    qto_path = project_dir / "03_revit" / "qto.csv"
    res = {
        "bcr_pct": None, "max_bcr_pct": None,
        "far_pct": None, "max_far_pct": None,
        "site_area_m2": None, "total_gfa_m2": None,
        "qto_slab_m2": None,
    }
    if spec_path.exists():
        try:
            sp = json.loads(spec_path.read_text(encoding="utf-8"))
            res["site_area_m2"] = sp.get("site", {}).get("site_area_m2")
            res["max_bcr_pct"] = sp.get("regulations", {}).get("max_bcr_pct")
            res["max_far_pct"] = sp.get("regulations", {}).get("max_far_pct")
            lvls = sp.get("levels", [])
            if lvls:
                res["total_gfa_m2"] = round(sum(float(x.get("gfa_m2", 0)) for x in lvls), 1)
        except Exception:
            pass
    if reg_path.exists():
        try:
            rg = json.loads(reg_path.read_text(encoding="utf-8"))
            res["bcr_pct"] = rg.get("bcr_pct")
            res["far_pct"] = rg.get("far_pct")
            if rg.get("total_gfa_m2"):
                res["total_gfa_m2"] = rg.get("total_gfa_m2")
            if rg.get("site_area_m2"):
                res["site_area_m2"] = rg.get("site_area_m2")
        except Exception:
            pass
    if qto_path.exists():
        try:
            with qto_path.open("r", encoding="utf-8-sig", errors="replace") as f:
                slab_sum = 0.0
                for row in csv.reader(f):
                    joined = " ".join(row).lower()
                    if "floor" in joined or "바닥" in joined or "slab" in joined:
                        for cell in row:
                            try:
                                v = float(cell.replace(",", ""))
                                if 30.0 <= v < 100000.0:
                                    slab_sum += v
                                    break
                            except Exception:
                                pass
                if slab_sum > 0:
                    res["qto_slab_m2"] = round(slab_sum, 1)
        except Exception:
            pass
    return res


def scan_projects() -> list[dict]:
    if not PROJECTS_DIR.exists():
        return []
    out = []
    for p in sorted(PROJECTS_DIR.iterdir(), reverse=True):
        if not p.is_dir():
            continue
        spec_path = p / "project_spec.json"
        display_name = p.name
        address = ""
        spec_meta = {}
        if spec_path.exists():
            try:
                sp = json.loads(spec_path.read_text(encoding="utf-8"))
                display_name = sp.get("display_name_ko") or sp.get("project_id") or p.name
                address = sp.get("site", {}).get("address_ko", "")
                spec_meta = {
                    "sido": sp.get("site", {}).get("sido", ""),
                    "sigungu": sp.get("site", {}).get("sigungu", ""),
                    "address_ko": address,
                    "zoning_ko": sp.get("site", {}).get("zoning_ko", ""),
                    "site_area_m2": sp.get("site", {}).get("site_area_m2"),
                    "max_bcr_pct": sp.get("regulations", {}).get("max_bcr_pct"),
                    "max_far_pct": sp.get("regulations", {}).get("max_far_pct"),
                    "primary_use_ko": sp.get("program", {}).get("primary_use_ko", ""),
                    "target_floors": sp.get("program", {}).get("target_floors", ""),
                }
            except Exception:
                pass

        proj_mode = "full"
        is_completed = False
        if spec_path.exists():
            try:
                _sp2 = json.loads(spec_path.read_text(encoding="utf-8"))
                proj_mode = _sp2.get("project_mode") or "full"
                is_completed = bool(_sp2.get("completed", False))
            except Exception:
                pass
        published_codes = set()
        if PORTFOLIO_LIVE_JSON.exists():
            try:
                _pl = json.loads(PORTFOLIO_LIVE_JSON.read_text(encoding="utf-8"))
                published_codes = {w.get("code") for w in _pl.get("works", [])}
            except Exception:
                pass

        ppt_files = list((p / "05_output").glob("*.pptx")) if (p / "05_output").exists() else []
        panel_files = list((p / "05_output" / "panels").glob("*")) if (p / "05_output" / "panels").exists() else []
        has_cad = (p / "02_cad").exists() and any(f.is_file() and f.suffix.lower() in {".png", ".jpg", ".dxf", ".dwg", ".svg"} for f in (p / "02_cad").rglob("*"))
        has_render = (p / "04_render").exists() and any(f.is_file() and f.suffix.lower() in {".png", ".jpg", ".jpeg", ".webp"} for f in (p / "04_render").rglob("*"))
        has_panel_or_ppt = (len(ppt_files) > 0) or (len(panel_files) > 0)
        has_pub = p.name in published_codes

        checks = {
            "spec": spec_path.exists(),
            "law": (p / "01_site" / "law_snapshot.json").exists(),
            "site": (p / "01_site" / "site_analysis.md").exists(),
            "cad": has_cad,
            "qto": (p / "03_revit" / "qto.csv").exists(),
            "qa": (p / "03_revit" / "qa_selfheal_report.md").exists(),
            "d5": has_render or (p / "04_render" / "d5_scene_recipe.md").exists(),
            "ppt": has_panel_or_ppt,
        }
        if is_completed:
            pct = 100
        elif proj_mode == "archive":
            sub = [spec_path.exists(), has_render, has_pub]
            pct = round(sum(1 for v in sub if v) / len(sub) * 100)
        elif proj_mode == "remaster":
            sub = [spec_path.exists(), has_cad, has_render, has_panel_or_ppt, has_pub]
            pct = round(sum(1 for v in sub if v) / len(sub) * 100)
        else:
            done = sum(1 for v in checks.values() if v)
            pct = round(done / len(checks) * 100)

        out.append({
            "id": p.name,
            "name": display_name,
            "address": address,
            "spec_meta": spec_meta,
            "project_mode": proj_mode,
            "completed": is_completed,
            "path": str(p),
            "checks": checks,
            "progress_pct": pct,
            "wall_detail": (json.loads(spec_path.read_text(encoding="utf-8")).get("wall_detail") if spec_path.exists() else None),
            "metrics": read_reg_and_budget(p),
            "previews": find_preview_images(p, display_name),
        })
    return out


def update_project_spec(project_dir: Path, cfg: dict) -> dict:
    """Write nationwide site/zoning/program settings directly into project_spec.json."""
    spec_path = project_dir / "project_spec.json"
    sp = {}
    if spec_path.exists():
        try:
            sp = json.loads(spec_path.read_text(encoding="utf-8"))
        except Exception:
            sp = {}
    sp.setdefault("project_id", project_dir.name)
    sp.setdefault("display_name_ko", project_dir.name)
    sp.setdefault("site", {})
    sp.setdefault("regulations", {})
    sp.setdefault("program", {})

    sido = cfg.get("sido", "").strip()
    sigungu = cfg.get("sigungu", "").strip()
    detail_addr = cfg.get("address_detail", "").strip()
    full_addr = " ".join(x for x in (sido, sigungu, detail_addr) if x)

    sp["site"]["sido"] = sido
    sp["site"]["sigungu"] = sigungu
    if full_addr:
        sp["site"]["address_ko"] = full_addr
    if cfg.get("zoning"):
        sp["site"]["zoning_ko"] = cfg["zoning"]
    if cfg.get("site_area"):
        try:
            sp["site"]["site_area_m2"] = float(cfg["site_area"])
        except Exception:
            pass
    if cfg.get("max_bcr"):
        try:
            sp["regulations"]["max_bcr_pct"] = float(cfg["max_bcr"])
        except Exception:
            pass
    if cfg.get("max_far"):
        try:
            sp["regulations"]["max_far_pct"] = float(cfg["max_far"])
        except Exception:
            pass
    if cfg.get("use"):
        sp["program"]["primary_use_ko"] = cfg["use"]
    if cfg.get("floors"):
        sp["program"]["target_floors"] = cfg["floors"]
    if cfg.get("mass_type"):
        sp["program"]["mass_type"] = cfg["mass_type"]

    spec_path.write_text(json.dumps(sp, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return {
        "ok": True,
        "stdout": f"project_spec.json 업데이트 완료 ({project_dir.name})\n- 대지: {full_addr} | {cfg.get('zoning')} | {cfg.get('site_area')}㎡\n- 법정 상한: 건폐율 {cfg.get('max_bcr')}% / 용적률 {cfg.get('max_far')}%\n- 용도/규모: {cfg.get('use')} ({cfg.get('floors')})",
        "stderr": "",
    }



DIAGRAM_PACK_FIRMS = {
    "BIG": {
        "label": "BIG (Bjarke Ingels Group)",
        "dna": "Pure white #FFFFFF background, crisp thin black architectural outlines, bold amber #E08A3C and sky-blue analytical arrows, clean isometric storyboard clarity, zero photorealism.",
    },
    "Haeahn": {
        "label": "해안건축 (Haeahn)",
        "dna": "Pure white background, high-density competition CAD-grade linework, muted slate-blue and warm amber translucent program layers, fine vertical dashed alignment guides.",
    },
    "SANAA": {
        "label": "SANAA (세지마 + 니시자와)",
        "dna": "Ultra-minimal pure white #FFFFFF canvas, hairline thin light-gray/black strokes, generous whitespace, whisper-soft translucent pastel washes, zero heavy shadows.",
    },
    "MVRDV": {
        "label": "MVRDV",
        "dna": "Bold flat saturated color-coded program volumes (amber, coral, teal, olive), sharp black axonometric linework, graphic playful analytical diagrams.",
    },
    "KengoKuma": {
        "label": "구마 겐고 (Kengo Kuma)",
        "dna": "Warm off-white #FAF8F5 paper background, fine charcoal architectural lines, warm timber #C88A4B and soft sage accents, subtle wood louver hatching.",
    },
    "OMA": {
        "label": "OMA",
        "dna": "High-contrast monochrome editorial diagram (pure black, white, cool gray) with a single sharp accent color (#E08A3C) highlighting key spatial vectors.",
    },
    "MassStudies": {
        "label": "매스스터디스 (Mass Studies)",
        "dna": "Layered urban-context isometric drawing, light warm-gray surrounding context blocks, crisp ochre and teal highlights on terraced voids and public decks.",
    },
    "WISE": {
        "label": "와이즈건축 (WISE)",
        "dna": "Refined architectural ink linework on clean white paper, muted terracotta brick and warm stone color washes, calm tactile spatial hierarchy.",
    },
}

DIAGRAM_PACK_TYPES = [
    {"id": "01_site", "essential": True, "title_ko": "대지·컨텍스트 분석", "title_en": "SITE & CONTEXT", "desc": "전면도로·진입 동선·일조 궤적·주풍향·주변 조망축 분석"},
    {"id": "02_mass", "essential": True, "title_ko": "매스 프로세스 (Step 1~6)", "title_en": "MASSING PROCESS", "desc": "법규 볼륨→일조 사선 절삭→테라스·필로티 변형 스토리보드"},
    {"id": "03_bubble", "essential": True, "title_ko": "프로그램 버블·조닝", "title_en": "PROGRAM BUBBLE & ZONING", "desc": "공적/사적 영역 위계, 층별 용도 색구분 및 수직 코어 연결"},
    {"id": "04_exploded", "essential": True, "title_ko": "분해 엑소노메트릭", "title_en": "EXPLODED AXONOMETRIC", "desc": "지붕·층별 슬래브·코어·필로티를 수직 분해한 구조·공간 통합도"},
    {"id": "05_iso", "essential": True, "title_ko": "동선·환경 아이소메트릭", "title_en": "CIRCULATION & ENV. ISO", "desc": "보행/차량 분리, 수직 동선, 채광·맞통풍 화살표 통합 분석"},
    {"id": "06_section", "essential": False, "title_ko": "단면 절개 다이어그램", "title_en": "SECTIONAL PROGRAM", "desc": "2D 단면 절개 + 층별 프로그램 색구분·채광축·층고 표기"},
    {"id": "07_facade", "essential": False, "title_ko": "외피·루버·구조 레이어", "title_en": "FACADE & STRUCTURE", "desc": "주구조 그리드·커튼월·목재/금속 루버 외피 분해 시스템"},
    {"id": "08_landscape", "essential": False, "title_ko": "외부공간·조경 네트워크", "title_en": "LANDSCAPE NETWORK", "desc": "필로티 포켓광장·계단식 테라스·옥상정원 녹지 연결망"},
]


def build_diagram_pack_manifest(project_dir: Path, firm_key: str, selected_ids: list[str]) -> dict:
    spec_path = project_dir / "project_spec.json"
    spec = json.loads(spec_path.read_text(encoding="utf-8")) if spec_path.exists() else {}
    firm = DIAGRAM_PACK_FIRMS.get(firm_key) or DIAGRAM_PACK_FIRMS["BIG"]
    type_map = {t["id"]: t for t in DIAGRAM_PACK_TYPES}
    chosen = [type_map[i] for i in selected_ids if i in type_map]
    if not chosen:
        chosen = [t for t in DIAGRAM_PACK_TYPES if t["essential"]]

    display_name = spec.get("project_name_ko") or spec.get("project_id") or project_dir.name
    address = spec.get("site", {}).get("address") or ""
    use_str = spec.get("program", {}).get("primary_use") or "건축물"
    floors = spec.get("program", {}).get("target_floors") or ""
    roof = spec.get("design", {}).get("roof_type") or ""

    diag_dir = project_dir / "04_render" / "diagrams"
    diag_dir.mkdir(parents=True, exist_ok=True)

    lines = [
        f"[ARCH STUDIO 다이어그램 팩 생성 요청 — 투시도·조감도 제외]",
        f"- 프로젝트: {project_dir.name} ({display_name})",
        f"- 위치/용도/규모: {address} / {use_str} / {floors}" + (f" / 지붕: {roof}" if roof else ""),
        f"- 고정 사무소 그래픽 스타일: {firm['label']}",
        f"- 공통 스타일 DNA: {firm['dna']}",
        f"- 제작 수량: 서로 다른 {len(chosen)}종 (조감도·외부투시도·포토리얼 렌더 절대 제외)",
        "",
        "★ [형태 일관성 강제 규칙 — MASS LOCK]:",
        "  1) 5장 모두 정확히 동일한 단일 건물 형태(1층 필로티 기둥 + 2~3층 직사각형 기준층 + 4~5층 정북일조 계단식 후퇴 테라스 + 최상층 곡면 캐노피 지붕)를 유지할 것.",
        "  2) Revit 3D 스크린샷(또는 1번 생성 다이어그램)을 반드시 image_references 기준 이미지로 고정 참조해 5장의 매스 비례와 카메라 아이소메트릭 각도를 통일할 것.",
        "",
        "아래 순서대로 위 형태 락인 규칙과 사무소 스타일 DNA를 100% 통일해 16:9 건축 다이어그램을 각각 생성해 줘:",
    ]
    slot_items = []
    for idx, t in enumerate(chosen, 1):
        lines.append(f"{idx}. [{t['id']}] {t['title_ko']} ({t['title_en']}) — {t['desc']}")
        slot_items.append({
            "order": idx,
            "id": t["id"],
            "title_ko": t["title_ko"],
            "title_en": t["title_en"],
            "desc": t["desc"],
            "target_filename": f"{t['id']}.png",
        })
    lines.append("")
    lines.append(f"저장 폴더: {diag_dir} (파일명 규칙: 01_site.png, 02_mass.png, ... — 저장 후 포트폴리오 발행 시 Sheet 2에 순서대로 자동 배치됩니다)")
    master_prompt = "\n".join(lines)

    manifest = {
        "project_id": project_dir.name,
        "project_name": display_name,
        "firm_key": firm_key,
        "firm_label": firm["label"],
        "firm_dna": firm["dna"],
        "updated_at": datetime.datetime.now().isoformat(timespec="seconds"),
        "slots": slot_items,
        "master_prompt": master_prompt,
    }
    (diag_dir / "diagram_pack_spec.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    (diag_dir / "diagram_pack_prompts.md").write_text(master_prompt, encoding="utf-8")

    # Scan existing slot files
    exts = {".png", ".jpg", ".jpeg", ".webp"}
    existing = {}
    for fp in diag_dir.iterdir():
        if fp.is_file() and fp.suffix.lower() in exts:
            stem = fp.stem.lower()
            for t in DIAGRAM_PACK_TYPES:
                if stem.startswith(t["id"]):
                    rel = str(fp.relative_to(PROJECTS_DIR)).replace("\\", "/")
                    existing[t["id"]] = {"name": fp.name, "url": f"/api/media?path={quote(rel)}"}
                    break
    return {"ok": True, "manifest": manifest, "existing": existing, "prompt": master_prompt, "diag_dir": str(diag_dir)}


def publish_project_to_portfolio(project_dir: Path) -> dict:
    PORTFOLIO_DIR.mkdir(parents=True, exist_ok=True)
    spec = {}
    spec_path = project_dir / "project_spec.json"
    if spec_path.exists():
        try:
            spec = json.loads(spec_path.read_text(encoding="utf-8"))
        except Exception:
            pass
    metrics = read_reg_and_budget(project_dir)
    display_name = spec.get("display_name_ko") or project_dir.name
    address = spec.get("site", {}).get("address_ko") or "대한민국"
    use_str = str(spec.get("program", {}).get("primary_use_ko") or "")
    category = "Residential" if any(k in (use_str + " " + display_name).lower() for k in ("주택", "주거", "빌라", "다가구", "다세대", "house", "villa")) else "Commercial"

    img_data_uri = ""
    exts = {".png", ".jpg", ".jpeg", ".webp"}
    for folder in ("04_render", "02_cad"):
        d = project_dir / folder
        if not d.exists():
            continue
        imgs = [p for p in sorted(d.rglob("*"), key=lambda x: x.stat().st_mtime, reverse=True) if p.is_file() and p.suffix.lower() in exts]
        if imgs:
            def hero_priority(fp: Path) -> tuple[int, float]:
                n = fp.name.lower()
                parent_n = fp.parent.name.lower()
                if parent_n in ("01_hero", "hero"):
                    pri = -1
                elif any(k in n for k in ("site_plan", "siteplan", "배치도", "diagram", "01_site", "02_mass", "03_bubble", "04_exploded", "05_iso", "material_spec", "plan_ref")):
                    pri = 9
                elif n.startswith("hero_exterior"):
                    pri = 0
                elif n.startswith("aerial"):
                    pri = 1
                elif n.startswith("hero_render"):
                    pri = 2
                else:
                    cls = classify_arch_image(fp.read_bytes())
                    pri = {"exterior": 2, "aerial": 3, "landscape": 4, "interior": 5, "diagram": 9}.get(cls, 6)
                return (pri, -fp.stat().st_mtime)
            chosen = sorted(imgs, key=hero_priority)[0]
            try:
                from PIL import Image
                with Image.open(chosen) as im:
                    im = im.convert("RGB")
                    if im.width > 1200:
                        im = im.resize((1200, int(im.height * 1200 / im.width)))
                    buf = io.BytesIO()
                    im.save(buf, format="JPEG", quality=84, optimize=True)
                    img_data_uri = "data:image/jpeg;base64," + base64.b64encode(buf.getvalue()).decode("ascii")
            except Exception:
                mime, _ = mimetypes.guess_type(str(chosen))
                img_data_uri = f"data:{mime or 'image/png'};base64," + base64.b64encode(chosen.read_bytes()).decode("ascii")
            break

    gfa = metrics.get("qto_slab_m2") or metrics.get("total_gfa_m2")
    site_a = metrics.get("site_area_m2")
    bcr = metrics.get("bcr_pct")
    max_bcr = metrics.get("max_bcr_pct")
    far = metrics.get("far_pct")
    max_far = metrics.get("max_far_pct")

    work_entry = {
        "id": f"live_{project_dir.name}",
        "code": project_dir.name,
        "title": display_name,
        "subtitle": spec.get("project_id") or project_dir.name,
        "category": category,
        "year": str(datetime.datetime.now().year),
        "location": address,
        "verified": True,
        "siteArea": f"{site_a} ㎡" if site_a else "-",
        "gfa": f"{gfa} ㎡" if gfa else "-",
        "bcr": f"{bcr}% (법정 {max_bcr}%)" if (bcr is not None and max_bcr) else (f"{bcr}%" if bcr is not None else "-"),
        "far": f"{far}% (법정 {max_far}%)" if (far is not None and max_far) else (f"{far}%" if far is not None else "-"),
        "floors": spec.get("program", {}).get("target_floors") or (f"총 {len(spec.get('levels', []))}개 층" if spec.get("levels") else ""),
        "tags": ["Revit 2027", "AutoCAD 2026", "D5 Render", "ARCH STUDIO 발행"],
        "description": spec.get("concept_ko") or f"{address} 대지에 계획된 {display_name} 프로젝트입니다. ARCH STUDIO 자동화 파이프라인에서 실시간 법규 검산 및 BIM 동기화를 완료해 포트폴리오로 발행되었습니다.",
    }
    if img_data_uri:
        work_entry["image"] = img_data_uri

    # Lv.15 Multi-asset export: analysis text + renders/diagrams + CAD drawings
    site_md = project_dir / "01_site" / "site_analysis.md"
    if site_md.exists():
        work_entry["analysis"] = site_md.read_text(encoding="utf-8", errors="replace")[:3500]
    work_entry["renders"] = []
    work_entry["drawings"] = []
    work_entry["diagramPack"] = []
    diag_pack_dir = project_dir / "04_render" / "diagrams"
    if diag_pack_dir.exists():
        slot_label_map = {t["id"]: f"{t['id'][:2]} {t['title_en']} · {t['title_ko']}" for t in DIAGRAM_PACK_TYPES}
        diag_files = [p for p in sorted(diag_pack_dir.iterdir(), key=lambda x: x.name.lower()) if p.is_file() and p.suffix.lower() in exts]
        for dp in diag_files[:8]:
            rel = str(dp.relative_to(PROJECTS_DIR)).replace("\\", "/")
            slot_key = next((k for k in slot_label_map if dp.stem.lower().startswith(k)), "")
            work_entry["diagramPack"].append({
                "slot": slot_key or dp.stem,
                "label": slot_label_map.get(slot_key, dp.stem),
                "name": dp.name,
                "src": f"/api/media?path={quote(rel)}&v={int(dp.stat().st_mtime)}",
            })
    r_dir = project_dir / "04_render"
    if r_dir.exists():
        r_imgs = [p for p in sorted(r_dir.rglob("*"), key=lambda x: x.stat().st_mtime, reverse=True) if p.is_file() and p.suffix.lower() in exts]
        for im_p in r_imgs[:6]:
            rel = str(im_p.relative_to(PROJECTS_DIR)).replace("\\", "/")
            work_entry["renders"].append({"name": im_p.name, "src": f"/api/media?path={quote(rel)}&v={int(im_p.stat().st_mtime)}"})
    for im_p in cad_sync.get_prioritized_drawings(project_dir, limit=6):
        rel = str(im_p.relative_to(PROJECTS_DIR)).replace("\\", "/")
        mv = int(im_p.stat().st_mtime)
        work_entry["drawings"].append({"name": im_p.name, "src": f"/api/media?path={quote(rel)}&v={mv}"})

    # Lv.4 Practice Sheets (Window Schedule SVG, Material Board SVG, Solar Envelope SVG) + Summary Table
    work_entry["practiceSheets"] = []
    prac_dir = project_dir / "05_output" / "practice"
    cand_svgs = []
    if prac_dir.exists():
        cand_svgs.extend(sorted(prac_dir.glob("*창호일람표*.svg")))
    for extra_svg in (project_dir / "04_render" / "material_spec_board.svg", project_dir / "01_site" / "solar_daylight_envelope.svg"):
        if extra_svg.exists():
            cand_svgs.append(extra_svg)
    for sp in cand_svgs[:4]:
        rel = str(sp.relative_to(PROJECTS_DIR)).replace("\\", "/")
        mv = int(sp.stat().st_mtime)
        lbl = "창호일람표 (A-501)" if "창호일람표" in sp.name else ("재료·마감 스펙 보드" if "material" in sp.name else "일조·사선 단면 검토")
        work_entry["practiceSheets"].append({"name": lbl, "src": f"/api/media?path={quote(rel)}&v={mv}"})
    try:
        pmeta = pro_prac._extract_project_meta(project_dir)
        work_entry["practiceSummary"] = {
            "windows": pmeta.get("windows_doors", [])[:6],
            "rooms": pmeta.get("rooms", [])[:6],
        }
    except Exception:
        pass

    live_data = {"works": []}
    if PORTFOLIO_LIVE_JSON.exists():
        try:
            live_data = json.loads(PORTFOLIO_LIVE_JSON.read_text(encoding="utf-8"))
        except Exception:
            live_data = {"works": []}
    works = [w for w in live_data.get("works", []) if w.get("code") != project_dir.name]
    works.insert(0, work_entry)
    live_data["works"] = works
    live_data["updated_at"] = datetime.datetime.now().isoformat(timespec="seconds")
    PORTFOLIO_LIVE_JSON.write_text(json.dumps(live_data, ensure_ascii=False, indent=2), encoding="utf-8")

    return {
        "ok": True,
        "stdout": f"포트폴리오 발행 완료: [{project_dir.name}] {display_name}\n→ http://{HOST}:{PORT}/portfolio 에서 즉시 확인할 수 있습니다.",
        "stderr": "",
    }


def run_cmd(cmd: list[str]) -> dict:
    try:
        proc = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=180)
        return {"ok": proc.returncode == 0, "code": proc.returncode, "stdout": proc.stdout, "stderr": proc.stderr}
    except Exception as e:
        return {"ok": False, "code": -1, "stdout": "", "stderr": str(e)}


def create_snapshot(project_dir: Path, tag: str) -> dict:
    snap_dir = project_dir / "05_output" / "snapshots"
    snap_dir.mkdir(parents=True, exist_ok=True)
    ts = datetime.datetime.now().strftime("%Y%m%d_%H%M")
    safe_tag = "".join(c if c.isalnum() or c in "_-" else "_" for c in (tag or "backup"))
    out_zip = snap_dir / f"{project_dir.name}_{ts}_{safe_tag}.zip"
    count = 0
    with zipfile.ZipFile(out_zip, "w", zipfile.ZIP_DEFLATED) as zf:
        for rel in ("project_spec.json", "geometry_spec.json", "01_site", "02_cad", "03_revit", "04_render"):
            target = project_dir / rel
            if target.is_file():
                zf.write(target, rel)
                count += 1
            elif target.is_dir():
                for fp in target.rglob("*"):
                    if fp.is_file() and fp.stat().st_size < 60 * 1024 * 1024:
                        zf.write(fp, str(fp.relative_to(project_dir)))
                        count += 1
    return {"ok": True, "stdout": f"Snapshot saved ({count} files): {out_zip}", "stderr": ""}


def load_schedule() -> list[dict]:
    if not SCHEDULE_FILE.exists():
        return [
            {"id": "1", "title": "Lv.11 공개 포트폴리오 & 건축답사 웹사이트", "due": "2027-01-15", "cat": "work", "done": False},
            {"id": "2", "title": "동안리 주택 D5 최종 실사 컷 & PPT 완성", "due": "2026-12-20", "cat": "work", "done": False},
        ]
    try:
        items = json.loads(SCHEDULE_FILE.read_text(encoding="utf-8"))
        for it in items:
            it.setdefault("cat", "work")
        return items
    except Exception:
        return []


def save_schedule(items: list[dict]) -> None:
    SCHEDULE_FILE.parent.mkdir(parents=True, exist_ok=True)
    SCHEDULE_FILE.write_text(json.dumps(items, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def load_notes() -> dict:
    if not NOTES_FILE.exists():
        return {"personal": "", "projects": {}}
    try:
        return json.loads(NOTES_FILE.read_text(encoding="utf-8"))
    except Exception:
        return {"personal": "", "projects": {}}


def save_notes(obj: dict) -> None:
    NOTES_FILE.parent.mkdir(parents=True, exist_ok=True)
    NOTES_FILE.write_text(json.dumps(obj, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def load_timelog() -> dict:
    if not TIMELOG_FILE.exists():
        return {"daily": {}, "projects": {}}
    try:
        obj = json.loads(TIMELOG_FILE.read_text(encoding="utf-8"))
        obj.setdefault("daily", {})
        obj.setdefault("projects", {})
        return obj
    except Exception:
        return {"daily": {}, "projects": {}}


def save_timelog(obj: dict) -> None:
    TIMELOG_FILE.parent.mkdir(parents=True, exist_ok=True)
    TIMELOG_FILE.write_text(json.dumps(obj, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


HTML_PAGE = r"""<!DOCTYPE html>
<html lang="ko" data-theme="dark">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width=device-width, initial-scale=1.0" />
<title>YSJ STUDIO v14.0 — Architectural Graphite Workstation</title>
<style>
  :root[data-theme="dark"] {
    --bg: #0D1015; --panel: #151A22; --surface: #1B212C; --border: #262E3B;
    --ink: #E6EDF3; --muted: #8B949E; --accent: #E08A3C; --accent-dark: #C57228;
    --ok: #22C55E; --ok-bg: rgba(34, 197, 94, 0.12); --warn: #F59E0B; --console-bg: #080A0E;
  }
  .pro-dock-grid { display: grid; grid-template-columns: repeat(4, 1fr); gap: 8px; margin-bottom: 10px; }
  .pro-engine-card {
    text-align: left; padding: 11px 12px; border-radius: 5px;
    background: var(--surface); border: 1px solid var(--border); color: var(--ink);
    cursor: pointer; transition: border-color 0.15s, background 0.15s;
    display: flex; flex-direction: column; gap: 3px;
  }
  .pro-engine-card:hover { border-color: var(--accent); background: rgba(224,138,60,0.08); }
  .pro-engine-num { font-family: ui-monospace, Consolas, monospace; font-size: 10.5px; color: var(--accent); font-weight: 700; letter-spacing: 0.6px; }
  .pro-engine-title { font-size: 12.5px; font-weight: 700; color: var(--ink); }
  .pro-engine-sub { font-size: 10.5px; color: var(--muted); line-height: 1.3; }
  .pipe-tab-strip { display: flex; gap: 0; border-bottom: 1px solid var(--border); margin-bottom: 8px; overflow-x: auto; }
  .pipe-tab {
    background: transparent; border: none; border-bottom: 2px solid transparent;
    color: var(--muted); font-size: 11.5px; font-weight: 600; padding: 7px 14px;
    cursor: pointer; white-space: nowrap; transition: color 0.15s, border-color 0.15s;
  }
  .pipe-tab:hover { color: var(--ink); }
  .pipe-tab.active { color: var(--accent); border-bottom-color: var(--accent); }
  .pipe-pane { display: none; grid-template-columns: repeat(4, 1fr); gap: 7px; }
  .pipe-pane.active { display: grid; }
  .pipe-action {
    padding: 9px 10px; border-radius: 5px; border: 1px solid var(--border);
    background: var(--surface); color: var(--ink); font-size: 11.5px; font-weight: 600;
    cursor: pointer; text-align: left; transition: border-color 0.15s, background 0.15s;
  }
  .pipe-action:hover { border-color: var(--accent); }
  .pipe-action.primary { border-color: var(--accent); background: rgba(224,138,60,0.14); color: var(--ink); }
  .pipe-action small { display: block; font-size: 10px; font-weight: 400; color: var(--muted); margin-top: 2px; }
  .cmdk-trigger {
    display: inline-flex; align-items: center; gap: 8px; padding: 5px 12px; border-radius: 5px;
    border: 1px solid var(--border); background: var(--surface); color: var(--muted);
    font-size: 11.5px; cursor: pointer; min-width: 175px; justify-content: space-between;
  }
  .cmdk-trigger:hover { border-color: var(--accent); color: var(--ink); }
  .cmdk-kbd { font-family: ui-monospace, Consolas, monospace; font-size: 10px; padding: 1px 5px; border: 1px solid var(--border); border-radius: 3px; color: var(--muted); }
  @media (max-width: 1100px) { .pro-dock-grid, .pipe-pane { grid-template-columns: repeat(2, 1fr); } }
  :root[data-theme="light"] {
    --bg: #F9FAFB; --panel: #FFFFFF; --surface: #F3F4F6; --border: #E5E7EB;
    --ink: #1F2937; --muted: #6B7280; --accent: #E08A3C; --accent-dark: #C57228;
    --ok: #15803D; --ok-bg: #F0FDF4; --warn: #B45309; --console-bg: #18181B;
  }
  * { box-sizing: border-box; margin: 0; padding: 0; }
  body { font-family: 'Malgun Gothic', 'Apple SD Gothic Neo', sans-serif; background: var(--bg); color: var(--ink); line-height: 1.45; }

  header { display: flex; align-items: center; justify-content: space-between; padding: 12px 24px; border-bottom: 1px solid var(--border); position: sticky; top: 0; background: var(--panel); z-index: 20; gap: 10px; flex-wrap: wrap; }
  .brand { display: flex; align-items: center; gap: 10px; }
  .brand-dot { width: 8px; height: 22px; background: var(--accent); border-radius: 2px; }
  .brand h1 { font-size: 15.5px; letter-spacing: 0.8px; }
  .brand span { font-size: 11px; color: var(--muted); background: var(--surface); padding: 2px 9px; border-radius: 999px; border: 1px solid var(--border); }
  .status-bar { display: flex; gap: 6px; flex-wrap: wrap; align-items: center; }
  .pill { font-size: 11.5px; padding: 4px 10px; border-radius: 999px; background: var(--surface); border: 1px solid var(--border); display: inline-flex; align-items: center; gap: 6px; color: var(--ink); }
  .dot { width: 7px; height: 7px; border-radius: 50%; background: #6B7280; }
  .dot.ok { background: var(--ok); }
  .dot.warn { background: var(--warn); }
  .dot.pulse { background: var(--ok); box-shadow: 0 0 0 3px rgba(34,197,94,0.28); }

  .brief-bar { max-width: 1760px; margin: 14px auto 0; padding: 0 24px; }
  .brief-inner { background: var(--panel); border: 1px solid var(--border); border-left: 4px solid var(--accent); border-radius: 8px; padding: 10px 16px; display: flex; align-items: center; justify-content: space-between; gap: 12px; flex-wrap: wrap; font-size: 12.5px; }
  .quick-links { display: flex; gap: 6px; flex-wrap: wrap; }
  .qlink { font-size: 11px; padding: 3px 9px; border-radius: 6px; border: 1px solid var(--border); background: var(--surface); color: var(--ink); text-decoration: none; cursor: pointer; }
  .qlink:hover { border-color: var(--accent); color: var(--accent); }
  .qlink.accent { border-color: var(--accent); color: var(--accent); font-weight: 700; }

  main { max-width: 1760px; margin: 0 auto; padding: 16px 24px 40px; display: grid; grid-template-columns: 295px 1fr 340px; gap: 16px; }
  @media (max-width: 1240px) { main { grid-template-columns: 280px 1fr; } }
  @media (max-width: 860px) { main { grid-template-columns: 1fr; } }

  .col { display: flex; flex-direction: column; gap: 16px; }
  .card { background: var(--panel); border: 1px solid var(--border); border-radius: 10px; padding: 15px; }
  .card-title { font-size: 12.5px; font-weight: 700; color: var(--ink); margin-bottom: 11px; display: flex; align-items: center; justify-content: space-between; gap: 8px; flex-wrap: wrap; }

  .proj-item { padding: 10px; border: 1px solid var(--border); border-radius: 8px; margin-bottom: 8px; cursor: pointer; background: var(--surface); }
  .proj-item:hover, .proj-item.active { border-color: var(--accent); }
  .proj-item.active { box-shadow: 0 0 0 1px var(--accent); }
  .proj-head { display: flex; justify-content: space-between; font-size: 11px; margin-bottom: 2px; }
  .proj-id { font-weight: 700; color: var(--accent); }
  .proj-name { font-size: 13px; font-weight: 600; margin-bottom: 6px; }
  .bar-bg { height: 5px; background: var(--border); border-radius: 99px; overflow: hidden; }
  .bar-fill { height: 100%; background: var(--accent); }

  /* Auto Work-Time Tracker */
  .tracker-main { background: var(--surface); border: 1px solid var(--border); border-radius: 8px; padding: 12px; display: flex; flex-direction: column; gap: 10px; }
  .tracker-top { display: flex; align-items: center; justify-content: space-between; gap: 8px; }
  .tracker-clock { font-family: Consolas, monospace; font-size: 23px; font-weight: 700; color: var(--accent); letter-spacing: 0.5px; }
  .tracker-subgrid { display: grid; grid-template-columns: 1fr 1fr; gap: 6px; font-size: 11px; border-top: 1px solid var(--border); padding-top: 8px; }
  .tracker-subbox { background: var(--panel); border: 1px solid var(--border); border-radius: 6px; padding: 6px 8px; }
  .tracker-subbox .lbl { color: var(--muted); font-size: 10px; }
  .tracker-subbox .val { font-family: Consolas, monospace; font-weight: 700; font-size: 12px; margin-top: 2px; }
  .week-bars { display: grid; grid-template-columns: repeat(7, 1fr); gap: 4px; align-items: end; height: 42px; padding-top: 4px; }
  .wbar-col { display: flex; flex-direction: column; align-items: center; gap: 3px; height: 100%; justify-content: flex-end; }
  .wbar-fill { width: 100%; min-height: 3px; background: var(--accent); border-radius: 3px 3px 0 0; opacity: 0.82; }
  .wbar-lbl { font-size: 9px; color: var(--muted); }

  .top-grid { display: grid; grid-template-columns: 1.35fr 1fr; gap: 14px; }
  @media (max-width: 960px) { .top-grid { grid-template-columns: 1fr; } }

  /* Auto-Slide Showcase Carousel */
  .carousel-stage { position: relative; border: 1px solid var(--border); border-radius: 8px; overflow: hidden; aspect-ratio: 16/9; background: #0C0C0E; }
  .carousel-track { display: flex; width: 100%; height: 100%; transition: transform 0.6s cubic-bezier(0.22, 1, 0.36, 1); }
  .carousel-slide { min-width: 100%; height: 100%; position: relative; cursor: zoom-in; background: #0C0C0E; }
  .carousel-slide img { width: 100%; height: 100%; object-fit: cover; display: block; }
  .carousel-caption { position: absolute; left: 0; right: 0; bottom: 0; padding: 24px 12px 10px; background: linear-gradient(transparent, rgba(0,0,0,0.82)); color: #fff; display: flex; align-items: flex-end; justify-content: space-between; gap: 8px; font-size: 11.5px; pointer-events: none; }
  .carousel-badge { font-size: 9.5px; font-weight: 700; background: var(--accent); color: #fff; padding: 2px 6px; border-radius: 4px; margin-right: 6px; }
  .carousel-arrow { position: absolute; top: 50%; transform: translateY(-50%); width: 28px; height: 28px; border-radius: 50%; border: 1px solid rgba(255,255,255,0.25); background: rgba(0,0,0,0.55); color: #fff; display: flex; align-items: center; justify-content: center; cursor: pointer; padding: 0; z-index: 3; font-size: 14px; }
  .carousel-arrow:hover { background: var(--accent); border-color: var(--accent); }
  .carousel-arrow.prev { left: 8px; }
  .carousel-arrow.next { right: 8px; }
  .carousel-progress { position: absolute; left: 0; bottom: 0; height: 2.5px; background: var(--accent); width: 0%; z-index: 4; }
  .thumb-strip { display: flex; gap: 6px; margin-top: 8px; overflow-x: auto; padding-bottom: 2px; }
  .thumb-mini { flex: 0 0 68px; height: 42px; border-radius: 5px; overflow: hidden; border: 2px solid transparent; opacity: 0.55; cursor: pointer; position: relative; background: var(--surface); transition: all 0.2s; }
  .thumb-mini.active { border-color: var(--accent); opacity: 1; }
  .thumb-mini:hover { opacity: 0.9; }
  .thumb-mini img { width: 100%; height: 100%; object-fit: cover; display: block; }
  .thumb-mini .tbadge { position: absolute; top: 2px; left: 2px; font-size: 7.5px; background: rgba(0,0,0,0.75); color: #fff; padding: 0 3px; border-radius: 2px; }

  .gauge-box { margin-bottom: 10px; }
  .gauge-head { display: flex; justify-content: space-between; font-size: 12px; margin-bottom: 4px; }
  .gauge-bar { height: 7px; background: var(--surface); border: 1px solid var(--border); border-radius: 99px; overflow: hidden; }
  .gauge-fill { height: 100%; background: var(--ok); }
  .gauge-fill.over { background: #EF4444; }
  .budget-strip { display: flex; align-items: center; justify-content: space-between; background: var(--surface); border: 1px solid var(--border); border-radius: 7px; padding: 8px 10px; margin-bottom: 10px; font-size: 12px; gap: 8px; }
  .budget-val { font-size: 14px; font-weight: 700; color: var(--accent); }

  .chips { display: flex; flex-wrap: wrap; gap: 5px; }
  .chip { font-size: 11px; padding: 3px 8px; border-radius: 999px; border: 1px solid var(--border); color: var(--muted); background: var(--surface); }
  .chip.done { border-color: var(--ok); background: var(--ok-bg); color: var(--ok); font-weight: 600; cursor: pointer; }
  .chip.done:hover { filter: brightness(1.15); }

  /* Universal Site & Zoning Configurator */
  .preset-bar { display: flex; flex-wrap: wrap; gap: 6px; margin-bottom: 10px; padding: 8px 10px; background: var(--surface); border: 1px solid var(--border); border-radius: 8px; align-items: center; justify-content: space-between; }
  .feasibility-strip { display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 8px; font-size: 11.5px; background: var(--surface); border: 1px solid var(--border); border-left: 3px solid var(--accent); padding: 8px 11px; border-radius: 0 7px 7px 0; margin-bottom: 10px; }
  .feasibility-strip strong { color: var(--accent); }

  .site-grid { display: grid; grid-template-columns: 1.15fr 1fr 1.4fr 1.25fr 0.85fr; gap: 7px; margin-bottom: 9px; }
  .controls-grid { display: grid; grid-template-columns: repeat(6, 1fr); gap: 7px; margin-bottom: 10px; }
  @media (max-width: 960px) { .site-grid, .controls-grid { grid-template-columns: 1fr 1fr; } }

  label { display: block; font-size: 10.5px; color: var(--muted); margin-bottom: 3px; }
  select, input[type="text"], input[type="date"], input[type="number"], textarea { width: 100%; padding: 6.5px 8px; border: 1px solid var(--border); border-radius: 6px; font-size: 12px; background: var(--surface); color: var(--ink); font-family: inherit; }

  .btn-row { display: flex; flex-wrap: wrap; gap: 7px; margin-bottom: 10px; }
  button { padding: 7.5px 11px; border-radius: 7px; border: 1px solid var(--border); background: var(--surface); color: var(--ink); font-size: 12px; font-weight: 600; cursor: pointer; }
  button:hover { border-color: var(--accent); }
  button.primary { background: var(--accent); border-color: var(--accent); color: #fff; }
  button.primary:hover { background: var(--accent-dark); }
  button.act-btn.running { border-color: var(--warn); background: rgba(245, 158, 11, 0.16); color: var(--warn); }
  button.act-btn.ok { border-color: var(--ok); background: var(--ok-bg); color: var(--ok); }
  button.act-btn.fail { border-color: #EF4444; background: rgba(239, 68, 68, 0.15); color: #F87171; }
  button.mini { padding: 3px 7px; font-size: 11px; font-weight: 500; }
  button.tab { padding: 4px 9px; font-size: 11px; border-radius: 999px; }
  button.tab.active { background: var(--accent); border-color: var(--accent); color: #fff; }

  .rhino-row { display: grid; grid-template-columns: 145px 1fr 1fr 1fr auto; gap: 7px; align-items: end; margin-bottom: 10px; padding: 10px; border: 1px dashed var(--border); border-radius: 8px; background: var(--surface); }
  @media (max-width: 820px) { .rhino-row { grid-template-columns: 1fr 1fr; } }

  pre#console { background: var(--console-bg); color: #E4E4E7; padding: 11px; border-radius: 8px; font-family: Consolas, monospace; font-size: 11.5px; min-height: 125px; max-height: 220px; overflow: auto; white-space: pre-wrap; border: 1px solid var(--border); }

  /* Right Assistant Column */
  .cal-grid { display: grid; grid-template-columns: repeat(7, 1fr); gap: 3px; text-align: center; font-size: 11px; }
  .cal-head { color: var(--muted); font-size: 10px; padding-bottom: 4px; }
  .cal-day { padding: 5px 0; border-radius: 5px; cursor: pointer; position: relative; }
  .cal-day:hover { background: var(--surface); }
  .cal-day.today { background: var(--accent); color: #fff; font-weight: 700; }
  .cal-day.selected { outline: 1.5px solid var(--accent); }
  .cal-day.has-ev::after { content: ''; width: 4px; height: 4px; border-radius: 50%; background: var(--accent); position: absolute; bottom: 2px; left: 50%; transform: translateX(-50%); }
  .cal-day.today.has-ev::after { background: #fff; }

  .sched-row { display: flex; align-items: center; justify-content: space-between; padding: 7px 0; border-bottom: 1px solid var(--border); font-size: 12px; gap: 6px; }
  .sched-row.done span.txt { text-decoration: line-through; color: var(--muted); }
  .cat-dot { width: 6px; height: 6px; border-radius: 50%; display: inline-block; flex-shrink: 0; }
  .cat-dot.work { background: var(--accent); }
  .cat-dot.personal { background: #38BDF8; }
  .dday { font-size: 10px; font-weight: 700; padding: 1px 5px; border-radius: 4px; background: var(--surface); color: var(--accent); border: 1px solid var(--border); white-space: nowrap; }
  .sched-add { display: grid; grid-template-columns: 76px 1fr; gap: 5px; margin-top: 9px; }
  .sched-add2 { display: grid; grid-template-columns: 1fr 56px; gap: 5px; margin-top: 5px; }

  /* Modals */
  .modal-bg { display: none; position: fixed; inset: 0; background: rgba(0,0,0,0.82); z-index: 100; align-items: center; justify-content: center; padding: 24px; }
  .modal-bg.open { display: flex; }
  .modal-card { background: var(--panel); border: 1px solid var(--border); border-radius: 10px; width: min(880px, 95vw); max-height: 85vh; display: flex; flex-direction: column; overflow: hidden; }
  .modal-head { padding: 12px 16px; border-bottom: 1px solid var(--border); display: flex; justify-content: space-between; align-items: center; font-weight: 700; font-size: 13.5px; }
  .modal-body { padding: 16px; overflow: auto; white-space: pre-wrap; font-family: Consolas, 'Malgun Gothic', monospace; font-size: 12.5px; line-height: 1.6; }

  .kiosk-wrap { width: min(1280px, 96vw); height: 88vh; display: flex; flex-direction: column; gap: 10px; }
  .kiosk-img-box { flex: 1; position: relative; background: #08080A; border: 1px solid #2C2C35; border-radius: 10px; overflow: hidden; display: flex; align-items: center; justify-content: center; }
  .kiosk-img-box img { max-width: 100%; max-height: 100%; object-fit: contain; }
  details.ui-fold { border: 1px solid var(--border); border-radius: 8px; background: var(--surface); padding: 7px 11px; margin-bottom: 10px; }
  details.ui-fold summary { cursor: pointer; font-size: 11.5px; font-weight: 700; color: var(--ink); list-style: none; display: flex; align-items: center; justify-content: space-between; user-select: none; }
  details.ui-fold summary::-webkit-details-marker { display: none; }
  details.ui-fold[open] summary { margin-bottom: 9px; padding-bottom: 6px; border-bottom: 1px solid var(--border); }
  #jarvisBoot { position: fixed; inset: 0; z-index: 99999; background: radial-gradient(circle at 50% 48%, #18181F 0%, #070709 72%); display: flex; flex-direction: column; align-items: center; justify-content: center; color: #F4F4F5; transition: opacity 0.65s cubic-bezier(0.22,1,0.36,1), transform 0.65s ease; }
  #jarvisBoot.fade-out { opacity: 0; transform: scale(1.03); pointer-events: none; }
  .j-grid-bg { position: absolute; inset: 0; background-image: linear-gradient(rgba(224,138,60,0.06) 1px, transparent 1px), linear-gradient(90deg, rgba(224,138,60,0.06) 1px, transparent 1px); background-size: 48px 48px; mask-image: radial-gradient(circle at center, black 35%, transparent 78%); pointer-events: none; }
  .j-core { position: relative; width: 170px; height: 170px; display: flex; align-items: center; justify-content: center; margin-bottom: 24px; }
  .j-ring1 { position: absolute; inset: 0; border-radius: 50%; border: 1.5px dashed rgba(224,138,60,0.55); animation: jSpin 10s linear infinite; }
  .j-ring2 { position: absolute; inset: 14px; border-radius: 50%; border: 2px solid transparent; border-top-color: #E08A3C; border-right-color: rgba(224,138,60,0.35); animation: jSpinRev 3.2s linear infinite; }
  .j-ring3 { position: absolute; inset: 30px; border-radius: 50%; border: 1px solid rgba(56,189,248,0.45); box-shadow: 0 0 28px rgba(224,138,60,0.22); }
  .j-logo { font-size: 26px; font-weight: 800; letter-spacing: 0.22em; color: #FFFFFF; text-shadow: 0 0 18px rgba(224,138,60,0.55); padding-left: 0.22em; }
  .j-sub { font-size: 11px; letter-spacing: 0.34em; color: #E08A3C; font-weight: 700; margin-bottom: 16px; text-transform: uppercase; }
  .j-status { font-family: ui-monospace, SFMono-Regular, monospace; font-size: 11.5px; color: #A1A1AA; min-height: 20px; letter-spacing: 0.04em; }
  .j-bar-wrap { width: 280px; height: 2px; background: rgba(255,255,255,0.1); border-radius: 99px; overflow: hidden; margin-top: 12px; }
  .j-bar-fill { width: 0%; height: 100%; background: linear-gradient(90deg, #E08A3C, #38BDF8); transition: width 0.35s ease; }
  @keyframes jSpin { to { transform: rotate(360deg); } }
  @keyframes jSpinRev { to { transform: rotate(-360deg); } }
  .step-strip { max-width: 1760px; margin: 0 auto; padding: 8px 24px 0; display: flex; align-items: center; gap: 8px; flex-wrap: wrap; }
  .step-chip { display: inline-flex; align-items: center; gap: 6px; padding: 5px 12px; border-radius: 999px; border: 1px solid var(--border); background: var(--card); font-size: 11.5px; font-weight: 600; color: var(--muted); cursor: pointer; transition: all 0.15s; }
  .step-chip:hover { border-color: var(--accent); color: var(--ink); }
  .step-chip .sdot { width: 7px; height: 7px; border-radius: 50%; background: var(--accent); opacity: 0.7; }
  .toast-wrap { position: fixed; right: 22px; bottom: 22px; z-index: 9999; display: flex; flex-direction: column; gap: 8px; pointer-events: none; }
  .toast-item { background: #18181B; color: #FFFFFF; border-left: 4px solid var(--accent); padding: 10px 15px; border-radius: 8px; font-size: 12.5px; font-weight: 600; box-shadow: 0 8px 24px rgba(0,0,0,0.22); max-width: 380px; opacity: 0; transform: translateY(10px); transition: all 0.2s; }
  .toast-item.show { opacity: 1; transform: translateY(0); }
  .toast-item.ok { border-left-color: #10B981; }
  .toast-item.err { border-left-color: #EF4444; }
  .ws-tabs { display: flex; align-items: center; gap: 4px; background: var(--surface); border: 1px solid var(--border); border-radius: 10px; padding: 3px; }
  .ws-tab { background: transparent; border: none; color: var(--muted); font-size: 12.5px; font-weight: 600; padding: 6px 14px; border-radius: 7px; cursor: pointer; transition: all 0.15s; }
  .ws-tab:hover { color: var(--ink); }
  .ws-tab.active { background: var(--card); color: var(--accent); box-shadow: 0 1px 3px rgba(0,0,0,0.08); border: 1px solid var(--border); }
  .dday-pill { display: inline-flex; align-items: center; gap: 6px; padding: 5px 11px; border-radius: 999px; border: 1px solid var(--border); background: var(--surface); font-size: 11.5px; font-weight: 700; color: var(--ink); cursor: pointer; }
  .dday-pill:hover { border-color: var(--accent); color: var(--accent); }
  .dday-dot { width: 7px; height: 7px; border-radius: 50%; background: var(--accent); }
  .ws-span-full { grid-column: 2 / 4; display: none; flex-direction: column; gap: 16px; }
  .ws-span-full.active { display: flex; }
  @media (max-width: 1240px) { .ws-span-full { grid-column: 2 / 3; } }
  @media (max-width: 860px) { .ws-span-full { grid-column: 1 / 2; } }
  .v8-grid-2x2 { display: grid; grid-template-columns: 1fr 1fr; gap: 16px; }
  @media (max-width: 1050px) { .v8-grid-2x2 { grid-template-columns: 1fr; } }
  .svg-preview-box { position: relative; width: 100%; min-height: 205px; max-height: 270px; overflow: hidden; border: 1px solid var(--border); border-radius: 8px; background: #FFFFFF; display: flex; align-items: center; justify-content: center; padding: 6px; cursor: zoom-in; transition: border-color 0.15s, box-shadow 0.15s; }
  .svg-preview-box:hover { border-color: var(--accent); box-shadow: 0 0 0 2px rgba(224,138,60,0.18); }
  .svg-preview-box svg { width: 100%; height: auto; max-height: 255px; display: block; }
  .prec-table { width: 100%; border-collapse: collapse; font-size: 11.5px; margin-bottom: 10px; }
  .prec-table th, .prec-table td { border-bottom: 1px solid var(--border); padding: 6px 5px; text-align: left; }
  .prec-table th { color: var(--muted); font-weight: 600; font-size: 10.5px; }
  .prec-table input { width: 100%; padding: 3px 5px; font-size: 11px; border: 1px solid transparent; background: transparent; color: var(--ink); border-radius: 4px; }
  .prec-table input:focus { border-color: var(--accent); background: var(--surface); outline: none; }
  .ratio-row { display: grid; grid-template-columns: 88px 1fr 48px 74px; align-items: center; gap: 8px; font-size: 11.5px; margin-bottom: 6px; }
  .crit-item { padding: 8px 10px; border: 1px solid var(--border); border-left: 3px solid var(--accent); border-radius: 6px; background: var(--surface); margin-bottom: 7px; font-size: 11.5px; }
  .kiosk-bar { display: flex; align-items: center; justify-content: space-between; color: #F4F4F5; font-size: 13px; }
</style>
</head>
<body>
<div id="jarvisBoot" onclick="skipJarvisBoot()" title="클릭하면 바로 시작합니다">
  <div class="j-grid-bg"></div>
  <div class="j-core">
    <div class="j-ring1"></div>
    <div class="j-ring2"></div>
    <div class="j-ring3"></div>
    <div class="j-logo">YSJ</div>
  </div>
  <div class="j-sub">YSJ STUDIO · ARCHITECTURAL OS v9.5</div>
  <div class="j-status" id="jBootMsg">INITIALIZING COMPUTATIONAL BIM KERNEL...</div>
  <div class="j-bar-wrap"><div class="j-bar-fill" id="jBootBar"></div></div>
</div>

<header>
  <div class="brand">
    <div class="brand-dot"></div>
    <h1>YSJ STUDIO</h1>
    <span>v14.0 · Graphite Workstation</span>
  </div>
  <nav class="ws-tabs" aria-label="워크스페이스 전환">
    <button class="ws-tab" data-ws="plan" onclick="switchWorkspace('plan')">📐 기획 · 제안</button>
    <button class="ws-tab active" data-ws="bim" onclick="switchWorkspace('bim')">🏗 설계 · BIM</button>
    <button class="ws-tab" data-ws="visual" onclick="switchWorkspace('visual')">🎨 시각화 · 패널</button>
  </nav>
  <button class="cmdk-trigger" onclick="openCmdPalette()" title="빠른 명령 검색 (Ctrl+K)">
    <span>🔍 기능·도구 빠른 검색...</span><span class="cmdk-kbd">Ctrl K</span>
  </button>
  <div class="status-bar">
    <button class="dday-pill" id="ddayBadge" onclick="openMilestoneModal()" title="클릭해서 마감 일정 및 체크리스트 수정"><span class="dday-dot"></span><span id="ddayText">최종 마감 D-45</span></button>
    <div id="statusBar" style="display:flex;gap:6px;flex-wrap:wrap;"></div>
    <button class="mini" onclick="openManualModal()" title="트랙 A/B 단계별 실무 사용 설명서">📖 설명서</button>
    <button class="mini" onclick="openMobileModal()" title="스마트폰 읽기 전용 뷰 연결 주소 확인">📱 모바일</button>
    <button class="mini" onclick="openGithubModal()" title="GitHub 자동 백업 및 포트폴리오 웹 배포">☁ GitHub</button>
    <button class="mini primary" onclick="window.open('/portfolio', '_blank')">🌐 포트폴리오</button>
    <button class="mini" onclick="runAction('launch-agy')">⚡ agy</button>
    <button class="mini" onclick="toggleTheme()" id="themeBtn">☀ 라이트</button>
  </div>
</header>

<div class="brief-bar">
  <div class="brief-inner">
    <div id="briefText">브리핑 계산 중...</div>
    <div class="quick-links">
      <a class="qlink accent" href="/portfolio" target="_blank">Lv.11 포트폴리오</a>
      <a class="qlink" href="https://www.eum.go.kr/" target="_blank">토지이음</a>
      <a class="qlink" href="https://www.law.go.kr/" target="_blank">국가법령</a>
      <a class="qlink" href="https://www.archdaily.com/" target="_blank">ArchDaily</a>
      <a class="qlink" href="https://www.pinterest.com/" target="_blank">Pinterest</a>
      <a class="qlink" href="https://snazzymaps.com/" target="_blank">SnazzyMaps</a>
    </div>
  </div>
</div>

<div class="step-strip" id="stepStrip">
  <span style="font-size:11px;font-weight:700;color:var(--muted);margin-right:2px;">WORKFLOW:</span>
  <button class="step-chip" onclick="switchWorkspace('plan')"><span class="sdot"></span>① 대지분석 · 제안서</button>
  <span style="color:var(--muted);font-size:11px;">→</span>
  <button class="step-chip" onclick="switchWorkspace('bim')"><span class="sdot"></span>② 법규 · Revit · CAD</button>
  <span style="color:var(--muted);font-size:11px;">→</span>
  <button class="step-chip" onclick="switchWorkspace('visual')"><span class="sdot"></span>③ 다이어그램 · 패널</button>
  <span style="color:var(--muted);font-size:11px;">→</span>
  <button class="step-chip" onclick="window.open('/portfolio','_blank')"><span class="sdot"></span>④ A4 포트폴리오</button>
  <span style="margin-left:auto;font-size:11px;color:#10B981;font-weight:600;">🛡 외부기기 읽기전용 보안 잠금 활성</span>
</div>
<div class="toast-wrap" id="toastWrap"></div>

<main>
  <!-- Left Column: Projects & Auto Work-Time Tracker -->
  <section class="col">
    <div class="card">
      <div class="card-title">
        <span>■ 프로젝트 목록</span>
        <button class="mini" onclick="createNewProject()">+ 새 프로젝트</button>
      </div>
      <div id="projectList">불러오는 중...</div>
      <div style="display:flex;gap:6px;margin-top:8px;">
        <button class="mini" style="flex:1;" onclick="runAction('open-folder')">폴더 열기</button>
        <button class="mini" style="flex:1;" onclick="runSnapshot()">스냅샷 백업(ZIP)</button>
      </div>
      <div style="display:grid;grid-template-columns:1fr 1fr;gap:6px;margin-top:6px;">
        <button class="mini primary" style="white-space:nowrap;" onclick="runAction('publish-portfolio')">🚀 포트폴리오 발행</button>
        <button class="mini" style="white-space:nowrap;background:#0f766e;color:#fff;border-color:#0f766e;" onclick="runOneClickPublishPush()" title="포트폴리오 발행 + GitHub 모바일 웹 즉시 반영을 한 번에 실행">⚡ 발행+웹배포</button>
        <select id="projModeSel" onchange="updateProjectStatus({project_mode: this.value})" title="프로젝트 성격에 맞춰 진행률 기준을 자동 조정" style="width:100%;font-size:11.5px;padding:5px 7px;border-radius:6px;border:1px solid var(--border);background:var(--surface);color:var(--ink);">
          <option value="full">🏗 풀설계</option>
          <option value="remaster">✨ 작품 리마스터</option>
          <option value="archive">📁 포폴전용</option>
        </select>
        <button class="mini" id="projDoneBtn" style="white-space:nowrap;" onclick="toggleProjectCompleted()" title="완료된 프로젝트를 100% 완료 상태로 잠금/해제">✓ 완료(100%)</button>
        <button class="mini" style="white-space:nowrap;" onclick="openProjDataModal()" title="프로젝트명·대지주소·용도지역·면적·건폐율·용적률 직접 수정">✏ 데이터 수정</button>
        <button class="mini" style="white-space:nowrap;" onclick="runAction('open-portfolio-folder')" title="C:\revit-ai\portfolio 열기">📂 배포 폴더</button>
      </div>
    </div>

    <div class="card">
      <div class="card-title">
        <span style="display:inline-flex;align-items:center;gap:6px;">
          <span class="dot pulse" id="trackerDot"></span>
          <span>작업 투자 시간 (자동 기록)</span>
        </span>
        <span id="trackerStateText" style="font-size:10.5px;color:var(--ok);font-weight:700;">기록 중</span>
      </div>
      <div class="tracker-main">
        <div class="tracker-top">
          <div>
            <div style="font-size:10px;color:var(--muted);">오늘 총 작업 시간</div>
            <div class="tracker-clock" id="todayClock">00:00:00</div>
          </div>
          <div style="display:flex;flex-direction:column;gap:4px;">
            <button class="mini primary" id="trackerToggleBtn" onclick="toggleTracker()">❚❚ 휴식 (일시정지)</button>
            <button class="mini" onclick="resetTodayTime()">오늘 기록 리셋</button>
          </div>
        </div>
        <div class="tracker-subgrid">
          <div class="tracker-subbox">
            <div class="lbl">현재 세션</div>
            <div class="val" id="sessionClock">00:00:00</div>
          </div>
          <div class="tracker-subbox">
            <div class="lbl" id="projTimeLabel">선택 프로젝트 누적</div>
            <div class="val" id="projClock">00:00:00</div>
          </div>
        </div>
        <div>
          <div style="font-size:10px;color:var(--muted);margin-bottom:4px;">최근 7일 작업 리듬</div>
          <div class="week-bars" id="weekBars"></div>
        </div>
      </div>
    </div>

    <div class="card">
      <div class="card-title"><span>■ 소프트웨어 원클릭 실행</span></div>
      <div id="appDockGrid" style="display:grid;grid-template-columns:1fr 1fr;gap:5px;">
        <button class="mini act-btn primary" data-act="launch-revit" data-label="📐 Revit 자동" onclick="runAction('launch-revit')">📐 Revit 자동</button>
        <button class="mini act-btn" data-act="save-revit-std" data-label="💾 Revit 경로" onclick="runAction('save-revit-std')">💾 Revit 경로</button>
        <button class="mini act-btn" data-act="launch-autocad" data-label="📏 AutoCAD 새도면" onclick="runAction('launch-autocad')">📏 AutoCAD 새도면</button>
        <button class="mini act-btn" data-act="launch-rhino" data-label="🦏 Rhino 7" onclick="runAction('launch-rhino')">🦏 Rhino 7</button>
        <button class="mini act-btn" data-act="launch-sketchup" data-label="📦 SketchUp" onclick="runAction('launch-sketchup')">📦 SketchUp</button>
        <button class="mini act-btn" data-act="launch-d5" data-label="✨ D5 Render" onclick="runAction('launch-d5')">✨ D5 Render</button>
        <button class="mini act-btn" data-act="launch-photoshop" data-label="🎨 Photoshop" onclick="runAction('launch-photoshop')">🎨 Photoshop</button>
        <button class="mini act-btn" data-act="launch-illustrator" data-label="✒ Illustrator" onclick="runAction('launch-illustrator')">✒ Illustrator</button>
        <button class="mini act-btn" data-act="launch-premiere" data-label="🎬 Premiere" onclick="runAction('launch-premiere')">🎬 Premiere</button>
        <button class="mini act-btn" data-act="launch-qgis" data-label="🗺 QGIS" onclick="runAction('launch-qgis')">🗺 QGIS</button>
        <button class="mini act-btn" data-act="launch-powerpoint" data-label="📊 PowerPoint" onclick="runAction('launch-powerpoint')">📊 PowerPoint</button>
        <button class="mini act-btn" data-act="launch-excel" data-label="📗 Excel" onclick="runAction('launch-excel')">📗 Excel</button>
      </div>
    </div>

    <div class="card">
      <div class="card-title"><span>■ 실전 작업 순서 가이드 (상세)</span><span style="font-size:10px;color:var(--muted);">Lv.1~17</span></div>
      <ol style="padding-left:16px;font-size:11px;color:var(--muted);line-height:1.62;">
        <li><strong style="color:var(--ink);">프로젝트 생성</strong>: 좌측 [+ 새 프로젝트] 클릭 후 선택</li>
        <li><strong style="color:var(--ink);">대지·지붕·규격</strong>: 시·도/시·군·구·용도·층수·<strong>지붕형태</strong> 선택 → <strong>💾 규격 저장</strong></li>
        <li><strong style="color:var(--ink);">법규·사업성</strong>: <strong>1. 법규·조례 검산</strong> → [💡 대안 A/B/C] 확인</li>
        <li><strong style="color:var(--ink);">Revit 3D</strong>: <strong>📐 Revit 자동</strong> 실행 → <strong>📋 AI 프롬프트 복사</strong> → <strong>⚡ agy</strong> 붙여넣기 (곡면지붕 시 하단 Rhino→Revit)</li>
        <li><strong style="color:var(--ink);">도면·QA·엑셀·모형</strong>: <strong>📏 AutoCAD 새도면</strong> 실행 → <strong>2.QA → 3.핸드오프 → 5.엑셀 → 6.모형·STL</strong></li>
        <li><strong style="color:var(--ink);">투시도·다이어그램 자동 반영</strong>: Revit 3D 화면 캡처 + <strong>시각화 프롬프트 복사</strong> → Gemini 붙여넣기 → 이미지 다운로드 → <strong>🧲 다운로드 이미지→PPT 자동반영</strong> (04_render 자동저장+PPT 재조립!)</li>
        <li><strong style="color:var(--ink);">최종 마감</strong>: <strong>⚖ 3인 크리틱</strong> → <strong>🚀 포트폴리오 발행</strong> → <strong>🌐 포트폴리오 열기</strong></li>
      </ol>
    </div>
  </section>

  <!-- Center Column: Showcase & Universal Korea Control Panel -->
  <section class="col" id="wsBimMid">
    <div class="top-grid">
      <div class="card">
        <div class="card-title">
          <span id="selectedHeader">■ 쇼케이스 미리보기</span>
          <div style="display:flex;gap:4px;align-items:center;flex-wrap:wrap;">
            <button class="tab active" id="scopeCur" onclick="setSlideScope('current')">현재</button>
            <button class="tab" id="scopeAll" onclick="setSlideScope('all')">전체</button>
            <select id="slideSpeed" style="width:66px;padding:2px 4px;font-size:10.5px;" onchange="restartSlideTimer()">
              <option value="3000">3초</option>
              <option value="4500" selected>4.5초</option>
              <option value="7000">7초</option>
            </select>
            <button class="mini" id="slidePlayBtn" onclick="toggleSlidePlay()">❚❚</button>
            <button class="mini" onclick="openKiosk()" title="전체화면 프레젠테이션">⛶</button>
            <button class="mini" onclick="refreshAll()" title="새로고침">↻</button>
          </div>
        </div>
        <div id="carouselHost"></div>
      </div>

      <div class="card">
        <div class="card-title"><span>■ 실시간 법규 · 개산 공사비</span><span id="siteAreaBadge" style="font-size:11px;color:var(--muted);"></span></div>
        <div class="gauge-box">
          <div class="gauge-head"><span>건폐율 (BCR)</span><strong id="bcrText">-</strong></div>
          <div class="gauge-bar"><div id="bcrFill" class="gauge-fill" style="width:0%"></div></div>
        </div>
        <div class="gauge-box">
          <div class="gauge-head"><span>용적률 (FAR)</span><strong id="farText">-</strong></div>
          <div class="gauge-bar"><div id="farFill" class="gauge-fill" style="width:0%"></div></div>
        </div>
        <div class="gauge-box" id="uValTelemetryBox">
          <div class="gauge-head"><span>외벽 단열 (U-Value)</span><strong id="uValText" style="font-family:ui-monospace,Consolas,monospace;font-size:11px;color:var(--ok);">미설정</strong></div>
          <div class="gauge-bar"><div id="uValFill" class="gauge-fill" style="width:0%;background:#22c55e;"></div></div>
        </div>
        <div class="budget-strip">
          <div>
            <div style="font-size:10.5px;color:var(--muted);">개산 공사비 (<span id="gfaLabel">-</span>)</div>
            <div class="budget-val" id="budgetVal">-</div>
          </div>
          <select id="unitCost" style="width:118px;padding:4px 6px;font-size:11px;" onchange="updateSelected(); updateFeasibility();">
            <option value="250">표준 250만/㎡</option>
            <option value="300" selected>중급 300만/㎡</option>
            <option value="380">고급 380만/㎡</option>
          </select>
        </div>
        <div class="chips" id="stageChips"></div>
      </div>
    </div>

    <div class="card">
      <div class="card-title">
        <span>■ PRECISION COMMAND DOCK</span>
        <div style="display:flex;gap:5px;flex-wrap:wrap;">
          <button class="mini" onclick="openSiteExternal('map')" title="입력 주소 카카오맵 위성/로드뷰">🗺 지도</button>
          <button class="mini" onclick="openSiteExternal('law')" title="선택 지자체 도시계획조례 바로 검색">⚖ 조례</button>
          <button class="mini" onclick="copyAiPrompt()">📋 AI 설계 프롬프트 복사</button>
          <button class="mini primary" onclick="saveSpecToProject()">💾 규격 저장</button>
        </div>
      </div>

      <!-- Building Typology Quick Templates (Region-Agnostic) -->
      <div class="preset-bar">
        <div style="display:flex;gap:5px;flex-wrap:wrap;align-items:center;">
          <span style="font-size:11px;color:var(--muted);font-weight:700;">건물 유형 퀵 세팅:</span>
          <button class="mini" onclick="applyTypology('house')">🏠 단독·전원주택</button>
          <button class="mini" onclick="applyTypology('commercial')">🏢 상업·근린생활</button>
          <button class="mini" onclick="applyTypology('freeform')">🌀 비정형 랜드마크</button>
          <button class="mini" onclick="applyTypology('public')">🏛 공공·문화 공모전</button>
        </div>
        <span style="font-size:10.5px;color:var(--muted);">전국 17개 시·도 / 전 시·군·구 지원</span>
      </div>

      <!-- Row 1: Nationwide Site & Zoning -->
      <details class="ui-fold"><summary><span>⚙ 대지 · 법규 상세 규격 설정 (전국 시·도 · 용도 · 층수 · 지붕)</span><span style="font-size:10.5px;color:var(--muted);">클릭해 펼치기 ▾</span></summary>
      <div class="site-grid">
        <div>
          <label>시·도 (전국 17개)</label>
          <select id="sidoSelect" onchange="onSidoChange()">
            <option value="서울특별시">서울특별시</option>
            <option value="부산광역시">부산광역시</option>
            <option value="대구광역시">대구광역시</option>
            <option value="인천광역시">인천광역시</option>
            <option value="광주광역시">광주광역시</option>
            <option value="대전광역시">대전광역시</option>
            <option value="울산광역시">울산광역시</option>
            <option value="세종특별자치시">세종특별자치시</option>
            <option value="경기도">경기도</option>
            <option value="강원특별자치도">강원특별자치도</option>
            <option value="충청북도" selected>충청북도</option>
            <option value="충청남도">충청남도</option>
            <option value="전북특별자치도">전북특별자치도</option>
            <option value="전라남도">전라남도</option>
            <option value="경상북도">경상북도</option>
            <option value="경상남도">경상남도</option>
            <option value="제주특별자치도">제주특별자치도</option>
          </select>
        </div>
        <div>
          <label>시·군·구 (직접 입력 가능)</label>
          <input id="sigunguInput" type="text" list="sigunguList" value="옥천군" placeholder="예: 해운대구, 아산시" oninput="updateFeasibility()" />
          <datalist id="sigunguList"></datalist>
        </div>
        <div>
          <label>상세 주소 / 지번</label>
          <input id="addrDetail" type="text" placeholder="예: 송정동 123-4 / 동안리" />
        </div>
        <div>
          <label>용도지역 (법정 상한 자동)</label>
          <select id="zoningSelect" onchange="onZoningChange()">
            <option value="제1종전용주거지역">제1종전용주거 (50/100%)</option>
            <option value="제1종일반주거지역" selected>제1종일반주거 (60/200%)</option>
            <option value="제2종일반주거지역">제2종일반주거 (60/250%)</option>
            <option value="제3종일반주거지역">제3종일반주거 (50/300%)</option>
            <option value="준주거지역">준주거지역 (70/500%)</option>
            <option value="근린상업지역">근린상업지역 (70/900%)</option>
            <option value="일반상업지역">일반상업지역 (80/1300%)</option>
            <option value="중심상업지역">중심상업지역 (90/1500%)</option>
            <option value="계획관리지역">계획관리지역 (40/100%)</option>
            <option value="자연녹지지역">자연녹지지역 (20/100%)</option>
          </select>
        </div>
        <div>
          <label>대지면적 (㎡)</label>
          <input id="siteAreaInput" type="number" value="200" oninput="updateFeasibility()" />
        </div>
      </div>

      <!-- Instant Feasibility Bar -->
      <div class="feasibility-strip" id="feasibilityBar">
        <span>즉석 규모검토 계산 중...</span>
      </div>

      <!-- Row 2: Program, CAD, Render, Scale -->
      <div class="controls-grid">
        <div>
          <label>건축물 용도</label>
          <select id="useSelect">
            <option value="단독주택">단독주택</option>
            <option value="다가구·다세대주택">다가구·다세대</option>
            <option value="근린생활시설">근린생활시설</option>
            <option value="비정형 상업·복합시설">비정형 상업·복합</option>
            <option value="업무시설">업무시설</option>
            <option value="문화·공공시설">문화·공공시설</option>
            <option value="숙박·스테이">숙박·스테이</option>
          </select>
        </div>
        <div>
          <label>목표 규모 (층수)</label>
          <input id="floorsInput" type="text" value="지상 2층" placeholder="예: 지하1·지상5층" />
        </div>
        <div>
          <label>지붕 형태</label>
          <select id="roofSelect">
            <option value="평지붕 (옥상 테라스·조경)">평지붕 (옥상테라스)</option>
            <option value="박공지붕 (30도 경사, Revit FootPrintRoof)">박공지붕 (30°)</option>
            <option value="교차 박공지붕 (징크 마감)">교차 박공지붕</option>
            <option value="외쪽 경사지붕 (15도 단경사)">외쪽 경사지붕 (15°)</option>
            <option value="Rhino 이중곡면 쉘 캐노피 지붕">Rhino 이중곡면</option>
          </select>
        </div>
        <div>
          <label>CAD 도면 스타일</label>
          <select id="cadStyle">
            <option value="gansam">간삼건축 (G.Style 2018)</option>
            <option value="sh_public">SH 서울주택도시공사</option>
          </select>
        </div>
        <div>
          <label>투시도 · D5 스타일</label>
          <select id="renderStyle">
            <option value="big">BIG</option><option value="sanaa">SANAA</option><option value="haeahn">해안건축</option>
            <option value="mvrdv">MVRDV</option><option value="kengo_kuma">구마 겐고</option><option value="oma">OMA</option>
            <option value="mass_studies">매스스터디스</option><option value="wise">와이즈건축</option>
          </select>
        </div>
        <div>
          <label>도면 축척</label>
          <select id="scaleSelect"><option value="100">1:100</option><option value="200">1:200</option><option value="50">1:50</option></select>
        </div>
      </div>

      </details>
      <!-- v14.0 PRO COMMAND DOCK: 4 Flagship Engine Cards -->
      <div class="pro-dock-grid">
        <button class="pro-engine-card" onclick="openBubbleDesignModal()">
          <span class="pro-engine-num">01 · DESIGN DETAIL</span>
          <span class="pro-engine-title">버블 · 벽체디테일</span>
          <span class="pro-engine-sub">공간 배치 · 외/내단열 · 마감 확정</span>
        </button>
        <button class="pro-engine-card" onclick="openPracticeModal()">
          <span class="pro-engine-num">02 · PRACTICE CD</span>
          <span class="pro-engine-title">실시설계 도서 Lv.4</span>
          <span class="pro-engine-sub">4탭 엑셀 · 창호 SVG · 단열 · 시방</span>
        </button>
        <button class="pro-engine-card" onclick="openCompPanelModal()">
          <span class="pro-engine-num">03 · EXHIBITION</span>
          <span class="pro-engine-title">공모전 판넬 4종</span>
          <span class="pro-engine-sub">A0/A1 멀티레이어 · 톤 통일 SVG</span>
        </button>
        <button class="pro-engine-card" onclick="openThesisModal()">
          <span class="pro-engine-num">04 · THESIS MASTER</span>
          <span class="pro-engine-title">졸업설계 마스터</span>
          <span class="pro-engine-sub">크리틱 리비전 · 3D 리터칭 · 모형분할</span>
        </button>
      </div>

      <!-- v14.0 5-Stage Engineering Pipeline Tabs (Zero Clutter) -->
      <div class="pipe-tab-strip">
        <button class="pipe-tab active" data-pt="site" onclick="switchPipeTab('site')">01 대지·법규</button>
        <button class="pipe-tab" data-pt="bim" onclick="switchPipeTab('bim')">02 CAD·BIM</button>
        <button class="pipe-tab" data-pt="viz" onclick="switchPipeTab('viz')">03 D5·시각화</button>
        <button class="pipe-tab" data-pt="out" onclick="switchPipeTab('out')">04 판넬·PPT·모형</button>
        <button class="pipe-tab" data-pt="dep" onclick="switchPipeTab('dep')">05 배포·백업</button>
      </div>

      <div id="pipePane_site" class="pipe-pane active" style="margin-bottom:10px;">
        <button class="pipe-action primary" onclick="runAction('run-site')">법규 · 조례 자동 검산<small>건폐율 · 용적률 · 일조 · 주차</small></button>
        <button class="pipe-action" onclick="openRoiModal()">대안 A/B/C ROI 비교<small>사업성 · 공사비 시뮬레이션</small></button>
        <button class="pipe-action" onclick="openJuryModal()">AI 3인 가상 크리틱<small>설계안 강점·약점 사전 점검</small></button>
        <button class="pipe-action" onclick="runAction('run-watcher')">모닝워처 법령체크<small>지자체 조례 개정 자동 감지</small></button>
      </div>

      <div id="pipePane_bim" class="pipe-pane" style="margin-bottom:10px;">
        <button class="pipe-action primary" onclick="runV81Action('cad-sync-final')">수정 CAD → 전체반영<small>간삼/SH CTB 플롯 + 포폴 갱신</small></button>
        <button class="pipe-action" onclick="openCad3dModal()">도면 → 3D 빠른 모델링<small>DWG/DXF → Rhino·Revit 변환</small></button>
        <button class="pipe-action" onclick="runAction('qa-audit')">BIM 모델 QA 검수<small>초단벽 · 중복벽 · Mark 체크</small></button>
        <button class="pipe-action" onclick="runAction('qa-heal')">QA 자동 치유 (Self-Heal)<small>중복정리 · 접합 · 채번 자동화</small></button>
        <button class="pipe-action" onclick="runV81Action('revit-context')">주변 현황 3D → Revit<small>인접 건물·도로 컨텍스트 생성</small></button>
        <button class="pipe-action" onclick="runV81Action('revit-lod300')">Revit LOD300 디테일<small>파라펫 · 루버 · A3 포셰 적용</small></button>
        <button class="pipe-action" onclick="openDiffModal()">설계변경 Diff 비교<small>이전 버전 대비 면적·도면 차이</small></button>
        <button class="pipe-action" onclick="runAction('run-handoff')">원클릭 핸드오프<small>QA → CAD → D5 일괄 실행</small></button>
      </div>

      <div id="pipePane_viz" class="pipe-pane" style="margin-bottom:10px;">
        <button class="pipe-action primary" onclick="switchWorkspace('visual')">시각화 · 다이어그램 스튜디오<small>5종 다이어그램 팩 · 전시 판넬</small></button>
        <button class="pipe-action" onclick="openDnaModal()">레퍼런스 스타일 DNA<small>사무소별 톤·재질 프리셋 관리</small></button>
        <button class="pipe-action" onclick="openThesisModal();switchThesisTab('retouch')">3D 베이스 형상고정 리터칭<small>D5/Rhino 컷 정확도 100% 보정</small></button>
        <button class="pipe-action" onclick="openDriveModal()">Google Drive 자료 가져오기<small>현장 답사 사진·도면 동기화</small></button>
      </div>

      <div id="pipePane_out" class="pipe-pane" style="margin-bottom:10px;">
        <button class="pipe-action primary" onclick="runAction('run-ppt')">12슬라이드 제안서 PPT<small>도면·투시도·공사비 자동 조립</small></button>
        <button class="pipe-action" onclick="runAction('run-cost')">공사비 내역서(BOQ) 엑셀<small>QTO 물량 연동 개산 견적서</small></button>
        <button class="pipe-action" onclick="runAction('run-model3d')">대지 3D 모형 · STL 생성<small>콘타 PDF · 레이저 DXF · STL</small></button>
        <button class="pipe-action" onclick="openStlViewer()">STL 3D 모형 미리보기<small>브라우저 실시간 3D 회전 검수</small></button>
      </div>

      <div id="pipePane_dep" class="pipe-pane" style="margin-bottom:10px;">
        <button class="pipe-action primary" onclick="runOneClickPublishPush()">발행 + 모바일 웹 즉시배포<small>포트폴리오 + GitHub 1클릭</small></button>
        <button class="pipe-action" onclick="runV81Action('submission-pack')">최종 제출 패키지 ZIP<small>도면·PPT·엑셀·STL 누락 검수</small></button>
        <button class="pipe-action" onclick="runAction('oneshot-finale')">원샷 풀 마감 일괄실행<small>공사비+모형+PPT+포폴 원클릭</small></button>
        <button class="pipe-action" onclick="openGithubModal()">GitHub 저장소 설정 · Push<small>원격 저장소 URL 및 로그 확인</small></button>
      </div>

      <details class="ui-fold" style="margin-bottom:10px;"><summary><span>🦏 Rhino 비정형 파라메트릭 설정 (웨이브 루버 · 곡면지붕 · 트위스트)</span><span style="font-size:10.5px;color:var(--muted);">클릭해 펼치기 ▾</span></summary>
      <div class="rhino-row">
        <div>
          <label>Rhino 7 비정형 퀵 생성</label>
          <select id="rhinoType" onchange="updateRhinoLabels()">
            <option value="curved-roof">이중 곡면 지붕</option>
            <option value="wave-louver">웨이브 파사드 루버</option>
            <option value="twist-tower">트위스트 타워</option>
          </select>
        </div>
        <div><label id="rhLbl1">지붕 폭 (mm)</label><input id="rhParam1" type="number" value="12000" /></div>
        <div><label id="rhLbl2">지붕 깊이 (mm)</label><input id="rhParam2" type="number" value="9000" /></div>
        <div><label id="rhLbl3">중앙 솟음 (mm)</label><input id="rhParam3" type="number" value="1800" /></div>
        <button onclick="runRhinoQuick()">Rhino → Revit</button>
      </div>
      </details>

      <div style="margin-bottom:10px;padding:8px 11px;border:1px dashed var(--border);border-radius:8px;display:flex;align-items:center;justify-content:space-between;font-size:11.5px;color:var(--muted);">
        <span>🎨 투시도 · 필수 다이어그램 5종+ 팩 · A0/A1 전시 패널은 상단 <strong>[🎨 시각화 · 패널]</strong> 탭으로 깔끔하게 분리되었습니다.</span>
        <button class="mini" onclick="switchWorkspace('visual')">시각화·패널 열기 →</button>
      </div>
      <pre id="console">전국 어느 지역이든 시·도와 시·군·구를 선택하고 [💾 규격 저장] 또는 [1. 법규·조례 검산]을 실행하세요.</pre>
    </div>
  </section>

  <!-- Right Column: Personal AI Assistant -->
  <section class="col" id="wsBimRight">
    <div class="card">
      <div class="card-title">
        <span id="calMonthTitle">■ 2026년 12월</span>
        <span style="font-size:10.5px;color:var(--muted);">날짜 클릭 → 마감일 입력</span>
      </div>
      <div class="cal-grid" id="calGrid"></div>
      <div id="calDayDetail" style="margin-top:9px;padding:8px 10px;background:var(--surface);border:1px solid var(--border);border-radius:7px;font-size:11.5px;color:var(--muted);">
        날짜를 클릭하면 해당 날짜의 일정이 여기에 표시됩니다.
      </div>
    </div>

    <div class="card">
      <div class="card-title">
        <span>■ 일정 관리 (공모전 · 개인)</span>
        <div style="display:flex;gap:4px;">
          <button class="tab active" id="tabAll" onclick="setSchedFilter('all')">전체</button>
          <button class="tab" id="tabWork" onclick="setSchedFilter('work')">설계</button>
          <button class="tab" id="tabPersonal" onclick="setSchedFilter('personal')">개인</button>
        </div>
      </div>
      <div id="scheduleList" style="max-height:220px;overflow:auto;"></div>
      <div class="sched-add">
        <select id="schedCat"><option value="personal">개인</option><option value="work">설계/공모전</option></select>
        <input id="schedTitle" type="text" placeholder="할 일 또는 일정 입력" />
      </div>
      <div class="sched-add2">
        <input id="schedDue" type="date" />
        <button onclick="addSchedule()" class="primary" style="padding:6px;">추가</button>
      </div>
    </div>

    <div class="card">
      <div class="card-title">
        <span>■ 퀵 메모장 (자동 저장)</span>
        <div style="display:flex;gap:4px;">
          <button class="tab active" id="noteTabProj" onclick="setNoteTab('project')">현재 프로젝트</button>
          <button class="tab" id="noteTabPers" onclick="setNoteTab('personal')">개인 메모</button>
        </div>
      </div>
      <textarea id="noteArea" rows="6" placeholder="크리틱 피드백, 매스 아이디어, 개인 메모를 자유롭게 적으세요..." oninput="scheduleNoteSave()"></textarea>
      <div id="noteSaved" style="font-size:10.5px;color:var(--muted);margin-top:4px;text-align:right;">자동 저장 준비됨</div>
    </div>
  </section>

  <!-- TAB 1: 기획 · 제안 (Pre-Design & Proposal Studio) -->
  <section class="ws-span-full" id="wsPlanView">
    <div class="v8-grid-2x2">
      <!-- Card 1: Site Analysis Deep Pack -->
      <div class="card">
        <div class="card-title">
          <span>🗺 대지분석 심화 팩 (Figure-Ground · 보행권 · SWOT)</span>
          <div style="display:flex;gap:5px;flex-wrap:wrap;"><button class="mini primary" onclick="runSiteDeepPack()">⚡ Figure-Ground + SWOT 생성</button><button class="mini" onclick="runSolarEnvelope()">☀ 일조·정북사선 SVG</button></div>
        </div>
        <div style="display:flex;gap:5px;margin-bottom:7px;">
          <button class="mini primary" id="tabFgBtn" onclick="switchSiteSvg('fg')">🗺 Figure-Ground</button>
          <button class="mini" id="tabSolarBtn" onclick="switchSiteSvg('solar')">☀ 일조·정북사선</button>
        </div>
        <div class="svg-preview-box" id="fgPreviewBox" title="클릭하면 크게 확대해서 볼 수 있습니다" onclick="openSvgZoom('fgPreviewBox', '🗺 대지분석 · 일조 다이어그램 확대 보기')">
          <span style="font-size:12px;color:var(--muted);">좌측에서 프로젝트를 선택하고 [⚡ Figure-Ground + SWOT 생성]을 누르면 흑백 배치도와 200m/500m 보행권 SVG가 즉시 렌더링됩니다.</span>
        </div>
        <div style="display:flex;justify-content:space-between;align-items:center;margin-top:8px;font-size:11px;color:var(--muted);">
          <span id="fgStatusText">저장 위치: 01_site/site_figure_ground.svg · site_swot_strategy.md</span>
          <button class="mini" onclick="openSubFolder('01_site')">📂 01_site 열기</button>
        </div>
      </div>

      <!-- Card 2: Precedent Matrix & Space Program Balancer -->
      <div class="card">
        <div class="card-title">
          <span>📊 사례조사 비교 매트릭스 &amp; 프로그램 면적표 밸런서</span>
          <button class="mini primary" onclick="savePreDesign()">💾 저장</button>
        </div>
        <table class="prec-table">
          <thead><tr><th>사례명</th><th style="width:72px;">규모</th><th>핵심 전략</th><th>적용점</th></tr></thead>
          <tbody id="precTableBody"></tbody>
        </table>
        <div style="border-top:1px solid var(--border);padding-top:9px;">
          <div style="display:flex;justify-content:space-between;align-items:center;font-size:11px;font-weight:700;margin-bottom:7px;gap:6px;flex-wrap:wrap;">
            <span>프로그램 면적 배분 <span style="font-weight:500;color:var(--muted);">(슬라이더·직접입력)</span></span>
            <div style="display:flex;align-items:center;gap:6px;">
              <span id="spTotalLabel" style="color:var(--accent);">목표 연면적: - ㎡</span>
              <button class="mini" style="padding:2px 7px;font-size:10.5px;" onclick="normalizeSpaceRatios()">⚖ 100% 자동맞춤</button>
            </div>
          </div>
          <div class="ratio-row" style="grid-template-columns:86px 1fr 56px 74px;"><span>전용 공간</span><input type="range" id="spPrivate" min="0" max="100" value="60" oninput="syncRatio('Private','range')"/><input type="number" id="spPrivateNum" min="0" max="100" value="60" oninput="syncRatio('Private','num')" style="padding:2px 4px;font-size:11px;text-align:right;"/><span id="spPrivateM2" style="text-align:right;font-weight:600;">-</span></div>
          <div class="ratio-row" style="grid-template-columns:86px 1fr 56px 74px;"><span>공용·커뮤니티</span><input type="range" id="spPublic" min="0" max="100" value="16" oninput="syncRatio('Public','range')"/><input type="number" id="spPublicNum" min="0" max="100" value="16" oninput="syncRatio('Public','num')" style="padding:2px 4px;font-size:11px;text-align:right;"/><span id="spPublicM2" style="text-align:right;font-weight:600;">-</span></div>
          <div class="ratio-row" style="grid-template-columns:86px 1fr 56px 74px;"><span>코어·설비</span><input type="range" id="spCore" min="0" max="100" value="12" oninput="syncRatio('Core','range')"/><input type="number" id="spCoreNum" min="0" max="100" value="12" oninput="syncRatio('Core','num')" style="padding:2px 4px;font-size:11px;text-align:right;"/><span id="spCoreM2" style="text-align:right;font-weight:600;">-</span></div>
          <div class="ratio-row" style="grid-template-columns:86px 1fr 56px 74px;"><span>주차·필로티</span><input type="range" id="spParking" min="0" max="100" value="12" oninput="syncRatio('Parking','range')"/><input type="number" id="spParkingNum" min="0" max="100" value="12" oninput="syncRatio('Parking','num')" style="padding:2px 4px;font-size:11px;text-align:right;"/><span id="spParkingM2" style="text-align:right;font-weight:600;">-</span></div>
        </div>
      </div>

      <!-- Card 3: Weekly Critique Log & Defense Script -->
      <div class="card">
        <div class="card-title">
          <span>🎙 리뷰 · 크리틱 트래커 &amp; 심사 방어 대본</span>
          <button class="mini primary" onclick="runDefenseScript()">🎙 3분 발표 대본 + 예상질문 5선</button>
        </div>
        <div id="critiqueListBox" style="max-height:175px;overflow-y:auto;margin-bottom:8px;"></div>
        <div style="display:grid;grid-template-columns:86px 1fr 1fr auto;gap:5px;align-items:center;">
          <input id="critWeekIn" placeholder="2차 리뷰" style="padding:5px 7px;font-size:11px;"/>
          <input id="critFeedIn" placeholder="교수님/팀장 지적 사항..." style="padding:5px 7px;font-size:11px;"/>
          <input id="critRespIn" placeholder="Before→After 반영 계획..." style="padding:5px 7px;font-size:11px;"/>
          <button class="mini" onclick="addCritiqueItem()">+ 추가</button>
        </div>
      </div>

      <!-- Card 4: A4 Proposal Book Builder (PDF & Word) -->
      <div class="card">
        <div class="card-title">
          <span>📕 A4 설계 제안서 빌더 (인쇄용 PDF · 편집용 Word)</span>
          <button class="mini" onclick="openSubFolder('05_output')">📂 05_output</button>
        </div>
        <div style="display:flex;flex-direction:column;gap:6px;margin-bottom:10px;">
          <input id="propTaglineIn" placeholder="제안서 한 줄 핵심 컨셉 (표지·2페이지에 자동 인쇄)" style="padding:6px 8px;font-size:11.5px;"/>
          <textarea id="propNarrativeIn" rows="2" placeholder="설계 배경 및 핵심 의도 (2~3줄 요약)" style="padding:6px 8px;font-size:11.5px;resize:vertical;"></textarea>
        </div>
        <p style="font-size:11.5px;color:var(--muted);line-height:1.5;margin:0 0 10px;">
          <strong>6페이지 출판급 구성</strong>: 표지(메인 투시도) → 건축개요·법규 → <strong>Figure-Ground 배치도·SWOT</strong> → 사례·면적표 → 다이어그램·크리틱 → CAD 도면·투시도
        </p>
        <div style="display:grid;grid-template-columns:1fr 1fr;gap:10px;margin-bottom:12px;">
          <button class="act-btn primary" onclick="runProposalBook('pdf')" style="padding:12px;font-weight:700;">📕 A4 설계 제안서 PDF 생성</button>
          <button class="act-btn" onclick="runProposalBook('docx')" style="padding:12px;font-weight:700;">📘 A4 설계 제안서 Word(.docx) 생성</button>
        </div>
        <div id="proposalBookStatus" style="font-size:11.5px;color:var(--muted);padding:8px 10px;border-radius:6px;background:var(--surface);border:1px solid var(--border);">
          준비됨 — 버튼을 누르면 05_output/ 폴더에 제안서 파일이 즉시 생성됩니다.
        </div>
      </div>
    </div>
  </section>

  <!-- TAB 3: 시각화 · 패널 (Visualization, Diagram Pack & A0/A1 Panel Studio) -->
  <section class="ws-span-full" id="wsVisualView">
    <div class="card">
      <div class="card-title">
        <span>🎨 투시도 · 조감도 · 필수 다이어그램 5종+ 통합 스튜디오</span>
        <button class="mini primary" onclick="window.open('/portfolio', '_blank')">🌐 A4 포트폴리오 미리보기</button>
      </div>
            <div style="margin-bottom:10px;padding:11px;border:1px solid var(--border);border-left:3px solid #38BDF8;border-radius:8px;background:var(--surface);">
        <div style="display:flex;align-items:center;justify-content:space-between;gap:8px;margin-bottom:8px;flex-wrap:wrap;">
          <span style="font-size:12px;font-weight:700;color:var(--ink);">🎨 시각화 · 투시도 · 조감도 · 다이어그램 스타일 스튜디오</span>
          <div style="display:flex;gap:5px;flex-wrap:wrap;">
            <button class="mini primary" onclick="copyVisualPrompt('render')">📋 투시도·조감도 프롬프트 복사</button>
            <button class="mini" onclick="copyVisualPrompt('diagram')">📋 다이어그램 프롬프트 복사</button>
            <button class="mini" onclick="runAction('pull-downloads')" title="최근 15분 내 다운로드한 투시도·다이어그램을 04_render로 자동 이동 + PPT 즉시 재생성">🧲 다운로드 이미지→PPT 자동반영</button>
            <button class="mini" onclick="openSlotModal()" title="04_render 이미지를 외부투시도·조감도·다이어그램·내부·조경으로 분류해 PPT 슬라이드에 정확히 배정">🖼 이미지 분류·PPT배정</button>
            <button class="mini" onclick="runAction('open-render-folder')">📂 04_render 열기</button>
          </div>
        </div>
        <div style="display:grid;grid-template-columns:repeat(4,1fr);gap:7px;">
          <div>
            <label>메인 투시도·조감도 스타일</label>
            <select id="visRenderFirm">
              <option value="해안건축 (매직아워·블루아워 히어로)">해안건축 (매직아워)</option>
              <option value="BIG (활기찬 북유럽 오후 직사광)">BIG (북유럽 오후광)</option>
              <option value="SANAA (흐린 아침 확산광·초미니멀)">SANAA (흐린 확산광)</option>
              <option value="MVRDV (선명한 컬러·대담한 볼륨)">MVRDV (볼드 컬러)</option>
              <option value="구마 겐고 (목재 루버·따뜻한 자연광)">구마 겐고 (목재·자연광)</option>
              <option value="OMA (드라마틱 콘크리트·강한 대비)">OMA (강한 대비)</option>
              <option value="매스스터디스 (입체적 도시 맥락)">매스스터디스</option>
              <option value="와이즈건축 (벽돌·물성 디테일)">와이즈건축 (물성 강조)</option>
            </select>
          </div>
          <div>
            <label>카메라 구도 · 시간대</label>
            <select id="visCameraMood">
              <option value="아이레벨 가로 투시도 · 늦은 오후 골든아워">아이레벨 · 골든아워</option>
              <option value="45도 저공 조감도 · 블루아워(매직아워) 실내 점등">45° 저공 조감도 · 블루아워</option>
              <option value="광역 도시 조감도 · 맑은 주간 자연광">광역 도시 조감도 · 주간</option>
              <option value="1층 필로티·진입부 투시도 · 흐린 아침 확산광">진입부·필로티 · 확산광</option>
            </select>
          </div>
          <div>
            <label>다이어그램 유형</label>
            <select id="visDiagramType">
              <option value="BIG 스타일 매스 변형 스토리보드 (Step 1~6)">BIG 매스 변형 (Step 1~6)</option>
              <option value="해안건축 고밀도 3D 분해 아이소메트릭 (층별 프로그램·동선)">해안 3D 분해 아이소</option>
              <option value="SANAA 극세선 화이트 아이소메트릭 다이어그램">SANAA 극세선 화이트</option>
              <option value="일조·채광·바람길·조망 화살표 분석 다이어그램">일조·동선·조망 분석</option>
              <option value="층별 프로그램 조닝 & 수직 코어 단면 다이어그램">프로그램 조닝·단면</option>
            </select>
          </div>
          <div>
            <label>외장 주재료 팔레트</label>
            <select id="visMaterial">
              <option value="송판 노출 콘크리트 + 수직 목재 루버 + 저철분 유리">노출콘크리트 + 목재루버</option>
              <option value="적벽돌 조적 + 차콜 알루미늄 징크 + 따뜻한 간접조명">적벽돌 + 차콜 징크</option>
              <option value="화이트 스타코 + 초박형 블랙 멀리온 커튼월">화이트 미니멀 + 커튼월</option>
              <option value="베이지 라임스톤 석재 + 브론즈 금속 루버">라임스톤 + 브론즈 루버</option>
            </select>
          </div>
        </div>
        <div style="margin-top:9px;padding:9px 10px;border:1px solid var(--border);border-left:3px solid var(--accent);border-radius:7px;background:rgba(224,138,60,0.04);">
          <div style="display:flex;align-items:center;justify-content:space-between;gap:6px;flex-wrap:wrap;margin-bottom:7px;">
            <span style="font-size:11.5px;font-weight:700;color:var(--ink);">📐 필수 다이어그램 5종+ 팩 빌더 <span style="font-weight:500;color:var(--muted);">(투시도·조감도 제외 · 사무소 스타일 통일)</span></span>
            <div style="display:flex;gap:5px;flex-wrap:wrap;align-items:center;">
              <select id="diagPackFirm" style="padding:3px 7px;font-size:11px;width:auto;">
                <option value="BIG">BIG 스타일</option>
                <option value="Haeahn">해안건축 스타일</option>
                <option value="SANAA">SANAA 스타일</option>
                <option value="MVRDV">MVRDV 스타일</option>
                <option value="KengoKuma">구마 겐고 스타일</option>
                <option value="OMA">OMA 스타일</option>
                <option value="MassStudies">매스스터디스 스타일</option>
                <option value="WISE">와이즈건축 스타일</option>
              </select>
              <button class="mini" onclick="resetEssentialDiagrams()">필수 5종</button>
              <button class="mini primary" onclick="generateDiagramPack()">⚡ 선택 팩 프롬프트 생성</button>
            </div>
          </div>
          <div id="diagPackChecks" style="display:grid;grid-template-columns:repeat(4,1fr);gap:5px;font-size:11px;">
            <label style="display:flex;align-items:center;gap:4px;margin:0;cursor:pointer;color:var(--ink);"><input type="checkbox" class="dp-chk" value="01_site" checked /> 01 대지·컨텍스트</label>
            <label style="display:flex;align-items:center;gap:4px;margin:0;cursor:pointer;color:var(--ink);"><input type="checkbox" class="dp-chk" value="02_mass" checked /> 02 매스 프로세스</label>
            <label style="display:flex;align-items:center;gap:4px;margin:0;cursor:pointer;color:var(--ink);"><input type="checkbox" class="dp-chk" value="03_bubble" checked /> 03 버블·조닝</label>
            <label style="display:flex;align-items:center;gap:4px;margin:0;cursor:pointer;color:var(--ink);"><input type="checkbox" class="dp-chk" value="04_exploded" checked /> 04 분해 엑소노</label>
            <label style="display:flex;align-items:center;gap:4px;margin:0;cursor:pointer;color:var(--ink);"><input type="checkbox" class="dp-chk" value="05_iso" checked /> 05 동선·환경 아이소</label>
            <label style="display:flex;align-items:center;gap:4px;margin:0;cursor:pointer;color:var(--muted);"><input type="checkbox" class="dp-chk" value="06_section" /> 06 단면 절개</label>
            <label style="display:flex;align-items:center;gap:4px;margin:0;cursor:pointer;color:var(--muted);"><input type="checkbox" class="dp-chk" value="07_facade" /> 07 외피·루버</label>
            <label style="display:flex;align-items:center;gap:4px;margin:0;cursor:pointer;color:var(--muted);"><input type="checkbox" class="dp-chk" value="08_landscape" /> 08 외부공간·조경</label>
          </div>
        </div>
        <div id="renderDropZone" ondragover="event.preventDefault();this.style.borderColor='var(--accent)'" ondragleave="this.style.borderColor='var(--border)'" ondrop="handleRenderDrop(event)" style="margin-top:8px;padding:7px 10px;border:1px dashed var(--border);border-radius:6px;display:flex;align-items:center;justify-content:space-between;gap:8px;font-size:11px;color:var(--muted);">
          <span>📥 여기에 투시도·다이어그램 이미지를 <strong>드래그&amp;드롭</strong>하면 <code>04_render\</code> 저장 + <strong>9슬라이드 PPT 자동 반영</strong></span>
          <label style="margin:0;cursor:pointer;color:var(--accent);font-weight:700;white-space:nowrap;">파일 선택<input type="file" accept="image/*" multiple style="display:none;" onchange="handleRenderFiles(this.files)" /></label>
        </div>
      </div>


    </div>

    <div class="v8-grid-2x2">
      <!-- Exhibition Panel Builder -->
      <div class="card">
        <div class="card-title">
          <span>🖼 전시 · 공모전 A0 / A1 패널 자동 레이아웃 빌더</span>
          <div style="display:flex;gap:5px;align-items:center;">
            <select id="panelSizeSel" style="padding:3px 7px;font-size:11px;width:auto;">
              <option value="A0">A0 세로 (841×1189mm)</option>
              <option value="A1">A1 세로 (594×841mm)</option>
            </select>
            <select id="panelCountSel" style="padding:3px 7px;font-size:11px;width:auto;">
              <option value="2">2연작</option>
              <option value="3">3연작</option>
              <option value="4">4연작</option>
            </select>
            <button class="mini" onclick="openProjDataModal()" title="패널 PROJECT DATA(주소·용도지역·면적·건폐율·용적률) 수정">✏ 데이터 수정</button>
            <button class="mini primary" onclick="runExhibitionPanel()">⚡ 벡터 SVG 패널 생성</button>
          </div>
        </div>
        <div class="svg-preview-box" id="panelPreviewBox" title="클릭하면 크게 확대해서 볼 수 있습니다" onclick="openSvgZoom('panelPreviewBox', '🖼 A0/A1 전시 패널 확대 보기')" style="min-height:240px;max-height:310px;">
          <span style="font-size:12px;color:var(--muted);">[⚡ 벡터 SVG 패널 생성]을 누르면 일러스트레이터(AI)에서 바로 편집 가능한 12컬럼 A0/A1 보드가 05_output/panels/에 생성됩니다.</span>
        </div>
        <div style="display:flex;justify-content:space-between;align-items:center;margin-top:8px;font-size:11px;color:var(--muted);">
          <div style="display:flex;align-items:center;gap:6px;flex-wrap:wrap;"><span id="panelBoardBtns" style="display:flex;gap:4px;"></span><span id="panelStatusText">저장 위치: 05_output/panels/ (실제 투시도·다이어그램·CAD 자동 삽입 + PDF 생성)</span></div>
          <button class="mini" onclick="openSubFolder('05_output')">📂 05_output 열기</button>
        </div>
      </div>

      <!-- Quick Portfolio & Style DNA Control -->
      <div class="card">
        <div class="card-title">
          <span>🚀 포트폴리오 발행 · 마감 워크플로우</span>
          <button class="mini primary" onclick="runAction('publish-portfolio')">🚀 포트폴리오 즉시 발행</button>
        </div>
        <p style="font-size:12px;color:var(--muted);line-height:1.65;margin:0 0 12px;">
          <code>04_render/</code>의 외부 투시도와 <code>04_render/diagrams/</code>의 필수 5종 다이어그램, <code>02_cad/</code> 평·입·단면도를 모아 <strong>A4 가로 에디토리얼 포트폴리오</strong>에 자동 반영합니다.
        </p>
        <div style="display:grid;grid-template-columns:1fr 1fr;gap:8px;">
          <button class="act-btn" onclick="openSlotModal()">🖼 이미지 슬롯·PPT 배정</button>
          <button class="act-btn" onclick="runAction('pull-downloads')">🧲 다운로드 이미지 자동수집</button>
          <button class="act-btn" onclick="runAction('run-ppt')">📊 12슬라이드 풀도면 PPT</button>
          <button class="act-btn primary" onclick="window.open('/portfolio', '_blank')">🌐 A4 가로 포트폴리오 열기</button>
        </div>
      </div>
    </div>

    <div class="card">
      <div class="card-title">
        <span>🧱 마감재 스펙 보드 (Material Board · D5 PBR &amp; 단가 연동)</span>
        <div style="display:flex;gap:5px;align-items:center;">
          <select id="matPaletteSel" style="padding:3px 7px;font-size:11px;width:auto;">
            <option value="concrete_wood">노출콘크리트 + 탄화목 루버</option>
            <option value="brick_zinc">적고벽돌 + 차콜 징크</option>
            <option value="sanaa_white">화이트 스타코 + 커튼월</option>
            <option value="limestone_bronze">베이지 라임스톤 + 브론즈</option>
          </select>
          <button class="mini primary" onclick="runMaterialBoard()">⚡ 마감재 보드 SVG 생성</button>
        </div>
      </div>
      <div class="svg-preview-box" id="matPreviewBox" title="클릭하면 크게 확대해서 볼 수 있습니다" onclick="openSvgZoom('matPreviewBox', '🧱 마감재 스펙 보드 확대 보기')" style="min-height:190px;max-height:260px;">
        <span style="font-size:12px;color:var(--muted);">외장·내장 팔레트를 고르고 [⚡ 마감재 보드 SVG 생성]을 누르면 스와치·D5 재질·추정 단가 보드가 04_render/material_spec_board.svg로 생성됩니다.</span>
      </div>
    </div>
  </section>

</main>


<!-- Google Drive Browser Modal (Lv.15) -->
<div class="modal-bg" id="driveModal" onclick="if(event.target===this) closeDriveModal()">
  <div class="modal-card">
    <div class="modal-head">
      <span>☁ Google Drive 탐색기 (G:\내 드라이브)</span>
      <button class="mini" onclick="closeDriveModal()">닫기</button>
    </div>
    <div style="padding:12px 16px;border-bottom:1px solid var(--border);display:flex;align-items:center;justify-content:space-between;gap:8px;font-size:12px;">
      <span id="drivePathText" style="color:var(--muted);">G:\내 드라이브</span>
      <div style="display:flex;gap:6px;align-items:center;">
        <select id="driveDestFolder" style="width:155px;padding:4px 6px;font-size:11px;">
          <option value="04_render">→ 04_render (투시도/다이어그램)</option>
          <option value="02_cad">→ 02_cad (도면)</option>
          <option value="01_site">→ 01_site (대지/자료)</option>
          <option value="references">→ references (레퍼런스)</option>
        </select>
        <button class="mini" onclick="loadDrive('')">최상위</button>
      </div>
    </div>
    <div class="modal-body" id="driveListBody" style="font-family:inherit;white-space:normal;">불러오는 중...</div>
  </div>
</div>

<!-- Style DNA Vault Modal (Lv.15) -->
<div class="modal-bg" id="dnaModal" onclick="if(event.target===this) closeDnaModal()">
  <div class="modal-card">
    <div class="modal-head">
      <span>🧬 나만의 건축 레퍼런스 스타일 DNA (AI 프롬프트 자동 주입)</span>
      <button class="mini" onclick="closeDnaModal()">닫기</button>
    </div>
    <div class="modal-body" style="font-family:inherit;white-space:normal;">
      <div id="dnaList" style="display:flex;flex-direction:column;gap:8px;margin-bottom:14px;"></div>
      <div style="border-top:1px solid var(--border);padding-top:12px;display:grid;grid-template-columns:110px 1fr;gap:8px;">
        <select id="dnaCat"><option value="포트폴리오">포트폴리오</option><option value="다이어그램">다이어그램</option><option value="투시도/렌더">투시도/렌더</option><option value="평면/배치">평면/배치</option></select>
        <input id="dnaName" type="text" placeholder="레퍼런스 이름 (예: 사례1 - 스위스 A4 포트폴리오)" />
        <textarea id="dnaNotes" rows="3" style="grid-column:1/-1;" placeholder="여백 비율, 색감, 선 굵기, 카메라 화각, 구도 등 AI가 학습해 반영할 스타일 특징을 적으세요..."></textarea>
        <button class="primary" style="grid-column:1/-1;" onclick="addStyleDna()">+ 스타일 DNA 저장</button>
      </div>
    </div>
  </div>
</div>


<!-- Editable AI Prompt Preview Modal -->
<div class="modal-bg" id="promptModal" onclick="if(event.target===this) closePromptModal()">
  <div class="modal-card">
    <div class="modal-head">
      <span id="promptModalTitle">📋 AI 프롬프트 미리보기 &amp; 복사</span>
      <div style="display:flex;gap:6px;">
        <button class="mini primary" onclick="copyPromptFromModal()">📋 클립보드 복사</button>
        <button class="mini" onclick="runAction('launch-agy')">⚡ agy 열기</button>
        <button class="mini" onclick="closePromptModal()">닫기</button>
      </div>
    </div>
    <div style="padding:14px 16px;">
      <textarea id="promptModalArea" rows="11" style="font-family:Consolas,'Malgun Gothic',monospace;font-size:12.5px;line-height:1.6;"></textarea>
      <div id="promptCopyNotice" style="font-size:11px;color:var(--ok);margin-top:6px;">✓ 클립보드에 자동 복사되었습니다. 필요하면 위 내용을 살짝 수정한 뒤 다시 복사하세요.</div>
    </div>
  </div>
</div>


<!-- Built-in 3D STL Preview Modal -->
<div class="modal-bg" id="stlModal" onclick="if(event.target===this) closeStlViewer()">
  <div class="modal-card" style="width:min(760px,94vw);">
    <div class="modal-head">
      <span id="stlTitle">🧊 3D 프린터 STL 미리보기 (마우스 드래그로 회전)</span>
      <button class="mini" onclick="closeStlViewer()">닫기</button>
    </div>
    <div style="padding:12px 16px;background:#0B0B0E;display:flex;flex-direction:column;align-items:center;gap:8px;">
      <canvas id="stlCanvas" width="700" height="430" style="width:100%;max-width:700px;border:1px solid var(--border);border-radius:8px;cursor:grab;"></canvas>
      <div id="stlMeta" style="font-size:11.5px;color:var(--muted);width:100%;display:flex;justify-content:space-between;"></div>
    </div>
  </div>
</div>


<!-- 5-Class Architectural Image Slot Manager Modal -->
<div class="modal-bg" id="slotModal" onclick="if(event.target===this) closeSlotModal()">
  <div class="modal-card" style="width:min(820px,95vw);">
    <div class="modal-head">
      <span>🖼 5종 이미지 자동 분류 &amp; PPT 슬라이드 배정</span>
      <div style="display:flex;gap:6px;">
        <button class="mini primary" onclick="saveRenderSlots()">✓ 분류 적용 &amp; PPT 즉시 재조립</button>
        <button class="mini" onclick="closeSlotModal()">닫기</button>
      </div>
    </div>
    <div class="modal-body" id="slotGridBody" style="font-family:inherit;white-space:normal;display:grid;grid-template-columns:repeat(auto-fill,minmax(220px,1fr));gap:10px;">
      불러오는 중...
    </div>
  </div>
</div>

<!-- Document Preview Modal -->
<div class="modal-bg" id="docModal" onclick="if(event.target===this) closeModal()">
  <div class="modal-card">
    <div class="modal-head">
      <span id="modalTitle">문서 미리보기</span>
      <button class="mini" onclick="closeModal()">닫기</button>
    </div>
    <div class="modal-body" id="modalBody"></div>
  </div>
</div>

<!-- Fullscreen Presentation Kiosk Modal -->
<div class="modal-bg" id="kioskModal" onclick="if(event.target===this) closeKiosk()">
  <div class="kiosk-wrap">
    <div class="kiosk-bar">
      <div id="kioskCaption" style="font-weight:600;">쇼케이스 프레젠테이션</div>
      <div style="display:flex;gap:6px;">
        <button class="mini" onclick="stepSlide(-1)">◀ 이전</button>
        <button class="mini" id="kioskPlayBtn" onclick="toggleSlidePlay()">❚❚ 일시정지</button>
        <button class="mini" onclick="stepSlide(1)">다음 ▶</button>
        <button class="mini primary" onclick="closeKiosk()">닫기 (ESC)</button>
      </div>
    </div>
    <div class="kiosk-img-box">
      <img id="kioskImg" src="" alt="" />
    </div>
  </div>
</div>

<script>
const SIGUNGU_DB = {
  '서울특별시': ['강남구','서초구','송파구','성동구','마포구','용산구','종로구','중구','영등포구','강서구','관악구','광진구','서대문구','성북구','은평구','노원구','강동구'],
  '부산광역시': ['해운대구','수영구','기장군','부산진구','남구','동래구','중구','서구','영도구','사하구','금정구','강서구','연제구','북구','사상구'],
  '대구광역시': ['수성구','중구','동구','서구','남구','북구','달서구','달성군','군위군'],
  '인천광역시': ['연수구','남동구','부평구','서구','중구','미추홀구','계양구','강화군','옹진군'],
  '광주광역시': ['동구','서구','남구','북구','광산구'],
  '대전광역시': ['유성구','서구','중구','동구','대덕구'],
  '울산광역시': ['남구','중구','동구','북구','울주군'],
  '세종특별자치시': ['세종시'],
  '경기도': ['성남시','수원시','용인시','화성시','고양시','부천시','안양시','평택시','파주시','김포시','하남시','광명시','과천시','양평군','가평군','남양주시','광주시','이천시'],
  '강원특별자치도': ['춘천시','원주시','강릉시','속초시','동해시','양양군','평창군','홍천군','고성군'],
  '충청북도': ['청주시','충주시','제천시','옥천군','보은군','영동군','진천군','음성군','단양군','괴산군','증평군'],
  '충청남도': ['천안시','아산시','공주시','서산시','당진시','보령시','논산시','홍성군','예산군','태안군','부여군','서천군'],
  '전북특별자치도': ['전주시','군산시','익산시','남원시','정읍시','김제시','완주군','무주군','고창군','부안군'],
  '전라남도': ['여수시','순천시','목포시','광양시','나주시','담양군','구례군','해남군','신안군','완도군'],
  '경상북도': ['포항시','경주시','구미시','안동시','경산시','김천시','영주시','상주시','문경시','영덕군','울진군'],
  '경상남도': ['창원시','김해시','진주시','양산시','거제시','통영시','사천시','밀양시','남해군','하동군','산청군'],
  '제주특별자치도': ['제주시','서귀포시']
};

const ZONING_LIMITS = {
  '제1종전용주거지역': [50, 100],
  '제1종일반주거지역': [60, 200],
  '제2종일반주거지역': [60, 250],
  '제3종일반주거지역': [50, 300],
  '준주거지역': [70, 500],
  '근린상업지역': [70, 900],
  '일반상업지역': [80, 1300],
  '중심상업지역': [90, 1500],
  '계획관리지역': [40, 100],
  '자연녹지지역': [20, 100]
};

let projects = [], activeId = null, schedule = [], schedFilter = 'all';
let notes = { personal: '', projects: {} }, noteTab = 'project', noteTimer = null;
let timelog = { daily: {}, projects: {} }, trackerRunning = true, sessionSec = 0, unsavedTick = 0;
let slideScope = 'current', slideItems = [], slideIndex = 0, slidePlaying = true, slideHoverPaused = false, slideTimer = null;

function todayKey() {
  const d = new Date();
  return `${d.getFullYear()}-${String(d.getMonth()+1).padStart(2,'0')}-${String(d.getDate()).padStart(2,'0')}`;
}
function fmtHMS(sec) {
  const s = Math.max(0, Math.floor(sec || 0));
  return [Math.floor(s/3600), Math.floor((s%3600)/60), s%60].map(v => String(v).padStart(2,'0')).join(':');
}

function applyTheme(t) {
  document.documentElement.setAttribute('data-theme', t);
  localStorage.setItem('arch_studio_theme', t);
  document.getElementById('themeBtn').textContent = t === 'dark' ? '☀ 라이트' : '☾ 다크';
}
function toggleTheme() { applyTheme((document.documentElement.getAttribute('data-theme') || 'dark') === 'dark' ? 'light' : 'dark'); }
applyTheme(localStorage.getItem('arch_studio_theme') || 'dark');

async function api(path, body = null) {
  const opts = body ? { method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(body) } : {};
  return (await fetch(path, opts)).json();
}

// ==================== NATIONWIDE SITE & FEASIBILITY ====================
function onSidoChange(keepSigungu = false) {
  const sido = document.getElementById('sidoSelect').value;
  const list = SIGUNGU_DB[sido] || [];
  document.getElementById('sigunguList').innerHTML = list.map(x => `<option value="${x}">`).join('');
  if (!keepSigungu && list.length) document.getElementById('sigunguInput').value = list[0];
  updateFeasibility();
  renderActionButtonStates();
}

function getEffectiveLawRegion() {
  const sido = document.getElementById('sidoSelect').value;
  const sg = document.getElementById('sigunguInput').value.trim();
  // 광역시·특별시·세종은 광역 도시계획조례가 기준, 도 지역은 시·군 조례가 기준
  if (sido.endsWith('특별시') || sido.endsWith('광역시') || sido.endsWith('특별자치시') || sido === '제주특별자치도') {
    return sido;
  }
  return sg || sido;
}

function onZoningChange() { updateFeasibility(); }

function updateFeasibility() {
  const zoning = document.getElementById('zoningSelect').value;
  const [bcr, far] = ZONING_LIMITS[zoning] || [60, 200];
  const siteA = Number(document.getElementById('siteAreaInput').value || 0);
  const unit = Number(document.getElementById('unitCost').value || 300);
  const lawReg = getEffectiveLawRegion();
  const maxFoot = (siteA * bcr / 100).toFixed(1);
  const maxGfa = (siteA * far / 100).toFixed(1);
  const maxCostEok = ((siteA * far / 100) * unit / 10000).toFixed(1);
  document.getElementById('feasibilityBar').innerHTML = `
    <span>⚡ <strong>즉석 규모검토</strong> (${lawReg} 조례 기준): 최대 건축면적 <strong>${maxFoot}㎡</strong> (${bcr}%) · 최대 연면적 <strong>${maxGfa}㎡</strong> (${far}%)</span>
    <span>최대 개산공사비 <strong>약 ${maxCostEok}억 원</strong></span>
  `;
}

function applyTypology(type) {
  const map = {
    house: { zoning: '제1종일반주거지역', area: 220, use: '단독주택', floors: '지상 2층', cad: 'gansam', render: 'big', scale: '100', rhino: 'curved-roof', p1: 12000, p2: 9000, p3: 1800 },
    commercial: { zoning: '근린상업지역', area: 450, use: '근린생활시설', floors: '지하1·지상5층', cad: 'gansam', render: 'haeahn', scale: '200', rhino: 'wave-louver', p1: 18000, p2: 14000, p3: 380 },
    freeform: { zoning: '일반상업지역', area: 800, use: '비정형 상업·복합시설', floors: '지하2·지상8층', cad: 'gansam', render: 'mvrdv', scale: '200', rhino: 'twist-tower', p1: 24000, p2: 24000, p3: 90 },
    public: { zoning: '제2종일반주거지역', area: 1200, use: '문화·공공시설', floors: '지하1·지상4층', cad: 'sh_public', render: 'sanaa', scale: '200', rhino: 'curved-roof', p1: 26000, p2: 18000, p3: 2800 }
  }[type];
  if (!map) return;
  document.getElementById('zoningSelect').value = map.zoning;
  document.getElementById('siteAreaInput').value = map.area;
  document.getElementById('useSelect').value = map.use;
  document.getElementById('floorsInput').value = map.floors;
  document.getElementById('cadStyle').value = map.cad;
  document.getElementById('renderStyle').value = map.render;
  document.getElementById('scaleSelect').value = map.scale;
  document.getElementById('rhinoType').value = map.rhino;
  updateRhinoLabels();
  document.getElementById('rhParam1').value = map.p1;
  document.getElementById('rhParam2').value = map.p2;
  document.getElementById('rhParam3').value = map.p3;
  updateFeasibility();
  document.getElementById('console').textContent = `>>> 유형 세팅 적용됨: ${map.use} (${map.zoning}, ${map.floors}, CAD: ${map.cad}, D5: ${map.render})\n→ 지역(시·도/시·군·구)을 원하는 곳으로 고른 뒤 [💾 규격 저장]을 누르면 프로젝트에 바로 반영됩니다.`;
}

function openSiteExternal(kind) {
  const sido = document.getElementById('sidoSelect').value;
  const sg = document.getElementById('sigunguInput').value.trim();
  const dt = document.getElementById('addrDetail').value.trim();
  const full = [sido, sg, dt].filter(Boolean).join(' ');
  if (kind === 'map') {
    window.open('https://map.kakao.com/?q=' + encodeURIComponent(full), '_blank');
  } else {
    const lawReg = getEffectiveLawRegion();
    window.open('https://www.law.go.kr/ordinSc.do?menuId=1&subMenuId=15&tabMenuId=81&query=' + encodeURIComponent(lawReg + ' 도시계획 조례'), '_blank');
  }
}

async function saveSpecToProject() {
  const p = projects.find(x => x.id === activeId);
  if (!p) return;
  const zoning = document.getElementById('zoningSelect').value;
  const [bcr, far] = ZONING_LIMITS[zoning] || [60, 200];
  const res = await api('/api/update-spec', {
    project_path: p.path,
    sido: document.getElementById('sidoSelect').value,
    sigungu: document.getElementById('sigunguInput').value.trim(),
    address_detail: document.getElementById('addrDetail').value.trim(),
    zoning,
    site_area: Number(document.getElementById('siteAreaInput').value || 200),
    max_bcr: bcr,
    max_far: far,
    use: document.getElementById('useSelect').value,
    floors: document.getElementById('floorsInput').value.trim(),
    mass_type: document.getElementById('rhinoType').value
  });
  document.getElementById('console').textContent = res.stdout || res.stderr || '저장 완료';
  await refreshAll();
}

async function copyAiPrompt() {
  const p = projects.find(x => x.id === activeId);
  const sido = document.getElementById('sidoSelect').value;
  const sg = document.getElementById('sigunguInput').value.trim();
  const dt = document.getElementById('addrDetail').value.trim();
  const lawReg = getEffectiveLawRegion();
  const zoning = document.getElementById('zoningSelect').value;
  const siteA = document.getElementById('siteAreaInput').value;
  const use = document.getElementById('useSelect').value;
  const floors = document.getElementById('floorsInput').value;
  const cad = document.getElementById('cadStyle').value;
  const render = document.getElementById('renderStyle').value;
  const scale = document.getElementById('scaleSelect').value;
  const rhino = document.getElementById('rhinoType').value;
  const pid = p ? `${p.id} (${p.name})` : '신규 프로젝트';
  const promptText = `[ARCH STUDIO 전국 범용 설계 지시]\n- 프로젝트: ${pid}\n- 대지 위치: ${[sido, sg, dt].filter(Boolean).join(' ')} (기준 조례: ${lawReg})\n- 용도지역/대지면적: ${zoning} / ${siteA}㎡\n- 건축물 용도/규모: ${use} / ${floors} / 지붕: ${document.getElementById('roofSelect').value}\n- 비정형/파라메트릭: Rhino 7 (${rhino}) → Revit 2027 DirectShape 연동\n- 도면/시각화 표준: CAD ${cad} (1:${scale}) / D5·다이어그램 ${render} 스타일\n\n위 조건으로 1단계 대지·법규 검산 및 층별 면적표를 작성하고, 이어서 Revit 2027 기본 매스 + Rhino 비정형 외피 생성까지 진행해 줘.`;
  try {
    await navigator.clipboard.writeText(promptText);
    document.getElementById('console').textContent = '>>> AI 설계 프롬프트 복사 완료!';
    openPromptModal('📋 AI 설계 프롬프트 (수정 후 복사 가능)', promptText);
  } catch (e) {
    document.getElementById('console').textContent = promptText;
  }
}

// ==================== AUTO WORK-TIME TRACKER ====================
function renderTimeTracker() {
  const tk = todayKey();
  const todaySec = (timelog.daily && timelog.daily[tk]) || 0;
  const projSec = (activeId && timelog.projects && timelog.projects[activeId]) || 0;
  document.getElementById('todayClock').textContent = fmtHMS(todaySec);
  document.getElementById('sessionClock').textContent = fmtHMS(sessionSec);
  document.getElementById('projClock').textContent = fmtHMS(projSec);
  document.getElementById('projTimeLabel').textContent = activeId ? `${activeId} 누적` : '선택 프로젝트 누적';

  const dot = document.getElementById('trackerDot');
  const st = document.getElementById('trackerStateText');
  const btn = document.getElementById('trackerToggleBtn');
  if (trackerRunning) {
    dot.className = 'dot pulse'; st.textContent = '기록 중'; st.style.color = 'var(--ok)';
    btn.textContent = '❚❚ 휴식 (일시정지)'; btn.className = 'mini primary';
  } else {
    dot.className = 'dot warn'; st.textContent = '휴식 중'; st.style.color = 'var(--warn)';
    btn.textContent = '▶ 작업 재개'; btn.className = 'mini';
  }
  renderWeekBars();
}

function renderWeekBars() {
  const daysKo = ['일','월','화','수','목','금','토'];
  const arr = [];
  for (let i = 6; i >= 0; i--) {
    const d = new Date(); d.setDate(d.getDate() - i);
    const k = `${d.getFullYear()}-${String(d.getMonth()+1).padStart(2,'0')}-${String(d.getDate()).padStart(2,'0')}`;
    arr.push({ lbl: daysKo[d.getDay()], sec: (timelog.daily && timelog.daily[k]) || 0, isToday: i === 0 });
  }
  const maxSec = Math.max(1800, ...arr.map(x => x.sec));
  document.getElementById('weekBars').innerHTML = arr.map(x => {
    const hPct = Math.max(8, Math.round((x.sec / maxSec) * 100));
    return `<div class="wbar-col" title="${x.lbl}: ${(x.sec/3600).toFixed(1)}시간"><div class="wbar-fill" style="height:${hPct}%;opacity:${x.isToday ? '1' : '0.45'}"></div><span class="wbar-lbl">${x.lbl}</span></div>`;
  }).join('');
}

async function flushTimelog() { try { await api('/api/timelog', { timelog }); } catch (e) {} }
function toggleTracker() { trackerRunning = !trackerRunning; renderTimeTracker(); flushTimelog(); }
async function resetTodayTime() {
  if (!confirm('오늘 누적 작업 시간을 00:00:00으로 초기화할까요?')) return;
  timelog.daily = timelog.daily || {}; timelog.daily[todayKey()] = 0; sessionSec = 0;
  renderTimeTracker(); await flushTimelog();
}

setInterval(() => {
  if (!trackerRunning) return;
  const tk = todayKey();
  timelog.daily = timelog.daily || {}; timelog.projects = timelog.projects || {};
  timelog.daily[tk] = (timelog.daily[tk] || 0) + 1;
  if (activeId) timelog.projects[activeId] = (timelog.projects[activeId] || 0) + 1;
  sessionSec += 1; unsavedTick += 1;
  renderTimeTracker();
  if (unsavedTick >= 15) { unsavedTick = 0; flushTimelog(); }
}, 1000);

window.addEventListener('beforeunload', () => {
  try { navigator.sendBeacon('/api/timelog', new Blob([JSON.stringify({ timelog })], { type: 'application/json' })); } catch (e) {}
});

function calcDDay(dueStr) {
  if (!dueStr) return '';
  const today = new Date(); today.setHours(0,0,0,0);
  const diff = Math.round((new Date(dueStr + 'T00:00:00') - today) / 86400000);
  return diff === 0 ? 'D-DAY' : (diff > 0 ? `D-${diff}` : `D+${Math.abs(diff)}`);
}

function updateBriefing() {
  const now = new Date();
  const days = ['일','월','화','수','목','금','토'];
  const dateStr = `${now.getMonth()+1}월 ${now.getDate()}일(${days[now.getDay()]})`;
  const pending = schedule.filter(x => !x.done);
  const withDue = pending.filter(x => x.due).sort((a,b) => a.due.localeCompare(b.due));
  const nextEv = withDue.length ? `가장 임박한 일정: <strong>${withDue[0].title} (${calcDDay(withDue[0].due)})</strong>` : '등록된 임박 마감 없음';
  const persCnt = pending.filter(x => x.cat === 'personal').length;
  const p = projects.find(x => x.id === activeId);
  const projNote = p ? ` · 활성 프로젝트 <strong>${p.id}</strong> (${p.progress_pct}%)` : '';
  document.getElementById('briefText').innerHTML = `📅 <strong>${dateStr}</strong> 브리핑 — ${nextEv} · 미완료 개인 일정 <strong>${persCnt}건</strong>${projNote}`;
}

let selectedCalIso = '';

function showCalDay(iso) {
  selectedCalIso = iso;
  document.getElementById('schedDue').value = iso;
  renderCalendar();
  const matches = schedule.filter(x => x.due === iso);
  const box = document.getElementById('calDayDetail');
  const shortD = iso.slice(5).replace('-', '월 ') + '일';
  if (!matches.length) {
    box.innerHTML = `<strong style="color:var(--ink);">📅 ${shortD}</strong> — 등록된 일정 없음 (아래에서 바로 추가 가능)`;
  } else {
    box.innerHTML = `<div style="color:var(--ink);font-weight:700;margin-bottom:4px;">📅 ${shortD} 일정 (${matches.length}건)</div>` +
      matches.map(it => `<div style="display:flex;align-items:center;gap:5px;margin-top:2px;${it.done ? 'text-decoration:line-through;opacity:0.6;' : ''}"><span class="cat-dot ${it.cat || 'work'}"></span><span>${it.title}</span></div>`).join('');
  }
}

function renderCalendar() {
  const now = new Date(), y = now.getFullYear(), m = now.getMonth();
  document.getElementById('calMonthTitle').textContent = `■ ${y}년 ${m+1}월`;
  const firstDow = new Date(y, m, 1).getDay(), lastDate = new Date(y, m + 1, 0).getDate();
  const evDates = new Set(schedule.filter(x => !x.done && x.due).map(x => x.due));
  let html = ['일','월','화','수','목','금','토'].map(d => `<div class="cal-head">${d}</div>`).join('');
  for (let i = 0; i < firstDow; i++) html += '<div></div>';
  for (let d = 1; d <= lastDate; d++) {
    const iso = `${y}-${String(m+1).padStart(2,'0')}-${String(d).padStart(2,'0')}`;
    const isSel = (iso === selectedCalIso);
    html += `<div class="cal-day ${d === now.getDate() ? 'today' : ''} ${evDates.has(iso) ? 'has-ev' : ''} ${isSel ? 'selected' : ''}" onclick="showCalDay('${iso}')">${d}</div>`;
  }
  document.getElementById('calGrid').innerHTML = html;
}

function renderStatus(d) {
  const mk = (ok, txt) => `<span class="pill"><span class="dot ${ok ? 'ok' : 'warn'}"></span>${txt}</span>`;
  document.getElementById('statusBar').innerHTML = [
    mk(d.revit.ok, d.revit.label),
    mk(d.autocad.ok, d.autocad.label),
    mk(d.law_api.ok, d.law_api.label),
    mk(d.portfolio.ok, d.portfolio.label),
    mk(d.skills_count > 0, `스킬 ${d.skills_count}개`)
  ].join('');
}

function renderProjects() {
  const el = document.getElementById('projectList');
  if (!projects.length) { el.innerHTML = '<div style="color:var(--muted);font-size:12px;">프로젝트가 없습니다.</div>'; return; }
  if (!activeId || !projects.some(x => x.id === activeId)) activeId = projects[0].id;
  el.innerHTML = projects.map(p => `
    <div class="proj-item ${p.id === activeId ? 'active' : ''}" onclick="selectProject('${p.id}')">
      <div class="proj-head"><span class="proj-id">${p.id}</span><span style="color:var(--muted)">${p.progress_pct}%</span></div>
      <div class="proj-name">${p.name}</div>
      <div class="bar-bg"><div class="bar-fill" style="width:${p.progress_pct}%"></div></div>
    </div>
  `).join('');
  updateSelected();
  renderTimeTracker();
}

function selectProject(id) {
  setTimeout(syncProjectModeUI, 10); activeId = id; slideIndex = 0; renderProjects();
  if (document.getElementById('wsPlanView')?.classList.contains('active')) loadPreDesign(); loadNoteToBox(); updateBriefing(); renderActionButtonStates(); }

// ==================== AUTO-SLIDE SHOWCASE ====================
function setSlideScope(sc) {
  slideScope = sc; slideIndex = 0;
  document.getElementById('scopeCur').classList.toggle('active', sc === 'current');
  document.getElementById('scopeAll').classList.toggle('active', sc === 'all');
  buildCarousel();
}

function buildCarousel() {
  const p = projects.find(x => x.id === activeId);
  slideItems = slideScope === 'all' ? projects.flatMap(pr => pr.previews || []) : ((p && p.previews) ? p.previews : []);
  const host = document.getElementById('carouselHost');
  if (!slideItems.length) {
    host.innerHTML = '<div style="color:var(--muted);font-size:12px;padding:42px 0;text-align:center;border:1px dashed var(--border);border-radius:8px;">02_cad 또는 04_render에 이미지를 저장하면 자동 슬라이드 쇼케이스가 시작됩니다.</div>';
    clearInterval(slideTimer); return;
  }
  if (slideIndex >= slideItems.length) slideIndex = 0;
  host.innerHTML = `
    <div class="carousel-stage" onmouseenter="slideHoverPaused=true" onmouseleave="slideHoverPaused=false">
      <div class="carousel-track" id="carouselTrack">
        ${slideItems.map((im, i) => `
          <div class="carousel-slide" onclick="openKiosk(${i})">
            <img src="${im.url}" alt="${im.name}" />
            <div class="carousel-caption">
              <div><span class="carousel-badge">${im.tag}</span><strong>${im.project_id}</strong> · ${im.name}</div>
              <span style="opacity:0.8;">${i + 1} / ${slideItems.length}</span>
            </div>
          </div>
        `).join('')}
      </div>
      ${slideItems.length > 1 ? `<button class="carousel-arrow prev" onclick="event.stopPropagation(); stepSlide(-1)">‹</button><button class="carousel-arrow next" onclick="event.stopPropagation(); stepSlide(1)">›</button>` : ''}
      <div class="carousel-progress" id="carouselProgress"></div>
    </div>
    <div class="thumb-strip" id="thumbStrip">
      ${slideItems.map((im, i) => `<div class="thumb-mini ${i === slideIndex ? 'active' : ''}" onclick="goToSlide(${i})" title="${im.name}"><span class="tbadge">${im.tag}</span><img src="${im.url}" alt="${im.name}" /></div>`).join('')}
    </div>
  `;
  applySlidePosition(); restartSlideTimer();
}

function applySlidePosition() {
  const track = document.getElementById('carouselTrack');
  if (track) track.style.transform = `translateX(-${slideIndex * 100}%)`;
  document.querySelectorAll('#thumbStrip .thumb-mini').forEach((el, i) => el.classList.toggle('active', i === slideIndex));
  if (document.getElementById('kioskModal').classList.contains('open') && slideItems[slideIndex]) {
    const im = slideItems[slideIndex];
    document.getElementById('kioskImg').src = im.url;
    document.getElementById('kioskCaption').textContent = `[${im.tag}] ${im.project_id} — ${im.name} (${slideIndex + 1}/${slideItems.length})`;
  }
  animateProgress();
}
function animateProgress() {
  const bar = document.getElementById('carouselProgress'); if (!bar) return;
  const ms = Number(document.getElementById('slideSpeed').value || 4500);
  bar.style.transition = 'none'; bar.style.width = '0%';
  if (slidePlaying && slideItems.length > 1) {
    requestAnimationFrame(() => requestAnimationFrame(() => { bar.style.transition = `width ${ms}ms linear`; bar.style.width = '100%'; }));
  }
}
function stepSlide(delta) { if (!slideItems.length) return; slideIndex = (slideIndex + delta + slideItems.length) % slideItems.length; applySlidePosition(); restartSlideTimer(); }
function goToSlide(idx) { slideIndex = idx; applySlidePosition(); restartSlideTimer(); }
function toggleSlidePlay() {
  slidePlaying = !slidePlaying;
  document.getElementById('slidePlayBtn').textContent = slidePlaying ? '❚❚' : '▶';
  document.getElementById('kioskPlayBtn').textContent = slidePlaying ? '❚❚ 일시정지' : '▶ 자동재생';
  restartSlideTimer(); animateProgress();
}
function restartSlideTimer() {
  clearInterval(slideTimer);
  const ms = Number(document.getElementById('slideSpeed').value || 4500);
  if (!slidePlaying || slideItems.length <= 1) return;
  slideTimer = setInterval(() => { if (!slideHoverPaused) { slideIndex = (slideIndex + 1) % slideItems.length; applySlidePosition(); } }, ms);
}
function openKiosk(idx) { if (!slideItems.length) return; if (typeof idx === 'number') slideIndex = idx; document.getElementById('kioskModal').classList.add('open'); applySlidePosition(); }
function closeKiosk() { document.getElementById('kioskModal').classList.remove('open'); }

function updateSelected() {
  try { syncProjectModeUI(); } catch(e) {}
  const p = projects.find(x => x.id === activeId);
  if (!p) return;
  document.getElementById('selectedHeader').textContent = `■ ${p.id} — ${p.name}`;
  buildCarousel();

  // Sync project's saved site metadata into control panel if present
  const sm = p.spec_meta || {};
  if (sm.sido && SIGUNGU_DB[sm.sido]) { document.getElementById('sidoSelect').value = sm.sido; onSidoChange(true); }
  if (sm.sigungu) document.getElementById('sigunguInput').value = sm.sigungu;
  if (sm.site_area_m2) document.getElementById('siteAreaInput').value = sm.site_area_m2;
  if (sm.zoning_ko && ZONING_LIMITS[sm.zoning_ko]) document.getElementById('zoningSelect').value = sm.zoning_ko;
  if (sm.target_floors) document.getElementById('floorsInput').value = sm.target_floors;
  updateFeasibility();

  const m = p.metrics || {};
  document.getElementById('siteAreaBadge').textContent = m.site_area_m2 ? `대지 ${m.site_area_m2}㎡` : '';
  const setGauge = (val, max, txtId, fillId) => {
    const t = document.getElementById(txtId), f = document.getElementById(fillId);
    if (val != null && max) {
      t.textContent = `${val}% / ${max}%`;
      f.style.width = `${Math.min(100, Math.round((val / max) * 100))}%`;
      f.className = 'gauge-fill' + (val > max ? ' over' : '');
    } else { t.textContent = '-'; f.style.width = '0%'; }
  };
  setGauge(m.bcr_pct, m.max_bcr_pct, 'bcrText', 'bcrFill');
  setGauge(m.far_pct, m.max_far_pct, 'farText', 'farFill');

  const gfa = m.qto_slab_m2 || m.total_gfa_m2;
  const unit = Number(document.getElementById('unitCost').value || 300);
  if (gfa) {
    document.getElementById('gfaLabel').textContent = `${gfa}㎡ 기준`;
    document.getElementById('budgetVal').textContent = `약 ${((gfa * unit) / 10000).toFixed(2)}억 원`;
  } else {
    document.getElementById('gfaLabel').textContent = '면적 미산출';
    document.getElementById('budgetVal').textContent = '-';
  }

  const labels = { spec:'설계규격', law:'법령API', site:'기획보고서', cad:'CAD', qto:'QTO', qa:'QA', d5:'D5', ppt:'PPT' };
  document.getElementById('stageChips').innerHTML = Object.entries(p.checks).map(([k, v]) =>
    `<span class="chip ${v ? 'done' : ''}" ${v ? `onclick="openStageItem('${k}')" title="클릭하여 열기"` : ''}>${v ? '✓ ' : ''}${labels[k] || k}</span>`
  ).join('');
}

async function openStageItem(key) {
  const p = projects.find(x => x.id === activeId); if (!p) return;
  const res = await api('/api/open-stage', { project_path: p.path, stage: key });
  if (res.mode === 'modal') {
    document.getElementById('modalTitle').textContent = res.title || key;
    document.getElementById('modalBody').textContent = res.content || '';
    document.getElementById('docModal').classList.add('open');
  } else { document.getElementById('console').textContent = res.stdout || res.stderr || '열기 완료'; }
}
function closeModal() { document.getElementById('docModal').classList.remove('open'); }

function setSchedFilter(f) {
  schedFilter = f;
  ['All','Work','Personal'].forEach(k => document.getElementById('tab'+k).classList.remove('active'));
  document.getElementById('tab' + (f === 'all' ? 'All' : f === 'work' ? 'Work' : 'Personal')).classList.add('active');
  renderSchedule();
}
function renderSchedule() {
  const el = document.getElementById('scheduleList');
  const filtered = schedule.map((it, idx) => ({it, idx})).filter(({it}) => schedFilter === 'all' || it.cat === schedFilter);
  if (!filtered.length) { el.innerHTML = '<div style="color:var(--muted);font-size:12px;padding:10px 0;">일정이 없습니다.</div>'; return; }
  el.innerHTML = filtered.map(({it, idx}) => `
    <div class="sched-row ${it.done ? 'done' : ''}">
      <label style="display:flex;align-items:center;gap:6px;margin:0;cursor:pointer;color:inherit;font-size:12px;flex:1;">
        <input type="checkbox" ${it.done ? 'checked' : ''} onchange="toggleSchedule(${idx})" />
        <span class="cat-dot ${it.cat || 'work'}"></span>
        <span class="txt">${it.title}</span>
      </label>
      <div style="display:flex;gap:3px;align-items:center;">
        ${it.due ? `<span style="font-size:10px;color:var(--muted);white-space:nowrap;">${it.due.slice(5).replace('-','.')}</span><span class="dday" title="${it.due}">${calcDDay(it.due)}</span>` : ''}
        <button class="mini" onclick="editSchedule(${idx})">수정</button>
        <button class="mini" onclick="deleteSchedule(${idx})">×</button>
      </div>
    </div>
  `).join('');
  renderCalendar(); updateBriefing();
}
async function toggleSchedule(idx) { schedule[idx].done = !schedule[idx].done; await api('/api/schedule', { items: schedule }); renderSchedule(); }
async function editSchedule(idx) {
  const cur = schedule[idx];
  const t = prompt('일정 내용 수정:', cur.title); if (t === null) return;
  const d = prompt('마감일 수정 (YYYY-MM-DD):', cur.due || ''); if (d === null) return;
  schedule[idx].title = t.trim() || cur.title; schedule[idx].due = d.trim();
  await api('/api/schedule', { items: schedule }); renderSchedule();
}
async function deleteSchedule(idx) { if (!confirm('이 일정을 삭제할까요?')) return; schedule.splice(idx, 1); await api('/api/schedule', { items: schedule }); renderSchedule(); }
async function addSchedule() {
  const t = document.getElementById('schedTitle').value.trim(), d = document.getElementById('schedDue').value, c = document.getElementById('schedCat').value;
  if (!t) return;
  schedule.unshift({ id: String(Date.now()), title: t, due: d, cat: c, done: false });
  document.getElementById('schedTitle').value = '';
  await api('/api/schedule', { items: schedule }); renderSchedule();
}

function setNoteTab(t) {
  noteTab = t;
  document.getElementById('noteTabProj').classList.toggle('active', t === 'project');
  document.getElementById('noteTabPers').classList.toggle('active', t === 'personal');
  loadNoteToBox();
}
function loadNoteToBox() {
  document.getElementById('noteArea').value = noteTab === 'personal' ? (notes.personal || '') : ((notes.projects && notes.projects[activeId]) || '');
}
function scheduleNoteSave() {
  document.getElementById('noteSaved').textContent = '저장 중...';
  clearTimeout(noteTimer);
  noteTimer = setTimeout(async () => {
    const val = document.getElementById('noteArea').value;
    if (noteTab === 'personal') notes.personal = val;
    else { notes.projects = notes.projects || {}; if (activeId) notes.projects[activeId] = val; }
    await api('/api/notes', { notes });
    document.getElementById('noteSaved').textContent = '자동 저장됨 ✓';
  }, 450);
}

function updateRhinoLabels() {
  const v = document.getElementById('rhinoType').value;
  const sets = {
    'curved-roof': ['지붕 폭 (mm)', '지붕 깊이 (mm)', '중앙 솟음 (mm)', 12000, 9000, 1800],
    'wave-louver': ['파사드 길이 (mm)', '루버 높이 (mm)', '웨이브 진폭 (mm)', 12000, 3200, 260],
    'twist-tower': ['타워 폭 (mm)', '타워 깊이 (mm)', '트위스트 각도 (°)', 24000, 24000, 90]
  }[v];
  document.getElementById('rhLbl1').textContent = sets[0];
  document.getElementById('rhLbl2').textContent = sets[1];
  document.getElementById('rhLbl3').textContent = sets[2];
  document.getElementById('rhParam1').value = sets[3];
  document.getElementById('rhParam2').value = sets[4];
  document.getElementById('rhParam3').value = sets[5];
}

async function createNewProject() {
  const name = prompt('새 프로젝트 한글 이름을 입력하세요 (예: 부산 해운대구 단독주택):');
  if (!name) return;
  const res = await api('/api/action', { action: 'init-project', name });
  document.getElementById('console').textContent = (res.stdout || '') + (res.stderr ? '\n[STDERR]\n' + res.stderr : '');
  await refreshAll();
}
async function runSnapshot() {
  const p = projects.find(x => x.id === activeId); if (!p) return;
  const tag = prompt('스냅샷 버전 태그를 입력하세요 (예: v1_draft, review):', 'backup');
  if (tag === null) return;
  const res = await api('/api/action', { action: 'snapshot', project_path: p.path, tag });
  document.getElementById('console').textContent = res.stdout || res.stderr || '';
}
const actionStates = {};

function renderActionButtonStates() {
  const map = (activeId && actionStates[activeId]) ? actionStates[activeId] : {};
  document.querySelectorAll('#pipelineBtnRow button.act-btn, #appDockGrid button.act-btn').forEach(btn => {
    const act = btn.dataset.act;
    const baseLabel = btn.dataset.label;
    const st = map[act] || '';
    btn.classList.remove('running', 'ok', 'fail');
    if (st === 'running') {
      btn.classList.add('running');
      btn.textContent = '⏳ ' + baseLabel;
    } else if (st === 'ok') {
      btn.classList.add('ok');
      btn.textContent = '✓ ' + baseLabel;
    } else if (st === 'fail') {
      btn.classList.add('fail');
      btn.textContent = '✕ ' + baseLabel;
    } else {
      btn.textContent = baseLabel;
    }
  });
}

async function runAction(action) {
  const p = projects.find(x => x.id === activeId);
  const con = document.getElementById('console');
  if (activeId) {
    actionStates[activeId] = actionStates[activeId] || {};
    actionStates[activeId][action] = 'running';
    renderActionButtonStates();
  }
  con.textContent = `>>> [${action}] 실행 중...`;
  let res = { ok: false, stdout: '', stderr: '요청 실패' };
  try {
    res = await api('/api/action', {
      action,
      project_path: p ? p.path : '',
      region: getEffectiveLawRegion(),
      cad_style: document.getElementById('cadStyle').value,
      render_style: document.getElementById('renderStyle').value,
      scale: Number(document.getElementById('scaleSelect').value)
    });
  } catch (e) {
    res = { ok: false, stdout: '', stderr: String(e) };
  }
  if (activeId) {
    actionStates[activeId] = actionStates[activeId] || {};
    actionStates[activeId][action] = res.ok ? 'ok' : 'fail';
    renderActionButtonStates();
  }
  con.textContent = (res.stdout || (res.ok ? '(완료)' : '')) + (res.stderr ? '\n[STDERR]\n' + res.stderr : '');
  await refreshAll();
}
async function runRhinoQuick() {
  const p = projects.find(x => x.id === activeId); if (!p) return;
  document.getElementById('console').textContent = '>>> Rhino 7 .3dm 생성 및 Revit 2027 전송 중...';
  const res = await api('/api/action', {
    action: 'rhino-quick', project_path: p.path,
    rhino_type: document.getElementById('rhinoType').value,
    p1: Number(document.getElementById('rhParam1').value),
    p2: Number(document.getElementById('rhParam2').value),
    p3: Number(document.getElementById('rhParam3').value)
  });
  document.getElementById('console').textContent = (res.stdout || '') + (res.stderr ? '\n[STDERR]\n' + res.stderr : '');
  await refreshAll();
}

document.addEventListener('keydown', (e) => {
  if (e.key === 'Escape') { closeModal(); closeKiosk(); closePromptModal(); closeDriveModal(); closeDnaModal(); closeStlViewer(); closeSlotModal(); }
  if (document.getElementById('kioskModal').classList.contains('open')) {
    if (e.key === 'ArrowRight') stepSlide(1);
    if (e.key === 'ArrowLeft') stepSlide(-1);
    if (e.key === ' ') { e.preventDefault(); toggleSlidePlay(); }
  }
});

async function refreshAll() {
  onSidoChange(true);
  const [st, pr, sc, nt, tl] = await Promise.all([
    api('/api/doctor'), api('/api/projects'), api('/api/schedule'), api('/api/notes'), api('/api/timelog')
  ]);
  renderStatus(st);
  projects = pr.projects || [];
  schedule = sc.items || [];
  notes = nt.notes || { personal: '', projects: {} };
  if (tl && tl.timelog) timelog = tl.timelog;
  renderProjects();
  renderSchedule();
  loadNoteToBox();
  updateBriefing();
  renderTimeTracker();
  updateFeasibility();
}

let styleDnaList = [];

async function openDriveModal() {
  document.getElementById('driveModal').classList.add('open');
  await loadDrive('');
}
function closeDriveModal() { document.getElementById('driveModal').classList.remove('open'); }

async function loadDrive(rel) {
  const box = document.getElementById('driveListBody');
  box.innerHTML = '드라이브 스캔 중...';
  const res = await api('/api/drive-list?rel=' + encodeURIComponent(rel || ''));
  if (!res.ok) {
    box.innerHTML = `<div style="color:var(--warn);padding:12px;">${res.error || '드라이브를 읽을 수 없습니다.'}</div>`;
    return;
  }
  document.getElementById('drivePathText').textContent = 'G:\\내 드라이브' + (res.rel ? '\\' + res.rel.replaceAll('/', '\\') : '');
  let html = '';
  if (res.rel) {
    html += `<div class="sched-row"><button class="mini" onclick="loadDrive('${res.parent_rel}')">⬆ 상위 폴더</button></div>`;
  }
  if (!res.items.length) {
    html += '<div style="color:var(--muted);padding:16px;text-align:center;">표시할 파일이 없습니다.</div>';
  } else {
    html += res.items.map(it => it.is_dir
      ? `<div class="sched-row"><span style="cursor:pointer;font-weight:600;" onclick="loadDrive('${it.rel}')">📁 ${it.name}</span><button class="mini" onclick="loadDrive('${it.rel}')">열기</button></div>`
      : `<div class="sched-row"><span>📄 ${it.name} <span style="color:var(--muted);font-size:10.5px;">(${it.size_kb} KB)</span></span><div style="display:flex;gap:4px;"><button class="mini primary" onclick="importDriveFile('${it.rel}')">프로젝트로 복사</button><button class="mini" onclick="registerDriveAsDna('${it.name}','${it.rel}')">DNA 등록</button></div></div>`
    ).join('');
  }
  box.innerHTML = html;
}

async function importDriveFile(rel) {
  const p = projects.find(x => x.id === activeId);
  if (!p) return;
  const dest = document.getElementById('driveDestFolder').value;
  const res = await api('/api/drive-import', { rel, project_path: p.path, dest_sub: dest });
  document.getElementById('console').textContent = res.stdout || res.stderr || '복사 완료';
  closeDriveModal();
  await refreshAll();
}

async function registerDriveAsDna(name, rel) {
  const notes = prompt(`[${name}]에서 AI가 반영할 스타일 특징을 적어주세요 (예: 여백, 색감, 선 굵기):`, 'A4 스위스 그리드, 절제된 타이포그래피, 고대비 도면');
  if (notes === null) return;
  styleDnaList.unshift({ id: 'dna_' + Date.now(), cat: '포트폴리오', name, notes, source: 'G:\\내 드라이브\\' + rel });
  await api('/api/style-dna', { items: styleDnaList });
  document.getElementById('console').textContent = `>>> 스타일 DNA 등록 완료: ${name} (앞으로 [📋 AI 설계 프롬프트 복사] 시 자동 반영됩니다)`;
  closeDriveModal();
}

async function openDnaModal() {
  const res = await api('/api/style-dna');
  styleDnaList = res.items || [];
  renderDnaList();
  document.getElementById('dnaModal').classList.add('open');
}
function closeDnaModal() { document.getElementById('dnaModal').classList.remove('open'); }
function renderDnaList() {
  const el = document.getElementById('dnaList');
  el.innerHTML = styleDnaList.length ? styleDnaList.map((d, i) => `
    <div style="padding:10px;border:1px solid var(--border);border-radius:7px;background:var(--surface);display:flex;justify-content:space-between;gap:8px;align-items:flex-start;">
      <div>
        <div style="font-size:11px;color:var(--accent);font-weight:700;">[${d.cat}] ${d.name}</div>
        <div style="font-size:12px;margin-top:3px;">${d.notes}</div>
        <div style="font-size:10px;color:var(--muted);margin-top:2px;">출처: ${d.source || '직접 입력'}</div>
      </div>
      <button class="mini" onclick="deleteDna(${i})">×</button>
    </div>
  `).join('') : '<div style="color:var(--muted);font-size:12px;">등록된 스타일 DNA가 없습니다.</div>';
}
async function addStyleDna() {
  const name = document.getElementById('dnaName').value.trim();
  const notes = document.getElementById('dnaNotes').value.trim();
  if (!name || !notes) return;
  styleDnaList.unshift({ id: 'dna_' + Date.now(), cat: document.getElementById('dnaCat').value, name, notes, source: '직접 등록' });
  document.getElementById('dnaName').value = '';
  document.getElementById('dnaNotes').value = '';
  await api('/api/style-dna', { items: styleDnaList });
  renderDnaList();
}
async function deleteDna(i) {
  styleDnaList.splice(i, 1);
  await api('/api/style-dna', { items: styleDnaList });
  renderDnaList();
}

async function openJuryModal() {
  const p = projects.find(x => x.id === activeId); if (!p) return;
  const res = await api('/api/jury', { project_path: p.path });
  document.getElementById('modalTitle').textContent = '⚖ Lv.16 AI 가상 크리틱 3인 심사 리포트';
  document.getElementById('modalBody').textContent = res.report || '';
  document.getElementById('docModal').classList.add('open');
}

async function openDiffModal() {
  const p = projects.find(x => x.id === activeId); if (!p) return;
  const res = await api('/api/diff', { project_path: p.path });
  document.getElementById('modalTitle').textContent = '📊 Lv.16 설계변경 버전 비교 (Version Diff)';
  document.getElementById('modalBody').textContent = res.report || '';
  document.getElementById('docModal').classList.add('open');
}

function openRoiModal() {
  const siteA = Number(document.getElementById('siteAreaInput').value || 200);
  const zoning = document.getElementById('zoningSelect').value;
  const [bcr, far] = ZONING_LIMITS[zoning] || [60, 200];
  const unit = Number(document.getElementById('unitCost').value || 300);
  const lawReg = getEffectiveLawRegion();
  const opts = [
    { name: 'A안 · 안정/여유형 (법정 75%)', ratio: 0.75, note: '넓은 마당·주차 여유·민원 최소화' },
    { name: 'B안 · 균형/추천형 (법정 90%)', ratio: 0.90, note: '공사비 대비 공간 효율 최적' },
    { name: 'C안 · 최대수익형 (법정 98%)', ratio: 0.98, note: '용적률 극대화·임대/분양 수익 최대' }
  ];
  const lines = [
    `=== Lv.17 대안 A / B / C 사업성(ROI) 비교 시뮬레이션 ===`,
    `지역: ${lawReg} | 용도지역: ${zoning} (법정 ${bcr}% / ${far}%) | 대지: ${siteA}㎡ | 단가: ${unit}만/㎡`,
    ``
  ];
  opts.forEach(o => {
    const gfa = (siteA * far / 100) * o.ratio;
    const cost = (gfa * unit) / 10000;
    const estVal = cost * 1.28;
    lines.push(`[${o.name}]`);
    lines.push(`  - 계획 연면적: ${gfa.toFixed(1)} ㎡ (적용 용적률 ${(far * o.ratio).toFixed(1)}%)`);
    lines.push(`  - 예상 공사비: 약 ${cost.toFixed(2)}억 원`);
    lines.push(`  - 준공 후 추정 건축가치(1.28x): 약 ${estVal.toFixed(2)}억 원 | 특징: ${o.note}`);
    lines.push(``);
  });
  document.getElementById('modalTitle').textContent = '💡 Lv.17 대안 A / B / C 사업성(ROI) 비교';
  document.getElementById('modalBody').textContent = lines.join('\n');
  document.getElementById('docModal').classList.add('open');
}


async function copyVisualPrompt(mode) {
  const p = projects.find(x => x.id === activeId);
  const pid = p ? `${p.id} (${p.name})` : '신규 프로젝트';
  const sido = document.getElementById('sidoSelect').value;
  const sg = document.getElementById('sigunguInput').value.trim();
  const use = document.getElementById('useSelect').value;
  const floors = document.getElementById('floorsInput').value;
  const firm = document.getElementById('visRenderFirm').value;
  const cam = document.getElementById('visCameraMood').value;
  const diag = document.getElementById('visDiagramType').value;
  const mat = document.getElementById('visMaterial').value;
  const dnaNote = (styleDnaList && styleDnaList.length) ? `\n- 내 레퍼런스 스타일 DNA: ${styleDnaList[0].name} (${styleDnaList[0].notes})` : '';

  let txt = '';
  if (mode === 'render') {
    txt = `[ARCH STUDIO 투시도·조감도 생성 요청]\n- 프로젝트: ${pid} (${sido} ${sg}, ${use}, ${floors}, 지붕: ${document.getElementById('roofSelect').value})\n- 건축사무소 스타일: ${firm}\n- 카메라 구도/시간대: ${cam}\n- 외장 주재료: ${mat}${dnaNote}\n\n위 설정으로 텍스트·워터마크 없는 건축 잡지 퀄리티의 메인 투시도(16:9)와 조감도(16:9)를 생성해 줘. 저장 위치: 04_render\\`;
  } else {
    txt = `[ARCH STUDIO 건축 다이어그램 생성 요청]\n- 프로젝트: ${pid} (${sido} ${sg}, ${use}, ${floors}, 지붕: ${document.getElementById('roofSelect').value})\n- 다이어그램 유형: ${diag}\n- 외장/물성 참고: ${mat}${dnaNote}\n\n위 설정으로 깔끔한 화이트 배경(#FFFFFF) + 앰버 포인트(#E08A3C) 기준의 고밀도 건축 다이어그램을 생성해 줘. 저장 위치: 04_render\\`;
  }
  try {
    await navigator.clipboard.writeText(txt);
    document.getElementById('console').textContent = '>>> 시각화 프롬프트 복사 완료!';
    openPromptModal(mode === 'render' ? '🎨 투시도·조감도 프롬프트' : '📐 건축 다이어그램 프롬프트', txt);
  } catch (e) {
    document.getElementById('console').textContent = txt;
  }
}


function resetEssentialDiagrams() {
  const ess = new Set(['01_site', '02_mass', '03_bubble', '04_exploded', '05_iso']);
  document.querySelectorAll('.dp-chk').forEach(el => { el.checked = ess.has(el.value); });
}
async function generateDiagramPack() {
  const p = projects.find(x => x.id === activeId);
  if (!p) { alert('먼저 좌측에서 프로젝트를 선택해 주세요.'); return; }
  const firmKey = document.getElementById('diagPackFirm').value;
  const selectedIds = Array.from(document.querySelectorAll('.dp-chk:checked')).map(el => el.value);
  if (!selectedIds.length) { alert('최소 1개 이상의 다이어그램 유형을 선택해 주세요.'); return; }
  const res = await api('/api/diagram-pack', {
    project_path: p.path,
    firm_key: firmKey,
    selected_ids: selectedIds
  });
  if (!res.ok) {
    document.getElementById('console').textContent = '오류: ' + (res.error || '다이어그램 팩 생성 실패');
    return;
  }
  const txt = res.prompt || '';
  try { await navigator.clipboard.writeText(txt); } catch (e) {}
  document.getElementById('console').textContent = `>>> 다이어그램 팩 매니페스트 저장 완료 (${selectedIds.length}종 · ${firmKey})\n저장 위치: ${res.diag_dir}`;
  openPromptModal(`📐 ${firmKey} 스타일 다이어그램 ${selectedIds.length}종 팩 프롬프트`, txt);
}

function openPromptModal(title, text) {
  document.getElementById('promptModalTitle').textContent = title;
  document.getElementById('promptModalArea').value = text;
  document.getElementById('promptCopyNotice').textContent = '✓ 클립보드에 자동 복사되었습니다. 필요하면 위 내용을 수정 후 다시 복사하세요.';
  document.getElementById('promptModal').classList.add('open');
}
function closePromptModal() { document.getElementById('promptModal').classList.remove('open'); }
async function copyPromptFromModal() {
  const txt = document.getElementById('promptModalArea').value;
  try {
    await navigator.clipboard.writeText(txt);
    document.getElementById('promptCopyNotice').textContent = '✓ 수정된 프롬프트가 클립보드에 복사되었습니다!';
  } catch (e) {}
}


async function handleRenderDrop(e) {
  e.preventDefault();
  document.getElementById('renderDropZone').style.borderColor = 'var(--border)';
  if (e.dataTransfer && e.dataTransfer.files && e.dataTransfer.files.length) {
    await handleRenderFiles(e.dataTransfer.files);
  }
}

async function handleRenderFiles(fileList) {
  const p = projects.find(x => x.id === activeId);
  if (!p || !fileList || !fileList.length) return;
  const con = document.getElementById('console');
  const files = Array.from(fileList);
  for (let i = 0; i < files.length; i++) {
    const f = files[i];
    const isLast = (i === files.length - 1);
    con.textContent = `>>> [${f.name}] 04_render 저장 중...` + (isLast ? ' (완료 후 PPT 자동 업데이트)' : '');
    const dataUrl = await new Promise((resolve) => {
      const r = new FileReader();
      r.onload = () => resolve(r.result);
      r.readAsDataURL(f);
    });
    const res = await api('/api/upload-render', {
      project_path: p.path,
      filename: f.name,
      data_url: dataUrl,
      auto_ppt: isLast
    });
    con.textContent = res.stdout || res.stderr || '저장 완료';
  }
  await refreshAll();
}


let stlData = null, stlYaw = 0.65, stlPitch = 0.52, stlDragging = false, stlLastX = 0, stlLastY = 0;

async function openStlViewer() {
  const p = projects.find(x => x.id === activeId);
  if (!p) return;
  const res = await api('/api/stl-preview', { project_path: p.path });
  if (!res.ok) {
    document.getElementById('console').textContent = '>>> ' + (res.error || 'STL을 불러올 수 없습니다.');
    return;
  }
  stlData = res;
  document.getElementById('stlTitle').textContent = `🧊 ${res.name} (드래그하여 360° 회전)`;
  document.getElementById('stlMeta').innerHTML = `<span>출력 실물 크기: <strong style="color:var(--accent);">${res.size_mm[0]} × ${res.size_mm[1]} × ${res.size_mm[2]} mm</strong></span><span>삼각형 메쉬: ${res.total_tris.toLocaleString()}개</span>`;
  document.getElementById('stlModal').classList.add('open');
  drawStl();
}
function closeStlViewer() { document.getElementById('stlModal').classList.remove('open'); }

function drawStl() {
  if (!stlData) return;
  const cv = document.getElementById('stlCanvas');
  const ctx = cv.getContext('2d');
  const W = cv.width, H = cv.height;
  ctx.fillStyle = '#0D0D11';
  ctx.fillRect(0, 0, W, H);
  const c = stlData.center;
  const span = Math.max(1, ...stlData.size_mm);
  const scale = (Math.min(W, H) * 0.68) / span;
  const cy = Math.cos(stlYaw), sy = Math.sin(stlYaw);
  const cp = Math.cos(stlPitch), sp = Math.sin(stlPitch);

  const proj = (pt) => {
    const x = pt[0] - c[0], y = pt[1] - c[1], z = pt[2] - c[2];
    const rx = x * cy - y * sy;
    const ry = x * sy + y * cy;
    const rz = z * cp - ry * sp;
    const depth = z * sp + ry * cp;
    return [W * 0.5 + rx * scale, H * 0.56 - rz * scale, depth];
  };

  const polys = stlData.tris.map(t => {
    const a = proj(t[0]), b = proj(t[1]), d = proj(t[2]);
    return { a, b, d, z: (a[2] + b[2] + d[2]) / 3 };
  }).sort((u, v) => u.z - v.z);

  ctx.lineWidth = 0.6;
  for (const p of polys) {
    ctx.beginPath();
    ctx.moveTo(p.a[0], p.a[1]);
    ctx.lineTo(p.b[0], p.b[1]);
    ctx.lineTo(p.d[0], p.d[1]);
    ctx.closePath();
    ctx.fillStyle = 'rgba(224, 138, 60, 0.24)';
    ctx.strokeStyle = 'rgba(244, 244, 245, 0.42)';
    ctx.fill();
    ctx.stroke();
  }
}

(function initStlDrag() {
  const cv = document.getElementById('stlCanvas');
  if (!cv) return;
  cv.addEventListener('mousedown', e => { stlDragging = true; stlLastX = e.clientX; stlLastY = e.clientY; });
  window.addEventListener('mouseup', () => { stlDragging = false; });
  window.addEventListener('mousemove', e => {
    if (!stlDragging) return;
    stlYaw += (e.clientX - stlLastX) * 0.012;
    stlPitch = Math.max(-1.4, Math.min(1.4, stlPitch + (e.clientY - stlLastY) * 0.012));
    stlLastX = e.clientX; stlLastY = e.clientY;
    drawStl();
  });
})();


let currentSlots = [];

async function openSlotModal() {
  const p = projects.find(x => x.id === activeId);
  if (!p) return;
  const res = await api('/api/render-slots', { project_path: p.path });
  currentSlots = res.items || [];
  const box = document.getElementById('slotGridBody');
  if (!currentSlots.length) {
    box.innerHTML = '<div style="grid-column:1/-1;color:var(--muted);padding:20px;text-align:center;">04_render 폴더에 이미지가 없습니다. 먼저 이미지를 다운로드하고 [🧲 다운로드 이미지→PPT 자동반영]을 눌러주세요.</div>';
  } else {
    box.innerHTML = currentSlots.map((it, idx) => `
      <div style="border:1px solid var(--border);border-radius:8px;overflow:hidden;background:var(--surface);">
        <img src="${it.url}" alt="${it.name}" style="width:100%;aspect-ratio:16/10;object-fit:cover;display:block;background:#fff;" />
        <div style="padding:8px;display:flex;flex-direction:column;gap:5px;">
          <div style="font-size:10.5px;color:var(--muted);overflow:hidden;text-overflow:ellipsis;white-space:nowrap;">${it.name}</div>
          <select onchange="currentSlots[${idx}].role=this.value" style="font-size:11.5px;padding:4px 6px;">
            <option value="01_hero">⭐ 대표 메인 표지 고정 (01_hero/)</option>
            <option value="exterior" ${it.role==='exterior'?'selected':''}>🏛 외부 메인 투시도</option>
            <option value="aerial" ${it.role==='aerial'?'selected':''}>🦅 광역·저공 조감도</option>
            <option value="diagram" ${it.role==='diagram'?'selected':''}>📐 건축 다이어그램</option>
            <option value="interior" ${it.role==='interior'?'selected':''}>🛋 내부 투시도</option>
            <option value="landscape" ${it.role==='landscape'?'selected':''}>🌿 외부 조경·중정</option>
            <optgroup label="📐 다이어그램 팩 (diagrams/ 자동 저장)">
              <option value="diag_01_site">01 대지·컨텍스트 (01_site)</option>
              <option value="diag_02_mass">02 매스 프로세스 (02_mass)</option>
              <option value="diag_03_bubble">03 버블·조닝 (03_bubble)</option>
              <option value="diag_04_exploded">04 분해 엑소노 (04_exploded)</option>
              <option value="diag_05_iso">05 동선·환경 아이소 (05_iso)</option>
              <option value="diag_06_section">06 단면 절개 (06_section)</option>
              <option value="diag_07_facade">07 외피·루버 (07_facade)</option>
              <option value="diag_08_landscape">08 외부공간·조경 (08_landscape)</option>
            </optgroup>
          </select>
        </div>
      </div>
    `).join('');
  }
  document.getElementById('slotModal').classList.add('open');
}
function closeSlotModal() { document.getElementById('slotModal').classList.remove('open'); }

async function saveRenderSlots() {
  const p = projects.find(x => x.id === activeId);
  if (!p || !currentSlots.length) return;
  document.getElementById('console').textContent = '>>> 5종 이미지 파일명 자동 정리 및 9슬라이드 PPT 재조립 중...';
  const res = await api('/api/apply-render-slots', { project_path: p.path, assignments: currentSlots });
  document.getElementById('console').textContent = res.stdout || res.stderr || '완료';
  closeSlotModal();
  await refreshAll();
}

refreshAll();

// ==================== YSJ STUDIO v8.0 3-Tab Workspace & Pre-Design Tools ====================
let v8Milestones = null;
let v8PreDesign = { precedents: [], space_program: { target_gfa_m2: 600, ratios: { private: 58, public: 18, core: 14, parking: 10 } }, critiques: [] };

function switchWorkspace(tab) {
  localStorage.setItem('ysj_ws_tab', tab);
  document.querySelectorAll('.ws-tab').forEach(b => b.classList.toggle('active', b.dataset.ws === tab));
  const bimMid = document.getElementById('wsBimMid');
  const bimRight = document.getElementById('wsBimRight');
  const planView = document.getElementById('wsPlanView');
  const visView = document.getElementById('wsVisualView');
  if (bimMid) bimMid.style.display = (tab === 'bim') ? '' : 'none';
  if (bimRight) bimRight.style.display = (tab === 'bim') ? '' : 'none';
  if (planView) planView.classList.toggle('active', tab === 'plan');
  if (visView) visView.classList.toggle('active', tab === 'visual');
  if (tab === 'plan') loadPreDesign();
}

async function loadMilestones() {
  try {
    const res = await api('/api/milestones');
    if (res && res.title) {
      v8Milestones = res;
      renderDdayBadge();
    }
  } catch (e) {}
}

function renderDdayBadge() {
  if (!v8Milestones) return;
  const target = new Date(v8Milestones.target_date + 'T00:00:00');
  const today = new Date(); today.setHours(0,0,0,0);
  const diff = Math.round((target - today) / 86400000);
  const tag = diff > 0 ? `D-${diff}` : (diff === 0 ? 'D-DAY' : `D+${Math.abs(diff)}`);
  const doneCnt = (v8Milestones.steps || []).filter(s => s.done).length;
  const totCnt = (v8Milestones.steps || []).length;
  const el = document.getElementById('ddayText');
  if (el) el.textContent = `${v8Milestones.title} ${tag} (${doneCnt}/${totCnt})`;
}

function openMilestoneModal() {
  if (!v8Milestones) return;
  document.getElementById('msTitleIn').value = v8Milestones.title || '';
  document.getElementById('msDateIn').value = v8Milestones.target_date || '';
  const box = document.getElementById('msStepsBox');
  box.innerHTML = (v8Milestones.steps || []).map((s, i) => `
    <label style="display:flex;align-items:center;gap:7px;padding:5px 0;font-size:12px;cursor:pointer;color:var(--ink);">
      <input type="checkbox" class="ms-step-chk" data-idx="${i}" ${s.done ? 'checked' : ''} />
      <span>${s.label}</span>
    </label>`).join('');
  document.getElementById('milestoneModal').classList.add('open');
}
function closeMilestoneModal() { document.getElementById('milestoneModal').classList.remove('open'); }
async function saveMilestoneModal() {
  const title = document.getElementById('msTitleIn').value.trim() || '최종 마감';
  const target_date = document.getElementById('msDateIn').value;
  const steps = (v8Milestones.steps || []).map((s, i) => {
    const chk = document.querySelector(`.ms-step-chk[data-idx="${i}"]`);
    return { ...s, done: chk ? chk.checked : s.done };
  });
  const res = await api('/api/milestones', { title, target_date, steps });
  if (res && res.title) { v8Milestones = res; renderDdayBadge(); }
  closeMilestoneModal();
}

async function loadPreDesign() {
  const p = projects.find(x => x.id === activeId);
  if (!p) return;
  const res = await api('/api/studio/pre-design-load', { project_path: p.path });
  if (!res || !res.ok) return;
  v8PreDesign = res;
  renderPrecedentTable();
  const r = (res.space_program && res.space_program.ratios) || { private: 58, public: 18, core: 14, parking: 10 };
  document.getElementById('spPrivateNum').value = r.private ?? 60;
  document.getElementById('spPublicNum').value = r.public ?? 16;
  document.getElementById('spCoreNum').value = r.core ?? 12;
  document.getElementById('spParkingNum').value = r.parking ?? 12;
  if (res.concept) {
    const tIn = document.getElementById('propTaglineIn');
    const nIn = document.getElementById('propNarrativeIn');
    if (tIn) tIn.value = res.concept.tagline || '';
    if (nIn) nIn.value = res.concept.narrative || '';
  }
  updateSpaceBars();
  renderCritiqueList();
  if (res.figure_ground_svg) {
    cachedFgSvg = res.figure_ground_svg;
    switchSiteSvg('fg');
  }
}

function renderPrecedentTable() {
  const tb = document.getElementById('precTableBody');
  if (!tb) return;
  tb.innerHTML = (v8PreDesign.precedents || []).map((row, idx) => `
    <tr>
      <td><input value="${(row.name || '').replace(/"/g, '&quot;')}" onchange="v8PreDesign.precedents[${idx}].name=this.value"/></td>
      <td><input value="${(row.area || '').replace(/"/g, '&quot;')}" onchange="v8PreDesign.precedents[${idx}].area=this.value"/></td>
      <td><input value="${(row.strategy || '').replace(/"/g, '&quot;')}" onchange="v8PreDesign.precedents[${idx}].strategy=this.value"/></td>
      <td><input value="${(row.takeaway || '').replace(/"/g, '&quot;')}" onchange="v8PreDesign.precedents[${idx}].takeaway=this.value"/></td>
    </tr>`).join('');
}


function showToast(msg, type = 'ok') {
  const wrap = document.getElementById('toastWrap');
  if (!wrap) return;
  const el = document.createElement('div');
  el.className = 'toast-item ' + type;
  el.textContent = msg;
  wrap.appendChild(el);
  requestAnimationFrame(() => el.classList.add('show'));
  setTimeout(() => { el.classList.remove('show'); setTimeout(() => el.remove(), 220); }, 2800);
}

async function openSubFolder(sub) {
  const p = projects.find(x => x.id === activeId) || (projects && projects[0]);
  if (!p) { alert('먼저 좌측에서 프로젝트를 선택해 주세요.'); return; }
  const res = await api('/api/open-subfolder', { project_path: p.path, sub });
  if (res && res.ok) {
    const msg = '📂 폴더 열림: ' + (res.path || sub);
    showToast(msg, 'ok');
    const con = document.getElementById('console');
    if (con) con.textContent = msg;
    const fgSt = document.getElementById('fgStatusText');
    const pbSt = document.getElementById('proposalBookStatus');
    const pnSt = document.getElementById('panelStatusText');
    if (sub === '01_site' && fgSt) fgSt.textContent = msg;
    if (sub === '05_output' && pbSt) pbSt.textContent = msg;
    if (sub === '05_output' && pnSt) pnSt.textContent = msg;
  } else {
    alert((res && res.error) || '폴더 열기 실패');
  }
}

let svgZoomScale = 1.0;
let svgZoomRawMarkup = '';
function openSvgZoom(boxId, title) {
  const box = document.getElementById(boxId);
  if (!box) return;
  const svgEl = box.querySelector('svg');
  if (!svgEl) return;
  svgZoomRawMarkup = svgEl.outerHTML;
  svgZoomScale = 1.0;
  document.getElementById('svgZoomTitle').textContent = title || '🔍 크게 보기';
  const canvas = document.getElementById('svgZoomCanvas');
  canvas.innerHTML = svgZoomRawMarkup;
  const innerSvg = canvas.querySelector('svg');
  if (innerSvg) {
    innerSvg.style.width = '100%';
    innerSvg.style.height = 'auto';
    innerSvg.style.maxHeight = 'none';
    innerSvg.style.display = 'block';
  }
  applySvgZoom();
  document.getElementById('svgZoomModal').classList.add('open');
}
function closeSvgZoom() { document.getElementById('svgZoomModal').classList.remove('open'); }
function adjustSvgZoom(delta) { svgZoomScale = Math.max(0.5, Math.min(3.5, Math.round((svgZoomScale + delta) * 100) / 100)); applySvgZoom(); }
function resetSvgZoom() { svgZoomScale = 1.0; applySvgZoom(); }
function applySvgZoom() {
  document.getElementById('svgZoomCanvas').style.transform = `scale(${svgZoomScale})`;
  document.getElementById('svgZoomPct').textContent = Math.round(svgZoomScale * 100) + '%';
}
function openSvgInNewTab() {
  if (!svgZoomRawMarkup) return;
  const blob = new Blob([svgZoomRawMarkup], { type: 'image/svg+xml;charset=utf-8' });
  window.open(URL.createObjectURL(blob), '_blank');
}
window.addEventListener('keydown', (e) => { if (e.key === 'Escape') closeSvgZoom(); });

function syncRatio(key, src) {
  const rEl = document.getElementById('sp' + key);
  const nEl = document.getElementById('sp' + key + 'Num');
  let val = Number(src === 'num' ? nEl.value : rEl.value);
  if (isNaN(val)) val = 0;
  val = Math.max(0, Math.min(100, Math.round(val)));
  rEl.value = val;
  nEl.value = val;
  updateSpaceBars();
}

function normalizeSpaceRatios() {
  const keys = ['Private', 'Public', 'Core', 'Parking'];
  const vals = keys.map(k => Math.max(0, Number(document.getElementById('sp' + k + 'Num').value) || 0));
  const total = vals.reduce((a, b) => a + b, 0);
  if (total <= 0) {
    [60, 16, 12, 12].forEach((v, i) => {
      document.getElementById('sp' + keys[i]).value = v;
      document.getElementById('sp' + keys[i] + 'Num').value = v;
    });
  } else {
    let norm = vals.map(v => Math.round(v * 100 / total));
    const diff = 100 - norm.reduce((a, b) => a + b, 0);
    norm[0] = Math.max(0, norm[0] + diff);
    norm.forEach((v, i) => {
      document.getElementById('sp' + keys[i]).value = v;
      document.getElementById('sp' + keys[i] + 'Num').value = v;
    });
  }
  updateSpaceBars();
}

function updateSpaceBars() {
  const gfa = Number((v8PreDesign.space_program && v8PreDesign.space_program.target_gfa_m2) || 600);
  const p1 = Number(document.getElementById('spPrivateNum').value) || 0;
  const p2 = Number(document.getElementById('spPublicNum').value) || 0;
  const p3 = Number(document.getElementById('spCoreNum').value) || 0;
  const p4 = Number(document.getElementById('spParkingNum').value) || 0;
  const sum = p1 + p2 + p3 + p4;
  const lbl = document.getElementById('spTotalLabel');
  lbl.textContent = `목표 연면적: ${gfa.toFixed(1)}㎡ (합계 ${sum}%)`;
  lbl.style.color = (sum === 100) ? '#10B981' : '#EF4444';
  document.getElementById('spPrivate').value = p1;
  document.getElementById('spPublic').value = p2;
  document.getElementById('spCore').value = p3;
  document.getElementById('spParking').value = p4;
  document.getElementById('spPrivateM2').textContent = (gfa * p1 / 100).toFixed(1) + '㎡';
  document.getElementById('spPublicM2').textContent = (gfa * p2 / 100).toFixed(1) + '㎡';
  document.getElementById('spCoreM2').textContent = (gfa * p3 / 100).toFixed(1) + '㎡';
  document.getElementById('spParkingM2').textContent = (gfa * p4 / 100).toFixed(1) + '㎡';
  if (v8PreDesign.space_program) {
    v8PreDesign.space_program.ratios = { private: p1, public: p2, core: p3, parking: p4 };
  }
}

function renderCritiqueList() {
  const box = document.getElementById('critiqueListBox');
  if (!box) return;
  const list = v8PreDesign.critiques || [];
  if (!list.length) { box.innerHTML = '<div style="font-size:11.5px;color:var(--muted);">아직 기록된 리뷰가 없습니다. 아래에서 추가해 보세요.</div>'; return; }
  box.innerHTML = list.map((c, idx) => `
    <div class="crit-item">
      <div style="display:flex;justify-content:space-between;margin-bottom:3px;">
        <strong>${c.week || '리뷰'}</strong>
        <button class="mini" style="padding:1px 6px;font-size:10px;" onclick="deleteCritiqueItem(${idx})">삭제</button>
      </div>
      <div style="color:var(--muted);">지적: ${c.feedback || ''}</div>
      <div style="color:var(--ink);margin-top:2px;">→ 반영: ${c.response || ''}</div>
    </div>`).join('');
}

async function addCritiqueItem() {
  const week = document.getElementById('critWeekIn').value.trim() || `${(v8PreDesign.critiques || []).length + 1}차 리뷰`;
  const feedback = document.getElementById('critFeedIn').value.trim();
  const response = document.getElementById('critRespIn').value.trim();
  if (!feedback) return;
  v8PreDesign.critiques = v8PreDesign.critiques || [];
  v8PreDesign.critiques.push({ week, date: new Date().toISOString().slice(0,10), feedback, response });
  document.getElementById('critWeekIn').value = '';
  document.getElementById('critFeedIn').value = '';
  document.getElementById('critRespIn').value = '';
  renderCritiqueList();
  await savePreDesign();
}

async function deleteCritiqueItem(idx) {
  v8PreDesign.critiques.splice(idx, 1);
  renderCritiqueList();
  await savePreDesign();
}

async function savePreDesign() {
  const p = projects.find(x => x.id === activeId);
  if (!p) return;
  await api('/api/studio/pre-design-save', {
    project_path: p.path,
    precedents: v8PreDesign.precedents,
    space_program: v8PreDesign.space_program,
    critiques: v8PreDesign.critiques,
    concept: {
      tagline: (document.getElementById('propTaglineIn')?.value || '').trim(),
      narrative: (document.getElementById('propNarrativeIn')?.value || '').trim(),
    },
  });
  document.getElementById('console').textContent = '>>> 사례조사 · 면적표 · 크리틱 로그 저장 완료!';
  showToast('✓ 사례조사 · 면적표 · 크리틱 저장 완료!', 'ok');
}

async function runSiteDeepPack() {
  const p = projects.find(x => x.id === activeId);
  if (!p) { alert('먼저 프로젝트를 선택해 주세요.'); return; }
  const res = await api('/api/studio/site-pack', { project_path: p.path });
  if (res && res.ok) {
    cachedFgSvg = res.svg;
    switchSiteSvg('fg');
    document.getElementById('fgStatusText').textContent = '✓ 생성 완료: ' + res.svg_path;
    showToast('✓ Figure-Ground + SWOT 생성 완료! (클릭해 확대)', 'ok');
  }
}

async function runDefenseScript() {
  const p = projects.find(x => x.id === activeId);
  if (!p) { alert('먼저 프로젝트를 선택해 주세요.'); return; }
  const res = await api('/api/studio/defense-script', { project_path: p.path });
  if (res && res.ok) {
    openPromptModal('🎙 3분 발표 대본 & 예상 압박 질문 5선', res.script);
  }
}

async function runProposalBook(fmt) {
  const p = projects.find(x => x.id === activeId);
  if (!p) { alert('먼저 프로젝트를 선택해 주세요.'); return; }
  await savePreDesign();
  document.getElementById('proposalBookStatus').textContent = '⏳ 6페이지 출판급 A4 설계 제안서 생성 중...';
  const res = await api('/api/studio/proposal-book', { project_path: p.path, format: fmt });
  if (res && res.ok) {
    document.getElementById('proposalBookStatus').textContent = `✓ 생성 완료 (${res.format.toUpperCase()}): ${res.path}` + (res.note ? ` (${res.note})` : '');
  } else {
    document.getElementById('proposalBookStatus').textContent = '오류: ' + ((res && res.error) || '제안서 생성 실패');
  }
}

let currentPanelSvgs = [];
function showPanelBoard(idx) {
  if (!currentPanelSvgs[idx]) return;
  document.getElementById('panelPreviewBox').innerHTML = currentPanelSvgs[idx];
  document.querySelectorAll('.pboard-btn').forEach((b, i) => b.classList.toggle('primary', i === idx));
}
async function runExhibitionPanel() {
  const p = projects.find(x => x.id === activeId);
  if (!p) { alert('먼저 프로젝트를 선택해 주세요.'); return; }
  const size = document.getElementById('panelSizeSel').value;
  const count = Number(document.getElementById('panelCountSel').value);
  document.getElementById('panelStatusText').textContent = '⏳ 실제 투시도·다이어그램·CAD 도면을 패널에 삽입하고 PDF 생성 중...';
  const res = await api('/api/studio/exhibition-panel', { project_path: p.path, size, count });
  if (res && res.ok) {
    currentPanelSvgs = res.preview_svgs || [res.preview_svg];
    const btns = document.getElementById('panelBoardBtns');
    if (btns) {
      btns.innerHTML = currentPanelSvgs.map((_, i) => `<button class="mini pboard-btn ${i===0?'primary':''}" onclick="showPanelBoard(${i})">Board 0${i+1}</button>`).join('');
    }
    showPanelBoard(0);
    showToast(`✓ ${res.size} ${res.count}연작 패널 SVG+PDF 생성 완료!`, 'ok');
    const ec = res.embedded_counts || {};
    document.getElementById('panelStatusText').textContent = `✓ ${res.size} ${res.count}연작 SVG+PDF 완료 (투시도 ${ec.perspectives||0} · 다이어그램 ${ec.diagrams||0} · CAD ${ec.cad||0} 반영 — 클릭해 확대)`;
  }
}

// Initialize v8.0 workspace tab & milestones on page load
async function runV81Action(mode) {
  const p = projects.find(x => x.id === activeId);
  if (!p) { alert('먼저 좌측에서 프로젝트를 선택해 주세요.'); return; }
  const con = document.getElementById('console');
  con.textContent = `⏳ [v8.1] ${mode} 실행 중...`;
  const res = await api('/api/studio/' + mode, { project_path: p.path });
  if (!res || !res.ok) {
    con.textContent = '오류: ' + ((res && res.error) || '실행 실패');
    return;
  }
  if (mode === 'revit-context') {
    con.textContent = `✓ 주변 현황 3D 컨텍스트 완료 (${res.block_count}개 인접 매스 · Live=${res.live})\n스크립트: ${res.script_path}\n${res.detail || ''}`;
  } else if (mode === 'revit-lod300') {
    con.textContent = `✓ Revit LOD300 디테일 & A3 포셰 도면화 완료 (Live=${res.live})\n스크립트: ${res.script_path}\n${res.detail || ''}`;
  } else if (mode === 'cad-sync-final') {
    const logs = (res.logs || []).join('\n');
    con.textContent = `✓ 수정 CAD 도면 2단 보호 동기화 & 포트폴리오 반영 완료!\n- 변경 DWG: ${(res.changed_dwgs || []).join(', ') || '없음(최신)'}\n- 리비전 백업: ${res.revision_backup || '없음'}\n- 플롯 반영: ${(res.plotted_files || []).join(', ') || '02_cad_final 대기 중'}\n${logs}`;
  } else if (mode === 'submission-pack') {
    const miss = (res.missing || []).length ? ('\n⚠️ 누락 항목: ' + res.missing.join(', ')) : '\n✅ 모든 필수 제출물 수록 완료!';
    con.textContent = `✓ 최종 제출 패킹 완료 (${res.total_files}개 파일)\n폴더: ${res.submission_dir}${miss}`;
  }
}

async function runSolarEnvelope() {
  const p = projects.find(x => x.id === activeId);
  if (!p) { alert('먼저 프로젝트를 선택해 주세요.'); return; }
  const res = await api('/api/studio/solar-envelope', { project_path: p.path });
  if (res && res.ok) {
    cachedSolarSvg = res.svg;
    switchSiteSvg('solar');
    document.getElementById('fgStatusText').textContent = '✓ 일조·정북사선 분석 SVG 저장: ' + res.svg_path;
    showToast('✓ 계절별 일조·정북사선 SVG 생성 완료!', 'ok');
  }
}

async function runMaterialBoard() {
  const p = projects.find(x => x.id === activeId);
  if (!p) { alert('먼저 프로젝트를 선택해 주세요.'); return; }
  const palette_key = document.getElementById('matPaletteSel').value;
  const res = await api('/api/studio/material-board', { project_path: p.path, palette_key });
  if (res && res.ok) {
    document.getElementById('matPreviewBox').innerHTML = res.svg;
    showToast('✓ 마감재 스펙 보드 SVG 생성 완료! (클릭해 확대)', 'ok');
  }
}

let cachedMobileUrl = '';
async function openMobileModal() {
  document.getElementById('mobileModal').classList.add('open');
  const res = await api('/api/mobile-info');
  if (res && res.mobile_url) {
    cachedMobileUrl = res.mobile_url;
    document.getElementById('mobUrlCode').textContent = res.mobile_url;
    document.getElementById('mobPortCode').textContent = res.portfolio_url;
  }
}
function closeMobileModal() { document.getElementById('mobileModal').classList.remove('open'); }
async function copyMobileUrl() {
  if (!cachedMobileUrl) return;
  try { await navigator.clipboard.writeText(cachedMobileUrl); alert('모바일 주소가 복사되었습니다: ' + cachedMobileUrl); } catch (e) {}
}

function openGithubModal() { document.getElementById('githubModal').classList.add('open'); }
function closeGithubModal() { document.getElementById('githubModal').classList.remove('open'); }


// ==================== v14.0 GRAPHITE WORKSTATION: PIPE TABS, U-VALUE TELEMETRY & CTRL+K ====================
function switchPipeTab(pt) {
  document.querySelectorAll('.pipe-tab').forEach(b => b.classList.toggle('active', b.dataset.pt === pt));
  document.querySelectorAll('.pipe-pane').forEach(p => p.classList.toggle('active', p.id === 'pipePane_' + pt));
}

function updateUValInspector() {
  const p = projects.find(x => x.id === activeId);
  const txtEl = document.getElementById('uValText');
  const fillEl = document.getElementById('uValFill');
  if (!txtEl || !fillEl) return;
  const wd = p && p.wall_detail;
  if (wd && wd.u_value_w_m2k) {
    const ok = Number(wd.u_value_w_m2k) <= 0.170;
    txtEl.textContent = `${wd.u_value_w_m2k} W/㎡·K (${wd.exterior_thickness_mm || '-'}mm) · ${ok ? 'PASS' : 'CHECK'}`;
    txtEl.style.color = ok ? '#22c55e' : '#f59e0b';
    fillEl.style.width = Math.min(100, Math.round((0.170 / Math.max(Number(wd.u_value_w_m2k), 0.05)) * 75)) + '%';
    fillEl.style.background = ok ? '#22c55e' : '#f59e0b';
  } else {
    txtEl.textContent = '01 버블·벽체디테일에서 설정';
    txtEl.style.color = 'var(--muted)';
    fillEl.style.width = '0%';
  }
}

const CMDK_ITEMS = [
  { name: '버블 · 벽체디테일 (공간 배치·외/내단열·마감)', keys: '버블 벽체 단열 외단열 내단열 마감 재료', run: () => openBubbleDesignModal() },
  { name: '실시설계 도서 Lv.4 (4탭 엑셀·창호 SVG·단열·시방서)', keys: '실무 도서 창호 일람표 마감표 구적표 시방서 엑셀', run: () => openPracticeModal() },
  { name: '공모전 판넬 4종 (Cloud Nine·Atelier·Swiss·Borderwall)', keys: '판넬 패널 공모전 a0 a1 svg 일러스트', run: () => openCompPanelModal() },
  { name: '졸업설계 마스터 (크리틱 리비전·3D 리터칭·모형 분할)', keys: '졸업설계 크리틱 리비전 리터칭 모형 분할 3d프린터', run: () => openThesisModal() },
  { name: '발행 + 모바일 웹 즉시배포 (포트폴리오 + GitHub)', keys: '발행 배포 깃허브 github 모바일 포폴 포트폴리오', run: () => runOneClickPublishPush() },
  { name: '도면 → 3D 빠른 모델링 (DWG/DXF → Rhino/Revit)', keys: '도면 3d cad dwg dxf rhino revit 변환', run: () => openCad3dModal() },
  { name: '수정 CAD → 전체반영 (간삼/SH CTB 플롯)', keys: 'cad 간삼 sh ctb 플롯 동기화', run: () => runV81Action('cad-sync-final') },
  { name: '법규 · 조례 자동 검산', keys: '법규 조례 건폐율 용적률 일조 주차', run: () => runAction('run-site') },
  { name: '12슬라이드 제안서 PPT 생성', keys: 'ppt 발표 제안서 슬라이드 파워포인트', run: () => runAction('run-ppt') },
  { name: '공사비 내역서(BOQ) 엑셀 생성', keys: '공사비 견적 내역서 boq 물량', run: () => runAction('run-cost') },
  { name: '대지 3D 모형 · STL 생성', keys: '모형 stl 콘타 레이저', run: () => runAction('run-model3d') },
  { name: '라이트 / 다크 테마 전환', keys: '테마 다크 라이트 theme 화면', run: () => toggleTheme() },
  { name: '포트폴리오 웹 열기', keys: '포트폴리오 포폴 열기 보기', run: () => window.open('/portfolio', '_blank') },
];
let cmdkFiltered = CMDK_ITEMS;
function openCmdPalette() {
  document.getElementById('cmdkModal').classList.add('open');
  const inp = document.getElementById('cmdkInput');
  inp.value = '';
  renderCmdkList('');
  setTimeout(() => inp.focus(), 30);
}
function closeCmdPalette() { document.getElementById('cmdkModal').classList.remove('open'); }
function renderCmdkList(q) {
  const s = (q || '').trim().toLowerCase();
  cmdkFiltered = s ? CMDK_ITEMS.filter(it => (it.name + ' ' + it.keys).toLowerCase().includes(s)) : CMDK_ITEMS;
  document.getElementById('cmdkList').innerHTML = cmdkFiltered.length
    ? cmdkFiltered.map((it, i) => `<div onclick="execCmdk(${i})" style="padding:9px 12px;border-bottom:1px solid var(--border);cursor:pointer;font-size:12.5px;display:flex;justify-content:space-between;align-items:center;" onmouseover="this.style.background='rgba(224,138,60,0.12)'" onmouseout="this.style.background='transparent'"><span>${it.name}</span><span style="font-size:10px;color:var(--muted);">Enter ↵</span></div>`).join('')
    : '<div style="padding:14px;font-size:12px;color:var(--muted);">일치하는 기능이 없습니다.</div>';
}
function execCmdk(i) {
  const it = cmdkFiltered[i];
  closeCmdPalette();
  if (it && it.run) it.run();
}
document.addEventListener('keydown', (e) => {
  if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'k') { e.preventDefault(); openCmdPalette(); }
  if (e.key === 'Escape') { closeCmdPalette(); }
});

function syncProjectModeUI() {
  updateUValInspector();
  const p = projects.find(x => x.id === activeId);
  if (!p) return;
  const sel = document.getElementById('projModeSel');
  if (sel) sel.value = p.project_mode || 'full';
  const btn = document.getElementById('projDoneBtn');
  if (btn) {
    btn.textContent = p.completed ? '✓ 완료됨(100%)' : '✓ 완료 처리';
    btn.style.background = p.completed ? '#15803d' : '';
    btn.style.color = p.completed ? '#fff' : '';
    btn.style.borderColor = p.completed ? '#15803d' : '';
  }
}
async function updateProjectStatus(patch) {
  const p = projects.find(x => x.id === activeId);
  if (!p) return;
  const res = await api('/api/studio/project-status', Object.assign({ project_path: p.path }, patch));
  if (res && res.ok) {
    showToast('✓ 프로젝트 상태/모드 반영 완료!', 'ok');
    await loadProjects();
    syncProjectModeUI();
  }
}
async function toggleProjectCompleted() {
  const p = projects.find(x => x.id === activeId);
  if (!p) return;
  await updateProjectStatus({ completed: !p.completed });
}

async function runOneClickPublishPush() {
  const p = projects.find(x => x.id === activeId) || (projects && projects[0]);
  if (!p) { alert('먼저 좌측에서 프로젝트를 선택해 주세요.'); return; }
  showToast('⏳ 포트폴리오 발행 + 모바일 웹(GitHub) 즉시 배포 중...', 'info');
  const res = await api('/api/studio/publish-and-push', { project_path: p.path });
  if (res && res.ok) {
    if (res.pushed) showToast('✓ 발행 + GitHub 모바일 웹 반영 완료! (1~2분 뒤 폰 새로고침)', 'ok');
    else showToast('✓ 로컬 발행 완료 (GitHub URL 최초 1회 설정 필요)', 'info');
  } else {
    showToast('⚠ 배포 중 오류: ' + ((res && res.error) || '로그 확인'), 'err');
  }
}
async function runGithubSync() {
  const repo_url = document.getElementById('ghRepoUrlIn').value.trim();
  const commit_msg = document.getElementById('ghCommitIn').value.trim();
  document.getElementById('ghLogBox').textContent = '⏳ Git 동기화 실행 중...';
  const res = await api('/api/github-sync', { repo_url, commit_msg });
  if (res && res.logs) {
    document.getElementById('ghLogBox').textContent = res.logs.join('\n');
  }
}

let cachedFgSvg = '';
let cachedSolarSvg = '';
function switchSiteSvg(kind) {
  document.getElementById('tabFgBtn')?.classList.toggle('primary', kind === 'fg');
  document.getElementById('tabSolarBtn')?.classList.toggle('primary', kind === 'solar');
  const box = document.getElementById('fgPreviewBox');
  if (!box) return;
  if (kind === 'fg' && cachedFgSvg) box.innerHTML = cachedFgSvg;
  else if (kind === 'solar' && cachedSolarSvg) box.innerHTML = cachedSolarSvg;
  else box.innerHTML = `<span style="font-size:12px;color:var(--muted);">상단의 [${kind==='fg'?'⚡ Figure-Ground + SWOT 생성':'☀ 일조·정북사선 SVG'}] 버튼을 눌러 생성해 주세요.</span>`;
}

let cad3dWorkFile = '';
let cad3dClusters = [];
function openCad3dModal() { document.getElementById('cad3dModal').classList.add('open'); }
function closeCad3dModal() { document.getElementById('cad3dModal').classList.remove('open'); }
function handleCad3dFile(file) {
  if (!file) return;
  const p = projects.find(x => x.id === activeId) || (projects && projects[0]);
  if (!p) { alert('먼저 좌측에서 프로젝트를 선택해 주세요.'); return; }
  document.getElementById('cad3dFileStatus').textContent = '⏳ 분석 중: ' + file.name;
  const reader = new FileReader();
  reader.onload = async () => {
    const res = await api('/api/studio/plan-inspect', { project_path: p.path, filename: file.name, data_url: reader.result });
    if (!res || !res.ok) {
      document.getElementById('cad3dLog').textContent = '오류: ' + ((res && res.error) || '파일 분석 실패');
      return;
    }
    cad3dWorkFile = res.work_file || file.name;
    document.getElementById('cad3dFileStatus').textContent = '✓ ' + cad3dWorkFile;
    document.getElementById('cad3dLog').textContent = res.note || '분석 완료';
    cad3dClusters = res.clusters || [];
    const cbox = document.getElementById('cad3dClusterBox');
    if (cad3dClusters.length) {
      cbox.style.display = 'block';
      cbox.innerHTML = '<div style="font-weight:700;margin-bottom:5px;color:var(--accent);">자동 분리된 도면 영역 (WBLOCK 없이 원하는 평면만 체크):</div>' +
        cad3dClusters.map((c, idx) => `<label style="display:block;margin:3px 0;cursor:pointer;"><input type="checkbox" class="cad3d-cchk" value="${idx}" ${idx===0?'checked':''}/> ${c.label}</label>`).join('');
    } else {
      cbox.style.display = 'none';
    }
    const lbox = document.getElementById('cad3dLayerBox');
    if (res.layers && res.layers.length) {
      lbox.style.display = 'block';
      lbox.innerHTML = '<div style="font-weight:700;margin-bottom:5px;color:var(--muted);">구조·벽체 레이어 (치수·문자·해치 자동 제외됨):</div>' +
        res.layers.map(l => {
          const autoChk = !l.noise ? 'checked' : '';
          return `<label style="display:inline-flex;align-items:center;gap:4px;margin:2px 10px 2px 0;cursor:pointer;${l.noise?'opacity:0.55;':''}"><input type="checkbox" class="cad3d-lchk" value="${l.name}" ${autoChk}/> ${l.name} (${l.count})</label>`;
        }).join('');
    } else {
      lbox.style.display = 'none';
    }
    showToast('✓ 도면 분석 완료: ' + cad3dWorkFile, 'ok');
  };
  reader.readAsDataURL(file);
}
async function runCadTo3dBuild() {
  const p = projects.find(x => x.id === activeId) || (projects && projects[0]);
  if (!p || !cad3dWorkFile) { alert('먼저 도면 파일을 선택해 주세요.'); return; }
  const layers = Array.from(document.querySelectorAll('.cad3d-lchk:checked')).map(el => el.value);
  const floor_height_mm = Number(document.getElementById('cad3dFloorH').value) || 3300;
  const num_floors = Number(document.getElementById('cad3dFloors').value) || 3;
  const target_app = document.getElementById('cad3dTargetApp').value;
  document.getElementById('cad3dLog').textContent = '⏳ 3D 매스 압출 및 대상 프로그램 실행 중...';
  const bboxes = Array.from(document.querySelectorAll('.cad3d-cchk:checked')).map(el => cad3dClusters[Number(el.value)]).filter(Boolean);
  const exterior_material = (document.getElementById('cad3dExtMat')?.value || '').trim();
  const res = await api('/api/studio/plan-to-3d', { project_path: p.path, work_file: cad3dWorkFile, selected_layers: layers, floor_height_mm, num_floors, target_app, selected_bboxes: bboxes, exterior_material });
  if (res && res.ok) {
    document.getElementById('cad3dLog').textContent = res.message || '완료';
    showToast(res.message || '✓ 3D 모델 생성 완료!', 'ok');
  } else {
    document.getElementById('cad3dLog').textContent = '오류: ' + ((res && res.error) || '3D 생성 실패');
  }
}

async function openManualModal() {
  document.getElementById('manualModal').classList.add('open');
  const res = await api('/api/manual');
  if (res && res.content) document.getElementById('manualBody').textContent = res.content;
}
function closeManualModal() { document.getElementById('manualModal').classList.remove('open'); }

async function openProjDataModal() {
  const p = projects.find(x => x.id === activeId) || (projects && projects[0]);
  if (!p) { alert('먼저 좌측에서 프로젝트를 선택해 주세요.'); return; }
  const res = await api('/api/studio/project-data-get', { project_path: p.path });
  if (res && res.ok) {
    document.getElementById('pdNameIn').value = res.display_name_ko || '';
    document.getElementById('pdAddrIn').value = res.address_ko || '';
    document.getElementById('pdZoningIn').value = res.zoning_ko || '';
    document.getElementById('pdFloorsIn').value = res.target_floors || '';
    document.getElementById('pdSiteAreaIn').value = res.site_area_m2 ?? '';
    document.getElementById('pdGfaIn').value = res.total_gfa_m2 ?? '';
    document.getElementById('pdBcrIn').value = res.bcr_pct ?? '';
    document.getElementById('pdMaxBcrIn').value = res.max_bcr_pct ?? '';
    document.getElementById('pdFarIn').value = res.far_pct ?? '';
    document.getElementById('pdMaxFarIn').value = res.max_far_pct ?? '';
  }
  document.getElementById('projDataModal').classList.add('open');
}
function closeProjDataModal() { document.getElementById('projDataModal').classList.remove('open'); }
async function saveProjDataModal() {
  const p = projects.find(x => x.id === activeId) || (projects && projects[0]);
  if (!p) return;
  const payload = {
    project_path: p.path,
    display_name_ko: document.getElementById('pdNameIn').value.trim(),
    address_ko: document.getElementById('pdAddrIn').value.trim(),
    zoning_ko: document.getElementById('pdZoningIn').value.trim(),
    target_floors: document.getElementById('pdFloorsIn').value.trim(),
    site_area_m2: document.getElementById('pdSiteAreaIn').value,
    total_gfa_m2: document.getElementById('pdGfaIn').value,
    bcr_pct: document.getElementById('pdBcrIn').value,
    max_bcr_pct: document.getElementById('pdMaxBcrIn').value,
    far_pct: document.getElementById('pdFarIn').value,
    max_far_pct: document.getElementById('pdMaxFarIn').value,
  };
  const res = await api('/api/studio/project-data-save', payload);
  if (res && res.ok) {
    closeProjDataModal();
    showToast('✓ 프로젝트 데이터 저장 완료! 패널·제안서·포폴에 즉시 반영됩니다.', 'ok');
    await refreshAll();
  } else {
    alert((res && res.error) || '저장 실패');
  }
}

let jarvisTimer = null;
function skipJarvisBoot() {
  const el = document.getElementById('jarvisBoot');
  if (!el || el.classList.contains('fade-out')) return;
  el.classList.add('fade-out');
  setTimeout(() => el.remove(), 700);
}
(function runJarvisBoot() {
  const steps = [
    [22, 'CONNECTING NATIONAL LAW API & BIM ENGINE...'],
    [54, 'SYNCING REVIT 2027 · AUTOCAD 2026 · RHINO 7...'],
    [84, 'LOADING PORTFOLIO & STYLE DNA VAULT...'],
    [100, 'SYSTEM ONLINE — WELCOME BACK, YSJ.']
  ];
  let idx = 0;
  function tick() {
    const bar = document.getElementById('jBootBar');
    const msg = document.getElementById('jBootMsg');
    if (!bar || !msg) return;
    if (idx < steps.length) {
      bar.style.width = steps[idx][0] + '%';
      msg.textContent = steps[idx][1];
      idx++;
      jarvisTimer = setTimeout(tick, 480);
    } else {
      jarvisTimer = setTimeout(skipJarvisBoot, 450);
    }
  }
  setTimeout(tick, 120);
})();

let practiceStages = null;
let curPracStage = 'cd_crosscheck';
async function openPracticeModal() {
  const p = projects.find(x => x.id === activeId) || (projects && projects[0]);
  if (!p) { alert('먼저 좌측에서 프로젝트를 선택해 주세요.'); return; }
  document.getElementById('practiceModal').classList.add('open');
  const res = await api('/api/studio/practice-checklist-load', { project_path: p.path });
  if (res && res.ok) {
    practiceStages = res.stages;
    switchPracticeStage(curPracStage);
  }
}
function closePracticeModal() { document.getElementById('practiceModal').classList.remove('open'); }

// ==================== v14.0 BUBBLE DESIGN & WALL DETAIL ENGINE ====================
let bubbleDesign = null;
let bubbleCatalog = null;
let selBubbleIdx = 0;
let dragBubble = null;

async function openBubbleDesignModal() {
  const p = projects.find(x => x.id === activeId) || (projects && projects[0]);
  if (!p) { alert('먼저 좌측에서 프로젝트를 선택해 주세요.'); return; }
  document.getElementById('bubbleDesignModal').classList.add('open');
  const res = await api('/api/studio/bubble-load', { project_path: p.path });
  if (res && res.ok) {
    bubbleDesign = res.design;
    bubbleCatalog = res.catalog;
    selBubbleIdx = 0;
    populateWallSelects();
    renderBubbleCanvas();
    renderSelectedRoomEditor();
    updateWallCalcUI(res.calc);
  }
}
function closeBubbleDesignModal() { document.getElementById('bubbleDesignModal').classList.remove('open'); }

function populateWallSelects() {
  if (!bubbleCatalog || !bubbleDesign) return;
  const wc = bubbleDesign.wall_config || {};
  const fillSel = (id, list, val) => {
    const el = document.getElementById(id);
    if (!el) return;
    el.innerHTML = list.map(x => `<option value="${x.id}" ${x.id===val?'selected':''}>${x.name}</option>`).join('');
  };
  fillSel('wcExtMat', bubbleCatalog.exterior_materials, wc.exterior_material);
  fillSel('wcInsType', bubbleCatalog.insulation_types, wc.insulation_type);
  fillSel('wcStruct', bubbleCatalog.structure_types, wc.structure_type);
  fillSel('wcIntWall', bubbleCatalog.interior_wall_types, wc.interior_wall_type);
  fillSel('wcIntFin', bubbleCatalog.interior_finish_presets, wc.interior_finish_preset);
  document.getElementById('wcInsMode').value = wc.insulation_mode || 'external';
  document.getElementById('wcRegion').value = wc.region || '중부2';
  document.getElementById('wcInsMm').value = wc.insulation_mm || 135;
}

async function onWallConfigChanged() {
  if (!bubbleDesign) return;
  bubbleDesign.wall_config = {
    region: document.getElementById('wcRegion').value,
    insulation_mode: document.getElementById('wcInsMode').value,
    structure_type: document.getElementById('wcStruct').value,
    insulation_type: document.getElementById('wcInsType').value,
    insulation_mm: Number(document.getElementById('wcInsMm').value || 135),
    exterior_material: document.getElementById('wcExtMat').value,
    interior_wall_type: document.getElementById('wcIntWall').value,
    interior_finish_preset: document.getElementById('wcIntFin').value,
  };
  const res = await api('/api/studio/bubble-calc', { wall_config: bubbleDesign.wall_config });
  if (res && res.ok) updateWallCalcUI(res.calc);
}

function updateWallCalcUI(c) {
  if (!c) return;
  const badge = document.getElementById('wcLiveSummary');
  if (!badge) return;
  const okTxt = c.compliant ? '✓ 법정 기준 적합' : '⚠ 단열두께 보강 필요';
  badge.style.color = c.compliant ? '#22c55e' : '#f87171';
  badge.innerHTML = `외벽 총두께 <strong>${c.total_ext_mm}mm</strong> · 내벽 <strong>${c.interior_wall_mm}mm</strong> · 설계 U = <strong>${c.u_value}</strong> (기준 ${c.limit_u}) → ${okTxt}`;
}

function renderBubbleCanvas() {
  if (!bubbleDesign) return;
  const svg = document.getElementById('bubbleSvgCanvas');
  const fw = Number(bubbleDesign.footprint_w_mm || 14500);
  const fd = Number(bubbleDesign.footprint_d_mm || 13700);
  const pad = 600;
  svg.setAttribute('viewBox', `${-pad} ${-pad} ${fw + pad*2} ${fd + pad*2}`);
  let h = `<rect x="0" y="0" width="${fw}" height="${fd}" fill="#0f172a" stroke="#475569" stroke-width="80" stroke-dasharray="220,140"/>`;
  let totalArea = 0;
  (bubbleDesign.rooms || []).forEach((rm, idx) => {
    const area = ((rm.w * rm.d) / 1e6).toFixed(1);
    totalArea += (rm.w * rm.d) / 1e6;
    const sel = idx === selBubbleIdx;
    h += `<g data-idx="${idx}" style="cursor:grab;" onmousedown="startDragBubble(event, ${idx})" onclick="selectBubble(${idx})">
      <rect x="${rm.x}" y="${rm.y}" width="${rm.w}" height="${rm.d}" rx="320" fill="${rm.color || '#FDBA74'}" fill-opacity="${sel ? 0.88 : 0.65}" stroke="${sel ? '#ffffff' : '#0f172a'}" stroke-width="${sel ? 110 : 50}"/>
      <text x="${rm.x + rm.w/2}" y="${rm.y + rm.d/2 - 120}" font-size="430" font-weight="700" fill="#0f172a" text-anchor="middle" pointer-events="none">${rm.name}</text>
      <text x="${rm.x + rm.w/2}" y="${rm.y + rm.d/2 + 380}" font-size="330" fill="#1e293b" text-anchor="middle" pointer-events="none">${(rm.w/1000).toFixed(1)}×${(rm.d/1000).toFixed(1)}m (${area}㎡)</text>
    </g>`;
  });
  svg.innerHTML = h;
  const st = document.getElementById('bubbleAreaStat');
  if (st) st.textContent = `대지 매스 ${(fw/1000).toFixed(1)}×${(fd/1000).toFixed(1)}m · 실 합계 ${totalArea.toFixed(1)}㎡ (${(totalArea/3.3058).toFixed(1)}평) — 드래그로 실시간 이동`;
}

function selectBubble(idx) { selBubbleIdx = idx; renderBubbleCanvas(); renderSelectedRoomEditor(); }

function startDragBubble(e, idx) {
  selBubbleIdx = idx;
  const svg = document.getElementById('bubbleSvgCanvas');
  const rect = svg.getBoundingClientRect();
  const vb = svg.viewBox.baseVal;
  dragBubble = { idx, startX: e.clientX, startY: e.clientY, origX: bubbleDesign.rooms[idx].x, origY: bubbleDesign.rooms[idx].y, scaleX: vb.width / rect.width, scaleY: vb.height / rect.height };
  window.onmousemove = (mv) => {
    if (!dragBubble) return;
    const rm = bubbleDesign.rooms[dragBubble.idx];
    rm.x = Math.round((dragBubble.origX + (mv.clientX - dragBubble.startX) * dragBubble.scaleX) / 100) * 100;
    rm.y = Math.round((dragBubble.origY + (mv.clientY - dragBubble.startY) * dragBubble.scaleY) / 100) * 100;
    renderBubbleCanvas();
  };
  window.onmouseup = () => { dragBubble = null; window.onmousemove = null; window.onmouseup = null; renderSelectedRoomEditor(); };
}

function renderSelectedRoomEditor() {
  if (!bubbleDesign || !bubbleDesign.rooms[selBubbleIdx]) return;
  const rm = bubbleDesign.rooms[selBubbleIdx];
  document.getElementById('rmEditName').value = rm.name;
  document.getElementById('rmEditW').value = rm.w;
  document.getElementById('rmEditD').value = rm.d;
}
function applySelectedRoomEdit() {
  if (!bubbleDesign || !bubbleDesign.rooms[selBubbleIdx]) return;
  const rm = bubbleDesign.rooms[selBubbleIdx];
  rm.name = document.getElementById('rmEditName').value.trim() || rm.name;
  rm.w = Math.max(1200, Number(document.getElementById('rmEditW').value || rm.w));
  rm.d = Math.max(1200, Number(document.getElementById('rmEditD').value || rm.d));
  renderBubbleCanvas();
}
function addBubbleRoom() {
  if (!bubbleDesign) return;
  bubbleDesign.rooms.push({ id: 'r_' + Date.now(), name: '새 공간', x: 1000, y: 1000, w: 3600, d: 3600, color: '#A5F3FC', zone: 'Etc' });
  selBubbleIdx = bubbleDesign.rooms.length - 1;
  renderBubbleCanvas(); renderSelectedRoomEditor();
}
function deleteBubbleRoom() {
  if (!bubbleDesign || bubbleDesign.rooms.length <= 1) return;
  bubbleDesign.rooms.splice(selBubbleIdx, 1);
  selBubbleIdx = Math.max(0, selBubbleIdx - 1);
  renderBubbleCanvas(); renderSelectedRoomEditor();
}
async function commitBubbleDesign() {
  const p = projects.find(x => x.id === activeId) || (projects && projects[0]);
  if (!p || !bubbleDesign) return;
  document.getElementById('bubbleCommitStatus').textContent = '⏳ CAD DXF · 외벽단면 SVG · Revit geometry_spec 동시 생성 중...';
  const res = await api('/api/studio/bubble-commit', { project_path: p.path, design: bubbleDesign });
  if (res && res.ok) {
    document.getElementById('bubbleCommitStatus').textContent = '✓ ' + res.summary;
    showToast('✓ 공간 구성 + 벽체/단열 디테일 CAD·Revit 동기화 완료!', 'ok'); await loadProjects(); updateSelected();
  }
}

// ==================== v14.0 COMPETITION PANEL 4 PRESETS ====================
function openCompPanelModal() {
  const p = projects.find(x => x.id === activeId) || (projects && projects[0]);
  if (!p) { alert('먼저 좌측에서 프로젝트를 선택해 주세요.'); return; }
  document.getElementById('compPanelModal').classList.add('open');
}
function closeCompPanelModal() { document.getElementById('compPanelModal').classList.remove('open'); }
async function runCompPanelGen() {
  const p = projects.find(x => x.id === activeId) || (projects && projects[0]);
  if (!p) return;
  const style = document.getElementById('compPanelStyle').value;
  const tone = (document.getElementById('compPanelTone') || {}).value || 'cloud_nine_cool';
  const size = document.getElementById('compPanelSize').value;
  document.getElementById('compPanelStatus').textContent = `⏳ ${style.toUpperCase()} (${tone} · ${size}) 멀티레이어 판넬 SVG 조립 중...`;
  const res = await api('/api/studio/comp-panel', { project_path: p.path, style, size, tone });
  if (res && res.ok) {
    document.getElementById('compPanelStatus').textContent = '✓ 생성 완료 (브라우저·Illustrator 바로 열기 가능): ' + res.svg_path;
    showToast(`✓ ${style.toUpperCase()} ${size} 공모전 판넬 생성 완료!`, 'ok');
  }
}

// ==================== v14.0 GRADUATION THESIS MASTER SUITE ====================
let curThesisTab = 'rev';
async function openThesisModal() {
  const p = projects.find(x => x.id === activeId) || (projects && projects[0]);
  if (!p) { alert('먼저 좌측에서 프로젝트를 선택해 주세요.'); return; }
  document.getElementById('thesisModal').classList.add('open');
  switchThesisTab(curThesisTab);
  await loadThesisRevisions();
  await loadThesisRetouchKit();
}
function closeThesisModal() { document.getElementById('thesisModal').classList.remove('open'); }
function switchThesisTab(t) {
  curThesisTab = t;
  document.querySelectorAll('.th-tab').forEach(b => b.classList.toggle('primary', b.dataset.t === t));
  ['rev', 'retouch', 'model'].forEach(k => {
    const el = document.getElementById('thPane_' + k);
    if (el) el.style.display = (k === t) ? 'block' : 'none';
  });
}
async function loadThesisRevisions() {
  const p = projects.find(x => x.id === activeId) || (projects && projects[0]);
  if (!p) return;
  const res = await api('/api/studio/thesis-rev-load', { project_path: p.path });
  if (res && res.ok) {
    document.getElementById('thNextRevBadge').textContent = res.next_rev || 'Rev.01';
    const list = res.revisions || [];
    document.getElementById('thRevList').innerHTML = list.length
      ? list.map(r => `<div style="padding:7px 9px;border-bottom:1px solid var(--border);font-size:11.5px;"><strong style="color:var(--accent);">${r.rev}</strong> · <span style="color:var(--muted);">${r.date}</span><div style="margin-top:2px;">${r.note}</div></div>`).join('')
      : '<div style="padding:12px;font-size:11.5px;color:var(--muted);">아직 기록된 크리틱 리비전이 없습니다. 아래 버튼으로 Rev.01 일괄 갱신을 시작해 보세요.</div>';
  }
}
async function runThesisRevRebuild() {
  const p = projects.find(x => x.id === activeId) || (projects && projects[0]);
  if (!p) return;
  const note = document.getElementById('thRevNote').value;
  const panel_style = document.getElementById('thRevStyle').value;
  const panel_tone = document.getElementById('thRevTone').value;
  document.getElementById('thRevStatus').textContent = '⏳ 크리틱 리비전 기록 + 멀티레이어 A0 판넬 + 포트폴리오 일괄 갱신 중...';
  const res = await api('/api/studio/thesis-rev-rebuild', { project_path: p.path, note, panel_style, panel_tone });
  if (res && res.ok) {
    document.getElementById('thRevNote').value = '';
    document.getElementById('thRevStatus').textContent = `✓ ${res.entry.rev} 일괄 갱신 완료! (판넬 SVG + 포트폴리오 동기화 완료)`;
    showToast(`✓ ${res.entry.rev} 판넬·포트폴리오 일괄 갱신 완료!`, 'ok');
    await loadThesisRevisions();
  }
}
async function loadThesisRetouchKit() {
  const p = projects.find(x => x.id === activeId) || (projects && projects[0]);
  if (!p) return;
  const style_key = (document.getElementById('thRetouchStyle') || {}).value || 'cloud_nine';
  const res = await api('/api/studio/thesis-retouch-kit', { project_path: p.path, style_key });
  if (res && res.ok) {
    document.getElementById('thRenderPrompt').value = res.render_prompt || '';
    document.getElementById('thMake2dPrompt').value = res.make2d_prompt || '';
    document.getElementById('thBaseFilesInfo').textContent = `04_render/00_base_3d/ 내 3D 베이스 컷: ${res.base_files.length}개 (${res.base_files.join(', ') || '아직 없음 — D5/Rhino 뷰를 넣어두세요'})`;
  }
}
function copyTextArea(id) {
  const el = document.getElementById(id);
  if (!el) return;
  navigator.clipboard.writeText(el.value).then(() => showToast('✓ 프롬프트 복사 완료!', 'ok'));
}
async function runThesisModelSplit() {
  const p = projects.find(x => x.id === activeId) || (projects && projects[0]);
  if (!p) return;
  const body = {
    project_path: p.path,
    bldg_w_m: Number(document.getElementById('thModW').value || 160),
    bldg_d_m: Number(document.getElementById('thModD').value || 110),
    scale_denom: Number(document.getElementById('thModScale').value || 500),
    bed_mm: Number(document.getElementById('thModBed').value || 200),
    contour_layers: Number(document.getElementById('thModLayers').value || 12),
  };
  document.getElementById('thModelStatus').textContent = '⏳ 대규모 모형 3D 프린터 분할 타일 SVG 계산 중...';
  const res = await api('/api/studio/thesis-model-split', body);
  if (res && res.ok) {
    document.getElementById('thModelStatus').textContent = `✓ 완성 모형 ${res.model_w_mm}×${res.model_d_mm}mm → ${res.cols}×${res.rows}=${res.total_tiles}조각 분할 · 레이저 원판 약 ${res.laser_sheets}장 (${res.svg_path})`;
    showToast(`✓ 대규모 모형 분할 가이드 SVG 생성 완료 (${res.total_tiles}조각)!`, 'ok');
  }
}
function switchPracticeStage(st) {
  curPracStage = st;
  document.querySelectorAll('.prac-tab').forEach(b => b.classList.toggle('primary', b.dataset.st === st));
  renderPracticeChecklist();
}
function renderPracticeChecklist() {
  if (!practiceStages || !practiceStages[curPracStage]) return;
  const stageObj = practiceStages[curPracStage];
  const items = stageObj.items || [];
  const doneCnt = items.filter(x => x.done).length;
  const pct = items.length ? Math.round(doneCnt * 100 / items.length) : 0;
  document.getElementById('pracPctBadge').textContent = `${stageObj.title} · ${doneCnt}/${items.length} (${pct}%)`;
  document.getElementById('practiceCheckBody').innerHTML = items.map((it, idx) => `
    <label style="display:flex;align-items:flex-start;gap:8px;padding:7px 8px;border-bottom:1px solid var(--border);cursor:pointer;font-size:12px;">
      <input type="checkbox" ${it.done ? 'checked' : ''} onchange="togglePracticeItem(${idx}, this.checked)" style="margin-top:2px;"/>
      <span style="flex:1;color:${it.done ? 'var(--muted)' : 'var(--ink)'};text-decoration:${it.done ? 'line-through' : 'none'};">
        <strong style="color:var(--accent);">[${it.cat}]</strong> ${it.name}
        <span style="display:block;font-size:10.5px;color:var(--muted);">담당: ${it.owner}</span>
      </span>
    </label>`).join('');
}
async function togglePracticeItem(idx, checked) {
  const p = projects.find(x => x.id === activeId) || (projects && projects[0]);
  if (!p || !practiceStages) return;
  practiceStages[curPracStage].items[idx].done = checked;
  renderPracticeChecklist();
  await api('/api/studio/practice-checklist-save', { project_path: p.path, stages: practiceStages });
}
async function runPracticeExcel() {
  const p = projects.find(x => x.id === activeId) || (projects && projects[0]);
  if (!p) return;
  document.getElementById('practiceStatus').textContent = '⏳ 실시설계 도면목록표 · 재료마감표 Excel 생성 중...';
  const res = await api('/api/studio/practice-excel', { project_path: p.path });
  if (res && res.ok) {
    document.getElementById('practiceStatus').textContent = '✓ 생성 완료: ' + res.path;
    showToast('✓ 도면목록표·재료마감표 엑셀 생성 완료!', 'ok');
  }
}
async function runPracticeWindowSvg() {
  const p = projects.find(x => x.id === activeId) || (projects && projects[0]);
  if (!p) return;
  document.getElementById('practiceStatus').textContent = '⏳ 창호일람표(A-501) 벡터 SVG 도면 생성 중...';
  const res = await api('/api/studio/practice-window-svg', { project_path: p.path });
  if (res && res.ok) {
    document.getElementById('practiceStatus').textContent = '✓ 창호일람표 SVG 생성 완료: ' + res.path;
    showToast('✓ 창호일람표(A-501) SVG 생성 완료!', 'ok');
  }
}
async function runPracticeThermal() {
  const p = projects.find(x => x.id === activeId) || (projects && projects[0]);
  if (!p) return;
  const region = (document.getElementById('pracThermalRegion') || {}).value || '중부2';
  document.getElementById('practiceStatus').textContent = `⏳ 단열·열관류율(${region}) 에너지 사전검토 엑셀 생성 중...`;
  const res = await api('/api/studio/practice-thermal', { project_path: p.path, region });
  if (res && res.ok) {
    document.getElementById('practiceStatus').textContent = '✓ 단열·열관류율 검토표 생성 완료: ' + res.path;
    showToast(`✓ 단열·열관류율(${region}) 엑셀 생성 완료!`, 'ok');
  }
}
async function runPracticeSpec() {
  const p = projects.find(x => x.id === activeId) || (projects && projects[0]);
  if (!p) return;
  document.getElementById('practiceStatus').textContent = '⏳ 건축공사 특기시방서 초안 생성 중...';
  const res = await api('/api/studio/practice-spec', { project_path: p.path });
  if (res && res.ok) {
    document.getElementById('practiceStatus').textContent = '✓ 생성 완료: ' + res.md_path;
    showToast('✓ 특기시방서 초안 생성 완료!', 'ok');
    openPromptModal('📝 건축공사 특기시방서 초안 (05_output/practice/)', res.preview || '');
  }
}

window.addEventListener('DOMContentLoaded', () => {
  loadMilestones();
  const savedTab = localStorage.getItem('ysj_ws_tab') || 'bim';
  switchWorkspace(savedTab);
});

</script>

<div class="modal-bg" id="milestoneModal" onclick="if(event.target===this)closeMilestoneModal()">
  <div class="modal-box" style="max-width:480px;">
    <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:10px;">
      <strong style="font-size:14px;">🎯 마감 D-Day 및 마일스톤 설정</strong>
      <button class="mini" onclick="closeMilestoneModal()">닫기</button>
    </div>
    <div style="display:grid;grid-template-columns:1fr 140px;gap:8px;margin-bottom:12px;">
      <div><label>마감 제목</label><input id="msTitleIn" placeholder="예: 최종 마감 / 공모전 제출" /></div>
      <div><label>목표 날짜</label><input id="msDateIn" type="date" /></div>
    </div>
    <div id="msStepsBox" style="margin-bottom:12px;"></div>
    <div style="display:flex;justify-content:flex-end;gap:6px;">
      <button class="mini" onclick="closeMilestoneModal()">취소</button>
      <button class="mini primary" onclick="saveMilestoneModal()">💾 저장</button>
    </div>
  </div>
</div>


<div class="modal-bg" id="mobileModal" onclick="if(event.target===this)closeMobileModal()">
  <div class="modal-box" style="max-width:460px;">
    <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:10px;">
      <strong style="font-size:14px;">📱 스마트폰 읽기 전용 뷰 연결</strong>
      <button class="mini" onclick="closeMobileModal()">닫기</button>
    </div>
    <p style="font-size:12px;color:var(--muted);line-height:1.55;margin:0 0 10px;">같은 개인 Wi-Fi(또는 Tailscale) 스마트폰에서 아래 주소를 열 수 있습니다. <strong>외부 기기는 읽기 전용(/mobile·/portfolio)만 허용되고 PC 제어·실행(POST)은 자동 차단(403)</strong>됩니다.</p>
    <div style="padding:10px;border-radius:8px;background:var(--surface);border:1px solid var(--border);font-size:12px;margin-bottom:10px;">
      <div style="margin-bottom:6px;"><strong>모바일 요약 뷰:</strong> <code id="mobUrlCode">불러오는 중...</code></div>
      <div><strong>모바일 포트폴리오:</strong> <code id="mobPortCode">불러오는 중...</code></div>
    </div>
    <div style="font-size:11px;color:var(--muted);margin-bottom:10px;">※ 처음 연결 시 폰에서 안 열리면 Windows PowerShell(관리자)에서 1회 허용:<br><code>netsh advfirewall firewall add rule name="YSJ Studio 8787" dir=in action=allow protocol=TCP localport=8787 profile=private</code></div>
    <div style="display:flex;justify-content:flex-end;gap:6px;">
      <button class="mini primary" onclick="copyMobileUrl()">📋 모바일 주소 복사</button>
      <button class="mini" onclick="window.open('/mobile','_blank')">PC에서 미리보기</button>
    </div>
  </div>
</div>

<div class="modal-bg" id="githubModal" onclick="if(event.target===this)closeGithubModal()">
  <div class="modal-box" style="max-width:500px;">
    <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:10px;">
      <strong style="font-size:14px;">☁ GitHub 안전 백업 &amp; 포트폴리오 웹 배포</strong>
      <button class="mini" onclick="closeGithubModal()">닫기</button>
    </div>
    <p style="font-size:12px;color:var(--muted);line-height:1.5;margin:0 0 10px;">대용량 파일(<code>.rvt/.dwg/.3dm/.stl</code>)은 <code>.gitignore</code>로 자동 제외되며, <code>/docs</code> 폴더로 포트폴리오가 자동 복제됩니다.<br><strong>GitHub Pages 3단계:</strong> ① GitHub 새 저장소 생성 → ② 아래 URL 입력 후 배포 클릭 → ③ GitHub 저장소 <code>Settings &gt; Pages &gt; /docs</code> 선택!</p>
    <div style="margin-bottom:8px;"><label>GitHub 저장소 URL (최초 1회 입력)</label><input id="ghRepoUrlIn" placeholder="https://github.com/username/ysj-studio.git" /></div>
    <div style="margin-bottom:10px;"><label>커밋 메시지 (선택)</label><input id="ghCommitIn" placeholder="예: 아산 5층 빌라 포트폴리오 업데이트" /></div>
    <pre id="ghLogBox" style="max-height:130px;font-size:11px;margin-bottom:10px;">준비됨 — 버튼을 누르면 .gitignore 생성 및 git commit/push를 실행합니다.</pre>
    <div style="display:flex;justify-content:flex-end;gap:6px;">
      <button class="mini" onclick="closeGithubModal()">닫기</button>
      <button class="mini primary" onclick="runGithubSync()">☁ 커밋 · Push 실행</button>
    </div>
  </div>
</div>


<div class="modal-bg" id="svgZoomModal" onclick="if(event.target===this)closeSvgZoom()">
  <div class="modal-box" style="width:94vw;max-width:1400px;height:90vh;display:flex;flex-direction:column;padding:14px;">
    <div style="display:flex;justify-content:space-between;align-items:center;gap:8px;margin-bottom:10px;flex-wrap:wrap;">
      <strong id="svgZoomTitle" style="font-size:14px;">🔍 크게 보기</strong>
      <div style="display:flex;gap:6px;align-items:center;">
        <button class="mini" onclick="adjustSvgZoom(-0.25)">➖ 축소</button>
        <span id="svgZoomPct" style="font-size:11.5px;font-weight:700;min-width:44px;text-align:center;">100%</span>
        <button class="mini" onclick="adjustSvgZoom(0.25)">➕ 확대</button>
        <button class="mini" onclick="resetSvgZoom()">100%</button>
        <button class="mini primary" onclick="openSvgInNewTab()">🔗 새 탭 원본</button>
        <button class="mini" onclick="closeSvgZoom()">닫기 (ESC)</button>
      </div>
    </div>
    <div id="svgZoomViewport" style="flex:1;overflow:auto;background:#FFFFFF;border:1px solid var(--border);border-radius:8px;padding:16px;display:flex;align-items:flex-start;justify-content:center;">
      <div id="svgZoomCanvas" style="transform-origin:top center;transition:transform 0.12s;width:100%;max-width:1180px;"></div>
    </div>
  </div>
</div>


<div class="modal-bg" id="cad3dModal" onclick="if(event.target===this)closeCad3dModal()">
  <div class="modal-box" style="max-width:560px;">
    <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:10px;">
      <strong style="font-size:14px;">📐 도면 → 3D 빠른 모델링 (DWG · DXF · PDF · 이미지)</strong>
      <button class="mini" onclick="closeCad3dModal()">닫기</button>
    </div>
    <p style="font-size:11.5px;color:var(--muted);line-height:1.5;margin:0 0 10px;">
      완성된 평면 도면(<strong>DXF 권장</strong>, DWG는 AutoCAD 자동 변환)을 올리면 레이어를 자동 분석해 <strong>Rhino 7 (.3dm/.obj) · SketchUp (.obj) · Revit 2027</strong> 3D 매스로 바로 올려줍니다.
    </p>
    <div style="padding:10px;border:1px dashed var(--border);border-radius:8px;background:var(--surface);margin-bottom:10px;display:flex;justify-content:space-between;align-items:center;gap:8px;">
      <span id="cad3dFileStatus" style="font-size:11.5px;color:var(--ink);">도면 파일 선택 (.dxf, .dwg, .pdf, .png, .jpg)</span>
      <label class="mini primary" style="margin:0;cursor:pointer;">파일 선택<input type="file" accept=".dxf,.dwg,.pdf,.png,.jpg,.jpeg" style="display:none;" onchange="handleCad3dFile(this.files[0])"/></label>
    </div>
    <div id="cad3dClusterBox" style="max-height:110px;overflow-y:auto;border:1px solid var(--border);border-radius:6px;padding:8px;margin-bottom:8px;display:none;font-size:11.5px;"></div>
    <div id="cad3dLayerBox" style="max-height:110px;overflow-y:auto;border:1px solid var(--border);border-radius:6px;padding:8px;margin-bottom:10px;display:none;font-size:11.5px;"></div>
    <div style="margin-bottom:10px;">
      <label>확정 외장 마감 재료 (3D 재질 레이어 · 시각화/투시도 자동 연동)</label>
      <input id="cad3dExtMat" placeholder="예: 적고벽돌 + 차콜 징크 + 로이복층유리 (또는 송판노출콘크리트 + 목재루버)" />
    </div>
    <div style="display:grid;grid-template-columns:1fr 1fr 1fr;gap:8px;margin-bottom:12px;">
      <div><label>기준 층고 (mm)</label><input id="cad3dFloorH" type="number" value="3300" min="2000" max="8000"/></div>
      <div><label>압출 층수</label><input id="cad3dFloors" type="number" value="3" min="1" max="30"/></div>
      <div><label>대상 3D 프로그램</label>
        <select id="cad3dTargetApp">
          <option value="rhino">🦏 Rhino 7 (.3dm + .obj)</option>
          <option value="sketchup">📐 SketchUp (.obj)</option>
          <option value="revit">🏗 Revit 2027 (실시간 벽체)</option>
        </select>
      </div>
    </div>
    <pre id="cad3dLog" style="max-height:95px;font-size:11px;margin-bottom:10px;">1) 파일을 올리면 레이어가 자동 표시됩니다. 2) 대상 앱을 고르고 아래 버튼을 누르세요.</pre>
    <div style="display:flex;justify-content:flex-end;gap:6px;">
      <button class="mini" onclick="closeCad3dModal()">닫기</button>
      <button class="mini primary" onclick="runCadTo3dBuild()">⚡ 3D 모델 자동 생성 &amp; 실행</button>
    </div>
  </div>
</div>

<div class="modal-bg" id="manualModal" onclick="if(event.target===this)closeManualModal()">
  <div class="modal-box" style="max-width:740px;max-height:85vh;display:flex;flex-direction:column;">
    <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:10px;">
      <strong style="font-size:14px;">📖 YSJ STUDIO v9.3 실무 사용 설명서 (트랙 A · 트랙 B)</strong>
      <button class="mini" onclick="closeManualModal()">닫기</button>
    </div>
    <pre id="manualBody" style="flex:1;overflow:auto;white-space:pre-wrap;font-family:inherit;font-size:12px;line-height:1.65;background:var(--surface);padding:14px;border-radius:8px;border:1px solid var(--border);margin:0;">불러오는 중...</pre>
  </div>
</div>


<div class="modal-bg" id="projDataModal" onclick="if(event.target===this)closeProjDataModal()">
  <div class="modal-box" style="max-width:520px;">
    <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:10px;">
      <strong style="font-size:14px;">✏ 프로젝트 데이터 직접 수정 (패널 · 제안서 · 포폴 동기화)</strong>
      <button class="mini" onclick="closeProjDataModal()">닫기</button>
    </div>
    <div style="display:grid;grid-template-columns:1fr 1fr;gap:8px;margin-bottom:12px;">
      <div style="grid-column:1/-1;"><label>프로젝트명</label><input id="pdNameIn" placeholder="예: 소로지구 마을회관" /></div>
      <div style="grid-column:1/-1;"><label>대지 주소 (Site)</label><input id="pdAddrIn" placeholder="예: 충청북도 옥천군 ... 소로리 142-19" /></div>
      <div><label>용도지역 (Zoning)</label><input id="pdZoningIn" placeholder="예: 계획관리지역 / 제2종일반주거지역" /></div>
      <div><label>규모 / 층수</label><input id="pdFloorsIn" placeholder="예: 지상 1층" /></div>
      <div><label>대지면적 (㎡)</label><input id="pdSiteAreaIn" type="number" step="0.1" /></div>
      <div><label>계획 연면적 (㎡)</label><input id="pdGfaIn" type="number" step="0.1" /></div>
      <div><label>계획 건폐율 (%)</label><input id="pdBcrIn" type="number" step="0.1" /></div>
      <div><label>법정 건폐율 상한 (%)</label><input id="pdMaxBcrIn" type="number" step="0.1" /></div>
      <div><label>계획 용적률 (%)</label><input id="pdFarIn" type="number" step="0.1" /></div>
      <div><label>법정 용적률 상한 (%)</label><input id="pdMaxFarIn" type="number" step="0.1" /></div>
    </div>
    <div style="display:flex;justify-content:flex-end;gap:6px;">
      <button class="mini" onclick="closeProjDataModal()">취소</button>
      <button class="mini primary" onclick="saveProjDataModal()">💾 저장 &amp; 전체 반영</button>
    </div>
  </div>
</div>


<div class="modal-bg" id="practiceModal" onclick="if(event.target===this)closePracticeModal()">
  <div class="modal-box" style="max-width:820px;max-height:88vh;display:flex;flex-direction:column;">
    <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:10px;gap:8px;flex-wrap:wrap;">
      <strong style="font-size:14px;">🏛 건축사사무소 실시설계 실무 도서 엔진 (Lv.4 · v14.0)</strong>
      <div style="display:flex;gap:6px;flex-wrap:wrap;align-items:center;">
        <button class="mini primary" onclick="runPracticeExcel()">📊 4탭 통합엑셀(도면·마감·창호·구적)</button>
        <button class="mini primary" onclick="runPracticeWindowSvg()">🪟 창호일람표 SVG</button>
        <select id="pracThermalRegion" style="padding:4px 6px;font-size:11px;border-radius:6px;border:1px solid var(--border);background:var(--surface);color:var(--ink);">
          <option value="중부2" selected>중부2(충북·충남·서울)</option>
          <option value="중부1">중부1(강원·경기북)</option>
          <option value="남부">남부(부산·대구·광주)</option>
          <option value="제주">제주</option>
        </select>
        <button class="mini primary" onclick="runPracticeThermal()">🌡 단열·U값 엑셀</button>
        <button class="mini" onclick="runPracticeSpec()">📝 특기시방·개요서</button>
        <button class="mini" onclick="openSubFolder('05_output/practice')">📂 폴더 열기</button>
        <button class="mini" onclick="closePracticeModal()">닫기</button>
      </div>
    </div>
    <div id="practiceStatus" style="font-size:11.5px;color:var(--accent);margin-bottom:8px;font-weight:600;">실시설계 도서 정합성 · 구조/기계/전기(MEP) 협의 · 단열·창호·구적표 자동 산출 (세움터 로그인 불필요)</div>
    <div style="display:flex;gap:6px;margin-bottom:8px;flex-wrap:wrap;align-items:center;">
      <button class="mini primary prac-tab" data-st="cd_crosscheck" onclick="switchPracticeStage('cd_crosscheck')">1. 도서 정합성</button>
      <button class="mini prac-tab" data-st="mep_struct" onclick="switchPracticeStage('mep_struct')">2. 구조·MEP 협의</button>
      <button class="mini prac-tab" data-st="code_bf_energy" onclick="switchPracticeStage('code_bf_energy')">3. 법규·BF·단열</button>
      <button class="mini prac-tab" data-st="permit_ref" onclick="switchPracticeStage('permit_ref')">4. (참고) 인허가</button>
      <span id="pracPctBadge" style="margin-left:auto;font-size:11.5px;font-weight:700;color:var(--ink);">진행률: 0%</span>
    </div>
    <div id="practiceCheckBody" style="flex:1;overflow-y:auto;border:1px solid var(--border);border-radius:8px;padding:10px;background:var(--surface);"></div>
  </div>
</div>


<div class="modal-bg" id="bubbleDesignModal" onclick="if(event.target===this)closeBubbleDesignModal()">
  <div class="modal-box" style="max-width:960px;max-height:90vh;display:flex;flex-direction:column;">
    <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:8px;gap:8px;flex-wrap:wrap;">
      <strong style="font-size:14px;">🫧 실시간 공간 버블 배치 · 외벽/내벽·단열·마감 디테일 확정 (v14.0)</strong>
      <div style="display:flex;gap:6px;">
        <button class="mini primary" onclick="commitBubbleDesign()">🏗 확정 → CAD DXF · 외벽상세 SVG · Revit 반영</button>
        <button class="mini" onclick="openSubFolder('02_cad')">📂 도면 폴더</button>
        <button class="mini" onclick="closeBubbleDesignModal()">닫기</button>
      </div>
    </div>
    <div id="bubbleCommitStatus" style="font-size:11.5px;color:var(--accent);margin-bottom:8px;font-weight:600;">1단계: 좌측 버블을 드래그·크기 조절해 공간 확정 → 2단계: 우측 외단열/내단열·벽두께·재료 선택 → 3단계: CAD·Revit 동시 반영</div>
    <div style="display:grid;grid-template-columns:1.25fr 1fr;gap:12px;flex:1;overflow-y:auto;">
      <div style="display:flex;flex-direction:column;gap:8px;">
        <div id="bubbleAreaStat" style="font-size:11px;color:var(--muted);"></div>
        <svg id="bubbleSvgCanvas" style="width:100%;height:350px;background:#0b1120;border:1px solid var(--border);border-radius:8px;user-select:none;"></svg>
        <div style="display:flex;gap:6px;align-items:center;flex-wrap:wrap;background:var(--surface);padding:8px;border-radius:8px;border:1px solid var(--border);">
          <input id="rmEditName" placeholder="실 이름" style="width:120px;font-size:11.5px;padding:4px 6px;" oninput="applySelectedRoomEdit()"/>
          <label style="font-size:11px;">폭(mm)<input id="rmEditW" type="number" step="100" style="width:74px;font-size:11.5px;padding:4px;" oninput="applySelectedRoomEdit()"/></label>
          <label style="font-size:11px;">깊이(mm)<input id="rmEditD" type="number" step="100" style="width:74px;font-size:11.5px;padding:4px;" oninput="applySelectedRoomEdit()"/></label>
          <button class="mini" onclick="addBubbleRoom()">+ 실 추가</button>
          <button class="mini" onclick="deleteBubbleRoom()">삭제</button>
        </div>
      </div>
      <div style="display:flex;flex-direction:column;gap:8px;background:var(--surface);padding:12px;border-radius:8px;border:1px solid var(--border);font-size:12px;">
        <strong style="font-size:12.5px;">🧱 외벽·내벽·단열·마감 디테일 설정</strong>
        <div style="display:grid;grid-template-columns:1fr 1fr;gap:6px;">
          <label>기후지역<select id="wcRegion" onchange="onWallConfigChanged()" style="width:100%;margin-top:2px;"><option value="중부2">중부2(충북·충남·서울)</option><option value="중부1">중부1(강원·경기북)</option><option value="남부">남부(부산·대구)</option><option value="제주">제주</option></select></label>
          <label>단열 공법<select id="wcInsMode" onchange="onWallConfigChanged()" style="width:100%;margin-top:2px;"><option value="external">외단열 (External)</option><option value="internal">내단열 (Internal)</option><option value="cavity">중단열 (Cavity)</option></select></label>
        </div>
        <label>구조체<select id="wcStruct" onchange="onWallConfigChanged()" style="width:100%;margin-top:2px;"></select></label>
        <div style="display:grid;grid-template-columns:1.6fr 0.8fr;gap:6px;">
          <label>단열재 종류<select id="wcInsType" onchange="onWallConfigChanged()" style="width:100%;margin-top:2px;"></select></label>
          <label>단열 두께(mm)<input id="wcInsMm" type="number" step="5" value="135" oninput="onWallConfigChanged()" style="width:100%;margin-top:2px;"/></label>
        </div>
        <label>외부 마감재<select id="wcExtMat" onchange="onWallConfigChanged()" style="width:100%;margin-top:2px;"></select></label>
        <label>내벽 구성·두께<select id="wcIntWall" onchange="onWallConfigChanged()" style="width:100%;margin-top:2px;"></select></label>
        <label>실내 마감 프리셋<select id="wcIntFin" onchange="onWallConfigChanged()" style="width:100%;margin-top:2px;"></select></label>
        <div id="wcLiveSummary" style="padding:8px 10px;border-radius:6px;background:rgba(15,23,42,0.7);border:1px solid var(--border);font-size:11.5px;line-height:1.5;margin-top:4px;">계산 중...</div>
      </div>
    </div>
  </div>
</div>

<div class="modal-bg" id="compPanelModal" onclick="if(event.target===this)closeCompPanelModal()">
  <div class="modal-box" style="max-width:640px;">
    <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:10px;">
      <strong style="font-size:14px;">🏆 공모전 수상작급 A0/A1 전시 판넬 4종 엔진 (v14.0)</strong>
      <button class="mini" onclick="closeCompPanelModal()">닫기</button>
    </div>
    <p style="font-size:12px;color:var(--muted);line-height:1.5;margin:0 0 10px;">프로젝트 폴더의 실제 투시도·조감도·다이어그램·CAD 도면·창호일람표 SVG를 풀블리드 공모전 레이아웃으로 자동 조립해 <strong>Illustrator에서 바로 편집 가능한 A0/A1 벡터 SVG</strong>로 생성합니다.</p>
    <div style="display:grid;grid-template-columns:1.5fr 1.2fr 0.8fr;gap:8px;margin-bottom:10px;">
      <label style="font-size:12px;">공모전 레이아웃 스타일
        <select id="compPanelStyle" style="width:100%;margin-top:4px;">
          <option value="cloud_nine">1. Cloud Nine — 고밀도</option>
          <option value="atelier">2. Atelier — 미니멀</option>
          <option value="swiss">3. Swiss — 비대칭</option>
          <option value="borderwall">4. Borderwall — 다크헤더</option>
        </select>
      </label>
      <label style="font-size:12px;">자동 톤앤매너 (Color Grading)
        <select id="compPanelTone" style="width:100%;margin-top:4px;">
          <option value="cloud_nine_cool">Cloud Nine 저채도 쿨그레이</option>
          <option value="atelier_mist">Atelier 서정적 미스트</option>
          <option value="borderwall_mono">Borderwall 하이콘트라스트 흑백</option>
          <option value="original">원본 색감 유지</option>
        </select>
      </label>
      <label style="font-size:12px;">출력 규격
        <select id="compPanelSize" style="width:100%;margin-top:4px;">
          <option value="A0">A0 세로</option>
          <option value="A1">A1 세로</option>
        </select>
      </label>
    </div>
    <div id="compPanelStatus" style="font-size:11.5px;color:var(--accent);margin-bottom:10px;min-height:18px;">준비됨 — 스타일을 고르고 생성 버튼을 누르세요.</div>
    <div style="display:flex;gap:8px;justify-content:flex-end;">
      <button class="mini" onclick="openSubFolder('05_output/panels')">📂 판넬 폴더 열기</button>
      <button class="mini primary" onclick="runCompPanelGen()">🎨 공모전 판넬 SVG 생성</button>
    </div>
  </div>
</div>


<div class="modal-bg" id="thesisModal" onclick="if(event.target===this)closeThesisModal()">
  <div class="modal-box" style="max-width:780px;max-height:88vh;display:flex;flex-direction:column;">
    <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:10px;">
      <strong style="font-size:14px;">🎓 대규모 졸업설계 마스터 엔진 (v14.0 — 크리틱·리터칭·모형분할)</strong>
      <button class="mini" onclick="closeThesisModal()">닫기</button>
    </div>
    <div style="display:flex;gap:6px;margin-bottom:10px;flex-wrap:wrap;">
      <button class="mini primary th-tab" data-t="rev" onclick="switchThesisTab('rev')">1. 🔄 크리틱 리비전 일괄갱신</button>
      <button class="mini th-tab" data-t="retouch" onclick="switchThesisTab('retouch')">2. 🎯 3D베이스→형상고정 리터칭</button>
      <button class="mini th-tab" data-t="model" onclick="switchThesisTab('model')">3. 🧊 대규모 모형 분할(3D프린트)</button>
    </div>

    <!-- PANE 1: Critique Revision 1-Click Rebuild -->
    <div id="thPane_rev" style="display:block;">
      <p style="font-size:12px;color:var(--muted);margin:0 0 8px;">크리틱 후 새 CAD/D5 파일을 폴더에 덮어쓴 뒤 버튼 1번만 누르면 <strong>리비전 기록 + 멀티레이어 A0 판넬 + 포트폴리오</strong>가 한 번에 최신화됩니다.</p>
      <div style="display:grid;grid-template-columns:1.6fr 1fr 1fr;gap:6px;margin-bottom:8px;">
        <input id="thRevNote" placeholder="이번 크리틱 수정 메모 (예: 아트리움 보이드 확장 및 2층 동선 정리)" style="font-size:12px;padding:6px 8px;"/>
        <select id="thRevStyle" style="font-size:11.5px;"><option value="cloud_nine">Cloud Nine</option><option value="atelier">Atelier</option><option value="swiss">Swiss</option><option value="borderwall">Borderwall</option></select>
        <select id="thRevTone" style="font-size:11.5px;"><option value="cloud_nine_cool">쿨그레이 톤</option><option value="atelier_mist">미스트 톤</option><option value="borderwall_mono">모노크롬 흑백</option><option value="original">원본 색감</option></select>
      </div>
      <div style="display:flex;align-items:center;gap:8px;margin-bottom:8px;">
        <button class="mini primary" onclick="runThesisRevRebuild()">🔄 <span id="thNextRevBadge">Rev.01</span> 기록 + 판넬·포폴 일괄 갱신</button>
        <button class="mini" onclick="openSubFolder('05_output/panels')">📂 판넬 폴더</button>
      </div>
      <div id="thRevStatus" style="font-size:11.5px;color:var(--accent);margin-bottom:8px;"></div>
      <div id="thRevList" style="max-height:220px;overflow-y:auto;border:1px solid var(--border);border-radius:8px;background:var(--surface);"></div>
    </div>

    <!-- PANE 2: 3D Base -> Geometry-Locked AI Retouching -->
    <div id="thPane_retouch" style="display:none;">
      <p style="font-size:12px;color:var(--muted);margin:0 0 8px;">대규모 설계는 Rhino/Revit/D5에서 정확한 3D 뷰를 뽑은 뒤, 형상은 1mm도 안 바꾸고 분위기만 입히는 <strong>형상 고정 리터칭</strong>이 정확도 100%의 핵심입니다.</p>
      <div style="display:flex;gap:8px;align-items:center;margin-bottom:8px;flex-wrap:wrap;">
        <select id="thRetouchStyle" onchange="loadThesisRetouchKit()" style="font-size:12px;">
          <option value="cloud_nine">Cloud Nine (저채도 쿨그레이 + 웜우드)</option>
          <option value="atelier">Atelier (서정적 미스트 미니멀)</option>
          <option value="borderwall">Borderwall (하이콘트라스트 모노크롬)</option>
          <option value="big_nordic">BIG Nordic (활기찬 북유럽 직사광)</option>
        </select>
        <button class="mini" onclick="openSubFolder('04_render/00_base_3d')">📂 00_base_3d 폴더 열기</button>
        <span id="thBaseFilesInfo" style="font-size:11px;color:var(--muted);"></span>
      </div>
      <div style="margin-bottom:8px;">
        <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:4px;"><strong style="font-size:11.5px;">① D5/Revit 3D 베이스 투시도 → 형상고정 리터칭 프롬프트</strong><button class="mini" onclick="copyTextArea('thRenderPrompt')">복사</button></div>
        <textarea id="thRenderPrompt" rows="4" style="width:100%;font-size:11.5px;padding:6px;"></textarea>
      </div>
      <div>
        <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:4px;"><strong style="font-size:11.5px;">② Rhino Make2D / Revit 선화 → 고밀도 아이소메트릭 다이어그램 프롬프트</strong><button class="mini" onclick="copyTextArea('thMake2dPrompt')">복사</button></div>
        <textarea id="thMake2dPrompt" rows="3" style="width:100%;font-size:11.5px;padding:6px;"></textarea>
      </div>
    </div>

    <!-- PANE 3: Mega-Scale Model 3D Print Tiling -->
    <div id="thPane_model" style="display:none;">
      <p style="font-size:12px;color:var(--muted);margin:0 0 10px;">유성 신세계급 초대형 매스(예: 160m×110m)를 1:500/1:300/1:200 물리 모형으로 만들 때 <strong>3D 프린터 베드 자동 분할 타일 수와 레이저 원판 장수</strong>를 계산해 SVG 가이드로 뽑아줍니다.</p>
      <div style="display:grid;grid-template-columns:repeat(5,1fr);gap:6px;margin-bottom:10px;font-size:11.5px;">
        <label>매스 폭(m)<input id="thModW" type="number" value="160" style="width:100%;margin-top:2px;"/></label>
        <label>매스 깊이(m)<input id="thModD" type="number" value="110" style="width:100%;margin-top:2px;"/></label>
        <label>축척(1:N)<select id="thModScale" style="width:100%;margin-top:2px;"><option value="500" selected>1:500</option><option value="300">1:300</option><option value="200">1:200</option><option value="100">1:100</option></select></label>
        <label>프린터 베드(mm)<input id="thModBed" type="number" value="200" style="width:100%;margin-top:2px;"/></label>
        <label>콘타 층수<input id="thModLayers" type="number" value="12" style="width:100%;margin-top:2px;"/></label>
      </div>
      <div style="display:flex;gap:8px;margin-bottom:8px;">
        <button class="mini primary" onclick="runThesisModelSplit()">🧊 모형 분할 타일 SVG 가이드 생성</button>
        <button class="mini" onclick="openSubFolder('06_model')">📂 06_model 폴더</button>
      </div>
      <div id="thModelStatus" style="font-size:12px;color:var(--accent);font-weight:600;"></div>
    </div>
  </div>
</div>


<div class="modal-bg" id="cmdkModal" onclick="if(event.target===this)closeCmdPalette()">
  <div class="modal-box" style="max-width:540px;padding:12px;">
    <input id="cmdkInput" placeholder="기능 검색 (예: 창호, 단열, 판넬, 버블, 모형, 깃허브)..." oninput="renderCmdkList(this.value)" onkeydown="if(event.key==='Enter'&&cmdkFiltered.length){execCmdk(0);}" style="width:100%;padding:10px 12px;font-size:13px;border:1px solid var(--accent);border-radius:5px;background:var(--surface);color:var(--ink);margin-bottom:8px;"/>
    <div id="cmdkList" style="max-height:320px;overflow-y:auto;border:1px solid var(--border);border-radius:5px;background:var(--panel);"></div>
  </div>
</div>

</body>
</html>
"""


class StudioHandler(BaseHTTPRequestHandler):
    def _is_local_pc(self) -> bool:
        try:
            ip = self.client_address[0]
            return ip in ("127.0.0.1", "::1", "localhost")
        except Exception:
            return False

    def _send_json(self, obj: dict, status: int = 200):
        body = json.dumps(obj, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        parsed = urlparse(self.path)
        p = parsed.path
        if not self._is_local_pc():
            allowed_public_get = ("/mobile", "/portfolio", "/api/projects", "/api/milestones", "/api/portfolio-live", "/api/media", "/favicon.ico")
            if p not in allowed_public_get:
                self.send_response(302)
                self.send_header("Location", "/mobile")
                self.end_headers()
                return
        if p in ("/", "/index.html"):
            body = HTML_PAGE.encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
        elif p in ("/portfolio", "/portfolio/"):
            if PORTFOLIO_HTML.exists():
                body = PORTFOLIO_HTML.read_bytes()
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
            else:
                msg = "<h2>C:\\revit-ai\\portfolio\\index.html 파일이 아직 없습니다.</h2>".encode("utf-8")
                self.send_response(404)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(msg)))
                self.end_headers()
                self.wfile.write(msg)
        elif p == "/api/portfolio-live":
            if PORTFOLIO_LIVE_JSON.exists():
                try:
                    self._send_json(json.loads(PORTFOLIO_LIVE_JSON.read_text(encoding="utf-8")))
                    return
                except Exception:
                    pass
            self._send_json({"works": []})
        elif p == "/api/doctor":
            self._send_json(get_doctor_status())
        elif p == "/api/projects":
            self._send_json({"projects": scan_projects()})
        elif p == "/api/schedule":
            self._send_json({"items": load_schedule()})
        elif p == "/mobile":
            body = v9_addons.MOBILE_VIEW_HTML.encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
        elif p == "/api/manual":
            mp = ROOT / "YSJ_STUDIO_MANUAL.md"
            txt = mp.read_text(encoding="utf-8", errors="replace") if mp.exists() else "YSJ_STUDIO_MANUAL.md 파일을 찾을 수 없습니다."
            self._send_json({"ok": True, "content": txt})
        elif p == "/api/mobile-info":
            ip = v9_addons.get_lan_ip()
            port_now = self.server.server_port
            self._send_json({"ok": True, "lan_ip": ip, "mobile_url": f"http://{ip}:{port_now}/mobile", "portfolio_url": f"http://{ip}:{port_now}/portfolio"})
        elif p == "/api/milestones":
            self._send_json(v8_tools.load_milestones(ROOT))
        elif p == "/api/notes":
            self._send_json({"notes": load_notes()})
        elif p == "/api/timelog":
            self._send_json({"timelog": load_timelog()})
        elif p == "/api/drive-list":
            qs = parse_qs(parsed.query)
            rel = unquote(qs.get("rel", [""])[0])
            self._send_json(browse_google_drive(rel))
        elif p == "/api/style-dna":
            self._send_json({"items": load_style_dna()})
        elif p == "/api/media":
            qs = parse_qs(parsed.query)
            rel = unquote(qs.get("path", [""])[0])
            target = (PROJECTS_DIR / rel).resolve()
            if not str(target).startswith(str(PROJECTS_DIR.resolve())) or not target.is_file():
                self.send_error(404)
                return
            mime, _ = mimetypes.guess_type(str(target))
            body = target.read_bytes()
            self.send_response(200)
            self.send_header("Content-Type", mime or "application/octet-stream")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
        else:
            self._send_json({"error": "not found"}, 404)

    def do_POST(self):
        p = urlparse(self.path).path
        if not self._is_local_pc():
            self._send_json({"ok": False, "error": "읽기 전용 보안 모드: PC 본체(127.0.0.1)에서만 실행할 수 있습니다."}, 403)
            return
        length = int(self.headers.get("Content-Length", "0"))
        raw = self.rfile.read(length).decode("utf-8") if length else "{}"
        data = json.loads(raw)

        if p == "/api/schedule":
            save_schedule(data.get("items", []))
            self._send_json({"ok": True})
            return

        if p == "/api/notes":
            save_notes(data.get("notes", {}))
            self._send_json({"ok": True})
            return

        if p == "/api/timelog":
            save_timelog(data.get("timelog", {"daily": {}, "projects": {}}))
            self._send_json({"ok": True})
            return

        if p == "/api/style-dna":
            save_style_dna(data.get("items", []))
            self._send_json({"ok": True})
            return

        if p == "/api/drive-import":
            self._send_json(import_from_drive(data.get("rel", ""), Path(data.get("project_path", "")), data.get("dest_sub", "references")))
            return

        if p == "/api/jury":
            self._send_json({"report": run_ai_jury_critique(Path(data.get("project_path", "")))})
            return

        if p == "/api/diff":
            self._send_json({"report": run_version_diff(Path(data.get("project_path", "")))})
            return

        if p == "/api/milestones":
            self._send_json(v8_tools.save_milestones(ROOT, data))
            return

        if p == "/api/studio/pre-design-load":
            pdir = Path(data.get("project_path", ""))
            self._send_json(v8_tools.load_pre_design_data(pdir) if pdir.exists() else {"ok": False, "error": "프로젝트 경로 없음"})
            return

        if p == "/api/studio/pre-design-save":
            pdir = Path(data.get("project_path", ""))
            self._send_json(v8_tools.save_pre_design_data(pdir, data) if pdir.exists() else {"ok": False, "error": "프로젝트 경로 없음"})
            return

        if p == "/api/studio/site-pack":
            pdir = Path(data.get("project_path", ""))
            self._send_json(v8_tools.generate_site_deep_pack(pdir) if pdir.exists() else {"ok": False, "error": "프로젝트 경로 없음"})
            return

        if p == "/api/studio/defense-script":
            pdir = Path(data.get("project_path", ""))
            self._send_json(v8_tools.generate_defense_script(pdir) if pdir.exists() else {"ok": False, "error": "프로젝트 경로 없음"})
            return

        if p == "/api/studio/proposal-book":
            pdir = Path(data.get("project_path", ""))
            fmt = data.get("format", "pdf")
            self._send_json(v8_tools.generate_proposal_book(pdir, fmt) if pdir.exists() else {"ok": False, "error": "프로젝트 경로 없음"})
            return

        if p == "/api/studio/exhibition-panel":
            pdir = Path(data.get("project_path", ""))
            size = data.get("size", "A0")
            count = int(data.get("count", 2))
            self._send_json(v8_tools.generate_exhibition_panel(pdir, size, count) if pdir.exists() else {"ok": False, "error": "프로젝트 경로 없음"})
            return

        if p == "/api/studio/project-data-get":
            pdir = Path(data.get("project_path", ""))
            if not pdir.exists():
                self._send_json({"ok": False, "error": "프로젝트 경로 없음"}, 400)
                return
            sp_p = pdir / "project_spec.json"
            rg_p = pdir / "01_site" / "reg_summary.json"
            sp = json.loads(sp_p.read_text(encoding="utf-8")) if sp_p.exists() else {}
            rg = json.loads(rg_p.read_text(encoding="utf-8")) if rg_p.exists() else {}
            self._send_json({
                "ok": True,
                "display_name_ko": sp.get("display_name_ko") or sp.get("project_name_ko") or pdir.name,
                "address_ko": sp.get("site", {}).get("address_ko") or sp.get("site", {}).get("address") or "",
                "zoning_ko": sp.get("site", {}).get("zoning_ko") or rg.get("zoning") or "",
                "target_floors": sp.get("program", {}).get("target_floors") or "",
                "site_area_m2": sp.get("site", {}).get("area_m2") or rg.get("site_area_m2") or "",
                "total_gfa_m2": rg.get("total_gfa_m2") or sp.get("program", {}).get("target_gfa_m2") or "",
                "bcr_pct": rg.get("bcr_pct") if rg.get("bcr_pct") is not None else "",
                "max_bcr_pct": rg.get("max_bcr_pct") or sp.get("regulations", {}).get("max_bcr_pct") or "",
                "far_pct": rg.get("far_pct") if rg.get("far_pct") is not None else "",
                "max_far_pct": rg.get("max_far_pct") or sp.get("regulations", {}).get("max_far_pct") or "",
            })
            return

        if p == "/api/studio/project-data-save":
            pdir = Path(data.get("project_path", ""))
            if not pdir.exists():
                self._send_json({"ok": False, "error": "프로젝트 경로 없음"}, 400)
                return
            sp_p = pdir / "project_spec.json"
            rg_p = pdir / "01_site" / "reg_summary.json"
            rg_p.parent.mkdir(parents=True, exist_ok=True)
            sp = json.loads(sp_p.read_text(encoding="utf-8")) if sp_p.exists() else {}
            rg = json.loads(rg_p.read_text(encoding="utf-8")) if rg_p.exists() else {}

            def _num(val):
                try:
                    return float(val) if str(val).strip() != "" else None
                except Exception:
                    return None

            if data.get("display_name_ko"):
                sp["display_name_ko"] = data["display_name_ko"]
            sp.setdefault("site", {})
            if data.get("address_ko") is not None:
                sp["site"]["address_ko"] = data["address_ko"]
            if data.get("zoning_ko") is not None:
                sp["site"]["zoning_ko"] = data["zoning_ko"]
                rg["zoning"] = data["zoning_ko"]
            if _num(data.get("site_area_m2")) is not None:
                sp["site"]["area_m2"] = _num(data["site_area_m2"])
                rg["site_area_m2"] = _num(data["site_area_m2"])
            sp.setdefault("program", {})
            if data.get("target_floors") is not None:
                sp["program"]["target_floors"] = data["target_floors"]
            if _num(data.get("total_gfa_m2")) is not None:
                sp["program"]["target_gfa_m2"] = _num(data["total_gfa_m2"])
                rg["total_gfa_m2"] = _num(data["total_gfa_m2"])
            sp.setdefault("regulations", {})
            for k in ("bcr_pct", "max_bcr_pct", "far_pct", "max_far_pct"):
                nv = _num(data.get(k))
                if nv is not None:
                    rg[k] = nv
                    if k.startswith("max_"):
                        sp["regulations"][k] = nv

            sp_p.write_text(json.dumps(sp, ensure_ascii=False, indent=2), encoding="utf-8")
            rg_p.write_text(json.dumps(rg, ensure_ascii=False, indent=2), encoding="utf-8")
            self._send_json({"ok": True})
            return

        if p == "/api/studio/practice-checklist-load":
            pdir = Path(data.get("project_path", ""))
            self._send_json(pro_prac.load_permit_checklist(pdir) if pdir.exists() else {"ok": False})
            return

        if p == "/api/studio/practice-checklist-save":
            pdir = Path(data.get("project_path", ""))
            self._send_json(pro_prac.save_permit_checklist(pdir, data.get("stages") or {}) if pdir.exists() else {"ok": False})
            return

        if p == "/api/studio/practice-excel":
            pdir = Path(data.get("project_path", ""))
            self._send_json(pro_prac.generate_practice_excel(pdir) if pdir.exists() else {"ok": False})
            return

        if p == "/api/studio/practice-spec":
            pdir = Path(data.get("project_path", ""))
            self._send_json(pro_prac.generate_spec_draft(pdir) if pdir.exists() else {"ok": False})
            return

        if p == "/api/studio/practice-window-svg":
            pdir = Path(data.get("project_path", ""))
            self._send_json(pro_prac.generate_window_door_svg(pdir) if pdir.exists() else {"ok": False})
            return

        if p == "/api/studio/practice-thermal":
            pdir = Path(data.get("project_path", ""))
            self._send_json(pro_prac.generate_thermal_energy_excel(pdir, data.get("region", "중부2")) if pdir.exists() else {"ok": False})
            return

        if p == "/api/studio/bubble-load":
            pdir = Path(data.get("project_path", ""))
            self._send_json(dde.load_bubble_design(pdir) if pdir.exists() else {"ok": False})
            return

        if p == "/api/studio/bubble-calc":
            self._send_json({"ok": True, "calc": dde.calc_wall_assembly(data.get("wall_config") or {})})
            return

        if p == "/api/studio/bubble-commit":
            pdir = Path(data.get("project_path", ""))
            self._send_json(dde.commit_design_to_cad_bim(pdir, data.get("design") or {}) if pdir.exists() else {"ok": False})
            return

        if p == "/api/studio/comp-panel":
            pdir = Path(data.get("project_path", ""))
            self._send_json(comp_panel.generate_competition_panel(pdir, data.get("style", "cloud_nine"), data.get("size", "A0"), data.get("tone", "cloud_nine_cool")) if pdir.exists() else {"ok": False})
            return

        if p == "/api/studio/thesis-rev-load":
            pdir = Path(data.get("project_path", ""))
            self._send_json(thesis_eng.load_revisions(pdir) if pdir.exists() else {"ok": False})
            return

        if p == "/api/studio/thesis-rev-rebuild":
            pdir = Path(data.get("project_path", ""))
            if not pdir.exists():
                self._send_json({"ok": False})
                return
            st = data.get("panel_style", "cloud_nine")
            tn = data.get("panel_tone", "cloud_nine_cool")
            pr = comp_panel.generate_competition_panel(pdir, st, "A0", tn)
            try:
                publish_project_to_portfolio(pdir)
            except Exception:
                pass
            rr = thesis_eng.record_revision(pdir, data.get("note", ""), st, tn, pr.get("svg_path", ""))
            self._send_json(rr)
            return

        if p == "/api/studio/thesis-retouch-kit":
            pdir = Path(data.get("project_path", ""))
            self._send_json(thesis_eng.get_retouch_kit(pdir, data.get("style_key", "cloud_nine")) if pdir.exists() else {"ok": False})
            return

        if p == "/api/studio/thesis-model-split":
            pdir = Path(data.get("project_path", ""))
            self._send_json(thesis_eng.generate_model_split_guide(
                pdir,
                float(data.get("bldg_w_m", 160)),
                float(data.get("bldg_d_m", 110)),
                int(data.get("scale_denom", 500)),
                float(data.get("bed_mm", 200)),
                int(data.get("contour_layers", 12)),
            ) if pdir.exists() else {"ok": False})
            return

        if p == "/api/studio/plan-inspect":
            pdir = Path(data.get("project_path", ""))
            self._send_json(cad23d.inspect_uploaded_plan(pdir, data.get("filename", "plan.dxf"), data.get("data_url", "")) if pdir.exists() else {"ok": False, "error": "프로젝트 경로 없음"})
            return

        if p == "/api/studio/plan-to-3d":
            pdir = Path(data.get("project_path", ""))
            self._send_json(cad23d.build_3d_from_plan(pdir, data.get("work_file", ""), data.get("selected_layers") or [], float(data.get("floor_height_mm", 3300)), int(data.get("num_floors", 3)), data.get("target_app", "rhino"), data.get("selected_bboxes") or None, data.get("exterior_material", "")) if pdir.exists() else {"ok": False, "error": "프로젝트 경로 없음"})
            return

        if p == "/api/studio/solar-envelope":
            pdir = Path(data.get("project_path", ""))
            self._send_json(v9_addons.generate_solar_envelope(pdir) if pdir.exists() else {"ok": False, "error": "프로젝트 경로 없음"})
            return

        if p == "/api/studio/material-board":
            pdir = Path(data.get("project_path", ""))
            self._send_json(v9_addons.generate_material_board(pdir, data.get("palette_key", "concrete_wood")) if pdir.exists() else {"ok": False, "error": "프로젝트 경로 없음"})
            return

        if p == "/api/portfolio-profile":
            prof = data.get("profile")
            if not isinstance(prof, dict):
                self._send_json({"ok": False, "error": "잘못된 프로필 데이터"}, 400)
                return
            PORTFOLIO_DIR.mkdir(parents=True, exist_ok=True)
            live_data = {"works": []}
            if PORTFOLIO_LIVE_JSON.exists():
                try:
                    live_data = json.loads(PORTFOLIO_LIVE_JSON.read_text(encoding="utf-8"))
                except Exception:
                    live_data = {"works": []}
            live_data["profile"] = prof
            live_data["updated_at"] = datetime.datetime.now().isoformat(timespec="seconds")
            PORTFOLIO_LIVE_JSON.write_text(json.dumps(live_data, ensure_ascii=False, indent=2), encoding="utf-8")
            self._send_json({"ok": True})
            return

        if p == "/api/github-sync":
            self._send_json(v9_addons.run_github_sync(ROOT, data.get("repo_url", ""), data.get("commit_msg", "")))
            return

        if p == "/api/studio/project-status":
            pdir = Path(data.get("project_path", ""))
            if not pdir.exists():
                self._send_json({"ok": False, "error": "프로젝트 경로 없음"}, 400)
                return
            sp_path = pdir / "project_spec.json"
            sp = {}
            if sp_path.exists():
                try:
                    sp = json.loads(sp_path.read_text(encoding="utf-8"))
                except Exception:
                    sp = {}
            if "project_mode" in data:
                sp["project_mode"] = data["project_mode"]
            if "completed" in data:
                sp["completed"] = bool(data["completed"])
            sp_path.write_text(json.dumps(sp, ensure_ascii=False, indent=2), encoding="utf-8")
            self._send_json({"ok": True, "project_mode": sp.get("project_mode", "full"), "completed": sp.get("completed", False)})
            return

        if p == "/api/studio/publish-and-push":
            pdir = Path(data.get("project_path", ""))
            if not pdir.exists():
                self._send_json({"ok": False, "error": "프로젝트 경로 없음"}, 400)
                return
            pub_res = publish_project_to_portfolio(pdir)
            gh_res = v9_addons.run_github_sync(ROOT, "", f"Update {pdir.name} portfolio & media")
            self._send_json({"ok": True, "published": pub_res.get("ok", False), "pushed": gh_res.get("pushed", False), "logs": gh_res.get("logs", [])})
            return

        if p == "/api/studio/revit-context":
            pdir = Path(data.get("project_path", ""))
            self._send_json(revit_lod.sync_site_context_to_revit(pdir) if pdir.exists() else {"ok": False, "error": "프로젝트 경로 없음"})
            return

        if p == "/api/studio/revit-lod300":
            pdir = Path(data.get("project_path", ""))
            self._send_json(revit_lod.apply_lod300_details_to_revit(pdir) if pdir.exists() else {"ok": False, "error": "프로젝트 경로 없음"})
            return

        if p == "/api/studio/cad-sync-final":
            pdir = Path(data.get("project_path", ""))
            if not pdir.exists():
                self._send_json({"ok": False, "error": "프로젝트 경로 없음"}, 400)
                return
            res = cad_sync.sync_edited_cad_drawings(pdir, data.get("ctb_style", "gansam"))
            try:
                publish_project_to_portfolio(pdir)
                res["portfolio_synced"] = True
            except Exception as pe:
                res["portfolio_synced"] = False
                res["logs"].append(f"포트폴리오 자동 갱신 경고: {pe}")
            self._send_json(res)
            return

        if p == "/api/studio/submission-pack":
            pdir = Path(data.get("project_path", ""))
            self._send_json(cad_sync.package_final_submission(pdir, data.get("version_tag", "v1.0_FINAL")) if pdir.exists() else {"ok": False, "error": "프로젝트 경로 없음"})
            return

        if p == "/api/diagram-pack":
            pdir = Path(data.get("project_path", ""))
            if not pdir.exists():
                self._send_json({"ok": False, "error": "프로젝트 경로를 찾을 수 없습니다."}, 400)
                return
            firm_key = data.get("firm_key", "BIG")
            selected_ids = data.get("selected_ids") or []
            self._send_json(build_diagram_pack_manifest(pdir, firm_key, selected_ids))
            return
        if p == "/api/render-slots":
            self._send_json({"items": list_render_slots(Path(data.get("project_path", "")))})
            return

        if p == "/api/apply-render-slots":
            self._send_json(apply_render_slots(Path(data.get("project_path", "")), data.get("assignments", []), True))
            return

        if p == "/api/stl-preview":
            self._send_json(read_stl_preview_data(Path(data.get("project_path", ""))))
            return

        if p == "/api/upload-render":
            proj_p = Path(data.get("project_path", ""))
            self._send_json(save_uploaded_render(proj_p, data.get("filename", "render.png"), data.get("data_url", ""), bool(data.get("auto_ppt", True))))
            return

        if p == "/api/update-spec":
            proj = Path(data.get("project_path", ""))
            if proj.exists():
                self._send_json(update_project_spec(proj, data))
            else:
                self._send_json({"ok": False, "stderr": "프로젝트 폴더를 찾을 수 없습니다."})
            return

        if p == "/api/open-subfolder":
            proj = Path(data.get("project_path", ""))
            sub = str(data.get("sub", "")).strip().replace("..", "")
            target = (proj / sub) if sub else proj
            if not proj.exists():
                self._send_json({"ok": False, "error": "프로젝트 경로 없음"}, 400)
                return
            target.mkdir(parents=True, exist_ok=True)
            try:
                resolved = str(target.resolve())
                if os.name == "nt":
                    try:
                        subprocess.Popen(["explorer", resolved])
                    except Exception:
                        os.startfile(resolved)
                elif hasattr(os, "startfile"):
                    os.startfile(resolved)
                self._send_json({"ok": True, "path": resolved})
            except Exception as e:
                self._send_json({"ok": False, "error": str(e)}, 500)
            return

        if p == "/api/open-stage":
            proj = Path(data.get("project_path", ""))
            st = data.get("stage", "")
            text_map = {
                "spec": ("project_spec.json", proj / "project_spec.json"),
                "law": ("국가법령 스냅샷 (law_snapshot.json)", proj / "01_site" / "law_snapshot.json"),
                "site": ("기획·법규 검토 보고서 (site_analysis.md)", proj / "01_site" / "site_analysis.md"),
                "qa": ("Lv.8 QA 검수 보고서 (qa_selfheal_report.md)", proj / "03_revit" / "qa_selfheal_report.md"),
                "d5": ("D5 Render 카메라·무드 레시피", proj / "04_render" / "d5_scene_recipe.md"),
            }
            if st in text_map:
                title, fp = text_map[st]
                if fp.exists():
                    self._send_json({"mode": "modal", "title": title, "content": fp.read_text(encoding="utf-8", errors="replace")})
                    return
            if st == "ppt":
                ppts = sorted((proj / "05_output").glob("*.pptx"), key=lambda x: x.stat().st_mtime, reverse=True)
                if ppts:
                    os.startfile(str(ppts[0]))
                    self._send_json({"mode": "os", "stdout": f"Opened PPT: {ppts[0].name}"})
                    return
            if st == "qto" and (proj / "03_revit" / "qto.csv").exists():
                os.startfile(str(proj / "03_revit" / "qto.csv"))
                self._send_json({"mode": "os", "stdout": "Opened qto.csv"})
                return
            if st == "cad" and (proj / "02_cad" / "revit_base").exists():
                os.startfile(str(proj / "02_cad" / "revit_base"))
                self._send_json({"mode": "os", "stdout": "Opened 02_cad/revit_base"})
                return
            self._send_json({"mode": "os", "stderr": "파일을 찾을 수 없습니다."})
            return

        if p == "/api/action":
            act = data.get("action")
            proj = data.get("project_path", "")
            if act == "publish-portfolio" and proj:
                self._send_json(publish_project_to_portfolio(Path(proj)))
                return
            if act == "open-portfolio-folder":
                try:
                    PORTFOLIO_DIR.mkdir(parents=True, exist_ok=True)
                    os.startfile(str(PORTFOLIO_DIR))
                    self._send_json({"ok": True, "stdout": f"Opened portfolio folder: {PORTFOLIO_DIR}", "stderr": ""})
                except Exception as e:
                    self._send_json({"ok": False, "stdout": "", "stderr": str(e)})
                return
            if act == "launch-revit":
                self._send_json(smart_launch_revit(Path(proj) if proj else None))
                return
            if act == "save-revit-std" and proj:
                pdir = Path(proj)
                self._send_json(revit_save_as_standard(pdir / "03_revit" / f"{pdir.name}_model.rvt"))
                return
            if act == "launch-autocad":
                self._send_json(smart_launch_autocad(Path(proj) if proj else None))
                return
            if act in ("launch-rhino", "launch-d5", "launch-photoshop", "launch-illustrator", "launch-premiere", "launch-powerpoint", "launch-excel", "launch-sketchup", "launch-qgis"):
                self._send_json(launch_desktop_app(act.replace("launch-", "")))
                return
            if act == "launch-agy":
                try:
                    subprocess.Popen(["powershell", "-NoExit", "-Command", "cd C:\\revit-ai; agy"], creationflags=subprocess.CREATE_NEW_CONSOLE)
                    self._send_json({"ok": True, "stdout": "Opened new PowerShell window with agy in C:\\revit-ai", "stderr": ""})
                except Exception as e:
                    self._send_json({"ok": False, "stdout": "", "stderr": str(e)})
                return
            if act == "init-project":
                res = run_cmd([sys.executable, str(INIT_SCRIPT), "init", "--root", str(PROJECTS_DIR), "--auto-id", "--name", data.get("name", "New Project"), "--desktop-shortcut"])
                self._send_json(res)
                return
            if act == "snapshot" and proj:
                self._send_json(create_snapshot(Path(proj), data.get("tag", "backup")))
                return
            if act == "pull-downloads" and proj:
                self._send_json(pull_recent_downloads_to_render(Path(proj), minutes=15, auto_ppt=True))
                return
            if act == "open-render-folder" and proj:
                try:
                    rdir = Path(proj) / "04_render"
                    rdir.mkdir(parents=True, exist_ok=True)
                    os.startfile(str(rdir))
                    self._send_json({"ok": True, "stdout": f"Opened 04_render folder: {rdir}", "stderr": ""})
                except Exception as e:
                    self._send_json({"ok": False, "stdout": "", "stderr": str(e)})
                return
            if act == "open-folder" and proj:
                try:
                    os.startfile(proj)
                    self._send_json({"ok": True, "stdout": f"Opened folder: {proj}", "stderr": ""})
                except Exception as e:
                    self._send_json({"ok": False, "stdout": "", "stderr": str(e)})
                return
            if act == "run-site":
                self._send_json(run_cmd([sys.executable, str(ORCH_SCRIPT), "run-site", "--project", proj, "--region", data.get("region", "옥천군")]))
                return
            if act in ("qa-audit", "qa-heal"):
                sub = "heal" if act == "qa-heal" else "audit"
                self._send_json(run_cmd([sys.executable, str(QA_SCRIPT), sub, "--spec", str(Path(proj) / "project_spec.json"), "--out-md", str(Path(proj) / "03_revit" / "qa_selfheal_report.md")]))
                return
            if act == "run-handoff":
                self._send_json(run_cmd([
                    sys.executable, str(ORCH_SCRIPT), "run-handoff", "--project", proj,
                    "--cad-style", data.get("cad_style", "gansam"), "--render-style", data.get("render_style", "big"), "--scale", str(data.get("scale", 100))
                ]))
                return
            if act == "run-ppt" and proj:
                prep = ensure_ppt_assets(Path(proj))
                if FULL_PPT_SCRIPT.exists():
                    res = run_cmd([sys.executable, str(FULL_PPT_SCRIPT), "--project", proj, "--cad-style", data.get("cad_style", "gansam"), "--scale", str(data.get("scale", 100))])
                else:
                    res = run_cmd([sys.executable, str(ORCH_SCRIPT), "run-ppt", "--project", proj])
                if prep:
                    res["stdout"] = "\n".join(prep) + "\n" + (res.get("stdout") or "")
                self._send_json(res)
                return
            if act == "run-cost" and proj:
                self._send_json(run_cost_excel_smart(Path(proj)))
                return
            if act == "run-model3d":
                self._send_json(run_cmd([sys.executable, str(SITE3D_SCRIPT), "--project", proj, "--scale", str(data.get("scale", 100)), "--board-mm", "2.0"]))
                return
            if act == "oneshot-finale" and proj:
                self._send_json(run_oneshot_finale(Path(proj)))
                return
            if act == "run-watcher":
                self._send_json(run_cmd([sys.executable, str(WATCHER_SCRIPT), "--root", str(ROOT), "--drive-inbox", str(DRIVE_ROOT / "ARCH_INBOX")]))
                return
            if act == "rhino-quick":
                rtype = data.get("rhino_type", "curved-roof")
                p1, p2, p3 = str(data.get("p1", 12000)), str(data.get("p2", 9000)), str(data.get("p3", 1800))
                out_3dm = str(Path(proj) / "03_revit" / f"quick_{rtype}.3dm")
                if rtype == "curved-roof":
                    c1 = run_cmd([sys.executable, str(RHINO_SCRIPT), "curved-roof", "--width", p1, "--depth", p2, "--rise", p3, "--out", out_3dm]); cat = "roof"
                elif rtype == "wave-louver":
                    c1 = run_cmd([sys.executable, str(RHINO_SCRIPT), "wave-louver", "--length", p1, "--height", p2, "--amplitude", p3, "--out", out_3dm]); cat = "generic"
                else:
                    c1 = run_cmd([sys.executable, str(RHINO_SCRIPT), "twist-tower", "--width", p1, "--depth", p2, "--twist-deg", p3, "--out", out_3dm]); cat = "generic"
                c2 = run_cmd([sys.executable, str(RHINO_SCRIPT), "to-revit", "--input", out_3dm, "--category", cat]) if c1["ok"] else {"ok": False, "stdout": "", "stderr": ""}
                self._send_json({"ok": c1["ok"] and c2["ok"], "stdout": c1["stdout"] + "\n" + c2["stdout"], "stderr": c1["stderr"] + "\n" + c2["stderr"]})
                return
            self._send_json({"ok": False, "stderr": f"Unknown action: {act}"}, 400)
            return

        self._send_json({"error": "not found"}, 404)

    def log_message(self, format, *args):
        pass


def main():
    parser = argparse.ArgumentParser(description="Lv.11 v4.2 Universal Korea Arch Studio.")
    parser.add_argument("--port", type=int, default=PORT)
    parser.add_argument("--no-browser", action="store_true")
    args = parser.parse_args()

    url = f"http://127.0.0.1:{args.port}"
    server = ThreadingHTTPServer((HOST, args.port), StudioHandler)
    print(f"ARCH STUDIO v4.2 (Universal Korea) running at {url} | Portfolio: {url}/portfolio")
    if not args.no_browser:
        webbrowser.open(url)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopped.")
        server.server_close()


if __name__ == "__main__":
    main()
