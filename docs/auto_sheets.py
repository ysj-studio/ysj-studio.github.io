# -*- coding: utf-8 -*-
r"""
Automated architectural sheet generation (Plans, Elevations, Sections, 3D Aerial)
with automatic scale fitting and title-block usable-area layout in Revit 2027
via direct HTTP POST to http://localhost:48884/revit_mcp/execute_code/.

Safety & Re-run Policy:
- Stores newly created view & sheet ElementIds in:
  C:\revit-ai\docs\auto_sheets_ids.json
- On re-run, deletes ONLY ElementIds recorded in auto_sheets_ids.json
  (sheets first, then generated views) before regenerating.
- Original floor plans, original elevations, and default {3D} views are strictly
  protected and never deleted.
- Follows the doc.IsModifiable transaction pattern from audit/qa_and_mark.py.
"""

import json
from pathlib import Path
import sys
import urllib.error
import urllib.request

# =============================================================================
# Configuration & Dimensions (mm)
# =============================================================================
API_URL = "http://localhost:48884/revit_mcp/execute_code/"
IDS_JSON_PATH = Path(r"C:\revit-ai\docs\auto_sheets_ids.json")

PLAN_CROP_MARGIN_MM = 1500.0
ELEV_CROP_MARGIN_MM = 1500.0
SECTION_MARGIN_MM = 1500.0
AERIAL_3D_MARGIN_RATIO = 0.15

USABLE_LEFT_MARGIN_MM = 35.0
USABLE_RIGHT_TITLEBLOCK_RATIO = 0.21
USABLE_BOTTOM_MARGIN_MM = 45.0
USABLE_TOP_MARGIN_MM = 35.0
CELL_FIT_RATIO = 0.70

STANDARD_SCALES = [10, 15, 20, 25, 30, 40, 50, 75, 100, 150, 200]

PLAN_SPECS = [
    {
        "level_name": "1F",
        "view_name": "1F_PLAN_DOC",
        "sheet_number": "A101",
        "sheet_name": "1F FLOOR PLAN",
    },
    {
        "level_name": "2F",
        "view_name": "2F_PLAN_DOC",
        "sheet_number": "A102",
        "sheet_name": "2F FLOOR PLAN",
    },
]

ELEV_SHEET_SPEC = {
    "sheet_number": "A201",
    "sheet_name": "ELEVATIONS",
    "max_views": 4,
    "view_name_prefix": "ELEV_",
    "view_name_suffix": "_DOC",
}

SECTION_SHEET_SPEC = {
    "sheet_number": "A301",
    "sheet_name": "BUILDING SECTIONS",
    "views": [
        {"view_name": "SECTION_X_DOC", "axis": "X"},
        {"view_name": "SECTION_Y_DOC", "axis": "Y"},
    ],
}

AERIAL_SHEET_SPEC = {
    "sheet_number": "A401",
    "sheet_name": "3D AERIAL VIEW",
    "view_name": "3D_AERIAL_DOC",
}


def load_previous_ids(json_path: Path) -> dict:
    """Load previously created sheet/view IDs for safe cleanup on re-run."""
    if not json_path.exists():
        return {"sheet_ids": [], "view_ids": []}
    try:
        data = json.loads(json_path.read_text(encoding="utf-8"))
        return {
            "sheet_ids": [int(x) for x in data.get("sheet_ids", [])],
            "view_ids": [int(x) for x in data.get("view_ids", [])],
        }
    except Exception:
        return {"sheet_ids": [], "view_ids": []}


def build_revit_code(prev_sheet_ids: list, prev_view_ids: list) -> str:
    cfg = {
        "plan_crop_margin_mm": PLAN_CROP_MARGIN_MM,
        "elev_crop_margin_mm": ELEV_CROP_MARGIN_MM,
        "section_margin_mm": SECTION_MARGIN_MM,
        "aerial_3d_margin_ratio": AERIAL_3D_MARGIN_RATIO,
        "usable_left_mm": USABLE_LEFT_MARGIN_MM,
        "usable_right_ratio": USABLE_RIGHT_TITLEBLOCK_RATIO,
        "usable_bottom_mm": USABLE_BOTTOM_MARGIN_MM,
        "usable_top_mm": USABLE_TOP_MARGIN_MM,
        "cell_fit_ratio": CELL_FIT_RATIO,
        "standard_scales": STANDARD_SCALES,
        "plan_specs": PLAN_SPECS,
        "elev_spec": ELEV_SHEET_SPEC,
        "section_spec": SECTION_SHEET_SPEC,
        "aerial_spec": AERIAL_SHEET_SPEC,
        "prev_sheet_ids": prev_sheet_ids,
        "prev_view_ids": prev_view_ids,
    }
    cfg_json = json.dumps(cfg)

    return f"""
import json
from System import Int64
from Autodesk.Revit.DB import (
    BoundingBoxXYZ,
    BuiltInCategory,
    BuiltInParameter,
    DisplayStyle,
    Element,
    ElementId,
    FamilySymbol,
    FilteredElementCollector,
    Transaction,
    Transform,
    View,
    View3D,
    ViewDuplicateOption,
    ViewFamily,
    ViewFamilyType,
    ViewOrientation3D,
    ViewPlan,
    ViewSection,
    ViewSheet,
    ViewType,
    Viewport,
    XYZ,
)

MM_TO_FT = 1.0 / 304.8
FT_TO_MM = 304.8
CFG = json.loads({cfg_json!r})

PLAN_MARGIN_FT = CFG["plan_crop_margin_mm"] * MM_TO_FT
ELEV_MARGIN_FT = CFG["elev_crop_margin_mm"] * MM_TO_FT
SECTION_MARGIN_FT = CFG["section_margin_mm"] * MM_TO_FT
AERIAL_MARGIN_RATIO = float(CFG["aerial_3d_margin_ratio"])
CELL_FIT_RATIO = float(CFG["cell_fit_ratio"])
STANDARD_SCALES = [int(s) for s in CFG["standard_scales"]]

GENERATED_VIEW_NAMES = set(
    [s["view_name"] for s in CFG["plan_specs"]]
    + [
        "{{}}{{}}{{}}".format(
            CFG["elev_spec"]["view_name_prefix"],
            i,
            CFG["elev_spec"]["view_name_suffix"],
        )
        for i in range(1, int(CFG["elev_spec"]["max_views"]) + 1)
    ]
    + [v["view_name"] for v in CFG["section_spec"]["views"]]
    + [CFG["aerial_spec"]["view_name"]]
)

def eid(e):
    v = getattr(e.Id, "Value", None)
    if v is not None:
        return int(v)
    return int(e.Id.IntegerValue)

def make_eid(val):
    try:
        return ElementId(Int64(val))
    except Exception:
        return ElementId(int(val))

def get_element_name(e):
    if e is None:
        return ""
    try:
        p = e.get_Parameter(BuiltInParameter.SYMBOL_NAME_PARAM)
        if p and p.HasValue:
            s = p.AsString()
            if s:
                return s
    except Exception:
        pass
    try:
        return Element.Name.__get__(e)
    except Exception:
        pass
    try:
        return e.Name
    except Exception:
        return ""

def set_view_scale(view, scale_val):
    scale_param = view.get_Parameter(BuiltInParameter.VIEW_SCALE_PULLDOWN_METRIC)
    if scale_param is not None and scale_param.IsReadOnly:
        if view.ViewTemplateId != ElementId.InvalidElementId:
            view.ViewTemplateId = ElementId.InvalidElementId
    view.Scale = int(scale_val)

def calc_fit_scale(crop_w_ft, crop_h_ft, cell_w_ft, cell_h_ft):
    if cell_w_ft <= 0.0 or cell_h_ft <= 0.0:
        return STANDARD_SCALES[-1]
    raw_scale = max(
        crop_w_ft / (cell_w_ft * CELL_FIT_RATIO),
        crop_h_ft / (cell_h_ft * CELL_FIT_RATIO),
    )
    for s in STANDARD_SCALES:
        if s >= raw_scale:
            return s
    return STANDARD_SCALES[-1]

def collect_protected_original_views():
    # Strictly protect original floor plans, original elevations, and default/original 3D views
    protected = set()
    for v in FilteredElementCollector(doc).OfClass(View):
        if v.IsTemplate:
            continue
        vname = get_element_name(v)
        if vname in GENERATED_VIEW_NAMES:
            continue
        if v.ViewType in (ViewType.FloorPlan, ViewType.Elevation, ViewType.ThreeD):
            protected.add(eid(v))
    return protected

def find_original_floor_plans(target_level_names):
    all_plans = [
        v for v in FilteredElementCollector(doc).OfClass(ViewPlan)
        if (not v.IsTemplate) and v.ViewType == ViewType.FloorPlan
    ]
    found = {{}}
    for lv_name in target_level_names:
        candidates = []
        for v in all_plans:
            gl = v.GenLevel
            if gl is None:
                continue
            if get_element_name(gl) != lv_name:
                continue
            v_name = get_element_name(v)
            if v_name in GENERATED_VIEW_NAMES:
                continue
            candidates.append((v, v_name))

        if not candidates:
            raise Exception("Original FloorPlan not found for level: " + lv_name)

        selected = None
        for v, v_name in candidates:
            if v_name == lv_name:
                selected = v
                break
        if selected is None:
            for v, v_name in candidates:
                if "site" not in v_name.lower():
                    selected = v
                    break
        if selected is None:
            selected = candidates[0][0]
        found[lv_name] = selected
    return found

def find_original_elevations(max_count):
    elevs = [
        v for v in FilteredElementCollector(doc).OfClass(View)
        if (not v.IsTemplate)
        and v.ViewType == ViewType.Elevation
        and (get_element_name(v) not in GENERATED_VIEW_NAMES)
    ]
    elevs.sort(key=lambda v: eid(v))
    return elevs[:max_count]

def find_view_family_type(target_family):
    for vft in FilteredElementCollector(doc).OfClass(ViewFamilyType):
        if vft.ViewFamily == target_family:
            return vft
    raise Exception("ViewFamilyType not found for: " + str(target_family))

def compute_model_bbox_ft():
    categories = [
        BuiltInCategory.OST_Walls,
        BuiltInCategory.OST_Floors,
        BuiltInCategory.OST_Roofs,
        BuiltInCategory.OST_Doors,
        BuiltInCategory.OST_Windows,
    ]
    min_x = min_y = min_z = None
    max_x = max_y = max_z = None
    count = 0

    for cat in categories:
        elems = (
            FilteredElementCollector(doc)
            .OfCategory(cat)
            .WhereElementIsNotElementType()
        )
        for el in elems:
            bb = el.get_BoundingBox(None)
            if bb is None:
                continue
            count += 1
            if min_x is None or bb.Min.X < min_x:
                min_x = bb.Min.X
            if min_y is None or bb.Min.Y < min_y:
                min_y = bb.Min.Y
            if min_z is None or bb.Min.Z < min_z:
                min_z = bb.Min.Z
            if max_x is None or bb.Max.X > max_x:
                max_x = bb.Max.X
            if max_y is None or bb.Max.Y > max_y:
                max_y = bb.Max.Y
            if max_z is None or bb.Max.Z > max_z:
                max_z = bb.Max.Z

    if count == 0:
        raise Exception("No model elements with valid BoundingBox found.")

    corners_8 = [
        XYZ(x, y, z)
        for x in (min_x, max_x)
        for y in (min_y, max_y)
        for z in (min_z, max_z)
    ]
    return {{
        "count": count,
        "min_x": min_x,
        "min_y": min_y,
        "min_z": min_z,
        "max_x": max_x,
        "max_y": max_y,
        "max_z": max_z,
        "dx": max_x - min_x,
        "dy": max_y - min_y,
        "dz": max_z - min_z,
        "cx": (min_x + max_x) * 0.5,
        "cy": (min_y + max_y) * 0.5,
        "cz": (min_z + max_z) * 0.5,
        "corners_8": corners_8,
    }}

def measure_usable_box_ft(sheet):
    tb_instances = list(
        FilteredElementCollector(doc, sheet.Id)
        .OfCategory(BuiltInCategory.OST_TitleBlocks)
        .WhereElementIsNotElementType()
    )
    tb_bb = None
    if tb_instances:
        tb_bb = tb_instances[0].get_BoundingBox(sheet)
        if tb_bb is None:
            tb_bb = tb_instances[0].get_BoundingBox(None)

    if tb_bb is not None:
        tb_min = tb_bb.Min
        tb_max = tb_bb.Max
    else:
        # Fallback A1 metric extents (841 x 594 mm)
        tb_min = XYZ(0.0, 0.0, 0.0)
        tb_max = XYZ(841.0 * MM_TO_FT, 594.0 * MM_TO_FT, 0.0)

    tb_w = tb_max.X - tb_min.X
    tb_h = tb_max.Y - tb_min.Y

    ux_min = tb_min.X + (CFG["usable_left_mm"] * MM_TO_FT)
    ux_max = tb_max.X - (tb_w * float(CFG["usable_right_ratio"]))
    uy_min = tb_min.Y + (CFG["usable_bottom_mm"] * MM_TO_FT)
    uy_max = tb_max.Y - (CFG["usable_top_mm"] * MM_TO_FT)

    return {{
        "tb_w": tb_w,
        "tb_h": tb_h,
        "ux_min": ux_min,
        "ux_max": ux_max,
        "uy_min": uy_min,
        "uy_max": uy_max,
        "uw": ux_max - ux_min,
        "uh": uy_max - uy_min,
        "center": XYZ((ux_min + ux_max) * 0.5, (uy_min + uy_max) * 0.5, 0.0),
    }}

def place_viewport_centered(sheet, view, cell_center):
    if not Viewport.CanAddViewToSheet(doc, sheet.Id, view.Id):
        raise Exception("Cannot add view {{}} to sheet {{}}".format(view.Name, sheet.SheetNumber))
    vp = Viewport.Create(doc, sheet.Id, view.Id, cell_center)
    doc.Regenerate()
    vp.SetBoxCenter(cell_center)
    return vp

def execute_all():
    # 1. Identify & protect original views before any deletion
    protected_ids = collect_protected_original_views()

    # 2. Delete ONLY previously tracked IDs from auto_sheets_ids.json
    deleted_ids = []
    for raw_id in list(CFG["prev_sheet_ids"]) + list(CFG["prev_view_ids"]):
        if raw_id in protected_ids:
            continue
        el_id = make_eid(raw_id)
        if doc.GetElement(el_id) is not None:
            doc.Delete(el_id)
            deleted_ids.append(raw_id)
    if deleted_ids:
        doc.Regenerate()

    # 3. Compute full model BoundingBox
    bbox = compute_model_bbox_ft()

    # 4. Find first loaded TitleBlock FamilySymbol
    tb_symbols = list(
        FilteredElementCollector(doc)
        .OfCategory(BuiltInCategory.OST_TitleBlocks)
        .OfClass(FamilySymbol)
    )
    if tb_symbols:
        tb_sym = tb_symbols[0]
        if not tb_sym.IsActive:
            tb_sym.Activate()
            doc.Regenerate()
        tb_id = tb_sym.Id
        tb_family = getattr(tb_sym, "FamilyName", "") or ""
        tb_type = get_element_name(tb_sym)
        tb_name = "{{}} : {{}}".format(tb_family, tb_type) if tb_family else tb_type
    else:
        tb_id = ElementId.InvalidElementId
        tb_name = "None (InvalidElementId)"

    sheet_ids = []
    view_ids = []
    viewport_ids = []
    sheet_reports = []

    # -------------------------------------------------------------------------
    # SHEETS 1 & 2: A101 ("1F FLOOR PLAN") & A102 ("2F FLOOR PLAN")
    # -------------------------------------------------------------------------
    plan_specs = CFG["plan_specs"]
    original_plans = find_original_floor_plans([s["level_name"] for s in plan_specs])

    # Create first sheet (A101) to measure exact TitleBlock BoundingBox & Usable Box
    first_sheet = ViewSheet.Create(doc, tb_id)
    first_sheet.SheetNumber = plan_specs[0]["sheet_number"]
    first_sheet.Name = plan_specs[0]["sheet_name"]
    doc.Regenerate()

    usable = measure_usable_box_ft(first_sheet)

    plan_crop_min_x = bbox["min_x"] - PLAN_MARGIN_FT
    plan_crop_max_x = bbox["max_x"] + PLAN_MARGIN_FT
    plan_crop_min_y = bbox["min_y"] - PLAN_MARGIN_FT
    plan_crop_max_y = bbox["max_y"] + PLAN_MARGIN_FT

    for idx, spec in enumerate(plan_specs):
        src_view = original_plans[spec["level_name"]]
        dup_id = src_view.Duplicate(ViewDuplicateOption.WithDetailing)
        dup_view = doc.GetElement(dup_id)
        dup_view.Name = spec["view_name"]

        dup_view.CropBoxActive = True
        doc.Regenerate()
        cb = dup_view.CropBox
        inv = cb.Transform.Inverse
        corners_xy = [
            XYZ(plan_crop_min_x, plan_crop_min_y, 0.0),
            XYZ(plan_crop_max_x, plan_crop_min_y, 0.0),
            XYZ(plan_crop_min_x, plan_crop_max_y, 0.0),
            XYZ(plan_crop_max_x, plan_crop_max_y, 0.0),
        ]
        local_pts = [inv.OfPoint(pt) for pt in corners_xy]
        lx_min = min(p.X for p in local_pts)
        lx_max = max(p.X for p in local_pts)
        ly_min = min(p.Y for p in local_pts)
        ly_max = max(p.Y for p in local_pts)

        new_cb = BoundingBoxXYZ()
        new_cb.Transform = cb.Transform
        new_cb.Min = XYZ(lx_min, ly_min, cb.Min.Z)
        new_cb.Max = XYZ(lx_max, ly_max, cb.Max.Z)
        dup_view.CropBox = new_cb
        dup_view.CropBoxActive = True
        dup_view.CropBoxVisible = False

        crop_w = lx_max - lx_min
        crop_h = ly_max - ly_min
        fit_scale = calc_fit_scale(crop_w, crop_h, usable["uw"], usable["uh"])
        set_view_scale(dup_view, fit_scale)
        doc.Regenerate()

        if idx == 0:
            sheet = first_sheet
        else:
            sheet = ViewSheet.Create(doc, tb_id)
            sheet.SheetNumber = spec["sheet_number"]
            sheet.Name = spec["sheet_name"]
            doc.Regenerate()

        vp = place_viewport_centered(sheet, dup_view, usable["center"])

        s_id = eid(sheet)
        v_id = eid(dup_view)
        vp_id = eid(vp)
        sheet_ids.append(s_id)
        view_ids.append(v_id)
        viewport_ids.append(vp_id)

        sheet_reports.append({{
            "sheet_number": sheet.SheetNumber,
            "sheet_name": sheet.Name,
            "sheet_id": s_id,
            "views": [
                {{
                    "view_name": dup_view.Name,
                    "view_id": v_id,
                    "viewport_id": vp_id,
                    "scale": dup_view.Scale,
                    "source_view_id": eid(src_view),
                    "crop_mm": [round(crop_w * FT_TO_MM, 1), round(crop_h * FT_TO_MM, 1)],
                    "center_mm": [round(usable["center"].X * FT_TO_MM, 1), round(usable["center"].Y * FT_TO_MM, 1)],
                }}
            ],
        }})

    # -------------------------------------------------------------------------
    # SHEET 3: A201 ("ELEVATIONS") - 2x2 grid, unified max scale
    # -------------------------------------------------------------------------
    elev_spec = CFG["elev_spec"]
    orig_elevs = find_original_elevations(int(elev_spec["max_views"]))
    if not orig_elevs:
        raise Exception("No original Elevation views found in document.")

    elev_cell_w = usable["uw"] * 0.5
    elev_cell_h = usable["uh"] * 0.5
    elev_cell_centers = [
        XYZ(usable["ux_min"] + elev_cell_w * 0.5, usable["uy_min"] + elev_cell_h * 1.5, 0.0),
        XYZ(usable["ux_min"] + elev_cell_w * 1.5, usable["uy_min"] + elev_cell_h * 1.5, 0.0),
        XYZ(usable["ux_min"] + elev_cell_w * 0.5, usable["uy_min"] + elev_cell_h * 0.5, 0.0),
        XYZ(usable["ux_min"] + elev_cell_w * 1.5, usable["uy_min"] + elev_cell_h * 0.5, 0.0),
    ]

    dup_elevs = []
    elev_scales = []
    for i, src_elev in enumerate(orig_elevs, start=1):
        dup_id = src_elev.Duplicate(ViewDuplicateOption.WithDetailing)
        dup_view = doc.GetElement(dup_id)
        dup_view.Name = "{{}}{{}}{{}}".format(
            elev_spec["view_name_prefix"], i, elev_spec["view_name_suffix"]
        )
        dup_view.CropBoxActive = True
        doc.Regenerate()

        cb = dup_view.CropBox
        inv = cb.Transform.Inverse
        local_pts = [inv.OfPoint(pt) for pt in bbox["corners_8"]]
        lx_min = min(p.X for p in local_pts) - ELEV_MARGIN_FT
        lx_max = max(p.X for p in local_pts) + ELEV_MARGIN_FT
        ly_min = min(p.Y for p in local_pts) - ELEV_MARGIN_FT
        ly_max = max(p.Y for p in local_pts) + ELEV_MARGIN_FT

        new_cb = BoundingBoxXYZ()
        new_cb.Transform = cb.Transform
        new_cb.Min = XYZ(lx_min, ly_min, cb.Min.Z)
        new_cb.Max = XYZ(lx_max, ly_max, cb.Max.Z)
        dup_view.CropBox = new_cb
        dup_view.CropBoxActive = True
        dup_view.CropBoxVisible = False

        crop_w = lx_max - lx_min
        crop_h = ly_max - ly_min
        elev_scales.append(calc_fit_scale(crop_w, crop_h, elev_cell_w, elev_cell_h))
        dup_elevs.append((dup_view, src_elev, crop_w, crop_h))

    unified_elev_scale = max(elev_scales)
    for dup_view, _, _, _ in dup_elevs:
        set_view_scale(dup_view, unified_elev_scale)
    doc.Regenerate()

    elev_sheet = ViewSheet.Create(doc, tb_id)
    elev_sheet.SheetNumber = elev_spec["sheet_number"]
    elev_sheet.Name = elev_spec["sheet_name"]
    doc.Regenerate()

    es_id = eid(elev_sheet)
    sheet_ids.append(es_id)
    elev_view_reports = []
    for idx, (dup_view, src_elev, crop_w, crop_h) in enumerate(dup_elevs):
        c_pt = elev_cell_centers[idx]
        vp = place_viewport_centered(elev_sheet, dup_view, c_pt)
        v_id = eid(dup_view)
        vp_id = eid(vp)
        view_ids.append(v_id)
        viewport_ids.append(vp_id)
        elev_view_reports.append({{
            "view_name": dup_view.Name,
            "view_id": v_id,
            "viewport_id": vp_id,
            "scale": dup_view.Scale,
            "source_view_id": eid(src_elev),
            "crop_mm": [round(crop_w * FT_TO_MM, 1), round(crop_h * FT_TO_MM, 1)],
            "center_mm": [round(c_pt.X * FT_TO_MM, 1), round(c_pt.Y * FT_TO_MM, 1)],
        }})

    sheet_reports.append({{
        "sheet_number": elev_sheet.SheetNumber,
        "sheet_name": elev_sheet.Name,
        "sheet_id": es_id,
        "views": elev_view_reports,
    }})

    # -------------------------------------------------------------------------
    # SHEET 4: A301 ("BUILDING SECTIONS") - 2x1 left-right, unified scale
    # -------------------------------------------------------------------------
    sec_spec = CFG["section_spec"]
    sec_vft = find_view_family_type(ViewFamily.Section)

    sec_cell_w = usable["uw"] * 0.5
    sec_cell_h = usable["uh"]
    sec_cell_centers = [
        XYZ(usable["ux_min"] + sec_cell_w * 0.5, usable["uy_min"] + sec_cell_h * 0.5, 0.0),
        XYZ(usable["ux_min"] + sec_cell_w * 1.5, usable["uy_min"] + sec_cell_h * 0.5, 0.0),
    ]

    created_sections = []
    sec_scales = []
    for vspec in sec_spec["views"]:
        axis = vspec["axis"]
        t = Transform.Identity
        t.Origin = XYZ(bbox["cx"], bbox["cy"], bbox["cz"])
        if axis == "X":
            t.BasisX = XYZ(1.0, 0.0, 0.0)
            t.BasisY = XYZ(0.0, 0.0, 1.0)
            t.BasisZ = XYZ(0.0, -1.0, 0.0)
            half_w = bbox["dx"] * 0.5 + SECTION_MARGIN_FT
            half_h = bbox["dz"] * 0.5 + SECTION_MARGIN_FT
            depth = bbox["dy"] * 0.5 + SECTION_MARGIN_FT
        else:
            t.BasisX = XYZ(0.0, 1.0, 0.0)
            t.BasisY = XYZ(0.0, 0.0, 1.0)
            t.BasisZ = XYZ(1.0, 0.0, 0.0)
            half_w = bbox["dy"] * 0.5 + SECTION_MARGIN_FT
            half_h = bbox["dz"] * 0.5 + SECTION_MARGIN_FT
            depth = bbox["dx"] * 0.5 + SECTION_MARGIN_FT

        sec_box = BoundingBoxXYZ()
        sec_box.Transform = t
        sec_box.Min = XYZ(-half_w, -half_h, 0.0)
        sec_box.Max = XYZ(half_w, half_h, depth)

        sec_view = ViewSection.CreateSection(doc, sec_vft.Id, sec_box)
        sec_view.Name = vspec["view_name"]
        sec_view.CropBoxActive = True
        sec_view.CropBoxVisible = False

        crop_w = 2.0 * half_w
        crop_h = 2.0 * half_h
        sec_scales.append(calc_fit_scale(crop_w, crop_h, sec_cell_w, sec_cell_h))
        created_sections.append((sec_view, crop_w, crop_h))

    unified_sec_scale = max(sec_scales)
    for sec_view, _, _ in created_sections:
        set_view_scale(sec_view, unified_sec_scale)
    doc.Regenerate()

    sec_sheet = ViewSheet.Create(doc, tb_id)
    sec_sheet.SheetNumber = sec_spec["sheet_number"]
    sec_sheet.Name = sec_spec["sheet_name"]
    doc.Regenerate()

    ss_id = eid(sec_sheet)
    sheet_ids.append(ss_id)
    sec_view_reports = []
    for idx, (sec_view, crop_w, crop_h) in enumerate(created_sections):
        c_pt = sec_cell_centers[idx]
        vp = place_viewport_centered(sec_sheet, sec_view, c_pt)
        v_id = eid(sec_view)
        vp_id = eid(vp)
        view_ids.append(v_id)
        viewport_ids.append(vp_id)
        sec_view_reports.append({{
            "view_name": sec_view.Name,
            "view_id": v_id,
            "viewport_id": vp_id,
            "scale": sec_view.Scale,
            "crop_mm": [round(crop_w * FT_TO_MM, 1), round(crop_h * FT_TO_MM, 1)],
            "center_mm": [round(c_pt.X * FT_TO_MM, 1), round(c_pt.Y * FT_TO_MM, 1)],
        }})

    sheet_reports.append({{
        "sheet_number": sec_sheet.SheetNumber,
        "sheet_name": sec_sheet.Name,
        "sheet_id": ss_id,
        "views": sec_view_reports,
    }})

    # -------------------------------------------------------------------------
    # SHEET 5: A401 ("3D AERIAL VIEW") - SE isometric, ShadingWithEdges
    # -------------------------------------------------------------------------
    aerial_spec = CFG["aerial_spec"]
    v3d_vft = find_view_family_type(ViewFamily.ThreeDimensional)

    v3d = View3D.CreateIsometric(doc, v3d_vft.Id)
    v3d.Name = aerial_spec["view_name"]

    dist = max(bbox["dx"], bbox["dy"], bbox["dz"], 10.0) * 1.5
    target = XYZ(bbox["cx"], bbox["cy"], bbox["cz"])
    eye = XYZ(bbox["cx"] + dist, bbox["cy"] - dist, bbox["cz"] + dist * 0.85)
    forward = (target - eye).Normalize()
    world_z = XYZ(0.0, 0.0, 1.0)
    right = forward.CrossProduct(world_z).Normalize()
    up = right.CrossProduct(forward).Normalize()

    v3d.SetOrientation(ViewOrientation3D(eye, up, forward))
    v3d.DisplayStyle = DisplayStyle.ShadingWithEdges
    v3d.CropBoxActive = True
    doc.Regenerate()

    cb3d = v3d.CropBox
    inv3d = cb3d.Transform.Inverse
    local_3d = [inv3d.OfPoint(pt) for pt in bbox["corners_8"]]
    lx_min = min(p.X for p in local_3d)
    lx_max = max(p.X for p in local_3d)
    ly_min = min(p.Y for p in local_3d)
    ly_max = max(p.Y for p in local_3d)
    pad_x = (lx_max - lx_min) * AERIAL_MARGIN_RATIO
    pad_y = (ly_max - ly_min) * AERIAL_MARGIN_RATIO

    new_cb3d = BoundingBoxXYZ()
    new_cb3d.Transform = cb3d.Transform
    new_cb3d.Min = XYZ(lx_min - pad_x, ly_min - pad_y, cb3d.Min.Z)
    new_cb3d.Max = XYZ(lx_max + pad_x, ly_max + pad_y, cb3d.Max.Z)
    v3d.CropBox = new_cb3d
    v3d.CropBoxActive = True
    v3d.CropBoxVisible = False

    crop_3d_w = (lx_max + pad_x) - (lx_min - pad_x)
    crop_3d_h = (ly_max + pad_y) - (ly_min - pad_y)
    scale_3d = calc_fit_scale(crop_3d_w, crop_3d_h, usable["uw"], usable["uh"])
    set_view_scale(v3d, scale_3d)
    doc.Regenerate()

    aerial_sheet = ViewSheet.Create(doc, tb_id)
    aerial_sheet.SheetNumber = aerial_spec["sheet_number"]
    aerial_sheet.Name = aerial_spec["sheet_name"]
    doc.Regenerate()

    as_id = eid(aerial_sheet)
    vp3d = place_viewport_centered(aerial_sheet, v3d, usable["center"])
    v3d_id = eid(v3d)
    vp3d_id = eid(vp3d)
    sheet_ids.append(as_id)
    view_ids.append(v3d_id)
    viewport_ids.append(vp3d_id)

    sheet_reports.append({{
        "sheet_number": aerial_sheet.SheetNumber,
        "sheet_name": aerial_sheet.Name,
        "sheet_id": as_id,
        "views": [
            {{
                "view_name": v3d.Name,
                "view_id": v3d_id,
                "viewport_id": vp3d_id,
                "scale": v3d.Scale,
                "display_style": str(v3d.DisplayStyle),
                "crop_mm": [round(crop_3d_w * FT_TO_MM, 1), round(crop_3d_h * FT_TO_MM, 1)],
                "center_mm": [round(usable["center"].X * FT_TO_MM, 1), round(usable["center"].Y * FT_TO_MM, 1)],
            }}
        ],
    }})

    return {{
        "doc_title": doc.Title,
        "deleted_previous_ids": deleted_ids,
        "title_block_name": tb_name,
        "title_block_id": int(tb_id.Value) if hasattr(tb_id, "Value") else int(tb_id.IntegerValue),
        "model_bbox_mm": {{
            "element_count": bbox["count"],
            "min_x": round(bbox["min_x"] * FT_TO_MM, 1),
            "min_y": round(bbox["min_y"] * FT_TO_MM, 1),
            "min_z": round(bbox["min_z"] * FT_TO_MM, 1),
            "max_x": round(bbox["max_x"] * FT_TO_MM, 1),
            "max_y": round(bbox["max_y"] * FT_TO_MM, 1),
            "max_z": round(bbox["max_z"] * FT_TO_MM, 1),
        }},
        "usable_box_mm": {{
            "tb_w": round(usable["tb_w"] * FT_TO_MM, 1),
            "tb_h": round(usable["tb_h"] * FT_TO_MM, 1),
            "ux_min": round(usable["ux_min"] * FT_TO_MM, 1),
            "ux_max": round(usable["ux_max"] * FT_TO_MM, 1),
            "uy_min": round(usable["uy_min"] * FT_TO_MM, 1),
            "uy_max": round(usable["uy_max"] * FT_TO_MM, 1),
            "uw": round(usable["uw"] * FT_TO_MM, 1),
            "uh": round(usable["uh"] * FT_TO_MM, 1),
        }},
        "sheet_ids": sheet_ids,
        "view_ids": view_ids,
        "viewport_ids": viewport_ids,
        "sheets": sheet_reports,
    }}

if doc.IsModifiable:
    # /execute_code/ already wraps execution in a single Revit Transaction
    result = execute_all()
else:
    t = Transaction(doc, "Auto Generate Architectural Drawing Sheets")
    t.Start()
    try:
        result = execute_all()
        t.Commit()
    except Exception:
        if t.HasStarted():
            t.RollBack()
        raise

print(json.dumps(result, ensure_ascii=True))
"""


def main() -> None:
    prev = load_previous_ids(IDS_JSON_PATH)
    code = build_revit_code(
        prev_sheet_ids=prev["sheet_ids"],
        prev_view_ids=prev["view_ids"],
    )

    payload = {
        "code": code,
        "description": "Auto-generate 5 architectural sheets (Plans, Elevations, Sections, 3D Aerial) with auto-fit scales",
    }

    req = urllib.request.Request(
        API_URL,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )

    try:
        with urllib.request.urlopen(req, timeout=90) as resp:
            http_status = resp.status
            raw_body = resp.read().decode("utf-8", errors="replace")
    except urllib.error.HTTPError as e:
        print(f"HTTP_STATUS: {e.code}")
        print(e.read().decode("utf-8", errors="replace"))
        sys.exit(1)
    except Exception as e:
        print(f"CONNECTION_ERROR: {type(e).__name__}: {e}")
        sys.exit(1)

    body = json.loads(raw_body)
    if body.get("status") != "success":
        print(f"HTTP_STATUS: {http_status}")
        print(raw_body)
        sys.exit(1)

    output_text = body.get("output", "").strip()
    result = json.loads(output_text)

    IDS_JSON_PATH.parent.mkdir(parents=True, exist_ok=True)
    saved_record = {
        "doc_title": result.get("doc_title"),
        "title_block_name": result.get("title_block_name"),
        "title_block_id": result.get("title_block_id"),
        "sheet_ids": result.get("sheet_ids", []),
        "view_ids": result.get("view_ids", []),
        "viewport_ids": result.get("viewport_ids", []),
        "sheets": result.get("sheets", []),
    }
    IDS_JSON_PATH.write_text(
        json.dumps(saved_record, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )

    print(
        json.dumps(
            {
                "http_status": http_status,
                "ids_json_path": str(IDS_JSON_PATH),
                "result": result,
            },
            ensure_ascii=False,
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
