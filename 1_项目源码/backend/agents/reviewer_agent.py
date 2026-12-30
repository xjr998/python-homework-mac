from backend.agents.base import BaseAgent
from backend.resume_utils import extreme_hits, is_quantified, numbers, normalize


class ReviewerAgent(BaseAgent):
    name = "reviewer_agent"

    async def run(self, payload):
        bullets = payload["optimized"]["bullets"]
        numeric_evidence, unsupported, ungrounded = [], [], []
        quantified = 0
        star_count = 0
        for bullet in bullets:
            quantified += is_quantified(bullet["evidence_text"])
            star_count += not bullet["missing_star"]
            source_nums = numbers(bullet["before"])
            after_nums = numbers(bullet["after"])
            missing = [value for value in after_nums if value not in source_nums]
            if missing:
                unsupported.append({"source_id": bullet["source_id"], "numbers": missing})
            # 每个事实片段必须是本条原始经历中的原样片段，不能挪用其他Bullet的数字。
            for part in bullet["star"].values():
                for fragment in part.split("；"):
                    if fragment and fragment not in bullet["before"]:
                        ungrounded.append({"source_id": bullet["source_id"], "fragment": fragment})
            numeric_evidence.append({"source_id": bullet["source_id"], "source": bullet["before"], "source_numbers": source_nums, "after_numbers": after_nums})
        extreme = extreme_hits(payload["optimized"]["markdown"] + "\n" + payload["letter"]["text"])
        density = quantified / len(bullets) if bullets else 0
        feedback = []
        if not payload["ats"]["passed"]:
            feedback.append("ATS不足70%；优先展示已有证据；缺失技能不得补写为事实")
        if density < 0.6:
            feedback.append("量化密度不足60%；只能要求用户提供原始数字，不允许生成百分比")
        if unsupported or ungrounded:
            feedback.append("存在无出处数字或事实片段，必须回退原文")
        if extreme:
            feedback.append("极限词扫描未通过，必须删除并复检")
        length_ok = 300 <= payload["letter"]["char_count"] <= 400
        if not length_ok:
            feedback.append("求职信长度须为300至400个非空白字符")
        return {"passed": not feedback, "feedback": feedback, "extreme_hits": extreme,
                "unsupported_numbers": unsupported, "ungrounded_fragments": ungrounded,
                "numeric_evidence": numeric_evidence,
                "quantification": {"count": quantified, "total": len(bullets), "density": density, "target": 0.6, "passed": density >= 0.6},
                "star": {"complete": star_count, "total": len(bullets), "rate": star_count / len(bullets) if bullets else 0,
                         "rule": "S/T/A/R分别有原文证据才完整；建议补充占位不算；规则抽取可能需人工修正"},
                "letter_length_passed": length_ok, "scan_scope": "优化简历正文+最终求职信；原文对照保留用户原样并仅作证据"}
