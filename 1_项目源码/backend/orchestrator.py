import asyncio
import copy
from backend.agents.resume_parser_agent import ResumeParserAgent
from backend.agents.jd_agent import JDAgent
from backend.agents.highlight_agent import HighlightAgent
from backend.agents.optimizer_agent import OptimizerAgent
from backend.agents.coverletter_agent import CoverletterAgent
from backend.agents.ats_agent import ATSAgent
from backend.agents.reviewer_agent import ReviewerAgent
from backend.llm import LLM
from backend.exporter import export_run

AGENT_TYPES = [ResumeParserAgent, JDAgent, HighlightAgent, OptimizerAgent, CoverletterAgent, ATSAgent, ReviewerAgent]
DAG = {"mode": "serial_with_feedback", "nodes": [a.name for a in AGENT_TYPES],
       "edges": [[a.name, b.name] for a, b in zip(AGENT_TYPES, AGENT_TYPES[1:])],
       "feedback_edge": ["reviewer_agent", "optimizer_agent"], "max_rewrites": 2}


class Orchestrator:
    def __init__(self, bus, store, outputs):
        self.bus, self.store, self.outputs = bus, store, outputs
        self.semaphore = asyncio.Semaphore(2)

    async def run(self, run_id, file_bytes, filename, jd, online=False):
        async with self.semaphore:
            llm = LLM()  # 每个run独立调用状态；.env变更后下一次任务生效。
            agents = {kind.name: kind(self.bus, self.store, llm) for kind in AGENT_TYPES}
            data = {"online": online, "run_id": run_id, "feedback": []}

            async def invoke(name, key, iteration=0):
                data[key] = await agents[name].execute(run_id, copy.deepcopy(data), iteration)

            try:
                await self.bus.publish(run_id, "started", message="串行流水线开始", dag=DAG)
                parser_input = {"file_bytes": file_bytes, "filename": filename}
                data["resume"] = await agents["resume_parser_agent"].execute(run_id, parser_input)
                data["jd"] = jd
                await invoke("jd_agent", "jd_info")
                await invoke("highlight_agent", "match")
                data["feedback_history"] = []
                previous = None
                for iteration in range(DAG["max_rewrites"] + 1):
                    await invoke("optimizer_agent", "optimized", iteration)
                    await invoke("coverletter_agent", "letter", iteration)
                    await invoke("ats_agent", "ats", iteration)
                    await invoke("reviewer_agent", "review", iteration)
                    if data["review"]["passed"]:
                        reason = "指标全部通过，无需回灌" if iteration == 0 else "回灌后指标通过"
                        data["feedback_history"].append({"iteration": iteration, "action": "accept", "reason": reason})
                        await self.bus.publish(run_id, "review_passed", message=reason)
                        break
                    signature = (data["optimized"]["markdown"], data["ats"]["rate"], data["review"]["quantification"]["density"])
                    if signature == previous or iteration == DAG["max_rewrites"]:
                        reason = "已有证据无法继续提高指标；需用户补充材料，禁止补造技能与数字"
                        data["feedback_history"].append({"iteration": iteration, "action": "stop_needs_input", "reason": reason})
                        await self.bus.publish(run_id, "needs_input", message=reason)
                        break
                    previous = signature
                    data["feedback"] = data["review"]["feedback"]
                    entry = {"iteration": iteration, "action": "rewrite", "reasons": list(data["feedback"]), "missing_keywords": [row["keyword"] for row in data["ats"]["keyword_results"] if not row["hit"]]}
                    data["feedback_history"].append(entry)
                    await self.bus.publish(run_id, "feedback", **entry)
                data["llm_calls"] = llm.calls
                # 极限词/无出处事实为硬拦截；ATS和量化不达标可输出明确标记的草稿。
                if data["review"]["extreme_hits"] or data["review"]["unsupported_numbers"] or data["review"]["ungrounded_fragments"]:
                    raise ValueError("安全质检未通过，已阻止导出。请检查原文绝对化表述与事实依据")
                data["files"] = await asyncio.to_thread(export_run, self.outputs / run_id, data)
                data.pop("jd", None)
                status = "completed" if data["review"]["passed"] else "needs_input"
                self.store.finish(run_id, status, data)
                await self.bus.publish(run_id, "done", status=status, files=data["files"], message="产物已真实写入outputs/" + run_id)
            except asyncio.CancelledError:
                self.store.finish(run_id, "interrupted", error="服务关闭导致任务中断，请重新提交")
                raise
            except Exception as exc:
                # 对已知输入错误显示可操作说明，其余异常不回传原文/凭据。
                message = str(exc) if isinstance(exc, ValueError) else "处理失败，请检查输入文件；可用模拟样例复测"
                self.store.finish(run_id, "failed", error=message)
                await self.bus.publish(run_id, "failed", message=message)
