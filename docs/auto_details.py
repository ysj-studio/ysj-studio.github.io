# -*- coding: utf-8 -*-
r"""
Auto-generate Architectural Standard Detail Drawings (4 types: F01, W01, C01, B01)
in a 1:10 ViewDrafting ("DETAIL_STD_4TYPES") and place it on Sheet A204
("STANDARD DETAIL DRAWINGS") in Revit 2027 via direct HTTP POST to
http://localhost:48884/revit_mcp/execute_code/.

Safety & Encoding Rules:
- Reads Korean material names & thicknesses directly inside Revit IronPython
  via io.open(r"C:\revit-ai\docs\details_spec.json", "r", encoding="utf-8")
  so no non-ASCII literals are embedded in the executed IronPython source.
- Tracks generated Drafting View & Sheet ElementIds in:
  C:\revit-ai\docs\auto_details_ids.json
- On re-run, deletes ONLY the IDs stored in auto_details_ids.json before regenerating.
- Uses the doc.IsModifiable transaction pattern from audit/qa_and_mark.py & docs/auto_sheets.py.
"""

import json
from pathlib import Path
import sys
import urllib.error
import urllib.request

# =============================================================================
# Configuration & Layout Dimensions (mm)
# =============================================================================
API_URL = "http://localhost:48884/revit_mcp/execute_code/"
SPEC_JSON_PATH = Path(r"C:\revit-ai\docs\details_spec.json")
IDS_JSON_PATH = Path(r"C:\revit-ai\docs\auto_details_ids.json")

DRAFTING_VIEW_NAME = "DETAIL_STD_4TYPES"
DRAFTING_VIEW_SCALE = 10
SHEET_NUMBER = "A204"
SHEET_NAME = "STANDARD DETAIL DRAWINGS"

CELL_W_MM = 3000.0
CELL_H_MM = 2000.0
CELL_GAP_MM = 100.0

TITLE_BAND_H_MM = 300.0
ROOM_BAND_H_MM = 260.0

STACK_X0_OFFSET_MM = 520.0
STACK_X1_OFFSET_MM = 1220.0
STACK_TOTAL_H_MM = 1000.0
MIN_LAYER_VISUAL_H_MM = 55.0

DIM_LINE_X_OFFSET_MM = 360.0
DIM_TICK_HALF_MM = 32.0
LEADER_ELBOW_X1_OFFSET_MM = 1360.0
LEADER_ELBOW_X2_OFFSET_MM = 1440.0
LEADER_END_X_OFFSET_MM = 1520.0
LABEL_TEXT_X_OFFSET_MM = 1560.0
MIN_LABEL_SPACING_MM = 180.0

USABLE_LEFT_MARGIN_MM = 35.0
USABLE_RIGHT_TITLEBLOCK_RATIO = 0.21
USABLE_BOTTOM_MARGIN_MM = 45.0
USABLE_TOP_MARGIN_MM = 35.0


def load_previous_ids(json_path: Path) -> dict:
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
        "spec_json_path": str(SPEC_JSON_PATH),
        "drafting_view_name": DRAFTING_VIEW_NAME,
        "drafting_view_scale": DRAFTING_VIEW_SCALE,
        "sheet_number": SHEET_NUMBER,
        "sheet_name": SHEET_NAME,
        "cell_w_mm": CELL_W_MM,
        "cell_h_mm": CELL_H_MM,
        "cell_gap_mm": CELL_GAP_MM,
        "title_band_h_mm": TITLE_BAND_H_MM,
        "room_band_h_mm": ROOM_BAND_H_MM,
        "stack_x0_mm": STACK_X0_OFFSET_MM,
        "stack_x1_mm": STACK_X1_OFFSET_MM,
        "stack_total_h_mm": STACK_TOTAL_H_MM,
        "min_layer_visual_h_mm": MIN_LAYER_VISUAL_H_MM,
        "dim_line_x_mm": DIM_LINE_X_OFFSET_MM,
        "dim_tick_half_mm": DIM_TICK_HALF_MM,
        "leader_x1_mm": LEADER_ELBOW_X1_OFFSET_MM,
        "leader_x2_mm": LEADER_ELBOW_X2_OFFSET_MM,
        "leader_end_x_mm": LEADER_END_X_OFFSET_MM,
        "label_x_mm": LABEL_TEXT_X_OFFSET_MM,
        "min_label_spacing_mm": MIN_LABEL_SPACING_MM,
        "usable_left_mm": USABLE_LEFT_MARGIN_MM,
        "usable_right_ratio": USABLE_RIGHT_TITLEBLOCK_RATIO,
        "usable_bottom_mm": USABLE_BOTTOM_MARGIN_MM,
        "usable_top_mm": USABLE_TOP_MARGIN_MM,
        "prev_sheet_ids": prev_sheet_ids,
        "prev_view_ids": prev_view_ids,
    }
    cfg_json = json.dumps(cfg, ensure_ascii=True)

    return f"""
import io
import json
from System import Int64
from System.Collections.Generic import List
from Autodesk.Revit.DB import (
    BuiltInCategory,
    BuiltInParameter,
    CurveLoop,
    Element,
    ElementId,
    ElementTypeGroup,
    FamilySymbol,
    FilledRegion,
    FilledRegionType,
    FilteredElementCollector,
    HorizontalTextAlignment,
    Line,
    TextNote,
    TextNoteOptions,
    TextNoteType,
    Transaction,
    ViewDrafting,
    ViewFamily,
    ViewFamilyType,
    ViewSheet,
    Viewport,
    XYZ,
)

MM_TO_FT = 1.0 / 304.8
FT_TO_MM = 304.8
CFG = json.loads({cfg_json!r})

def mm(val):
    return float(val) * MM_TO_FT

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

def draw_line_mm(view, x1, y1, x2, y2):
    p1 = XYZ(mm(x1), mm(y1), 0.0)
    p2 = XYZ(mm(x2), mm(y2), 0.0)
    if p1.DistanceTo(p2) < 0.005:
        return None
    return doc.Create.NewDetailCurve(view, Line.CreateBound(p1, p2))

def draw_rect_lines_mm(view, x0, y0, x1, y1):
    draw_line_mm(view, x0, y0, x1, y0)
    draw_line_mm(view, x1, y0, x1, y1)
    draw_line_mm(view, x1, y1, x0, y1)
    draw_line_mm(view, x0, y1, x0, y0)

def create_filled_rect_mm(view, fr_type_id, x0, y0, x1, y1):
    p0 = XYZ(mm(x0), mm(y0), 0.0)
    p1 = XYZ(mm(x1), mm(y0), 0.0)
    p2 = XYZ(mm(x1), mm(y1), 0.0)
    p3 = XYZ(mm(x0), mm(y1), 0.0)
    loop = CurveLoop()
    loop.Append(Line.CreateBound(p0, p1))
    loop.Append(Line.CreateBound(p1, p2))
    loop.Append(Line.CreateBound(p2, p3))
    loop.Append(Line.CreateBound(p3, p0))
    loops = List[CurveLoop]()
    loops.Add(loop)
    return FilledRegion.Create(doc, fr_type_id, view.Id, loops)

def place_text_mm(view, text_str, x_mm, y_mm, text_type_id, align=HorizontalTextAlignment.Left):
    opts = TextNoteOptions(text_type_id)
    opts.HorizontalAlignment = align
    return TextNote.Create(doc, view.Id, XYZ(mm(x_mm), mm(y_mm), 0.0), text_str, opts)

def select_text_note_types():
    t_types = list(FilteredElementCollector(doc).OfClass(TextNoteType))
    if not t_types:
        raise Exception("No TextNoteType found in document.")
    sized = []
    for tt in t_types:
        p = tt.get_Parameter(BuiltInParameter.TEXT_SIZE)
        sz_mm = (p.AsDouble() * FT_TO_MM) if (p is not None and p.HasValue) else 2.5
        sized.append((sz_mm, tt))
    sized.sort(key=lambda item: item[0])

    # Choose ~2.5mm for body labels, ~3.5-5.0mm for cell titles
    body_tt = min(sized, key=lambda item: abs(item[0] - 2.5))[1]
    title_tt = min(sized, key=lambda item: abs(item[0] - 3.5))[1]
    return title_tt.Id, body_tt.Id

def match_filled_region_type(fr_types_info, hatch_hint, hatch_keywords):
    if not fr_types_info:
        raise Exception("No FilledRegionType found in document.")
    kws = hatch_keywords.get(hatch_hint, [])
    for kw in kws:
        kw_low = kw.lower()
        for info in fr_types_info:
            if kw_low in info["name_lower"]:
                return info
    # Fallback: first available FilledRegionType
    return fr_types_info[0]

def compute_proportional_heights(layers, total_h_mm, min_h_mm):
    raw_weights = []
    for lay in layers:
        thk = float(lay.get("thickness_mm", 0.0))
        raw_weights.append(thk if thk > 0.0 else 1.0)
    sum_w = sum(raw_weights) if sum(raw_weights) > 0.0 else 1.0

    heights = [max(min_h_mm, total_h_mm * (w / sum_w)) for w in raw_weights]
    cur_sum = sum(heights)
    if cur_sum > total_h_mm and len(heights) > 0:
        # Shrink only layers above min_h_mm proportionally so total equals total_h_mm
        excess = cur_sum - total_h_mm
        reducible = [max(0.0, h - min_h_mm) for h in heights]
        sum_red = sum(reducible)
        if sum_red > 1e-6:
            heights = [
                h - excess * (r / sum_red)
                for h, r in zip(heights, reducible)
            ]
    return heights

def compute_non_overlapping_label_ys(y_mids_top_to_bot, min_spacing_mm, y_min_bound, y_max_bound):
    n = len(y_mids_top_to_bot)
    if n == 0:
        return []
    ys = list(y_mids_top_to_bot)
    # Enforce descending order with minimum spacing
    for i in range(1, n):
        if ys[i - 1] - ys[i] < min_spacing_mm:
            ys[i] = ys[i - 1] - min_spacing_mm
    # If bottom went below bound, shift upward
    if ys[-1] < y_min_bound:
        shift = y_min_bound - ys[-1]
        ys = [y + shift for y in ys]
        for i in range(n - 2, -1, -1):
            if ys[i] - ys[i + 1] < min_spacing_mm:
                ys[i] = ys[i + 1] + min_spacing_mm
    # Clamp top if needed
    if ys[0] > y_max_bound:
        shift = ys[0] - y_max_bound
        ys = [y - shift for y in ys]
    return ys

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
        tb_min = XYZ(0.0, 0.0, 0.0)
        tb_max = XYZ(841.0 * MM_TO_FT, 594.0 * MM_TO_FT, 0.0)

    tb_w = tb_max.X - tb_min.X
    tb_h = tb_max.Y - tb_min.Y
    ux_min = tb_min.X + (CFG["usable_left_mm"] * MM_TO_FT)
    ux_max = tb_max.X - (tb_w * float(CFG["usable_right_ratio"]))
    uy_min = tb_min.Y + (CFG["usable_bottom_mm"] * MM_TO_FT)
    uy_max = tb_max.Y - (CFG["usable_top_mm"] * MM_TO_FT)

    return {{
        "tb_w_mm": round(tb_w * FT_TO_MM, 1),
        "tb_h_mm": round(tb_h * FT_TO_MM, 1),
        "uw_mm": round((ux_max - ux_min) * FT_TO_MM, 1),
        "uh_mm": round((uy_max - uy_min) * FT_TO_MM, 1),
        "center": XYZ((ux_min + ux_max) * 0.5, (uy_min + uy_max) * 0.5, 0.0),
    }}

def execute_all():
    # 1. Read UTF-8 JSON specification inside IronPython (no Korean literals in script)
    with io.open(CFG["spec_json_path"], "r", encoding="utf-8") as f:
        spec_data = json.load(f)

    ui_labels = spec_data.get("ui_labels", {{}})
    hatch_keywords = spec_data.get("hatch_keywords", {{}})
    details = spec_data.get("details", [])
    if not details:
        raise Exception("No details found in details_spec.json")

    # 2. Delete ONLY previously tracked IDs from auto_details_ids.json
    deleted_ids = []
    for raw_id in list(CFG["prev_sheet_ids"]) + list(CFG["prev_view_ids"]):
        el_id = make_eid(raw_id)
        if doc.GetElement(el_id) is not None:
            doc.Delete(el_id)
            deleted_ids.append(raw_id)
    if deleted_ids:
        doc.Regenerate()

    # 3. Collect FilledRegionTypes and TextNoteTypes
    fr_types = list(FilteredElementCollector(doc).OfClass(FilledRegionType))
    fr_types_info = []
    for frt in fr_types:
        nm = get_element_name(frt)
        fr_types_info.append({{
            "id": frt.Id,
            "id_int": eid(frt),
            "name": nm,
            "name_lower": nm.lower(),
        }})

    title_text_id, body_text_id = select_text_note_types()

    # 4. Create ViewDrafting ("DETAIL_STD_4TYPES", Scale 1:10)
    draft_vft = None
    for vft in FilteredElementCollector(doc).OfClass(ViewFamilyType):
        if vft.ViewFamily == ViewFamily.Drafting:
            draft_vft = vft
            break
    if draft_vft is None:
        raise Exception("No ViewFamilyType with ViewFamily.Drafting found.")

    dview = ViewDrafting.Create(doc, draft_vft.Id)
    dview.Name = CFG["drafting_view_name"]
    dview.Scale = int(CFG["drafting_view_scale"])

    # 5. Draw 2x2 grid of 4 standard details (cell: 3000 x 2000 mm)
    cw = float(CFG["cell_w_mm"])
    ch = float(CFG["cell_h_mm"])
    gap = float(CFG["cell_gap_mm"])
    title_h = float(CFG["title_band_h_mm"])
    room_h = float(CFG["room_band_h_mm"])

    cell_origins = [
        (0.0, ch + gap),        # Top-Left: F01
        (cw + gap, ch + gap),   # Top-Right: W01
        (0.0, 0.0),             # Bottom-Left: C01
        (cw + gap, 0.0),        # Bottom-Right: B01
    ]

    used_fr_types = {{}}
    detail_summaries = []

    for idx, det in enumerate(details[:4]):
        x0, y0 = cell_origins[idx]
        x1 = x0 + cw
        y1 = y0 + ch

        # Cell outer border + title divider + applied rooms divider
        draw_rect_lines_mm(dview, x0, y0, x1, y1)
        title_div_y = y1 - title_h
        room_div_y = y0 + room_h
        draw_line_mm(dview, x0, title_div_y, x1, title_div_y)
        draw_line_mm(dview, x0, room_div_y, x1, room_div_y)

        # Header & Footer TextNotes
        header_txt = u"[{{}}] {{}}".format(det["code"], det["title"])
        place_text_mm(dview, header_txt, x0 + 100.0, title_div_y + (title_h * 0.62), title_text_id)
        scale_txt = ui_labels.get("scale_note", u"SCALE 1:10")
        place_text_mm(
            dview,
            scale_txt,
            x1 - 100.0,
            title_div_y + (title_h * 0.58),
            body_text_id,
            HorizontalTextAlignment.Right,
        )

        room_prefix = ui_labels.get("applied_rooms_prefix", u"")
        room_txt = u"{{}}{{}}".format(room_prefix, det["applied_rooms"])
        place_text_mm(dview, room_txt, x0 + 100.0, y0 + (room_h * 0.62), body_text_id)

        # Stack FilledRegions proportionally on left side of cell
        layers = det.get("layers", [])
        layer_heights = compute_proportional_heights(
            layers,
            float(CFG["stack_total_h_mm"]),
            float(CFG["min_layer_visual_h_mm"]),
        )
        total_visual_h = sum(layer_heights)
        mid_zone_center_y = (room_div_y + title_div_y) * 0.5
        stack_y_top = mid_zone_center_y + (total_visual_h * 0.5)
        stack_y_bot = mid_zone_center_y - (total_visual_h * 0.5)

        sx0 = x0 + float(CFG["stack_x0_mm"])
        sx1 = x0 + float(CFG["stack_x1_mm"])

        cur_top = stack_y_top
        layer_mids = []
        layer_types_used = []
        for l_idx, (lay, lh) in enumerate(zip(layers, layer_heights), start=1):
            cur_bot = cur_top - lh
            fr_info = match_filled_region_type(
                fr_types_info, lay.get("hatch_hint", ""), hatch_keywords
            )
            create_filled_rect_mm(dview, fr_info["id"], sx0, cur_bot, sx1, cur_top)
            draw_rect_lines_mm(dview, sx0, cur_bot, sx1, cur_top)

            y_mid = (cur_top + cur_bot) * 0.5
            layer_mids.append(y_mid)
            used_fr_types[fr_info["id_int"]] = fr_info["name"]
            layer_types_used.append({{
                "index": l_idx,
                "hint": lay.get("hatch_hint", ""),
                "filled_region_type": fr_info["name"],
                "filled_region_type_id": fr_info["id_int"],
            }})
            cur_top = cur_bot

        # Non-overlapping leader lines & numbered legend TextNotes on right side
        label_ys = compute_non_overlapping_label_ys(
            layer_mids,
            float(CFG["min_label_spacing_mm"]),
            room_div_y + 110.0,
            title_div_y - 110.0,
        )
        lx1 = x0 + float(CFG["leader_x1_mm"])
        lx2 = x0 + float(CFG["leader_x2_mm"])
        lend = x0 + float(CFG["leader_end_x_mm"])
        tx = x0 + float(CFG["label_x_mm"])

        for l_idx, (lay, y_mid, ly) in enumerate(zip(layers, layer_mids, label_ys), start=1):
            # Leader polyline from layer right-center to legend label
            draw_line_mm(dview, sx1, y_mid, lx1, y_mid)
            if abs(ly - y_mid) > 2.0:
                draw_line_mm(dview, lx1, y_mid, lx2, ly)
                draw_line_mm(dview, lx2, ly, lend, ly)
            else:
                draw_line_mm(dview, lx1, y_mid, lend, ly)

            # Small dot marker (cross) at leader start on stack edge
            draw_line_mm(dview, sx1 - 15.0, y_mid - 15.0, sx1 + 15.0, y_mid + 15.0)

            lbl = u"{{}}. {{}} ({{}})".format(l_idx, lay["name"], lay["thickness_label"])
            place_text_mm(dview, lbl, tx, ly + 28.0, body_text_id)

        # Left-side total thickness dimension line + architectural ticks + TextNote
        dx = x0 + float(CFG["dim_line_x_mm"])
        tick = float(CFG["dim_tick_half_mm"])
        draw_line_mm(dview, dx, stack_y_bot - 40.0, dx, stack_y_top + 40.0)
        draw_line_mm(dview, dx - 50.0, stack_y_top, sx0 - 30.0, stack_y_top)
        draw_line_mm(dview, dx - 50.0, stack_y_bot, sx0 - 30.0, stack_y_bot)
        # 45-degree architectural ticks
        draw_line_mm(dview, dx - tick, stack_y_top - tick, dx + tick, stack_y_top + tick)
        draw_line_mm(dview, dx - tick, stack_y_bot - tick, dx + tick, stack_y_bot + tick)

        tot_txt = u"{{}}{{}}".format(
            ui_labels.get("total_thickness_prefix", u""),
            det.get("total_label", u""),
        )
        place_text_mm(
            dview,
            tot_txt,
            dx - 35.0,
            mid_zone_center_y + 28.0,
            body_text_id,
            HorizontalTextAlignment.Right,
        )

        detail_summaries.append({{
            "code": det["code"],
            "layers_count": len(layers),
            "filled_regions": layer_types_used,
        }})

    doc.Regenerate()

    # 6. Create Sheet A204 ("STANDARD DETAIL DRAWINGS") using first TitleBlock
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
        tb_name = u"{{}} : {{}}".format(tb_family, tb_type) if tb_family else tb_type
    else:
        tb_id = ElementId.InvalidElementId
        tb_name = u"None (InvalidElementId)"

    sheet = ViewSheet.Create(doc, tb_id)
    sheet.SheetNumber = CFG["sheet_number"]
    sheet.Name = CFG["sheet_name"]
    doc.Regenerate()

    usable = measure_usable_box_ft(sheet)
    center_pt = usable["center"]

    if not Viewport.CanAddViewToSheet(doc, sheet.Id, dview.Id):
        raise Exception("Cannot add drafting view to sheet A204")

    vp = Viewport.Create(doc, sheet.Id, dview.Id, center_pt)
    doc.Regenerate()
    vp.SetBoxCenter(center_pt)

    s_id = eid(sheet)
    v_id = eid(dview)
    vp_id = eid(vp)

    return {{
        "doc_title": doc.Title,
        "deleted_previous_ids": deleted_ids,
        "title_block_name": tb_name,
        "title_block_id": int(tb_id.Value) if hasattr(tb_id, "Value") else int(tb_id.IntegerValue),
        "usable_box_mm": {{
            "tb_w": usable["tb_w_mm"],
            "tb_h": usable["tb_h_mm"],
            "uw": usable["uw_mm"],
            "uh": usable["uh_mm"],
            "center_mm": [
                round(center_pt.X * FT_TO_MM, 1),
                round(center_pt.Y * FT_TO_MM, 1),
            ],
        }},
        "sheet_ids": [s_id],
        "view_ids": [v_id],
        "viewport_ids": [vp_id],
        "sheet": {{
            "sheet_number": sheet.SheetNumber,
            "sheet_name": sheet.Name,
            "sheet_id": s_id,
            "view_name": dview.Name,
            "view_id": v_id,
            "scale": dview.Scale,
            "viewport_id": vp_id,
            "viewport_center_mm": [
                round(center_pt.X * FT_TO_MM, 1),
                round(center_pt.Y * FT_TO_MM, 1),
            ],
        }},
        "available_filled_region_types": [
            {{"id": info["id_int"], "name": info["name"]}} for info in fr_types_info
        ],
        "used_filled_region_types": [
            {{"id": k, "name": v}} for k, v in used_fr_types.items()
        ],
        "details": detail_summaries,
    }}

if doc.IsModifiable:
    # /execute_code/ already wraps execution in a single Revit Transaction
    result = execute_all()
else:
    t = Transaction(doc, "Auto Generate Standard Detail Drawings A204")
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
    if not SPEC_JSON_PATH.exists():
        print(f"ERROR: Missing spec file: {SPEC_JSON_PATH}")
        sys.exit(1)

    prev = load_previous_ids(IDS_JSON_PATH)
    code = build_revit_code(
        prev_sheet_ids=prev["sheet_ids"],
        prev_view_ids=prev["view_ids"],
    )

    payload = {
        "code": code,
        "description": "Generate 1:10 standard detail drafting view (DETAIL_STD_4TYPES) and Sheet A204",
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

    result = json.loads(body.get("output", "{}").strip())

    IDS_JSON_PATH.parent.mkdir(parents=True, exist_ok=True)
    saved_record = {
        "doc_title": result.get("doc_title"),
        "title_block_name": result.get("title_block_name"),
        "sheet_ids": result.get("sheet_ids", []),
        "view_ids": result.get("view_ids", []),
        "viewport_ids": result.get("viewport_ids", []),
        "sheet": result.get("sheet"),
        "used_filled_region_types": result.get("used_filled_region_types", []),
    }
    IDS_JSON_PATH.write_text(
        json.dumps(saved_record, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )

    print(
        json.dumps(
            {
                "http_status": http_status,
                "spec_json_path": str(SPEC_JSON_PATH),
                "ids_json_path": str(IDS_JSON_PATH),
                "result": result,
            },
            ensure_ascii=False,
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
