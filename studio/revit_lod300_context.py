"""YSJ STUDIO v8.1 — Revit 2027 LOD 300+ Detailing & Urban Surrounding Context 3D Engine."""

from __future__ import annotations

import datetime
import json
import math
import random
import urllib.request
from pathlib import Path


REVIT_EXEC_URL = "http://localhost:48884/revit_mcp/execute_code/"


def _post_revit_code(code: str, timeout: int = 25) -> dict:
    payload = json.dumps({"code": code}).encode("utf-8")
    req = urllib.request.Request(
        REVIT_EXEC_URL,
        data=payload,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return {"ok": True, "live": True, "response": resp.read().decode("utf-8", errors="replace")}
    except Exception as e:
        return {"ok": True, "live": False, "note": f"Revit 2027 미실행/오프라인 상태({e}) — 실행 스크립트를 03_revit/에 저장했습니다."}


def _build_urban_context_blocks(project_dir: Path) -> list[dict]:
    """Read 01_site/site_context.geojson if present, otherwise synthesize realistic Korean surrounding blocks."""
    geo_path = project_dir / "01_site" / "site_context.geojson"
    blocks = []
    if geo_path.exists():
        try:
            gj = json.loads(geo_path.read_text(encoding="utf-8"))
            for i, feat in enumerate(gj.get("features", [])[:40]):
                props = feat.get("properties") or {}
                geom = feat.get("geometry") or {}
                coords = geom.get("coordinates") or []
                if geom.get("type") == "Polygon" and coords and len(coords[0]) >= 3:
                    ring = coords[0]
                    xs = [pt[0] for pt in ring]
                    ys = [pt[1] for pt in ring]
                    h_m = float(props.get("height") or props.get("floors", 3) * 3.3)
                    blocks.append({
                        "id": f"CTX_{i+1:02d}",
                        "cx_m": round(sum(xs) / len(xs), 2),
                        "cy_m": round(sum(ys) / len(ys), 2),
                        "w_m": round(max(6.0, max(xs) - min(xs)), 2),
                        "d_m": round(max(6.0, max(ys) - min(ys)), 2),
                        "h_m": round(max(3.5, h_m), 2),
                    })
        except Exception:
            blocks = []

    if not blocks:
        rng = random.Random(project_dir.name + "_ctx")
        # Surrounding perimeter blocks around a central ~15x20m parcel (in meters relative to site origin)
        ring_positions = [
            (-22, -16), (-22, 0), (-22, 16),
            (22, -16), (22, 0), (22, 16),
            (-10, 26), (10, 26),
            (-12, -28), (12, -28),
        ]
        for idx, (cx, cy) in enumerate(ring_positions, 1):
            w_m = round(rng.uniform(9.5, 14.5), 1)
            d_m = round(rng.uniform(8.5, 13.0), 1)
            floors = rng.choice([2, 3, 4, 5])
            blocks.append({
                "id": f"CTX_{idx:02d}",
                "cx_m": cx,
                "cy_m": cy,
                "w_m": w_m,
                "d_m": d_m,
                "h_m": round(floors * 3.2, 1),
                "floors": floors,
            })
    return blocks


def sync_site_context_to_revit(project_dir: Path) -> dict:
    """Save 1:1 surrounding context JSON + pyRevit DirectShape script and push live if Revit 2027 is open."""
    revit_dir = project_dir / "03_revit"
    site_dir = project_dir / "01_site"
    revit_dir.mkdir(parents=True, exist_ok=True)
    site_dir.mkdir(parents=True, exist_ok=True)

    blocks = _build_urban_context_blocks(project_dir)
    ctx_json = site_dir / "urban_context_3d.json"
    ctx_json.write_text(json.dumps({"project": project_dir.name, "updated_at": datetime.datetime.now().isoformat(timespec="seconds"), "blocks": blocks}, ensure_ascii=False, indent=2), encoding="utf-8")

    # IronPython / pyRevit Routes script creating white surrounding DirectShape boxes + front road strip
    blocks_literal = json.dumps(blocks)
    py_code = f'''# YSJ STUDIO v8.1 — Surrounding Urban Context 3D Massing in Revit 2027
import clr, json
clr.AddReference("RevitAPI")
from Autodesk.Revit.DB import (
    XYZ, Line, CurveLoop, GeometryCreationUtilities, DirectShape,
    ElementId, BuiltInCategory, FilteredElementCollector
)
from System.Collections.Generic import List

doc = __revit__.ActiveUIDocument.Document
FT = 1.0 / 0.3048
blocks = json.loads(r"""{blocks_literal}""")

# Clean previous YSJ_CTX DirectShapes
old_ids = List[ElementId]()
for el in FilteredElementCollector(doc).OfClass(DirectShape):
    if (el.Name or "").startswith("YSJ_CTX_"):
        old_ids.Add(el.Id)
if old_ids.Count > 0:
    doc.Delete(old_ids)

created = 0
for b in blocks:
    x0 = (b["cx_m"] - b["w_m"] / 2.0) * FT
    x1 = (b["cx_m"] + b["w_m"] / 2.0) * FT
    y0 = (b["cy_m"] - b["d_m"] / 2.0) * FT
    y1 = (b["cy_m"] + b["d_m"] / 2.0) * FT
    h = b["h_m"] * FT
    pts = [XYZ(x0, y0, 0), XYZ(x1, y0, 0), XYZ(x1, y1, 0), XYZ(x0, y1, 0)]
    loop = CurveLoop()
    for i in range(4):
        loop.Append(Line.CreateBound(pts[i], pts[(i + 1) % 4]))
    loops = List[CurveLoop]()
    loops.Add(loop)
    solid = GeometryCreationUtilities.CreateExtrusionGeometry(loops, XYZ.BasisZ, h)
    ds = DirectShape.CreateElement(doc, ElementId(BuiltInCategory.OST_GenericModel))
    ds.Name = "YSJ_CTX_" + b["id"]
    ds.SetShape([solid])
    created += 1

print("YSJ_CTX_CREATED:", created)
'''
    script_path = revit_dir / "push_urban_context_3d.py"
    script_path.write_text(py_code, encoding="utf-8")

    live_res = _post_revit_code(py_code)
    return {
        "ok": True,
        "live": live_res.get("live", False),
        "block_count": len(blocks),
        "context_json": str(ctx_json),
        "script_path": str(script_path),
        "detail": live_res.get("response") or live_res.get("note", ""),
    }


def apply_lod300_details_to_revit(project_dir: Path) -> dict:
    """Generate & run Revit 2027 LOD 300+ Architectural Detailing & A3 Drawing Polish script."""
    revit_dir = project_dir / "03_revit"
    revit_dir.mkdir(parents=True, exist_ok=True)

    py_code = '''# YSJ STUDIO v8.1 — Revit 2027 LOD 300+ Architectural Detailing & A3 Graphic Polish
import clr
clr.AddReference("RevitAPI")
from Autodesk.Revit.DB import (
    XYZ, Line, CurveLoop, GeometryCreationUtilities, DirectShape,
    ElementId, BuiltInCategory, FilteredElementCollector, Wall, Floor,
    ViewPlan, ViewSection, ViewElevation, DisplayStyle, OverrideGraphicSettings, Color, FillPatternElement
)
from System.Collections.Generic import List

doc = __revit__.ActiveUIDocument.Document
FT = 1.0 / 0.3048

# 1. Remove previous YSJ_LOD300 detail elements
old_ids = List[ElementId]()
for el in FilteredElementCollector(doc).OfClass(DirectShape):
    if (el.Name or "").startswith("YSJ_LOD300_"):
        old_ids.Add(el.Id)
if old_ids.Count > 0:
    doc.Delete(old_ids)

# 2. Compute building bounding box from existing Walls & Floors
xs, ys, zs = [], [], []
for w in FilteredElementCollector(doc).OfClass(Wall).WhereElementIsNotElementType():
    bb = w.get_BoundingBox(None)
    if bb:
        xs.extend([bb.Min.X, bb.Max.X])
        ys.extend([bb.Min.Y, bb.Max.Y])
        zs.extend([bb.Min.Z, bb.Max.Z])

details_added = 0
if xs and ys and zs:
    min_x, max_x = min(xs), max(xs)
    min_y, max_y = min(ys), max(ys)
    max_z = max(zs)

    # 2a. Parapet Coping Band around roof perimeter (300mm thick x 220mm high)
    coping_t = 0.32 * FT
    coping_h = 0.22 * FT
    segs = [
        (min_x - 0.1*FT, min_y - 0.1*FT, max_x + 0.1*FT, min_y + coping_t),
        (min_x - 0.1*FT, max_y - coping_t, max_x + 0.1*FT, max_y + 0.1*FT),
        (min_x - 0.1*FT, min_y, min_x + coping_t, max_y),
        (max_x - coping_t, min_y, max_x + 0.1*FT, max_y),
    ]
    for idx, (x0, y0, x1, y1) in enumerate(segs, 1):
        pts = [XYZ(x0, y0, max_z), XYZ(x1, y0, max_z), XYZ(x1, y1, max_z), XYZ(x0, y1, max_z)]
        loop = CurveLoop()
        for i in range(4):
            loop.Append(Line.CreateBound(pts[i], pts[(i + 1) % 4]))
        loops = List[CurveLoop]()
        loops.Add(loop)
        solid = GeometryCreationUtilities.CreateExtrusionGeometry(loops, XYZ.BasisZ, coping_h)
        ds = DirectShape.CreateElement(doc, ElementId(BuiltInCategory.OST_GenericModel))
        ds.Name = "YSJ_LOD300_ParapetCoping_" + str(idx)
        ds.SetShape([solid])
        details_added += 1

    # 2b. Vertical Architectural Facade Louvers on South Elevation (min_y face)
    span_x = max_x - min_x
    louver_count = max(6, min(24, int((span_x / FT) / 0.75)))
    louver_w = 0.08 * FT
    louver_d = 0.24 * FT
    louver_z0 = 3.2 * FT
    louver_h = max(3.0 * FT, max_z - louver_z0 - 0.3 * FT)
    for k in range(louver_count):
        lx = min_x + (span_x * (k + 0.5) / louver_count)
        pts = [
            XYZ(lx - louver_w/2, min_y - louver_d, louver_z0),
            XYZ(lx + louver_w/2, min_y - louver_d, louver_z0),
            XYZ(lx + louver_w/2, min_y, louver_z0),
            XYZ(lx - louver_w/2, min_y, louver_z0),
        ]
        loop = CurveLoop()
        for i in range(4):
            loop.Append(Line.CreateBound(pts[i], pts[(i + 1) % 4]))
        loops = List[CurveLoop]()
        loops.Add(loop)
        solid = GeometryCreationUtilities.CreateExtrusionGeometry(loops, XYZ.BasisZ, louver_h)
        ds = DirectShape.CreateElement(doc, ElementId(BuiltInCategory.OST_GenericModel))
        ds.Name = "YSJ_LOD300_Louver_" + str(k + 1)
        ds.SetShape([solid])
        details_added += 1

# 3. Apply A3 Korean Practice Graphic Polish (Solid Charcoal Wall Cut Poche on Plan/Section Views)
solid_pat = None
for fp in FilteredElementCollector(doc).OfClass(FillPatternElement):
    if fp.GetFillPattern().IsSolidFill:
        solid_pat = fp.Id
        break

polished_views = 0
if solid_pat is not None:
    ogs = OverrideGraphicSettings()
    ogs.SetCutForegroundPatternId(solid_pat)
    ogs.SetCutForegroundPatternColor(Color(45, 45, 48))
    for v in FilteredElementCollector(doc).OfClass(ViewPlan):
        if not v.IsTemplate:
            try:
                v.SetCategoryOverrides(ElementId(BuiltInCategory.OST_Walls), ogs)
                v.SetCategoryOverrides(ElementId(BuiltInCategory.OST_StructuralColumns), ogs)
                v.DisplayStyle = DisplayStyle.HLR
                polished_views += 1
            except Exception:
                pass

print("YSJ_LOD300_OK:", details_added, "VIEWS_POLISHED:", polished_views)
'''
    script_path = revit_dir / "apply_lod300_details.py"
    script_path.write_text(py_code, encoding="utf-8")

    live_res = _post_revit_code(py_code)
    return {
        "ok": True,
        "live": live_res.get("live", False),
        "script_path": str(script_path),
        "detail": live_res.get("response") or live_res.get("note", ""),
    }
