import asyncio
from backend.agents.base import BaseAgent
from backend.resume_utils import parse_document, split_sections


class ResumeParserAgent(BaseAgent):
    name = "resume_parser_agent"

    async def run(self, payload):
        text = await asyncio.to_thread(parse_document, payload["file_bytes"], payload["filename"])
        sections, bullets = split_sections(text)
        if not bullets:
            raise ValueError("未识别出经历/项目Bullet，请在简历中使用“项目经历”或“实习经历”独立标题，并在每条经历中写明具体行动")
        return {"text": text, "sections": sections, "bullets": bullets}
