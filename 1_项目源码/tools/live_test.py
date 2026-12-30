"""对已经启动的真实服务测试SSE先连接、事件回放和下载。"""
import asyncio
import json
import sys
from pathlib import Path
import httpx

ROOT = Path(__file__).resolve().parent.parent


async def main(base="http://127.0.0.1:8766"):
    async with httpx.AsyncClient(base_url=base, timeout=30, trust_env=False) as client:
        health = (await client.get("/api/health")).json()
        assert health["app"] == "q17-resume-mac"
        run_id = (await client.post("/api/runs")).json()["run_id"]
        ready = asyncio.Event(); events = []

        async def watch():
            async with client.stream("GET", "/api/events", params={"run_id": run_id}) as stream:
                assert stream.status_code == 200
                connected = False
                async for line in stream.aiter_lines():
                    if line == "event: connected":
                        connected = True
                    elif line.startswith("data: "):
                        payload = json.loads(line[6:])
                        if connected:
                            ready.set(); connected = False
                        else:
                            assert payload["run_id"] == run_id
                            events.append(payload)
                            if payload["type"] in {"done", "failed"}:
                                return

        watcher = asyncio.create_task(watch())
        await asyncio.wait_for(ready.wait(), timeout=10)
        with (ROOT / "examples/resume_simulated.docx").open("rb") as document:
            response = await client.post("/api/generate", data={"run_id": run_id, "jd": (ROOT / "examples/jd_simulated.txt").read_text(encoding="utf-8"), "online": "false"},
                                         files={"resume": ("resume_simulated.docx", document, "application/vnd.openxmlformats-officedocument.wordprocessingml.document")})
        assert response.status_code == 202, response.text
        await asyncio.wait_for(watcher, timeout=30)
        assert events[-1]["type"] == "done", events
        seqs = [e["seq"] for e in events]
        assert seqs == sorted(set(seqs))
        assert len([e for e in events if e["type"] == "agent_completed"]) == 7
        run = (await client.get("/api/runs/" + run_id)).json()
        assert run["result"]["review"]["passed"]
        archive = await client.get(f"/api/files/{run_id}/artifacts.zip")
        assert archive.content.startswith(b"PK")
        # 已完成任务再次连接，Last-Event-ID只回放更晚事件。
        replay = await client.get("/api/events", params={"run_id": run_id}, headers={"Last-Event-ID": str(seqs[-2])})
        assert f'id: {seqs[-1]}' in replay.text
        assert f'id: {seqs[-2]}\n' not in replay.text
        print(json.dumps({"live_sse": True, "replay": True, "download": True, "run_id": run_id,
                          "event_count": len(events), "agent_completed": 7, "zip_bytes": len(archive.content)}, indent=2))


if __name__ == "__main__":
    asyncio.run(main(sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8766"))
