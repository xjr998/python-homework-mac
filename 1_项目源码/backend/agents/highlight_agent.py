from backend.agents.base import BaseAgent
from backend.resume_utils import keyword_hit


class HighlightAgent(BaseAgent):
    name = "highlight_agent"

    async def run(self, payload):
        resume, jd = payload["resume"], payload["jd_info"]
        matched, gaps = [], []
        for term in jd["keywords"]:
            evidence = [b["id"] for b in resume["bullets"] if keyword_hit(term, b["source"])]
            if keyword_hit(term, resume["text"]):
                matched.append({"keyword": term, "bullet_ids": evidence,
                                "source_area": "经历/项目" if evidence else "其他原文段落"})
            else:
                gaps.append({"keyword": term, "action": "无原文依据；仅列为学习/补证据建议，禁止当作已掌握写进简历"})
        transferable = [{"source_id": b["id"], "evidence": b["source"], "note": "供人工判断迁移性，不自动视为满足缺失技能"}
                        for b in resume["bullets"][:3]]
        return {"matched": matched, "gaps": gaps, "transferable_experience": transferable}
