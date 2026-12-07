"""YSJ STUDIO v8.1 — 2-Layer Protected Revit↔AutoCAD Sync, Incremental CTB Plot & Submission Packager."""

from __future__ import annotations

import datetime
import hashlib
import json
import shutil
from pathlib import Path


def ensure_cad_layers(project_dir: Path) -> dict[str, Path]:
    cad_root = project_dir / "02_cad"
    dirs = {
        "root": cad_root,
        "revit_raw": cad_root / "01_revit_raw",
        "cad_final": cad_root / "02_cad_final",
        "plotted": cad_root / "03_plotted",
        "revisions": cad_root / "_revisions",
    }
    for d in dirs.values():
        d.mkdir(parents=True, exist_ok=True)
    return dirs


def _file_sha256(fp: Path) -> str:
    h = hashlib.sha256()
    with fp.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()[:16]


def get_prioritized_drawings(project_dir: Path, limit: int = 8) -> list[Path]:
    """Return drawing images strictly prioritizing user-edited AutoCAD CTB plots over raw exports."""
    exts = {".png", ".jpg", ".jpeg", ".webp"}
    dirs = ensure_cad_layers(project_dir)
    for folder in (dirs["plotted"], dirs["cad_final"], dirs["revit_raw"], dirs["root"]):
        if not folder.exists():
            continue
        imgs = [
            p for p in sorted(folder.iterdir(), key=lambda x: x.name.lower())
            if p.is_file() and p.suffix.lower() in exts
        ]
        if imgs:
            return imgs[:limit]
    return []


def sync_edited_cad_drawings(project_dir: Path, ctb_style: str = "gansam") -> dict:
    """Detect modified DWGs in 02_cad/02_cad_final/, back up prior revision, plot via AutoCAD COM (or fallback), and sync."""
    dirs = ensure_cad_layers(project_dir)
    state_path = dirs["root"] / "cad_sync_state.json"
    prev_state = {}
    if state_path.exists():
        try:
            prev_state = json.loads(state_path.read_text(encoding="utf-8"))
        except Exception:
            prev_state = {}

    final_dwgs = sorted(dirs["cad_final"].glob("*.dwg"))
    final_imgs = [p for p in sorted(dirs["cad_final"].iterdir()) if p.is_file() and p.suffix.lower() in {".png", ".jpg", ".jpeg", ".pdf"}]

    # Also seed 02_cad_final from 01_revit_raw if 02_cad_final is empty so user has ready sheets to edit
    seeded = []
    if not final_dwgs:
        raw_dwgs = sorted(dirs["revit_raw"].glob("*.dwg")) or sorted(dirs["root"].glob("*.dwg"))
        for r in raw_dwgs:
            dst = dirs["cad_final"] / r.name
            if not dst.exists():
                shutil.copy2(r, dst)
                seeded.append(dst.name)
        final_dwgs = sorted(dirs["cad_final"].glob("*.dwg"))

    changed_dwgs = []
    new_hashes = dict(prev_state.get("hashes", {}))
    for dwg in final_dwgs:
        h = _file_sha256(dwg)
        if new_hashes.get(dwg.name) != h:
            changed_dwgs.append(dwg)
            new_hashes[dwg.name] = h

    # Backup existing plotted outputs into _revisions/ before overwriting
    rev_tag = ""
    existing_plots = list(dirs["plotted"].glob("*"))
    if existing_plots and (changed_dwgs or final_imgs):
        rev_tag = "Rev_" + datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
        rev_dir = dirs["revisions"] / rev_tag
        rev_dir.mkdir(parents=True, exist_ok=True)
        for ep in existing_plots:
            if ep.is_file():
                shutil.copy2(ep, rev_dir / ep.name)

    plotted_files = []
    plot_logs = []

    # Try live AutoCAD 2026 COM plotting on Windows for changed DWGs
    if changed_dwgs:
        try:
            import win32com.client  # type: ignore
            acad = win32com.client.Dispatch("AutoCAD.Application")
            acad.Visible = True
            for dwg in changed_dwgs:
                doc = acad.Documents.Open(str(dwg))
                out_pdf = dirs["plotted"] / f"{dwg.stem}.pdf"
                try:
                    layout = doc.ActiveLayout
                    layout.ConfigName = "DWG To PDF.pc3"
                    layout.StyleSheet = "monochrome.ctb" if ctb_style != "color" else "acad.ctb"
                    layout.PlotType = 1  # acExtents
                    layout.CenterPlot = True
                    layout.StandardScale = 0  # acScaleToFit
                    doc.Plot.PlotToFile(str(out_pdf))
                    plotted_files.append(out_pdf.name)
                    plot_logs.append(f"AutoCAD COM CTB 플롯 완료: {out_pdf.name}")
                except Exception as pe:
                    plot_logs.append(f"AutoCAD 플롯 경고 ({dwg.name}): {pe}")
                finally:
                    doc.Close(False)
        except Exception:
            plot_logs.append(f"AutoCAD COM 미연결/비-Windows 환경 — {len(changed_dwgs)}개 수정 DWG 해시 추적 완료 (AutoCAD에서 PDF/PNG 출력 시 02_cad/03_plotted/에 자동 우선 반영됩니다).")

    # Copy any user-exported PNG/JPG/PDF in 02_cad_final directly into 03_plotted (preserving user's exact final graphics)
    for im in final_imgs:
        dst = dirs["plotted"] / im.name
        shutil.copy2(im, dst)
        plotted_files.append(dst.name)

    state = {
        "updated_at": datetime.datetime.now().isoformat(timespec="seconds"),
        "ctb_style": ctb_style,
        "last_revision": rev_tag or prev_state.get("last_revision", ""),
        "hashes": new_hashes,
        "final_dwg_count": len(final_dwgs),
        "changed_count": len(changed_dwgs),
        "plotted_files": plotted_files,
    }
    state_path.write_text(json.dumps(state, ensure_ascii=False, indent=2), encoding="utf-8")

    return {
        "ok": True,
        "seeded_from_raw": seeded,
        "changed_dwgs": [d.name for d in changed_dwgs],
        "revision_backup": rev_tag,
        "plotted_files": plotted_files,
        "logs": plot_logs,
        "dirs": {k: str(v) for k, v in dirs.items()},
    }


def package_final_submission(project_dir: Path, version_tag: str = "v1.0_FINAL") -> dict:
    """Collect all final project deliverables into 05_output/_SUBMISSION_<stamp>/ with missing-item audit."""
    stamp = datetime.datetime.now().strftime("%Y%m%d_%H%M")
    sub_dir = project_dir / "05_output" / f"_SUBMISSION_{stamp}_{version_tag}"
    sub_dir.mkdir(parents=True, exist_ok=True)

    categories = [
        ("01_도면_CAD_최종", [project_dir / "02_cad" / "03_plotted", project_dir / "02_cad" / "02_cad_final", project_dir / "02_cad"], {".pdf", ".dwg", ".png"}),
        ("02_발표_PPT", [project_dir / "05_output"], {".pptx"}),
        ("03_설계_제안서", [project_dir / "05_output"], {".pdf", ".docx"}),
        ("04_전시_패널", [project_dir / "05_output" / "panels"], {".svg", ".pdf"}),
        ("05_공사비_인허가_엑셀", [project_dir / "05_output"], {".xlsx"}),
        ("06_투시도_다이어그램", [project_dir / "04_render" / "diagrams", project_dir / "04_render"], {".png", ".jpg", ".jpeg"}),
        ("07_모형_STL_레이저", [project_dir / "06_model" / "3d_print", project_dir / "06_model" / "hand_laser"], {".stl", ".dxf", ".pdf"}),
    ]

    copied = {}
    missing = []
    for cat_name, search_dirs, exts in categories:
        cat_dir = sub_dir / cat_name
        found = []
        for sdir in search_dirs:
            if not sdir.exists():
                continue
            for fp in sorted(sdir.iterdir()):
                if fp.is_file() and fp.suffix.lower() in exts and not fp.name.startswith("_"):
                    if cat_name == "03_설계_제안서" and "proposal" not in fp.name.lower() and "제안서" not in fp.name:
                        continue
                    cat_dir.mkdir(parents=True, exist_ok=True)
                    shutil.copy2(fp, cat_dir / fp.name)
                    found.append(fp.name)
            if found:
                break
        copied[cat_name] = found
        if not found:
            missing.append(cat_name)

    lines = [
        f"# 최종 제출 패키지 검수 리포트 — {project_dir.name} ({version_tag})",
        f"- **패킹 시각**: {datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
        f"- **패키지 폴더**: `{sub_dir}`",
        "",
        "## 항목별 수록 현황",
    ]
    for cat_name, files in copied.items():
        status = f"✅ 완료 ({len(files)}개)" if files else "⚠️ 누락 (제출 전 생성 필요)"
        lines.append(f"- **{cat_name}**: {status}")
        for fn in files[:6]:
            lines.append(f"  - `{fn}`")

    checklist_path = sub_dir / "SUBMISSION_CHECKLIST.md"
    checklist_path.write_text("\n".join(lines) + "\n", encoding="utf-8")

    return {
        "ok": True,
        "submission_dir": str(sub_dir),
        "checklist_path": str(checklist_path),
        "copied": copied,
        "missing": missing,
        "total_files": sum(len(v) for v in copied.values()),
    }
