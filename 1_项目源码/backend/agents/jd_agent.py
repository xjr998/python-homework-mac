import asyncio
import re
from backend.agents.base import BaseAgent
from backend.resume_utils import extract_keywords


class JDAgent(BaseAgent):
    name = "jd_agent"

    async def run(self, payload):
        text = payload["jd"].strip()
        keywords = await asyncio.to_thread(extract_keywords, text)
        lines = [x.strip(" -•") for x in text.splitlines() if x.strip()]
        hard, soft, duties = [], [], []
        mode = "hard"
        for line in lines:
            if re.search(r"职责|工作内容", line):
                mode = "duties"
            elif re.search(r"加分|优先", line):
                mode = "soft"
            elif re.search(r"要求|任职|资格", line):
                mode = "hard"
            (soft if mode == "soft" else duties if mode == "duties" else hard).append(line)
        if not keywords:
            raise ValueError("JD没有可识别的关键词，请粘贴完整岗位要求")
        return {"text": text, "hard_requirements": hard, "soft_requirements": soft, "responsibilities": duties, "keywords": keywords,
                "keyword_method": "固定技能同义词+英文技术词+jieba中文分词；从原始JD抽取，分母在改写前冻结"}
