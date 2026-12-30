import asyncio
import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from uuid import uuid4
import httpx
from docx import Document
from pypdf import PdfWriter
from backend.store import Store
from backend.event_bus import EventBus
from backend.llm import LLM, redact
from backend.resume_utils import (parse_document, split_sections, keyword_hit, numbers,
                                  is_quantified, extreme_hits, extract_keywords)
from backend.agents.coverletter_agent import local_letter, char_count
from backend.agents.optimizer_agent import OptimizerAgent
from backend.agents.reviewer_agent import ReviewerAgent
from backend.orchestrator import Orchestrator, DAG
from tools.create_examples import create, JD

ROOT = Path(__file__).resolve().parent.parent


class ParsingTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        create()

    def test_docx_sections_and_five_bullets(self):
        text = parse_document((ROOT / "examples/resume_simulated.docx").read_bytes(), "test.docx")
        sections, bullets = split_sections(text)
        self.assertTrue(sections["education"])
        self.assertEqual(len(bullets), 5)

    def test_pdf_really_extracts(self):
        text = parse_document((ROOT / "examples/resume_simulated_en.pdf").read_bytes(), "test.pdf")
        self.assertIn("2000", text)
        self.assertEqual(len(split_sections(text)[1]), 1)

    def test_docx_table_body_order(self):
        doc = Document(); doc.add_paragraph("技能")
        doc.add_table(rows=1, cols=1).cell(0, 0).text = "Python, SQL"
        doc.add_paragraph("项目经历")
        doc.add_paragraph("负责使用Python处理200条模拟数据并输出结果。")
        buffer = io.BytesIO(); doc.save(buffer)
        sections, _ = split_sections(parse_document(buffer.getvalue(), "test.docx"))
        self.assertIn("Python, SQL", sections["skills"])

    def test_scan_pdf_and_encrypted_pdf_rejected(self):
        writer = PdfWriter(); writer.add_blank_page(width=100, height=100)
        buffer = io.BytesIO(); writer.write(buffer)
        with self.assertRaisesRegex(ValueError, "扫描件"):
            parse_document(buffer.getvalue(), "scan.pdf")
        writer.encrypt("secret"); buffer = io.BytesIO(); writer.write(buffer)
        with self.assertRaisesRegex(ValueError, "解密"):
            parse_document(buffer.getvalue(), "encrypted.pdf")

    def test_invalid_and_disguised_uploads(self):
        for data, filename in [(b"not a pdf", "a.pdf"), (b"broken", "a.docx"), (b"x", "a.doc")]:
            with self.subTest(filename=filename), self.assertRaises(ValueError):
                parse_document(data, filename)

    def test_substring_normalization_and_synonyms(self):
        self.assertTrue(keyword_hit("python", "ＰＹＴＨＯＮ3"))
        self.assertTrue(keyword_hit("团队协作", "擅长团队合作"))
        self.assertFalse(keyword_hit("docker", "Python SQL"))

    def test_keywords_not_reduced_to_easy_matches(self):
        words = extract_keywords("熟悉Python、Docker和Linux，使用SQL完成数据分析和团队协作。")
        self.assertTrue({"python", "docker", "linux", "sql", "数据分析", "团队协作"} <= set(words))

    def test_quantification_excludes_versions_and_dates(self):
        self.assertFalse(is_quantified("使用Python3.12，在2026年开发工具"))
        self.assertTrue(is_quantified("使耗时降低20%，处理2000条记录"))
        self.assertIn("五个", numbers("生成五个图表"))

    def test_extreme_case_and_fullwidth(self):
        self.assertIn("100%", extreme_hits("１００％成功"))
        self.assertTrue(extreme_hits("国家级第一"))

    def test_letter_length_short_long_keyword_sets(self):
        for words in [[], ["python", "sql", "数据分析"], ["abcdefghij", "klmnopqrst", "uvwxyz1234"]]:
            text = local_letter({"matched": [{"keyword": word} for word in words]})
            self.assertTrue(300 <= char_count(text) <= 400, char_count(text))

    def test_redact_contacts(self):
        text = redact("姓名：张某\n电话13812345678 邮箱someone@example.org 证件110101200001011234")
        self.assertNotIn("13812345678", text)
        self.assertNotIn("someone@", text)
        self.assertNotIn("110101", text)


class PipelineTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        create()
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.store = Store(self.root / "test.sqlite3")
        self.bus = EventBus(self.store)
        self.orch = Orchestrator(self.bus, self.store, self.root / "outputs")

    async def asyncTearDown(self):
        self.temp.cleanup()

    async def pipeline(self, filename="resume_simulated.docx", jd=JD):
        run_id = str(uuid4()); self.store.create(run_id); self.store.claim(run_id)
        await self.orch.run(run_id, (ROOT / "examples" / filename).read_bytes(), filename, jd, False)
        return run_id, self.store.get(run_id)

    async def test_full_offline_pipeline_real_files_and_report(self):
        run_id, run = await self.pipeline()
        self.assertEqual(run["status"], "completed", run)
        result = run["result"]
        self.assertTrue(result["review"]["passed"])
        self.assertEqual(result["review"]["quantification"]["density"], 1)
        self.assertEqual(result["review"]["star"]["rate"], 1)
        self.assertEqual(len(result["review"]["numeric_evidence"]), 5)
        folder = self.root / "outputs" / run_id
        for name in ["optimized_resume.md", "optimized_resume.docx", "cover_letter.txt", "ats_report.json", "artifacts.zip"]:
            self.assertGreater((folder / name).stat().st_size, 30)
        exported = (folder / "optimized_resume.md").read_text()
        for line in result["ats"]["evaluated_text"].splitlines():
            self.assertIn(line, exported)
        self.assertTrue(Document(folder / "optimized_resume.docx").paragraphs)
        report = json.loads((folder / "ats_report.json").read_text())
        independent = sum(any(a.casefold() in report["evaluated_text"].casefold() for a in row["aliases"]) for row in report["keyword_results"])
        self.assertEqual(independent, report["hit_count"])
        self.assertTrue(all(x["mode"] == "local" for x in result["llm_calls"]))
        self.assertEqual(result["feedback_history"][0]["action"], "accept")

    async def test_low_evidence_real_feedback_bounded_no_fake_skills(self):
        run_id, run = await self.pipeline("resume_needs_input.docx", "要求熟悉Python、Docker、Linux、PyTorch和机器学习，能够进行模型开发。")
        self.assertEqual(run["status"], "needs_input")
        result = run["result"]
        self.assertTrue(any(x["action"] == "rewrite" for x in result["feedback_history"]))
        self.assertEqual(result["feedback_history"][-1]["action"], "stop_needs_input")
        self.assertLessEqual(len(result["feedback_history"]), 3)
        self.assertNotIn("docker", result["optimized"]["ats_text"].casefold())
        self.assertFalse(result["review"]["quantification"]["passed"])
        self.assertEqual(result["review"]["unsupported_numbers"], [])
        self.assertTrue(any(e["type"] == "feedback" for e in self.store.events(run_id)))

    async def test_concurrent_run_ids_never_mix(self):
        one, two = await asyncio.gather(self.pipeline(), self.pipeline("resume_needs_input.docx"))
        for run_id, run in [one, two]:
            self.assertIsNotNone(run["result"])
            self.assertTrue(all(event["run_id"] == run_id for event in self.store.events(run_id)))
        with self.bus.subscribe(one[0]) as q1, self.bus.subscribe(two[0]) as q2:
            await self.bus.publish(one[0], "test")
            self.assertFalse(q1.empty()); self.assertTrue(q2.empty())

    async def test_hallucinated_llm_spans_are_rejected(self):
        class Fake:
            async def complete(self, *args, **kwargs):
                return {"order": ["B001"], "star": {"B001": {"R": ["提升99%"], "A": ["主导千万项目"]}}}
        agent = OptimizerAgent(self.bus, self.store, Fake())
        result = await agent.run({"resume": {"bullets": [{"id": "B001", "source": "负责使用Python完成课程数据处理。"}], "sections": {"other": [], "education": [], "skills": []}}, "jd_info": {"text": "Python"}, "online": True})
        self.assertNotIn("99", result["markdown"])
        self.assertNotIn("主导", result["markdown"])

    async def test_reviewer_catches_number_borrowing(self):
        agent = ReviewerAgent(self.bus, self.store, None)
        result = await agent.run({"optimized": {"markdown": "结果提升99%", "bullets": [{"source_id": "B001", "before": "负责完成Python练习", "after": "结果提升99%", "evidence_text": "结果提升99%", "star": {"R": "结果提升99%"}, "missing_star": []}]}, "letter": {"text": "普通文本", "char_count": 330}, "ats": {"passed": True}})
        self.assertTrue(result["unsupported_numbers"])
        self.assertTrue(result["ungrounded_fragments"])

    async def test_network_failure_falls_back_without_secret_in_logs(self):
        llm = LLM(); llm.key = "NOT_A_REAL_KEY_FOR_TEST"
        with patch.object(httpx.AsyncClient, "post", side_effect=httpx.ConnectError("simulated")):
            result = await llm.complete("test", "test", {"data": "模拟"}, enabled=True)
        self.assertIsNone(result)
        self.assertTrue(llm.offline)
        self.assertNotIn(llm.key, json.dumps(llm.calls))

    async def test_api_requires_sse_validates_duplicates_origin_and_path(self):
        from backend.main import create_app
        app = create_app(self.root / "api.sqlite3", self.root / "api-outputs")
        async with app.router.lifespan_context(app):
            async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://testserver") as client:
                run_id = (await client.post("/api/runs")).json()["run_id"]
                files = {"resume": ("demo.docx", (ROOT / "examples/resume_simulated.docx").read_bytes())}
                response = await client.post("/api/generate", data={"run_id": run_id, "jd": JD}, files=files)
                self.assertEqual(response.status_code, 409)
                with app.state.bus.subscribe(run_id):
                    response = await client.post("/api/generate", data={"run_id": run_id, "jd": JD}, files=files)
                    self.assertEqual(response.status_code, 202)
                    duplicate = await client.post("/api/generate", data={"run_id": run_id, "jd": JD}, files=files)
                    self.assertEqual(duplicate.status_code, 409)
                    for _ in range(100):
                        state = (await client.get("/api/runs/" + run_id)).json()
                        if state["status"] != "running": break
                        await asyncio.sleep(0.03)
                    self.assertEqual(state["status"], "completed", state)
                artifact = await client.get(f"/api/files/{run_id}/ats_report.json")
                self.assertEqual(artifact.status_code, 200)
                self.assertEqual((await client.get(f"/api/files/{run_id}/app.sqlite3")).status_code, 404)
                self.assertEqual((await client.get("/api/runs/bad-id")).status_code, 400)
                self.assertEqual((await client.post("/api/runs", headers={"Origin": "https://evil.example"})).status_code, 403)
                self.assertEqual((await client.post("/api/stop", data={"token": "bad"})).status_code, 403)

    async def test_invalid_input_failure_does_not_export(self):
        run_id = str(uuid4()); self.store.create(run_id); self.store.claim(run_id)
        await self.orch.run(run_id, b"bad docx", "bad.docx", JD, False)
        self.assertEqual(self.store.get(run_id)["status"], "failed")
        self.assertFalse((self.root / "outputs" / run_id).exists())


class ArchitectureTests(unittest.TestCase):
    def test_agents_do_not_import_each_other(self):
        import ast
        for path in (ROOT / "backend/agents").glob("*_agent.py"):
            tree = ast.parse(path.read_text())
            for node in ast.walk(tree):
                if isinstance(node, ast.ImportFrom):
                    self.assertFalse(node.module and node.module.startswith("backend.agents.") and node.module != "backend.agents.base", path.name)
        self.assertEqual(len(DAG["nodes"]), 7)
        self.assertEqual(len(DAG["edges"]), 6)


if __name__ == "__main__":
    unittest.main()
