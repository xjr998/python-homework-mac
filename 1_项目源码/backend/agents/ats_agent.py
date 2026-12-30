from backend.agents.base import BaseAgent
from backend.resume_utils import aliases, keyword_hit, normalize


class ATSAgent(BaseAgent):
    name = "ats_agent"

    async def run(self, payload):
        text = payload["optimized"]["ats_text"]
        rows = []
        for keyword in payload["jd_info"]["keywords"]:
            evidence = []
            for alias in aliases(keyword):
                start = normalize(text).find(normalize(alias))
                if start >= 0:
                    evidence.append({"alias": alias, "normalized_start": start})
            rows.append({"keyword": keyword, "aliases": aliases(keyword), "hit": keyword_hit(keyword, text), "evidence": evidence})
        hits = sum(row["hit"] for row in rows)
        return {"keyword_results": rows, "hit_count": hits, "total_count": len(rows),
                "rate": hits / len(rows) if rows else 0, "target": 0.7,
                "passed": bool(rows) and hits / len(rows) >= 0.7, "evaluated_text": text,
                "normalization": "Unicode NFKC+casefold；同义词任一真实子串命中计一次；提示语/差距清单不计入",
                "formula": "hit_count / total_count；分母为JD解析冻结的全部关键词；分母0时失败"}
