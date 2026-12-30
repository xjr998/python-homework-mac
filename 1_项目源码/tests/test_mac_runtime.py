"""Mac迁移回归：依赖路径、缓存路径与端口身份。"""
import importlib
import platform
import sys
import unittest
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent

@unittest.skipUnless(sys.platform == "darwin" and platform.machine() == "arm64", "requires Apple Silicon macOS")
class MacRuntimeTests(unittest.TestCase):
    def test_modules_are_bundled_not_system(self):
        runtime = (ROOT / "runtime/python").resolve()
        for name in ["fastapi", "docx", "pypdf", "jieba", "sqlite3", "lxml.etree", "pydantic_core"]:
            self.assertTrue(Path(importlib.import_module(name).__file__).resolve().is_relative_to(runtime), name)

    def test_keyword_cache_uses_native_path(self):
        from backend.resume_utils import extract_keywords
        import jieba
        self.assertIn("python", extract_keywords("熟悉Python，进行数据分析。"))
        self.assertEqual(Path(jieba.dt.tmp_dir), ROOT / "runtime/python/lib/python3.12/site-packages/_jieba_cache")

    def test_health_has_distinct_mac_identity(self):
        import asyncio
        import httpx
        from backend.main import app
        async def check():
            async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://testserver") as client:
                data = (await client.get("/api/health")).json()
                self.assertEqual(data["app"], "q17-resume-mac")
        asyncio.run(check())
