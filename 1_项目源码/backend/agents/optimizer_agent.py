from backend.agents.base import BaseAgent
from backend.resume_utils import star_parts, sanitize_extremes


class OptimizerAgent(BaseAgent):
    name = "optimizer_agent"

    async def run(self, payload):
        resume = payload["resume"]
        original = {b["id"]: b for b in resume["bullets"]}
        order = list(original)
        hint = await self.llm.complete(self.name,
            '整理经历顺序和STAR证据，返回JSON {"order":["B001",...],"star":{"B001":{"S":["原文连续片段"],"T":[],"A":[],"R":[]}}}。保留所有ID且不重复。每个片段必须逐字取自对应ID原文，不能改字、拼接或添加事实。缺失填空数组。',
            {"bullets": resume["bullets"], "jd": payload["jd_info"]["text"], "feedback": payload.get("feedback", [])},
            enabled=payload["online"], json_mode=True)
        if isinstance(hint, dict) and isinstance(hint.get("order"), list):
            candidate = hint["order"]
            if all(isinstance(x, str) for x in candidate) and len(candidate) == len(order) and set(candidate) == set(order):
                order = candidate
        # 最终事实段保持原文逐字证据，重排为STAR；不会把“负责”升级为“主导”。
        optimized = []
        for source_id in order:
            source = original[source_id]["source"]
            parts = star_parts(source)
            if isinstance(hint, dict) and isinstance(hint.get("star"), dict):
                suggested = hint["star"].get(source_id)
                if isinstance(suggested, dict):
                    for key in parts:
                        spans = suggested.get(key)
                        if isinstance(spans, list) and spans and all(isinstance(x, str) and x and x in source for x in spans):
                            parts[key] = "；".join(spans)
            labels = {"S": "情境", "T": "任务", "A": "行动", "R": "结果"}
            display = {key: sanitize_extremes(value) if value else f"【建议补充：{labels[key]}的真实信息】" for key, value in parts.items()}
            optimized.append({"source_id": source_id, "before": source,
                              "after": "；".join(f"{labels[key]}：{display[key]}" for key in labels),
                              "evidence_text": sanitize_extremes(source), "star": parts,
                              "missing_star": [key for key in parts if not parts[key]],
                              "quantification_suggestion": "【建议补充：可核实的规模、耗时或提升比例；没有证据时留空】"})
        headers = ["# 优化简历（投递前请核实建议项）"]
        labels = {"other": "基本信息", "education": "教育背景", "skills": "技能"}
        for key, title in labels.items():
            if resume["sections"][key]:
                headers.extend([f"## {title}", *[sanitize_extremes(x) for x in resume["sections"][key]]])
        headers.append("## 经历与项目（STAR整理）")
        # ATS输入只使用事实段，不计提示语、缺失清单、JD或免责声明。
        ats_text = "\n".join([sanitize_extremes(x) for key in labels for x in resume["sections"][key]] + [b["evidence_text"] for b in optimized])
        headers += ["- " + b["evidence_text"] + "\n\n  STAR整理：" + b["after"] for b in optimized]
        return {"bullets": optimized, "markdown": "\n\n".join(headers), "ats_text": ats_text,
                "policy": "事实保持原文；基于证据进行STAR分段和经历重排；无出处不添加；建议与ATS文本分离"}
