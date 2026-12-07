"""YSJ STUDIO v10.0 — Korean Architectural Practice Deliverables (Drawing List, Room Finish Schedule, Spec Draft & Seumteo 3-Stage Checklist)."""

from __future__ import annotations

import datetime
import json
from pathlib import Path
from typing import Any


def _load_json(p: Path, default: Any) -> Any:
    if p.exists():
        try:
            return json.loads(p.read_text(encoding="utf-8"))
        except Exception:
            pass
    return default


def _save_json(p: Path, data: Any) -> None:
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


# ---------------------------------------------------------------------------
# 1. Seumteo 3-Stage Administrative Checklist (건축허가 -> 착공신고 -> 사용승인)
# ---------------------------------------------------------------------------
DEFAULT_PERMIT_STAGES = {
    "permit": {
        "title": "1단계 · 건축허가 / 건축신고 (세움터 접수)",
        "items": [
            {"id": "p1", "cat": "일반", "name": "건축계획서 · 대지 구적도 · 면적 산출근거표", "owner": "건축사", "done": False},
            {"id": "p2", "cat": "도면", "name": "배치도 · 주차계획도 · 각층 평면도 · 입면도(4면) · 종횡 단면도", "owner": "건축사", "done": False},
            {"id": "p3", "cat": "법규", "name": "법규검토서 (건폐율·용적률·정북일조·접도·조경·장애인편의시설)", "owner": "건축사", "done": False},
            {"id": "p4", "cat": "협력", "name": "구조안전확인서(구조계산서) · 내진설계 확인서", "owner": "구조기술사", "done": False},
            {"id": "p5", "cat": "협력", "name": "에너지절약계획서 (연면적 500㎡ 이상 해당 시)", "owner": "설비/건축", "done": False},
            {"id": "p6", "cat": "협의", "name": "배수설비·정화조 용량검토 · 도로점용·소방동의 협의 도서", "owner": "토목/소방", "done": False},
        ],
    },
    "start": {
        "title": "2단계 · 착공신고 (공사 개시 전)",
        "items": [
            {"id": "s1", "cat": "계약", "name": "설계·감리·시공 계약서 사본 및 현장대리인 선임계", "owner": "시공사/감리", "done": False},
            {"id": "s2", "cat": "협력", "name": "관계전문기술자(토목·기계·전기·통신) 협력 계약·확인 서류", "owner": "건축사/협력", "done": False},
            {"id": "s3", "cat": "안전", "name": "안전관리계획서 · 건설재해예방기술지도 계약 · 산재/고용보험 가입증명", "owner": "시공사", "done": False},
            {"id": "s4", "cat": "신고", "name": "기존 건축물 철거·멸실신고 및 비산먼지·특정공사 사전신고", "owner": "시공사", "done": False},
            {"id": "s5", "cat": "실시", "name": "실시설계 도서(공사시방서·창호도·단면상세도·내역서) 현장 배포", "owner": "건축사", "done": False},
        ],
    },
    "approval": {
        "title": "3단계 · 사용승인 / 준공 (건축물대장 생성)",
        "items": [
            {"id": "a1", "cat": "도면", "name": "사용승인(준공) 도서 및 건축물대장용 현황도면 (변경전후 면적 표기)", "owner": "건축사", "done": False},
            {"id": "a2", "cat": "감리", "name": "공사감리완료보고서 · 감리일지 · 설계의도구현 내역서", "owner": "감리/건축사", "done": False},
            {"id": "a3", "cat": "자재", "name": "단열재(준불연)·복합자재 품질관리서 · 방화문/창호 시험성적서·납품확인서", "owner": "시공사/감리", "done": False},
            {"id": "a4", "cat": "필증", "name": "소방·전기·정보통신·가스·배수설비/정화조·승강기 준공필증", "owner": "시공사", "done": False},
            {"id": "a5", "cat": "사진", "name": "필로티 배근·단열재·절수설비·소방관진입창·도로명주소·조경/주차장 시공사진첩", "owner": "시공사/감리", "done": False},
            {"id": "a6", "cat": "측량", "name": "건축물현황측량성과도(LX) 및 하수도원인자부담금 납부 영수증", "owner": "건축주/시공", "done": False},
        ],
    },
}


def load_permit_checklist(project_dir: Path) -> dict:
    p = project_dir / "05_output" / "practice" / "seumteo_checklist.json"
    data = _load_json(p, None)
    if not isinstance(data, dict):
        data = json.loads(json.dumps(DEFAULT_PERMIT_STAGES))
        _save_json(p, data)
    return {"ok": True, "stages": data, "path": str(p)}


def save_permit_checklist(project_dir: Path, stages: dict) -> dict:
    p = project_dir / "05_output" / "practice" / "seumteo_checklist.json"
    _save_json(p, stages)
    return {"ok": True, "stages": stages, "path": str(p)}


# ---------------------------------------------------------------------------
# 2. Drawing List + Room Finish Schedule Excel (.xlsx)
# ---------------------------------------------------------------------------
def generate_practice_excel(project_dir: Path) -> dict:
    """Create 2-tab Korean architectural practice workbook: (1) 도면 목록표, (2) 실내·외 재료마감표."""
    import openpyxl
    from openpyxl.styles import Alignment, Border, Font, PatternFill, Side

    spec = _load_json(project_dir / "project_spec.json", {})
    proj_name = spec.get("display_name_ko") or spec.get("project_name_ko") or project_dir.name
    ext_mat = spec.get("design", {}).get("exterior_material") or "송판노출콘크리트 + 탄화목 루버 + 리얼징크"
    floors = spec.get("program", {}).get("target_floors") or "지상 1층"

    out_dir = project_dir / "05_output" / "practice"
    out_dir.mkdir(parents=True, exist_ok=True)
    xlsx_path = out_dir / f"{project_dir.name}_실시설계_도면목록_마감표.xlsx"

    wb = openpyxl.Workbook()
    thin = Side(style="thin", color="D4D4D8")
    border = Border(left=thin, right=thin, top=thin, bottom=thin)
    hdr_fill = PatternFill("solid", fgColor="262626")
    sub_fill = PatternFill("solid", fgColor="F4F4F5")
    hdr_font = Font(name="맑은 고딕", size=10, bold=True, color="FFFFFF")
    body_font = Font(name="맑은 고딕", size=10, color="18181B")

    # Tab 1: 도면 목록표 (Drawing List)
    ws1 = wb.active
    ws1.title = "도면목록표"
    ws1.append([f"{proj_name} ({project_dir.name}) — 실시설계 도면 목록표 (Drawing List)"])
    ws1.merge_cells("A1:F1")
    ws1["A1"].font = Font(name="맑은 고딕", size=13, bold=True, color="E08A3C")
    ws1.append(["번호", "도면번호", "도면명", "축척 (A3)", "구분", "비고 / 작성기준"])
    for c in ws1[2]:
        c.fill = hdr_fill
        c.font = hdr_font
        c.alignment = Alignment(horizontal="center", vertical="center")

    drawings = [
        ("1", "A-001", "표지 및 도면목록표 · 범례", "NONE", "일반", "국토부 [별표 2] 기준"),
        ("2", "A-002", "건축개요 · 면적산출표 · 구적도", "1/200", "일반", "지적도 대조 필수"),
        ("3", "A-003", "법규검토서 · 장애인편의시설 검토표", "NONE", "행정", "세움터 허가 제출"),
        ("4", "A-101", "대지 배치도 · 주차계획도 · 우오수계획", "1/300", "배치", "도로폭·이격거리 표기"),
        ("5", "A-102", "실내·외 재료마감표 및 창호일람표", "NONE", "마감", "열관류율·방화성능 표기"),
        ("6", "A-201", f"각층 평면도 ({floors})", "1/100", "평면", "수도계량기·방화구획 표기"),
        ("7", "A-202", "지붕 평면도 및 코어/천장 평면도", "1/100", "평면", "구배·드레인·점검구"),
        ("8", "A-301", "정면도 · 배면도 · 좌/우측면도 (4면)", "1/100", "입면", "외장마감·GL/최고높이"),
        ("9", "A-401", "종단면도 · 횡단면도 (2면 이상)", "1/100", "단면", "반자높이·단열재·구조체"),
        ("10", "A-501", "계단 평·단면 상세도 및 코어 상세도", "1/30~50", "상세", "단높이·단너비·손잡이"),
        ("11", "A-502", "외벽·지붕 접합 단면상세도 · 방수상세", "1/20~30", "상세", "열교차단·두겁·물끊기"),
        ("12", "A-601", "창호 평·입면도 및 창호 잡철물", "1/50", "창호", "에너지효율등급 명기"),
    ]
    for row in drawings:
        ws1.append(list(row))
    for r in ws1.iter_rows(min_row=2, max_row=ws1.max_row, min_col=1, max_col=6):
        for c in r:
            c.border = border
            if c.row > 2:
                c.font = body_font
    for col, w in zip("ABCDEF", [7, 12, 36, 13, 10, 28]):
        ws1.column_dimensions[col].width = w

    # Tab 2: 실내·외 재료마감표 (Room Finish Schedule)
    ws2 = wb.create_sheet("재료마감표")
    ws2.append([f"{proj_name} — 실내·외 재료마감표 (Room Finish Schedule)"])
    ws2.merge_cells("A1:G1")
    ws2["A1"].font = Font(name="맑은 고딕", size=13, bold=True, color="E08A3C")
    ws2.append(["실명 / 부위", "바닥 마감", "걸레받이", "내벽 마감", "천장 마감", "반자높이", "특기사항"])
    for c in ws2[2]:
        c.fill = hdr_fill
        c.font = hdr_font
        c.alignment = Alignment(horizontal="center", vertical="center")

    rooms = [
        ("외부 파사드 · 지붕", "투수블럭 / 화강석", "화강석 걸레받이", ext_mat, "알루미늄 스팬드럴(처마)", "-", "단열재 준불연 이상"),
        ("현관 · 방풍실", "논슬립 자기질타일", "자기질타일 H100", "수성페인트 위 도배", "석고보드 2P 위 수성", "2,400", "미끄럼저항 R10 이상"),
        ("다목적실 (홀)", "강화마루 / 장판마감", "목재 걸레받이", "친환경 실크도배", "석고보드 2P 경사천장", "3,600", "고측창 · 커튼박스"),
        ("주방 / 식당", "논슬립 타일 / 장판", "타일 / 목재", "자기질타일 + 도배", "석고보드 2P 평천장", "2,500", "환기후드 · 급배수"),
        ("남/여 휴게실 · 쉼터", "온수판넬 위 장판", "목재 걸레받이", "친환경 실크도배", "석고보드 2P 위 도배", "2,500", "창호 열관류율 준수"),
        ("남/여 화장실", "미끄럼방지 자기질타일", "타일 직부", "자기질타일 천장까지", "SMC 흡음/방습천장", "2,300", "액체방수 2차·절수설비"),
        ("사무실 · 보일러실", "모르타르 위 에폭시/장판", "모르타르", "수성페인트(불연)", "석고보드 / 텍스", "2,400", "방화구획·가스감지기"),
    ]
    for row in rooms:
        ws2.append(list(row))
    for r in ws2.iter_rows(min_row=2, max_row=ws2.max_row, min_col=1, max_col=7):
        for c in r:
            c.border = border
            if c.row > 2:
                c.font = body_font
    for col, w in zip("ABCDEFG", [20, 22, 16, 28, 24, 12, 24]):
        ws2.column_dimensions[col].width = w

    wb.save(str(xlsx_path))
    return {"ok": True, "path": str(xlsx_path)}


# ---------------------------------------------------------------------------
# 3. Project Specification Draft (특기시방서 초안 .md + .docx)
# ---------------------------------------------------------------------------
def generate_spec_draft(project_dir: Path) -> dict:
    spec = _load_json(project_dir / "project_spec.json", {})
    proj_name = spec.get("display_name_ko") or spec.get("project_name_ko") or project_dir.name
    address = spec.get("site", {}).get("address_ko") or "대상지"
    ext_mat = spec.get("design", {}).get("exterior_material") or "아이보리 메탈사이딩(벽체) + 블랙 리얼징크(지붕)"
    floors = spec.get("program", {}).get("target_floors") or "지상 1층"

    out_dir = project_dir / "05_output" / "practice"
    out_dir.mkdir(parents=True, exist_ok=True)
    md_path = out_dir / f"{project_dir.name}_특기시방서_초안.md"

    md = f"""# 건축공사 특기시방서 (초안) — {proj_name}

- **공사명**: {proj_name} 신축공사 ({project_dir.name})
- **대지위치**: {address}
- **규모**: {floors}
- **주요 외장**: {ext_mat}
- **적용 기준**: 국토교통부 건축공사 표준시방서(KCS 41) 및 건축법 시행규칙 [별표 2]
- **작성일**: {datetime.date.today().isoformat()}

---

## 제1장 총칙 (General Requirements)
1. **적용 범위**: 본 시방서는 {proj_name} 건축공사에 적용하며, 도면 및 표준시방서와 상이한 경우 본 특기시방서를 우선 적용한다.
2. **자재 품질 및 시험성적서**: 모든 주요 자재(레미콘·철근·단열재·방화문·복합자재·창호)는 KS 인증품 사용을 원칙으로 하며, 반입 전 감리자의 승인과 **품질관리서·열관류율 시험성적서·납품확인서**를 제출한다.
3. **시공 상세도(Shop Drawing) 및 사진 대지**: 시공자는 골조 배근·단열재 연속 시공·방수층·외장 하지철물 시공 전 Shop Drawing을 제출하고 단계별 시공 사진을 기록한다.

## 제2장 철근콘크리트 및 가설공사
1. 기초 및 슬래브 콘크리트는 설계기준강도(24MPa 이상)를 준수하며, 타설 전 배근 간격·피복두께·설비 슬리브 관통부 보강에 대해 감리 검측을 받는다.
2. 필로티 및 주요 기둥·보 접합부는 내진상세 기준에 따라 띠철근 정착 및 갈고리 시공을 철저히 한다.

## 제3장 방수 및 단열공사 (결로·열교 방지)
1. **단열재 연속성**: 외벽·지붕·바닥 단열재는 지역별 건축물 에너지절약설계기준 열관류율을 만족하는 준불연 이상 자재를 사용하며, 틈새 없이 밀착 시공 후 우레탄 폼 등으로 기밀 처리한다.
2. **지붕 및 화장실 방수**: 지붕 방수시트(투습방수지 포함)는 겹침 폭 100mm 이상 확보하고, 화장실 등 습식 공간은 액체방수 후 담수시험(48시간)을 실시한다.

## 제4장 외장 및 지붕공사 ({ext_mat})
1. **지붕 마감 (리얼징크 등)**: 아연도 각관 하지 틀(#40×40×2.3T 등)의 방청 처리 후 내수합판·투습방수지·징크 돌출잇기 순서로 시공하며, 처마 물끊기 및 용마루 벤트를 정확히 설치한다.
2. **외벽 마감 (사이딩/석재/벽돌)**: 외벽 하지철물은 구조체 앵커 간격 600mm 이내로 고정하고, 창호 주변 실링 및 후레싱 처리를 통해 누수를 차단한다.

## 제5장 창호 및 수장·장애인 편의시설
1. **창호**: 고기밀 단열 창호(로이 복층/삼중유리)를 적용하며, 창호 주위 기밀테이프 및 단열 충진을 철저히 한다.
2. **무장애(BF) 동선**: 주출입구 경사로(기울기 1/12 이하), 양측 이중 손잡이(Ø38 SUS 등), 점자블록 및 화장실 유효폭은 「장애인·노인·임산부 등의 편의증진 보장에 관한 법률」 기준에 따른다.
"""
    md_path.write_text(md, encoding="utf-8")

    docx_path = out_dir / f"{project_dir.name}_특기시방서_초안.docx"
    docx_created = False
    try:
        from docx import Document
        doc = Document()
        for ln in md.splitlines():
            if ln.startswith("# "):
                doc.add_heading(ln[2:], level=0)
            elif ln.startswith("## "):
                doc.add_heading(ln[3:], level=1)
            elif ln.strip() and not ln.startswith("---"):
                doc.add_paragraph(ln)
        doc.save(str(docx_path))
        docx_created = True
    except Exception:
        pass

    return {
        "ok": True,
        "md_path": str(md_path),
        "docx_path": str(docx_path) if docx_created else "",
        "preview": md,
    }
