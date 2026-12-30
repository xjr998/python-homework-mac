"""全部自建模拟数据，不代表任何真实个人履历。"""
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from docx import Document
from docx.oxml.ns import qn
from backend.resume_utils import split_sections

ROOT = Path(__file__).resolve().parent.parent
RESUME = """模拟简历（自建测试数据）
教育背景
本科，人工智能专业，在读。
技能
Python、SQL、pandas、Excel、数据分析、数据清洗、可视化；注重沟通与团队协作。
项目经历
- 针对课程数据分析项目；目标是整理重复数据；使用Python和pandas完成数据清洗；结果处理了2000条记录并交付分析表。
- 针对模拟图书管理场景；任务是建立查询流程；使用SQL编写查询并参与团队协作；结果覆盖12项查询需求。
- 针对课程实验记录场景；目标是比较算法耗时；使用Python完成测试和数据分析；结果使处理耗时降低20%。
- 针对自建问卷汇总项目；任务是整理展示结果；使用Excel实现可视化并负责沟通；结果交付5个图表。
- 针对模拟传感数据场景；目标是识别异常记录；使用pandas完成清洗并编写测试；结果检查了300条数据。
"""
JD = """模拟岗位：Python数据分析实习生
岗位职责
使用Python、SQL、pandas完成数据清洗、数据分析和可视化，参与团队协作。
任职要求
本科，熟悉Python、SQL、pandas、Excel，具备沟通能力。
"""


def create():
    folder = ROOT / "examples"
    folder.mkdir(exist_ok=True)
    (folder / "resume_simulated.txt").write_text(RESUME, encoding="utf-8")
    (folder / "jd_simulated.txt").write_text(JD, encoding="utf-8")
    doc = Document()
    doc.styles["Normal"].element.get_or_add_rPr().get_or_add_rFonts().set(qn("w:eastAsia"), "宋体")
    for line in RESUME.splitlines():
        doc.add_paragraph(line)
    doc.save(folder / "resume_simulated.docx")
    sparse = Document()
    for line in ["模拟简历：证据不足", "技能", "Python", "项目经历", "负责使用Python编写课程练习并参与小组讨论。"]:
        sparse.add_paragraph(line)
    sparse.save(folder / "resume_needs_input.docx")
    (folder / "jd_gap.txt").write_text("模拟岗位：算法开发\n要求熟悉Python、Docker、Linux、PyTorch和机器学习，能够进行模型开发。", encoding="utf-8")
    # 无外部字体依赖的真实文本PDF，用ASCII验证pypdf提取路径。
    lines = ["SIMULATED RESUME", "projects", "- Used Python and SQL to process 2000 records and delivered 5 reports."]
    stream = "BT /F1 12 Tf 50 780 Td " + " 0 -22 Td ".join("(" + s + ") Tj" for s in lines) + " ET"
    objects = [b"<< /Type /Catalog /Pages 2 0 R >>", b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] /Resources << /Font << /F1 4 0 R >> >> /Contents 5 0 R >>",
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>", f"<< /Length {len(stream.encode())} >>\nstream\n{stream}\nendstream".encode()]
    data = b"%PDF-1.4\n"
    offsets = [0]
    for index, obj in enumerate(objects, 1):
        offsets.append(len(data)); data += f"{index} 0 obj\n".encode() + obj + b"\nendobj\n"
    start = len(data)
    data += f"xref\n0 {len(objects)+1}\n0000000000 65535 f \n".encode()
    data += b"".join(f"{offset:010d} 00000 n \n".encode() for offset in offsets[1:])
    data += f"trailer\n<< /Size {len(objects)+1} /Root 1 0 R >>\nstartxref\n{start}\n%%EOF\n".encode()
    (folder / "resume_simulated_en.pdf").write_bytes(data)
    print("Created simulated DOCX/PDF/JD samples.")


if __name__ == "__main__":
    create()
