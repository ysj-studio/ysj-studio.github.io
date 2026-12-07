"""YSJ STUDIO v9.3.1 — Whole-DWG/DXF Auto-Cluster Parser, Noise-Layer Filter & Material-Tagged 3D Massing."""

from __future__ import annotations

import base64
import datetime
import json
import math
import os
import subprocess
import urllib.request
from pathlib import Path

NOISE_LAYER_KEYWORDS = (
    "text", "txt", "dim", "hatch", "pat", "grid", "axis", "center", "cen",
    "title", "border", "frame", "tb", "defpoints", "anno", "sym", "mark",
    "furn", "equip", "plant", "tree", "note", "leader", "table", "도곽", "치수", "문자", "해치", "가구"
)


def _is_noise_layer(name: str) -> bool:
    low = name.lower()
    return any(k in low for k in NOISE_LAYER_KEYWORDS)


def _parse_dxf_segments(dxf_path: Path) -> tuple[dict[str, int], list[tuple[str, float, float, float, float]]]:
    text = dxf_path.read_text(encoding="utf-8", errors="ignore")
    lines = [ln.strip() for ln in text.splitlines()]
    n = len(lines)
    layer_counts: dict[str, int] = {}
    segments: list[tuple[str, float, float, float, float]] = []

    i = 0
    in_entities = False
    while i < n - 1:
        code = lines[i]
        val = lines[i + 1]
        if code == "2" and val.upper() == "ENTITIES":
            in_entities = True
            i += 2
            continue
        if in_entities and code == "0" and val.upper() == "ENDSEC":
            break
        if in_entities and code == "0" and val.upper() == "LINE":
            layer = "0"
            x1 = y1 = x2 = y2 = None
            i += 2
            while i < n - 1 and lines[i] != "0":
                c, v = lines[i], lines[i + 1]
                if c == "8":
                    layer = v
                elif c == "10":
                    x1 = float(v)
                elif c == "20":
                    y1 = float(v)
                elif c == "11":
                    x2 = float(v)
                elif c == "21":
                    y2 = float(v)
                i += 2
            if None not in (x1, y1, x2, y2) and math.hypot(x2 - x1, y2 - y1) > 1.0:
                segments.append((layer, x1, y1, x2, y2))
                layer_counts[layer] = layer_counts.get(layer, 0) + 1
            continue
        if in_entities and code == "0" and val.upper() == "LWPOLYLINE":
            layer = "0"
            pts: list[tuple[float, float]] = []
            closed = False
            cur_x = None
            i += 2
            while i < n - 1 and lines[i] != "0":
                c, v = lines[i], lines[i + 1]
                if c == "8":
                    layer = v
                elif c == "70":
                    closed = (int(float(v)) & 1) == 1
                elif c == "10":
                    cur_x = float(v)
                elif c == "20" and cur_x is not None:
                    pts.append((cur_x, float(v)))
                    cur_x = None
                i += 2
            if len(pts) >= 2:
                for k in range(len(pts) - 1):
                    x1, y1 = pts[k]
                    x2, y2 = pts[k + 1]
                    if math.hypot(x2 - x1, y2 - y1) > 1.0:
                        segments.append((layer, x1, y1, x2, y2))
                        layer_counts[layer] = layer_counts.get(layer, 0) + 1
                if closed and len(pts) >= 3:
                    x1, y1 = pts[-1]
                    x2, y2 = pts[0]
                    if math.hypot(x2 - x1, y2 - y1) > 1.0:
                        segments.append((layer, x1, y1, x2, y2))
                        layer_counts[layer] = layer_counts.get(layer, 0) + 1
            continue
        i += 2
    return layer_counts, segments


def _detect_drawing_clusters(segments: list[tuple[str, float, float, float, float]], gap_mm: float = 5500.0) -> list[dict]:
    """Group 2D drawing regions inside a whole unsplit DWG/DXF using grid-cell BFS."""
    if not segments:
        return []
    # Filter out obvious noise layers when clustering so titleblocks don't bridge separate drawings
    clean = [s for s in segments if not _is_noise_layer(s[0])] or segments
    cell = gap_mm
    buckets: dict[tuple[int, int], list[int]] = {}
    mids = []
    for idx, (_, x1, y1, x2, y2) in enumerate(clean):
        mx, my = (x1 + x2) * 0.5, (y1 + y2) * 0.5
        mids.append((mx, my))
        gx, gy = int(math.floor(mx / cell)), int(math.floor(my / cell))
        buckets.setdefault((gx, gy), []).append(idx)

    visited_cells: set[tuple[int, int]] = set()
    clusters = []
    for start_cell in list(buckets.keys()):
        if start_cell in visited_cells:
            continue
        queue = [start_cell]
        visited_cells.add(start_cell)
        seg_indices: list[int] = []
        while queue:
            cx, cy = queue.pop(0)
            seg_indices.extend(buckets.get((cx, cy), []))
            for dx in (-1, 0, 1):
                for dy in (-1, 0, 1):
                    nb = (cx + dx, cy + dy)
                    if nb in buckets and nb not in visited_cells:
                        visited_cells.add(nb)
                        queue.append(nb)
        if len(seg_indices) < 4:
            continue
        xs = [clean[i][1] for i in seg_indices] + [clean[i][3] for i in seg_indices]
        ys = [clean[i][2] for i in seg_indices] + [clean[i][4] for i in seg_indices]
        min_x, max_x = min(xs), max(xs)
        min_y, max_y = min(ys), max(ys)
        w_m = round((max_x - min_x) / 1000.0, 1)
        h_m = round((max_y - min_y) / 1000.0, 1)
        clusters.append({
            "id": f"C{len(clusters) + 1}",
            "min_x": round(min_x, 1),
            "max_x": round(max_x, 1),
            "min_y": round(min_y, 1),
            "max_y": round(max_y, 1),
            "width_m": w_m,
            "height_m": h_m,
            "count": len(seg_indices),
        })
    clusters.sort(key=lambda c: -c["count"])
    for idx, c in enumerate(clusters, 1):
        c["id"] = f"R{idx}"
        c["label"] = f"영역 #{idx} ({c['width_m']}m × {c['height_m']}m · {c['count']}개 선분)"
    return clusters[:12]


def _convert_dwg_to_dxf_via_acad(dwg_path: Path, out_dxf: Path) -> bool:
    try:
        import win32com.client  # type: ignore
        acad = win32com.client.Dispatch("AutoCAD.Application")
        doc = acad.Documents.Open(str(dwg_path))
        try:
            doc.SaveAs(str(out_dxf), 61)
        finally:
            doc.Close(False)
        return out_dxf.exists()
    except Exception:
        return False


def inspect_uploaded_plan(project_dir: Path, filename: str, data_url: str) -> dict:
    cad_dir = project_dir / "02_cad" / "02_cad_final"
    cad_dir.mkdir(parents=True, exist_ok=True)
    safe_name = Path(filename).name.replace(" ", "_")
    raw_b64 = data_url.split(",", 1)[1] if "," in data_url else data_url
    raw_bytes = base64.b64decode(raw_b64)
    dst = cad_dir / safe_name
    dst.write_bytes(raw_bytes)
    ext = dst.suffix.lower()

    if ext == ".dwg":
        dxf_out = cad_dir / f"{dst.stem}_converted.dxf"
        ok_conv = _convert_dwg_to_dxf_via_acad(dst, dxf_out)
        if ok_conv:
            layers, segs = _parse_dxf_segments(dxf_out)
            clusters = _detect_drawing_clusters(segs)
            return {
                "ok": True,
                "kind": "dxf",
                "saved_path": str(dst),
                "work_file": dxf_out.name,
                "layers": [{"name": k, "count": v, "noise": _is_noise_layer(k)} for k, v in sorted(layers.items(), key=lambda x: -x[1])],
                "clusters": clusters,
                "segment_count": len(segs),
                "note": f"원본 DWG→DXF 자동 변환 완료 ({len(clusters)}개 도면 영역 · {len(layers)}개 레이어 자동 분류)",
            }
        return {
            "ok": True,
            "kind": "dwg_raw",
            "saved_path": str(dst),
            "work_file": dst.name,
            "layers": [],
            "clusters": [],
            "segment_count": 0,
            "note": "DWG 저장 완료. AutoCAD가 연결되지 않은 경우 AutoCAD에서 '다른 이름으로 저장 → DXF'로 통째로 저장해 올리시면 자동 영역 분리가 작동합니다.",
        }

    if ext == ".dxf":
        layers, segs = _parse_dxf_segments(dst)
        clusters = _detect_drawing_clusters(segs)
        return {
            "ok": True,
            "kind": "dxf",
            "saved_path": str(dst),
            "work_file": dst.name,
            "layers": [{"name": k, "count": v, "noise": _is_noise_layer(k)} for k, v in sorted(layers.items(), key=lambda x: -x[1])],
            "clusters": clusters,
            "segment_count": len(segs),
            "note": f"원본 DXF 자동 분석 완료: {len(clusters)}개 도면 영역 · {len(layers)}개 레이어 ({len(segs)}개 선분)",
        }

    rdir = project_dir / "04_render"
    rdir.mkdir(parents=True, exist_ok=True)
    if ext in {".png", ".jpg", ".jpeg", ".webp"}:
        (rdir / f"plan_ref_{safe_name}").write_bytes(raw_bytes)
    return {
        "ok": True,
        "kind": "reference",
        "saved_path": str(dst),
        "work_file": dst.name,
        "layers": [],
        "clusters": [],
        "segment_count": 0,
        "note": f"참조 도면({ext.upper()}) 저장 완료 — 시각화·AI 참조용으로 바로 사용 가능합니다.",
    }


def _write_extruded_obj(
    segments: list[tuple[str, float, float, float, float]],
    total_h_mm: float,
    wall_t_mm: float,
    out_obj: Path,
    material_name: str = "EXT_FINISH",
) -> int:
    verts: list[str] = []
    faces: list[str] = []
    v_idx = 1
    half_t = wall_t_mm / 2.0
    scale = 0.001

    mat_tag = material_name.replace(" ", "_") or "EXT_FINISH"
    faces.append(f"g {mat_tag}")
    faces.append(f"usemtl {mat_tag}")

    for _, x1, y1, x2, y2 in segments[:1500]:
        dx, dy = x2 - x1, y2 - y1
        length = math.hypot(dx, dy)
        if length < 10.0:
            continue
        nx, ny = (-dy / length) * half_t, (dx / length) * half_t
        pts_2d = [(x1 + nx, y1 + ny), (x2 + nx, y2 + ny), (x2 - nx, y2 - ny), (x1 - nx, y1 - ny)]
        for px, py in pts_2d:
            verts.append(f"v {px * scale:.4f} {py * scale:.4f} 0.0000")
        for px, py in pts_2d:
            verts.append(f"v {px * scale:.4f} {py * scale:.4f} {total_h_mm * scale:.4f}")
        b0, b1, b2, b3 = v_idx, v_idx + 1, v_idx + 2, v_idx + 3
        t0, t1, t2, t3 = v_idx + 4, v_idx + 5, v_idx + 6, v_idx + 7
        faces.extend([
            f"f {b0} {b1} {t1} {t0}",
            f"f {b1} {b2} {t2} {t1}",
            f"f {b2} {b3} {t3} {t2}",
            f"f {b3} {b0} {t0} {t3}",
            f"f {t0} {t1} {t2} {t3}",
        ])
        v_idx += 8

    out_obj.write_text("# YSJ STUDIO v9.3.1 Auto-Extruded 3D Mass (Meters)\n" + "\n".join(verts) + "\n" + "\n".join(faces) + "\n", encoding="utf-8")
    return (len(faces) - 2) // 5


def build_3d_from_plan(
    project_dir: Path,
    work_file: str,
    selected_layers: list[str],
    floor_height_mm: float = 3300.0,
    num_floors: int = 3,
    target_app: str = "rhino",
    selected_bboxes: list[dict] | None = None,
    exterior_material: str = "",
) -> dict:
    cad_dir = project_dir / "02_cad" / "02_cad_final"
    src = cad_dir / work_file
    if not src.exists():
        return {"ok": False, "error": f"업로드된 파일을 찾을 수 없습니다: {work_file}"}

    # Save chosen exterior material into project_spec.json so D5 / diagrams / renders inherit it
    if exterior_material.strip():
        spec_p = project_dir / "project_spec.json"
        spec = json.loads(spec_p.read_text(encoding="utf-8")) if spec_p.exists() else {}
        spec.setdefault("design", {})["exterior_material"] = exterior_material.strip()
        spec_p.write_text(json.dumps(spec, ensure_ascii=False, indent=2), encoding="utf-8")

    model_dir = project_dir / "06_model"
    model_dir.mkdir(parents=True, exist_ok=True)
    total_h_mm = max(1000.0, float(floor_height_mm) * max(1, int(num_floors)))
    ext = src.suffix.lower()

    if ext != ".dxf":
        return {
            "ok": True,
            "target_app": target_app,
            "output_files": [str(src)],
            "message": f"참조 파일({src.name}) & 외장 마감재({exterior_material or '기본'}) 저장 완료.",
        }

    _, all_segs = _parse_dxf_segments(src)
    segs = all_segs
    if selected_layers:
        sel_set = set(selected_layers)
        segs = [s for s in segs if s[0] in sel_set]
    else:
        segs = [s for s in segs if not _is_noise_layer(s[0])]

    # Filter by selected drawing region(s) if user checked specific clusters in a whole unsplit DWG/DXF
    if selected_bboxes:
        filtered = []
        for s in segs:
            mx, my = (s[1] + s[3]) * 0.5, (s[2] + s[4]) * 0.5
            for bb in selected_bboxes:
                if (bb["min_x"] - 500) <= mx <= (bb["max_x"] + 500) and (bb["min_y"] - 500) <= my <= (bb["max_y"] + 500):
                    filtered.append(s)
                    break
        segs = filtered

    if not segs:
        return {"ok": False, "error": "선택한 영역/레이어에 3D로 압출할 선분이 없습니다."}

    min_x = min(min(s[1], s[3]) for s in segs)
    min_y = min(min(s[2], s[4]) for s in segs)
    norm_segs = [(s[0], s[1] - min_x, s[2] - min_y, s[3] - min_x, s[4] - min_y) for s in segs]

    obj_path = model_dir / f"{src.stem}_3d_mass.obj"
    wall_cnt = _write_extruded_obj(norm_segs, total_h_mm, 200.0, obj_path, exterior_material or "EXT_FINISH")
    out_files = [str(obj_path)]

    if target_app == "rhino":
        dm_path = model_dir / f"{src.stem}_3d_mass.3dm"
        dm_ok = False
        try:
            import rhino3dm  # type: ignore
            model = rhino3dm.File3dm()
            model.Settings.ModelUnitSystem = rhino3dm.UnitSystem.Millimeters
            layer = rhino3dm.Layer()
            layer.Name = f"EXT_{exterior_material[:24] or 'WALL'}"
            l_idx = model.Layers.Add(layer)
            attr = rhino3dm.ObjectAttributes()
            attr.LayerIndex = l_idx
            for _, x1, y1, x2, y2 in norm_segs[:800]:
                crv = rhino3dm.LineCurve(rhino3dm.Point3d(x1, y1, 0), rhino3dm.Point3d(x2, y2, 0))
                ext_srf = rhino3dm.Extrusion.Create(crv, total_h_mm, False)
                if ext_srf:
                    model.Objects.AddExtrusion(ext_srf, attr)
            model.Write(str(dm_path), 7)
            out_files.insert(0, str(dm_path))
            dm_ok = True
        except Exception:
            pass
        if os.name == "nt":
            try:
                os.startfile(str(dm_path if dm_ok else obj_path))
            except Exception:
                pass
        return {
            "ok": True,
            "target_app": "rhino",
            "wall_count": wall_cnt,
            "output_files": out_files,
            "message": f"✓ Rhino 3D 매스 생성 완료 ({wall_cnt}개 벽체 · 높이 {total_h_mm/1000:.1f}m · 마감: {exterior_material or '기본'}) → {out_files[0]}",
        }

    if target_app == "sketchup":
        if os.name == "nt":
            for cand in (
                r"C:\Program Files\SketchUp\SketchUp 2025\SketchUp.exe",
                r"C:\Program Files\SketchUp\SketchUp 2024\SketchUp.exe",
                r"C:\Program Files\SketchUp\SketchUp 2023\SketchUp.exe",
            ):
                if os.path.exists(cand):
                    try:
                        subprocess.Popen([cand])
                        break
                    except Exception:
                        pass
        return {
            "ok": True,
            "target_app": "sketchup",
            "wall_count": wall_cnt,
            "output_files": out_files,
            "message": f"✓ SketchUp 임포트용 3D OBJ 생성 완료 ({wall_cnt}개 벽체 · 마감그룹 태그 포함) → SketchUp에서 {obj_path.name} 가져오기!",
        }

    revit_dir = project_dir / "03_revit"
    revit_dir.mkdir(parents=True, exist_ok=True)
    seg_json = json.dumps([[round(s[1], 1), round(s[2], 1), round(s[3], 1), round(s[4], 1)] for s in norm_segs[:300]])
    py_code = f'''# YSJ STUDIO v9.3.1 — Auto-Build Revit 2027 Walls from Whole DWG/DXF
import clr, json
clr.AddReference("RevitAPI")
from Autodesk.Revit.DB import XYZ, Line, Wall, Level, FilteredElementCollector
doc = __revit__.ActiveUIDocument.Document
FT = 1.0 / 304.8
levels = sorted(list(FilteredElementCollector(doc).OfClass(Level)), key=lambda x: x.Elevation)
base_lvl = levels[0] if levels else None
segs = json.loads(r"""{seg_json}""")
created = 0
if base_lvl:
    for x1, y1, x2, y2 in segs:
        p1, p2 = XYZ(x1 * FT, y1 * FT, 0), XYZ(x2 * FT, y2 * FT, 0)
        if p1.DistanceTo(p2) > 0.35:
            Wall.Create(doc, Line.CreateBound(p1, p2), base_lvl.Id, False)
            created += 1
print("YSJ_DXF_WALLS_CREATED:", created)
'''
    script_path = revit_dir / "build_walls_from_dxf.py"
    script_path.write_text(py_code, encoding="utf-8")
    out_files.append(str(script_path))

    live_ok = False
    try:
        req = urllib.request.Request(
            "http://localhost:48884/revit_mcp/execute_code/",
            data=json.dumps({"code": py_code}).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=20) as resp:
            live_ok = resp.status == 200
    except Exception:
        live_ok = False

    return {
        "ok": True,
        "target_app": "revit",
        "wall_count": wall_cnt,
        "live": live_ok,
        "output_files": out_files,
        "message": f"✓ Revit 2027 벽체 변환 완료 ({wall_cnt}개 선분 · Live={live_ok} · 마감: {exterior_material or '기본'})",
    }
