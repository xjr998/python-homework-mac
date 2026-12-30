import hashlib
import json
import zipfile
from pathlib import Path
from docx import Document
from docx.shared import Pt, RGBColor
from docx.oxml.ns import qn
from backend.config import DISCLAIMER


def write_json(path, data):
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


def export_run(folder, result):
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    review = result["review"]
    badge = "质检通过；投递前仍需本人核实" if review["passed"] else "草稿：质检未达标，需补充真实材料后再生成"
    markdown = result["optimized"]["markdown"] + f"\n\n---\n\n状态：{badge}\n\n{DISCLAIMER}\n"
    (folder / "optimized_resume.md").write_text(markdown, encoding="utf-8")
    (folder / "ats_input.txt").write_text(result["optimized"]["ats_text"], encoding="utf-8")
    document = Document()
    normal = document.styles["Normal"]
    normal.font.name = "Calibri"
    normal.font.size = Pt(11)
    normal.element.rPr.rFonts.set(qn("w:eastAsia"), "宋体")
    for line in markdown.splitlines():
        if line.startswith("# "):
            document.add_heading(line[2:], 0)
        elif line.startswith("## "):
            document.add_heading(line[3:], 1)
        elif line.startswith("- "):
            document.add_paragraph(line[2:], style="List Bullet")
        elif line and line != "---":
            paragraph = document.add_paragraph(line.strip())
            if "建议补充" in line or line.startswith("状态："):
                for run in paragraph.runs:
                    run.font.color.rgb = RGBColor.from_string("A55B10")
    document.save(folder / "optimized_resume.docx")
    (folder / "cover_letter.txt").write_text(result["letter"]["text"] + f"\n\n---\n状态：{badge}\n{DISCLAIMER}\n", encoding="utf-8")
    if result["letter"].get("online_reference"):
        (folder / "cover_letter_online_UNVERIFIED.txt").write_text("待人工逐句核实，不是质检通过稿。\n" + result["letter"]["online_reference"] + "\n" + DISCLAIMER, encoding="utf-8")
    write_json(folder / "ats_report.json", {**result["ats"], "review": review, "feedback_history": result["feedback_history"], "status": badge, "disclaimer": DISCLAIMER})
    write_json(folder / "before_after.json", {"bullets": result["optimized"]["bullets"], "policy": result["optimized"]["policy"], "disclaimer": DISCLAIMER})
    write_json(folder / "matching_report.json", {**result["match"], "jd": result["jd_info"], "disclaimer": DISCLAIMER})
    write_json(folder / "run_summary.json", {"run_id": result["run_id"], "status": badge, "llm_calls": result["llm_calls"], "disclaimer": DISCLAIMER})
    files = sorted(p for p in folder.iterdir() if p.is_file() and p.name not in {"artifacts.zip", "manifest.json"})
    manifest = [{"name": p.name, "size": p.stat().st_size, "sha256": hashlib.sha256(p.read_bytes()).hexdigest()} for p in files]
    write_json(folder / "manifest.json", manifest)
    with zipfile.ZipFile(folder / "artifacts.zip", "w", zipfile.ZIP_DEFLATED) as archive:
        for path in files + [folder / "manifest.json"]:
            archive.write(path, path.name)
    return [p.name for p in files] + ["manifest.json", "artifacts.zip"]
