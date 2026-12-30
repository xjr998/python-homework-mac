import re
from backend.agents.base import BaseAgent
from backend.llm import redact
from backend.resume_utils import extreme_hits, numbers


def char_count(text):
    return len(re.sub(r"\s", "", text))


def local_letter(match):
    terms = [x["keyword"] for x in match["matched"] if len(x["keyword"]) <= 10 and not extreme_hits(x["keyword"]) and not numbers(x["keyword"])]
    points = (terms + ["真实经历", "实践过程", "持续学习"])[:3]
    text = (
        "尊敬的招聘负责人：\n"
        "您好！阅读贵岗位说明后，我希望有机会参与相关工作。我关注岗位所面对的实际问题，"
        "也希望把已有的学习与项目经历用于具体任务，在团队反馈中持续改进。\n"
        f"关于岗位匹配，我希望说明几个方面。其一，简历中与{points[0]}相关的内容可作为进一步交流的基础；"
        f"其二，与{points[1]}相关的实践可结合原始材料核验；其三，围绕{points[2]}的经历，我愿在面试中解释具体行动与结果。"
        "这些匹配点仅以随附简历为依据，不代表我已经满足岗位全部条件。\n"
        "对于仍需补充的技能与经验，我愿如实说明当前程度，听取团队建议并安排有针对性的学习。"
        "我重视事实依据、清晰沟通与团队协作，也希望了解贵团队的工作方式和价值取向，再判断双方是否适合长期合作。"
        "感谢您阅读我的申请，期待有机会就岗位需求与我的实际经历进一步交流。"
    )
    return text


class CoverletterAgent(BaseAgent):
    name = "coverletter_agent"

    async def run(self, payload):
        fallback = local_letter(payload["match"])
        text = await self.llm.complete(self.name,
            "用自由文本写300至400个非空白字符的中文求职信，含申请动机、三个有依据的匹配点与价值取向。不要JSON、不要数字，不复述姓名、联系方式；不增加履历事实。",
            {"evidence": [redact(x["source"]) for x in payload["resume"]["bullets"]],
             "matched": payload["match"]["matched"], "jd": payload["jd_info"]["text"]},
            enabled=payload["online"], json_mode=False)
        # 事实的语义蕴含不能仅凭数字扫描证明；在线稿保留为参考，不作为已核实投递稿。
        valid_reference = isinstance(text, str) and 300 <= char_count(text) <= 400 and not extreme_hits(text) and not numbers(text)
        return {"text": fallback, "char_count": char_count(fallback), "count_rule": "去除全部空白后的Unicode字符数，含标点",
                "mode": "本地证据模板（可核实正文）", "online_reference": text if valid_reference else None,
                "reference_note": "在线自由文本仅供人工核实；可能存在语义扩写，不自动计入质检通过的投递稿" if valid_reference else "未生成或未通过长度/数字/用语检查，采用本地模板"}
